#!/usr/bin/env python3
"""
wave6_casework_tests.py (CLI)
=====================================

Purpose:
    Wave 6 database tests for JF_API.JF_CASEWORK_API (WO-6B: Police RCC and Crown assessment read projections and
    party registration) on live Oracle AI Database 26ai Free (oracle23ai-lite, FREEPDB1). Every procedure gets a
    positive test as the right named account, wrong-role negatives (uniform ORA-20100, or a missing-package error for
    roles that hold no EXECUTE grant), and cross-unit or cross-region negatives (JF_N_POL_B must not see JF_N_POL_A
    reports, JF_C_CROWN_A must not see NORTH cases). A restricted-notes canary proves that police accounts never receive
    text that exists only in jf_assessment_version.restricted_notes. Reuses the helpers of db_tests.py.

Usage Examples:
    python3 examples/justiceflow/tests/wave6_casework_tests.py
    python3 examples/justiceflow/tests/wave6_casework_tests.py -k review
    python3 examples/justiceflow/tests/wave6_casework_tests.py --json "$OFW_WORK_DIR/justiceflow/test-results/wave6/jf-wave6-casework.json"

Output / exit codes:
    One PASS/FAIL line per test with its rule IDs and a summary.
    0 = all passed, 1 = any test failed.

State handling (re-runnable, safe to run twice in a row):
    * Every write path (register_party, the review queue fixture) runs inside ONE SQL*Plus session and ends with
      ROLLBACK, so no party, case state or assessment version survives. register_party also writes an autonomous
      business audit event (append-only by design, JF-SEC-014); those survive and every other suite tolerates extra
      audit rows.
    * The decision and information response fixtures are inserted by the admin account with a per-run tag and removed
      again in a finally block.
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
NOEXEC = "PLS-00201|ORA-06550|PLS-00905|ORA-00942"

# (out parameter name, kind). Kinds: n NUMBER, s VARCHAR2, N t_num_tab, V t_vc2_tab. All parameters are OUT after the INs.
SIG: Dict[str, List[Tuple[str, str]]] = {
    "list_my_investigations_page": [("total", "n"), ("cnt", "n"), ("ids", "N"), ("refs", "V"), ("titles", "V"), ("st", "V"),
                                    ("tier", "V"), ("iv", "N"), ("rids", "N"), ("rst", "V"), ("rv", "N")],
    "get_rcc_overview": [("agency", "s"), ("st", "s"), ("rv", "n"), ("inv", "n"), ("corr", "s"), ("verid", "n"), ("verno", "n"),
                         ("narr", "s"), ("alc", "n"), ("sub", "s")],
    "list_report_versions": [("cnt", "n"), ("ids", "N"), ("nos", "N"), ("st", "V"), ("at", "V")],
    "list_report_allegations": [("cnt", "n"), ("ids", "N"), ("pids", "N"), ("pn", "V"), ("codes", "V"), ("desc", "V")],
    "list_party_choices": [("cnt", "n"), ("ids", "N"), ("names", "V"), ("refs", "V")],
    "register_party": [("id", "n")],
    "list_open_info_requests": [("cnt", "n"), ("ids", "N"), ("corr", "V"), ("prompts", "V"), ("due", "V"), ("st", "V")],
    "list_released_notices": [("cnt", "n"), ("when", "V"), ("ev", "V")],
    "list_intake_page": [("total", "n"), ("cnt", "n"), ("ids", "N"), ("corr", "V"), ("st", "V"), ("tier", "V"), ("rv", "N"),
                         ("rec", "V"), ("ac", "N")],
    "get_case_overview": [("corr", "s"), ("ast", "s"), ("pst", "s"), ("tier", "s"), ("rv", "n"), ("agency", "s"), ("rvno", "n"),
                          ("alc", "n"), ("dec", "n"), ("rrc", "n"), ("asg", "s"), ("averid", "n"), ("averno", "n"), ("rel", "s")],
    "list_case_allegations": [("cnt", "n"), ("ids", "N"), ("seqs", "N"), ("pn", "V"), ("codes", "V"), ("ptxt", "V"), ("did", "N"),
                              ("dst", "V"), ("rc", "V"), ("rt", "V"), ("rr", "V"), ("dv", "N")],
    "list_decision_history": [("cnt", "n"), ("when", "V"), ("st", "V"), ("rc", "V"), ("by", "V")],
    "list_case_info_requests": [("cnt", "n"), ("ids", "N"), ("pr", "V"), ("st", "V"), ("due", "V"), ("rt", "V"), ("ra", "V")],
    "list_review_queue": [("total", "n"), ("cnt", "n"), ("averids", "N"), ("caseids", "N"), ("corr", "V"), ("by", "V"),
                          ("at", "V"), ("rv", "N")],
    "list_counsel_choices": [("cnt", "n"), ("pids", "N"), ("names", "V")],
    "list_reason_codes": [("cnt", "n"), ("codes", "V"), ("labels", "V")],
}

KIND_DECL = {"n": "NUMBER", "s": "VARCHAR2(4000)", "N": "jf_api.jf_types.t_num_tab", "V": "jf_api.jf_types.t_vc2_tab"}


def decl_of(proc: str) -> str:
    return " ".join(f"o_{n} {KIND_DECL[k]};" for n, k in SIG[proc])


def call_of(proc: str, ins: str) -> str:
    outs = ", ".join(f"o_{n}" for n, _ in SIG[proc])
    args = (ins + ", " if ins else "") + outs
    return f"jf_api.jf_casework_api.{proc}({args});"


def blk(proc: str, ins: str = "", body: str = "", decl: str = "") -> str:
    """One anonymous block: declares every OUT variable, calls the procedure, then runs the check body."""
    return f"DECLARE {decl_of(proc)} {decl}\nBEGIN\n {call_of(proc, ins)}\n {body}\nEND;\n/"


def paged_blk(proc: str, per_row: str, final: str, decl: str = "", size: int = 100) -> str:
    """Like blk, but walks every page (the list is newest-first, so seeded fixtures are on the last page once more data exists)."""
    return (f"DECLARE {decl_of(proc)} v_pg PLS_INTEGER := 1; {decl}\nBEGIN\n LOOP\n  {call_of(proc, f'v_pg, {size}')}\n"
            f"  FOR i IN 1..o_cnt LOOP {per_row} END LOOP;\n  EXIT WHEN v_pg * {size} >= o_total OR o_cnt = 0;\n  v_pg := v_pg + 1;\n END LOOP;\n {final}\nEND;\n/")


def verdict(cond: str, okmsg: str, badmsg: str) -> str:
    return f"IF {cond} THEN DBMS_OUTPUT.PUT_LINE('OK:' || {okmsg}); ELSE DBMS_OUTPUT.PUT_LINE('BAD:' || {badmsg}); END IF;"


def ok(user: str, plsql: str) -> Tuple[bool, str]:
    return expect_ok(user, plsql)


def denied(user: str, plsql: str) -> Tuple[bool, str]:
    return expect_public_denied(user, plsql)


def noexec(user: str, plsql: str) -> Tuple[bool, str]:
    """Roles without an EXECUTE grant cannot even compile the call."""
    return expect_error(user, plsql, NOEXEC)


def deny_line(user: str, plsql: str) -> str:
    out = run(user, plsql + "\nROLLBACK;")
    m = re.search(r"ORA-20100:[^\n]*", out)
    return m.group(0).strip() if m else ""


def all_ok(*results: Tuple[bool, str]) -> Tuple[bool, str]:
    return all(r[0] for r in results), " | ".join(r[1] for r in results)


def admin_int(query: str) -> int:
    try:
        return int(scalar("ADMIN", query))
    except ValueError:
        return -1


def admin_exec(sql: str) -> str:
    return run("ADMIN", sql)


TESTS: List[Tuple[str, List[str], Callable[[], Tuple[bool, str]]]] = []


def test(name: str, rules: List[str]):
    def wrap(fn: Callable[[], Tuple[bool, str]]):
        TESTS.append((name, rules, fn))
        return fn
    return wrap


POLICE_NEG_USERS_DENIED = ("JF_N_INTAKE", "JF_N_CROWN_A", "JF_N_CROWN_SUP")
POLICE_NEG_USERS_NOEXEC = ("JF_N_REGISTRY", "JF_N_AUDITOR")

# =========================================================================
# 1. Police
# =========================================================================


@test("cw_my_investigations", ["JF-SEC-003", "JF-SEC-010", "JF-UI-001", "JF-UI-002"])
def _t_my_inv() -> Tuple[bool, str]:
    loop = lambda cond: f"FOR i IN 1..o_cnt LOOP {cond} END LOOP;"  # noqa: E731
    pos = ok("JF_N_POL_A", paged_blk(
        "list_my_investigations_page",
        "IF o_ids(i) = 1 AND o_refs(i) = 'INV-JF-DEMO-001' AND o_rids(i) = 1 AND o_rst(i) IS NOT NULL AND o_iv(i) >= 1 THEN v_h1 := 1; END IF; "
        "IF o_ids(i) = 2 AND o_rids(i) = 2 AND o_rv(i) = 2 THEN v_h2 := 1; END IF; "
        "IF o_ids(i) = 8 THEN v_leak := 1; END IF;",
        verdict("o_total >= 19 AND v_h1 = 1 AND v_h2 = 1 AND v_leak = 0",
                "'total=' || o_total", "'total=' || o_total || ' h1=' || v_h1 || ' h2=' || v_h2 || ' leak=' || v_leak"),
        "v_h1 PLS_INTEGER := 0; v_h2 PLS_INTEGER := 0; v_leak PLS_INTEGER := 0;"))
    sup = ok("JF_N_POL_SUP", paged_blk(
        "list_my_investigations_page", "IF o_ids(i) = 1 THEN v_h1 := 1; END IF;",
        verdict("v_h1 = 1", "'sup sees unit investigation 1'", "'sup misses'"),
        "v_h1 PLS_INTEGER := 0;"))
    cross_b = ok("JF_N_POL_B", blk(
        "list_my_investigations_page", "1, 100",
        loop("IF o_ids(i) BETWEEN 2 AND 9999 THEN v_leak := v_leak + 1; END IF;")
        + verdict("v_leak = 0", "'unit B sees none of unit A seed investigations'", "'leak=' || v_leak"),
        "v_leak PLS_INTEGER := 0;"))
    cross_c = ok("JF_C_POL_A", blk(
        "list_my_investigations_page", "1, 100",
        loop("IF o_ids(i) = 8 THEN v_h8 := 1; END IF; IF o_ids(i) = 1 THEN v_leak := 1; END IF;")
        + verdict("v_h8 = 1 AND v_leak = 0", "'coast sees 8 only'", "'h8=' || v_h8 || ' leak=' || v_leak"),
        "v_h8 PLS_INTEGER := 0; v_leak PLS_INTEGER := 0;"))
    page = ok("JF_N_POL_A", blk(
        "list_my_investigations_page", "1, 5",
        verdict("o_cnt = 5 AND o_total > 5", "'page1 count=' || o_cnt", "'count=' || o_cnt || ' total=' || o_total")))
    page2 = ok("JF_N_POL_A", f"""DECLARE {decl_of("list_my_investigations_page")} v_last NUMBER;
BEGIN
 {call_of("list_my_investigations_page", "1, 5")}
 v_last := o_ids(o_cnt);
 {call_of("list_my_investigations_page", "2, 5")}
 {verdict("o_cnt = 5 AND o_ids(1) < v_last", "'page2 continues after page1 (descending)'", "'cnt=' || o_cnt")}
END;
/""")
    clamp = ok("JF_N_POL_A", blk(
        "list_my_investigations_page", "1, 1000", verdict("o_cnt <= 100", "'clamped=' || o_cnt", "'cnt=' || o_cnt")))
    default = ok("JF_N_POL_A", blk(
        "list_my_investigations_page", "NULL, NULL", verdict("o_cnt <= 25 AND o_cnt >= 1", "'default=' || o_cnt", "'cnt=' || o_cnt")))
    neg = [denied(u, blk("list_my_investigations_page", "1, 25")) for u in POLICE_NEG_USERS_DENIED]
    neg += [noexec(u, blk("list_my_investigations_page", "1, 25")) for u in POLICE_NEG_USERS_NOEXEC]
    return all_ok(pos, sup, cross_b, cross_c, page, page2, clamp, default, *neg)


@test("cw_rcc_overview", ["JF-SEC-003", "JF-SEC-004", "JF-SEC-008", "JF-POL-001", "JF-POL-002"])
def _t_rcc() -> Tuple[bool, str]:
    r1 = ok("JF_N_POL_A", blk(
        "get_rcc_overview", "1",
        verdict("o_agency = 'RCC-JF-DEMO-001' AND o_inv = 1 AND o_corr = 'JF-DEMO-001' AND o_verid = 1 AND o_verno = 1 "
                "AND o_narr LIKE '%RCC narrative v1%' AND o_alc = 2 AND o_sub LIKE '____-__-__ __:__ UTC' AND o_rv >= 1",
                "'report 1 ' || o_agency || ' ver=' || o_verno", "'agency=' || o_agency || ' verno=' || o_verno || ' alc=' || o_alc || ' sub=' || o_sub")))
    r2 = ok("JF_N_POL_A", blk(
        "get_rcc_overview", "2",
        verdict("o_verid = 102 AND o_verno = 2 AND o_narr LIKE '%v2 (corrected)%' AND o_alc = 0",
                "'report 2 latest version ' || o_verid", "'verid=' || o_verid || ' verno=' || o_verno || ' alc=' || o_alc")))
    r3 = ok("JF_N_POL_SUP", blk("get_rcc_overview", "3", verdict("o_alc = 6", "'sup sees 6 allegations'", "'alc=' || o_alc")))
    call = lambda rid: blk("get_rcc_overview", str(rid))  # noqa: E731
    cross = denied("JF_N_POL_B", call(1))
    cross_coast = denied("JF_C_POL_A", call(1))
    unknown = denied("JF_N_POL_A", call(99999999))
    same = deny_line("JF_N_POL_B", call(1)) == deny_line("JF_N_POL_A", call(99999999)) != ""
    neg = [denied(u, call(1)) for u in POLICE_NEG_USERS_DENIED] + [noexec(u, call(1)) for u in POLICE_NEG_USERS_NOEXEC]
    return all_ok(r1, r2, r3, cross, cross_coast, unknown, (same, f"cross_vs_unknown_identical={same}"), *neg)


@test("cw_report_versions", ["JF-SEC-003", "JF-SEC-004", "JF-POL-002"])
def _t_versions() -> Tuple[bool, str]:
    pos = ok("JF_N_POL_A", blk(
        "list_report_versions", "2",
        verdict("o_cnt = 2 AND o_ids(1) = 2 AND o_ids(2) = 102 AND o_nos(1) = 1 AND o_nos(2) = 2 AND o_st(1) IS NOT NULL "
                "AND o_at(1) LIKE '____-__-__ __:__ UTC'",
                "'versions=' || o_cnt || ' states=' || o_st(1) || '/' || o_st(2)", "'cnt=' || o_cnt")))
    one = ok("JF_N_POL_SUP", blk("list_report_versions", "1", verdict("o_cnt = 1 AND o_nos(1) = 1", "'report 1 single version'", "'cnt=' || o_cnt")))
    call = lambda rid: blk("list_report_versions", str(rid))  # noqa: E731
    cross = denied("JF_N_POL_B", call(2))
    unknown = denied("JF_N_POL_A", call(99999999))
    same = deny_line("JF_N_POL_B", call(2)) == deny_line("JF_N_POL_A", call(99999999)) != ""
    neg = [denied(u, call(2)) for u in POLICE_NEG_USERS_DENIED] + [noexec(u, call(2)) for u in POLICE_NEG_USERS_NOEXEC]
    return all_ok(pos, one, cross, unknown, (same, f"cross_vs_unknown_identical={same}"), *neg)


@test("cw_report_allegations", ["JF-SEC-003", "JF-SEC-008", "JF-POL-001"])
def _t_ralleg() -> Tuple[bool, str]:
    pos = ok("JF_N_POL_A", blk(
        "list_report_allegations", "3",
        verdict("o_cnt = 6 AND o_pids(1) = 3 AND o_pn(1) = 'SYNTHETIC DEMO Party 003' AND o_codes(1) = 'STAT-01' AND o_desc(1) IS NOT NULL",
                "'allegations=' || o_cnt || ' first=' || o_codes(1)", "'cnt=' || o_cnt")))
    empty = ok("JF_N_POL_A", blk("list_report_allegations", "102", verdict("o_cnt = 0", "'v2 of report 2 has none'", "'cnt=' || o_cnt")))
    call = lambda vid: blk("list_report_allegations", str(vid))  # noqa: E731
    cross = denied("JF_N_POL_B", call(3))
    unknown = denied("JF_N_POL_A", call(99999999))
    same = deny_line("JF_N_POL_B", call(3)) == deny_line("JF_N_POL_A", call(99999999)) != ""
    neg = [denied(u, call(3)) for u in POLICE_NEG_USERS_DENIED] + [noexec(u, call(3)) for u in POLICE_NEG_USERS_NOEXEC]
    return all_ok(pos, empty, cross, unknown, (same, f"cross_vs_unknown_identical={same}"), *neg)


@test("cw_party_choices", ["JF-SEC-003", "JF-SEC-005", "JF-UI-001"])
def _t_parties() -> Tuple[bool, str]:
    loop = lambda cond: f"FOR i IN 1..o_cnt LOOP {cond} END LOOP;"  # noqa: E731
    a = ok("JF_N_POL_A", blk(
        "list_party_choices", "",
        loop("IF o_ids(i) = 1 AND o_names(i) = 'SYNTHETIC DEMO Party 001' AND o_refs(i) = 'PTY-DEMO-001' THEN v_h1 := 1; END IF; "
             "IF o_ids(i) = 3 THEN v_h3 := 1; END IF; IF o_ids(i) = 8 THEN v_leak := 1; END IF;")
        + verdict("v_h1 = 1 AND v_h3 = 1 AND v_leak = 0 AND o_cnt <= 200",
                  "'unit A parties=' || o_cnt", "'h1=' || v_h1 || ' h3(P3 own)=' || v_h3 || ' leak8=' || v_leak"),
        "v_h1 PLS_INTEGER := 0; v_h3 PLS_INTEGER := 0; v_leak PLS_INTEGER := 0;"))
    # Party 1 is excluded for unit B: committed WO-6D test runs left certified (immutable, VPD-hidden) unit B reports whose
    # allegations reference curated party 1, so unit B legitimately sees party 1 through its own reports (ISS-040 leak list).
    b = ok("JF_N_POL_B", blk(
        "list_party_choices", "",
        loop("IF o_ids(i) BETWEEN 2 AND 9999 THEN v_leak := v_leak + 1; END IF;")
        + verdict("v_leak = 0", "'unit B sees no other unit party'", "'leak=' || v_leak"), "v_leak PLS_INTEGER := 0;"))
    c = ok("JF_C_POL_A", blk(
        "list_party_choices", "",
        loop("IF o_ids(i) = 8 THEN v_h8 := 1; END IF; IF o_ids(i) BETWEEN 1 AND 7 THEN v_leak := 1; END IF;")
        + verdict("v_h8 = 1 AND v_leak = 0", "'coast sees own party only'", "'h8=' || v_h8 || ' leak=' || v_leak"),
        "v_h8 PLS_INTEGER := 0; v_leak PLS_INTEGER := 0;"))
    # No P4 party (5 and 19) and no contact data may reach any other unit; the arrays hold names and references only.
    neg = [denied(u, blk("list_party_choices")) for u in POLICE_NEG_USERS_DENIED] + [noexec(u, blk("list_party_choices")) for u in POLICE_NEG_USERS_NOEXEC]
    return all_ok(a, b, c, *neg)


@test("cw_register_party", ["JF-SEC-003", "JF-SEC-014", "JF-UI-002"])
def _t_register() -> Tuple[bool, str]:
    aud_before = admin_int("SELECT COUNT(*) FROM jf_sec.jf_business_audit_event WHERE operation_code = 'REGISTER_PARTY'")
    par_before = admin_int("SELECT COUNT(*) FROM jf_data.jf_party")
    pos = ok("JF_N_POL_B", f"""DECLARE
  v_id1 NUMBER; v_id2 NUMBER; v_c NUMBER; v_hit PLS_INTEGER := 0; v_other PLS_INTEGER := 0;
  ids jf_api.jf_types.t_num_tab; nm jf_api.jf_types.t_vc2_tab; rf jf_api.jf_types.t_vc2_tab;
BEGIN
  jf_api.jf_casework_api.register_party('  Wave6   Test Party (alpha-{TAG}) ', v_id1);
  jf_api.jf_casework_api.register_party('Second O''Neil, Jr.', v_id2);
  jf_api.jf_casework_api.list_party_choices(v_c, ids, nm, rf);
  FOR i IN 1..v_c LOOP
    IF ids(i) = v_id1 AND nm(i) = 'Wave6 Test Party (alpha-{TAG})' AND rf(i) = 'DEMO-' || LPAD(TO_CHAR(v_id1), 6, '0') THEN v_hit := 1; END IF;
    IF ids(i) = v_id2 AND rf(i) LIKE 'DEMO-%' THEN v_other := 1; END IF;
  END LOOP;
  IF v_hit = 1 AND v_other = 1 AND v_id1 >= 10000 AND v_id2 > v_id1 THEN
    DBMS_OUTPUT.PUT_LINE('OK:registered ' || v_id1 || ' and ' || v_id2 || ' with DEMO- references');
  ELSE
    DBMS_OUTPUT.PUT_LINE('BAD:hit=' || v_hit || ' other=' || v_other);
  END IF;
  ROLLBACK;
END;
/""")
    def bad(arg: str) -> Tuple[bool, str]:
        return expect_error("JF_N_POL_A", f"DECLARE v NUMBER; BEGIN jf_api.jf_casework_api.register_party({arg}, v); END;\n/", "ORA-20170")
    val = [bad("NULL"), bad("'   '"), bad("'ab'"), bad("RPAD('x', 121, 'x')"), bad("'<script>alert(1)</script>'"),
           bad("'Robert; DROP TABLE'"), bad("'-leading dash'"), bad("'caf' || UNISTR('\\00e9') || ' name'")]
    call = "DECLARE v NUMBER; BEGIN jf_api.jf_casework_api.register_party('Wave6 Negative Probe', v); END;\n/"
    wrong = [denied(u, call) for u in POLICE_NEG_USERS_DENIED] + [noexec(u, call) for u in POLICE_NEG_USERS_NOEXEC]
    aud_after = admin_int("SELECT COUNT(*) FROM jf_sec.jf_business_audit_event WHERE operation_code = 'REGISTER_PARTY'")
    par_after = admin_int("SELECT COUNT(*) FROM jf_data.jf_party")
    state = (aud_after == aud_before + 2 and par_after == par_before,
             f"audit {aud_before}->{aud_after} (+2 expected) parties {par_before}->{par_after} (rolled back)")
    return all_ok(pos, *val, *wrong, state)


@test("cw_open_info_requests", ["JF-SEC-003", "JF-SEC-008", "JF-CWN-002"])
def _t_open_info() -> Tuple[bool, str]:
    exp = admin_int("SELECT COUNT(*) FROM jf_data.jf_information_request WHERE request_id = 1 AND status != 'CLOSED'")
    loop = "FOR i IN 1..o_cnt LOOP IF o_ids(i) = 1 THEN v_h := 1; v_p := o_prompts(i); v_c := o_corr(i); END IF; END LOOP;"
    a = ok("JF_N_POL_A", blk(
        "list_open_info_requests", "", loop + verdict(
            f"v_h = {exp} AND (v_h = 0 OR (v_c = 'JF-DEMO-004' AND v_p LIKE 'SYNTHETIC DEMO please clarify%'))",
            "'unit A open requests=' || o_cnt || ' request1=' || v_h", "'h=' || v_h || ' c=' || v_c"),
        "v_h PLS_INTEGER := 0; v_p VARCHAR2(400); v_c VARCHAR2(60);"))
    b = ok("JF_N_POL_B", blk(
        "list_open_info_requests", "", loop + verdict("v_h = 0", "'unit B does not see unit A request'", "'leak request 1'"),
        "v_h PLS_INTEGER := 0; v_p VARCHAR2(400); v_c VARCHAR2(60);"))
    c = ok("JF_C_POL_A", blk("list_open_info_requests", "", loop + verdict("v_h = 0", "'coast does not see it'", "'leak'"),
                             "v_h PLS_INTEGER := 0; v_p VARCHAR2(400); v_c VARCHAR2(60);"))
    neg = [denied(u, blk("list_open_info_requests")) for u in POLICE_NEG_USERS_DENIED] + [noexec(u, blk("list_open_info_requests")) for u in POLICE_NEG_USERS_NOEXEC]
    return all_ok(a, b, c, *neg)


@test("cw_released_notices", ["JF-SEC-003", "JF-SEC-004", "JF-SEC-010"])
def _t_notices() -> Tuple[bool, str]:
    exp = admin_int("SELECT COUNT(*) FROM jf_data.jf_outbox_event WHERE correlation_id = 'JF-DEMO-001' AND recipient_context = 'POLICE'")
    pos = ok("JF_N_POL_A", blk(
        "list_released_notices", "'JF-DEMO-001'",
        verdict(f"o_cnt = {exp}", "'police notices=' || o_cnt", "'cnt=' || o_cnt || ' expected {exp}'")))
    # Rows addressed to other contexts (the seeded COURT_REGISTRY referral event) never appear.
    nonpolice = ok("JF_N_POL_A", blk(
        "list_released_notices", "'JF-DEMO-001'",
        "FOR i IN 1..o_cnt LOOP IF o_ev(i) = 'REFERRAL_RELEASED' THEN v_bad := 1; END IF; END LOOP;"
        + verdict("v_bad = 0", "'only police addressed events'", "'registry event leaked'"), "v_bad PLS_INTEGER := 0;"))
    call = lambda c: blk("list_released_notices", f"'{c}'")  # noqa: E731
    cross = denied("JF_N_POL_B", call("JF-DEMO-001"))
    coast = denied("JF_C_POL_A", call("JF-DEMO-001"))
    unknown = denied("JF_N_POL_A", call("NO-SUCH-CORR"))
    same = deny_line("JF_N_POL_B", call("JF-DEMO-001")) == deny_line("JF_N_POL_A", call("NO-SUCH-CORR")) != ""
    neg = [denied(u, call("JF-DEMO-001")) for u in POLICE_NEG_USERS_DENIED] + [noexec(u, call("JF-DEMO-001")) for u in POLICE_NEG_USERS_NOEXEC]
    return all_ok(pos, nonpolice, cross, coast, unknown, (same, f"cross_vs_unknown_identical={same}"), *neg)


# =========================================================================
# 2. Crown
# =========================================================================

CROWN_NEG_POLICE = ("JF_N_POL_A", "JF_N_POL_SUP")
CROWN_NEG_NOEXEC = ("JF_N_REGISTRY", "JF_N_SCHED_A", "JF_N_AUDITOR")


@test("cw_intake_page", ["JF-INT-001", "JF-SEC-003", "JF-SEC-004", "JF-UI-001"])
def _t_intake() -> Tuple[bool, str]:
    st2 = scalar("ADMIN", "SELECT status FROM jf_data.jf_crown_intake WHERE case_id = 2;")
    st8 = scalar("ADMIN", "SELECT status FROM jf_data.jf_crown_intake WHERE case_id = 8;")
    want2 = 1 if st2 in ("RECEIVED", "TRIAGE") else 0
    want8 = 1 if st8 in ("RECEIVED", "TRIAGE") else 0
    loop = ("FOR i IN 1..o_cnt LOOP IF o_ids(i) = 2 AND o_corr(i) = 'JF-DEMO-002' AND o_tier(i) = 'P2' AND o_ac(i) = 2 AND o_rv(i) >= 1 "
            "AND o_rec(i) LIKE '____-__-__ __:__ UTC' THEN v_h2 := 1; END IF; IF o_ids(i) = 8 THEN v_h8 := 1; END IF; "
            "IF o_st(i) NOT IN ('RECEIVED', 'TRIAGE') THEN v_bad := 1; END IF; END LOOP;")
    d = "v_h2 PLS_INTEGER := 0; v_h8 PLS_INTEGER := 0; v_bad PLS_INTEGER := 0;"
    n = ok("JF_N_INTAKE", blk("list_intake_page", "1, 100", loop + verdict(
        f"v_h2 = {want2} AND v_h8 = 0 AND v_bad = 0 AND o_total >= o_cnt", "'north intake total=' || o_total || ' case2=' || v_h2",
        "'h2=' || v_h2 || ' want {want2} h8=' || v_h8 || ' bad=' || v_bad"), d))
    sup = ok("JF_N_CROWN_SUP", blk("list_intake_page", "1, 100", loop + verdict(f"v_h2 = {want2} AND v_h8 = 0", "'supervisor sees the region queue'", "'h2=' || v_h2"), d))
    c = ok("JF_C_INTAKE", blk("list_intake_page", "1, 100", loop + verdict(f"v_h2 = 0 AND v_h8 = {want8}", "'coast intake sees coast only'", "'h2=' || v_h2 || ' h8=' || v_h8"), d))
    page = ok("JF_N_INTAKE", blk("list_intake_page", "1, 1", verdict("o_cnt <= 1", "'page size 1'", "'cnt=' || o_cnt")))
    neg = [denied(u, blk("list_intake_page", "1, 25")) for u in ("JF_N_CROWN_A", "JF_N_CROWN_B") + CROWN_NEG_POLICE]
    neg += [noexec(u, blk("list_intake_page", "1, 25")) for u in CROWN_NEG_NOEXEC]
    return all_ok(n, sup, c, page, *neg)


@test("cw_case_overview", ["JF-SEC-003", "JF-SEC-004", "JF-SEC-005", "JF-CWN-003", "JF-XCTX-001"])
def _t_overview() -> Tuple[bool, str]:
    counsel = ok("JF_N_CROWN_A", blk("get_case_overview", "1", verdict(
        "o_corr = 'JF-DEMO-001' AND o_tier = 'P2' AND o_alc = 2 AND o_dec = 2 AND o_rrc = 0 AND o_asg = 'SYNTHETIC DEMO North Crown Counsel A' "
        "AND o_averid = 1 AND o_averno = 1 AND o_rvno = 1 AND o_rel IS NOT NULL AND o_agency IS NULL AND o_ast IS NOT NULL AND o_pst IS NOT NULL AND o_rv >= 1",
        "'overview ' || o_corr || ' ast=' || o_ast || ' rel=' || o_rel",
        "'corr=' || o_corr || ' alc=' || o_alc || ' dec=' || o_dec || ' asg=' || o_asg || ' aver=' || o_averid || ' rvno=' || o_rvno || ' agency=' || o_agency")))
    intake = ok("JF_N_INTAKE", blk("get_case_overview", "1", verdict(
        "o_corr = 'JF-DEMO-001' AND o_agency = 'RCC-JF-DEMO-001'", "'intake sees agency reference through VPD'", "'agency=' || o_agency")))
    sup = ok("JF_N_CROWN_SUP", blk("get_case_overview", "1", verdict("o_corr = 'JF-DEMO-001'", "'supervisor ok'", "'corr=' || o_corr")))
    p3_assigned = ok("JF_N_CROWN_A", blk("get_case_overview", "3", verdict("o_tier = 'P3' AND o_alc = 6", "'assigned counsel sees P3 case'", "'alc=' || o_alc")))
    p3_intake = ok("JF_N_INTAKE", blk("get_case_overview", "3", verdict("o_tier = 'P3'", "'intake keeps its regional intake scope'", "'tier=' || o_tier")))
    p4_grant = ok("JF_N_SEALED_COUNSEL", blk("get_case_overview", "5", verdict("o_tier = 'P4'", "'granted counsel sees P4'", "'tier=' || o_tier")))
    call = lambda cid: blk("get_case_overview", str(cid))  # noqa: E731
    p3_unassigned = denied("JF_N_CROWN_B", call(3))
    p3_sup = denied("JF_N_CROWN_SUP", call(3))
    p4_no_grant = denied("JF_N_CROWN_A", call(5))
    p4_expired = denied("JF_N_CROWN_B", call(19))
    p4_sup = denied("JF_N_CROWN_SUP", call(5))
    unassigned = denied("JF_N_CROWN_B", call(1))
    cross_c = denied("JF_C_CROWN_A", call(1))
    cross_i = denied("JF_C_INTAKE", call(1))
    north_vs_coast = denied("JF_N_CROWN_A", call(8))
    own_coast = ok("JF_C_CROWN_A", blk("get_case_overview", "8", verdict("o_corr = 'JF-DEMO-008'", "'coast counsel sees its own case'", "'corr=' || o_corr")))
    unknown = denied("JF_N_CROWN_A", call(99999999))
    same = deny_line("JF_C_CROWN_A", call(1)) == deny_line("JF_N_CROWN_A", call(99999999)) != ""
    police = [denied(u, call(1)) for u in CROWN_NEG_POLICE]
    nox = [noexec(u, call(1)) for u in CROWN_NEG_NOEXEC]
    return all_ok(counsel, intake, sup, p3_assigned, p3_intake, p4_grant, p3_unassigned, p3_sup, p4_no_grant, p4_expired, p4_sup,
                  unassigned, cross_c, cross_i, north_vs_coast, own_coast, unknown, (same, f"cross_vs_unknown_identical={same}"), *police, *nox)


def _decision_fixture(alleg: int, aver: int, status: str, code: str, text: str, rev: str) -> str:
    return (f"INSERT INTO jf_data.jf_allegation_decision (allegation_id, assessment_version_id, decision_status, reason_code, reason_text, "
            f"review_required_flag, decided_by) VALUES ({alleg}, {aver}, '{status}', '{code}', '{text}', '{rev}', 7);\nCOMMIT;")


@test("cw_case_allegations", ["JF-CWN-001", "JF-SEC-003", "JF-SEC-004", "JF-SEC-005"])
def _t_case_alleg() -> Tuple[bool, str]:
    text = f"CANARY-REASON-{TAG}"
    admin_exec(_decision_fixture(19, 10, "PROPOSED_APPROVE", "EVID_SUFF", text, "Y"))
    try:
        pre = ok("JF_N_CROWN_A", blk(
            "list_case_allegations", "3",
            verdict("o_cnt = 6 AND o_seqs(1) = 1 AND o_seqs(6) = 6 AND o_pn(1) = 'SYNTHETIC DEMO Party 003' AND o_codes(1) = 'STAT-01' "
                    "AND o_ptxt(1) LIKE 'SYNTHETIC DEMO allegation 1%' AND o_dst(1) LIKE 'FINAL_%' AND o_rr(1) = 'N'",
                    "'case 3 allegations=' || o_cnt", "'cnt=' || o_cnt || ' dst=' || o_dst(1)")))
        counsel = ok("JF_N_CROWN_A", blk(
            "list_case_allegations", "10",
            verdict(f"o_cnt = 2 AND o_ids(1) = 19 AND o_did(1) IS NOT NULL AND o_dst(1) = 'PROPOSED_APPROVE' AND o_rc(1) = 'EVID_SUFF' "
                    f"AND o_rt(1) = '{text}' AND o_rr(1) = 'Y' AND o_dv(1) = 1 AND o_did(2) IS NULL AND o_rt(2) = '-'",
                    "'latest decision with reason text for counsel'", "'cnt=' || o_cnt || ' rt=' || o_rt(1) || ' dv=' || o_dv(1)")))
        sup = ok("JF_N_CROWN_SUP", blk("list_case_allegations", "10", verdict(f"o_rt(1) = '{text}'", "'supervisor sees reason text'", "'rt=' || o_rt(1)")))
        intake = ok("JF_N_INTAKE", blk(
            "list_case_allegations", "10",
            "FOR i IN 1..o_cnt LOOP IF INSTR(o_rt(i), 'CANARY') > 0 THEN v_leak := 1; END IF; END LOOP;"
            + verdict("v_leak = 0 AND o_rt(1) = '-' AND o_dst(1) = 'PROPOSED_APPROVE'", "'intake gets status but no reason text'", "'leak=' || v_leak"),
            "v_leak PLS_INTEGER := 0;"))
        call = lambda cid: blk("list_case_allegations", str(cid))  # noqa: E731
        negs = [denied("JF_N_CROWN_B", call(10)), denied("JF_C_CROWN_A", call(10)), denied("JF_C_INTAKE", call(10)),
                denied("JF_N_CROWN_A", call(5)), denied("JF_N_CROWN_B", call(3)), denied("JF_N_CROWN_A", call(99999999))]
        negs += [denied(u, call(10)) for u in CROWN_NEG_POLICE] + [noexec(u, call(10)) for u in CROWN_NEG_NOEXEC]
        same = deny_line("JF_C_CROWN_A", call(10)) == deny_line("JF_N_CROWN_A", call(99999999)) != ""
        return all_ok(pre, counsel, sup, intake, *negs, (same, f"cross_vs_unknown_identical={same}"))
    finally:
        admin_exec(f"DELETE FROM jf_data.jf_allegation_decision WHERE reason_text = '{text}';\nCOMMIT;")


@test("cw_decision_history", ["JF-CWN-001", "JF-SEC-003", "JF-SEC-004"])
def _t_dec_hist() -> Tuple[bool, str]:
    text = f"CANARY-HIST-{TAG}"
    admin_exec(_decision_fixture(19, 10, "PROPOSED_DECLINE", "EVID_INSUFF", text, "N"))
    try:
        pos = ok("JF_N_CROWN_A", blk(
            "list_decision_history", "19",
            "FOR i IN 1..o_cnt LOOP IF INSTR(o_st(i) || o_rc(i) || o_by(i), 'CANARY') > 0 THEN v_leak := 1; END IF; END LOOP;"
            + verdict("o_cnt = 1 AND o_st(1) = 'PROPOSED_DECLINE' AND o_rc(1) = 'EVID_INSUFF' AND o_by(1) = 'SYNTHETIC DEMO North Crown Counsel A' "
                      "AND o_when(1) LIKE '____-__-__ __:__ UTC' AND v_leak = 0",
                      "'history rows=' || o_cnt || ' (reason code only, no free text)'", "'cnt=' || o_cnt"), "v_leak PLS_INTEGER := 0;"))
        sup = ok("JF_N_CROWN_SUP", blk("list_decision_history", "19", verdict("o_cnt = 1", "'supervisor ok'", "'cnt=' || o_cnt")))
        empty = ok("JF_N_CROWN_A", blk("list_decision_history", "20", verdict("o_cnt = 0", "'allegation without decisions'", "'cnt=' || o_cnt")))
        call = lambda aid: blk("list_decision_history", str(aid))  # noqa: E731
        negs = [denied("JF_N_CROWN_B", call(19)), denied("JF_C_CROWN_A", call(19)), denied("JF_N_INTAKE", call(19)),
                denied("JF_N_CROWN_A", call(99999999)), denied("JF_N_CROWN_A", call(9))]
        negs += [denied(u, call(19)) for u in CROWN_NEG_POLICE] + [noexec(u, call(19)) for u in CROWN_NEG_NOEXEC]
        same = deny_line("JF_C_CROWN_A", call(19)) == deny_line("JF_N_CROWN_A", call(99999999)) != ""
        return all_ok(pos, sup, empty, *negs, (same, f"cross_vs_unknown_identical={same}"))
    finally:
        admin_exec(f"DELETE FROM jf_data.jf_allegation_decision WHERE reason_text = '{text}';\nCOMMIT;")


@test("cw_case_info_requests", ["JF-CWN-002", "JF-SEC-003", "JF-SEC-004"])
def _t_info() -> Tuple[bool, str]:
    text = f"Wave6 response {TAG}"
    admin_exec(f"INSERT INTO jf_data.jf_information_response (request_id, response_text, responded_by) VALUES (1, '{text}', 1);\nCOMMIT;")
    try:
        pos = ok("JF_N_CROWN_A", blk(
            "list_case_info_requests", "4",
            verdict(f"o_cnt >= 1 AND o_ids(1) = 1 AND o_pr(1) = 'SYNTHETIC DEMO please clarify witness timeline' AND o_rt(1) = '{text}' "
                    "AND o_ra(1) LIKE '____-__-__ __:__ UTC' AND o_due(1) LIKE '____-__-__ __:__ UTC' AND o_st(1) IS NOT NULL",
                    "'info requests=' || o_cnt || ' status=' || o_st(1)", "'cnt=' || o_cnt")))
        none = ok("JF_N_CROWN_A", blk("list_case_info_requests", "1", verdict("o_cnt = 0", "'case without requests'", "'cnt=' || o_cnt")))
        sup = ok("JF_N_CROWN_SUP", blk("list_case_info_requests", "4", verdict("o_cnt >= 1", "'supervisor ok'", "'cnt=' || o_cnt")))
        call = lambda cid: blk("list_case_info_requests", str(cid))  # noqa: E731
        negs = [denied("JF_N_CROWN_B", call(4)), denied("JF_C_CROWN_A", call(4)), denied("JF_N_INTAKE", call(4)),
                denied("JF_N_CROWN_A", call(99999999))]
        negs += [denied(u, call(4)) for u in CROWN_NEG_POLICE] + [noexec(u, call(4)) for u in CROWN_NEG_NOEXEC]
        same = deny_line("JF_C_CROWN_A", call(4)) == deny_line("JF_N_CROWN_A", call(99999999)) != ""
        return all_ok(pos, none, sup, *negs, (same, f"cross_vs_unknown_identical={same}"))
    finally:
        admin_exec(f"DELETE FROM jf_data.jf_information_response WHERE response_text = '{text}';\nCOMMIT;")


@test("cw_review_queue", ["JF-CWN-003", "JF-SEC-009", "JF-SEC-003", "JF-SEC-005"])
def _t_review_queue() -> Tuple[bool, str]:
    # One session as the supervisor: put case 10 (assessment version 10 created by counsel A) into REVIEW_REQUIRED, see it
    # in the queue, then create a newer assessment version as the supervisor (never their own) and see it vanish. ROLLBACK.
    fixture = ok("JF_N_CROWN_SUP", f"""DECLARE
  v_t NUMBER; v_c NUMBER; v_hit PLS_INTEGER := 0; v_p4 PLS_INTEGER := 0; v_before PLS_INTEGER := 0; v_own PLS_INTEGER := 0;
  a jf_api.jf_types.t_num_tab; b jf_api.jf_types.t_num_tab; c jf_api.jf_types.t_vc2_tab; d jf_api.jf_types.t_vc2_tab;
  e jf_api.jf_types.t_vc2_tab; f jf_api.jf_types.t_num_tab;
  v_corr VARCHAR2(60); v_ast VARCHAR2(30); v_pst VARCHAR2(30); v_tier VARCHAR2(4); v_ver NUMBER; v_agency VARCHAR2(60);
  v_rvno NUMBER; v_alc NUMBER; v_dec NUMBER; v_rrc NUMBER; v_asg VARCHAR2(400); v_av NUMBER; v_avn NUMBER; v_rel VARCHAR2(30);
  v_new NUMBER; v_new_aver NUMBER; v_new_ver NUMBER; v_by VARCHAR2(400);
BEGIN
  jf_api.jf_casework_api.list_review_queue(1, 100, v_t, v_c, a, b, c, d, e, f);
  FOR i IN 1..v_c LOOP IF b(i) = 10 THEN v_before := 1; END IF; IF b(i) = 5 THEN v_p4 := 1; END IF; END LOOP;
  jf_api.jf_casework_api.get_case_overview(10, v_corr, v_ast, v_pst, v_tier, v_ver, v_agency, v_rvno, v_alc, v_dec, v_rrc, v_asg, v_av, v_avn, v_rel);
  jf_api.jf_crown_api.submit_for_review(10, v_ver, v_new);
  jf_api.jf_casework_api.list_review_queue(1, 100, v_t, v_c, a, b, c, d, e, f);
  FOR i IN 1..v_c LOOP
    IF b(i) = 10 AND a(i) = 10 AND c(i) = 'JF-DEMO-010' AND d(i) = 'SYNTHETIC DEMO North Crown Counsel A' AND e(i) LIKE '____-__-__ __:__ UTC' AND f(i) = v_new THEN v_hit := 1; END IF;
  END LOOP;
  jf_api.jf_crown_api.save_assessment_version(10, v_new, 'Wave6 {TAG} supervisor revision', v_new_aver, v_new_ver);
  jf_api.jf_casework_api.list_review_queue(1, 100, v_t, v_c, a, b, c, d, e, f);
  FOR i IN 1..v_c LOOP IF b(i) = 10 THEN v_own := 1; END IF; END LOOP;
  IF v_before = 0 AND v_hit = 1 AND v_p4 = 0 AND v_own = 0 THEN
    DBMS_OUTPUT.PUT_LINE('OK:queue shows case 10 only while the supervisor is not the proposer; P4 case 5 never listed');
  ELSE
    DBMS_OUTPUT.PUT_LINE('BAD:before=' || v_before || ' hit=' || v_hit || ' p4=' || v_p4 || ' own=' || v_own);
  END IF;
  ROLLBACK;
END;
/""")
    seed = ok("JF_N_CROWN_SUP", blk(
        "list_review_queue", "1, 100",
        "FOR i IN 1..o_cnt LOOP IF o_caseids(i) = 5 THEN v_p4 := 1; END IF; END LOOP;"
        + verdict("v_p4 = 0 AND o_total >= o_cnt", "'seeded REVIEW_REQUIRED P4 case 5 is not listed without a grant'", "'p4=' || v_p4"), "v_p4 PLS_INTEGER := 0;"))
    page = ok("JF_N_CROWN_SUP", blk("list_review_queue", "NULL, 1000", verdict("o_cnt <= 100", "'clamped'", "'cnt=' || o_cnt")))
    call = blk("list_review_queue", "1, 25")
    negs = [denied(u, call) for u in ("JF_N_CROWN_A", "JF_N_INTAKE") + CROWN_NEG_POLICE] + [noexec(u, call) for u in CROWN_NEG_NOEXEC]
    return all_ok(fixture, seed, page, *negs)


@test("cw_counsel_choices", ["JF-INT-001", "JF-SEC-003", "JF-SEC-009"])
def _t_counsel() -> Tuple[bool, str]:
    exp_n = admin_int("SELECT COUNT(DISTINCT m.principal_id) FROM jf_sec.jf_membership m JOIN jf_sec.jf_app_principal p ON p.principal_id = m.principal_id "
                      "WHERE m.role_code = 'JFR_COUNSEL' AND m.region_code = 'NORTH' AND m.active_flag = 'Y' AND p.active_flag = 'Y' "
                      "AND m.effective_from <= SYSTIMESTAMP AND (m.effective_to IS NULL OR m.effective_to > SYSTIMESTAMP)")
    exp_c = admin_int("SELECT COUNT(DISTINCT m.principal_id) FROM jf_sec.jf_membership m JOIN jf_sec.jf_app_principal p ON p.principal_id = m.principal_id "
                      "WHERE m.role_code = 'JFR_COUNSEL' AND m.region_code = 'COAST' AND m.active_flag = 'Y' AND p.active_flag = 'Y' "
                      "AND m.effective_from <= SYSTIMESTAMP AND (m.effective_to IS NULL OR m.effective_to > SYSTIMESTAMP)")
    loop = "FOR i IN 1..o_cnt LOOP IF o_pids(i) = 7 THEN v7 := 1; END IF; IF o_pids(i) = 9 THEN v9 := 1; END IF; IF o_pids(i) = 10 THEN v10 := 1; END IF; END LOOP;"
    d = "v7 PLS_INTEGER := 0; v9 PLS_INTEGER := 0; v10 PLS_INTEGER := 0;"
    n = ok("JF_N_INTAKE", blk("list_counsel_choices", "", loop + verdict(
        f"o_cnt = {exp_n} AND v9 = 0 AND v10 = 0 AND (v7 = 1 OR {exp_n} = 0)", "'north counsel=' || o_cnt", "'cnt=' || o_cnt || ' exp {exp_n} v9=' || v9 || ' v10=' || v10"), d))
    sup = ok("JF_N_CROWN_SUP", blk("list_counsel_choices", "", verdict(f"o_cnt = {exp_n}", "'supervisor sees the same list'", "'cnt=' || o_cnt"), d))
    c = ok("JF_C_INTAKE", blk("list_counsel_choices", "", loop + verdict(
        f"o_cnt = {exp_c} AND v7 = 0 AND v10 = 0", "'coast counsel=' || o_cnt", "'cnt=' || o_cnt || ' v7=' || v7"), d))
    negs = [denied(u, blk("list_counsel_choices")) for u in ("JF_N_CROWN_A",) + CROWN_NEG_POLICE] + [noexec(u, blk("list_counsel_choices")) for u in CROWN_NEG_NOEXEC]
    return all_ok(n, sup, c, *negs)


@test("cw_reason_codes", ["JF-CWN-001", "JF-SEC-003"])
def _t_reasons() -> Tuple[bool, str]:
    exp = admin_int("SELECT COUNT(*) FROM jf_data.jf_config_lookup WHERE domain_code = 'DECISION_REASON' AND active_flag = 'Y'")
    pos = ok("JF_N_CROWN_A", blk("list_reason_codes", "", verdict(
        f"o_cnt = {exp} AND o_codes(1) = 'EVID_SUFF' AND o_labels(1) = 'Substantial likelihood of conviction' AND o_codes(2) = 'EVID_INSUFF' AND o_codes(3) = 'PUB_INT_ALT'",
        "'reason codes=' || o_cnt", "'cnt=' || o_cnt || ' first=' || o_codes(1)")))
    sup = ok("JF_N_CROWN_SUP", blk("list_reason_codes", "", verdict(f"o_cnt = {exp}", "'supervisor ok'", "'cnt=' || o_cnt")))
    negs = [denied(u, blk("list_reason_codes")) for u in ("JF_N_INTAKE",) + CROWN_NEG_POLICE] + [noexec(u, blk("list_reason_codes")) for u in CROWN_NEG_NOEXEC]
    return all_ok(pos, sup, *negs)


# =========================================================================
# 3. Cross-cutting
# =========================================================================

@test("cw_restricted_notes_canary", ["JF-SEC-004", "JF-SEC-005", "JF-SEC-010"])
def _t_canary() -> Tuple[bool, str]:
    # The seed gives every assessment version the note 'SYNTHETIC DEMO internal assessment note for <corr>'. That text lives
    # only in jf_assessment_version.restricted_notes. No projection may ever carry it, least of all to a police account.
    canary = "internal assessment note"
    seeded = admin_int(f"SELECT COUNT(*) FROM jf_data.jf_assessment_version WHERE restricted_notes LIKE '%{canary}%'")
    police = ok("JF_N_POL_A", f"""DECLARE
  v_all VARCHAR2(32767); v_t NUMBER; v_c NUMBER;
  ids jf_api.jf_types.t_num_tab; v1 jf_api.jf_types.t_vc2_tab; v2 jf_api.jf_types.t_vc2_tab; v3 jf_api.jf_types.t_vc2_tab;
  v4 jf_api.jf_types.t_vc2_tab; v5 jf_api.jf_types.t_vc2_tab; n1 jf_api.jf_types.t_num_tab; n2 jf_api.jf_types.t_num_tab;
  n3 jf_api.jf_types.t_num_tab; v6 jf_api.jf_types.t_vc2_tab; n4 jf_api.jf_types.t_num_tab;
  v_ag VARCHAR2(400); v_st VARCHAR2(400); v_rv NUMBER; v_inv NUMBER; v_corr VARCHAR2(400); v_vid NUMBER; v_vno NUMBER;
  v_narr VARCHAR2(4000); v_alc NUMBER; v_sub VARCHAR2(400);
  PROCEDURE add_v(p IN jf_api.jf_types.t_vc2_tab, p_n IN NUMBER) IS BEGIN FOR i IN 1..p_n LOOP v_all := SUBSTR(v_all || '|' || p(i), 1, 32000); END LOOP; END add_v;
BEGIN
  jf_api.jf_casework_api.list_my_investigations_page(1, 100, v_t, v_c, ids, v1, v2, v3, v4, n1, n2, v5, n3);
  add_v(v1, v_c); add_v(v2, v_c); add_v(v3, v_c); add_v(v5, v_c);
  FOR r IN 1..7 LOOP
    jf_api.jf_casework_api.get_rcc_overview(r, v_ag, v_st, v_rv, v_inv, v_corr, v_vid, v_vno, v_narr, v_alc, v_sub);
    v_all := SUBSTR(v_all || '|' || v_ag || '|' || v_corr || '|' || v_narr, 1, 32000);
    jf_api.jf_casework_api.list_report_allegations(r, v_c, n1, n2, v1, v2, v3);
    add_v(v1, v_c); add_v(v2, v_c); add_v(v3, v_c);
  END LOOP;
  jf_api.jf_casework_api.list_party_choices(v_c, n1, v1, v2);
  add_v(v1, v_c); add_v(v2, v_c);
  jf_api.jf_casework_api.list_open_info_requests(v_c, n1, v1, v2, v3, v4);
  add_v(v1, v_c); add_v(v2, v_c); add_v(v3, v_c); add_v(v4, v_c);
  IF INSTR(LOWER(v_all), '{canary}') = 0 AND LENGTH(v_all) > 200 AND INSTR(LOWER(v_all), 'restricted') = 0 AND INSTR(v_all, '@example.invalid') = 0 THEN
    DBMS_OUTPUT.PUT_LINE('OK:scanned ' || LENGTH(v_all) || ' characters of police output, canary absent');
  ELSE
    DBMS_OUTPUT.PUT_LINE('BAD:canary found or nothing scanned len=' || LENGTH(v_all));
  END IF;
END;
/""")
    counsel = ok("JF_N_CROWN_A", f"""DECLARE
  v_all VARCHAR2(32767); v_c NUMBER; a jf_api.jf_types.t_num_tab; b jf_api.jf_types.t_num_tab; c jf_api.jf_types.t_vc2_tab;
  d jf_api.jf_types.t_vc2_tab; e jf_api.jf_types.t_vc2_tab; f jf_api.jf_types.t_num_tab; g jf_api.jf_types.t_vc2_tab;
  h jf_api.jf_types.t_vc2_tab; i2 jf_api.jf_types.t_vc2_tab; j jf_api.jf_types.t_vc2_tab; k jf_api.jf_types.t_num_tab;
  v_corr VARCHAR2(4000); v_ast VARCHAR2(4000); v_pst VARCHAR2(4000); v_tier VARCHAR2(4000); v_ver NUMBER; v_agency VARCHAR2(4000);
  v_rvno NUMBER; v_alc NUMBER; v_dec NUMBER; v_rrc NUMBER; v_asg VARCHAR2(4000); v_av NUMBER; v_avn NUMBER; v_rel VARCHAR2(4000);
BEGIN
  jf_api.jf_casework_api.get_case_overview(1, v_corr, v_ast, v_pst, v_tier, v_ver, v_agency, v_rvno, v_alc, v_dec, v_rrc, v_asg, v_av, v_avn, v_rel);
  v_all := v_corr || '|' || v_ast || '|' || v_pst || '|' || v_asg || '|' || v_rel || '|' || v_agency;
  jf_api.jf_casework_api.list_case_allegations(1, v_c, a, b, c, d, e, f, g, h, i2, j, k);
  FOR n IN 1..v_c LOOP v_all := v_all || '|' || c(n) || '|' || d(n) || '|' || e(n) || '|' || g(n) || '|' || h(n) || '|' || i2(n); END LOOP;
  IF INSTR(LOWER(v_all), '{canary}') = 0 AND LENGTH(v_all) > 50 THEN
    DBMS_OUTPUT.PUT_LINE('OK:counsel projections of case 1 never carry restricted notes');
  ELSE
    DBMS_OUTPUT.PUT_LINE('BAD:restricted note text in counsel output');
  END IF;
END;
/""")
    crown_calls = [
        denied("JF_N_POL_A", blk("get_case_overview", "1")),
        denied("JF_N_POL_A", blk("list_case_allegations", "1")),
        denied("JF_N_POL_SUP", blk("list_decision_history", "1")),
        denied("JF_N_POL_A", blk("list_case_info_requests", "4")),
        denied("JF_N_POL_A", blk("list_review_queue", "1, 25")),
    ]
    return all_ok((seeded > 0, f"seeded restricted notes carrying the canary={seeded}"), police, counsel, *crown_calls)


@test("cw_grants_and_isolation", ["JF-SEC-001", "JF-SEC-007", "JF-SEC-011"])
def _t_grants() -> Tuple[bool, str]:
    out = scalar("ADMIN", "SELECT LISTAGG(grantee, ',') WITHIN GROUP (ORDER BY grantee) FROM dba_tab_privs "
                          "WHERE owner = 'JF_API' AND table_name = 'JF_CASEWORK_API' AND privilege = 'EXECUTE'")
    want = "JF_BUILD,JFR_COUNSEL,JFR_CROWN_SUP,JFR_INTAKE,JFR_POLICE,JFR_POLICE_SUP"
    grants = (sorted(out.split(",")) == sorted(want.split(",")), f"EXECUTE grantees={out}")
    tables = admin_int("SELECT COUNT(*) FROM dba_tab_privs WHERE owner IN ('JF_DATA','JF_SEC') AND grantee LIKE 'JFR\\_%' ESCAPE '\\'")
    public = admin_int("SELECT COUNT(*) FROM dba_tab_privs WHERE grantee = 'PUBLIC' AND owner = 'JF_API' AND table_name = 'JF_CASEWORK_API'")
    base_sel = [
        expect_error("JF_N_POL_A", "SELECT COUNT(*) FROM jf_data.jf_party;", "ORA-00942|ORA-01031"),
        expect_error("JF_N_CROWN_A", "SELECT COUNT(*) FROM jf_data.jf_assessment_version;", "ORA-00942|ORA-01031"),
        expect_error("JF_N_INTAKE", "SELECT COUNT(*) FROM jf_data.jf_crown_intake;", "ORA-00942|ORA-01031"),
    ]
    jf_api_party = admin_int("SELECT COUNT(*) FROM dba_tab_privs WHERE owner = 'JF_DATA' AND table_name = 'JF_PARTY' AND grantee = 'JF_API' AND privilege = 'INSERT'")
    return all_ok(grants, (tables == 0, f"table privileges held by JFR_ roles={tables}"), (public == 0, f"PUBLIC grants={public}"),
                  (jf_api_party == 1, "JF_API (definer schema) holds INSERT on jf_party"), *base_sel)


@test("cw_package_source_rules", ["JF-TXN-001", "JF-SEC-002", "JF-SEC-005", "JF-OPS-001"])
def _t_source() -> Tuple[bool, str]:
    nonc = "NOT REGEXP_LIKE(text, '^[[:space:]]*--')"
    non_ascii = admin_int("SELECT COUNT(*) FROM dba_source WHERE owner = 'JF_API' AND name = 'JF_CASEWORK_API' AND LENGTHB(text) != LENGTH(text)")
    txn = admin_int(
        f"""SELECT COUNT(*) FROM dba_source WHERE owner = 'JF_API' AND name = 'JF_CASEWORK_API' AND type = 'PACKAGE BODY' AND {nonc}
            AND REGEXP_LIKE(text, '(^|[^A-Za-z_])(COMMIT|ROLLBACK)[[:space:]]*;', 'i')""")
    notes = admin_int(f"SELECT COUNT(*) FROM dba_source WHERE owner = 'JF_API' AND name = 'JF_CASEWORK_API' AND {nonc} AND REGEXP_LIKE(text, 'restricted_notes|contacts_restricted|email_synthetic|address_synthetic|content_blob|narrative_text', 'i') AND NOT REGEXP_LIKE(text, 'DBMS_LOB.SUBSTR\\(v.narrative_text')")
    definer = admin_int("SELECT COUNT(*) FROM dba_procedures WHERE owner = 'JF_API' AND object_name = 'JF_CASEWORK_API' AND authid = 'DEFINER' AND procedure_name IS NULL")
    procs = admin_int("SELECT COUNT(DISTINCT procedure_name) FROM dba_procedures WHERE owner = 'JF_API' AND object_name = 'JF_CASEWORK_API' AND procedure_name IS NOT NULL")
    ident = admin_int("SELECT COUNT(*) FROM dba_arguments WHERE owner = 'JF_API' AND package_name = 'JF_CASEWORK_API' AND in_out = 'IN' "
                      "AND (UPPER(argument_name) LIKE '%ACTOR%' OR UPPER(argument_name) LIKE '%USERNAME%' OR UPPER(argument_name) LIKE '%PRINCIPAL_ID%')")
    invalid = admin_int("SELECT COUNT(*) FROM dba_objects WHERE owner IN ('JF_DATA','JF_SEC','JF_API') AND status != 'VALID'")
    good = non_ascii == 0 and txn == 0 and notes == 0 and definer == 1 and procs == 16 and ident == 0 and invalid == 0
    return good, (f"non_ascii={non_ascii} commit_rollback_stmts={txn} restricted_columns_referenced={notes} authid_definer={definer} "
                  f"procedures={procs} actor_params={ident} invalid_objects={invalid}")


# =========================================================================
# Runner
# =========================================================================

def main() -> int:
    ap = argparse.ArgumentParser(description="JusticeFlow Wave 6 casework API tests")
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
        out_path.write_text(json.dumps({"suite": "justiceflow-wave6-casework", "results": results}, indent=2))
        print(f"JSON written: {out_path}")

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
