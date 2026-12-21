#!/usr/bin/env python3
"""
wave6_handoff_tests.py (CLI)
=====================================

Purpose:
    Wave 6 database tests for WO-6D hand-off delivery (sql/12_api_handoff.sql) on live Oracle AI Database 26ai Free
    (oracle23ai-lite, FREEPDB1):
      * REFERRAL_RELEASED delivery: JF_REVIEW_API.CONFIRM_INSTRUMENT_AND_RELEASE now creates a PENDING registry receipt
        in the same transaction (JF_HANDOFF_INTERNAL.DELIVER_RELEASE_TO_REGISTRY). The registry of the court location
        sees it, the other location does not, the registry acknowledges and registers (court file, rolled back), a
        replay creates nothing twice, and a failed delivery (inactive court location) rolls everything back.
      * JF_ACCESS_ADMIN_API.APPROVE_ROLE_CHANGE now writes the effective membership (capability changes on the next
        call, self-approval and unparseable scopes refused, duplicate refused, revoke then re-request works).
      * Source invariants of the new file.
    RCC_SUBMITTED delivery to Crown (police submit -> Crown intake) is NOT tested: it is blocked by the VPD insert
    check on JF_PROSECUTION_CASE (see the WO-6D report); the procedure ships but is not called from certify_submit.
    Reuses the helpers of db_tests.py (including the @@ per-run tag).

Usage Examples:
    python3 examples/justiceflow/tests/wave6_handoff_tests.py
    python3 examples/justiceflow/tests/wave6_handoff_tests.py -k role
    python3 examples/justiceflow/tests/wave6_handoff_tests.py --json "$OFW_WORK_DIR/justiceflow/test-results/wave6/jf-wave6-handoff.json"

Output / exit codes:
    One PASS/FAIL line per test with its rule IDs and a summary.
    0 = all passed, 1 = any test failed.

State handling (re-runnable, safe to run twice in a row):
    * Registry flow fixtures: committed by the admin account on curated case 16 (decisions plus two APPROVED releases,
      versions 77 and 78) and removed again in a finally block together with every outbox, inbox, receipt and release
      row they produced. The court file registration runs in one registry session that ends with ROLLBACK, so no court
      file survives (court files cannot be deleted by the admin account because of the VPD policy).
    * The inactive court location test sets N_CRT_NORTHRIDGE inactive and restores it in a finally block.
    * Role approval: memberships and access requests created for JF_N_POL_B are deleted by the admin account.
    * Append-only audit, workflow and role-change rows survive by design and every other suite tolerates them.
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Callable, Dict, List, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))

import db_tests as base  # noqa: E402
from db_tests import (  # noqa: E402
    ADMIN_PWD,
    BUILD_PWD,
    TEST_PWD,
    expect_error,
    expect_ok,
    expect_public_denied,
    run,
    scalar,
)

TAG = base.RUN_TAG
SQL_FILE = Path(__file__).resolve().parents[1] / "sql" / "12_api_handoff.sql"
CASE = 16
AVER = 16
CORR = "JF-DEMO-016"

TESTS: List[Tuple[str, List[str], Callable[[], Tuple[bool, str]]]] = []


def test(name: str, rules: List[str]):
    def wrap(fn: Callable[[], Tuple[bool, str]]):
        TESTS.append((name, rules, fn))
        return fn
    return wrap


def admin_int(query: str) -> int:
    try:
        return int(scalar("ADMIN", query))
    except ValueError:
        return -1


def admin_exec(sql: str) -> str:
    return run("ADMIN", sql)


def marker(out: str, key: str) -> str:
    m = re.search(re.escape(key) + r"=(\S+)", out)
    return m.group(1) if m else ""


COUNT_QUERIES: Dict[str, str] = {
    "outbox": "SELECT COUNT(*) FROM jf_data.jf_outbox_event",
    "inbox": "SELECT COUNT(*) FROM jf_data.jf_inbox_receipt",
    "registry_receipt": "SELECT COUNT(*) FROM jf_data.jf_registry_receipt",
    "release": "SELECT COUNT(*) FROM jf_data.jf_charging_release",
    "referral_allegation": "SELECT COUNT(*) FROM jf_data.jf_referral_allegation",
    "allegation_decision": "SELECT COUNT(*) FROM jf_data.jf_allegation_decision",
    "membership": "SELECT COUNT(*) FROM jf_sec.jf_membership",
    "access_request": "SELECT COUNT(*) FROM jf_sec.jf_access_request",
    "court_location_active": "SELECT COUNT(*) FROM jf_data.jf_court_location WHERE active_flag = 'Y'",
}


def snapshot_counts() -> Dict[str, int]:
    return {k: admin_int(q) for k, q in COUNT_QUERIES.items()}


BASELINE: Dict[str, int] = {}

# =========================================================================
# 1. Release delivery to the registry (JF-XCTX-003/005/006, JF-REG-001, JF-TXN-001)
# =========================================================================

FIXTURE_SQL = f"""DECLARE
  v_buf  VARCHAR2(4000);
  v_hash VARCHAR2(64);
  v_rel  NUMBER;
BEGIN
  INSERT INTO jf_data.jf_allegation_decision (allegation_id, assessment_version_id, decision_status, reason_code, reason_text, decided_by)
    VALUES (31, {AVER}, 'FINAL_APPROVE', 'EVID_SUFF', 'WO6D @@ fixture', 7);
  INSERT INTO jf_data.jf_allegation_decision (allegation_id, assessment_version_id, decision_status, reason_code, reason_text, decided_by)
    VALUES (32, {AVER}, 'PROPOSED_DECLINE', 'EVID_INSUFF', 'WO6D @@ fixture', 7);
  v_buf := 'CASE={CASE}|AVER={AVER}';
  FOR r IN (SELECT d.allegation_id, a.allegation_code, d.decision_status
              FROM jf_data.jf_allegation_decision d
              JOIN jf_data.jf_allegation a ON a.allegation_id = d.allegation_id
             WHERE d.assessment_version_id = {AVER}
             ORDER BY d.allegation_id) LOOP
    v_buf := v_buf || '|' || r.allegation_id || ':' || r.allegation_code || ':' || r.decision_status;
  END LOOP;
  SELECT LOWER(RAWTOHEX(STANDARD_HASH(v_buf, 'SHA256'))) INTO v_hash FROM dual;
  FOR v IN 77..78 LOOP
    INSERT INTO jf_data.jf_charging_release (case_id, release_version, assessment_version_id, snapshot_hash, status)
      VALUES ({CASE}, v, {AVER}, v_hash, 'APPROVED')
      RETURNING release_id INTO v_rel;
    INSERT INTO jf_data.jf_referral_allegation (release_id, allegation_id, party_id, approved_charge_code, released_summary)
      VALUES (v_rel, 31, 16, 'STAT-01', 'WO6D @@ fixture');
    DBMS_OUTPUT.PUT_LINE('REL' || v || '=' || v_rel);
  END LOOP;
  COMMIT;
END;
/"""

CLEANUP_SQL = f"""DELETE FROM jf_data.jf_inbox_receipt WHERE event_id IN (SELECT event_id FROM jf_data.jf_outbox_event WHERE correlation_id = '{CORR}');
DELETE FROM jf_data.jf_registry_receipt WHERE release_id IN (SELECT release_id FROM jf_data.jf_charging_release WHERE case_id = {CASE});
DELETE FROM jf_data.jf_outbox_event WHERE correlation_id = '{CORR}';
DELETE FROM jf_data.jf_referral_allegation WHERE release_id IN (SELECT release_id FROM jf_data.jf_charging_release WHERE case_id = {CASE});
DELETE FROM jf_data.jf_charging_release WHERE case_id = {CASE};
DELETE FROM jf_data.jf_allegation_decision WHERE assessment_version_id = {AVER};
UPDATE jf_data.jf_court_location SET active_flag = 'Y' WHERE location_code = 'N_CRT_NORTHRIDGE';
COMMIT;"""


def setup_fixture() -> Tuple[int, int, str]:
    pre = admin_int(f"SELECT COUNT(*) FROM jf_data.jf_allegation_decision WHERE assessment_version_id = {AVER}")
    pre_rel = admin_int(f"SELECT COUNT(*) FROM jf_data.jf_charging_release WHERE case_id = {CASE}")
    if pre != 0 or pre_rel != 0:
        return 0, 0, f"fixture precondition failed: decisions={pre} releases={pre_rel} on case {CASE}"
    out = admin_exec(FIXTURE_SQL)
    r77, r78 = marker(out, "REL77"), marker(out, "REL78")
    if not r77 or not r78:
        return 0, 0, f"fixture failed: {out.strip()[:300]}"
    return int(r77), int(r78), ""


def confirm_block(rel: int, key: str) -> str:
    return f"""DECLARE v_ev NUMBER;
BEGIN
  jf_api.jf_review_api.confirm_instrument_and_release({rel}, 'INST-WO6D-@@', '{key}', v_ev);
  COMMIT;
  DBMS_OUTPUT.PUT_LINE('OK:ev=' || v_ev);
END;
/"""


def inbox_scan(rel: int, extra: str = "") -> str:
    return f"""DECLARE
  v_tot NUMBER; v_cnt NUMBER; v_rid jf_api.jf_types.t_num_tab; v_rel jf_api.jf_types.t_num_tab; v_ver jf_api.jf_types.t_num_tab;
  v_st jf_api.jf_types.t_vc2_tab; v_at jf_api.jf_types.t_vc2_tab; v_cc jf_api.jf_types.t_num_tab; v_nt jf_api.jf_types.t_vc2_tab;
  v_rv jf_api.jf_types.t_num_tab; v_hit NUMBER := 0; v_rcpt NUMBER; v_rver NUMBER; v_stat VARCHAR2(40); v_chg NUMBER; v_rowv NUMBER;
BEGIN
  jf_api.jf_workspace_api.list_referral_inbox(1, 100, v_tot, v_cnt, v_rid, v_rel, v_ver, v_st, v_at, v_cc, v_nt, v_rv);
  FOR i IN 1..v_cnt LOOP
    IF v_rel(i) = {rel} THEN v_hit := 1; v_rcpt := v_rid(i); v_rver := v_ver(i); v_stat := v_st(i); v_chg := v_cc(i); v_rowv := v_rv(i); END IF;
  END LOOP;
  {extra}
END;
/"""


@test("ho_release_delivers_pending_receipt", ["JF-XCTX-003", "JF-XCTX-005", "JF-XCTX-006", "JF-REG-001", "JF-TXN-001"])
def _t_release_flow() -> Tuple[bool, str]:
    r77, r78, err = setup_fixture()
    if err:
        return False, err
    try:
        ok_conf, d_conf = expect_ok("JF_N_CROWN_SUP", confirm_block(r77, "KEY-WO6D-REL77-@@"))
        if not ok_conf:
            return False, f"confirm failed: {d_conf}"
        ev = admin_int(f"SELECT COUNT(*) FROM jf_data.jf_outbox_event WHERE correlation_id = '{CORR}' AND event_type = 'REFERRAL_RELEASED' AND entity_id = {r77}")
        inbox = admin_int(
            f"SELECT COUNT(*) FROM jf_data.jf_inbox_receipt i JOIN jf_data.jf_outbox_event e ON e.event_id = i.event_id "
            f"WHERE e.correlation_id = '{CORR}' AND i.recipient_context = 'COURT_REGISTRY' AND i.status = 'PROCESSED'")
        rcpt = admin_int(
            f"SELECT COUNT(*) FROM jf_data.jf_registry_receipt r JOIN jf_data.jf_court_location l ON l.location_id = r.location_id "
            f"JOIN jf_data.jf_charging_release c ON c.release_id = r.release_id "
            f"WHERE r.release_id = {r77} AND r.status = 'PENDING' AND r.received_version = 77 AND l.location_code = 'N_CRT_NORTHRIDGE' "
            f"AND r.payload_checksum = c.snapshot_hash")
        files = admin_int("SELECT COUNT(*) FROM jf_data.jf_court_file WHERE correlation_id = '" + CORR + "'")
        rcpt_id = admin_int(f"SELECT receipt_id FROM jf_data.jf_registry_receipt WHERE release_id = {r77}")

        # replay of the same release: refused (release already RELEASED), no second receipt or event
        first_ev = admin_int(f"SELECT event_id FROM jf_data.jf_outbox_event WHERE idempotency_key = 'KEY-WO6D-REL77-{TAG}'")
        rep_out = run("JF_N_CROWN_SUP", confirm_block(r77, "KEY-WO6D-REL77-@@"))
        ok_rep = f"OK:ev={first_ev}" in rep_out
        d_rep = "replay returns the original event " + str(first_ev)
        # payload mismatch under one key is covered by the police submit test (same replay_check function)
        again = admin_int(f"SELECT COUNT(*) FROM jf_data.jf_registry_receipt WHERE release_id = {r77}")
        ev2 = admin_int(f"SELECT COUNT(*) FROM jf_data.jf_outbox_event WHERE correlation_id = '{CORR}' AND entity_id = {r77}")

        # registry of the court location sees PENDING and the charge count; the other location does not
        seen = expect_ok("JF_N_REGISTRY", inbox_scan(
            r77, "IF v_hit = 1 AND v_stat = 'PENDING' AND v_rver = 77 AND v_chg = 1 THEN DBMS_OUTPUT.PUT_LINE('OK:pending status=' || v_stat || ' charges=' || v_chg); "
                 "ELSE DBMS_OUTPUT.PUT_LINE('BAD:hit=' || v_hit || ' stat=' || v_stat); END IF;"))
        hidden = expect_ok("JF_C_REGISTRY", inbox_scan(
            r77, "IF v_hit = 0 THEN DBMS_OUTPUT.PUT_LINE('OK:other location sees nothing'); ELSE DBMS_OUTPUT.PUT_LINE('BAD:leak'); END IF;"))
        other_ack = expect_public_denied(
            "JF_C_REGISTRY",
            f"DECLARE v_nv NUMBER; BEGIN jf_api.jf_registry_api.acknowledge_referral({rcpt_id}, 1, v_nv); END;\n/")

        # ISS-039: acknowledge and register in ONE registry session that ends with ROLLBACK (no court file survives). The
        # registration uses the case reference and tier stored on the receipt at delivery; the registry never reads Crown records.
        reg = expect_ok("JF_N_REGISTRY", inbox_scan(
            r77,
            """DECLARE v_nv NUMBER; v_cf NUMBER; v_dh VARCHAR2(1); v_ft NUMBER; v_fc NUMBER; v_fid jf_api.jf_types.t_num_tab;
       v_ref jf_api.jf_types.t_vc2_tab; v_fs jf_api.jf_types.t_vc2_tab; v_tr jf_api.jf_types.t_vc2_tab; v_rv2 jf_api.jf_types.t_num_tab;
       v_cc2 jf_api.jf_types.t_num_tab; v_hc jf_api.jf_types.t_num_tab; v_rw jf_api.jf_types.t_num_tab; v_found NUMBER := 0;
  BEGIN
    jf_api.jf_registry_api.acknowledge_referral(v_rcpt, v_rowv, v_nv);
    jf_api.jf_registry_api.register_court_file(v_rcpt, 'CF-WO6D-@@', 'K-WO6D-REG-@@', v_cf, v_dh);
    jf_api.jf_workspace_api.list_court_files_page(1, 100, v_ft, v_fc, v_fid, v_ref, v_fs, v_tr, v_rv2, v_cc2, v_hc, v_rw);
    FOR i IN 1..v_fc LOOP
      IF v_ref(i) = 'CF-WO6D-@@' AND v_rv2(i) = 77 AND v_cc2(i) = 1 AND v_tr(i) = 'P2' THEN v_found := 1; END IF;
    END LOOP;
    IF v_hit = 1 AND v_cf IS NOT NULL AND v_found = 1 THEN DBMS_OUTPUT.PUT_LINE('OK:registered court file ' || v_cf || ' for release 77 (tier from receipt)');
    ELSE DBMS_OUTPUT.PUT_LINE('BAD:hit=' || v_hit || ' cf=' || v_cf || ' found=' || v_found); END IF;
    ROLLBACK;
  END;
  """))
        other_reg = expect_public_denied(
            "JF_C_REGISTRY",
            f"DECLARE v_cf NUMBER; v_dh VARCHAR2(1); BEGIN jf_api.jf_registry_api.register_court_file({rcpt_id}, 'CF-WO6D-X-@@', 'K-WO6D-X-@@', v_cf, v_dh); END;\n/")
        no_case = expect_error("JF_N_REGISTRY", "DECLARE v NUMBER; BEGIN SELECT COUNT(*) INTO v FROM jf_data.jf_prosecution_case; END;\n/", "ORA-00942|ORA-01031")
        no_assess = expect_error("JF_N_REGISTRY", "DECLARE v NUMBER; BEGIN SELECT COUNT(*) INTO v FROM jf_data.jf_assessment_version; END;\n/", "ORA-00942|ORA-01031")
        no_api = expect_error("JF_N_REGISTRY", "DECLARE v NUMBER; v2 NUMBER; v3 jf_api.jf_types.t_num_tab; BEGIN NULL; jf_api.jf_casework_api.list_reason_codes(v, v3, v3); END;\n/", "PLS-00201|ORA-06550|PLS-00905")
        reg_code = "n/a"
        files_after = admin_int("SELECT COUNT(*) FROM jf_data.jf_court_file WHERE correlation_id = '" + CORR + "'")
        # minimum release payload: receipt columns are fixed and nothing from the assessment can be found in registry-visible text
        cols = scalar("ADMIN", "SELECT LISTAGG(column_name, ',') WITHIN GROUP (ORDER BY column_id) FROM dba_tab_columns WHERE owner = 'JF_DATA' AND table_name = 'JF_REGISTRY_RECEIPT'")
        canary = admin_int(
            f"SELECT COUNT(*) FROM (SELECT r.case_correlation_id || r.clarification_note || r.payload_checksum AS t FROM jf_data.jf_registry_receipt r WHERE r.release_id = {r77} "
            f"UNION ALL SELECT a.released_summary FROM jf_data.jf_referral_allegation a WHERE a.release_id = {r77}) WHERE UPPER(t) LIKE '%INTERNAL ASSESSMENT NOTE%' OR UPPER(t) LIKE '%RESTRICTED%'")
        payload_ok = (cols == "RECEIPT_ID,RELEASE_ID,LOCATION_ID,RECEIVED_VERSION,PAYLOAD_CHECKSUM,STATUS,CLARIFICATION_NOTE,CREATED_AT,ROW_VERSION,CASE_CORRELATION_ID,SENSITIVITY_TIER"
                      and canary == 0)
        still = admin_int(f"SELECT COUNT(*) FROM jf_data.jf_registry_receipt WHERE release_id = {r77} AND status = 'PENDING'")
        ok = (ev == 1 and inbox == 1 and rcpt == 1 and files == 0 and ok_rep and again == 1 and ev2 == 1
              and seen[0] and hidden[0] and other_ack[0] and reg[0] and still == 1
              and files_after == 0 and other_reg[0] and no_case[0] and no_assess[0] and no_api[0] and payload_ok)
        return ok, (f"event={ev} inbox={inbox} pending_receipt_ok={rcpt} court_files_before_register={files} | replay={d_rep} "
                    f"receipts_after_replay={again} events_after_replay={ev2} | {seen[1]} | {hidden[1]} | other_ack={other_ack[1]} | "
                    f"{reg[1]} | court_files_after_rollback={files_after} other_location_register={other_reg[1]} registry_select_case={no_case[1]} registry_select_assessment={no_assess[1]} casework_api={no_api[1]} release_payload_columns={cols} restricted_text_hits={canary} | receipt_still_pending_after_rollback={still}")
    finally:
        admin_exec(CLEANUP_SQL)


@test("ho_release_delivery_failure_rolls_back", ["JF-TXN-001", "JF-XCTX-005", "JF-SEC-004"])
def _t_release_failure() -> Tuple[bool, str]:
    r77, r78, err = setup_fixture()
    if err:
        return False, err
    try:
        admin_exec("UPDATE jf_data.jf_court_location SET active_flag = 'N' WHERE location_code = 'N_CRT_NORTHRIDGE';\nCOMMIT;")
        out = run("JF_N_CROWN_SUP", f"""DECLARE v_ev NUMBER;
BEGIN
  BEGIN
    jf_api.jf_review_api.confirm_instrument_and_release({r78}, 'INST-WO6D-@@', 'KEY-WO6D-REL78-@@', v_ev);
    DBMS_OUTPUT.PUT_LINE('BAD:no error');
  EXCEPTION
    WHEN OTHERS THEN
      DBMS_OUTPUT.PUT_LINE('ERR=' || SQLCODE || ' MSG=' || SUBSTR(SQLERRM, 1, 80));
  END;
  COMMIT;
END;
/""")
        uniform = "ERR=-20100" in out and "JF-ACCESS-DENIED" in out
        st = scalar("ADMIN", f"SELECT status FROM jf_data.jf_charging_release WHERE release_id = {r78}")
        no_event = admin_int("SELECT COUNT(*) FROM jf_data.jf_outbox_event WHERE idempotency_key = 'KEY-WO6D-REL78-@@'")
        no_rcpt = admin_int(f"SELECT COUNT(*) FROM jf_data.jf_registry_receipt WHERE release_id = {r78}")
        no_inst = scalar("ADMIN", f"SELECT NVL(instrument_ref, 'NONE') FROM jf_data.jf_charging_release WHERE release_id = {r78}")
        audit = scalar(
            "ADMIN",
            "SELECT internal_code FROM (SELECT internal_code FROM jf_sec.jf_access_audit_event WHERE actor_username = 'JF_N_CROWN_SUP' "
            "AND action_code = 'DELIVER' ORDER BY access_audit_id DESC) WHERE ROWNUM = 1")
        # restore the location; the same release now delivers
        admin_exec("UPDATE jf_data.jf_court_location SET active_flag = 'Y' WHERE location_code = 'N_CRT_NORTHRIDGE';\nCOMMIT;")
        ok_retry, d_retry = expect_ok("JF_N_CROWN_SUP", confirm_block(r78, "KEY-WO6D-REL78-@@"))
        later = admin_int(f"SELECT COUNT(*) FROM jf_data.jf_registry_receipt WHERE release_id = {r78} AND status = 'PENDING'")
        ok = (uniform and st == "APPROVED" and no_event == 0 and no_rcpt == 0 and no_inst == "NONE"
              and audit == "DELIVER_LOCATION_UNAVAILABLE" and ok_retry and later == 1)
        return ok, (f"uniform_denial={uniform} release_status={st} outbox_rows={no_event} receipts={no_rcpt} instrument={no_inst} "
                    f"audited_internal_code={audit} | retry_after_restore={d_retry} receipts={later}")
    finally:
        admin_exec(CLEANUP_SQL)


# =========================================================================
# 2. Effective role approval (JF-SEC-007, JF-SEC-006)
# =========================================================================

PRINCIPAL = 2  # JF_N_POL_B (police officer, unit N_POL_DET_B)
SCOPE_OK = "REGION:NORTH;UNIT:N_POL_DET_B"


def sup_gate_code() -> str:
    """Calls a JFR_POLICE_SUP gated procedure as JF_N_POL_B and returns the audited internal denial code."""
    run("JF_N_POL_B", """DECLARE v_ev NUMBER; v_nv NUMBER;
BEGIN
  jf_api.jf_police_api.certify_submit(999999999, 1, 'K-WO6D-@@', v_ev, v_nv);
EXCEPTION
  WHEN OTHERS THEN NULL;
END;
/""")
    return scalar(
        "ADMIN",
        "SELECT internal_code FROM (SELECT internal_code FROM jf_sec.jf_access_audit_event WHERE actor_username = 'JF_N_POL_B' "
        "AND action_code = 'CERTIFY_SUBMIT' ORDER BY access_audit_id DESC) WHERE ROWNUM = 1")


def request_role(scope: str) -> int:
    out = run("JF_N_ACCESS_ADMIN_A", f"""DECLARE v_req NUMBER;
BEGIN
  jf_api.jf_access_admin_api.request_role_change({PRINCIPAL}, 'JFR_POLICE_SUP', '{scope}', 'WO6D-@@', v_req);
  COMMIT;
  DBMS_OUTPUT.PUT_LINE('REQ=' || v_req);
END;
/""")
    m = marker(out, "REQ")
    return int(m) if m else -1


def approve_block(req: int) -> str:
    return f"""DECLARE v_nv NUMBER;
BEGIN
  jf_api.jf_access_admin_api.approve_role_change({req}, 1, 'WO6D-@@', v_nv);
  COMMIT;
  DBMS_OUTPUT.PUT_LINE('OK:nv=' || v_nv);
END;
/"""


def active_membership() -> int:
    return admin_int(
        f"SELECT NVL(MAX(membership_id), 0) FROM jf_sec.jf_membership WHERE principal_id = {PRINCIPAL} "
        "AND role_code = 'JFR_POLICE_SUP' AND active_flag = 'Y'")


@test("ho_role_approval_creates_effective_membership", ["JF-SEC-007", "JF-SEC-006", "JF-SEC-009"])
def _t_role_approval() -> Tuple[bool, str]:
    base_mem = admin_int(f"SELECT COUNT(*) FROM jf_sec.jf_membership WHERE principal_id = {PRINCIPAL}")
    try:
        before = sup_gate_code()
        req = request_role(SCOPE_OK)
        if req < 0:
            return False, "request failed"

        # self approval and a target-principal approval are refused (distinct second administrator)
        self_ok, self_d = expect_error(
            "JF_N_ACCESS_ADMIN_A", approve_block(req), "ORA-20107", "JF-SEC-007")
        pending = scalar("ADMIN", f"SELECT status FROM jf_sec.jf_access_request WHERE request_id = {req}")

        # unparseable and unknown scopes are rejected and leave the request pending
        bad = []
        for scope in ("NORTH", "REGION:NOWHERE", "REGION:NORTH;UNIT:C_POL_DET_A", "REGION:NORTH;PLACE:X", "REGION:NORTH"):
            breq = request_role(scope)
            ok_b, d_b = expect_error("JF_N_ACCESS_ADMIN_B", approve_block(breq), "ORA-20160")
            st = scalar("ADMIN", f"SELECT status FROM jf_sec.jf_access_request WHERE request_id = {breq}")
            bad.append(ok_b and st == "PENDING")
        no_mem_yet = active_membership()

        # independent approval writes the effective membership with the parsed scope
        ok_app, d_app = expect_ok("JF_N_ACCESS_ADMIN_B", approve_block(req))
        mid = active_membership()
        scope_ok = admin_int(
            f"SELECT COUNT(*) FROM jf_sec.jf_membership WHERE membership_id = {mid} AND region_code = 'NORTH' "
            "AND org_unit_code = 'N_POL_DET_B' AND location_code IS NULL AND effective_to IS NULL")
        events = admin_int(
            f"SELECT COUNT(*) FROM jf_sec.jf_role_change_event WHERE principal_id = {PRINCIPAL} AND role_code = 'JFR_POLICE_SUP' "
            f"AND action_code = 'GRANT' AND safe_detail LIKE 'Membership {mid} %'")
        audit = admin_int(
            f"SELECT COUNT(*) FROM jf_sec.jf_business_audit_event WHERE operation_code = 'APPROVE_ROLE_CHANGE' "
            f"AND outcome_code = 'ALLOW' AND safe_detail LIKE '%membership {mid}'")
        after = sup_gate_code()

        # duplicate active membership refused
        dreq = request_role(SCOPE_OK)
        dup_ok, dup_d = expect_error("JF_N_ACCESS_ADMIN_B", approve_block(dreq), "ORA-20161")

        # revoke removes the capability; re-request and approve works again
        rev = run("JF_N_ACCESS_ADMIN_A", f"BEGIN jf_api.jf_access_admin_api.revoke_membership({mid}); COMMIT; END;\n/")
        revoked = sup_gate_code()
        rreq = request_role(SCOPE_OK)
        ok_re, d_re = expect_ok("JF_N_ACCESS_ADMIN_B", approve_block(rreq))
        mid2 = active_membership()
        regranted = sup_gate_code()
        run("JF_N_ACCESS_ADMIN_A", f"BEGIN jf_api.jf_access_admin_api.revoke_membership({mid2}); COMMIT; END;\n/")
        final = sup_gate_code()

        ok = (before == "POL_SUP_REQUIRED" and self_ok and pending == "PENDING" and all(bad) and no_mem_yet == 0
              and ok_app and mid > 0 and scope_ok == 1 and events == 1 and audit >= 1 and after == "RPT_NOT_IN_UNIT"
              and dup_ok and not re.search(r"ORA-\d{5}", rev) and revoked == "POL_SUP_REQUIRED"
              and ok_re and mid2 > 0 and mid2 != mid and regranted == "RPT_NOT_IN_UNIT" and final == "POL_SUP_REQUIRED")
        return ok, (f"gate before={before} after={after} revoked={revoked} regranted={regranted} final={final} | self={self_d} | "
                    f"bad_scopes_rejected={bad} | approve={d_app} membership={mid} scope_ok={scope_ok} role_events={events} audit_rows={audit} | "
                    f"duplicate={dup_d} | re-request={d_re} membership={mid2}")
    finally:
        admin_exec(
            f"DELETE FROM jf_sec.jf_membership WHERE principal_id = {PRINCIPAL} AND role_code = 'JFR_POLICE_SUP';\n"
            "DELETE FROM jf_sec.jf_access_request WHERE reason_text = 'WO6D-" + TAG + "';\nCOMMIT;")
        left = admin_int(f"SELECT COUNT(*) FROM jf_sec.jf_membership WHERE principal_id = {PRINCIPAL}")
        if left != base_mem:
            print(f"WARNING: membership count for principal {PRINCIPAL} is {left}, expected {base_mem}")


@test("ho_role_approval_wrong_role_denied", ["JF-SEC-007", "JF-SEC-004"])
def _t_role_wrong() -> Tuple[bool, str]:
    return expect_error("JF_N_POL_A", "DECLARE v_nv NUMBER; BEGIN jf_api.jf_access_admin_api.approve_role_change(1, 1, 'x', v_nv); END;\n/", "ORA-20100|PLS-00201")


# =========================================================================
# 3. Police submit -> trusted hand-off -> independent Crown intake record (ISS-038, ADR-012)
# =========================================================================

INTAKE_DECL = ("v_tot NUMBER; v_cnt NUMBER; v_ids jf_api.jf_types.t_num_tab; v_corr jf_api.jf_types.t_vc2_tab; "
               "v_st jf_api.jf_types.t_vc2_tab; v_tier jf_api.jf_types.t_vc2_tab; v_rv jf_api.jf_types.t_num_tab; "
               "v_rec jf_api.jf_types.t_vc2_tab; v_ac jf_api.jf_types.t_num_tab; v_hit NUMBER := 0; v_case NUMBER; v_alc NUMBER; v_stt VARCHAR2(30);")


def intake_scan(corr: str) -> str:
    return f"""DECLARE {INTAKE_DECL}
BEGIN
  jf_api.jf_casework_api.list_intake_page(1, 100, v_tot, v_cnt, v_ids, v_corr, v_st, v_tier, v_rv, v_rec, v_ac);
  FOR i IN 1..v_cnt LOOP
    IF v_corr(i) = '{corr}' THEN v_hit := 1; v_case := v_ids(i); v_alc := v_ac(i); v_stt := v_st(i); END IF;
  END LOOP;
  DBMS_OUTPUT.PUT_LINE('HIT=' || v_hit || ' CASE=' || NVL(TO_CHAR(v_case), '0') || ' ALC=' || NVL(TO_CHAR(v_alc), '0') || ' ST=' || NVL(v_stt, 'NONE'));
END;
/"""


def draft_block(inv_ref: str, agency: str, allegations: int, tail: str, party: str = "1") -> str:
    alleg = "".join(f"jf_api.jf_police_api.add_report_allegation(v_rvid, {party}, 'STAT-0{i}', 'WO6D allegation {i}', v_ra);\n  " for i in range(1, allegations + 1))
    return f"""DECLARE v_inv NUMBER; v_corr VARCHAR2(60); v_rep NUMBER; v_rvid NUMBER; v_ra NUMBER; v_nv NUMBER; v_ev NUMBER; v_nv2 NUMBER;
BEGIN
  jf_api.jf_police_api.start_investigation('{inv_ref}', 'WO6D hand-off flow', 'P2', v_inv, v_corr);
  jf_api.jf_police_api.create_rcc_draft(v_inv, '{agency}', 'WO6D narrative', v_rep, v_rvid);
  {alleg}jf_api.jf_police_api.submit_unit_review(v_rep, 1, v_nv);
  {tail}
END;
/"""


def cleanup_delivery(rep: str, corr: str) -> str:
    """ISS-040: remove the deletable rows a committed police flow created, scoped to this report and correlation, then verify
    with a separate query. The certified report version, the report, the investigation and the Crown case row stay (trigger
    JF-POL-002 and the VPD policies forbid deleting them for the admin account); they are reported by the caller."""
    admin_exec(
        f"DELETE FROM jf_data.jf_inbox_receipt WHERE event_id IN (SELECT event_id FROM jf_data.jf_outbox_event WHERE correlation_id = '{corr}');\n"
        f"DELETE FROM jf_data.jf_allegation WHERE case_id IN (SELECT i.case_id FROM jf_data.jf_crown_intake i JOIN jf_data.jf_police_report_version v "
        f"ON v.report_version_id = i.report_version_id WHERE v.report_id = {rep});\n"
        f"DELETE FROM jf_data.jf_crown_intake WHERE report_version_id IN (SELECT report_version_id FROM jf_data.jf_police_report_version WHERE report_id = {rep});\n"
        f"DELETE FROM jf_data.jf_case_party WHERE correlation_id = '{corr}';\n"
        f"DELETE FROM jf_data.jf_outbox_event WHERE correlation_id = '{corr}';\nCOMMIT;")
    left = scalar(
        "ADMIN",
        f"SELECT (SELECT COUNT(*) FROM jf_data.jf_outbox_event WHERE correlation_id = '{corr}') || '/' || "
        f"(SELECT COUNT(*) FROM jf_data.jf_crown_intake i JOIN jf_data.jf_police_report_version v ON v.report_version_id = i.report_version_id WHERE v.report_id = {rep}) || '/' || "
        f"(SELECT COUNT(*) FROM jf_data.jf_case_party WHERE correlation_id = '{corr}') FROM dual")
    return left


def band(user: str, plsql: str) -> str:
    return run(user, plsql)


@test("ho_police_submit_creates_independent_crown_case", ["JF-XCTX-005", "JF-XCTX-006", "JF-TXN-001", "JF-TXN-003", "JF-SEC-012", "JF-SEC-004", "JF-POL-001"])
def _t_rcc_delivery() -> Tuple[bool, str]:
    setup = run("JF_N_POL_A", draft_block(
        f"WO6D-A-{TAG}", f"RCC-WO6D-A-{TAG}", 2,
        "COMMIT;\n  DBMS_OUTPUT.PUT_LINE('REP=' || v_rep || ' VER=' || v_nv || ' CORR=' || v_corr);"))
    rep, ver, corr = marker(setup, "REP"), marker(setup, "VER"), marker(setup, "CORR")
    if not rep:
        return False, f"setup failed: {setup.strip()[:300]}"
    key = f"KEY-WO6D-A-{TAG}"
    ok_cert, d_cert = expect_ok("JF_N_POL_SUP", f"""DECLARE v_ev NUMBER; v_nv NUMBER; v_ev2 NUMBER; v_nv2 NUMBER;
BEGIN
  jf_api.jf_police_api.certify_submit({rep}, {ver}, '{key}', v_ev, v_nv);
  COMMIT;
  jf_api.jf_police_api.certify_submit({rep}, {ver}, '{key}', v_ev2, v_nv2);
  COMMIT;
  IF v_ev2 = v_ev THEN DBMS_OUTPUT.PUT_LINE('OK:ev=' || v_ev || ' replay_same_event=Y nv=' || v_nv || '/' || v_nv2);
  ELSE DBMS_OUTPUT.PUT_LINE('BAD:replay event ' || v_ev2); END IF;
END;
/""")
    events = admin_int(f"SELECT COUNT(*) FROM jf_data.jf_outbox_event WHERE correlation_id = '{corr}' AND event_type = 'RCC_SUBMITTED'")
    inbox = admin_int(f"SELECT COUNT(*) FROM jf_data.jf_inbox_receipt i JOIN jf_data.jf_outbox_event e ON e.event_id = i.event_id WHERE e.correlation_id = '{corr}' AND i.recipient_context = 'CROWN'")
    intakes = admin_int(
        f"SELECT COUNT(*) FROM jf_data.jf_crown_intake i JOIN jf_data.jf_police_report_version v ON v.report_version_id = i.report_version_id "
        f"WHERE v.report_id = {rep} AND i.status = 'RECEIVED' AND i.duplicate_flag = 'N' AND i.agency_ref = 'RCC-WO6D-A-{TAG}'")
    acked = scalar("ADMIN", f"SELECT version_status FROM jf_data.jf_police_report_version WHERE report_id = {rep}")
    allegs = admin_int(
        f"SELECT COUNT(*) FROM jf_data.jf_allegation a JOIN jf_data.jf_crown_intake i ON i.case_id = a.case_id "
        f"JOIN jf_data.jf_police_report_version v ON v.report_version_id = i.report_version_id WHERE v.report_id = {rep}")

    # mismatched payload under the same key (another report): uniform denial, audited
    mm_ok, mm_d = expect_public_denied("JF_N_POL_SUP", draft_block(
        f"WO6D-M-{TAG}", f"RCC-WO6D-M-{TAG}", 1,
        f"jf_api.jf_police_api.certify_submit(v_rep, v_nv, '{key}', v_ev, v_nv2);"))
    mm_code = scalar("ADMIN", "SELECT internal_code FROM (SELECT internal_code FROM jf_sec.jf_access_audit_event WHERE actor_username = 'JF_N_POL_SUP' "
                              "AND rule_id = 'JF-SEC-012' ORDER BY access_audit_id DESC) WHERE ROWNUM = 1")

    # Crown intake of the same region sees the case with 2 allegations; another region does not
    seen = band("JF_N_INTAKE", intake_scan(corr))
    other = band("JF_C_INTAKE", intake_scan(corr))
    hit = marker(seen, "HIT") == "1" and marker(seen, "ALC") == "2" and marker(seen, "ST") == "RECEIVED"
    hidden = marker(other, "HIT") == "0"
    case_id = marker(seen, "CASE")

    # the sender gets no read or modify right on the delivered record (owner principle)
    s1 = expect_error("JF_N_POL_SUP", "DECLARE v NUMBER; BEGIN SELECT COUNT(*) INTO v FROM jf_data.jf_prosecution_case; END;\n/", "ORA-00942|ORA-01031")
    s2 = expect_public_denied("JF_N_POL_SUP", f"""DECLARE {INTAKE_DECL}
BEGIN
  jf_api.jf_casework_api.list_intake_page(1, 100, v_tot, v_cnt, v_ids, v_corr, v_st, v_tier, v_rv, v_rec, v_ac);
END;
/""")
    s3 = expect_error("JF_N_POL_SUP", f"BEGIN UPDATE jf_data.jf_prosecution_case SET assessment_status = 'FINALIZED' WHERE case_id = {case_id or 0}; END;\n/", "ORA-00942|ORA-01031")
    s4 = expect_error("JF_N_POL_SUP", "BEGIN jf_sec.jf_handoff_pkg.begin_insert_case(1); END;\n/", "PLS-00201|PLS-00904|ORA-06550")
    ctx_left = scalar("ADMIN", "SELECT NVL(SYS_CONTEXT('JF_HANDOFF_CTX', 'OP'), 'CLEAR') FROM dual")
    ok = (ok_cert and events == 1 and inbox == 1 and intakes == 1 and acked == "ACKNOWLEDGED" and allegs == 2 and mm_ok and mm_code == "IDEMPOTENCY_PAYLOAD_MISMATCH"
          and hit and hidden and s1[0] and s2[0] and s3[0] and s4[0] and ctx_left == "CLEAR")
    left = cleanup_delivery(rep, corr)
    ok = ok and left == "0/0/0"
    return ok, (f"cleanup outbox/intake/case_party left={left} | " + f"certify+replay={d_cert} events={events} inbox={inbox} intake_rows={intakes} police_version={acked} allegations={allegs} | mismatch={mm_d} audited={mm_code} | "
                f"intake(N)={seen.strip()[:60]} intake(C) hidden={hidden} | sender: select={s1[1]} api={s2[1]} update={s3[1]} setter={s4[1]} | context after={ctx_left} | LEAK(not forced): certified report_id={rep} correlation={corr}")


@test("ho_duplicate_agency_ref_flagged_for_intake", ["JF-INT-001", "JF-XCTX-006", "JF-SEC-007"])
def _t_duplicate() -> Tuple[bool, str]:
    # JF_N_POL_B becomes a supervisor through the dual-control approval (WO-6D role approval), certifies a report whose agency
    # reference equals curated report 3 of another unit, and the membership is removed again.
    req = request_role(SCOPE_OK)
    try:
        ok_app, d_app = expect_ok("JF_N_ACCESS_ADMIN_B", approve_block(req))
        # unit A submits first (its intake carries the agency reference), then unit B submits the same reference
        out0 = run("JF_N_POL_SUP", draft_block(
            f"WO6D-D0-{TAG}", f"RCC-WO6D-D-{TAG}", 1,
            "jf_api.jf_police_api.certify_submit(v_rep, v_nv, 'KEY-WO6D-D0-@@', v_ev, v_nv2);\n  COMMIT;\n  DBMS_OUTPUT.PUT_LINE('REP=' || v_rep || ' CORR=' || v_corr);"))
        rep0, corr0 = marker(out0, "REP"), marker(out0, "CORR")
        if not rep0:
            return False, f"first certify failed: {out0.strip()[:300]}"
        # unit B uses its own registered party so no curated party id appears in unit B party choices (the certified report stays)
        pout = run("JF_N_POL_B", f"""DECLARE v_p NUMBER;
BEGIN
  jf_api.jf_casework_api.register_party('WO6D Dup Party {TAG}', v_p);
  COMMIT;
  DBMS_OUTPUT.PUT_LINE('PARTY=' || v_p);
END;
/""")
        pid_b = marker(pout, "PARTY")
        if not pid_b:
            return False, f"register_party failed: {pout.strip()[:300]}"
        out = run("JF_N_POL_B", draft_block(
            f"WO6D-D-{TAG}", f"RCC-WO6D-D-{TAG}", 1,
            "jf_api.jf_police_api.certify_submit(v_rep, v_nv, 'KEY-WO6D-D-@@', v_ev, v_nv2);\n  COMMIT;\n  DBMS_OUTPUT.PUT_LINE('REP=' || v_rep || ' CORR=' || v_corr);", party=pid_b))
        rep, corr = marker(out, "REP"), marker(out, "CORR")
        if not rep:
            cleanup_delivery(rep0, corr0)
            return False, f"certify failed: {out.strip()[:300]}"
        flag = scalar(
            "ADMIN",
            f"SELECT i.duplicate_flag || '|' || i.status || '|' || SUBSTR(i.reason_text, 1, 22) FROM jf_data.jf_crown_intake i JOIN jf_data.jf_police_report_version v "
            f"ON v.report_version_id = i.report_version_id WHERE v.report_id = {rep}")
        seen = band("JF_N_INTAKE", intake_scan(corr))
        ok = ok_app and flag.startswith("Y|RECEIVED|Possible duplicate") and marker(seen, "HIT") == "1"
        left = cleanup_delivery(rep, corr)
        left0 = cleanup_delivery(rep0, corr0)
        ok = ok and left == "0/0/0" and left0 == "0/0/0"
        return ok, f"cleanup left={left}/{left0} | LEAK also report_id={rep0} correlation={corr0} | approve={d_app} intake flag={flag} visible_to_intake={marker(seen, 'HIT')} | LEAK(not forced): certified report_id={rep} correlation={corr}"
    finally:
        admin_exec(f"DELETE FROM jf_sec.jf_membership WHERE principal_id = {PRINCIPAL} AND role_code = 'JFR_POLICE_SUP';\n"
                   "DELETE FROM jf_sec.jf_access_request WHERE reason_text = 'WO6D-" + TAG + "';\nCOMMIT;")
        left = admin_int(f"SELECT COUNT(*) FROM jf_sec.jf_membership WHERE principal_id = {PRINCIPAL} AND role_code = 'JFR_POLICE_SUP'")
        if left:
            print(f"WARNING: {left} JFR_POLICE_SUP membership(s) left for principal {PRINCIPAL}")


# =========================================================================
# 4. Trusted context facts and lifecycle (ISS-038, ADR-012)
# =========================================================================

@test("ho_trusted_context_catalog_facts", ["JF-SEC-001", "JF-SEC-003", "JF-SEC-010", "JF-SEC-011"])
def _t_ctx_facts() -> Tuple[bool, str]:
    pol = scalar("ADMIN",
                 "SELECT LISTAGG(policy_name || ':' || sel || ins || upd || del || ':' || policy_type || ':' || chk_option || ':' || enable, ' ') WITHIN GROUP (ORDER BY policy_name) "
                 "FROM dba_policies WHERE object_owner = 'JF_DATA' AND object_name = 'JF_PROSECUTION_CASE'")
    want = "JF_VPD_PROS_CASE:YESNOYESYES:DYNAMIC:YES:YES JF_VPD_PROS_CASE_INS:NOYESNONO:DYNAMIC:YES:YES"
    ctx = scalar("ADMIN", "SELECT schema || '.' || package FROM dba_context WHERE namespace = 'JF_HANDOFF_CTX'")
    execs = scalar("ADMIN", "SELECT NVL(LISTAGG(grantee, ',') WITHIN GROUP (ORDER BY grantee), 'NONE') FROM dba_tab_privs WHERE owner = 'JF_SEC' AND table_name IN ('JF_HANDOFF_PKG') ")
    vpd_exec = scalar("ADMIN", "SELECT NVL(LISTAGG(grantee, ',') WITHIN GROUP (ORDER BY grantee), 'NONE') FROM dba_tab_privs WHERE owner = 'JF_SEC' AND table_name = 'JF_VPD_HANDOFF'")
    exempt = admin_int("SELECT COUNT(*) FROM dba_sys_privs WHERE privilege = 'EXEMPT ACCESS POLICY' AND (grantee LIKE 'JF%')")
    all_pol = admin_int("SELECT COUNT(*) FROM dba_policies WHERE object_owner = 'JF_DATA' AND enable != 'YES'")
    acc = admin_int("SELECT COUNT(*) FROM dba_source WHERE owner = 'JF_SEC' AND name = 'JF_HANDOFF_PKG' AND type = 'PACKAGE' AND UPPER(text) LIKE '%ACCESSIBLE BY%JF_HANDOFF_INTERNAL%'")
    direct = expect_error("ADMIN", "BEGIN INSERT INTO jf_data.jf_prosecution_case (correlation_id, origin_report_id, region_id, sensitivity_tier) VALUES ('WO6D-X-@@', 1, 1, 'P2'); END;\n/", "ORA-28115|ORA-28113")
    setctx = expect_error("ADMIN", "BEGIN DBMS_SESSION.SET_CONTEXT('JF_HANDOFF_CTX', 'OP', 'INSERT_CASE'); END;\n/", "ORA-01031")
    setter = expect_error("ADMIN", "BEGIN jf_sec.jf_handoff_pkg.begin_insert_case(1); END;\n/", "PLS-00904|PLS-00201|ORA-06550")
    ok = (pol == want and ctx == "JF_SEC.JF_HANDOFF_PKG" and execs == "JF_API" and vpd_exec == "NONE" and exempt == 0 and all_pol == 0 and acc >= 1
          and direct[0] and setctx[0] and setter[0])
    return ok, (f"policies on JF_PROSECUTION_CASE [name:SEL INS UPD DEL:type:update_check:enabled]={pol} | context JF_HANDOFF_CTX={ctx} | EXECUTE on JF_HANDOFF_PKG={execs} "
                f"on JF_VPD_HANDOFF={vpd_exec} | EXEMPT ACCESS POLICY grants to JF%={exempt} disabled_policies={all_pol} accessible_by={acc} | "
                f"direct insert={direct[1]} | set_context outside the package={setctx[1]} | setter outside JF_HANDOFF_INTERNAL={setter[1]}")


@test("ho_insert_predicate_binds_the_new_row", ["JF-SEC-003", "JF-SEC-005", "JF-SEC-010"])
def _t_predicate() -> Tuple[bool, str]:
    def pred(session_user="JF_N_POL_SUP", op="INSERT_CASE", ctx_user="JF_N_POL_SUP", ctx_txn="1.2.3", cur_txn="1.2.3", set_at="1000", now="1010",
             rid="4711", reg="1", corr="JF-X", tier="P2") -> str:
        out = run("ADMIN", f"""DECLARE v VARCHAR2(4000);
BEGIN
  v := jf_sec.jf_vpd_handoff.build_insert_case_predicate('{session_user}', '{op}', '{ctx_user}', '{ctx_txn}', '{cur_txn}', '{set_at}', {now}, '{rid}', '{reg}', '{corr}', '{tier}');
  DBMS_OUTPUT.PUT_LINE('P=' || v);
END;
/""")
        m = re.search(r"^P=(.*)$", out, re.M)
        return m.group(1).strip() if m else "ERR:" + out.strip()[:120]

    good = pred()
    cases = {
        "valid": good,
        "no op": pred(op=""),
        "other user": pred(ctx_user="JF_N_POL_A"),
        "previous transaction": pred(ctx_txn="9.9.9"),
        "no transaction": pred(ctx_txn="", cur_txn=""),
        "expired": pred(set_at="800", now="1010"),
        "future": pred(set_at="1100", now="1010"),
        "non numeric report": pred(rid="1 OR 1=1"),
        "non numeric region": pred(reg="1) OR (1=1"),
        "bad tier": pred(tier="P9"),
    }
    denied = {k: v == "1=0" for k, v in cases.items() if k != "valid"}
    keyed = all(s in good for s in ("origin_report_id = 4711", "region_id = 1", "correlation_id = 'JF-X'", "sensitivity_tier = 'P2'",
                                    "assessment_status = 'ASSIGNED'", "current_version_id IS NULL"))
    qp = pred(corr="A''B")
    quote = "correlation_id = 'A''B'" in qp
    return keyed and all(denied.values()) and quote, f"valid predicate binds row keys={keyed} | denied: {denied} | quote escaped={quote}"


@test("ho_context_cleared_on_every_path", ["JF-TXN-001", "JF-SEC-011", "JF-SEC-004"])
def _t_ctx_lifecycle() -> Tuple[bool, str]:
    # One supervisor session, ROLLBACK at the end: success path, forced failure after the context is set (second version of
    # the same case collides), a second successful call in the same session, then rollback. The context must be empty after each.
    out = run("JF_N_POL_SUP", f"""DECLARE
  v_inv NUMBER; v_corr VARCHAR2(60); v_rep NUMBER; v_rvid NUMBER; v_ra NUMBER; v_nv NUMBER; v_ev NUMBER; v_nv2 NUMBER; v_v2 NUMBER; v_nv3 NUMBER; v_nv4 NUMBER;
  v_inv2 NUMBER; v_corr2 VARCHAR2(60); v_rep2 NUMBER; v_rvid2 NUMBER; v_nvb NUMBER; v_ev2 NUMBER; v_nvc NUMBER;
  v_err NUMBER := 0; v_ok1 VARCHAR2(10); v_fail VARCHAR2(10); v_ok2 VARCHAR2(10); v_rb VARCHAR2(10);
  FUNCTION ctx RETURN VARCHAR2 IS BEGIN RETURN NVL(SYS_CONTEXT('JF_HANDOFF_CTX', 'OP'), 'CLEAR'); END;
BEGIN
  jf_api.jf_police_api.start_investigation('WO6D-C-@@', 'ctx lifecycle', 'P2', v_inv, v_corr);
  jf_api.jf_police_api.create_rcc_draft(v_inv, 'RCC-WO6D-C-@@', 'v1', v_rep, v_rvid);
  jf_api.jf_police_api.add_report_allegation(v_rvid, 1, 'STAT-01', 'ctx allegation', v_ra);
  jf_api.jf_police_api.submit_unit_review(v_rep, 1, v_nv);
  jf_api.jf_police_api.certify_submit(v_rep, v_nv, 'KEY-WO6D-C1-@@', v_ev, v_nv2);
  v_ok1 := ctx;
  jf_api.jf_police_api.supersede_with_new_revision(v_rep, v_nv2, 'v2', v_v2, v_nv3);
  jf_api.jf_police_api.add_report_allegation(v_v2, 1, 'STAT-01', 'ctx allegation v2', v_ra);
  jf_api.jf_police_api.submit_unit_review(v_rep, v_nv3, v_nv4);
  BEGIN
    jf_api.jf_police_api.certify_submit(v_rep, v_nv4, 'KEY-WO6D-C2-@@', v_ev, v_nvb);
    v_err := 1;
  EXCEPTION
    WHEN OTHERS THEN v_err := SQLCODE;
  END;
  v_fail := ctx;
  jf_api.jf_police_api.start_investigation('WO6D-C2-@@', 'ctx lifecycle 2', 'P2', v_inv2, v_corr2);
  jf_api.jf_police_api.create_rcc_draft(v_inv2, 'RCC-WO6D-C2-@@', 'second', v_rep2, v_rvid2);
  jf_api.jf_police_api.add_report_allegation(v_rvid2, 1, 'STAT-01', 'ctx allegation 2', v_ra);
  jf_api.jf_police_api.submit_unit_review(v_rep2, 1, v_nvb);
  jf_api.jf_police_api.certify_submit(v_rep2, v_nvb, 'KEY-WO6D-C3-@@', v_ev2, v_nvc);
  v_ok2 := ctx;
  ROLLBACK;
  v_rb := ctx;
  DBMS_OUTPUT.PUT_LINE('RESULT=' || v_ok1 || '/' || v_err || '/' || v_fail || '/' || v_ok2 || '/' || v_rb);
END;
/""")
    res = marker(out, "RESULT")
    left = scalar("ADMIN", "SELECT COUNT(*) FROM jf_data.jf_outbox_event WHERE idempotency_key LIKE 'KEY-WO6D-C%-" + TAG + "'")
    ok = res == "CLEAR/-20100/CLEAR/CLEAR/CLEAR" and left == "0"
    return ok, f"context after success/failure(sqlcode)/failure/second success/rollback = {res}; committed rows left={left}; raw={out.strip()[:200] if not res else ''}"


# =========================================================================
# 3. Source and object invariants
# =========================================================================

@test("ho_source_and_object_invariants", ["JF-SEC-001", "JF-SEC-002", "JF-SEC-010", "JF-TXN-001"])
def _t_invariants() -> Tuple[bool, str]:
    text = SQL_FILE.read_text(encoding="utf-8")
    raw = SQL_FILE.read_bytes()
    non_ascii = sum(1 for b in raw if b > 127)
    stripped = "\n".join(ln.split("--")[0] for ln in text.splitlines())
    txn = len(re.findall(r"\bCOMMIT\b", stripped, re.I)) + len(re.findall(r"\bROLLBACK\b(?!\s+TO\b)", stripped, re.I))
    grants = admin_int("SELECT COUNT(*) FROM dba_tab_privs WHERE owner = 'JF_API' AND table_name = 'JF_HANDOFF_INTERNAL'")
    procs = admin_int(
        "SELECT COUNT(*) FROM dba_procedures WHERE owner = 'JF_API' AND object_name = 'JF_HANDOFF_INTERNAL' "
        "AND procedure_name IN ('DELIVER_RCC_TO_CROWN', 'DELIVER_RELEASE_TO_REGISTRY')")
    accessible = admin_int(
        "SELECT COUNT(*) FROM dba_source WHERE owner = 'JF_API' AND name = 'JF_HANDOFF_INTERNAL' AND type = 'PACKAGE' "
        "AND UPPER(text) LIKE '%ACCESSIBLE BY%'")
    invalid = admin_int("SELECT COUNT(*) FROM dba_objects WHERE owner IN ('JF_DATA','JF_SEC','JF_API') AND status != 'VALID'")
    definer = admin_int(
        "SELECT COUNT(*) FROM dba_procedures WHERE owner = 'JF_API' AND object_name IN ('JF_ACCESS_ADMIN_API','JF_REVIEW_API','JF_HANDOFF_INTERNAL') "
        "AND procedure_name IS NULL AND authid != 'DEFINER'")
    actor = admin_int(
        "SELECT COUNT(*) FROM dba_arguments WHERE owner = 'JF_API' AND package_name = 'JF_HANDOFF_INTERNAL' "
        "AND object_name IN ('DELIVER_RCC_TO_CROWN','DELIVER_RELEASE_TO_REGISTRY') AND UPPER(argument_name) LIKE '%ACTOR%'")
    runtime_exec = admin_int(
        "SELECT COUNT(*) FROM dba_tab_privs WHERE owner = 'JF_API' AND table_name = 'JF_HANDOFF_INTERNAL' AND grantee LIKE 'JFR%'")
    good = (non_ascii == 0 and txn == 0 and grants == 0 and procs == 2 and accessible >= 1 and invalid == 0
            and definer == 0 and actor == 0 and runtime_exec == 0)
    return good, (f"non_ascii={non_ascii} commit_rollback_stmts={txn} grants_on_handoff_internal={grants} new_procedures={procs} "
                  f"accessible_by_present={accessible} invalid_objects={invalid} non_definer_packages={definer} actor_params={actor}")


@test("ho_curated_rows_restored", ["JF-SEC-014"])
def _t_counts() -> Tuple[bool, str]:
    now = snapshot_counts()
    same = {k: (BASELINE.get(k), v) for k, v in now.items() if BASELINE.get(k) != v}
    return not same, f"before={BASELINE} after={now}" if same else f"all tracked counts equal the baseline: {now}"


# =========================================================================
# Runner
# =========================================================================

def main() -> int:
    ap = argparse.ArgumentParser(description="JusticeFlow Wave 6 hand-off delivery tests (WO-6D)")
    ap.add_argument("-k", dest="pattern", default="", help="run only tests matching substring")
    ap.add_argument("--json", dest="json_path", default="", help="write JSON results compatible with manage_rules.py")
    args = ap.parse_args()

    if not ADMIN_PWD or not TEST_PWD or not BUILD_PWD:
        print("FAIL: missing DB_PASSWORD/ORACLE_PWD, JFLOW_TEST_PASSWORD, or JFLOW_BUILD_PASSWORD in .env", file=sys.stderr)
        return 1

    BASELINE.update(snapshot_counts())
    results = []
    passed = 0
    failed = 0
    for name, rules, fn in TESTS:
        if args.pattern and args.pattern.lower() not in name.lower():
            continue
        try:
            good, detail = fn()
        except Exception as exc:  # a crashing test is a failing test
            good, detail = False, f"exception {type(exc).__name__}: {exc}"
        if good:
            passed += 1
        else:
            failed += 1
        status = "PASS" if good else "FAIL"
        print(f"[{status}] {name} ({','.join(rules)}): {detail}")
        results.append({"name": name, "rules": rules, "passed": good, "detail": detail})

    print(f"\nSUMMARY: {passed}/{passed + failed} passed, {failed} failed")

    if args.json_path:
        out_path = Path(args.json_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps({"suite": "justiceflow-wave6-handoff", "results": results}, indent=2))
        print(f"JSON written: {out_path}")

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
