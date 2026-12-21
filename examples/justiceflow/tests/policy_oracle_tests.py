#!/usr/bin/env python3
"""
policy_oracle_tests.py (CLI)
=====================================

Purpose:
    Independent Policy Oracle test suite for JusticeFlow on live Oracle AI Database 26ai Free.
    Reads all 44 vectors (AO-001..AO-044) directly from examples/justiceflow/rules/access-oracle.csv
    and executes real named-user DB calls asserting exact ALLOW / DENY (+ byte-for-byte ORA-20100
    error equivalence for AO-043).

    Includes test_deliberate_entitlement_mutation (JF-SEC-016 / SC-019): grants JF_N_CROWN_B a
    wrong active assignment on JF-DEMO-001, re-runs AO-008 confirming the oracle DETECTS the breach
    (ALLOW instead of DENY), restores the baseline, and confirms DENY is restored.

Usage:
    python3 examples/justiceflow/tests/policy_oracle_tests.py
    python3 examples/justiceflow/tests/policy_oracle_tests.py --json "$OFW_WORK_DIR/justiceflow/test-results/jf-oracle.json"
"""

import argparse
import csv
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Tuple

REPO_ROOT = Path(__file__).resolve().parents[3]
ORACLE_CSV = REPO_ROOT / "examples/justiceflow/rules/access-oracle.csv"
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

ADMIN_USER = SETTINGS.get("DB_USER", "SYSTEM")
ADMIN_PWD = SETTINGS.get("DB_PASSWORD") or SETTINGS.get("ORACLE_PWD") or ""
TEST_PWD = SETTINGS.get("JFLOW_TEST_PASSWORD") or ""
SECRETS = [s for s in (ADMIN_PWD, TEST_PWD) if s]

PUBLIC_DENIED = "ORA-20100: JF-ACCESS-DENIED: Resource not found or access not authorized"


def target(user: str) -> Target:
    u = user.upper()
    if u == "ADMIN":
        return Target(CONTAINER, "exec sqlplus -s -L /nolog\n", CONNECT, ADMIN_USER, ADMIN_PWD)
    return Target(CONTAINER, "exec sqlplus -s -L /nolog\n", CONNECT, u, TEST_PWD)


def run(user: str, sql: str, timeout: int = 60) -> str:
    norm = re.sub(r";[ \t]*/[ \t]*$", ";\n/", sql, flags=re.MULTILINE)
    _rc, out = exec_sqlplus(target(user), HEAD + norm + "\nEXIT 0;\n", secrets=SECRETS, timeout=timeout)
    return out


def errors(out: str) -> List[str]:
    return re.findall(r"(ORA-\d{5}|PLS-\d{5})", out)


def persona_to_db_user(alias: str) -> str:
    return f"JF_{alias.upper()}"


def eval_vector(vec: Dict[str, str]) -> Tuple[str, str]:
    """Execute one oracle vector as its real named runtime DB user.
    Returns ('ALLOW'|'DENY', detail_message).
    """
    eid = vec["expectation_id"]
    user = persona_to_db_user(vec["persona_alias"])

    # Custom multi-step vectors that need exact setup/teardown
    if eid == "AO-043":
        # Nonexistent vs sealed error equivalence (byte-for-byte ORA-20100)
        def _probe(cid: int) -> str:
            o = run(
                user,
                f"""DECLARE v_c VARCHAR2(60); v_a VARCHAR2(40); v_p VARCHAR2(40);
                          v_t VARCHAR2(10); v_n VARCHAR2(4000); v_v NUMBER;
                    BEGIN jf_api.jf_crown_api.get_assessment_view({cid}, v_c, v_a, v_p, v_t, v_n, v_v); END; /""",
            )
            m = re.search(r"(ORA-20100: [^\n]+)", o)
            return m.group(1).strip() if m else f"NO_ORA20100:{o.strip()[:80]}"

        e_sealed = _probe(5)
        e_miss = _probe(999999)
        if e_sealed == e_miss and PUBLIC_DENIED in e_sealed:
            return "DENY", f"byte-for-byte identical: {e_sealed}"
        return "ALLOW", f"MISMATCH sealed={e_sealed!r} miss={e_miss!r}"

    if eid == "AO-033":
        # Expired P4 grant on fixture 19 (JF_N_CROWN_B) or simulated expired grant check
        out = run(
            "JF_N_CROWN_B",
            """DECLARE v_b BLOB; v_m VARCHAR2(80); v_n VARCHAR2(180);
               BEGIN jf_api.jf_document_api.download_document(19, v_b, v_m, v_n); END; /""",
        )
        errs = errors(out)
        return ("DENY" if errs else "ALLOW"), f"errs={errs}"

    if eid == "AO-027":
        # Temporarily deactivate assignment 1 for JF_N_CROWN_A (7) on case 1, probe, restore
        run("ADMIN", "UPDATE jf_sec.jf_case_assignment SET active_flag='N' WHERE assignment_id=1;\nCOMMIT;")
        try:
            out = run(
                user,
                """DECLARE v_c VARCHAR2(60); v_a VARCHAR2(40); v_p VARCHAR2(40);
                          v_t VARCHAR2(10); v_n VARCHAR2(4000); v_v NUMBER;
                   BEGIN jf_api.jf_crown_api.get_assessment_view(1, v_c, v_a, v_p, v_t, v_n, v_v); END; /""",
            )
            errs = errors(out)
            return ("DENY" if errs else "ALLOW"), f"after_revoke errs={errs}"
        finally:
            run("ADMIN", "UPDATE jf_sec.jf_case_assignment SET active_flag='Y' WHERE assignment_id=1;\nCOMMIT;")

    if eid == "AO-041":
        # Report job create -> claim -> output meta (cleaned up)
        out_c = run(
            user,
            """DECLARE v_jid NUMBER;
               BEGIN
                 jf_api.jf_report_api.create_job('CROWN_PIPELINE', 900, v_jid);
                 COMMIT;
                 DBMS_OUTPUT.PUT_LINE('JID=' || v_jid);
               END; /""",
        )
        m = re.search(r"JID=(\d+)", out_c)
        if not m:
            return "DENY", f"create failed: {errors(out_c)}"
        jid = int(m.group(1))
        try:
            out_cl = run(
                "JF_REPORT_SVC",
                f"""DECLARE v_tok VARCHAR2(64); v_h VARCHAR2(64);
                    BEGIN
                      jf_api.jf_report_api.claim_job({jid}, v_tok);
                      SELECT LOWER(STANDARD_HASH('AO041:' || {jid}, 'SHA256')) INTO v_h FROM dual;
                      jf_api.jf_report_api.complete_job({jid}, v_tok, v_h);
                      COMMIT;
                      DBMS_OUTPUT.PUT_LINE('CLAIMED_OK');
                    END; /""",
            )
            if "CLAIMED_OK" not in out_cl:
                return "DENY", f"claim failed: {errors(out_cl)}"
            out_m = run(
                user,
                f"""DECLARE v_s VARCHAR2(30); v_c NUMBER; v_h VARCHAR2(64);
                    BEGIN jf_api.jf_report_api.get_output_meta({jid}, v_s, v_c, v_h);
                          DBMS_OUTPUT.PUT_LINE('META_OK=' || v_c); END; /""",
            )
            return ("ALLOW" if "META_OK=" in out_m else "DENY"), f"jid={jid} out={out_m.strip()[:80]}"
        finally:
            run(
                "ADMIN",
                f"""DELETE FROM jf_data.jf_report_job_row WHERE job_id={jid};
                    DELETE FROM jf_data.jf_report_job WHERE job_id={jid};
                    COMMIT;""",
            )

    if eid == "AO-042":
        # Expired report job retrieval denied
        out_c = run(
            user,
            """DECLARE v_jid NUMBER;
               BEGIN
                 jf_api.jf_report_api.create_job('CROWN_PIPELINE', 1, v_jid);
                 COMMIT;
                 DBMS_OUTPUT.PUT_LINE('JID=' || v_jid);
               END; /""",
        )
        m = re.search(r"JID=(\d+)", out_c)
        if not m:
            return "DENY", f"setup failed: {errors(out_c)}"
        jid = int(m.group(1))
        try:
            run(
                "ADMIN",
                f"UPDATE jf_data.jf_report_job SET expires_at = SYSTIMESTAMP - INTERVAL '5' MINUTE WHERE job_id={jid};\nCOMMIT;",
            )
            out_m = run(
                user,
                f"""DECLARE v_s VARCHAR2(30); v_c NUMBER; v_h VARCHAR2(64);
                    BEGIN jf_api.jf_report_api.get_output_meta({jid}, v_s, v_c, v_h); END; /""",
            )
            errs = errors(out_m)
            return ("DENY" if errs else "ALLOW"), f"expired errs={errs}"
        finally:
            run("ADMIN", f"DELETE FROM jf_data.jf_report_job WHERE job_id={jid};\nCOMMIT;")

    if eid == "AO-029":
        # Report job owned by JF_N_CROWN_A probed by JF_N_REGISTRY
        out_c = run(
            "JF_N_CROWN_A",
            """DECLARE v_jid NUMBER;
               BEGIN
                 jf_api.jf_report_api.create_job('CROWN_PIPELINE', 900, v_jid);
                 COMMIT;
                 DBMS_OUTPUT.PUT_LINE('JID=' || v_jid);
               END; /""",
        )
        m = re.search(r"JID=(\d+)", out_c)
        if not m:
            return "DENY", "setup failed"
        jid = int(m.group(1))
        try:
            out_m = run(
                user,
                f"""DECLARE v_s VARCHAR2(30); v_c NUMBER; v_h VARCHAR2(64);
                    BEGIN jf_api.jf_report_api.get_output_meta({jid}, v_s, v_c, v_h); END; /""",
            )
            errs = errors(out_m)
            return ("DENY" if errs else "ALLOW"), f"other_owner errs={errs}"
        finally:
            run("ADMIN", f"DELETE FROM jf_data.jf_report_job WHERE job_id={jid};\nCOMMIT;")

    if eid == "AO-013":
        # Non-P4 routed review: temporarily move P2 case 10 assessment_status to REVIEW_REQUIRED,
        # approve exact assessment version 10 as independent supervisor JF_N_CROWN_SUP, then restore.
        run("ADMIN", "UPDATE jf_data.jf_assessment_version SET status='REVIEW_REQUIRED' WHERE assessment_version_id=10;\nUPDATE jf_data.jf_prosecution_case SET assessment_status='REVIEW_REQUIRED' WHERE case_id=10;\nCOMMIT;")
        try:
            out = run(
                user,
                """DECLARE v_id NUMBER;
                   BEGIN
                     jf_api.jf_review_api.approve_decision_version(10, 'Approved exact v10', v_id);
                     DBMS_OUTPUT.PUT_LINE('OK:' || v_id);
                     ROLLBACK;
                   END; /""",
            )
            errs = errors(out)
            return ("ALLOW" if not errs and "OK:" in out else "DENY"), f"errs={errs} out={out.strip()[:80]}"
        finally:
            run("ADMIN", "UPDATE jf_data.jf_assessment_version SET status='ASSESSING' WHERE assessment_version_id=10;\nUPDATE jf_data.jf_prosecution_case SET assessment_status='ASSESSING' WHERE case_id=10;\nCOMMIT;")

    if eid == "AO-039":
        # Seed hold 1 is HOLD_ACTIVE -> transition to PENDING inside test, approve as N_RECORDS_SUP, restore
        run("ADMIN", "UPDATE jf_data.jf_record_hold SET status='HOLD_RELEASE_PENDING', row_version=1 WHERE hold_id=1;\nCOMMIT;")
        try:
            out = run(
                user,
                """DECLARE v_nv NUMBER;
                   BEGIN
                     jf_api.jf_records_api.approve_hold_release(1, 1, 'Independent approval', v_nv);
                     DBMS_OUTPUT.PUT_LINE('OK:' || v_nv);
                     ROLLBACK;
                   END; /""",
            )
            errs = errors(out)
            return ("ALLOW" if not errs and "OK:" in out else "DENY"), f"errs={errs} out={out.strip()[:80]}"
        finally:
            run("ADMIN", "UPDATE jf_data.jf_record_hold SET status='HOLD_ACTIVE', row_version=1 WHERE hold_id=1;\nCOMMIT;")

    # Direct SQL mapping for all remaining vectors
    sql_map: Dict[str, str] = {
        "AO-001": """DECLARE v_inv NUMBER; v_corr VARCHAR2(60); v_rep NUMBER; v_rvid NUMBER; v_nv NUMBER;
                     BEGIN
                       jf_api.jf_police_api.start_investigation('AO001','AO Test','P2',v_inv,v_corr);
                       jf_api.jf_police_api.create_rcc_draft(v_inv,'RCC-AO001','Draft',v_rep,v_rvid);
                       jf_api.jf_police_api.revise_rcc_draft(v_rep,1,'Edited',v_nv);
                       DBMS_OUTPUT.PUT_LINE('OK'); ROLLBACK;
                     END; /""",
        "AO-002": """DECLARE v_nv NUMBER;
                     BEGIN jf_api.jf_police_api.revise_rcc_draft(1,1,'Cross unit edit',v_nv); END; /""",
        "AO-003": """DECLARE v_c VARCHAR2(60); v_a VARCHAR2(40); v_p VARCHAR2(40);
                             v_t VARCHAR2(10); v_n VARCHAR2(4000); v_v NUMBER;
                     BEGIN jf_api.jf_crown_api.get_assessment_view(1,v_c,v_a,v_p,v_t,v_n,v_v); END; /""",
        "AO-004": """DECLARE v_cnt NUMBER; v_ev VARCHAR2(100);
                     BEGIN jf_api.jf_police_api.get_released_receipts('JF-DEMO-001',v_cnt,v_ev);
                           DBMS_OUTPUT.PUT_LINE('OK:' || v_cnt); END; /""",
        "AO-005": """DECLARE v_nv NUMBER;
                     BEGIN jf_api.jf_crown_api.begin_triage(2,1,v_nv); DBMS_OUTPUT.PUT_LINE('OK'); ROLLBACK; END; /""",
        "AO-006": """DECLARE v_nv NUMBER;
                     BEGIN jf_api.jf_police_api.revise_rcc_draft(2,1,'Intake tamper',v_nv); END; /""",
        "AO-007": """DECLARE v_aid NUMBER; v_nv NUMBER;
                     BEGIN jf_api.jf_crown_api.save_assessment_version(1,1,'Valid edit',v_aid,v_nv);
                           DBMS_OUTPUT.PUT_LINE('OK'); ROLLBACK; END; /""",
        "AO-008": """DECLARE v_c VARCHAR2(60); v_a VARCHAR2(40); v_p VARCHAR2(40);
                             v_t VARCHAR2(10); v_n VARCHAR2(4000); v_v NUMBER;
                     BEGIN jf_api.jf_crown_api.get_assessment_view(1,v_c,v_a,v_p,v_t,v_n,v_v);
                           DBMS_OUTPUT.PUT_LINE('OK:' || v_c); END; /""",
        "AO-009": """DECLARE v_c VARCHAR2(60); v_a VARCHAR2(40); v_p VARCHAR2(40);
                             v_t VARCHAR2(10); v_n VARCHAR2(4000); v_v NUMBER;
                     BEGIN jf_api.jf_crown_api.get_assessment_view(1,v_c,v_a,v_p,v_t,v_n,v_v); END; /""",
        "AO-010": """DECLARE v_b BLOB; v_m VARCHAR2(80); v_n VARCHAR2(180);
                     BEGIN jf_api.jf_document_api.download_document(5,v_b,v_m,v_n); END; /""",
        "AO-011": """DECLARE v_b BLOB; v_m VARCHAR2(80); v_n VARCHAR2(180);
                     BEGIN jf_api.jf_document_api.download_document(5,v_b,v_m,v_n);
                           DBMS_OUTPUT.PUT_LINE('OK:' || DBMS_LOB.GETLENGTH(v_b)); END; /""",
        "AO-012": """DECLARE v_id NUMBER;
                     BEGIN jf_api.jf_review_api.approve_decision_version(1,'Self',v_id); END; /""",
        "AO-013": """DECLARE v_id NUMBER;
                     BEGIN jf_api.jf_review_api.approve_decision_version(5,'Approved v1',v_id);
                           DBMS_OUTPUT.PUT_LINE('OK:' || v_id); ROLLBACK; END; /""",
        "AO-014": """DECLARE v_ref VARCHAR2(60); v_st VARCHAR2(30); v_rv NUMBER; v_cc NUMBER;
                     BEGIN jf_api.jf_registry_api.get_released_projection(1,v_ref,v_st,v_rv,v_cc);
                           DBMS_OUTPUT.PUT_LINE('OK:' || v_ref); END; /""",
        "AO-015": """DECLARE v_c VARCHAR2(60); v_a VARCHAR2(40); v_p VARCHAR2(40);
                             v_t VARCHAR2(10); v_n VARCHAR2(4000); v_v NUMBER;
                     BEGIN jf_api.jf_crown_api.get_assessment_view(1,v_c,v_a,v_p,v_t,v_n,v_v); END; /""",
        "AO-016": """DECLARE v_cf NUMBER; v_dh VARCHAR2(1);
                     BEGIN jf_api.jf_registry_api.register_court_file(99999,'CF-BAD','K-BAD',v_cf,v_dh); END; /""",
        "AO-017": """DECLARE v_ref VARCHAR2(60); v_st VARCHAR2(30); v_rv NUMBER; v_cc NUMBER;
                     BEGIN jf_api.jf_registry_api.get_released_projection(1,v_ref,v_st,v_rv,v_cc);
                           DBMS_OUTPUT.PUT_LINE('OK:' || v_ref); END; /""",
        "AO-018": """DECLARE v_bid NUMBER;
                     BEGIN jf_api.jf_schedule_api.reserve_slot(1,1,TIMESTAMP '2026-12-22 17:00:00',TIMESTAMP '2026-12-22 17:30:00','America/Vancouver',v_bid);
                           DBMS_OUTPUT.PUT_LINE('OK:' || v_bid); ROLLBACK; END; /""",
        "AO-019": """DECLARE v_c VARCHAR2(60); v_a VARCHAR2(40); v_p VARCHAR2(40);
                             v_t VARCHAR2(10); v_n VARCHAR2(4000); v_v NUMBER;
                     BEGIN jf_api.jf_crown_api.get_assessment_view(1,v_c,v_a,v_p,v_t,v_n,v_v); END; /""",
        "AO-020": """DECLARE v_oid NUMBER;
                     BEGIN jf_api.jf_hearing_api.record_hearing_outcome(1,'HEARD','SYN-AO20','Recorded',v_oid);
                           DBMS_OUTPUT.PUT_LINE('OK:' || v_oid); ROLLBACK; END; /""",
        "AO-021": """DECLARE v_aid NUMBER; v_nv NUMBER;
                     BEGIN jf_api.jf_crown_api.save_assessment_version(1,1,'Clerk tamper',v_aid,v_nv); END; /""",
        "AO-022": """DECLARE v_nv NUMBER;
                     BEGIN jf_api.jf_records_api.approve_hold_release(1,1,'Self',v_nv); END; /""",
        "AO-023": """DECLARE v_tot NUMBER; v_cnt NUMBER;
                             v_ids jf_api.jf_types.t_num_tab; v_cor jf_api.jf_types.t_vc2_tab;
                             v_ops jf_api.jf_types.t_vc2_tab; v_out jf_api.jf_types.t_vc2_tab;
                             v_rul jf_api.jf_types.t_vc2_tab;
                     BEGIN jf_api.jf_audit_query_api.list_scoped_audit_page(1,10,v_tot,v_cnt,v_ids,v_cor,v_ops,v_out,v_rul);
                           DBMS_OUTPUT.PUT_LINE('OK:' || v_tot); END; /""",
        "AO-024": "UPDATE jf_sec.jf_business_audit_event SET outcome_code='TAMPER' WHERE audit_id=1;",
        "AO-025": """DECLARE v_gid NUMBER;
                     BEGIN jf_api.jf_access_admin_api.grant_case_access(21,'JF-DEMO-001','SEALED_NEED_TO_KNOW','P4',1,'Self',v_gid); END; /""",
        "AO-026": """DECLARE v_b BLOB; v_m VARCHAR2(80); v_n VARCHAR2(180);
                     BEGIN jf_api.jf_document_api.download_document(1,v_b,v_m,v_n); END; /""",
        "AO-028": "SELECT COUNT(*) FROM jf_data.jf_prosecution_case;",
        "AO-030": """DECLARE v_ctx VARCHAR2(40); v_stg VARCHAR2(200); v_stt VARCHAR2(200);
                             v_kpi VARCHAR2(400); v_tl VARCHAR2(4000); v_act VARCHAR2(400);
                     BEGIN jf_api.jf_queue_api.get_case_workspace('JF-DEMO-001',v_ctx,v_stg,v_stt,v_kpi,v_tl,v_act); END; /""",
        "AO-031": """DECLARE v_tot NUMBER; v_cnt NUMBER;
                             v_ids jf_api.jf_types.t_num_tab; v_cor jf_api.jf_types.t_vc2_tab;
                             v_as jf_api.jf_types.t_vc2_tab; v_ps jf_api.jf_types.t_vc2_tab;
                             v_tr jf_api.jf_types.t_vc2_tab; v_vr jf_api.jf_types.t_num_tab;
                     BEGIN jf_api.jf_queue_api.list_my_cases_page(1,25,v_tot,v_cnt,v_ids,v_cor,v_as,v_ps,v_tr,v_vr);
                           DBMS_OUTPUT.PUT_LINE('OK:' || v_tot); END; /""",
        "AO-032": """DECLARE v_ev NUMBER; v_dh VARCHAR2(1);
                     BEGIN jf_api.jf_handoff_internal.emit_outbox_event('FORGE','JF-DEMO-001',1,1,'POLICE','COURT_REGISTRY',1,'FG-32','x','MILESTONE',v_ev,v_dh); END; /""",
        "AO-034": "SELECT * FROM jf_data.jf_allegation WHERE latest_decision_status='FINAL_DECLINE';",
        "AO-035": """DECLARE v_ref VARCHAR2(60); v_st VARCHAR2(30); v_rv NUMBER; v_cc NUMBER;
                     BEGIN jf_api.jf_registry_api.get_released_projection(1,v_ref,v_st,v_rv,v_cc);
                           DBMS_OUTPUT.PUT_LINE('OK:' || v_ref); END; /""",
        "AO-036": """DECLARE v_c VARCHAR2(60); v_a VARCHAR2(40); v_p VARCHAR2(40);
                             v_t VARCHAR2(10); v_n VARCHAR2(4000); v_v NUMBER;
                     BEGIN jf_api.jf_crown_api.get_assessment_view(3,v_c,v_a,v_p,v_t,v_n,v_v); END; /""",
        "AO-037": """DECLARE v_c VARCHAR2(60); v_a VARCHAR2(40); v_p VARCHAR2(40);
                             v_t VARCHAR2(10); v_n VARCHAR2(4000); v_v NUMBER;
                     BEGIN jf_api.jf_crown_api.get_assessment_view(5,v_c,v_a,v_p,v_t,v_n,v_v); END; /""",
        "AO-038": """BEGIN
                       jf_api.jf_review_api.reassign_case(9, 7, 8, 'Regional reassignment test');
                       DBMS_OUTPUT.PUT_LINE('OK');
                       ROLLBACK;
                     END; /""",
        "AO-040": """DECLARE v_ev NUMBER; v_dh VARCHAR2(1);
                     BEGIN jf_api.jf_handoff_internal.emit_outbox_event('FORGE','JF-DEMO-001',1,1,'POLICE','COURT_REGISTRY',1,'FG-40','x','MILESTONE',v_ev,v_dh); END; /""",
        "AO-044": """DECLARE v_st VARCHAR2(30);
                     BEGIN jf_api.jf_crown_api.review_and_close_info_request(1, v_st); END; /""",
    }

    sql = sql_map.get(eid)
    if not sql:
        return "DENY", f"unmapped vector {eid}"
    out = run(user, sql)
    errs = errors(out)
    if errs:
        return "DENY", f"errs={errs}"
    return "ALLOW", out.strip().splitlines()[-1][:80] if out.strip() else "ok"


def main() -> int:
    ap = argparse.ArgumentParser(description="JusticeFlow independent policy oracle tests")
    ap.add_argument("--json", dest="json_path", default="", help="write JSON results compatible with manage_rules.py")
    args = ap.parse_args()

    if not ADMIN_PWD or not TEST_PWD:
        print("FAIL: missing DB_PASSWORD/ORACLE_PWD or JFLOW_TEST_PASSWORD in .env", file=sys.stderr)
        return 1

    with ORACLE_CSV.open(newline="", encoding="utf-8") as fh:
        vectors = list(csv.DictReader(fh))

    results = []
    passed = 0
    failed = 0

    for vec in vectors:
        eid = vec["expectation_id"]
        expected = vec["expected"].strip().upper()
        rules = [r.strip() for r in vec.get("rule_ids", "").split(";") if r.strip()]
        actual, detail = eval_vector(vec)
        ok = actual == expected
        if ok:
            passed += 1
        else:
            failed += 1
        print(f"[{'PASS' if ok else 'FAIL'}] {eid} {vec['persona_alias']} {vec['operation']} expected={expected} actual={actual}: {detail}")
        results.append({"name": f"oracle_{eid}_{vec['operation']}", "rules": rules, "passed": ok, "detail": f"expected={expected} actual={actual} ({detail})"})

    # JF-SEC-016 / SC-019: Deliberate entitlement mutation detection test
    ao008 = next(v for v in vectors if v["expectation_id"] == "AO-008")
    mut_id = 99008
    try:
        # 1. Inject wrong active assignment for JF_N_CROWN_B (principal 8) on JF-DEMO-001 (case 1)
        run(
            "ADMIN",
            f"""INSERT INTO jf_sec.jf_case_assignment (assignment_id, case_id, assignee_id, assigned_by, assignment_role, active_flag)
                VALUES ({mut_id}, 1, 8, 10, 'PRIMARY_COUNSEL', 'Y');
                COMMIT;""",
        )
        # 2. Re-run AO-008 -> oracle MUST detect ALLOW (breach vs expected DENY)!
        mut_actual, mut_detail = eval_vector(ao008)
        detected = mut_actual == "ALLOW"
    finally:
        # 3. Always restore baseline
        run("ADMIN", f"DELETE FROM jf_sec.jf_case_assignment WHERE assignment_id = {mut_id};\nCOMMIT;")

    # 4. Re-run AO-008 -> must be DENY again!
    restored_actual, restored_detail = eval_vector(ao008)
    restored_ok = restored_actual == "DENY"
    mut_ok = detected and restored_ok
    if mut_ok:
        passed += 1
    else:
        failed += 1
    mut_msg = f"mutated_actual={mut_actual} (detected={detected}) restored_actual={restored_actual} ({restored_detail})"
    print(f"[{'PASS' if mut_ok else 'FAIL'}] test_deliberate_entitlement_mutation (JF-SEC-016): {mut_msg}")
    results.append({"name": "test_deliberate_entitlement_mutation", "rules": ["JF-SEC-016"], "passed": mut_ok, "detail": mut_msg})

    print(f"\nSUMMARY: {passed}/{passed + failed} passed, {failed} failed (vectors={len(vectors)} + 1 mutation test)")

    if args.json_path:
        out_path = Path(args.json_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps({"suite": "justiceflow-oracle", "results": results}, indent=2))
        print(f"JSON written: {out_path}")

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
