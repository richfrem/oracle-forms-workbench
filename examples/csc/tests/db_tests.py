#!/usr/bin/env python3
"""
db_tests.py (CLI)
=====================================

Purpose:
    Database tests for the CSC example app. Logs in as each fictional test account and checks that the
    database itself enforces the 24 business rules (CSC-BR-001..024): office isolation (VPD), roles,
    ownership, the six-stage workflow, required fields, four-eyes review, append-only notes and history,
    optimistic locking and atomic changes. Every test names the rules it proves, so the results can be
    lined up with the rule catalogue (--json).

Layer: Example app tests (examples/csc)

Usage Examples:
    python3 examples/csc/tests/db_tests.py                 # after examples/csc/install.sh
    python3 examples/csc/tests/db_tests.py -k review       # only tests whose name contains "review"
    python3 examples/csc/tests/db_tests.py --json "$OFW_WORK_DIR/test-results/csc-db.json"

Key Input Dependencies:
    - .env: DB_USER/DB_PASSWORD (administrator), CSC_TEST_PASSWORD, CSC_BUILD_PASSWORD
    - podman with the oracle23ai-lite container; the CSC schema installed

Output / exit codes:
    One PASS/FAIL line per test with its rule IDs, a summary, and rules no test covers.
    0 = all passed, 1 = a test failed. Tests commit their own new cases (titles start with "Test:");
    the seeded cases 1001-2001 are never changed. Rerun install.sh to reset.
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Callable, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "plugins/oracle-forms/.apm/skills/working-with-oracle-database-objects/scripts"))
from oracle_session import Target, exec_sqlplus, load_settings  # noqa: E402

SETTINGS = load_settings()
CONTAINER, CONNECT = "oracle23ai-lite", f"localhost/{SETTINGS.get('DB_SERVICE') or 'FREEPDB1'}"
HEAD = "SET HEADING OFF FEEDBACK OFF PAGESIZE 0 LINESIZE 300 SERVEROUTPUT ON\nWHENEVER SQLERROR CONTINUE\n"
API = "csc_owner.csc_api"
ALL_RULES = [f"CSC-BR-{n:03d}" for n in range(1, 25)]
# Missing object privilege on DML: ORA-01031 before 23ai; 23ai names it (ORA-41900).
NO_PRIV = "ORA-01031|ORA-41900"


def target(user: str) -> Target:
    """Session for a test account (or 'ADMIN' for DB_USER)."""
    if user == "ADMIN":
        return Target(CONTAINER, "exec sqlplus -s -L /nolog\n", CONNECT, SETTINGS["DB_USER"], SETTINGS["DB_PASSWORD"])
    pwd = SETTINGS["CSC_BUILD_PASSWORD" if user == "CSC_BUILD" else "CSC_TEST_PASSWORD"]
    return Target(CONTAINER, "exec sqlplus -s -L /nolog\n", CONNECT, user, pwd)


def run(user: str, sql: str) -> str:
    _code, out = exec_sqlplus(target(user), HEAD + sql)
    return out


def scalar(user: str, query: str) -> str:
    out = run(user, query.rstrip(";") + ";")
    return out.strip().splitlines()[0].strip() if out.strip() else ""


def errors(out: str) -> List[str]:
    return re.findall(r"(ORA-\d{5}|PLS-\d{5})", out)


def expect_error(user: str, plsql: str, code: str, rule_text: str = "") -> Tuple[bool, str]:
    """True when plsql as user raises one of the codes ('ORA-20104' or 'ORA-01031|ORA-41900'), and, when
    given, the message names the rule (the screen shows the same text)."""
    out = run(user, plsql + "\nROLLBACK;")
    found = errors(out)
    ok = any(c in found for c in code.split("|")) and (not rule_text or rule_text in out)
    return ok, f"expected {code} {rule_text}, got {found or 'no error'}"


def call(user: str, body: str) -> str:
    """Run an API call and commit; returns the output (errors included)."""
    return run(user, f"BEGIN {body} END;\n/\nCOMMIT;")


def version(case_id: int) -> str:
    return scalar("CSC_REVIEW_A", f"SELECT version_no FROM csc_owner.csc_case WHERE case_id = {case_id}")


def status(case_id: int) -> str:
    return scalar("CSC_REVIEW_A", f"SELECT status FROM csc_owner.csc_case WHERE case_id = {case_id}")


def new_case(stage: str = "DRAFT", officer: str = "CSC_OFFICER_A", title: str = "Test: case",
             location: Optional[str] = "Room 9") -> int:
    """A fresh committed case taken through the API to the given status by the right people."""
    loc = "NULL" if location is None else f"'{location}'"
    out = run("CSC_INTAKE_A", f"VAR n NUMBER\nBEGIN :n := {API}.create_case('{title}', 'Made by db_tests', {loc}); END;\n/\nCOMMIT;\nPRINT n")
    ids = re.findall(r"^\s*(\d{4,})\s*$", out, re.M)
    if not ids:
        raise RuntimeError(f"create_case failed: {errors(out)} {out[-200:]}")
    cid = int(ids[-1])
    steps = [("TRIAGE", "CSC_INTAKE_A", "submit_case({c}, {v});"),
             ("ASSIGNED", "CSC_COORD_A", "assign_case({c}, {v}, 'FACILITY', 'LOW', NULL, '" + officer + "');"),
             ("IN_PROGRESS", officer, "start_work({c}, {v});"),
             ("REVIEW", officer, "save_resolution({c}, {v}, 'Looked at it', 'FIXED', 'Fixed it');"),
             ("REVIEW", officer, "submit_resolution({c}, {v});"),
             ("CLOSED", "CSC_SUP_A", "close_case({c}, {v}, 'Checked');")]
    order = ["DRAFT", "TRIAGE", "ASSIGNED", "IN_PROGRESS", "REVIEW", "CLOSED"]
    for to, user, body in steps:
        if order.index(stage) < order.index(to):
            break
        out = call(user, f"{API}." + body.format(c=cid, v=version(cid)))
        if errors(out):
            raise RuntimeError(f"setup step {body.split('(')[0]} failed: {errors(out)}")
    return cid


TESTS: List[Tuple[str, List[str], Callable[[], Tuple[bool, str]]]] = []


def test(name: str, *rules: int):
    def deco(fn):
        TESTS.append((name, [f"CSC-BR-{r:03d}" for r in rules], fn))
        return fn
    return deco


# --- Access and office (BR-001, BR-002, BR-020, BR-023, BR-024) -------------------------------------------

@test("owner_cannot_log_in", 23)
def _():
    _c, out = exec_sqlplus(Target(CONTAINER, "exec sqlplus -s -L /nolog\n", CONNECT, "CSC_OWNER", "x"), "SELECT 1 FROM dual;")
    return "ORA-01017" in out, "expected ORA-01017 for the NO AUTHENTICATION owner"


@test("vpd_office_isolation_cases", 1)
def _():
    q = "SELECT COUNT(*) FROM csc_owner.csc_case_v WHERE case_id < 3000"
    counts = {u: scalar(u, q) for u in ("CSC_INTAKE_A", "CSC_REVIEW_A", "CSC_INTAKE_C", "CSC_BUILD")}
    return counts == {"CSC_INTAKE_A": "8", "CSC_REVIEW_A": "8", "CSC_INTAKE_C": "1", "CSC_BUILD": "0"}, \
        f"seeded cases seen: {counts} (want 8/8/1/0)"


@test("vpd_office_isolation_notes_and_history", 1)
def _():
    n = scalar("CSC_INTAKE_C", "SELECT COUNT(*) FROM csc_owner.csc_note WHERE case_id < 2000")
    e = scalar("CSC_INTAKE_C", "SELECT COUNT(*) FROM csc_owner.csc_case_event WHERE case_id < 2000")
    return (n, e) == ("0", "0"), f"Cedar sees Alder notes={n} events={e} (want 0, 0)"


@test("other_office_case_unavailable", 1)
def _():
    return expect_error("CSC_COORD_A", f"EXEC {API}.assign_case(2001, 2, 'SIGNAGE', 'LOW', NULL, 'CSC_OFFICER_A')",
                        "ORA-20101", "CSC-BR-001")


@test("unmapped_account_refused", 1)
def _():
    return expect_error("CSC_BUILD", f"VAR n NUMBER\nEXEC :n := {API}.create_case('x', 'y', 'z')", "ORA-20101", "CSC-BR-001")


@test("wrong_role_refused", 2)
def _():
    ok1, d1 = expect_error("CSC_OFFICER_A", f"VAR n NUMBER\nEXEC :n := {API}.create_case('x', 'y', 'z')", "ORA-20102", "CSC-BR-002")
    ok2, d2 = expect_error("CSC_REVIEW_A", f"EXEC {API}.assign_case(1002, 2, 'SIGNAGE', 'LOW', NULL, 'CSC_OFFICER_A')", "ORA-20102")
    ok3, d3 = expect_error("CSC_REVIEW_A", f"EXEC {API}.add_note(1004, 'hello')", "ORA-20102")
    return ok1 and ok2 and ok3, f"{d1}; {d2}; {d3}"


@test("no_direct_dml_on_cases", 23, 24)
def _():
    ok1, d1 = expect_error("CSC_SUP_A", "UPDATE csc_owner.csc_case SET status = 'CLOSED' WHERE case_id = 1005;", NO_PRIV)
    ok2, d2 = expect_error("CSC_INTAKE_A", "UPDATE csc_owner.csc_case SET office_id = 20, created_by = 'X' WHERE case_id = 1001;", NO_PRIV)
    ok3, d3 = expect_error("CSC_INTAKE_A", "INSERT INTO csc_owner.csc_case (case_id, office_id, status, created_by, updated_by) VALUES (9, 10, 'DRAFT', 'X', 'X');", NO_PRIV)
    return ok1 and ok2 and ok3, f"{d1}; {d2}; {d3}"


@test("notes_and_history_append_only", 20)
def _():
    ok1, d1 = expect_error("CSC_OFFICER_A", "UPDATE csc_owner.csc_note SET note_text = 'changed' WHERE note_id = 1;", NO_PRIV)
    ok2, d2 = expect_error("CSC_SUP_A", "DELETE FROM csc_owner.csc_case_event WHERE case_id = 1004;", NO_PRIV)
    return ok1 and ok2, f"{d1}; {d2}"


@test("identity_set_by_database", 24)
def _():
    cid = new_case()
    row = scalar("CSC_INTAKE_A", f"SELECT office_id || ':' || created_by || ':' || status || ':' || version_no "
                                 f"FROM csc_owner.csc_case WHERE case_id = {cid}")
    return row == "10:CSC_INTAKE_A:DRAFT:1", f"case {cid}: {row}"


# --- Capture (BR-003, BR-004, BR-005) ----------------------------------------------------------------------

@test("only_creator_changes_draft", 3)
def _():
    return expect_error("CSC_INTAKE_B", f"EXEC {API}.save_capture(1001, 1, 'x', 'y', 'z')", "ORA-20103", "CSC-BR-003")


@test("submit_needs_title_description_location", 4)
def _():
    cid = new_case(location=None)
    return expect_error("CSC_INTAKE_A", f"EXEC {API}.submit_case({cid}, 1)", "ORA-20104", "location")


@test("capture_locked_after_submit", 5)
def _():
    cid = new_case("TRIAGE")
    return expect_error("CSC_INTAKE_A", f"EXEC {API}.save_capture({cid}, {version(cid)}, 'x', 'y', 'z')", "ORA-20105", "CSC-BR-005")


# --- Triage and assignment (BR-006..BR-010) ---------------------------------------------------------------

@test("assign_needs_active_category", 6)
def _():
    return expect_error("CSC_COORD_A", f"EXEC {API}.assign_case(1002, 2, 'FURNITURE', 'LOW', NULL, 'CSC_OFFICER_A')", "ORA-20106")


@test("assign_needs_priority", 7)
def _():
    return expect_error("CSC_COORD_A", f"EXEC {API}.assign_case(1002, 2, 'SIGNAGE', 'URGENT', NULL, 'CSC_OFFICER_A')", "ORA-20107")


@test("high_priority_needs_reason", 8)
def _():
    return expect_error("CSC_COORD_A", f"EXEC {API}.assign_case(1002, 2, 'SIGNAGE', 'HIGH', ' ', 'CSC_OFFICER_A')",
                        "ORA-20108", "CSC-BR-008: High priority needs an explanation")


@test("assignee_must_be_active_officer_in_office", 9)
def _():
    ok1, d1 = expect_error("CSC_COORD_A", f"EXEC {API}.assign_case(1002, 2, 'SIGNAGE', 'LOW', NULL, 'CSC_OFFICER_C')", "ORA-20109")
    ok2, d2 = expect_error("CSC_COORD_A", f"EXEC {API}.assign_case(1002, 2, 'SIGNAGE', 'LOW', NULL, 'CSC_OFFICER_X')", "ORA-20109")
    ok3, d3 = expect_error("CSC_COORD_A", f"EXEC {API}.assign_case(1002, 2, 'SIGNAGE', 'LOW', NULL, 'CSC_SUP_A')", "ORA-20109")
    return ok1 and ok2 and ok3, f"Cedar: {d1}; inactive: {d2}; not an officer: {d3}"


@test("reassign_only_before_work_starts", 10, 11)
def _():
    cid = new_case("ASSIGNED")
    out = call("CSC_COORD_A", f"{API}.reassign_case({cid}, {version(cid)}, 'CSC_OFFICER_B');")
    if errors(out):
        return False, f"reassign failed: {errors(out)}"
    ok1, d1 = expect_error("CSC_OFFICER_A", f"EXEC {API}.start_work({cid}, {version(cid)})", "ORA-20111")
    call("CSC_OFFICER_B", f"{API}.start_work({cid}, {version(cid)});")
    ok2, d2 = expect_error("CSC_COORD_A", f"EXEC {API}.reassign_case({cid}, {version(cid)}, 'CSC_OFFICER_A')", "ORA-20110")
    return ok1 and ok2 and status(cid) == "IN_PROGRESS", f"old assignee: {d1}; after start: {d2}"


# --- Workflow and resolution (BR-011, BR-012, BR-013) -----------------------------------------------------

@test("skipped_stage_refused", 12)
def _():
    ok1, d1 = expect_error("CSC_OFFICER_A", f"EXEC {API}.submit_resolution(1003, 3)", "ORA-20112", "CSC-BR-012")
    ok2, d2 = expect_error("CSC_SUP_A", f"EXEC {API}.close_case(1004, 4, 'x')", "ORA-20112")
    return ok1 and ok2, f"{d1}; {d2}"


@test("only_assignee_works_case", 11)
def _():
    return expect_error("CSC_OFFICER_B", f"EXEC {API}.save_resolution(1004, 4, 'x', 'FIXED', 'y')", "ORA-20111", "CSC-BR-011")


@test("resolution_needs_summary_code_text", 13)
def _():
    cid = new_case("IN_PROGRESS")
    return expect_error("CSC_OFFICER_A", f"EXEC {API}.submit_resolution({cid}, {version(cid)})", "ORA-20113", "work summary")


# --- Review (BR-014..BR-017) ------------------------------------------------------------------------------

@test("no_self_review_even_with_both_roles", 14)
def _():
    ok1, d1 = expect_error("CSC_DUAL_A", f"EXEC {API}.close_case(1008, 5, 'Looks fine')", "ORA-20114", "CSC-BR-014")
    ok2, d2 = expect_error("CSC_DUAL_A", f"EXEC {API}.return_case(1008, 5, 'Redo')", "ORA-20114")
    return ok1 and ok2, f"{d1}; {d2}"


@test("return_needs_reason", 15)
def _():
    return expect_error("CSC_SUP_A", f"EXEC {API}.return_case(1005, 5, '  ')", "ORA-20115", "CSC-BR-015")


@test("return_keeps_assignee_and_resolution", 15, 16)
def _():
    cid = new_case("REVIEW")
    out = call("CSC_SUP_A", f"{API}.return_case({cid}, {version(cid)}, 'Add the room number');")
    if errors(out):
        return False, f"return failed: {errors(out)}"
    row = scalar("CSC_REVIEW_A", f"SELECT status || ':' || assignee || ':' || resolution_text || ':' || return_reason "
                                 f"FROM csc_owner.csc_case WHERE case_id = {cid}")
    resubmit = call("CSC_OFFICER_A", f"{API}.submit_resolution({cid}, {version(cid)});")
    return (row == "IN_PROGRESS:CSC_OFFICER_A:Fixed it:Add the room number" and not errors(resubmit)
            and status(cid) == "REVIEW"), f"after return: {row}; resubmit: {errors(resubmit) or 'ok'}"


@test("return_refused_when_assignee_inactive", 16)
def _():
    cid = new_case("REVIEW", officer="CSC_OFFICER_B")
    try:
        run("ADMIN", "UPDATE csc_owner.csc_user_access SET active_flag = 'N' WHERE db_username = 'CSC_OFFICER_B';\nCOMMIT;")
        return expect_error("CSC_SUP_A", f"EXEC {API}.return_case({cid}, {version(cid)}, 'Redo')", "ORA-20116")
    finally:
        run("ADMIN", "UPDATE csc_owner.csc_user_access SET active_flag = 'Y' WHERE db_username = 'CSC_OFFICER_B';\nCOMMIT;")


@test("close_needs_comment", 17)
def _():
    return expect_error("CSC_SUP_A", f"EXEC {API}.close_case(1005, 5, NULL)", "ORA-20117", "CSC-BR-017")


@test("full_lifecycle_closes_with_history", 2, 4, 6, 7, 9, 11, 12, 13, 17, 22, 24)
def _():
    cid = new_case("CLOSED")
    row = scalar("CSC_REVIEW_A", f"SELECT status || ':' || closed_by || ':' || NVL2(closed_at, 'T', 'F') || ':' || version_no "
                                 f"FROM csc_owner.csc_case WHERE case_id = {cid}")
    ev = scalar("CSC_REVIEW_A", f"SELECT LISTAGG(event_type, ',') WITHIN GROUP (ORDER BY event_id) "
                                f"FROM csc_owner.csc_case_event WHERE case_id = {cid}")
    want = "CREATED,SUBMITTED,ASSIGNED,WORK_STARTED,RESOLUTION_SAVED,RESOLUTION_SUBMITTED,CLOSED"
    return row == "CLOSED:CSC_SUP_A:T:7" and ev == want, f"case {cid}: {row}; events {ev}"


# --- Closed, notes, locking, atomicity (BR-018, BR-019, BR-021, BR-022) -----------------------------------

@test("closed_case_cannot_change", 18)
def _():
    ok1, d1 = expect_error("CSC_SUP_A", f"EXEC {API}.return_case(1006, 6, 'Reopen')", "ORA-20118", "CSC-BR-018")
    ok2, d2 = expect_error("CSC_OFFICER_B", f"EXEC {API}.add_note(1006, 'late note')", "ORA-20118")
    return ok1 and ok2, f"{d1}; {d2}"


@test("note_needs_text", 19)
def _():
    return expect_error("CSC_OFFICER_A", f"EXEC {API}.add_note(1004, '   ')", "ORA-20119", "CSC-BR-019")


@test("note_added_with_event", 19, 22)
def _():
    cid = new_case()
    out = call("CSC_COORD_A", f"{API}.add_note({cid}, 'Called the caller back');")
    n = scalar("CSC_REVIEW_A", f"SELECT COUNT(*) || ':' || MAX(author) FROM csc_owner.csc_note WHERE case_id = {cid}")
    e = scalar("CSC_REVIEW_A", f"SELECT COUNT(*) FROM csc_owner.csc_case_event WHERE case_id = {cid} AND event_type = 'NOTE_ADDED'")
    return not errors(out) and n == "1:CSC_COORD_A" and e == "1", f"notes {n}, events {e}, {errors(out)}"


@test("stale_version_refused", 21)
def _():
    cid = new_case()
    call("CSC_INTAKE_A", f"{API}.save_capture({cid}, 1, 'Test: first save', 'd', 'l');")
    return expect_error("CSC_INTAKE_A", f"EXEC {API}.save_capture({cid}, 1, 'Test: second save', 'd', 'l')", "ORA-20121", "CSC-BR-021")


@test("refused_change_leaves_nothing", 22)
def _():
    cid = new_case("TRIAGE")
    before = scalar("CSC_REVIEW_A", f"SELECT version_no || ':' || (SELECT COUNT(*) FROM csc_owner.csc_case_event e "
                                    f"WHERE e.case_id = {cid}) FROM csc_owner.csc_case WHERE case_id = {cid}")
    call("CSC_COORD_A", f"{API}.assign_case({cid}, {version(cid)}, 'SIGNAGE', 'HIGH', NULL, 'CSC_OFFICER_A');")
    after = scalar("CSC_REVIEW_A", f"SELECT version_no || ':' || (SELECT COUNT(*) FROM csc_owner.csc_case_event e "
                                   f"WHERE e.case_id = {cid}) || ':' || status FROM csc_owner.csc_case WHERE case_id = {cid}")
    return after == before + ":TRIAGE", f"before {before}, after {after}"


@test("every_change_has_its_event", 22)
def _():
    n = scalar("CSC_REVIEW_A", "SELECT COUNT(*) FROM csc_owner.csc_case c WHERE c.case_id >= 5000 AND NOT EXISTS "
                               "(SELECT 1 FROM csc_owner.csc_case_event e WHERE e.case_id = c.case_id "
                               "AND e.case_version = c.version_no)")
    return n == "0", f"test cases whose current version has no event: {n}"


@test("actions_follow_role_and_status", 2, 3, 11, 14)
def _():
    got = {(u, c): scalar(u, f"SELECT NVL({API}.actions({c}), '-') FROM dual")
           for u, c in (("CSC_INTAKE_A", 1001), ("CSC_INTAKE_B", 1001), ("CSC_COORD_A", 1002),
                        ("CSC_OFFICER_A", 1004), ("CSC_OFFICER_B", 1004), ("CSC_DUAL_A", 1008),
                        ("CSC_SUP_A", 1008), ("CSC_REVIEW_A", 1004), ("CSC_SUP_A", 1006))}
    want = {("CSC_INTAKE_A", 1001): "SAVE_CAPTURE,SUBMIT_CASE,ADD_NOTE", ("CSC_INTAKE_B", 1001): "ADD_NOTE",
            ("CSC_COORD_A", 1002): "ASSIGN_CASE,ADD_NOTE",
            ("CSC_OFFICER_A", 1004): "SAVE_RESOLUTION,SUBMIT_RESOLUTION,ADD_NOTE", ("CSC_OFFICER_B", 1004): "ADD_NOTE",
            ("CSC_DUAL_A", 1008): "ADD_NOTE", ("CSC_SUP_A", 1008): "RETURN_CASE,CLOSE_CASE,ADD_NOTE",
            ("CSC_REVIEW_A", 1004): "-", ("CSC_SUP_A", 1006): "-"}
    bad = {k: v for k, v in got.items() if want[k] != v}
    return not bad, f"differs: {bad}"


@test("audit_records_api_calls", 22)
def _():
    n = scalar("ADMIN", "SELECT COUNT(*) FROM unified_audit_trail WHERE dbusername = 'CSC_INTAKE_A' "
                        "AND object_name = 'CSC_API' AND event_timestamp > SYSTIMESTAMP - INTERVAL '1' DAY")
    return n.isdigit() and int(n) > 0, f"audit rows for CSC_INTAKE_A on CSC_API: {n}"


@test("no_invalid_objects")
def _():
    n = scalar("ADMIN", "SELECT COUNT(*) FROM dba_objects WHERE owner = 'CSC_OWNER' AND status <> 'VALID'")
    return n == "0", f"invalid objects: {n}"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="CSC database tests")
    ap.add_argument("-k", help="only tests whose name contains this")
    ap.add_argument("--json", help="write results (name, rules, passed, detail) to this file")
    args = ap.parse_args(argv)
    results = []
    for name, rules, fn in TESTS:
        if args.k and args.k not in name:
            continue
        try:
            ok, detail = fn()
        except Exception as exc:  # report and continue
            ok, detail = False, f"{type(exc).__name__}: {exc}"
        results.append({"name": name, "rules": rules, "passed": ok, "detail": "" if ok else detail})
        tags = " ".join(r[-3:] for r in rules)
        print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  [{tags}]" if tags else "") + ("" if ok else f"  -- {detail}"))
    failed = sum(not r["passed"] for r in results)
    print(f"\n{len(results) - failed}/{len(results)} passed")
    if not args.k:
        covered = {r for res in results for r in res["rules"]}
        missing = [r for r in ALL_RULES if r not in covered]
        print("rules without a database test: " + (", ".join(missing) or "none"))
    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(json.dumps({"app": "csc", "suite": "database", "results": results}, indent=2))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
