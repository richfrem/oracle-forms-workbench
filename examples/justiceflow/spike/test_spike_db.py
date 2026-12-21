#!/usr/bin/env python3
"""
test_spike_db.py (CLI)
=====================================

Purpose:
    Database verification suite for the JusticeFlow Wave 2 spike on live Oracle AI Database 26ai Free.
    Covers all 7 suites:
      1. Direct base-table SELECT/UPDATE denied (JF_N_CROWN_A, JF_REPORT_SVC, JF_BUILD)
      2. Dictionary privilege audit (0 base-table grants, 0 PUBLIC grants, 0 ANY/DBA/EXEMPT ACCESS POLICY)
      3. VPD + package RLS isolation (JF_N_CROWN_A -> 1001, JF_C_CROWN_A -> 2001, JF_N_CROWN_B -> 0,
         JF_N_CROWN_SUP -> denied blanket detail read)
      4. Uniform byte-for-byte ORA-20100 public error equivalence + internal audit rule-ID check
      5. Explicit rollback leaves DB unchanged, commit updates version, stale version rejected (ORA-20135)
      6. Real 2-session concurrent revocation vs mutation race (lock wait >= 1.5s, ORA-20100, JF-SEC-006)
      7. Trusted job-claim report isolation (positive end-to-end + all 5 negative tests)

Usage:
    python3 examples/justiceflow/spike/test_spike_db.py
"""

import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import List, Tuple

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "plugins/oracle-forms/.apm/skills/working-with-oracle-database-objects/scripts"))
from oracle_session import Target, exec_sqlplus, load_settings  # noqa: E402

SETTINGS = load_settings()
CONTAINER = "oracle23ai-lite"
CONNECT = f"localhost/{SETTINGS.get('DB_SERVICE') or 'FREEPDB1'}"
HEAD = "SET HEADING OFF FEEDBACK OFF PAGESIZE 0 LINESIZE 400 SERVEROUTPUT ON\nWHENEVER SQLERROR CONTINUE\n"

NO_PRIV = {"ORA-00942", "ORA-01031", "ORA-41900"}
PASS_COUNT = 0
FAIL_COUNT = 0


def target(user: str) -> Target:
    if user == "ADMIN":
        return Target(CONTAINER, "exec sqlplus -s -L /nolog\n", CONNECT, SETTINGS["DB_USER"], SETTINGS["DB_PASSWORD"])
    pwd = SETTINGS["JFLOW_BUILD_PASSWORD" if user == "JF_BUILD" else "JFLOW_TEST_PASSWORD"]
    return Target(CONTAINER, "exec sqlplus -s -L /nolog\n", CONNECT, user, pwd)


def get_case_state(case_id: int, user: str = "JF_N_CROWN_A") -> Tuple[str, str]:
    """Read (title, version_no) through the authorized API — never weakens VPD."""
    out = run(user, f"""
DECLARE
  v_ref VARCHAR2(40); v_t VARCHAR2(200); v_r VARCHAR2(20); v_s VARCHAR2(30);
  v_v NUMBER; v_st VARCHAR2(200); v_ss VARCHAR2(100); v_tl VARCHAR2(32000);
BEGIN
  jf_api.jf_spike_api.get_case_detail({case_id}, v_ref, v_t, v_r, v_s, v_v, v_st, v_ss, v_tl);
  DBMS_OUTPUT.PUT_LINE('STATE|' || v_v || '|' || v_t);
END;
/
""")
    m = re.search(r"STATE\|(\d+)\|(.+)", out)
    if not m:
        raise RuntimeError(f"Failed to read case {case_id} as {user}: {out.strip()}")
    return m.group(2).strip(), m.group(1).strip()


def run(user: str, sql: str, timeout: int = 60) -> str:
    _code, out = exec_sqlplus(target(user), HEAD + sql, timeout=timeout)
    return out


def scalar(user: str, query: str) -> str:
    out = run(user, query.rstrip(";") + ";")
    lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
    return lines[0] if lines else ""


def errors(out: str) -> List[str]:
    return re.findall(r"(ORA-\d{5}|PLS-\d{5})", out)


def extract_ora_20100_line(out: str) -> str:
    for line in out.splitlines():
        if "ORA-20100:" in line:
            return line.strip()
    return ""


def record(name: str, ok: bool, detail: str = "") -> None:
    global PASS_COUNT, FAIL_COUNT
    if ok:
        PASS_COUNT += 1
        print(f"PASS  {name}" + (f"  [{detail}]" if detail else ""))
    else:
        FAIL_COUNT += 1
        print(f"FAIL  {name}  [{detail}]")


# ==============================================================================
# Suite 1: Direct base-table SELECT/UPDATE denied
# ==============================================================================
def suite_1_direct_table_denied() -> None:
    checks = [
        ("JF_N_CROWN_A", "SELECT case_id FROM jf_data.jf_spike_case;"),
        ("JF_N_CROWN_A", "UPDATE jf_data.jf_spike_case SET title = 'X' WHERE case_id = 1001;"),
        ("JF_N_CROWN_A", "SELECT principal_id FROM jf_sec.jf_app_principal;"),
        ("JF_REPORT_SVC", "SELECT case_id FROM jf_data.jf_spike_case;"),
        ("JF_REPORT_SVC", "SELECT job_id FROM jf_data.jf_report_job;"),
        ("JF_REPORT_SVC", "SELECT case_id FROM jf_data.jf_report_job_row;"),
        ("JF_BUILD", "SELECT case_id FROM jf_data.jf_spike_case;"),
        ("JF_BUILD", "UPDATE jf_data.jf_spike_case SET title = 'X';"),
    ]
    for user, sql in checks:
        out = run(user, sql + "\nROLLBACK;")
        errs = set(errors(out))
        ok = bool(errs & NO_PRIV)
        record(f"S1 direct table denied ({user}: {sql.split()[0]} {sql.split()[-1].rstrip(';')})",
               ok, f"errors={sorted(errs)}")

    # Also verify JF_REPORT_SVC cannot execute JF_SPIKE_API
    out = run("JF_REPORT_SVC", """
DECLARE
  v_ref VARCHAR2(40); v_t VARCHAR2(200); v_r VARCHAR2(20); v_s VARCHAR2(30);
  v_v NUMBER; v_st VARCHAR2(200); v_ss VARCHAR2(100); v_tl VARCHAR2(32000);
BEGIN
  jf_api.jf_spike_api.get_case_detail(1001, v_ref, v_t, v_r, v_s, v_v, v_st, v_ss, v_tl);
END;
/
""")
    errs = set(errors(out))
    record("S1 JF_REPORT_SVC denied EXECUTE on JF_SPIKE_API",
           bool(errs & {"PLS-00201", "ORA-06550", "ORA-00942", "ORA-01031"}),
           f"errors={sorted(errs)}")


# ==============================================================================
# Suite 2: Dictionary privilege audit
# ==============================================================================
def suite_2_privilege_audit() -> None:
    runtime_roles_users = (
        "'JFR_COUNSEL','JFR_CROWN_SUP','JFR_REPORT_WORKER',"
        "'JF_N_CROWN_A','JF_N_CROWN_B','JF_C_CROWN_A','JF_N_CROWN_SUP','JF_BUILD','JF_REPORT_SVC'"
    )
    cnt_base = scalar("ADMIN", f"""
SELECT COUNT(*) FROM dba_tab_privs
 WHERE owner IN ('JF_DATA','JF_SEC')
   AND grantee IN ({runtime_roles_users});
""")
    record("S2 zero base-table grants to runtime roles/users", cnt_base == "0", f"count={cnt_base}")

    cnt_pub = scalar("ADMIN", """
SELECT COUNT(*) FROM dba_tab_privs
 WHERE owner IN ('JF_DATA','JF_SEC','JF_API')
   AND grantee = 'PUBLIC';
""")
    record("S2 zero PUBLIC grants on spike schemas", cnt_pub == "0", f"count={cnt_pub}")

    cnt_sys = scalar("ADMIN", f"""
SELECT COUNT(*) FROM dba_sys_privs
 WHERE grantee IN ('JF_DATA','JF_SEC','JF_API',{runtime_roles_users})
   AND (privilege LIKE '%ANY%' OR privilege IN ('EXEMPT ACCESS POLICY','DBA'));
""")
    record("S2 zero ANY/DBA/EXEMPT ACCESS POLICY sys privs", cnt_sys == "0", f"count={cnt_sys}")

    cnt_role = scalar("ADMIN", f"""
SELECT COUNT(*) FROM dba_role_privs
 WHERE grantee IN ('JF_DATA','JF_SEC','JF_API',{runtime_roles_users})
   AND granted_role IN ('DBA','RESOURCE','EXP_FULL_DATABASE','IMP_FULL_DATABASE');
""")
    record("S2 zero DBA/broad role grants", cnt_role == "0", f"count={cnt_role}")


# ==============================================================================
# Suite 3: VPD + package RLS isolation
# ==============================================================================
def list_cases_as(user: str) -> Tuple[str, str, str]:
    out = run(user, """
DECLARE
  v_tot NUMBER; v_cnt NUMBER;
  v_ids jf_api.jf_types.t_num_tab;
  v_refs jf_api.jf_types.t_vc2_tab;
  v_titles jf_api.jf_types.t_vc2_tab;
  v_regs jf_api.jf_types.t_vc2_tab;
  v_stats jf_api.jf_types.t_vc2_tab;
  v_vers jf_api.jf_types.t_num_tab;
  v_list VARCHAR2(400) := '';
BEGIN
  jf_api.jf_spike_api.list_cases_page(1, 25, v_tot, v_cnt, v_ids, v_refs, v_titles, v_regs, v_stats, v_vers);
  FOR i IN 1..v_cnt LOOP
    v_list := v_list || CASE WHEN i > 1 THEN ',' ELSE '' END || v_ids(i);
  END LOOP;
  DBMS_OUTPUT.PUT_LINE('RES|' || v_tot || '|' || v_cnt || '|' || v_list);
END;
/
""")
    m = re.search(r"RES\|(\d+)\|(\d+)\|([0-9,]*)", out)
    if not m:
        return ("ERR", "ERR", out.strip()[:120])
    return m.group(1), m.group(2), m.group(3)


def suite_3_rls_isolation() -> None:
    tot, cnt, ids = list_cases_as("JF_N_CROWN_A")
    record("S3 JF_N_CROWN_A sees case 1001 only", (tot, cnt, ids) == ("1", "1", "1001"),
           f"tot={tot} cnt={cnt} ids={ids}")

    tot, cnt, ids = list_cases_as("JF_C_CROWN_A")
    record("S3 JF_C_CROWN_A sees case 2001 only", (tot, cnt, ids) == ("1", "1", "2001"),
           f"tot={tot} cnt={cnt} ids={ids}")

    tot, cnt, ids = list_cases_as("JF_N_CROWN_B")
    record("S3 JF_N_CROWN_B sees 0 cases", (tot, cnt, ids) == ("0", "0", ""),
           f"tot={tot} cnt={cnt} ids={ids}")

    tot, cnt, ids = list_cases_as("JF_N_CROWN_SUP")
    record("S3 JF_N_CROWN_SUP has no blanket case list", (tot, cnt, ids) == ("0", "0", ""),
           f"tot={tot} cnt={cnt} ids={ids}")

    # Positive detail check for JF_N_CROWN_A on 1001
    out = run("JF_N_CROWN_A", """
DECLARE
  v_ref VARCHAR2(40); v_t VARCHAR2(200); v_r VARCHAR2(20); v_s VARCHAR2(30);
  v_v NUMBER; v_st VARCHAR2(200); v_ss VARCHAR2(100); v_tl VARCHAR2(32000);
BEGIN
  jf_api.jf_spike_api.get_case_detail(1001, v_ref, v_t, v_r, v_s, v_v, v_st, v_ss, v_tl);
  DBMS_OUTPUT.PUT_LINE('DETAIL|' || v_ref || '|' || v_r || '|TL=' || NVL(LENGTH(v_tl), 0));
END;
/
""")
    record("S3 JF_N_CROWN_A detail for 1001 succeeds with timeline",
           "DETAIL|JF-SPIKE-N1|NORTH|" in out and "TL=0" not in out,
           out.strip().splitlines()[-1] if out.strip() else "empty")

    # Negative detail check for JF_N_CROWN_SUP on 1001 (no blanket P3/P4 access)
    out = run("JF_N_CROWN_SUP", """
DECLARE
  v_ref VARCHAR2(40); v_t VARCHAR2(200); v_r VARCHAR2(20); v_s VARCHAR2(30);
  v_v NUMBER; v_st VARCHAR2(200); v_ss VARCHAR2(100); v_tl VARCHAR2(32000);
BEGIN
  jf_api.jf_spike_api.get_case_detail(1001, v_ref, v_t, v_r, v_s, v_v, v_st, v_ss, v_tl);
END;
/
""")
    record("S3 JF_N_CROWN_SUP denied blanket GET_CASE_DETAIL(1001)",
           "ORA-20100" in out, extract_ora_20100_line(out))


# ==============================================================================
# Suite 4: Uniform byte-for-byte ORA-20100 equivalence + audit rule-ID check
# ==============================================================================
def suite_4_uniform_denial() -> None:
    def detail_err(user: str, case_id: int) -> str:
        out = run(user, f"""
DECLARE
  v_ref VARCHAR2(40); v_t VARCHAR2(200); v_r VARCHAR2(20); v_s VARCHAR2(30);
  v_v NUMBER; v_st VARCHAR2(200); v_ss VARCHAR2(100); v_tl VARCHAR2(32000);
BEGIN
  jf_api.jf_spike_api.get_case_detail({case_id}, v_ref, v_t, v_r, v_s, v_v, v_st, v_ss, v_tl);
END;
/
""")
        return extract_ora_20100_line(out)

    err_inacc = detail_err("JF_N_CROWN_B", 1001)
    err_missing = detail_err("JF_N_CROWN_B", 999999)
    record("S4 byte-for-byte identical ORA-20100 (inaccessible 1001 vs nonexistent 999999)",
           bool(err_inacc) and err_inacc == err_missing,
           f"inacc='{err_inacc}' missing='{err_missing}'")

    # Internal audit must record both denial rows with rule_id JF-SEC-003
    audit_cnt = scalar("ADMIN", """
SELECT COUNT(*) FROM jf_sec.jf_access_audit_event
 WHERE actor_username = 'JF_N_CROWN_B'
   AND case_id IN (1001, 999999)
   AND rule_id = 'JF-SEC-003'
   AND outcome = 'DENY';
""")
    record("S4 internal audit logs JF-SEC-003 denials for both probes",
           audit_cnt.isdigit() and int(audit_cnt) >= 2, f"count={audit_cnt}")

    # Allowlisted action negative test (JF-SEC-013)
    out = run("JF_N_CROWN_A", """
DECLARE v_msg VARCHAR2(100);
BEGIN
  jf_api.jf_spike_api.handle_ui_action(1001, 'DROP_TABLE', NULL, v_msg);
END;
/
""")
    record("S4 unallowlisted UI action rejected with ORA-20100",
           extract_ora_20100_line(out) == err_inacc, extract_ora_20100_line(out))


# ==============================================================================
# Suite 5: Rollback, commit, and optimistic locking (ORA-20135)
# ==============================================================================
def suite_5_transactions_and_locking() -> None:
    orig_title, orig_ver = get_case_state(1001)

    # Explicit rollback leaves DB unchanged (proves no COMMIT inside package!)
    out_rb = run("JF_N_CROWN_A", f"""
DECLARE v_nv NUMBER; v_corr VARCHAR2(32);
BEGIN
  jf_api.jf_spike_api.update_case_title(1001, {orig_ver}, 'SHOULD_ROLL_BACK', v_nv, v_corr);
  DBMS_OUTPUT.PUT_LINE('NEWVER|' || v_nv);
END;
/
ROLLBACK;
""")
    after_rb_title, after_rb_ver = get_case_state(1001)
    record("S5 explicit rollback leaves title and version unchanged",
           f"NEWVER|{int(orig_ver)+1}" in out_rb and after_rb_title == orig_title and after_rb_ver == orig_ver,
           f"title='{after_rb_title}' ver={after_rb_ver}")

    # Stale version rejected with ORA-20135
    out_stale = run("JF_N_CROWN_A", f"""
DECLARE v_nv NUMBER; v_corr VARCHAR2(32);
BEGIN
  jf_api.jf_spike_api.update_case_title(1001, {int(orig_ver) + 99}, 'STALE_WRITE', v_nv, v_corr);
END;
/
ROLLBACK;
""")
    record("S5 stale version rejected with ORA-20135 (JF-TXN-002)",
           "ORA-20135" in out_stale, f"errors={errors(out_stale)}")

    # Commit updates version and persists title
    new_title = f"Updated Title v{int(orig_ver) + 1}"
    out_ok = run("JF_N_CROWN_A", f"""
DECLARE v_nv NUMBER; v_corr VARCHAR2(32);
BEGIN
  jf_api.jf_spike_api.update_case_title(1001, {orig_ver}, '{new_title}', v_nv, v_corr);
  DBMS_OUTPUT.PUT_LINE('COMMITTED|' || v_nv);
END;
/
COMMIT;
""")
    after_title, after_ver = get_case_state(1001)
    record("S5 commit persists title and increments version",
           f"COMMITTED|{int(orig_ver)+1}" in out_ok and after_title == new_title and int(after_ver) == int(orig_ver) + 1,
           f"title='{after_title}' ver={after_ver}")


# ==============================================================================
# Suite 6: Real 2-session concurrent revocation vs mutation race
# ==============================================================================
def suite_6_concurrent_revocation_race() -> None:
    before_title, before_ver = get_case_state(1001)
    audit_before = int(scalar("ADMIN", """
SELECT COUNT(*) FROM jf_sec.jf_access_audit_event
 WHERE actor_username = 'JF_N_CROWN_A' AND rule_id = 'JF-SEC-006' AND outcome = 'DENY';
"""))

    s2_ready = threading.Event()

    def session_1_revoke() -> Tuple[float, str]:
        t0 = time.monotonic()
        s2_ready.set()
        out = run("JF_N_CROWN_SUP", """
BEGIN
  jf_api.jf_sec_admin_api.revoke_case_assignment('JF_N_CROWN_A', 1001, 'Spike race test');
  DBMS_SESSION.SLEEP(2.5);
  COMMIT;
  DBMS_OUTPUT.PUT_LINE('S1_DONE');
END;
/
""", timeout=30)
        return time.monotonic() - t0, out

    def session_2_mutate() -> Tuple[float, str]:
        s2_ready.wait()
        time.sleep(0.5)
        t0 = time.monotonic()
        out = run("JF_N_CROWN_A", f"""
DECLARE v_nv NUMBER; v_corr VARCHAR2(32);
BEGIN
  jf_api.jf_spike_api.update_case_title(1001, {before_ver}, 'RACE_SHOULD_FAIL', v_nv, v_corr);
  COMMIT;
END;
/
ROLLBACK;
""", timeout=30)
        return time.monotonic() - t0, out

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(session_1_revoke)
        f2 = pool.submit(session_2_mutate)
        d1, out1 = f1.result()
        d2, out2 = f2.result()

    audit_after = int(scalar("ADMIN", """
SELECT COUNT(*) FROM jf_sec.jf_access_audit_event
 WHERE actor_username = 'JF_N_CROWN_A' AND rule_id = 'JF-SEC-006' AND outcome = 'DENY';
"""))

    # Restore assignment for clean post-test state, then read state via API
    out_rest = run("JF_N_CROWN_SUP", """
BEGIN
  jf_api.jf_sec_admin_api.restore_case_assignment('JF_N_CROWN_A', 1001);
  COMMIT;
  DBMS_OUTPUT.PUT_LINE('RESTORED');
END;
/
""")
    after_title, after_ver = get_case_state(1001)

    ok = (
        "S1_DONE" in out1
        and d2 >= 1.5
        and "ORA-20100" in out2
        and after_title == before_title
        and after_ver == before_ver
        and audit_after > audit_before
    )
    record("S6 2-session revoke vs mutate race (wait >= 1.5s, ORA-20100, JF-SEC-006)",
           ok,
           f"s1={d1:.2f}s s2={d2:.2f}s s2_errs={errors(out2)} title_unchanged={after_title == before_title} ver_unchanged={after_ver == before_ver} audit_delta={audit_after - audit_before}")
    record("S6 assignment restored cleanly", "RESTORED" in out_rest, out_rest.strip().splitlines()[-1] if out_rest.strip() else "")


# ==============================================================================
# Suite 7: Trusted job-claim report isolation
# ==============================================================================
def suite_7_report_job_isolation() -> None:
    # Positive end-to-end flow: CREATE_JOB -> CLAIM_JOB -> GET_CLAIMED_ROWS -> COMPLETE_JOB -> GET_OUTPUT_META
    out_create = run("JF_N_CROWN_A", """
DECLARE v_job NUMBER;
BEGIN
  jf_api.jf_report_api.create_job('CASE_SUMMARY', 900, v_job);
  COMMIT;
  DBMS_OUTPUT.PUT_LINE('JOB|' || v_job);
END;
/
""")
    m = re.search(r"JOB\|(\d+)", out_create)
    job_id = int(m.group(1)) if m else 0
    record("S7 positive: JF_N_CROWN_A creates job", job_id > 0, f"job_id={job_id}")

    out_claim = run("JF_REPORT_SVC", f"""
DECLARE v_tok VARCHAR2(64);
BEGIN
  jf_api.jf_report_api.claim_job({job_id}, v_tok);
  COMMIT;
  DBMS_OUTPUT.PUT_LINE('TOK|' || v_tok);
END;
/
""")
    mt = re.search(r"TOK\|([0-9a-fA-F]{32})", out_claim)
    token = mt.group(1) if mt else ""
    record("S7 positive: JF_REPORT_SVC claims job and receives token", bool(token),
           f"tok_len={len(token)} errs={errors(out_claim)}")

    # Verify VPD context is cleared after CLAIM_JOB!
    out_rows = run("JF_REPORT_SVC", f"""
SELECT COUNT(*) || '|' || LISTAGG(case_id, ',') WITHIN GROUP (ORDER BY seq_no)
  FROM TABLE(jf_api.jf_report_api.get_claimed_rows({job_id}, '{token}'));
""")
    record("S7 positive: GET_CLAIMED_ROWS returns only authorized case 1001",
           "1|1001" in out_rows, out_rows.strip())

    # Negative (2a): wrong token returns 0 rows
    cnt_wrong = scalar("JF_REPORT_SVC", f"""
SELECT COUNT(*) FROM TABLE(jf_api.jf_report_api.get_claimed_rows({job_id}, '00000000000000000000000000000000'));
""")
    record("S7 negative: wrong claim token returns 0 rows", cnt_wrong == "0", f"rows={cnt_wrong}")

    # Complete job
    out_comp = run("JF_REPORT_SVC", f"""
BEGIN
  jf_api.jf_report_api.complete_job({job_id}, '{token}', 'deadbeefcafebabe');
  COMMIT;
  DBMS_OUTPUT.PUT_LINE('COMPLETED');
END;
/
""")
    record("S7 positive: JF_REPORT_SVC completes job", "COMPLETED" in out_comp, f"errs={errors(out_comp)}")

    # Negative (2b): reused token after COMPLETE_JOB returns 0 rows
    cnt_reuse = scalar("JF_REPORT_SVC", f"""
SELECT COUNT(*) FROM TABLE(jf_api.jf_report_api.get_claimed_rows({job_id}, '{token}'));
""")
    record("S7 negative: reused token after COMPLETE_JOB returns 0 rows", cnt_reuse == "0", f"rows={cnt_reuse}")

    # Positive: requester GET_OUTPUT_META succeeds
    out_meta = run("JF_N_CROWN_A", f"""
DECLARE v_s VARCHAR2(20); v_c NUMBER; v_h VARCHAR2(128);
BEGIN
  jf_api.jf_report_api.get_output_meta({job_id}, v_s, v_c, v_h);
  DBMS_OUTPUT.PUT_LINE('META|' || v_s || '|' || v_c || '|' || v_h);
END;
/
""")
    record("S7 positive: requester GET_OUTPUT_META succeeds",
           "META|COMPLETED|1|deadbeefcafebabe" in out_meta, out_meta.strip())

    # Negative (1): worker cannot CREATE_JOB
    out_wcreate = run("JF_REPORT_SVC", """
DECLARE v_job NUMBER;
BEGIN
  jf_api.jf_report_api.create_job('CASE_SUMMARY', 900, v_job);
  COMMIT;
END;
/
ROLLBACK;
""")
    record("S7 negative: JF_REPORT_SVC cannot CREATE_JOB (ORA-20100)",
           "ORA-20100" in out_wcreate, extract_ora_20100_line(out_wcreate))

    # Negative (3): other user GET_OUTPUT_META denied
    out_other = run("JF_C_CROWN_A", f"""
DECLARE v_s VARCHAR2(20); v_c NUMBER; v_h VARCHAR2(128);
BEGIN
  jf_api.jf_report_api.get_output_meta({job_id}, v_s, v_c, v_h);
END;
/
""")
    record("S7 negative: other user GET_OUTPUT_META denied (ORA-20100)",
           "ORA-20100" in out_other, extract_ora_20100_line(out_other))

    # Negative (4): revoked requester denied at CLAIM_JOB & GET_OUTPUT_META
    out_j2 = run("JF_N_CROWN_A", """
DECLARE v_job NUMBER;
BEGIN
  jf_api.jf_report_api.create_job('CASE_SUMMARY', 900, v_job);
  COMMIT;
  DBMS_OUTPUT.PUT_LINE('JOB2|' || v_job);
END;
/
""")
    job2 = int(re.search(r"JOB2\|(\d+)", out_j2).group(1))
    run("JF_N_CROWN_SUP", "BEGIN jf_api.jf_sec_admin_api.revoke_case_assignment('JF_N_CROWN_A', 1001, 'rpt revoke test'); COMMIT; END;\n/")

    out_claim_rev = run("JF_REPORT_SVC", f"""
DECLARE v_tok VARCHAR2(64);
BEGIN
  jf_api.jf_report_api.claim_job({job2}, v_tok);
  COMMIT;
END;
/
ROLLBACK;
""")
    out_meta_rev = run("JF_N_CROWN_A", f"""
DECLARE v_s VARCHAR2(20); v_c NUMBER; v_h VARCHAR2(128);
BEGIN
  jf_api.jf_report_api.get_output_meta({job_id}, v_s, v_c, v_h);
END;
/
""")
    run("JF_N_CROWN_SUP", "BEGIN jf_api.jf_sec_admin_api.restore_case_assignment('JF_N_CROWN_A', 1001); COMMIT; END;\n/")
    record("S7 negative: revoked requester denied at CLAIM_JOB (ORA-20100)",
           "ORA-20100" in out_claim_rev, extract_ora_20100_line(out_claim_rev))
    record("S7 negative: revoked requester denied at GET_OUTPUT_META (ORA-20100)",
           "ORA-20100" in out_meta_rev, extract_ora_20100_line(out_meta_rev))

    # Negative (5): expired job denied at CLAIM_JOB & GET_OUTPUT_META
    out_j3 = run("JF_N_CROWN_A", """
DECLARE v_job NUMBER;
BEGIN
  jf_api.jf_report_api.create_job('CASE_SUMMARY', 1, v_job);
  COMMIT;
  DBMS_OUTPUT.PUT_LINE('JOB3|' || v_job);
END;
/
""")
    job3 = int(re.search(r"JOB3\|(\d+)", out_j3).group(1))
    time.sleep(1.5)
    out_claim_exp = run("JF_REPORT_SVC", f"""
DECLARE v_tok VARCHAR2(64);
BEGIN
  jf_api.jf_report_api.claim_job({job3}, v_tok);
  COMMIT;
END;
/
ROLLBACK;
""")
    out_meta_exp = run("JF_N_CROWN_A", f"""
DECLARE v_s VARCHAR2(20); v_c NUMBER; v_h VARCHAR2(128);
BEGIN
  jf_api.jf_report_api.get_output_meta({job3}, v_s, v_c, v_h);
END;
/
""")
    record("S7 negative: expired job denied at CLAIM_JOB (ORA-20100)",
           "ORA-20100" in out_claim_exp, extract_ora_20100_line(out_claim_exp))
    record("S7 negative: expired job denied at GET_OUTPUT_META (ORA-20100)",
           "ORA-20100" in out_meta_exp, extract_ora_20100_line(out_meta_exp))


def main() -> int:
    print("=== JusticeFlow Wave 2 DB Spike Test Suite ===")
    suite_1_direct_table_denied()
    suite_2_privilege_audit()
    suite_3_rls_isolation()
    suite_4_uniform_denial()
    suite_5_transactions_and_locking()
    suite_6_concurrent_revocation_race()
    suite_7_report_job_isolation()
    print(f"\nSUMMARY: {PASS_COUNT} passed, {FAIL_COUNT} failed")
    return 0 if FAIL_COUNT == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
