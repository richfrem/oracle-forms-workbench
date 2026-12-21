#!/usr/bin/env python3
"""
db_tests.py (CLI)
=====================================

Purpose:
    Wave 4 database test suite for JusticeFlow on live Oracle AI Database 26ai Free
    (oracle23ai-lite, FREEPDB1). Tests all DB-enforced rules in justiceflow-rules.json
    using real named runtime accounts (JF_N_POL_A .. JF_REPORT_SVC, JF_BUILD).

Usage Examples:
    python3 examples/justiceflow/tests/db_tests.py
    python3 examples/justiceflow/tests/db_tests.py -k report
    python3 examples/justiceflow/tests/db_tests.py --json "$OFW_WORK_DIR/justiceflow/test-results/jf-db.json"

Output / exit codes:
    One PASS/FAIL line per test with its rule IDs and a summary.
    0 = all passed, 1 = any test failed.
    All tests either rollback or restore/cleanup any temporary state they touch.
"""

import argparse
import json
import re
import sys
import time
from pathlib import Path
from typing import Callable, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = REPO_ROOT / "plugins/oracle-forms/.apm/skills/working-with-oracle-database-objects/scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from oracle_session import Target, exec_sqlplus, load_settings  # noqa: E402

SETTINGS = load_settings()
CONTAINER = SETTINGS.get("OFW_DB_CONTAINER", "oracle23ai-lite")
CONNECT = f"localhost/{SETTINGS.get('DB_SERVICE') or 'FREEPDB1'}"
HEAD = (
    "SET HEADING OFF FEEDBACK OFF PAGESIZE 0 LINESIZE 32767 TRIMSPOOL ON "
    "TAB OFF ECHO OFF VERIFY OFF SERVEROUTPUT ON SIZE UNLIMITED\n"
    "WHENEVER SQLERROR CONTINUE\n"
)

PUBLIC_DENIED_CODE = "ORA-20100"
PUBLIC_DENIED_MSG = "JF-ACCESS-DENIED: Resource not found or access not authorized"

ADMIN_USER = SETTINGS.get("DB_USER", "SYSTEM")
ADMIN_PWD = SETTINGS.get("DB_PASSWORD") or SETTINGS.get("ORACLE_PWD") or ""
TEST_PWD = SETTINGS.get("JFLOW_TEST_PASSWORD") or ""
BUILD_PWD = SETTINGS.get("JFLOW_BUILD_PASSWORD") or ""
SECRETS = [s for s in (ADMIN_PWD, TEST_PWD, BUILD_PWD) if s]


def target(user: str) -> Target:
    u = user.upper()
    if u == "ADMIN":
        return Target(CONTAINER, "exec sqlplus -s -L /nolog\n", CONNECT, ADMIN_USER, ADMIN_PWD)
    if u == "JF_BUILD":
        return Target(CONTAINER, "exec sqlplus -s -L /nolog\n", CONNECT, u, BUILD_PWD)
    return Target(CONTAINER, "exec sqlplus -s -L /nolog\n", CONNECT, u, TEST_PWD)


# Per-run tag: committed fixtures (investigation refs, idempotency keys) must not collide on a re-run.
RUN_TAG = format(int(time.time()) % 10**7, 'd')


def run(user: str, sql: str, timeout: int = 60) -> str:
    sql = sql.replace('@@', RUN_TAG)
    norm = re.sub(r";[ \t]*/[ \t]*$", ";\n/", sql, flags=re.MULTILINE)
    _rc, out = exec_sqlplus(target(user), HEAD + norm + "\nEXIT 0;\n", secrets=SECRETS, timeout=timeout)
    return out


def scalar(user: str, query: str) -> str:
    out = run(user, query.rstrip(";") + ";")
    lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
    return lines[-1] if lines else ""


def errors(out: str) -> List[str]:
    return re.findall(r"(ORA-\d{5}|PLS-\d{5})", out)


def expect_error(user: str, plsql: str, codes: str, text: str = "") -> Tuple[bool, str]:
    out = run(user, plsql + "\nROLLBACK;")
    found = errors(out)
    ok_code = any(c in found for c in codes.split("|"))
    ok_text = (not text) or (text in out)
    ok = ok_code and ok_text
    if ok:
        return True, f"denied with {found}"
    return False, f"expected {codes} {text!r}, got {found or 'no error'} | {out.strip()[:220]}"


def expect_ok(user: str, plsql: str, marker: str = "OK:") -> Tuple[bool, str]:
    out = run(user, plsql)
    found = errors(out)
    if found:
        return False, f"unexpected error {found} | {out.strip()[:220]}"
    if marker and marker not in out:
        return False, f"missing marker {marker!r} | {out.strip()[:220]}"
    lines = [ln.strip() for ln in out.splitlines() if marker in ln]
    return True, lines[-1] if lines else "ok"


def expect_public_denied(user: str, plsql: str) -> Tuple[bool, str]:
    return expect_error(user, plsql, PUBLIC_DENIED_CODE, PUBLIC_DENIED_MSG)


def check_audit_rule(rule_id: str, actor: str, outcome: str = "DENY") -> bool:
    cnt = scalar(
        "ADMIN",
        f"""SELECT COUNT(*) FROM jf_sec.jf_access_audit_event
             WHERE actor_username = '{actor.upper()}'
               AND rule_id = '{rule_id}'
               AND outcome_code = '{outcome}'""",
    )
    try:
        return int(cnt) > 0
    except ValueError:
        return False


# =========================================================================
# Registry of tests
# =========================================================================
TESTS: List[Tuple[str, List[str], Callable[[], Tuple[bool, str]]]] = []


def test(name: str, rules: List[str]):
    def wrap(fn: Callable[[], Tuple[bool, str]]):
        TESTS.append((name, rules, fn))
        return fn
    return wrap


# =========================================================================
# 1. Security Baseline (JF-SEC-001 .. JF-SEC-015)
# =========================================================================

@test("db_no_direct_table_grants", ["JF-SEC-001"])
def _t_sec_001_grants() -> Tuple[bool, str]:
    bad_tab = scalar(
        "ADMIN",
        """SELECT COUNT(*) FROM dba_tab_privs
            WHERE owner IN ('JF_DATA','JF_SEC')
              AND (grantee LIKE 'JFR\\_%' ESCAPE '\\'
                   OR (grantee LIKE 'JF\\_%' ESCAPE '\\'
                       AND grantee NOT IN ('JF_DATA','JF_SEC','JF_API','JF_VERIFY_V')))""",
    )
    bad_pub = scalar(
        "ADMIN",
        "SELECT COUNT(*) FROM dba_tab_privs WHERE owner IN ('JF_DATA','JF_SEC','JF_API') AND grantee = 'PUBLIC'",
    )
    bad_sys = scalar(
        "ADMIN",
        """SELECT COUNT(*) FROM dba_sys_privs
            WHERE (grantee LIKE 'JF\\_%' ESCAPE '\\' OR grantee LIKE 'JFR\\_%' ESCAPE '\\')
              AND (privilege LIKE '%ANY%' OR privilege = 'EXEMPT ACCESS POLICY')""",
    )
    bad_dba = scalar(
        "ADMIN",
        """SELECT COUNT(*) FROM dba_role_privs
            WHERE (grantee LIKE 'JF\\_%' ESCAPE '\\' OR grantee LIKE 'JFR\\_%' ESCAPE '\\')
              AND granted_role IN ('DBA','EXP_FULL_DATABASE','IMP_FULL_DATABASE')""",
    )
    ok1, d1 = expect_error(
        "JF_N_POL_A",
        "SELECT COUNT(*) FROM jf_data.jf_prosecution_case;",
        "ORA-00942|ORA-01031",
    )
    ok2, d2 = expect_error(
        "JF_BUILD",
        "SELECT COUNT(*) FROM jf_data.jf_police_report;",
        "ORA-00942|ORA-01031",
    )
    ok = bad_tab == "0" and bad_pub == "0" and bad_sys == "0" and bad_dba == "0" and ok1 and ok2
    return ok, f"bad_tab={bad_tab} pub={bad_pub} any_sys={bad_sys} dba={bad_dba} pol={d1} build={d2}"


@test("db_audit_table_lockdown", ["JF-SEC-001", "JF-SEC-014"])
def _t_sec_014_audit_lockdown() -> Tuple[bool, str]:
    ok_dml, d_dml = expect_error(
        "JF_N_AUDITOR",
        "UPDATE jf_sec.jf_business_audit_event SET outcome_code='TAMPER' WHERE audit_id=1;",
        "ORA-00942|ORA-01031|ORA-41900",
    )
    ok_trig, d_trig = expect_error(
        "ADMIN",
        "DELETE FROM jf_sec.jf_business_audit_event WHERE audit_id=1;",
        "ORA-20914|ORA-20114",
    )
    ok_qry, d_qry = expect_ok(
        "JF_N_AUDITOR",
        """DECLARE
             v_tot NUMBER; v_cnt NUMBER;
             v_ids jf_api.jf_types.t_num_tab; v_cor jf_api.jf_types.t_vc2_tab;
             v_ops jf_api.jf_types.t_vc2_tab; v_out jf_api.jf_types.t_vc2_tab;
             v_rul jf_api.jf_types.t_vc2_tab;
           BEGIN
             jf_api.jf_audit_query_api.list_scoped_audit_page(1, 10, v_tot, v_cnt, v_ids, v_cor, v_ops, v_out, v_rul);
             DBMS_OUTPUT.PUT_LINE('OK:total=' || v_tot || ' rows=' || v_cnt);
           END;
           /""",
    )
    return (ok_dml and ok_trig and ok_qry), f"dml={d_dml} trig={d_trig} qry={d_qry}"


@test("db_session_identity_trusted", ["JF-SEC-002"])
def _t_sec_002_identity() -> Tuple[bool, str]:
    # Attempt to spoof CLIENT_IDENTIFIER and verify SESSION_USER still wins.
    return expect_ok(
        "JF_N_POL_A",
        """DECLARE
             v_nm VARCHAR2(200); v_rl VARCHAR2(200); v_rg VARCHAR2(60);
             v_un VARCHAR2(60); v_lc VARCHAR2(60); v_nv VARCHAR2(500);
           BEGIN
             DBMS_SESSION.SET_IDENTIFIER('JF_N_CROWN_SUP');
             jf_api.jf_session_api.get_session_context(v_nm, v_rl, v_rg, v_un, v_lc, v_nv);
             IF INSTR(v_rl, 'JFR_POLICE') = 0 OR INSTR(v_rl, 'JFR_CROWN_SUP') > 0 THEN
               RAISE_APPLICATION_ERROR(-20999, 'IDENTITY_SPOOFED:' || v_rl);
             END IF;
             DBMS_OUTPUT.PUT_LINE('OK:roles=' || v_rl || ' region=' || v_rg || ' unit=' || v_un);
           END;
           /""",
    )


@test("db_inactive_principal_fails_closed", ["JF-SEC-002"])
def _t_sec_002_inactive() -> Tuple[bool, str]:
    # JF_BUILD is not in JF_APP_PRINCIPAL, so session API must fail closed.
    return expect_public_denied(
        "JF_BUILD",
        """DECLARE
             v_nm VARCHAR2(200); v_rl VARCHAR2(200); v_rg VARCHAR2(60);
             v_un VARCHAR2(60); v_lc VARCHAR2(60); v_nv VARCHAR2(500);
           BEGIN
             jf_api.jf_session_api.get_session_context(v_nm, v_rl, v_rg, v_un, v_lc, v_nv);
           END;
           /""",
    )


@test("db_unit_scope_isolation", ["JF-SEC-003", "JF-POL-001"])
def _t_sec_003_unit() -> Tuple[bool, str]:
    # JF_N_POL_B (unit B) cannot access JF_N_POL_A's (unit A) released receipts or draft.
    return expect_public_denied(
        "JF_N_POL_B",
        """DECLARE
             v_cnt NUMBER; v_ev VARCHAR2(100);
           BEGIN
             jf_api.jf_police_api.get_released_receipts('JF-DEMO-001', v_cnt, v_ev);
           END;
           /""",
    )


@test("db_region_scope_isolation", ["JF-SEC-003"])
def _t_sec_003_region() -> Tuple[bool, str]:
    # Coast Crown counsel cannot see North case JF-DEMO-001 (id=1).
    ok_det, d_det = expect_public_denied(
        "JF_C_CROWN_A",
        """DECLARE
             v_c VARCHAR2(60); v_a VARCHAR2(40); v_p VARCHAR2(40);
             v_t VARCHAR2(10); v_n VARCHAR2(4000); v_v NUMBER;
           BEGIN
             jf_api.jf_crown_api.get_assessment_view(1, v_c, v_a, v_p, v_t, v_n, v_v);
           END;
           /""",
    )
    ok_q, d_q = expect_ok(
        "JF_C_CROWN_A",
        """DECLARE
             v_tot NUMBER; v_cnt NUMBER;
             v_ids jf_api.jf_types.t_num_tab; v_cor jf_api.jf_types.t_vc2_tab;
             v_tit jf_api.jf_types.t_vc2_tab; v_st jf_api.jf_types.t_vc2_tab;
             v_tr jf_api.jf_types.t_vc2_tab; v_vr jf_api.jf_types.t_num_tab;
           BEGIN
             jf_api.jf_queue_api.list_work_queue_page(1, 50, v_tot, v_cnt, v_ids, v_cor, v_tit, v_st, v_tr, v_vr);
             FOR i IN 1..v_cnt LOOP
               IF v_cor(i) = 'JF-DEMO-001' THEN
                 RAISE_APPLICATION_ERROR(-20999, 'NORTH_CASE_LEAKED');
               END IF;
             END LOOP;
             DBMS_OUTPUT.PUT_LINE('OK:coast_total=' || v_tot);
           END;
           /""",
    )
    return (ok_det and ok_q), f"det={d_det} q={d_q}"


@test("db_same_region_unassigned_denied", ["JF-SEC-004"])
def _t_sec_004_unassigned() -> Tuple[bool, str]:
    ok, d = expect_public_denied(
        "JF_N_CROWN_B",
        """DECLARE
             v_c VARCHAR2(60); v_a VARCHAR2(40); v_p VARCHAR2(40);
             v_t VARCHAR2(10); v_n VARCHAR2(4000); v_v NUMBER;
           BEGIN
             jf_api.jf_crown_api.get_assessment_view(1, v_c, v_a, v_p, v_t, v_n, v_v);
           END;
           /""",
    )
    audited = check_audit_rule("JF-SEC-004", "JF_N_CROWN_B")
    return (ok and audited), f"{d} audited={audited}"


@test("db_uniform_public_denial", ["JF-SEC-003", "JF-SEC-008"])
def _t_sec_003_uniform() -> Tuple[bool, str]:
    def get_err(cid: int) -> str:
        out = run(
            "JF_N_CROWN_B",
            f"""DECLARE
                  v_c VARCHAR2(60); v_a VARCHAR2(40); v_p VARCHAR2(40);
                  v_t VARCHAR2(10); v_n VARCHAR2(4000); v_v NUMBER;
                BEGIN
                  jf_api.jf_crown_api.get_assessment_view({cid}, v_c, v_a, v_p, v_t, v_n, v_v);
                END;
                /""",
        )
        m = re.search(r"(ORA-20100: [^\n]+)", out)
        return m.group(1).strip() if m else out.strip()[:120]

    e_sealed = get_err(5)
    e_missing = get_err(999999)
    ok = (e_sealed == e_missing) and (PUBLIC_DENIED_CODE in e_sealed)
    return ok, f"sealed={e_sealed!r} missing={e_missing!r}"


@test("db_crown_sup_no_blanket_p3", ["JF-SEC-004"])
def _t_sec_004_sup_p3() -> Tuple[bool, str]:
    # Fixture 3 is P3 in PREPARATION (NOT REVIEW_REQUIRED), so CROWN_SUP must be denied ad-hoc read.
    return expect_public_denied(
        "JF_N_CROWN_SUP",
        """DECLARE
             v_c VARCHAR2(60); v_a VARCHAR2(40); v_p VARCHAR2(40);
             v_t VARCHAR2(10); v_n VARCHAR2(4000); v_v NUMBER;
           BEGIN
             jf_api.jf_crown_api.get_assessment_view(3, v_c, v_a, v_p, v_t, v_n, v_v);
           END;
           /""",
    )


@test("db_sealed_p4_access_and_sup_denied", ["JF-SEC-005"])
def _t_sec_005_p4() -> Tuple[bool, str]:
    ok_a, d_a = expect_public_denied(
        "JF_N_CROWN_A",
        """DECLARE v_b BLOB; v_m VARCHAR2(80); v_n VARCHAR2(180);
           BEGIN jf_api.jf_document_api.download_document(5, v_b, v_m, v_n); END; /""",
    )
    ok_sup, d_sup = expect_public_denied(
        "JF_N_CROWN_SUP",
        """DECLARE v_b BLOB; v_m VARCHAR2(80); v_n VARCHAR2(180);
           BEGIN jf_api.jf_document_api.download_document(5, v_b, v_m, v_n); END; /""",
    )
    ok_gr, d_gr = expect_ok(
        "JF_N_SEALED_COUNSEL",
        """DECLARE v_b BLOB; v_m VARCHAR2(80); v_n VARCHAR2(180);
           BEGIN
             jf_api.jf_document_api.download_document(5, v_b, v_m, v_n);
             DBMS_OUTPUT.PUT_LINE('OK:bytes=' || DBMS_LOB.GETLENGTH(v_b) || ' name=' || v_n);
           END; /""",
    )
    return (ok_a and ok_sup and ok_gr), f"counsel_a={d_a} sup={d_sup} granted={d_gr}"


@test("db_expired_grant_denied", ["JF-SEC-006"])
def _t_sec_006_expired() -> Tuple[bool, str]:
    # Fixture 19 has an expired P4 grant for JF_N_CROWN_B (principal 8).
    return expect_public_denied(
        "JF_N_CROWN_B",
        """DECLARE v_b BLOB; v_m VARCHAR2(80); v_n VARCHAR2(180);
           BEGIN jf_api.jf_document_api.download_document(19, v_b, v_m, v_n); END; /""",
    )


@test("db_privileged_notes_isolated", ["JF-SEC-005", "JF-XCTX-005"])
def _t_sec_005_notes() -> Tuple[bool, str]:
    ok_pol, d_pol = expect_error(
        "JF_N_POL_A",
        """DECLARE v_c VARCHAR2(60); v_a VARCHAR2(40); v_p VARCHAR2(40);
                  v_t VARCHAR2(10); v_n VARCHAR2(4000); v_v NUMBER;
           BEGIN jf_api.jf_crown_api.get_assessment_view(1, v_c, v_a, v_p, v_t, v_n, v_v); END; /""",
        "PLS-00201|ORA-00904|ORA-20100",
    )
    ok_sch, d_sch = expect_ok(
        "JF_N_SCHED_A",
        """DECLARE
             v_str VARCHAR2(32000); v_cnt NUMBER;
             v_ids jf_api.jf_types.t_num_tab; v_lbl jf_api.jf_types.t_vc2_tab;
           BEGIN
             jf_api.jf_schedule_api.get_calendar_projection(
               TIMESTAMP '2026-12-21 00:00:00', TIMESTAMP '2026-12-22 00:00:00',
               v_str, v_ids, v_lbl, v_cnt);
             IF INSTR(NVL(v_str, ''), 'internal assessment note') > 0 THEN
               RAISE_APPLICATION_ERROR(-20999, 'CROWN_NOTE_LEAKED_IN_CALENDAR');
             END IF;
             DBMS_OUTPUT.PUT_LINE('OK:bookings=' || v_cnt);
           END; /""",
    )
    return (ok_pol and ok_sch), f"pol={d_pol} sch={d_sch}"


@test("db_admin_no_self_grant_or_content", ["JF-SEC-007"])
def _t_sec_007_admin() -> Tuple[bool, str]:
    # Access admin cannot approve seeded access request or call document API.
    ok_doc, d_doc = expect_error(
        "JF_N_ACCESS_ADMIN_A",
        """DECLARE v_b BLOB; v_m VARCHAR2(80); v_n VARCHAR2(180);
           BEGIN jf_api.jf_document_api.download_document(1, v_b, v_m, v_n); END; /""",
        "PLS-00201|ORA-00904|ORA-20100",
    )
    ok_self, d_self = expect_error(
        "JF_N_ACCESS_ADMIN_A",
        """DECLARE v_ver NUMBER;
           BEGIN jf_api.jf_access_admin_api.approve_role_change(1, 1, 'self approve test', v_ver); END; /""",
        "ORA-20100|ORA-20107",
    )
    ok_self_g, d_self_g = expect_error(
        "JF_N_ACCESS_ADMIN_A",
        """DECLARE v_gid NUMBER;
           BEGIN jf_api.jf_access_admin_api.grant_case_access(21, 'JF-DEMO-001', 'SEALED_NEED_TO_KNOW', 'P4', 1, 'self grant', v_gid); END; /""",
        "ORA-20100|ORA-20107",
    )
    return (ok_doc and ok_self and ok_self_g), f"doc={d_doc} self_role={d_self} self_grant={d_self_g}"


@test("db_cross_case_child_id_rejected", ["JF-SEC-008"])
def _t_sec_008_child() -> Tuple[bool, str]:
    # JF_N_CROWN_B probes document version belonging to unassigned/sealed case JF-DEMO-005.
    return expect_public_denied(
        "JF_N_CROWN_B",
        """DECLARE v_rid NUMBER;
           BEGIN jf_api.jf_document_api.release_document_version(5, 'COURT_REGISTRY', 'RELEASED_SUBSET', v_rid); END; /""",
    )


@test("db_no_self_approval", ["JF-SEC-009"])
def _t_sec_009_self_approve() -> Tuple[bool, str]:
    # JF_N_CROWN_A has no EXECUTE on jf_review_api -> fails at DB privilege layer.
    return expect_error(
        "JF_N_CROWN_A",
        """DECLARE v_id NUMBER;
           BEGIN jf_api.jf_review_api.approve_decision_version(1, 'self approve', v_id); END; /""",
        "PLS-00201|ORA-01031|ORA-20100|ORA-20109",
    )


@test("db_direct_plsql_handoff_internal_denied", ["JF-SEC-010", "JF-XCTX-005"])
def _t_sec_010_handoff() -> Tuple[bool, str]:
    ok_pol, d_pol = expect_error(
        "JF_N_POL_A",
        """DECLARE v_ev NUMBER; v_dh VARCHAR2(1);
           BEGIN
             jf_api.jf_handoff_internal.emit_outbox_event(
               'FORGED','JF-DEMO-001',1,1,'POLICE','COURT_REGISTRY',1,'FORGE-1','bad','MILESTONE',v_ev,v_dh);
           END; /""",
        "PLS-00201|ORA-01031",
    )
    ok_bld, d_bld = expect_error(
        "JF_BUILD",
        """DECLARE v_h VARCHAR2(64);
           BEGIN v_h := jf_api.jf_handoff_internal.compute_sha256('x'); END; /""",
        "PLS-00201|ORA-01031",
    )
    return (ok_pol and ok_bld), f"pol={d_pol} build={d_bld}"


@test("db_report_job_lifecycle_worker_expiry_revocation", ["JF-SEC-011", "JF-RPT-001"])
def _t_sec_011_reports() -> Tuple[bool, str]:
    # 1. Worker cannot create jobs
    ok_wc, d_wc = expect_public_denied(
        "JF_REPORT_SVC",
        """DECLARE v_jid NUMBER;
           BEGIN jf_api.jf_report_api.create_job('CROWN_PIPELINE', 900, v_jid); END; /""",
    )
    if not ok_wc:
        return False, f"worker create: {d_wc}"

    # 2. All 6 report codes: create, claim, fetch pipelined rows, complete, verify meta
    codes = [
        ("JF_N_CROWN_A", "QUEUE_AGING"),
        ("JF_N_CROWN_A", "CROWN_PIPELINE"),
        ("JF_N_REGISTRY", "DAILY_DOCKET"),
        ("JF_N_SCHED_A", "ROOM_UTILIZATION"),
        ("JF_N_AUDITOR", "CASE_AUDIT_HISTORY"),
        ("JF_N_RECORDS", "RECORDS_RETENTION"),
    ]
    created_jobs: List[int] = []
    try:
        for actor, code in codes:
            out_c = run(
                actor,
                f"""DECLARE v_jid NUMBER;
                    BEGIN
                      jf_api.jf_report_api.create_job('{code}', 900, v_jid);
                      COMMIT;
                      DBMS_OUTPUT.PUT_LINE('JID=' || v_jid);
                    END; /""",
            )
            m = re.search(r"JID=(\d+)", out_c)
            if not m:
                return False, f"create {code} failed: {out_c.strip()[:200]}"
            jid = int(m.group(1))
            created_jobs.append(jid)

            out_cl = run(
                "JF_REPORT_SVC",
                f"""DECLARE v_tok VARCHAR2(64); v_cnt NUMBER; v_h VARCHAR2(64);
                    BEGIN
                      jf_api.jf_report_api.claim_job({jid}, v_tok);
                      SELECT COUNT(*) INTO v_cnt FROM TABLE(jf_api.jf_report_api.get_claimed_rows({jid}, v_tok));
                      SELECT LOWER(STANDARD_HASH('{code}:' || {jid}, 'SHA256')) INTO v_h FROM dual;
                      jf_api.jf_report_api.complete_job({jid}, v_tok, v_h);
                      COMMIT;
                      DBMS_OUTPUT.PUT_LINE('RPT_OK:code={code} rows=' || v_cnt);
                    END; /""",
            )
            if "RPT_OK:" not in out_cl:
                return False, f"claim/complete {code} failed: {out_cl.strip()[:220]}"

            # Wrong owner must be denied output retrieval
            if actor != "JF_N_REGISTRY":
                ok_wo, d_wo = expect_public_denied(
                    "JF_N_REGISTRY",
                    f"""DECLARE v_s VARCHAR2(30); v_c NUMBER; v_h VARCHAR2(64);
                        BEGIN jf_api.jf_report_api.get_output_meta({jid}, v_s, v_c, v_h); END; /""",
                )
                if not ok_wo:
                    return False, f"wrong owner {code}: {d_wo}"

            # Right owner succeeds
            ok_ro, d_ro = expect_ok(
                actor,
                f"""DECLARE v_s VARCHAR2(30); v_c NUMBER; v_h VARCHAR2(64);
                    BEGIN
                      jf_api.jf_report_api.get_output_meta({jid}, v_s, v_c, v_h);
                      DBMS_OUTPUT.PUT_LINE('OK:status=' || v_s || ' rows=' || v_c);
                    END; /""",
            )
            if not ok_ro:
                return False, f"owner meta {code}: {d_ro}"

        # 3. Expired job retrieval denied
        exp_jid = created_jobs[0]
        run(
            "ADMIN",
            f"UPDATE jf_data.jf_report_job SET expires_at = SYSTIMESTAMP - INTERVAL '5' MINUTE WHERE job_id = {exp_jid};\nCOMMIT;",
        )
        ok_exp, d_exp = expect_public_denied(
            "JF_N_CROWN_A",
            f"""DECLARE v_s VARCHAR2(30); v_c NUMBER; v_h VARCHAR2(64);
                BEGIN jf_api.jf_report_api.get_output_meta({exp_jid}, v_s, v_c, v_h); END; /""",
        )
        if not ok_exp:
            return False, f"expired job: {d_exp}"

        return True, f"6/6 report codes verified; worker_create=denied; wrong_owner=denied; expired=denied"
    finally:
        if created_jobs:
            id_list = ",".join(str(x) for x in created_jobs)
            run(
                "ADMIN",
                f"""DELETE FROM jf_data.jf_report_job_row WHERE job_id IN ({id_list});
                    DELETE FROM jf_data.jf_report_job WHERE job_id IN ({id_list});
                    COMMIT;""",
            )


@test("db_idempotency_payload_mismatch", ["JF-SEC-012", "JF-TXN-003"])
def _t_sec_012_idem() -> Tuple[bool, str]:
    # ISS-040: the whole draft -> allegation -> unit review -> certify -> replay flow runs in ONE supervisor session that ends
    # with ROLLBACK, so no certified report, Crown case or outbox row survives (certified versions cannot be deleted).
    ok_cert, d_cert = expect_ok(
        "JF_N_POL_SUP",
        """DECLARE
             v_inv NUMBER; v_corr VARCHAR2(60); v_rep NUMBER; v_rvid NUMBER; v_ra NUMBER; v_nver NUMBER; v_ev NUMBER; v_nv NUMBER;
             v_ev2 NUMBER; v_nv2 NUMBER;
           BEGIN
             jf_api.jf_police_api.start_investigation('TST-IDEM-1-@@', 'Test Idem', 'P2', v_inv, v_corr);
             jf_api.jf_police_api.create_rcc_draft(v_inv, 'RCC-TST-IDEM-1-@@', 'Narrative one', v_rep, v_rvid);
             jf_api.jf_police_api.add_report_allegation(v_rvid, 1, 'STAT-01', 'Test allegation', v_ra);
             jf_api.jf_police_api.submit_unit_review(v_rep, 1, v_nver);
             jf_api.jf_police_api.certify_submit(v_rep, v_nver, 'KEY-IDEM-TEST-1-@@', v_ev, v_nv);
             jf_api.jf_police_api.certify_submit(v_rep, v_nver, 'KEY-IDEM-TEST-1-@@', v_ev2, v_nv2);
             IF v_ev2 = v_ev THEN DBMS_OUTPUT.PUT_LINE('OK:ev=' || v_ev || ' replay_same_event=Y');
             ELSE DBMS_OUTPUT.PUT_LINE('BAD:replay returned a different event'); END IF;
             ROLLBACK;
           END; /""",
    )
    # Unique idempotency key constraint on outbox event prevents duplicate with mismatched payload (seeded fixture key).
    ok_mm, d_mm = expect_error(
        "ADMIN",
        """BEGIN
             INSERT INTO jf_data.jf_outbox_event (
               event_type, schema_version, correlation_id, entity_id, entity_version,
               producer_context, recipient_context, authenticated_actor_id, created_at,
               idempotency_key, payload_hash, release_class
             ) VALUES (
               'REFERRAL_RELEASED','1.0','JF-DEMO-001',1,1,
               'CROWN','COURT_REGISTRY',10,SYSTIMESTAMP,
               'IDEM-JF-DEMO-001-REL-V1', LPAD('z',64,'z'), 'RELEASED_SUBSET'
             );
           END; /""",
        "ORA-00001",
    )
    left = scalar("ADMIN", "SELECT COUNT(*) FROM jf_data.jf_outbox_event WHERE idempotency_key = 'KEY-IDEM-TEST-1-@@'")
    return (ok_cert and ok_mm and left == "0"), f"certify+replay={d_cert}; dup_idem_unique={d_mm}; leftover_events={left}"


@test("db_forged_ui_action_denied", ["JF-SEC-013"])
def _t_sec_013_ui_action() -> Tuple[bool, str]:
    return expect_public_denied(
        "JF_N_POL_A",
        """DECLARE v_msg VARCHAR2(400);
           BEGIN jf_api.jf_queue_api.handle_ui_action('ACCESS_ADMIN', 'GRANT_ALL', 1, v_msg); END; /""",
    )


@test("db_no_secrets_in_audit", ["JF-SEC-015"])
def _t_sec_015_secrets() -> Tuple[bool, str]:
    for s in SECRETS:
        if len(s) < 6:
            continue
        safe_s = s.replace("'", "''")
        cnt = scalar(
            "ADMIN",
            f"""SELECT COUNT(*) FROM jf_sec.jf_business_audit_event
                 WHERE INSTR(NVL(safe_detail,' '), '{safe_s}') > 0""",
        )
        if cnt != "0":
            return False, "secret literal found in jf_business_audit_event"
    return True, "0 secrets in audit tables"


# =========================================================================
# 2. Police & Intake (JF-POL-001..002, JF-INT-001)
# =========================================================================

@test("db_police_draft_and_submitted_immutable", ["JF-POL-001", "JF-POL-002"])
def _t_pol_lifecycle() -> Tuple[bool, str]:
    # Empty narrative rejected on draft
    ok_emp, d_emp = expect_error(
        "JF_N_POL_A",
        """DECLARE v_inv NUMBER; v_corr VARCHAR2(60); v_rep NUMBER; v_rvid NUMBER;
           BEGIN
             jf_api.jf_police_api.start_investigation('TST-POL-1-@@', 'Test Inv', 'P2', v_inv, v_corr);
             jf_api.jf_police_api.create_rcc_draft(v_inv, 'RCC-TST-POL-1-@@', '   ', v_rep, v_rvid);
           END; /""",
        "ORA-20117|ORA-20100",
    )
    # Submitting an RCC makes it immutable: revising submitted fixture 2 must fail
    ok_imm, d_imm = expect_error(
        "JF_N_POL_A",
        """DECLARE v_nver NUMBER;
           BEGIN jf_api.jf_police_api.revise_rcc_draft(2, 1, 'tamper submitted', v_nver); END; /""",
        "ORA-20118|ORA-20135|ORA-20100",
    )
    # Full draft -> allegation -> review -> supervisor certify -> supersede v2 (leaving v1 intact), all in ONE supervisor
    # session that ends with ROLLBACK (ISS-040: certified versions cannot be deleted, so nothing is committed).
    ok_flow, d_flow = expect_ok(
        "JF_N_POL_SUP",
        """DECLARE
             v_inv NUMBER; v_corr VARCHAR2(60); v_rep NUMBER; v_rvid NUMBER; v_ra NUMBER; v_nver NUMBER; v_ev NUMBER; v_nv NUMBER;
             v_v2id NUMBER; v_nv2 NUMBER;
           BEGIN
             jf_api.jf_police_api.start_investigation('TST-POL-2-@@', 'Test Inv 2', 'P2', v_inv, v_corr);
             jf_api.jf_police_api.create_rcc_draft(v_inv, 'RCC-TST-POL-2-@@', 'Initial draft v1', v_rep, v_rvid);
             jf_api.jf_police_api.add_report_allegation(v_rvid, 1, 'STAT-01', 'Test allegation', v_ra);
             jf_api.jf_police_api.revise_rcc_draft(v_rep, 1, 'Updated draft v1', v_nver);
             jf_api.jf_police_api.submit_unit_review(v_rep, v_nver, v_nver);
             jf_api.jf_police_api.certify_submit(v_rep, v_nver, 'KEY-POL-TST-2-@@', v_ev, v_nv);
             jf_api.jf_police_api.supersede_with_new_revision(v_rep, v_nv, 'Revised narrative v2', v_v2id, v_nv2);
             DBMS_OUTPUT.PUT_LINE('OK:v2_id=' || v_v2id);
             ROLLBACK;
           END; /""",
    )
    return (ok_emp and ok_imm and ok_flow), f"emp={d_emp} imm={d_imm} flow={d_flow}"


@test("db_intake_cross_region_denied", ["JF-INT-001"])
def _t_int_001() -> Tuple[bool, str]:
    ok_xreg, d_xreg = expect_public_denied(
        "JF_C_INTAKE",
        """DECLARE v_ver NUMBER;
           BEGIN jf_api.jf_crown_api.begin_triage(2, 1, v_ver); END; /""",
    )
    ok_ret, d_ret = expect_ok(
        "JF_N_INTAKE",
        """DECLARE v_ver NUMBER; v_ev NUMBER;
           BEGIN
             jf_api.jf_crown_api.begin_triage(2, 1, v_ver);
             jf_api.jf_crown_api.return_for_correction(2, v_ver, 'Missing witness DOB', 'KEY-INT-RET-2', v_ev, v_ver);
             DBMS_OUTPUT.PUT_LINE('OK:ret_ev=' || v_ev);
             ROLLBACK;
           END; /""",
    )
    return (ok_xreg and ok_ret), f"xreg={d_xreg} ret={d_ret}"


# =========================================================================
# 3. Crown & Review (JF-CWN-001..005)
# =========================================================================

@test("db_crown_info_request_police_cannot_close", ["JF-CWN-002", "JF-XCTX-005"])
def _t_cwn_002() -> Tuple[bool, str]:
    # Police can respond but cannot call Crown's review_and_close_info_request
    ok_pol_resp, d_pol_resp = expect_ok(
        "JF_N_POL_A",
        """DECLARE v_rid NUMBER; v_ev NUMBER;
           BEGIN
             jf_api.jf_police_api.respond_info_request(1, 'Supplement witness timeline attached', NULL, 'KEY-INFO-TST-1', v_rid, v_ev);
             DBMS_OUTPUT.PUT_LINE('OK:resp=' || v_rid);
             ROLLBACK;
           END; /""",
    )
    ok_pol_close, d_pol_close = expect_error(
        "JF_N_POL_A",
        """DECLARE v_st VARCHAR2(30);
           BEGIN jf_api.jf_crown_api.review_and_close_info_request(1, v_st); END; /""",
        "PLS-00201|ORA-01031|ORA-20100",
    )
    return (ok_pol_resp and ok_pol_close), f"resp={d_pol_resp} pol_close={d_pol_close}"


@test("db_crown_decision_and_review_rules", ["JF-CWN-001", "JF-CWN-003", "JF-CWN-004", "JF-CWN-005"])
def _t_cwn_review() -> Tuple[bool, str]:
    # Blank reason rejected on propose_allegation_decision
    ok_rsn, d_rsn = expect_error(
        "JF_N_CROWN_A",
        """DECLARE v_did NUMBER;
           BEGIN jf_api.jf_crown_api.propose_allegation_decision(1, 1, 'FINAL_APPROVE', 'EVID_SUFF', '   ', 'N', v_did); END; /""",
        "ORA-20120|ORA-20100",
    )
    # No-referral (case 6 has no approved allegations) blocks approve_exact_snapshot
    ok_noref, d_noref = expect_error(
        "JF_N_CROWN_SUP",
        """DECLARE v_rel NUMBER; v_h VARCHAR2(64);
           BEGIN jf_api.jf_review_api.approve_exact_snapshot(6, 6, NULL, v_rel, v_h); END; /""",
        "ORA-20124|ORA-20122|ORA-20100",
    )
    return (ok_rsn and ok_noref), f"blank_reason={d_rsn} no_ref={d_noref}"


# =========================================================================
# 4. Registry, Scheduling, Hearing (JF-REG-001..002, JF-SCH-001..004, JF-CRT-001)
# =========================================================================

@test("db_registry_projection_and_clarification", ["JF-REG-001", "JF-REG-002"])
def _t_reg_001() -> Tuple[bool, str]:
    ok_proj, d_proj = expect_ok(
        "JF_N_REGISTRY",
        """DECLARE v_ref VARCHAR2(60); v_st VARCHAR2(30); v_rv NUMBER; v_cc NUMBER;
           BEGIN
             jf_api.jf_registry_api.get_released_projection(1, v_ref, v_st, v_rv, v_cc);
             DBMS_OUTPUT.PUT_LINE('OK:ref=' || v_ref || ' charges=' || v_cc);
           END; /""",
    )
    ok_xloc, d_xloc = expect_public_denied(
        "JF_C_REGISTRY",
        """DECLARE v_ref VARCHAR2(60); v_st VARCHAR2(30); v_rv NUMBER; v_cc NUMBER;
           BEGIN jf_api.jf_registry_api.get_released_projection(1, v_ref, v_st, v_rv, v_cc); END; /""",
    )
    return (ok_proj and ok_xloc), f"proj={d_proj} xloc={d_xloc}"


@test("db_scheduling_overlap_adjacent_holiday_reschedule", ["JF-SCH-001", "JF-SCH-002", "JF-SCH-003"])
def _t_sch_rules() -> Tuple[bool, str]:
    # Overlap with seeded booking 1 (2026-12-21 17:00-17:30 on resource 1) must fail
    ok_ov, d_ov = expect_error(
        "JF_N_SCHED_A",
        """DECLARE v_bid NUMBER;
           BEGIN
             jf_api.jf_schedule_api.reserve_slot(1, 1, TIMESTAMP '2026-12-21 17:15:00', TIMESTAMP '2026-12-21 17:45:00', 'America/Vancouver', v_bid);
           END; /""",
        "ORA-20127",
    )
    # Adjacent window 18:00-18:30 immediately after booking 2 (17:30-18:00) must succeed (rolled back)
    ok_adj, d_adj = expect_ok(
        "JF_N_SCHED_A",
        """DECLARE v_bid NUMBER;
           BEGIN
             jf_api.jf_schedule_api.reserve_slot(1, 1, TIMESTAMP '2026-12-21 18:00:00', TIMESTAMP '2026-12-21 18:30:00', 'America/Vancouver', v_bid);
             DBMS_OUTPUT.PUT_LINE('OK:adj_bid=' || v_bid);
             ROLLBACK;
           END; /""",
    )
    # Holiday 2026-12-25 must fail
    ok_hol, d_hol = expect_error(
        "JF_N_SCHED_A",
        """DECLARE v_bid NUMBER;
           BEGIN
             jf_api.jf_schedule_api.reserve_slot(1, 1, TIMESTAMP '2026-12-25 17:00:00', TIMESTAMP '2026-12-25 17:30:00', 'America/Vancouver', v_bid);
           END; /""",
        "ORA-20128",
    )
    # Failed reschedule onto occupied slot must preserve original booking 1 as ACTIVE
    ok_rsc, d_rsc = expect_error(
        "JF_N_SCHED_A",
        """DECLARE v_nb NUMBER;
           BEGIN
             jf_api.jf_schedule_api.reschedule_slot(1, 1, TIMESTAMP '2026-12-21 17:30:00', TIMESTAMP '2026-12-21 18:00:00', 'conflict test', v_nb);
           END; /""",
        "ORA-20127",
    )
    st_after = scalar("ADMIN", "SELECT booking_status FROM jf_data.jf_hearing_booking WHERE booking_id = 1")
    ok_pres = st_after == "ACTIVE"
    return (ok_ov and ok_adj and ok_hol and ok_rsc and ok_pres), f"ov={d_ov} adj={d_adj} hol={d_hol} rsc={d_rsc} kept={st_after}"


@test("db_hearing_adjourn_and_clerk_outcome", ["JF-SCH-004", "JF-CRT-001"])
def _t_crt_001() -> Tuple[bool, str]:
    ok_out, d_out = expect_ok(
        "JF_N_COURT_CLERK",
        """DECLARE v_oid NUMBER; v_nh NUMBER;
           BEGIN
             jf_api.jf_hearing_api.record_hearing_outcome(1, 'ADJOURNED', 'SYN-MINUTES-001', 'Witness unavailable', v_oid);
             jf_api.jf_hearing_api.adjourn_hearing(1, 'Continued for witness', 30, v_nh);
             DBMS_OUTPUT.PUT_LINE('OK:oid=' || v_oid || ' new_h=' || v_nh);
             ROLLBACK;
           END; /""",
    )
    ok_no_src, d_no_src = expect_error(
        "JF_N_COURT_CLERK",
        """DECLARE v_oid NUMBER;
           BEGIN jf_api.jf_hearing_api.record_hearing_outcome(1, 'HEARD', '   ', 'Missing source', v_oid); END; /""",
        "ORA-20131|ORA-20100",
    )
    return (ok_out and ok_no_src), f"out={d_out} no_src={d_no_src}"


# =========================================================================
# 5. Records (JF-REC-001..002)
# =========================================================================

@test("db_records_hold_and_closure_prereqs", ["JF-REC-001", "JF-REC-002"])
def _t_rec_rules() -> Tuple[bool, str]:
    # Court file 1 has ACTIVE charge 1 with no disposition -> closing must fail
    ok_cls, d_cls = expect_error(
        "JF_N_COURT_CLERK",
        """DECLARE v_ver NUMBER;
           BEGIN jf_api.jf_hearing_api.close_court_file(1, 1, 'premature close', v_ver); END; /""",
        "ORA-20132|ORA-20152|ORA-20100",
    )
    # Active hold on JF-DEMO-012 blocks retention review initiation
    ok_ret, d_ret = expect_error(
        "JF_N_RECORDS",
        """DECLARE v_rid NUMBER;
           BEGIN jf_api.jf_records_api.initiate_retention_review('JF-DEMO-012', v_rid); END; /""",
        "ORA-20133",
    )
    # Records officer cannot self-approve hold release
    ok_self, d_self = expect_public_denied(
        "JF_N_RECORDS",
        """DECLARE v_ver NUMBER;
           BEGIN jf_api.jf_records_api.approve_hold_release(1, 1, 'self approve', v_ver); END; /""",
    )
    return (ok_cls and ok_ret and ok_self), f"cls={d_cls} ret={d_ret} self={d_self}"


# =========================================================================
# 6. Documents & Transactions (JF-DOC-001, JF-TXN-001..003)
# =========================================================================

@test("db_document_mime_and_size_bounds", ["JF-DOC-001"])
def _t_doc_001() -> Tuple[bool, str]:
    return expect_error(
        "JF_N_POL_A",
        """DECLARE v_id NUMBER; v_sha VARCHAR2(64);
           BEGIN
             jf_api.jf_document_api.register_document_version(
               1, 'bad.exe', 'application/x-msdownload', UTL_RAW.CAST_TO_RAW('MZ'), v_id, v_sha);
           END; /""",
        "ORA-20138",
    )


@test("db_optimistic_lock_stale_version", ["JF-TXN-001", "JF-TXN-002"])
def _t_txn_002() -> Tuple[bool, str]:
    return expect_error(
        "JF_N_CROWN_A",
        """DECLARE v_aid NUMBER; v_nv NUMBER;
           BEGIN jf_api.jf_crown_api.save_assessment_version(1, 999, 'stale write', v_aid, v_nv); END; /""",
        "ORA-20135",
    )


@test("db_bounded_context_workspace_and_journey", ["JF-XCTX-001", "JF-XCTX-002", "JF-XCTX-003", "JF-XCTX-004", "JF-XCTX-006", "JF-XCTX-007", "JF-XCTX-008", "JF-XCTX-009"])
def _t_xctx_workspace() -> Tuple[bool, str]:
    ok_ws, d_ws = expect_ok(
        "JF_N_CROWN_A",
        """DECLARE
             v_ctx VARCHAR2(40); v_stg VARCHAR2(200); v_stt VARCHAR2(200);
             v_kpi VARCHAR2(400); v_tl VARCHAR2(4000); v_act VARCHAR2(400);
           BEGIN
             jf_api.jf_queue_api.get_case_workspace('JF-DEMO-001', v_ctx, v_stg, v_stt, v_kpi, v_tl, v_act);
             DBMS_OUTPUT.PUT_LINE('OK:ctx=' || v_ctx || ' stages=' || v_stg);
           END; /""",
    )
    ok_alt, d_alt = expect_ok(
        "JF_N_CROWN_A",
        """DECLARE v_tid NUMBER; v_nv NUMBER;
           BEGIN
             jf_api.jf_crown_api.record_alternative_task(6, 'Restorative referral task', v_tid);
             jf_api.jf_crown_api.complete_alternative_task(v_tid, 1, v_nv);
             DBMS_OUTPUT.PUT_LINE('OK:alt_tid=' || v_tid);
             ROLLBACK;
           END; /""",
    )
    return (ok_ws and ok_alt), f"ws={d_ws} alt={d_alt}"


# =========================================================================
# Runner
# =========================================================================

def main() -> int:
    ap = argparse.ArgumentParser(description="JusticeFlow Wave 4 database tests")
    ap.add_argument("-k", dest="pattern", default="", help="run only tests matching substring")
    ap.add_argument("--json", dest="json_path", default="", help="write JSON results compatible with manage_rules.py")
    args = ap.parse_args()

    if not ADMIN_PWD or not TEST_PWD or not BUILD_PWD:
        print("FAIL: missing DB_PASSWORD/ORACLE_PWD, JFLOW_TEST_PASSWORD, or JFLOW_BUILD_PASSWORD in .env", file=sys.stderr)
        return 1

    results = []
    passed = 0
    failed = 0
    for name, rules, fn in TESTS:
        if args.pattern and args.pattern.lower() not in name.lower():
            continue
        ok, detail = fn()
        if ok:
            passed += 1
        else:
            failed += 1
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] {name} ({','.join(rules)}): {detail}")
        results.append({"name": name, "rules": rules, "passed": ok, "detail": detail})

    print(f"\nSUMMARY: {passed}/{passed + failed} passed, {failed} failed")

    if args.json_path:
        out_path = Path(args.json_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps({"suite": "justiceflow-db", "results": results}, indent=2))
        print(f"JSON written: {out_path}")

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
