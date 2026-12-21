#!/usr/bin/env python3
"""
wave6_api_tests.py (CLI)
=====================================

Purpose:
    Wave 6 database tests for JF_API.JF_WORKSPACE_API (WO-6A) on live Oracle AI Database 26ai Free
    (oracle23ai-lite, FREEPDB1). Every procedure gets a positive test as the right named account, a
    wrong-role negative (uniform ORA-20100) and, where scoping applies, a cross-location or
    cross-requester negative (JF_C_* must never see JF_N_* data). Reuses the helpers of db_tests.py.

Usage Examples:
    python3 examples/justiceflow/tests/wave6_api_tests.py
    python3 examples/justiceflow/tests/wave6_api_tests.py -k slots
    python3 examples/justiceflow/tests/wave6_api_tests.py --json "$OFW_WORK_DIR/justiceflow/test-results/wave6/jf-wave6-api.json"

Output / exit codes:
    One PASS/FAIL line per test with its rule IDs and a summary.
    0 = all passed, 1 = any test failed.

State handling (re-runnable, safe to run twice in a row):
    * Every write path (request_hearing, create_document, reserve_slot probes, create_job) runs inside one
      SQL*Plus session and ends with ROLLBACK, so no hearing, document or booking survives.
    * request_hearing and create_document also write an autonomous business audit event (append-only by
      design, JF-SEC-014); those survive and every other suite tolerates extra audit rows.
    * The cross-requester report-job test commits one job as JF_N_POL_A (tagged by its own id) and removes it
      again through the admin account in a finally block.
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Callable, List, Tuple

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


def sq(sql: str) -> str:
    """Expand the short aliases used in the PL/SQL snippets below."""
    sql = re.sub(r"\bNUMT\b", "jf_api.jf_types.t_num_tab", sql)
    sql = re.sub(r"\bVCT\b", "jf_api.jf_types.t_vc2_tab", sql)
    return sql.replace("WSAPI.", "jf_api.jf_workspace_api.")


def ok(user: str, plsql: str) -> Tuple[bool, str]:
    return expect_ok(user, sq(plsql))


def denied(user: str, plsql: str) -> Tuple[bool, str]:
    return expect_public_denied(user, sq(plsql))


def deny_line(user: str, plsql: str) -> str:
    """The exact ORA-20100 line a call produces ('' when the call did not raise it)."""
    out = run(user, sq(plsql) + "\nROLLBACK;")
    m = re.search(r"ORA-20100:[^\n]*", out)
    return m.group(0).strip() if m else ""


def all_ok(*results: Tuple[bool, str]) -> Tuple[bool, str]:
    return all(r[0] for r in results), " | ".join(r[1] for r in results)


def admin_int(query: str) -> int:
    try:
        return int(scalar("ADMIN", query))
    except ValueError:
        return -1


def visible_total(user: str, call: str, decl: str) -> int:
    """Total row count a runtime user sees through a paged API (the admin account is itself under VPD, so it
    cannot be used as the oracle for VPD guarded tables)."""
    out = run(user, sq(f"DECLARE {decl} BEGIN {call} DBMS_OUTPUT.PUT_LINE('T:' || v_t); END;\n/"))
    m = re.search(r"T:(\d+)", out)
    return int(m.group(1)) if m else -1


TESTS: List[Tuple[str, List[str], Callable[[], Tuple[bool, str]]]] = []


def test(name: str, rules: List[str]):
    def wrap(fn: Callable[[], Tuple[bool, str]]):
        TESTS.append((name, rules, fn))
        return fn
    return wrap


# =========================================================================
# 1. Registry and court files
# =========================================================================

@test("w6_referral_inbox", ["JF-SEC-003", "JF-SEC-004", "JF-UI-001", "JF-UI-002"])
def _t_referral_inbox() -> Tuple[bool, str]:
    exp_n = admin_int("SELECT COUNT(*) FROM jf_data.jf_registry_receipt WHERE location_id = 1")
    exp_c = admin_int("SELECT COUNT(*) FROM jf_data.jf_registry_receipt WHERE location_id = 4")
    pos = ok(
        "JF_N_REGISTRY",
        f"""DECLARE
             v_t NUMBER; v_c NUMBER; v_rc NUMBER; v_found PLS_INTEGER := 0; v_pg PLS_INTEGER := 1;
             a NUMT; b NUMT; d NUMT; e NUMT; g NUMT; s VCT; r VCT; n VCT;
           BEGIN
             LOOP
               WSAPI.list_referral_inbox(v_pg, 100, v_t, v_c, a, b, d, s, r, e, n, g);
               FOR i IN 1..v_c LOOP
                 IF a(i) = 1 AND b(i) = 1 AND s(i) IS NOT NULL AND e(i) = 1 AND r(i) LIKE '____-__-__ __:__ %' THEN v_found := 1; END IF;
               END LOOP;
               EXIT WHEN v_pg * 100 >= v_t OR v_c = 0;
               v_pg := v_pg + 1;
             END LOOP;
             IF v_t = {exp_n} AND v_found = 1 THEN DBMS_OUTPUT.PUT_LINE('OK:total=' || v_t);
             ELSE DBMS_OUTPUT.PUT_LINE('BAD:total=' || v_t || ' found=' || v_found); END IF;
           END;
           /""",
    )
    cross = ok(
        "JF_C_REGISTRY",
        f"""DECLARE
             v_t NUMBER; v_c NUMBER; v_hit PLS_INTEGER := 0;
             a NUMT; b NUMT; d NUMT; e NUMT; g NUMT; s VCT; r VCT; n VCT;
           BEGIN
             WSAPI.list_referral_inbox(1, 100, v_t, v_c, a, b, d, s, r, e, n, g);
             FOR i IN 1..v_c LOOP IF a(i) = 1 THEN v_hit := 1; END IF; END LOOP;
             IF v_t = {exp_c} AND v_hit = 0 THEN DBMS_OUTPUT.PUT_LINE('OK:coast_total=' || v_t);
             ELSE DBMS_OUTPUT.PUT_LINE('BAD:coast_total=' || v_t || ' leak=' || v_hit); END IF;
           END;
           /""",
    )
    neg = [
        denied(u, """DECLARE v_t NUMBER; v_c NUMBER; a NUMT; b NUMT; d NUMT; e NUMT; g NUMT; s VCT; r VCT; n VCT;
                     BEGIN WSAPI.list_referral_inbox(1, 25, v_t, v_c, a, b, d, s, r, e, n, g); END;
                     /""")
        for u in ("JF_N_SCHED_A", "JF_N_COURT_CLERK")
    ]
    return all_ok(pos, cross, *neg)


@test("w6_court_files_page", ["JF-SEC-003", "JF-SEC-004", "JF-UI-001"])
def _t_court_files() -> Tuple[bool, str]:
    # The admin account is under VPD, so expectations come from the seed: location 1 holds file 1; no Northridge
    # file may ever appear for a Harbourview user.
    block = """DECLARE
                 v_t NUMBER; v_c NUMBER; v_hit PLS_INTEGER := 0; v_leak PLS_INTEGER := 0;
                 a NUMT; k NUMT; l NUMT; m NUMT; n NUMT; o NUMT; r VCT; s VCT; t VCT;
               BEGIN
                 WSAPI.list_court_files_page(1, 100, v_t, v_c, a, r, s, t, k, l, m, n);
                 FOR i IN 1..v_c LOOP
                   IF a(i) = 1 AND r(i) = 'CF-NR-2026-0001' AND l(i) >= 1 AND m(i) >= 2 THEN v_hit := 1; END IF;
                   IF r(i) LIKE 'CF-NR-%%' AND %(coast)d = 1 THEN v_leak := 1; END IF;
                 END LOOP;
                 IF v_t >= v_c AND v_hit = %(hit)d AND v_leak = 0 THEN DBMS_OUTPUT.PUT_LINE('OK:total=' || v_t);
                 ELSE DBMS_OUTPUT.PUT_LINE('BAD:total=' || v_t || ' hit=' || v_hit || ' leak=' || v_leak); END IF;
               END;
               /"""
    pos = [ok(u, block % {"coast": 0, "hit": 1}) for u in ("JF_N_REGISTRY", "JF_N_SCHED_A", "JF_N_COURT_CLERK")]
    cross = ok("JF_C_SCHED_A", block % {"coast": 1, "hit": 0})
    totals = {u: visible_total(u, "WSAPI.list_court_files_page(1, 100, v_t, v_c, a, r, s, t, k, l, m, n);",
                              "v_t NUMBER; v_c NUMBER; a NUMT; k NUMT; l NUMT; m NUMT; n NUMT; r VCT; s VCT; t VCT;")
              for u in ("JF_N_REGISTRY", "JF_N_SCHED_A", "JF_N_COURT_CLERK")}
    same_total = len(set(totals.values())) == 1 and -1 not in totals.values()
    neg = denied("JF_N_POL_A", """DECLARE v_t NUMBER; v_c NUMBER; a NUMT; k NUMT; l NUMT; m NUMT; n NUMT; r VCT; s VCT; t VCT;
                                  BEGIN WSAPI.list_court_files_page(1, 25, v_t, v_c, a, r, s, t, k, l, m, n); END;
                                  /""")
    return all_ok(*pos, cross, neg, (same_total, f"role totals={totals}"))


@test("w6_court_file_charges", ["JF-SEC-003", "JF-SEC-004", "JF-SEC-008"])
def _t_charges() -> Tuple[bool, str]:
    exp = admin_int("SELECT COUNT(*) FROM jf_data.jf_court_case_charge WHERE court_file_id = 1")
    block = """DECLARE v_c NUMBER; a NUMT; c VCT; s VCT; d VCT;
               BEGIN WSAPI.list_court_file_charges(%d, v_c, a, c, s, d); DBMS_OUTPUT.PUT_LINE('OK:' || v_c); END;
               /"""
    pos = ok(
        "JF_N_COURT_CLERK",
        f"""DECLARE v_c NUMBER; a NUMT; c VCT; s VCT; d VCT;
            BEGIN
              WSAPI.list_court_file_charges(1, v_c, a, c, s, d);
              IF v_c = {exp} AND c(1) = 'STAT-01' AND d(1) IS NOT NULL THEN DBMS_OUTPUT.PUT_LINE('OK:count=' || v_c || ' code=' || c(1) || ' st=' || s(1));
              ELSE DBMS_OUTPUT.PUT_LINE('BAD:' || v_c); END IF;
            END;
            /""",
    )
    wrong_role = denied("JF_N_CROWN_A", block % 1)
    cross = denied("JF_C_REGISTRY", block % 1)
    unknown = denied("JF_N_REGISTRY", block % 99999999)
    same = deny_line("JF_C_REGISTRY", block % 1) == deny_line("JF_N_REGISTRY", block % 99999999) != ""
    return all_ok(pos, wrong_role, cross, unknown, (same, f"cross_vs_unknown_identical={same}"))


@test("w6_request_hearing", ["JF-SCH-001", "JF-SCH-002", "JF-SEC-003", "JF-SEC-004", "JF-SEC-014"])
def _t_request_hearing() -> Tuple[bool, str]:
    before = admin_int("SELECT COUNT(*) FROM jf_sec.jf_business_audit_event WHERE operation_code = 'REQUEST_HEARING'")
    hear_before = admin_int("SELECT COUNT(*) FROM jf_data.jf_hearing")
    pos_clerk = ok(
        "JF_N_COURT_CLERK",
        f"""DECLARE
              v_h NUMBER; v_t NUMBER; v_c NUMBER; v_hit PLS_INTEGER := 0; v_hc NUMBER;
              hid NUMT; ref VCT; ty VCT; du NUMT; st VCT; hv NUMT;
              hw VCT; ha VCT; hr VCT; hd VCT;
            BEGIN
              WSAPI.request_hearing(1, 'arraign', 45, 'Wave6 request test {TAG}', v_h);
              WSAPI.list_unscheduled_hearings(1, 100, v_t, v_c, hid, ref, ty, du, st, hv);
              FOR i IN 1..v_c LOOP
                IF hid(i) = v_h AND ty(i) = 'ARRAIGN' AND du(i) = 45 AND st(i) = 'REQUESTED' AND ref(i) = 'CF-NR-2026-0001' THEN v_hit := 1; END IF;
              END LOOP;
              WSAPI.list_hearing_history(v_h, v_hc, hw, ha, hr, hd);
              IF v_hit = 1 AND v_hc = 1 AND ha(1) = 'REQUEST' AND hr(1) = 'SYNTHETIC DEMO Northridge Court Clerk' AND hd(1) LIKE '%{TAG}%' THEN
                DBMS_OUTPUT.PUT_LINE('OK:hearing=' || v_h || ' history=' || ha(1));
              ELSE
                DBMS_OUTPUT.PUT_LINE('BAD:hit=' || v_hit || ' hc=' || v_hc);
              END IF;
              ROLLBACK;
            END;
            /""",
    )
    pos_registry = ok(
        "JF_N_REGISTRY",
        """DECLARE v_h NUMBER;
           BEGIN WSAPI.request_hearing(1, 'TRIAL', 120, 'Registry request test', v_h); DBMS_OUTPUT.PUT_LINE('OK:hearing=' || v_h); ROLLBACK; END;
           /""",
    )
    # Input validation: a caller mistake is reported with its own code, not the public denial.
    def bad(args: str, code: str) -> Tuple[bool, str]:
        return expect_error(
            "JF_N_COURT_CLERK",
            sq(f"DECLARE v_h NUMBER; BEGIN WSAPI.request_hearing({args}, v_h); END;\n/"),
            code,
        )
    val = [
        bad("1, 'NO_SUCH_TYPE', 30, 'x'", "ORA-20170"),
        bad("1, NULL, 30, 'x'", "ORA-20170"),
        bad("1, 'TRIAL', 4, 'x'", "ORA-20170"),
        bad("1, 'TRIAL', 481, 'x'", "ORA-20170"),
        bad("1, 'TRIAL', 30.5, 'x'", "ORA-20170"),
        bad("1, 'TRIAL', NULL, 'x'", "ORA-20170"),
        bad("1, 'TRIAL', 30, NULL", "ORA-20170"),
        bad("1, 'TRIAL', 30, '   '", "ORA-20170"),
    ]
    call = "DECLARE v_h NUMBER; BEGIN WSAPI.request_hearing(%d, 'TRIAL', 30, 'neg test', v_h); END;\n/"
    wrong_role = [denied(u, call % 1) for u in ("JF_N_SCHED_A", "JF_N_POL_A", "JF_N_RECORDS")]
    cross = denied("JF_C_REGISTRY", call % 1)
    unknown = denied("JF_N_REGISTRY", call % 99999999)
    same = deny_line("JF_C_REGISTRY", call % 1) == deny_line("JF_N_REGISTRY", call % 99999999) != ""
    after = admin_int("SELECT COUNT(*) FROM jf_sec.jf_business_audit_event WHERE operation_code = 'REQUEST_HEARING'")
    hear_after = admin_int("SELECT COUNT(*) FROM jf_data.jf_hearing")
    audit_ok = after == before + 2 and hear_after == hear_before
    return all_ok(
        pos_clerk, pos_registry, *val, *wrong_role, cross, unknown,
        (same, f"cross_vs_unknown_identical={same}"),
        (audit_ok, f"audit {before}->{after} hearings {hear_before}->{hear_after} (rolled back)"),
    )


# =========================================================================
# 2. Calendar and hearings
# =========================================================================

@test("w6_location_rooms", ["JF-SEC-003", "JF-SCH-002", "JF-UI-001"])
def _t_rooms() -> Tuple[bool, str]:
    exp_n = admin_int("SELECT COUNT(*) FROM jf_data.jf_resource WHERE location_id = 1 AND active_flag = 'Y'")
    exp_c = admin_int("SELECT COUNT(*) FROM jf_data.jf_resource WHERE location_id = 4 AND active_flag = 'Y'")
    block = """DECLARE v_c NUMBER; a NUMT; c VCT; n VCT; t VCT; v_bad PLS_INTEGER := 0;
               BEGIN
                 WSAPI.list_location_rooms(v_c, a, c, n, t);
                 FOR i IN 1..v_c LOOP IF a(i) %s THEN v_bad := 1; END IF; END LOOP;
                 IF v_c = %d AND v_bad = 0 THEN DBMS_OUTPUT.PUT_LINE('OK:count=' || v_c); ELSE DBMS_OUTPUT.PUT_LINE('BAD:' || v_c || ' bad=' || v_bad); END IF;
               END;
               /"""
    pos = [ok(u, block % ("NOT IN (1, 2, 11, 12)", exp_n)) for u in ("JF_N_SCHED_A", "JF_N_COURT_CLERK", "JF_N_REGISTRY")]
    cross = ok("JF_C_SCHED_A", block % ("NOT IN (7, 8)", exp_c))
    neg = denied("JF_N_POL_A", "DECLARE v_c NUMBER; a NUMT; c VCT; n VCT; t VCT; BEGIN WSAPI.list_location_rooms(v_c, a, c, n, t); END;\n/")
    return all_ok(*pos, cross, neg)


_DOCKET_DECL = "v_c NUMBER; h NUMT; b NUMT; bv NUMT; hv NUMT; f VCT; t VCT; s VCT; r VCT; sl VCT; el VCT;"


@test("w6_hearing_docket", ["JF-SCH-001", "JF-SCH-002", "JF-SEC-003", "JF-SEC-004"])
def _t_docket() -> Tuple[bool, str]:
    def docket(user: str, start: str, end: str, res: str, check: str) -> Tuple[bool, str]:
        return ok(
            user,
            f"""DECLARE {_DOCKET_DECL}
                BEGIN
                  WSAPI.list_hearing_docket(TIMESTAMP '{start}', TIMESTAMP '{end}', {res}, v_c, h, b, f, t, s, r, sl, el, bv, hv);
                  IF {check} THEN DBMS_OUTPUT.PUT_LINE('OK:count=' || v_c); ELSE DBMS_OUTPUT.PUT_LINE('BAD:count=' || v_c); END IF;
                END;
                /""",
        )
    window = docket(
        "JF_N_SCHED_A", "2026-12-21 16:00:00", "2026-12-21 19:00:00", "NULL",
        "v_c = 2 AND b(1) = 1 AND b(2) = 2 AND f(1) = 'CF-NR-2026-0001' AND t(1) = 'FIRST_APP' AND t(2) = 'ARRAIGN' "
        "AND r(1) = 'Northridge Room 101' AND sl(1) = '2026-12-21 09:00 PST' AND el(1) = '2026-12-21 09:30 PST' "
        "AND sl(2) = '2026-12-21 09:30 PST' AND s(1) = 'SCHEDULED' AND bv(1) >= 1 AND hv(1) >= 1",
    )
    # Half-open window: booking 1 ends exactly at 17:30 and booking 2 starts exactly at 17:30.
    first_only = docket("JF_N_COURT_CLERK", "2026-12-21 17:00:00", "2026-12-21 17:30:00", "NULL", "v_c = 1 AND b(1) = 1")
    second_only = docket("JF_N_REGISTRY", "2026-12-21 17:30:00", "2026-12-21 18:00:00", "NULL", "v_c = 1 AND b(1) = 2")
    touching = docket("JF_N_SCHED_A", "2026-12-21 18:00:00", "2026-12-21 19:00:00", "NULL", "v_c = 0")
    by_res = docket("JF_N_SCHED_A", "2026-12-21 16:00:00", "2026-12-21 19:00:00", "1", "v_c = 2")
    other_res = docket("JF_N_SCHED_A", "2026-12-21 16:00:00", "2026-12-21 19:00:00", "2", "v_c = 0")
    cross = docket("JF_C_SCHED_A", "2026-12-21 16:00:00", "2026-12-21 19:00:00", "NULL", "v_c = 0")
    cross_res = denied(
        "JF_C_SCHED_A",
        f"""DECLARE {_DOCKET_DECL}
            BEGIN WSAPI.list_hearing_docket(TIMESTAMP '2026-12-21 16:00:00', TIMESTAMP '2026-12-21 19:00:00', 1, v_c, h, b, f, t, s, r, sl, el, bv, hv); END;
            /""",
    )
    wrong_role = denied(
        "JF_N_POL_A",
        f"""DECLARE {_DOCKET_DECL}
            BEGIN WSAPI.list_hearing_docket(TIMESTAMP '2026-12-21 16:00:00', TIMESTAMP '2026-12-21 19:00:00', NULL, v_c, h, b, f, t, s, r, sl, el, bv, hv); END;
            /""",
    )
    bad_window = expect_error(
        "JF_N_SCHED_A",
        sq(f"""DECLARE {_DOCKET_DECL}
               BEGIN WSAPI.list_hearing_docket(TIMESTAMP '2026-12-21 19:00:00', TIMESTAMP '2026-12-21 16:00:00', NULL, v_c, h, b, f, t, s, r, sl, el, bv, hv); END;
               /"""),
        "ORA-20170",
    )
    return all_ok(window, first_only, second_only, touching, by_res, other_res, cross, cross_res, wrong_role, bad_window)


@test("w6_unscheduled_hearings", ["JF-SEC-003", "JF-SEC-004", "JF-SCH-004"])
def _t_unscheduled() -> Tuple[bool, str]:
    exp_c = admin_int(
        "SELECT COUNT(*) FROM jf_data.jf_hearing h WHERE h.location_id = 4 AND h.status IN ('REQUESTED','SCHEDULED') "
        "AND NOT EXISTS (SELECT 1 FROM jf_data.jf_hearing_booking b WHERE b.hearing_id = h.hearing_id AND b.booking_status = 'ACTIVE')"
    )
    # Seeded hearings 1 and 2 both have an ACTIVE booking and must not be listed.
    pos = ok(
        "JF_N_SCHED_A",
        """DECLARE v_t NUMBER; v_c NUMBER; v_bad PLS_INTEGER := 0; hid NUMT; ref VCT; ty VCT; du NUMT; st VCT; hv NUMT;
           BEGIN
             WSAPI.list_unscheduled_hearings(1, 100, v_t, v_c, hid, ref, ty, du, st, hv);
             FOR i IN 1..v_c LOOP IF hid(i) IN (1, 2) OR st(i) NOT IN ('REQUESTED','SCHEDULED') THEN v_bad := 1; END IF; END LOOP;
             IF v_bad = 0 AND v_t >= v_c THEN DBMS_OUTPUT.PUT_LINE('OK:total=' || v_t); ELSE DBMS_OUTPUT.PUT_LINE('BAD:bad=' || v_bad); END IF;
           END;
           /""",
    )
    paging = ok(
        "JF_N_SCHED_A",
        """DECLARE v_t NUMBER; v_c NUMBER; v_t2 NUMBER; v_c2 NUMBER; hid NUMT; ref VCT; ty VCT; du NUMT; st VCT; hv NUMT;
           BEGIN
             WSAPI.list_unscheduled_hearings(0, 1000, v_t, v_c, hid, ref, ty, du, st, hv);
             WSAPI.list_unscheduled_hearings(1, 1, v_t2, v_c2, hid, ref, ty, du, st, hv);
             IF v_c <= 100 AND v_c2 <= 1 AND v_t = v_t2 THEN DBMS_OUTPUT.PUT_LINE('OK:clamped=' || v_c || '/' || v_c2); ELSE DBMS_OUTPUT.PUT_LINE('BAD'); END IF;
           END;
           /""",
    )
    cross = ok(
        "JF_C_SCHED_A",
        f"""DECLARE v_t NUMBER; v_c NUMBER; v_bad PLS_INTEGER := 0; hid NUMT; ref VCT; ty VCT; du NUMT; st VCT; hv NUMT;
            BEGIN
              WSAPI.list_unscheduled_hearings(1, 100, v_t, v_c, hid, ref, ty, du, st, hv);
              FOR i IN 1..v_c LOOP IF ref(i) LIKE 'CF-NR-%' THEN v_bad := 1; END IF; END LOOP;
              IF v_bad = 0 AND v_t = {exp_c} THEN DBMS_OUTPUT.PUT_LINE('OK:coast_total=' || v_t); ELSE DBMS_OUTPUT.PUT_LINE('BAD:' || v_t); END IF;
            END;
            /""",
    )
    neg = denied(
        "JF_N_CROWN_A",
        "DECLARE v_t NUMBER; v_c NUMBER; hid NUMT; ref VCT; ty VCT; du NUMT; st VCT; hv NUMT; BEGIN WSAPI.list_unscheduled_hearings(1, 25, v_t, v_c, hid, ref, ty, du, st, hv); END;\n/",
    )
    return all_ok(pos, paging, cross, neg)


@test("w6_open_slots_vs_reserve_slot", ["JF-SCH-001", "JF-SCH-002", "JF-SEC-003", "JF-SEC-004"])
def _t_open_slots() -> Tuple[bool, str]:
    # Offered starts must always be reservable; the two seeded bookings (17:00 and 17:30 UTC) must not be offered.
    probe = """DECLARE
                 v_c NUMBER; st VCT; sl VCT; v_bid NUMBER;
                 v_acc PLS_INTEGER := 0; v_rej PLS_INTEGER := 0; v_bad PLS_INTEGER := 0;
                 v_s TIMESTAMP;
                 FUNCTION offered(p_s IN VCT, p_n IN NUMBER, p_txt IN VARCHAR2) RETURN BOOLEAN IS
                 BEGIN
                   FOR i IN 1..p_n LOOP IF p_s(i) = p_txt THEN RETURN TRUE; END IF; END LOOP;
                   RETURN FALSE;
                 END;
               BEGIN
                 WSAPI.list_open_slots(1, DATE '2026-12-21', %(dur)d, v_c, st, sl);
                 IF v_c = 0 OR v_c > 48 THEN v_bad := v_bad + 100; END IF;
                 FOR i IN 1..v_c LOOP
                   v_s := TO_TIMESTAMP(st(i), 'YYYY-MM-DD HH24:MI');
                   SAVEPOINT sp_probe;
                   BEGIN
                     jf_api.jf_schedule_api.reserve_slot(1, 1, v_s, v_s + NUMTODSINTERVAL(%(dur)d, 'MINUTE'), 'America/Vancouver', v_bid);
                     v_acc := v_acc + 1;
                   EXCEPTION WHEN OTHERS THEN v_bad := v_bad + 1;
                   END;
                   ROLLBACK TO sp_probe;
                 END LOOP;
                 %(extra)s
                 IF v_bad = 0 THEN DBMS_OUTPUT.PUT_LINE('OK:offered=' || v_c || ' reservable=' || v_acc || ' rejected_probes=' || v_rej);
                 ELSE DBMS_OUTPUT.PUT_LINE('BAD:offered=' || v_c || ' accepted=' || v_acc || ' bad=' || v_bad); END IF;
                 ROLLBACK;
               END;
               /"""
    extra_30 = """
                 -- the booked starts are never offered and reserve_slot really rejects them (ORA-20127)
                 IF offered(st, v_c, '2026-12-21 17:00') OR offered(st, v_c, '2026-12-21 17:30') THEN v_bad := v_bad + 1000; END IF;
                 IF NOT offered(st, v_c, '2026-12-21 16:30') OR NOT offered(st, v_c, '2026-12-21 18:00') THEN v_bad := v_bad + 2000; END IF;
                 FOR p IN 1..2 LOOP
                   v_s := TIMESTAMP '2026-12-21 17:00:00' + NUMTODSINTERVAL((p - 1) * 30, 'MINUTE');
                   BEGIN
                     jf_api.jf_schedule_api.reserve_slot(1, 1, v_s, v_s + INTERVAL '30' MINUTE, 'America/Vancouver', v_bid);
                     v_bad := v_bad + 5000;
                   EXCEPTION WHEN OTHERS THEN IF SQLCODE = -20127 THEN v_rej := v_rej + 1; ELSE v_bad := v_bad + 6000; END IF;
                   END;
                   ROLLBACK;
                 END LOOP;"""
    extra_60 = """
                 -- 16:30-17:30 overlaps booking 1, 17:00 and 17:30 overlap the bookings; 16:00 (adjacent, half-open) and 18:00 are free
                 IF offered(st, v_c, '2026-12-21 16:30') OR offered(st, v_c, '2026-12-21 17:00') OR offered(st, v_c, '2026-12-21 17:30') THEN v_bad := v_bad + 1000; END IF;
                 IF NOT offered(st, v_c, '2026-12-21 16:00') OR NOT offered(st, v_c, '2026-12-21 18:00') THEN v_bad := v_bad + 2000; END IF;
                 v_s := TIMESTAMP '2026-12-21 16:30:00';
                 BEGIN
                   jf_api.jf_schedule_api.reserve_slot(1, 1, v_s, v_s + INTERVAL '60' MINUTE, 'America/Vancouver', v_bid);
                   v_bad := v_bad + 5000;
                 EXCEPTION WHEN OTHERS THEN IF SQLCODE = -20127 THEN v_rej := v_rej + 1; ELSE v_bad := v_bad + 6000; END IF;
                 END;
                 ROLLBACK;"""
    p30 = ok("JF_N_SCHED_A", probe % {"dur": 30, "extra": extra_30})
    p60 = ok("JF_N_SCHED_A", probe % {"dur": 60, "extra": extra_60})
    # Holiday (and BLACKOUT) day: nothing is offered and reserve_slot rejects with ORA-20128.
    holiday = ok(
        "JF_N_SCHED_A",
        """DECLARE v_c NUMBER; st VCT; sl VCT; v_bid NUMBER; v_rej PLS_INTEGER := 0;
           BEGIN
             WSAPI.list_open_slots(1, DATE '2026-12-25', 30, v_c, st, sl);
             BEGIN
               jf_api.jf_schedule_api.reserve_slot(1, 1, TIMESTAMP '2026-12-25 17:00:00', TIMESTAMP '2026-12-25 17:30:00', 'America/Vancouver', v_bid);
             EXCEPTION WHEN OTHERS THEN IF SQLCODE = -20128 THEN v_rej := 1; END IF;
             END;
             ROLLBACK;
             IF v_c = 0 AND v_rej = 1 THEN DBMS_OUTPUT.PUT_LINE('OK:holiday_offered=0 reserve_rejected=1'); ELSE DBMS_OUTPUT.PUT_LINE('BAD:' || v_c || '/' || v_rej); END IF;
           END;
           /""",
    )
    no_row = ok(
        "JF_N_COURT_CLERK",
        """DECLARE v_c NUMBER; st VCT; sl VCT;
           BEGIN
             WSAPI.list_open_slots(1, DATE '2027-06-30', 30, v_c, st, sl);  -- a day outside every availability window (sql/21 covers to 2027-03-12)
             IF v_c = 0 THEN DBMS_OUTPUT.PUT_LINE('OK:no_availability_row_no_slots'); ELSE DBMS_OUTPUT.PUT_LINE('BAD:' || v_c); END IF;
           END;
           /""",
    )
    call = "DECLARE v_c NUMBER; st VCT; sl VCT; BEGIN WSAPI.list_open_slots(%d, DATE '2026-12-21', 30, v_c, st, sl); END;\n/"
    cross = denied("JF_C_SCHED_A", call % 1)
    unknown = denied("JF_N_SCHED_A", call % 99999999)
    same = deny_line("JF_C_SCHED_A", call % 1) == deny_line("JF_N_SCHED_A", call % 99999999) != ""
    wrong_role = denied("JF_N_POL_A", call % 1)
    bad_dur = expect_error(
        "JF_N_SCHED_A",
        sq("DECLARE v_c NUMBER; st VCT; sl VCT; BEGIN WSAPI.list_open_slots(1, DATE '2026-12-21', 3, v_c, st, sl); END;\n/"),
        "ORA-20170",
    )
    return all_ok(p30, p60, holiday, no_row, cross, unknown, (same, f"cross_vs_unknown_identical={same}"), wrong_role, bad_dur)


@test("w6_hearing_detail", ["JF-SEC-003", "JF-SEC-004", "JF-SEC-008", "JF-SCH-002"])
def _t_detail() -> Tuple[bool, str]:
    exp_chg = admin_int("SELECT COUNT(*) FROM jf_data.jf_court_case_charge WHERE court_file_id = 1")
    exp_cf = admin_int("SELECT court_file_id FROM jf_data.jf_hearing WHERE hearing_id = 1")
    decl = """v_ref VARCHAR2(60); v_ty VARCHAR2(40); v_st VARCHAR2(30); v_du NUMBER; v_pred NUMBER; v_rv NUMBER;
              v_bid NUMBER; v_bv NUMBER; v_sl VARCHAR2(60); v_el VARCHAR2(60); v_room VARCHAR2(400); v_out VARCHAR2(40); v_chg NUMBER; v_cf NUMBER;"""
    call = f"WSAPI.get_hearing_detail(%d, v_ref, v_ty, v_st, v_du, v_pred, v_rv, v_bid, v_bv, v_sl, v_el, v_room, v_out, v_chg, v_cf);"
    pos = ok(
        "JF_N_SCHED_A",
        f"""DECLARE {decl}
            BEGIN
              {call % 1}
              IF v_ref = 'CF-NR-2026-0001' AND v_ty = 'FIRST_APP' AND v_st = 'SCHEDULED' AND v_du = 30 AND v_pred IS NULL
                 AND v_bid = 1 AND v_bv >= 1 AND v_rv >= 1 AND v_sl = '2026-12-21 09:00 PST' AND v_el = '2026-12-21 09:30 PST'
                 AND v_room = 'Northridge Room 101' AND v_chg = {exp_chg} AND v_cf = {exp_cf} THEN
                DBMS_OUTPUT.PUT_LINE('OK:' || v_ref || ' ' || v_sl);
              ELSE DBMS_OUTPUT.PUT_LINE('BAD:' || v_ref || '/' || v_sl || '/' || v_room || '/' || v_chg); END IF;
            END;
            /""",
    )
    second = ok(
        "JF_N_REGISTRY",
        f"""DECLARE {decl}
            BEGIN
              {call % 2}
              IF v_pred = 1 AND v_ty = 'ARRAIGN' AND v_bid = 2 THEN DBMS_OUTPUT.PUT_LINE('OK:predecessor=' || v_pred); ELSE DBMS_OUTPUT.PUT_LINE('BAD'); END IF;
            END;
            /""",
    )
    wrong_role = denied("JF_N_POL_A", f"DECLARE {decl} BEGIN {call % 1} END;\n/")
    cross = denied("JF_C_REGISTRY", f"DECLARE {decl} BEGIN {call % 1} END;\n/")
    unknown = denied("JF_N_REGISTRY", f"DECLARE {decl} BEGIN {call % 99999999} END;\n/")
    same = deny_line("JF_C_REGISTRY", f"DECLARE {decl} BEGIN {call % 1} END;\n/") == deny_line("JF_N_REGISTRY", f"DECLARE {decl} BEGIN {call % 99999999} END;\n/") != ""
    return all_ok(pos, second, wrong_role, cross, unknown, (same, f"cross_vs_unknown_identical={same}"))


@test("w6_hearing_history", ["JF-SCH-003", "JF-CRT-001", "JF-SEC-003", "JF-SEC-004"])
def _t_history() -> Tuple[bool, str]:
    pos = ok(
        "JF_N_COURT_CLERK",
        f"""DECLARE
              v_h NUMBER; v_o NUMBER; v_c NUMBER; v_bad PLS_INTEGER := 0;
              w VCT; a VCT; r VCT; d VCT;
              v_ref VARCHAR2(60); v_ty VARCHAR2(40); v_st VARCHAR2(30); v_du NUMBER; v_pred NUMBER; v_rv NUMBER;
              v_bid NUMBER; v_bv NUMBER; v_sl VARCHAR2(60); v_el VARCHAR2(60); v_room VARCHAR2(400); v_out VARCHAR2(40); v_chg NUMBER; v_cf NUMBER;
            BEGIN
              WSAPI.request_hearing(1, 'FIRST_APP', 30, 'Wave6 history test {TAG}', v_h);
              jf_api.jf_hearing_api.record_hearing_outcome(v_h, 'dismissed', 'SRC-W6-{TAG}', 'internal reason text', v_o);
              WSAPI.list_hearing_history(v_h, v_c, w, a, r, d);
              IF v_c != 2 THEN v_bad := 1; END IF;
              IF a(1) != 'REQUEST' OR a(2) != 'OUTCOME DISMISSED' THEN v_bad := v_bad + 10; END IF;
              IF r(1) != 'SYNTHETIC DEMO Northridge Court Clerk' OR r(2) != r(1) THEN v_bad := v_bad + 100; END IF;
              IF d(2) NOT LIKE '%SRC-W6-{TAG}%' OR d(2) LIKE '%internal reason%' THEN v_bad := v_bad + 1000; END IF;
              IF w(1) NOT LIKE '____-__-__ __:__ %' OR w(1) > w(2) THEN v_bad := v_bad + 10000; END IF;
              WSAPI.get_hearing_detail(v_h, v_ref, v_ty, v_st, v_du, v_pred, v_rv, v_bid, v_bv, v_sl, v_el, v_room, v_out, v_chg, v_cf);
              IF v_out != 'DISMISSED' OR v_st != 'COMPLETED' OR v_bid IS NOT NULL OR v_cf != 1 THEN v_bad := v_bad + 100000; END IF;
              IF v_bad = 0 THEN DBMS_OUTPUT.PUT_LINE('OK:history=' || v_c || ' ' || a(1) || ',' || a(2) || ' outcome=' || v_out);
              ELSE DBMS_OUTPUT.PUT_LINE('BAD:' || v_bad); END IF;
              ROLLBACK;
            END;
            /""",
    )
    call = "DECLARE v_c NUMBER; w VCT; a VCT; r VCT; d VCT; BEGIN WSAPI.list_hearing_history(%d, v_c, w, a, r, d); END;\n/"
    seeded = ok(
        "JF_N_SCHED_A",
        """DECLARE v_c NUMBER; w VCT; a VCT; r VCT; d VCT;
           BEGIN WSAPI.list_hearing_history(1, v_c, w, a, r, d); DBMS_OUTPUT.PUT_LINE('OK:seeded_hearing_history=' || v_c); END;
           /""",
    )
    wrong_role = denied("JF_N_AUDITOR", call % 1)
    cross = denied("JF_C_REGISTRY", call % 1)
    unknown = denied("JF_N_SCHED_A", call % 99999999)
    return all_ok(pos, seeded, wrong_role, cross, unknown)


# =========================================================================
# 3. Documents
# =========================================================================

_DOCS_DECL = "v_t NUMBER; v_c NUMBER; id NUMT; ve NUMT; sz NUMT; rv NUMT; co VCT; ca VCT; ti VCT; nm VCT; up VCT;"


@test("w6_documents_page", ["JF-SEC-003", "JF-SEC-004", "JF-SEC-005", "JF-DOC-001", "JF-UI-001"])
def _t_documents() -> Tuple[bool, str]:
    # Seed: unit 1 owns 17 non-sealed police documents (fixtures 1..20 except 5, 8 and 19); unit 4 owns fixture 8 only.
    # Fixtures are the oldest rows; the demo dataset adds newer ones, so walk every page (no assumption about the first page).
    call = "WSAPI.list_documents_page(v_pg, 100, v_t, v_c, id, co, ca, ti, ve, nm, sz, up, rv);"
    pos = ok(
        "JF_N_POL_A",
        f"""DECLARE {_DOCS_DECL} v_hit PLS_INTEGER := 0; v_bad PLS_INTEGER := 0; v_pg PLS_INTEGER := 1;
            BEGIN
              LOOP
              {call}
              FOR i IN 1..v_c LOOP
                IF id(i) = 1 AND co(i) = 'JF-DEMO-001' AND ca(i) = 'EVIDENCE_SUMMARY' AND nm(i) LIKE 'demo_001_v%.pdf' AND sz(i) > 0 AND ve(i) >= 1 THEN v_hit := 1; END IF;
                IF ti(i) = 'P4' OR co(i) = 'JF-DEMO-008' THEN v_bad := 1; END IF;
              END LOOP;
              EXIT WHEN v_pg * 100 >= v_t OR v_c = 0;
              v_pg := v_pg + 1;
              END LOOP;
              IF v_t >= 17 AND v_hit = 1 AND v_bad = 0 THEN DBMS_OUTPUT.PUT_LINE('OK:total=' || v_t); ELSE DBMS_OUTPUT.PUT_LINE('BAD:' || v_t || '/' || v_hit || '/' || v_bad); END IF;
            END;
            /""",
    )
    cross = ok(
        "JF_C_POL_A",
        f"""DECLARE {_DOCS_DECL} v_bad PLS_INTEGER := 0; v_pg PLS_INTEGER := 1;
            BEGIN
              {call}
              FOR i IN 1..v_c LOOP IF id(i) BETWEEN 1 AND 20 AND id(i) != 8 THEN v_bad := 1; END IF; END LOOP;
              IF v_t >= 1 AND v_bad = 0 THEN DBMS_OUTPUT.PUT_LINE('OK:coast_total=' || v_t); ELSE DBMS_OUTPUT.PUT_LINE('BAD:' || v_t || '/' || v_bad); END IF;
            END;
            /""",
    )
    # Sealed (P4) fixture JF-DEMO-005: hidden from same-region counsel without a grant, visible with the active grant.
    sealed_block = f"""DECLARE {_DOCS_DECL} v_hit PLS_INTEGER := 0; v_pg PLS_INTEGER := 1;
                       BEGIN
                         LOOP
                         {call}
                         FOR i IN 1..v_c LOOP IF co(i) = 'JF-DEMO-005' THEN v_hit := 1; END IF; END LOOP;
                         EXIT WHEN v_pg * 100 >= v_t OR v_c = 0;
                         v_pg := v_pg + 1;
                         END LOOP;
                         IF v_hit = %d THEN DBMS_OUTPUT.PUT_LINE('OK:sealed_visible=' || v_hit); ELSE DBMS_OUTPUT.PUT_LINE('BAD:sealed_visible=' || v_hit); END IF;
                       END;
                       /"""
    sealed_hidden = ok("JF_N_CROWN_B", sealed_block % 0)
    sealed_seen = ok("JF_N_SEALED_COUNSEL", sealed_block % 1)
    wrong = [
        denied(u, f"DECLARE {_DOCS_DECL} v_pg PLS_INTEGER := 1; BEGIN {call} END;\n/")
        for u in ("JF_N_REGISTRY", "JF_N_ACCESS_ADMIN_A", "JF_N_INTAKE", "JF_N_AUDITOR")
    ]
    return all_ok(pos, cross, sealed_hidden, sealed_seen, *wrong)


@test("w6_document_versions", ["JF-DOC-001", "JF-SEC-004", "JF-SEC-005", "JF-SEC-008"])
def _t_doc_versions() -> Tuple[bool, str]:
    decl = "v_c NUMBER; vn NUMT; vi NUMT; sz NUMT; nm VCT; mi VCT; sh VCT; ub VCT; up VCT;"
    call = "WSAPI.list_document_versions(%d, v_c, vn, vi, nm, mi, sz, sh, ub, up);"
    exp_sha = scalar("ADMIN", "SELECT SUBSTR(content_sha256, 1, 16) FROM jf_data.jf_document_version WHERE document_id = 1 AND version_no = 1")
    ids = [admin_int(f"SELECT document_version_id FROM jf_data.jf_document_version WHERE document_id = 1 AND version_no = {n}") for n in (2, 1)]
    pos = ok(
        "JF_N_POL_A",
        f"""DECLARE {decl}
            BEGIN
              {call % 1}
              IF v_c = 2 AND vi(1) = {ids[0]} AND vi(2) = {ids[1]} AND vn(1) = 2 AND vn(2) = 1 AND LENGTH(sh(1)) = 16 AND sh(2) = '{exp_sha}' AND mi(2) = 'application/pdf'
                 AND nm(2) = 'demo_001_v1.pdf' AND sz(2) > 0 AND ub(2) = 'SYNTHETIC DEMO North Police Officer A' AND up(2) LIKE '____-__-__ __:__ UTC' THEN
                DBMS_OUTPUT.PUT_LINE('OK:versions=' || v_c || ' sha=' || sh(2));
              ELSE DBMS_OUTPUT.PUT_LINE('BAD:' || v_c || '/' || sh(2) || '/' || up(2)); END IF;
            END;
            /""",
    )
    wrong_role = denied("JF_N_REGISTRY", f"DECLARE {decl} BEGIN {call % 1} END;\n/")
    cross = denied("JF_C_POL_A", f"DECLARE {decl} BEGIN {call % 1} END;\n/")
    unknown = denied("JF_N_POL_A", f"DECLARE {decl} BEGIN {call % 99999999} END;\n/")
    same = deny_line("JF_C_POL_A", f"DECLARE {decl} BEGIN {call % 1} END;\n/") == deny_line("JF_N_POL_A", f"DECLARE {decl} BEGIN {call % 99999999} END;\n/") != ""
    sealed_denied = denied("JF_N_CROWN_B", f"DECLARE {decl} BEGIN {call % 5} END;\n/")
    sealed_ok = ok(
        "JF_N_SEALED_COUNSEL",
        f"""DECLARE {decl}
            BEGIN {call % 5} DBMS_OUTPUT.PUT_LINE('OK:sealed_versions=' || v_c); END;
            /""",
    )
    return all_ok(pos, wrong_role, cross, unknown, (same, f"cross_vs_unknown_identical={same}"), sealed_denied, sealed_ok)


@test("w6_create_document", ["JF-DOC-001", "JF-SEC-004", "JF-SEC-005", "JF-SEC-008", "JF-TXN-001"])
def _t_create_document() -> Tuple[bool, str]:
    dcall = "WSAPI.list_documents_page(1, 1, v_t, v_c, id, co, ca, ti, ve, nm, sz, up, rv);"
    docs_before = {u: visible_total(u, dcall, _DOCS_DECL) for u in ("JF_N_POL_A", "JF_N_CROWN_A", "JF_N_SEALED_COUNSEL")}
    vers_before = admin_int("SELECT COUNT(*) FROM jf_data.jf_document_version")
    audit_before = admin_int("SELECT COUNT(*) FROM jf_sec.jf_business_audit_event WHERE operation_code = 'CREATE_DOCUMENT'")
    check = """DECLARE
                 v_d NUMBER; v_v NUMBER; v_c NUMBER; v_bad PLS_INTEGER := 0; v_t NUMBER; v_n NUMBER;
                 vn NUMT; vi NUMT; sz NUMT; nm VCT; mi VCT; sh VCT; ub VCT; up VCT;
                 id NUMT; ve NUMT; sz2 NUMT; rv NUMT; co VCT; ca VCT; ti VCT; nm2 VCT; up2 VCT;
               BEGIN
                 WSAPI.create_document('%(corr)s', 'w6_note', 'w6 file @@.txt', 'text/plain', 'SYNTHETIC wave6 content %(corr)s', v_d, v_v);
                 WSAPI.list_document_versions(v_d, v_c, vn, vi, nm, mi, sz, sh, ub, up);
                 IF v_c != 1 OR vn(1) != 1 OR mi(1) != 'text/plain' OR nm(1) != 'w6_file_@@.txt' OR sz(1) != LENGTH('SYNTHETIC wave6 content %(corr)s') OR LENGTH(sh(1)) != 16 OR vi(1) != v_v THEN v_bad := 1; END IF;
                 WSAPI.list_documents_page(1, 5, v_t, v_n, id, co, ca, ti, ve, nm2, sz2, up2, rv);
                 IF id(1) != v_d OR co(1) != '%(corr)s' OR ca(1) != 'W6_NOTE' OR ti(1) != '%(tier)s' OR ve(1) != 1 THEN v_bad := v_bad + 10; END IF;
                 IF v_bad = 0 THEN DBMS_OUTPUT.PUT_LINE('OK:doc=' || v_d || ' ver=' || v_v || ' sha=' || sh(1)); ELSE DBMS_OUTPUT.PUT_LINE('BAD:' || v_bad); END IF;
                 ROLLBACK;
               END;
               /"""
    pos_police = ok("JF_N_POL_A", check % {"corr": "JF-DEMO-001", "tier": "P2"})
    pos_sup = ok("JF_N_POL_SUP", check % {"corr": "JF-DEMO-001", "tier": "P2"})
    pos_crown = ok("JF_N_CROWN_A", check % {"corr": "JF-DEMO-002", "tier": "P2"})
    pos_sealed = ok("JF_N_SEALED_COUNSEL", check % {"corr": "JF-DEMO-005", "tier": "P4"})
    call = "DECLARE v_d NUMBER; v_v NUMBER; BEGIN WSAPI.create_document('%s', 'W6_NOTE', 'x.txt', 'text/plain', 'content', v_d, v_v); END;\n/"
    negs = [
        denied("JF_N_REGISTRY", call % "JF-DEMO-001"),
        denied("JF_N_INTAKE", call % "JF-DEMO-001"),
        denied("JF_N_ACCESS_ADMIN_A", call % "JF-DEMO-001"),
        denied("JF_C_POL_A", call % "JF-DEMO-001"),
        denied("JF_N_POL_A", call % "JF-DEMO-005"),
        denied("JF_N_CROWN_B", call % "JF-DEMO-005"),
        denied("JF_N_CROWN_B", call % "JF-DEMO-001"),
        denied("JF_N_POL_A", call % "NO-SUCH-CORRELATION"),
    ]
    same = deny_line("JF_C_POL_A", call % "JF-DEMO-001") == deny_line("JF_N_POL_A", call % "NO-SUCH-CORRELATION") != ""
    def bad(args: str, code: str) -> Tuple[bool, str]:
        return expect_error(
            "JF_N_POL_A",
            sq(f"DECLARE v_d NUMBER; v_v NUMBER; BEGIN WSAPI.create_document({args}, v_d, v_v); END;\n/"),
            code,
        )
    val = [
        bad("'JF-DEMO-001', 'W6_NOTE', 'x.exe', 'application/x-msdownload', 'content'", "ORA-20138"),
        bad("'JF-DEMO-001', 'W6_NOTE', 'x.txt', 'text/plain', NULL", "ORA-20170"),
        bad("'JF-DEMO-001', 'bad category!', 'x.txt', 'text/plain', 'content'", "ORA-20170"),
        bad("NULL, 'W6_NOTE', 'x.txt', 'text/plain', 'content'", "ORA-20170"),
    ]
    docs_after = {u: visible_total(u, dcall, _DOCS_DECL) for u in ("JF_N_POL_A", "JF_N_CROWN_A", "JF_N_SEALED_COUNSEL")}
    vers_after = admin_int("SELECT COUNT(*) FROM jf_data.jf_document_version")
    audit_after = admin_int("SELECT COUNT(*) FROM jf_sec.jf_business_audit_event WHERE operation_code = 'CREATE_DOCUMENT'")
    state_ok = docs_after == docs_before and vers_after == vers_before and audit_after == audit_before + 4
    return all_ok(
        pos_police, pos_sup, pos_crown, pos_sealed, *negs, (same, f"cross_vs_unknown_identical={same}"), *val,
        (state_ok, f"docs {docs_before}->{docs_after} versions {vers_before}->{vers_after} audit {audit_before}->{audit_after}"),
    )


# =========================================================================
# 4. Records
# =========================================================================

@test("w6_holds_page", ["JF-REC-002", "JF-SEC-003", "JF-SEC-004", "JF-UI-001"])
def _t_holds() -> Tuple[bool, str]:
    exp = admin_int("SELECT COUNT(*) FROM jf_data.jf_record_hold")
    decl = "v_t NUMBER; v_c NUMBER; a NUMT; r NUMT; e VCT; s VCT; d VCT; t VCT;"
    call = "WSAPI.list_holds_page(1, 100, v_t, v_c, a, e, d, s, t, r);"
    block = f"""DECLARE {decl} v_hit PLS_INTEGER := 0;
                BEGIN
                  {call}
                  FOR i IN 1..v_c LOOP
                    IF a(i) = 1 AND e(i) = 'CASE:JF-DEMO-012' AND s(i) IN ('HOLD_ACTIVE','HOLD_RELEASE_PENDING','HOLD_RELEASED') AND d(i) IS NOT NULL AND t(i) LIKE '____-__-__ __:__ UTC' THEN v_hit := 1; END IF;
                  END LOOP;
                  IF v_t = {exp} AND v_hit = 1 THEN DBMS_OUTPUT.PUT_LINE('OK:total=' || v_t); ELSE DBMS_OUTPUT.PUT_LINE('BAD:' || v_t || '/' || v_hit); END IF;
                END;
                /"""
    pos = [ok(u, block) for u in ("JF_N_RECORDS", "JF_N_RECORDS_SUP")]
    neg = [denied(u, f"DECLARE {decl} BEGIN {call} END;\n/") for u in ("JF_N_AUDITOR", "JF_N_SCHED_A", "JF_N_POL_A", "JF_N_ACCESS_ADMIN_A")]
    return all_ok(*pos, *neg)


@test("w6_retention_reviews_page", ["JF-REC-002", "JF-SEC-003", "JF-SEC-004"])
def _t_retention() -> Tuple[bool, str]:
    exp = admin_int("SELECT COUNT(*) FROM jf_data.jf_retention_review")
    decl = "v_t NUMBER; v_c NUMBER; a NUMT; r NUMT; c VCT; s VCT; e VCT; d VCT;"
    call = "WSAPI.list_retention_reviews_page(1, 100, v_t, v_c, a, c, s, e, d, r);"
    block = f"""DECLARE {decl} v_hit PLS_INTEGER := 0;
                BEGIN
                  {call}
                  FOR i IN 1..v_c LOOP
                    IF a(i) = 1 AND c(i) = 'JF-DEMO-012' AND s(i) = 'NOT_ELIGIBLE' AND d(i) = 'Y' AND e(i) LIKE '____-__-__' THEN v_hit := 1; END IF;
                  END LOOP;
                  IF v_t = {exp} AND v_hit = 1 THEN DBMS_OUTPUT.PUT_LINE('OK:total=' || v_t); ELSE DBMS_OUTPUT.PUT_LINE('BAD:' || v_t || '/' || v_hit); END IF;
                END;
                /"""
    pos = [ok(u, block) for u in ("JF_N_RECORDS", "JF_N_RECORDS_SUP")]
    neg = [denied(u, f"DECLARE {decl} BEGIN {call} END;\n/") for u in ("JF_N_AUDITOR", "JF_N_COURT_CLERK", "JF_N_CROWN_A")]
    return all_ok(*pos, *neg)


# =========================================================================
# 5. Access administration (metadata only)
# =========================================================================

@test("w6_access_requests_page", ["JF-SEC-007", "JF-SEC-004", "JF-UI-001"])
def _t_access_requests() -> Tuple[bool, str]:
    exp = admin_int("SELECT COUNT(*) FROM jf_sec.jf_access_request")
    decl = "v_t NUMBER; v_c NUMBER; a NUMT; r NUMT; p VCT; ro VCT; sc VCT; s VCT; rb VCT;"
    call = "WSAPI.list_access_requests_page(1, 100, v_t, v_c, a, p, ro, sc, s, rb, r);"
    pos = ok(
        "JF_N_ACCESS_ADMIN_A",
        f"""DECLARE {decl} v_hit PLS_INTEGER := 0;
            BEGIN
              {call}
              FOR i IN 1..v_c LOOP
                IF a(i) = 1 AND p(i) = 'SYNTHETIC DEMO North Crown Counsel B' AND ro(i) = 'JFR_COUNSEL' AND sc(i) = 'REGION:NORTH'
                   AND s(i) = 'PENDING' AND rb(i) = 'SYNTHETIC DEMO North Access Admin A' THEN v_hit := 1; END IF;
              END LOOP;
              IF v_t = {exp} AND v_hit = 1 THEN DBMS_OUTPUT.PUT_LINE('OK:total=' || v_t); ELSE DBMS_OUTPUT.PUT_LINE('BAD:' || v_t || '/' || v_hit); END IF;
            END;
            /""",
    )
    neg = [denied(u, f"DECLARE {decl} BEGIN {call} END;\n/") for u in ("JF_N_AUDITOR", "JF_N_CROWN_SUP", "JF_N_RECORDS_SUP", "JF_N_POL_A")]
    return all_ok(pos, *neg)


@test("w6_case_grants_page", ["JF-SEC-005", "JF-SEC-006", "JF-SEC-007", "JF-SEC-004"])
def _t_case_grants() -> Tuple[bool, str]:
    exp = admin_int("SELECT COUNT(*) FROM jf_sec.jf_case_access_grant")
    st1 = scalar("ADMIN", "SELECT CASE WHEN revoked_at IS NOT NULL THEN 'REVOKED' WHEN valid_until <= SYSTIMESTAMP THEN 'EXPIRED' ELSE 'ACTIVE' END FROM jf_sec.jf_case_access_grant WHERE grant_id = 1")
    st2 = scalar("ADMIN", "SELECT CASE WHEN revoked_at IS NOT NULL THEN 'REVOKED' WHEN valid_until <= SYSTIMESTAMP THEN 'EXPIRED' ELSE 'ACTIVE' END FROM jf_sec.jf_case_access_grant WHERE grant_id = 2")
    decl = "v_t NUMBER; v_c NUMBER; a NUMT; p VCT; sc VCT; ti VCT; vu VCT; s VCT;"
    call = "WSAPI.list_case_grants_page(1, 100, v_t, v_c, a, p, sc, ti, vu, s);"
    pos = ok(
        "JF_N_ACCESS_ADMIN_B",
        f"""DECLARE {decl} v_g1 PLS_INTEGER := 0; v_g2 PLS_INTEGER := 0; v_leak PLS_INTEGER := 0;
            BEGIN
              {call}
              FOR i IN 1..v_c LOOP
                IF a(i) = 1 AND p(i) = 'SYNTHETIC DEMO North Sealed Counsel' AND sc(i) = 'SEALED_NEED_TO_KNOW' AND ti(i) = 'P4' AND s(i) = '{st1}' THEN v_g1 := 1; END IF;
                IF a(i) = 2 AND s(i) = '{st2}' AND vu(i) LIKE '____-__-__ __:__ UTC' THEN v_g2 := 1; END IF;
                IF p(i) LIKE '%JF-DEMO%' OR sc(i) LIKE '%JF-DEMO%' OR vu(i) LIKE '%JF-DEMO%' OR s(i) LIKE '%JF-DEMO%' THEN v_leak := 1; END IF;
              END LOOP;
              IF v_t = {exp} AND v_g1 = 1 AND v_g2 = 1 AND v_leak = 0 THEN DBMS_OUTPUT.PUT_LINE('OK:total=' || v_t || ' g1={st1} g2={st2}');
              ELSE DBMS_OUTPUT.PUT_LINE('BAD:' || v_t || '/' || v_g1 || '/' || v_g2 || '/' || v_leak); END IF;
            END;
            /""",
    )
    neg = [denied(u, f"DECLARE {decl} BEGIN {call} END;\n/") for u in ("JF_N_CROWN_SUP", "JF_N_SEALED_COUNSEL", "JF_N_AUDITOR")]
    return all_ok(pos, *neg)


@test("w6_memberships_page", ["JF-SEC-007", "JF-SEC-006", "JF-SEC-004"])
def _t_memberships() -> Tuple[bool, str]:
    exp = admin_int("SELECT COUNT(*) FROM jf_sec.jf_membership")
    decl = "v_t NUMBER; v_c NUMBER; a NUMT; p VCT; r VCT; rg VCT; l VCT; ac VCT;"
    call = "WSAPI.list_memberships_page(1, 100, v_t, v_c, a, p, r, rg, l, ac);"
    pos = ok(
        "JF_N_ACCESS_ADMIN_A",
        f"""DECLARE {decl} v_hit PLS_INTEGER := 0;
            BEGIN
              {call}
              FOR i IN 1..v_c LOOP
                IF a(i) = 12 AND p(i) = 'SYNTHETIC DEMO Northridge Registry Clerk' AND r(i) = 'JFR_REGISTRY' AND rg(i) = 'NORTH' AND l(i) = 'N_CRT_NORTHRIDGE' AND ac(i) IN ('Y','N') THEN v_hit := 1; END IF;
              END LOOP;
              IF v_t = {exp} AND v_hit = 1 THEN DBMS_OUTPUT.PUT_LINE('OK:total=' || v_t); ELSE DBMS_OUTPUT.PUT_LINE('BAD:' || v_t || '/' || v_hit); END IF;
            END;
            /""",
    )
    neg = [denied(u, f"DECLARE {decl} BEGIN {call} END;\n/") for u in ("JF_N_RECORDS", "JF_N_POL_SUP")]
    return all_ok(pos, *neg)


@test("w6_principals_lov", ["JF-SEC-007", "JF-SEC-004"])
def _t_principals() -> Tuple[bool, str]:
    exp = admin_int("SELECT LEAST(COUNT(*), 200) FROM jf_sec.jf_app_principal WHERE active_flag = 'Y'")
    decl = "v_c NUMBER; a NUMT; n VCT; u VCT;"
    pos = ok(
        "JF_N_ACCESS_ADMIN_B",
        f"""DECLARE {decl} v_hit PLS_INTEGER := 0;
            BEGIN
              WSAPI.list_principals(v_c, a, n, u);
              FOR i IN 1..v_c LOOP IF a(i) = 21 AND u(i) = 'JF_N_ACCESS_ADMIN_A' THEN v_hit := 1; END IF; END LOOP;
              IF v_c = {exp} AND v_c <= 200 AND v_hit = 1 THEN DBMS_OUTPUT.PUT_LINE('OK:count=' || v_c); ELSE DBMS_OUTPUT.PUT_LINE('BAD:' || v_c || '/' || v_hit); END IF;
            END;
            /""",
    )
    neg = [denied(u, f"DECLARE {decl} BEGIN WSAPI.list_principals(v_c, a, n, u); END;\n/") for u in ("JF_N_POL_A", "JF_N_CROWN_SUP", "JF_N_AUDITOR")]
    return all_ok(pos, *neg)


# =========================================================================
# 6. Audit
# =========================================================================

@test("w6_audit_events_page", ["JF-SEC-014", "JF-SEC-004", "JF-UI-001"])
def _t_audit() -> Tuple[bool, str]:
    exp = admin_int("SELECT COUNT(*) FROM jf_sec.jf_business_audit_event")
    decl = "v_t NUMBER; v_c NUMBER; v_t2 NUMBER; v_c2 NUMBER; a NUMT; a2 NUMT; w VCT; ac VCT; op VCT; ou VCT; ru VCT; de VCT;"
    pos = ok(
        "JF_N_AUDITOR",
        f"""DECLARE {decl} v_bad PLS_INTEGER := 0;
            BEGIN
              WSAPI.list_audit_events_page(1, 100, v_t, v_c, a, w, ac, op, ou, ru, de);
              IF v_t != {exp} THEN v_bad := v_bad + 1; END IF;
              FOR i IN 1..v_c LOOP
                IF de(i) != '-' OR ou(i) NOT IN ('ALLOW','DENY','ERROR','INFO') OR w(i) NOT LIKE '____-__-__ __:__ UTC' OR ac(i) IS NULL OR ru(i) IS NULL THEN v_bad := v_bad + 10; END IF;
                IF i > 1 AND a(i) >= a(i - 1) THEN v_bad := v_bad + 100; END IF;
              END LOOP;
              WSAPI.list_audit_events_page(2, 1, v_t2, v_c2, a2, w, ac, op, ou, ru, de);
              IF v_c2 != 1 OR a2(1) != a(2) OR v_t2 != v_t THEN v_bad := v_bad + 1000; END IF;
              WSAPI.list_audit_events_page(1, 100000, v_t2, v_c2, a2, w, ac, op, ou, ru, de);
              IF v_c2 > 100 THEN v_bad := v_bad + 10000; END IF;
              IF v_bad = 0 THEN DBMS_OUTPUT.PUT_LINE('OK:total=' || v_t || ' newest=' || a(1) || ' details_redacted=Y'); ELSE DBMS_OUTPUT.PUT_LINE('BAD:' || v_bad); END IF;
            END;
            /""",
    )
    neg = [
        denied(u, f"DECLARE {decl} BEGIN WSAPI.list_audit_events_page(1, 25, v_t, v_c, a, w, ac, op, ou, ru, de); END;\n/")
        for u in ("JF_N_ACCESS_ADMIN_A", "JF_N_POL_A", "JF_N_RECORDS", "JF_N_CROWN_SUP")
    ]
    return all_ok(pos, *neg)


# =========================================================================
# 7. Reports
# =========================================================================

SIX_CODES = ["QUEUE_AGING", "CROWN_PIPELINE", "DAILY_DOCKET", "ROOM_UTILIZATION", "CASE_AUDIT_HISTORY", "RECORDS_RETENTION"]


@test("w6_report_catalogue", ["JF-RPT-001", "JF-SEC-011", "JF-SEC-004"])
def _t_catalogue() -> Tuple[bool, str]:
    decl = "v_c NUMBER; c VCT; t VCT; s VCT;"
    want = ",".join(SIX_CODES)
    block = f"""DECLARE {decl} v_list VARCHAR2(400); v_job NUMBER; v_bad PLS_INTEGER := 0;
                BEGIN
                  WSAPI.list_report_catalogue(v_c, c, t, s);
                  FOR i IN 1..v_c LOOP
                    v_list := v_list || CASE WHEN i > 1 THEN ',' END || c(i);
                    IF t(i) IS NULL OR s(i) NOT LIKE 'SCOPE=%' THEN v_bad := 1; END IF;
                    jf_api.jf_report_api.create_job(c(i), 60, v_job);
                  END LOOP;
                  ROLLBACK;
                  IF v_c = 6 AND v_list = '{want}' AND v_bad = 0 THEN DBMS_OUTPUT.PUT_LINE('OK:codes=' || v_list); ELSE DBMS_OUTPUT.PUT_LINE('BAD:' || v_list); END IF;
                END;
                /"""
    pos = [ok(u, block) for u in ("JF_N_POL_A", "JF_N_INTAKE", "JF_N_SCHED_A", "JF_N_AUDITOR", "JF_N_RECORDS_SUP")]
    neg = [denied(u, f"DECLARE {decl} BEGIN WSAPI.list_report_catalogue(v_c, c, t, s); END;\n/") for u in ("JF_N_ACCESS_ADMIN_A", "JF_BUILD")]
    return all_ok(*pos, *neg)


@test("w6_my_report_jobs", ["JF-SEC-011", "JF-RPT-001", "JF-SEC-004"])
def _t_my_jobs() -> Tuple[bool, str]:
    decl = "v_t NUMBER; v_c NUMBER; j NUMT; rc NUMT; co VCT; st VCT; cr VCT; ex VCT;"
    call = "WSAPI.list_my_report_jobs(1, 100, v_t, v_c, j, co, st, cr, ex, rc);"
    out = run(
        "JF_N_POL_A",
        sq("DECLARE v_job NUMBER; BEGIN jf_api.jf_report_api.create_job('QUEUE_AGING', 600, v_job); COMMIT; DBMS_OUTPUT.PUT_LINE('JOB:' || v_job); END;\n/"),
    )
    m = re.search(r"JOB:(\d+)", out)
    if not m:
        return False, f"could not create fixture job: {out.strip()[:200]}"
    job = int(m.group(1))
    try:
        exp_a = admin_int("SELECT COUNT(*) FROM jf_data.jf_report_job WHERE requester_principal_id = 1")
        exp_b = admin_int("SELECT COUNT(*) FROM jf_data.jf_report_job WHERE requester_principal_id = 2")
        pos = ok(
            "JF_N_POL_A",
            f"""DECLARE {decl} v_hit PLS_INTEGER := 0; v_bad PLS_INTEGER := 0;
                BEGIN
                  {call}
                  FOR i IN 1..v_c LOOP
                    IF j(i) = {job} AND co(i) = 'QUEUE_AGING' AND st(i) IN ('PENDING','EXPIRED') AND cr(i) LIKE '____-__-__ __:__ UTC' AND ex(i) LIKE '____-__-__ __:__ UTC' AND rc(i) IS NULL THEN v_hit := 1; END IF;
                    IF co(i) LIKE '%TOKEN%' OR st(i) LIKE '%TOKEN%' OR ex(i) LIKE '%TOKEN%' THEN v_bad := 1; END IF;
                  END LOOP;
                  IF v_t = {exp_a} AND v_hit = 1 AND v_bad = 0 THEN DBMS_OUTPUT.PUT_LINE('OK:own_total=' || v_t); ELSE DBMS_OUTPUT.PUT_LINE('BAD:' || v_t || '/' || v_hit || '/' || v_bad); END IF;
                END;
                /""",
        )
        cross = ok(
            "JF_N_POL_B",
            f"""DECLARE {decl} v_bad PLS_INTEGER := 0;
                BEGIN
                  {call}
                  FOR i IN 1..v_c LOOP IF j(i) = {job} THEN v_bad := 1; END IF; END LOOP;
                  IF v_t = {exp_b} AND v_bad = 0 THEN DBMS_OUTPUT.PUT_LINE('OK:other_requester_total=' || v_t); ELSE DBMS_OUTPUT.PUT_LINE('BAD:' || v_t || '/' || v_bad); END IF;
                END;
                /""",
        )
        neg = [denied(u, f"DECLARE {decl} BEGIN {call} END;\n/") for u in ("JF_N_ACCESS_ADMIN_A", "JF_BUILD")]
        return all_ok(pos, cross, *neg)
    finally:
        run("ADMIN", f"DELETE FROM jf_data.jf_report_job WHERE job_id = {job};\nCOMMIT;")


# =========================================================================
# 8. Grants and structural invariants
# =========================================================================

EXPECTED_GRANTEES = sorted([
    "JFR_POLICE", "JFR_POLICE_SUP", "JFR_INTAKE", "JFR_COUNSEL", "JFR_CROWN_SUP", "JFR_REGISTRY", "JFR_SCHED",
    "JFR_COURT_CLERK", "JFR_RECORDS", "JFR_RECORDS_APPROVER", "JFR_AUDIT", "JFR_ACCESS_ADMIN", "JF_BUILD",
])


@test("w6_execute_grants_only", ["JF-SEC-001", "JF-SEC-010", "JF-SEC-011"])
def _t_grants() -> Tuple[bool, str]:
    got = scalar(
        "ADMIN",
        """SELECT LISTAGG(grantee, ',') WITHIN GROUP (ORDER BY grantee) FROM dba_tab_privs
            WHERE owner = 'JF_API' AND table_name = 'JF_WORKSPACE_API' AND privilege = 'EXECUTE'""",
    )
    other_priv = admin_int("SELECT COUNT(*) FROM dba_tab_privs WHERE owner = 'JF_API' AND table_name = 'JF_WORKSPACE_API' AND privilege != 'EXECUTE'")
    public_cnt = admin_int("SELECT COUNT(*) FROM dba_tab_privs WHERE owner IN ('JF_DATA','JF_SEC','JF_API') AND grantee = 'PUBLIC'")
    base_cnt = admin_int(
        """SELECT COUNT(*) FROM dba_tab_privs
            WHERE owner IN ('JF_DATA','JF_SEC')
              AND (grantee LIKE 'JFR\\_%' ESCAPE '\\'
                   OR (grantee LIKE 'JF\\_%' ESCAPE '\\' AND grantee NOT IN ('JF_DATA','JF_SEC','JF_API','JF_VERIFY_V')))"""
    )
    worker = admin_int("SELECT COUNT(*) FROM dba_tab_privs WHERE owner = 'JF_API' AND table_name = 'JF_WORKSPACE_API' AND grantee IN ('JFR_REPORT_WORKER','JF_REPORT_SVC')")
    want = ",".join(EXPECTED_GRANTEES)
    ok_all = got == want and other_priv == 0 and public_cnt == 0 and base_cnt == 0 and worker == 0
    return ok_all, f"grantees={got} other_priv={other_priv} public={public_cnt} base_table_grants={base_cnt} worker={worker}"


@test("w6_direct_table_select_still_denied", ["JF-SEC-001", "JF-UI-002"])
def _t_direct_select() -> Tuple[bool, str]:
    checks = [
        ("JF_N_REGISTRY", "SELECT COUNT(*) FROM jf_data.jf_court_file;"),
        ("JF_N_SCHED_A", "SELECT COUNT(*) FROM jf_data.jf_hearing_booking;"),
        ("JF_N_COURT_CLERK", "SELECT COUNT(*) FROM jf_data.jf_hearing;"),
        ("JF_N_ACCESS_ADMIN_A", "SELECT COUNT(*) FROM jf_sec.jf_membership;"),
        ("JF_N_AUDITOR", "SELECT COUNT(*) FROM jf_sec.jf_business_audit_event;"),
        ("JF_N_POL_A", "SELECT COUNT(*) FROM jf_data.jf_document;"),
    ]
    res = [expect_error(u, q, "ORA-00942|ORA-01031") for u, q in checks]
    return all_ok(*res)


@test("w6_package_source_rules", ["JF-TXN-001", "JF-SEC-002", "JF-OPS-001"])
def _t_source() -> Tuple[bool, str]:
    non_ascii = admin_int("SELECT COUNT(*) FROM dba_source WHERE owner = 'JF_API' AND name = 'JF_WORKSPACE_API' AND LENGTHB(text) != LENGTH(text)")
    txn = admin_int(
        """SELECT COUNT(*) FROM dba_source WHERE owner = 'JF_API' AND name = 'JF_WORKSPACE_API' AND type = 'PACKAGE BODY'
            AND REGEXP_LIKE(text, '(^|[^A-Za-z_])(COMMIT|ROLLBACK)[[:space:]]*;', 'i')"""
    )
    definer = admin_int("SELECT COUNT(*) FROM dba_procedures WHERE owner = 'JF_API' AND object_name = 'JF_WORKSPACE_API' AND authid = 'DEFINER' AND procedure_name IS NULL")
    procs = admin_int("SELECT COUNT(DISTINCT procedure_name) FROM dba_procedures WHERE owner = 'JF_API' AND object_name = 'JF_WORKSPACE_API' AND procedure_name IS NOT NULL")
    ident = admin_int(
        """SELECT COUNT(*) FROM dba_arguments WHERE owner = 'JF_API' AND package_name = 'JF_WORKSPACE_API'
            AND (UPPER(argument_name) LIKE '%ACTOR%' OR UPPER(argument_name) LIKE '%USERNAME%' OR UPPER(argument_name) LIKE '%PRINCIPAL_ID%')
            AND in_out = 'IN'"""
    )
    invalid = admin_int("SELECT COUNT(*) FROM dba_objects WHERE owner IN ('JF_DATA','JF_SEC','JF_API') AND status != 'VALID'")
    good = non_ascii == 0 and txn == 0 and definer == 1 and procs == 22 and ident == 0 and invalid == 0
    return good, f"non_ascii={non_ascii} commit_rollback_stmts={txn} authid_definer={definer} procedures={procs} actor_params={ident} invalid_objects={invalid}"


# =========================================================================
# Runner
# =========================================================================

def main() -> int:
    ap = argparse.ArgumentParser(description="JusticeFlow Wave 6 workspace API tests")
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
        out_path.write_text(json.dumps({"suite": "justiceflow-wave6-api", "results": results}, indent=2))
        print(f"JSON written: {out_path}")

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
