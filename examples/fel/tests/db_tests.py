#!/usr/bin/env python3
"""
db_tests.py (CLI)
=====================================

Purpose:
    Database tests for the FEL example app: log in as each fictional test account and check that the
    database itself enforces access (roles, VPD office isolation, no direct DML) and the business rules
    (ownership, state changes, four-eyes, validation, optimistic locking, atomic saves, auditing).
    Uses the working-with-oracle-database-objects session module; passwords come from .env.

Layer: Example app tests (examples/fel)

Usage Examples:
    python3 examples/fel/tests/db_tests.py            # after examples/fel/install.sh
    python3 examples/fel/tests/db_tests.py -k vpd     # only tests whose name contains "vpd"

Key Input Dependencies:
    - .env: DB_USER/DB_PASSWORD (administrator), FEL_TEST_PASSWORD, FEL_BUILD_PASSWORD
    - podman with the oracle23ai-lite container; the FEL schema installed

Output / exit codes:
    One PASS/FAIL line per test and a summary. 0 = all passed, 1 = a test failed.
    The happy-path test commits new requests; rerun install.sh to reset the data.
"""

import argparse
import re
import sys
from pathlib import Path
from typing import Callable, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "plugins/oracle-forms/.apm/skills/working-with-oracle-database-objects/scripts"))
from oracle_session import Target, exec_sqlplus, load_settings  # noqa: E402

SETTINGS = load_settings()
CONTAINER, CONNECT = "oracle23ai-lite", f"localhost/{SETTINGS.get('DB_SERVICE') or 'FREEPDB1'}"
HEAD = "SET HEADING OFF FEEDBACK OFF PAGESIZE 0 LINESIZE 200 SERVEROUTPUT ON\nWHENEVER SQLERROR CONTINUE\n"


def target(user: str) -> Target:
    """Session for a test account (or 'ADMIN' for DB_USER)."""
    if user == "ADMIN":
        return Target(CONTAINER, "exec sqlplus -s -L /nolog\n", CONNECT, SETTINGS["DB_USER"], SETTINGS["DB_PASSWORD"])
    pwd = SETTINGS["FEL_BUILD_PASSWORD" if user == "FEL_BUILD" else "FEL_TEST_PASSWORD"]
    return Target(CONTAINER, "exec sqlplus -s -L /nolog\n", CONNECT, user, pwd)


def run(user: str, sql: str) -> str:
    """Run SQL as user; return the output (secrets removed)."""
    _code, out = exec_sqlplus(target(user), HEAD + sql)
    return out


def scalar(user: str, query: str) -> str:
    """First line of a single-value query."""
    out = run(user, query.rstrip(";") + ";")
    return out.strip().splitlines()[0].strip() if out.strip() else ""


def expect_error(user: str, plsql: str, code: str) -> Tuple[bool, str]:
    """True when running plsql as user raises one of the error codes (e.g. 'ORA-20002' or 'ORA-01031|ORA-41900')."""
    out = run(user, plsql)
    found = re.findall(r"(ORA-\d{5}|PLS-\d{5})", out)
    return any(c in found for c in code.split("|")), f"expected {code}, got {found or 'no error'}"


# Missing object privilege on DML: ORA-01031 before 23ai; 23ai names it (ORA-41900: missing UPDATE privilege on ...).
NO_PRIV = "ORA-01031|ORA-41900"


TESTS: List[Tuple[str, Callable[[], Tuple[bool, str]]]] = []


def test(name: str):
    def deco(fn):
        TESTS.append((name, fn))
        return fn
    return deco


@test("owner_cannot_log_in")
def _():
    _code, out = exec_sqlplus(Target(CONTAINER, "exec sqlplus -s -L /nolog\n", CONNECT, "FEL_OWNER", "x"), "SELECT 1 FROM dual;")
    return "ORA-01017" in out, "expected ORA-01017 for the NO AUTHENTICATION owner"


@test("vpd_office_isolation_requests")
def _():
    counts = {u: scalar(u, "SELECT COUNT(*) FROM fel_owner.fel_request_summary_v WHERE request_id < 1000")
              for u in ("FEL_CLERK_A", "FEL_REVIEW_A", "FEL_CLERK_C", "FEL_BUILD")}
    ok = counts == {"FEL_CLERK_A": "4", "FEL_REVIEW_A": "4", "FEL_CLERK_C": "4", "FEL_BUILD": "0"}
    return ok, f"seeded rows seen: {counts} (want 4/4/4/0)"


@test("vpd_office_isolation_lines")
def _():
    a = scalar("FEL_CLERK_A", "SELECT COUNT(*) FROM fel_owner.fel_request_line WHERE request_line_id <= 10")
    c = scalar("FEL_CLERK_C", "SELECT COUNT(*) FROM fel_owner.fel_request_line WHERE request_line_id <= 10")
    return (a, c) == ("6", "4"), f"lines seen Alder={a} Cedar={c} (want 6, 4)"


@test("vpd_hides_other_office_by_id")
def _():
    n = scalar("FEL_CLERK_C", "SELECT COUNT(*) FROM fel_owner.fel_request WHERE request_id = 101")
    return n == "0", f"Cedar clerk sees Alder request 101: {n} rows (want 0)"


@test("no_direct_insert")
def _():
    return expect_error("FEL_CLERK_A", "INSERT INTO fel_owner.fel_request_line (request_line_id, request_id, equipment_id, quantity) VALUES (99, 101, 3, 1);", NO_PRIV)


@test("no_direct_update")
def _():
    return expect_error("FEL_SUP_A", "UPDATE fel_owner.fel_request SET status = 'APPROVED' WHERE request_id = 102;", NO_PRIV)


@test("no_direct_delete")
def _():
    return expect_error("FEL_CLERK_A", "DELETE FROM fel_owner.fel_request_line WHERE request_id = 101;", NO_PRIV)


@test("reviewer_cannot_call_api")
def _():
    return expect_error("FEL_REVIEW_A", "EXEC fel_owner.fel_api.submit_request(101, 1)", "PLS-00201")


@test("clerk_cannot_change_another_clerks_draft")
def _():
    return expect_error("FEL_CLERK_B", "EXEC fel_owner.fel_api.save_draft(101, 1, 'x', TRUNC(SYSDATE)+7, TRUNC(SYSDATE)+8)", "ORA-20002")


@test("supervisor_cannot_decide_other_office")
def _():
    return expect_error("FEL_SUP_A", "EXEC fel_owner.fel_api.decide_request(202, 1, 'APPROVED', NULL)", "ORA-20003")


@test("clerk_cannot_decide")
def _():
    return expect_error("FEL_CLERK_B", "EXEC fel_owner.fel_api.decide_request(102, 1, 'APPROVED', NULL)", "ORA-20002")


@test("reject_needs_reason")
def _():
    return expect_error("FEL_SUP_A", "EXEC fel_owner.fel_api.decide_request(102, 1, 'REJECTED', '  ')", "ORA-20010")


@test("stale_version_rejected")
def _():
    return expect_error("FEL_CLERK_A", "EXEC fel_owner.fel_api.save_draft(101, 99, 'x', TRUNC(SYSDATE)+7, TRUNC(SYSDATE)+8)", "ORA-20005")


@test("reversed_dates_rejected")
def _():
    return expect_error("FEL_CLERK_A", "VAR n NUMBER\nEXEC :n := fel_owner.fel_api.create_request('x', TRUNC(SYSDATE)+5, TRUNC(SYSDATE)+2)", "ORA-20006")


@test("loan_over_14_days_rejected")
def _():
    return expect_error("FEL_CLERK_A", "VAR n NUMBER\nEXEC :n := fel_owner.fel_api.create_request('x', TRUNC(SYSDATE)+1, TRUNC(SYSDATE)+15)", "ORA-20006")


@test("inactive_equipment_rejected")
def _():
    return expect_error("FEL_CLERK_A", "EXEC fel_owner.fel_api.put_line(101, 6, 1)", "ORA-20007")


@test("quantity_over_limit_rejected")
def _():
    return expect_error("FEL_CLERK_A", "EXEC fel_owner.fel_api.put_line(101, 2, 5)", "ORA-20007")


@test("submit_without_lines_rejected")
def _():
    sql = ("DECLARE n NUMBER; BEGIN n := fel_owner.fel_api.create_request('Empty request', TRUNC(SYSDATE)+2, TRUNC(SYSDATE)+3);"
           " fel_owner.fel_api.submit_request(n, 1); END;\n/\nROLLBACK;")
    return expect_error("FEL_CLERK_A", sql, "ORA-20008")


@test("failed_save_is_atomic")
def _():
    sql = ("BEGIN DECLARE n NUMBER; BEGIN n := fel_owner.fel_api.create_request('Atomic test', TRUNC(SYSDATE)+2, TRUNC(SYSDATE)+3);"
           " fel_owner.fel_api.put_line(n, 1, 1); fel_owner.fel_api.put_line(n, 2, 99); END; END;\n/\n"
           "COMMIT;\nSELECT 'LEFT=' || COUNT(*) FROM fel_owner.fel_request WHERE purpose = 'Atomic test';")
    out = run("FEL_CLERK_A", sql)
    return "ORA-20007" in out and "LEFT=0" in out, "want ORA-20007 and no partial request left (LEFT=0)"


@test("four_eyes_enforced_by_constraint")
def _():
    # The API refuses self-approval (-20009); the table constraint is the last line if code is bypassed.
    out = run("ADMIN", "SELECT search_condition_vc FROM dba_constraints WHERE owner = 'FEL_OWNER' "
                       "AND constraint_name = 'FEL_REQUEST_FOUR_EYES_CK';")
    return "decided_by <> created_by" in out, "FEL_REQUEST_FOUR_EYES_CK present"


@test("happy_path_create_submit_approve")
def _():
    out = run("FEL_CLERK_A", "VAR n NUMBER\nBEGIN :n := fel_owner.fel_api.create_request('Test: river gauge check', "
                             "TRUNC(SYSDATE)+2, TRUNC(SYSDATE)+4); fel_owner.fel_api.put_line(:n, 3, 2); "
                             "fel_owner.fel_api.submit_request(:n, 1); END;\n/\nCOMMIT;\nPRINT n")
    ids = re.findall(r"^\s*(\d{4,})\s*$", out, re.M)
    if not ids:
        return False, f"create/submit failed: {out[-300:]}"
    rid = ids[-1]
    ver = scalar("FEL_SUP_A", f"SELECT version_no FROM fel_owner.fel_request WHERE request_id = {rid}")
    out2 = run("FEL_SUP_A", f"EXEC fel_owner.fel_api.decide_request({rid}, {ver}, 'APPROVED', NULL)\nCOMMIT;")
    status = scalar("FEL_REVIEW_A", f"SELECT status || ':' || decided_by FROM fel_owner.fel_request WHERE request_id = {rid}")
    return status == "APPROVED:FEL_SUP_A", f"request {rid}: {status or out2[-200:]}"


@test("self_approval_refused")
def _():
    # Clerk A submits a request; an administrator briefly maps Clerk A as a supervisor (as if promoted);
    # Clerk A must still not be able to approve their own request (ORA-20009). The mapping is always restored.
    out = run("FEL_CLERK_A", "VAR n NUMBER\nBEGIN :n := fel_owner.fel_api.create_request('Test: four-eyes check', "
                             "TRUNC(SYSDATE)+2, TRUNC(SYSDATE)+3); fel_owner.fel_api.put_line(:n, 1, 1); "
                             "fel_owner.fel_api.submit_request(:n, 1); END;\n/\nCOMMIT;\nPRINT n")
    ids = re.findall(r"^\s*(\d{4,})\s*$", out, re.M)
    if not ids:
        return False, f"setup failed: {out[-300:]}"
    rid = ids[-1]
    try:
        run("ADMIN", "UPDATE fel_owner.fel_user_access SET access_level = 'SUPERVISOR' WHERE db_username = 'FEL_CLERK_A';\nCOMMIT;")
        return expect_error("FEL_CLERK_A", f"EXEC fel_owner.fel_api.decide_request({rid}, 2, 'APPROVED', NULL)", "ORA-20009")
    finally:
        run("ADMIN", "UPDATE fel_owner.fel_user_access SET access_level = 'CLERK' WHERE db_username = 'FEL_CLERK_A';\nCOMMIT;")


@test("decided_request_cannot_be_decided_again")
def _():
    return expect_error("FEL_SUP_A", "EXEC fel_owner.fel_api.decide_request(103, 1, 'APPROVED', NULL)", "ORA-20004")


@test("audit_records_api_calls")
def _():
    n = scalar("ADMIN", "SELECT COUNT(*) FROM unified_audit_trail WHERE dbusername = 'FEL_CLERK_A' "
                        "AND object_name = 'FEL_API' AND event_timestamp > SYSTIMESTAMP - INTERVAL '1' DAY")
    return n.isdigit() and int(n) > 0, f"audit rows for FEL_CLERK_A on FEL_API: {n}"


@test("no_invalid_objects")
def _():
    n = scalar("ADMIN", "SELECT COUNT(*) FROM dba_objects WHERE owner = 'FEL_OWNER' AND status <> 'VALID'")
    return n == "0", f"invalid objects: {n}"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="FEL database tests")
    ap.add_argument("-k", help="only tests whose name contains this")
    args = ap.parse_args(argv)
    failed = 0
    for name, fn in TESTS:
        if args.k and args.k not in name:
            continue
        try:
            ok, detail = fn()
        except Exception as exc:  # report and continue
            ok, detail = False, f"{type(exc).__name__}: {exc}"
        failed += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {name}" + ("" if ok else f"  -- {detail}"))
    total = sum(1 for n, _ in TESTS if not args.k or args.k in n)
    print(f"\n{total - failed}/{total} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
