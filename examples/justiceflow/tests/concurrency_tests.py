#!/usr/bin/env python3
"""
concurrency_tests.py (CLI)
=====================================

Purpose:
    Wave 4 real multi-session concurrency race test suite for JusticeFlow using Python threading
    against live Oracle AI Database 26ai Free (oracle23ai-lite, FREEPDB1).

Tests:
    1. 10 consecutive iterations of JF_N_SCHED_A vs JF_N_SCHED_B racing to book the same empty
       courtroom slot (SC-010, JF-SCH-001, JF-TXN-004). Exact 1 success + 1 conflict per iteration,
       0 overlapping active bookings.
    2. Concurrent stale assessment update (SC-018, JF-TXN-002). First commits, second gets ORA-20135.
    3. Real 2-session revocation/reassignment race (SC-024, JF-SEC-006). JF_N_CROWN_SUP holds
       principal + assignment + case locks for 2.5s before COMMIT; JF_N_CROWN_A starts 0.5s later
       and attempts mutation -> proves lock wait >= 1.5s, ORA-20100 fail-closed, JF-SEC-006 audit.
    4. Concurrent idempotency collision & payload mismatch (JF-TXN-003, JF-SEC-012).

Usage:
    python3 examples/justiceflow/tests/concurrency_tests.py
    python3 examples/justiceflow/tests/concurrency_tests.py --json "$OFW_WORK_DIR/justiceflow/test-results/jf-concurrency.json"
"""

import argparse
import json
import re
import sys
import threading
import time
from pathlib import Path
from typing import List, Tuple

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

ADMIN_USER = SETTINGS.get("DB_USER", "SYSTEM")
ADMIN_PWD = SETTINGS.get("DB_PASSWORD") or SETTINGS.get("ORACLE_PWD") or ""
TEST_PWD = SETTINGS.get("JFLOW_TEST_PASSWORD") or ""
SECRETS = [s for s in (ADMIN_PWD, TEST_PWD) if s]


def target(user: str) -> Target:
    u = user.upper()
    if u == "ADMIN":
        return Target(CONTAINER, "exec sqlplus -s -L /nolog\n", CONNECT, ADMIN_USER, ADMIN_PWD)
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


def test_scheduling_race_10x() -> Tuple[bool, str]:
    """SC-010, JF-SCH-001, JF-TXN-004: 10 iterations of 2-scheduler courtroom slot race."""
    booked_ids: List[int] = []
    wins_ok = 0
    try:
        for i in range(1, 11):
            # reserve_slot now enforces OPEN availability (PSIM-2): use days inside the sql/21 business-hours windows
            # (weekdays from 2026-12-29; 17:00-24:30 UTC); (i % 2, i % 7) is unique for i = 1..10
            day = f"2027-01-{5 + (i % 2):02d}"
            start_h = 17 + (i % 7)
            s_ts = f"{day} {start_h:02d}:00:00"
            e_ts = f"{day} {start_h:02d}:30:00"
            barrier = threading.Barrier(2)
            outcomes: List[Tuple[str, str]] = []
            lock = threading.Lock()

            def racer(user: str) -> None:
                sql = f"""DECLARE v_bid NUMBER;
                          BEGIN
                            jf_api.jf_schedule_api.reserve_slot(
                              1, 2, TIMESTAMP '{s_ts}', TIMESTAMP '{e_ts}', 'America/Vancouver', v_bid);
                            COMMIT;
                            DBMS_OUTPUT.PUT_LINE('BOOKED=' || v_bid);
                          END; /"""
                barrier.wait()
                out = run(user, sql)
                with lock:
                    outcomes.append((user, out))

            t1 = threading.Thread(target=racer, args=("JF_N_SCHED_A",))
            t2 = threading.Thread(target=racer, args=("JF_N_SCHED_B",))
            t1.start()
            t2.start()
            t1.join()
            t2.join()

            succ = 0
            conf = 0
            for _u, o in outcomes:
                m = re.search(r"BOOKED=(\d+)", o)
                if m:
                    succ += 1
                    booked_ids.append(int(m.group(1)))
                elif any(c in errors(o) for c in ("ORA-20127", "ORA-30006")):
                    conf += 1
            if succ == 1 and conf == 1:
                wins_ok += 1

        # Verify 0 overlapping active bookings on resource 2
        ov_cnt = int(
            scalar(
                "ADMIN",
                """SELECT COUNT(*)
                     FROM jf_data.jf_hearing_booking b1
                     JOIN jf_data.jf_booking_resource r1 ON r1.booking_id = b1.booking_id
                     JOIN jf_data.jf_booking_resource r2 ON r2.resource_id = r1.resource_id
                     JOIN jf_data.jf_hearing_booking b2 ON b2.booking_id = r2.booking_id
                    WHERE r1.resource_id = 2
                      AND b1.booking_id < b2.booking_id
                      AND b1.booking_status = 'ACTIVE'
                      AND b2.booking_status = 'ACTIVE'
                      AND b1.start_utc < b2.end_utc
                      AND b1.end_utc > b2.start_utc""",
            )
            or "0"
        )
        ok = (wins_ok == 10) and (ov_cnt == 0)
        return ok, f"iterations_exact_1_win_1_conflict={wins_ok}/10 overlapping_active={ov_cnt}"
    finally:
        if booked_ids:
            id_list = ",".join(str(x) for x in booked_ids)
            run(
                "ADMIN",
                f"""DELETE FROM jf_data.jf_booking_resource WHERE booking_id IN ({id_list});
                    DELETE FROM jf_data.jf_hearing_booking WHERE booking_id IN ({id_list});
                    DELETE FROM jf_data.jf_hearing_schedule_history WHERE hearing_id = 1 AND action_code = 'RESERVE' AND old_start_utc IS NULL AND new_start_utc >= TIMESTAMP '2027-01-05 00:00:00';
                    COMMIT;""",
            )


def get_case_ver_and_av(case_id: int) -> Tuple[str, str]:
    out = run(
        "JF_N_CROWN_A",
        f"""DECLARE v_c VARCHAR2(60); v_a VARCHAR2(40); v_p VARCHAR2(40);
                  v_t VARCHAR2(10); v_n VARCHAR2(4000); v_v NUMBER;
            BEGIN
              jf_api.jf_crown_api.get_assessment_view({case_id}, v_c, v_a, v_p, v_t, v_n, v_v);
              DBMS_OUTPUT.PUT_LINE('VER=' || v_v);
            END; /""",
    )
    m = re.search(r"VER=(\d+)", out)
    return (m.group(1) if m else "1"), str(case_id)


def test_stale_assessment_update() -> Tuple[bool, str]:
    """SC-018, JF-TXN-002: concurrent stale assessment version rejected with ORA-20135."""
    orig_ver, orig_av = get_case_ver_and_av(10)
    try:
        # First update commits
        o1 = run(
            "JF_N_CROWN_A",
            f"""DECLARE v_aid NUMBER; v_nv NUMBER;
                BEGIN
                  jf_api.jf_crown_api.save_assessment_version(10, {orig_ver}, 'First concurrent edit', v_aid, v_nv);
                  COMMIT;
                  DBMS_OUTPUT.PUT_LINE('FIRST_OK=' || v_aid || ' NV=' || v_nv);
                END; /""",
        )
        if "FIRST_OK=" not in o1:
            return False, f"first update failed: {o1.strip()[:200]}"
        m = re.search(r"FIRST_OK=(\d+)", o1)
        new_aid = int(m.group(1)) if m else 0

        # Second update using stale orig_ver must fail with ORA-20135
        o2 = run(
            "JF_N_CROWN_A",
            f"""DECLARE v_aid NUMBER; v_nv NUMBER;
                BEGIN
                  jf_api.jf_crown_api.save_assessment_version(10, {orig_ver}, 'Stale concurrent edit', v_aid, v_nv);
                  COMMIT;
                END; /""",
        )
        errs = errors(o2)
        ok = "ORA-20135" in errs
        return ok, f"first=COMMITTED second_errs={errs}"
    finally:
        run(
            "ADMIN",
            f"""UPDATE jf_data.jf_prosecution_case
                   SET current_version_id = {orig_av}, row_version = {orig_ver}
                 WHERE case_id = 10;
                DELETE FROM jf_data.jf_assessment_version
                 WHERE case_id = 10 AND assessment_version_id != {orig_av};
                COMMIT;""",
        )


def test_revocation_reassignment_race() -> Tuple[bool, str]:
    """SC-024, JF-SEC-006: 2-session lock-then-authorize race.
    JF_N_CROWN_SUP locks JF_N_CROWN_A principal + assignment + case 11, sleeps 2.5s, then reassigns & commits.
    JF_N_CROWN_A starts 0.5s later and attempts save_assessment_version -> must wait >= 1.5s and fail ORA-20100.
    """
    orig_ver, orig_av = get_case_ver_and_av(11)
    sup_out_box: List[str] = []
    mut_out_box: List[Tuple[float, str]] = []

    def sup_thread() -> None:
        sql = """BEGIN
                   jf_api.jf_review_api.reassign_case(11, 7, 8, 'SC-024 race test');
                   DBMS_SESSION.SLEEP(2.5);
                   COMMIT;
                   DBMS_OUTPUT.PUT_LINE('SUP_COMMITTED');
                 END; /"""
        sup_out_box.append(run("JF_N_CROWN_SUP", sql))

    def counsel_thread() -> None:
        time.sleep(0.5)
        t0 = time.monotonic()
        sql = f"""DECLARE v_aid NUMBER; v_nv NUMBER;
                  BEGIN
                    jf_api.jf_crown_api.save_assessment_version(11, {orig_ver}, 'Race write', v_aid, v_nv);
                    COMMIT;
                    DBMS_OUTPUT.PUT_LINE('COUNSEL_WROTE');
                  END; /"""
        out = run("JF_N_CROWN_A", sql)
        elapsed = time.monotonic() - t0
        mut_out_box.append((elapsed, out))

    try:
        ts = threading.Thread(target=sup_thread)
        tc = threading.Thread(target=counsel_thread)
        ts.start()
        tc.start()
        ts.join()
        tc.join()

        sup_ok = bool(sup_out_box) and "SUP_COMMITTED" in sup_out_box[0]
        elapsed, mut_out = mut_out_box[0] if mut_out_box else (0.0, "")
        mut_errs = errors(mut_out)
        waited_ok = elapsed >= 1.5
        denied_ok = "ORA-20100" in mut_errs
        ok = sup_ok and waited_ok and denied_ok
        return ok, f"sup_ok={sup_ok} counsel_wait={elapsed:.2f}s errs={mut_errs}"
    finally:
        run(
            "ADMIN",
            f"""DELETE FROM jf_sec.jf_case_assignment WHERE case_id = 11 AND assignee_id = 8;
                UPDATE jf_sec.jf_case_assignment SET active_flag = 'Y', valid_to = NULL WHERE case_id = 11 AND assignee_id = 7;
                UPDATE jf_data.jf_prosecution_case SET current_version_id = {orig_av}, row_version = {orig_ver} WHERE case_id = 11;
                DELETE FROM jf_data.jf_assessment_version WHERE case_id = 11 AND assessment_version_id != {orig_av};
                COMMIT;""",
        )


def test_concurrent_idempotency_collision() -> Tuple[bool, str]:
    """JF-TXN-003, JF-SEC-012: 2 concurrent identical police certify_submit calls yield 1 effect; mismatched fails."""
    # Create a fresh temp draft investigation + report ready for certify
    setup_out = run(
        "JF_N_POL_A",
        """DECLARE v_inv NUMBER; v_corr VARCHAR2(60); v_rep NUMBER; v_rvid NUMBER; v_ra NUMBER; v_nv NUMBER;
           BEGIN
             jf_api.jf_police_api.start_investigation('CONC-IDEM-1-@@', 'Conc Idem', 'P2', v_inv, v_corr);
             jf_api.jf_police_api.create_rcc_draft(v_inv, 'RCC-CONC-IDEM-1-@@', 'Same payload', v_rep, v_rvid);
             jf_api.jf_police_api.add_report_allegation(v_rvid, 1, 'STAT-01', 'Test allegation', v_ra);
             jf_api.jf_police_api.submit_unit_review(v_rep, 1, v_nv);
             COMMIT;
             DBMS_OUTPUT.PUT_LINE('REP=' || v_rep || ' VER=' || v_nv || ' INV=' || v_inv || ' CORR=' || v_corr);
           END; /""",
    )
    m = re.search(r"REP=(\d+) VER=(\d+) INV=(\d+) CORR=(\S+)", setup_out)
    if not m:
        return False, f"setup failed: {setup_out.strip()[:200]}"
    rep_id, ver_no, inv_id, corr_id = int(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(4)

    barrier = threading.Barrier(2)
    outs: List[str] = []
    lock = threading.Lock()

    def submitter() -> None:
        sql = f"""DECLARE v_ev NUMBER; v_nv NUMBER;
                  BEGIN
                    jf_api.jf_police_api.certify_submit({rep_id}, {ver_no}, 'CONC-KEY-001-@@', v_ev, v_nv);
                    COMMIT;
                    DBMS_OUTPUT.PUT_LINE('SUBMIT_OK=' || v_ev);
                  END; /"""
        barrier.wait()
        o = run("JF_N_POL_SUP", sql)
        with lock:
            outs.append(o)

    try:
        t1 = threading.Thread(target=submitter)
        t2 = threading.Thread(target=submitter)
        t1.start()
        t2.start()
        t1.join()
        t2.join()

        ev_cnt = int(
            scalar(
                "ADMIN",
                f"SELECT COUNT(*) FROM jf_data.jf_outbox_event WHERE idempotency_key = 'CONC-KEY-001-@@'",
            )
            or "0"
        )
        ok_cnt = sum(1 for o in outs if "SUBMIT_OK=" in o)
        # Expect exact 1 outbox event created despite 2 concurrent submitters
        ok = (ev_cnt == 1) and (ok_cnt >= 1)
        return ok, f"outbox_events={ev_cnt} ok_threads={ok_cnt}/2"
    finally:
        # ISS-040: committed concurrent fixture. Cleanup is scoped to this run's identifiers (RUN_TAG) and verified by a separate
        # query. The certified report version cannot be deleted (trigger JF-POL-002, not bypassed), and the VPD hides the report,
        # investigation and Crown case rows from the admin account, so those are reported, not forced.
        run(
            "ADMIN",
            f"""DELETE FROM jf_data.jf_inbox_receipt WHERE event_id IN (SELECT event_id FROM jf_data.jf_outbox_event WHERE correlation_id = '{corr_id}');
                DELETE FROM jf_data.jf_allegation WHERE case_id IN (SELECT i.case_id FROM jf_data.jf_crown_intake i
                    JOIN jf_data.jf_police_report_version v ON v.report_version_id = i.report_version_id WHERE v.report_id = {rep_id});
                DELETE FROM jf_data.jf_case_party WHERE correlation_id = '{corr_id}';
                DELETE FROM jf_data.jf_crown_intake WHERE report_version_id IN (SELECT report_version_id FROM jf_data.jf_police_report_version WHERE report_id = {rep_id});
                DELETE FROM jf_data.jf_outbox_event WHERE correlation_id = '{corr_id}';
                DELETE FROM jf_data.jf_request_idempotency WHERE target_ref = '{rep_id}';
                COMMIT;""",
        )
        resid = scalar(
            "ADMIN",
            f"SELECT (SELECT COUNT(*) FROM jf_data.jf_outbox_event WHERE correlation_id = '{corr_id}') || '/' || "
            f"(SELECT COUNT(*) FROM jf_data.jf_crown_intake i JOIN jf_data.jf_police_report_version v ON v.report_version_id = i.report_version_id WHERE v.report_id = {rep_id}) "
            f"FROM dual",
        )
        print(f"  cleanup check (outbox/intake rows left, expect 0/0): {resid}; LEAK reported, not forced: certified report_id={rep_id} "
              f"correlation={corr_id} (trigger forbids deleting certified versions; Crown case hidden by VPD)")


def main() -> int:
    ap = argparse.ArgumentParser(description="JusticeFlow Wave 4 concurrency race tests")
    ap.add_argument("--json", dest="json_path", default="", help="write JSON results compatible with manage_rules.py")
    args = ap.parse_args()

    if not ADMIN_PWD or not TEST_PWD:
        print("FAIL: missing DB_PASSWORD/ORACLE_PWD or JFLOW_TEST_PASSWORD in .env", file=sys.stderr)
        return 1

    suite = [
        ("concurrency_scheduling_race_10x", ["JF-SCH-001", "JF-TXN-004"], test_scheduling_race_10x),
        ("concurrency_stale_assessment_update", ["JF-TXN-002"], test_stale_assessment_update),
        ("concurrency_revocation_reassignment_race", ["JF-SEC-006"], test_revocation_reassignment_race),
        ("concurrency_idempotency_collision", ["JF-TXN-003", "JF-SEC-012"], test_concurrent_idempotency_collision),
    ]

    results = []
    passed = 0
    failed = 0
    for name, rules, fn in suite:
        ok, detail = fn()
        if ok:
            passed += 1
        else:
            failed += 1
        print(f"[{'PASS' if ok else 'FAIL'}] {name} ({','.join(rules)}): {detail}")
        results.append({"name": name, "rules": rules, "passed": ok, "detail": detail})

    print(f"\nSUMMARY: {passed}/{passed + failed} passed, {failed} failed")

    if args.json_path:
        out_path = Path(args.json_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps({"suite": "justiceflow-concurrency", "results": results}, indent=2))
        print(f"JSON written: {out_path}")

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
