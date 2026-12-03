#!/usr/bin/env python3
"""
selftest_objects.py (CLI)
=====================================

Purpose:
    End-to-end check of this skill against a disposable database (the local testbed FREEPDB1): creates
    temporary OFW_ST_* accounts and roles from assets/templates/schema_owner_and_roles.sql, builds every
    object template as the owner, proves the role-versus-direct-grant rule (a role-only grant works in SQL
    but not in a definer-rights procedure; a direct grant fixes it, and inspect_db_objects.py access says
    which), applies security_hardening.sql (profile, secure application role, VPD, audit policies) and
    checks the VPD filter, then DROPS EVERYTHING it created, even after a failure. Random passwords,
    never printed. Never run it against a shared database.

Layer: Tooling / Skill Script (working-with-oracle-database-objects)

Usage Examples:
    python3 plugins/oracle-forms/.apm/skills/working-with-oracle-database-objects/scripts/selftest_objects.py
    python3 .../selftest_objects.py --admin system        # administrator = SYSTEM/ORACLE_PWD instead of DB_USER
    python3 .../selftest_objects.py --keep                # leave the OFW_ST_* objects for inspection
    python3 .../selftest_objects.py --cleanup-only        # drop leftovers from an interrupted run

Key Input Dependencies:
    - .env: DB_USER/DB_PASSWORD (an account with CREATE USER, CREATE ROLE, CREATE PROFILE, AUDIT_ADMIN,
      EXECUTE on DBMS_RLS, CREATE ANY PROCEDURE; the testbed DB_USER has DBA) or ORACLE_PWD for --admin system
    - Running oracle23ai-lite container; scripts/oracle_session.py; ../assets/templates/*.sql

Output / exit codes:
    One PASS/FAIL line per step, then the cleanup result. 0 = all passed, 1 = a step failed.

Key Functions:
    - fill(template: str, values: Dict[str, str]) -> str
    - run_as(who: str, sql: str) -> Tuple[int, str]
    - steps() -> List[Tuple[str, str, str, Callable[[str], bool]]]
    - verdict_is(expected: str, when: str) -> bool
    - cleanup_sql() -> str
    - main(argv: Optional[List[str]]) -> int
"""

import argparse
import os
import re
import secrets
import subprocess
import sys
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from oracle_session import Target, build_target, exec_sqlplus, load_settings  # noqa: E402

TEMPLATES = Path(__file__).resolve().parent.parent / "assets" / "templates"
OWNER, USER, APP, TABLE, PARENT, VIEW, STAGE = ("OFW_ST_OWNER", "OFW_ST_USER", "OFW_ST", "OFW_ST_ITEM",
                                                "OFW_ST_DEPT", "OFW_ST_ITEM_V", "OFW_ST_STAGE")
VALUES = {"OWNER": OWNER, "USER": USER, "APP": APP, "TABLE": TABLE, "PARENT_TABLE": PARENT, "VIEW": VIEW,
          "STAGE_TABLE": STAGE, "TABLESPACE": "USERS", "SEQUENCE": "OFW_ST_SEQ", "PROCEDURE": "OFW_ST_SET_AMOUNT",
          "FUNCTION": "OFW_ST_NAME_OF", "PACKAGE": "OFW_ST_API", "COLUMN": "NAME", "COLUMN1": "STATUS",
          "COLUMN2": "CODE"}
ERR = re.compile(r"^(ORA-\d+|SP2-\d+|PLS-\d+|Warning: .*compilation errors)", re.MULTILINE)
PW = {"owner": "St" + secrets.token_hex(8) + "_9a", "user": "St" + secrets.token_hex(8) + "_9b"}
TARGETS: Dict[str, Target] = {}


def fill(template: str, values: Dict[str, str]) -> str:
    """Replace <NAME> placeholders; fail if any remain."""
    text = (TEMPLATES / template).read_text(encoding="utf-8")
    for key, val in sorted(values.items(), key=lambda kv: -len(kv[0])):
        text = text.replace(f"<{key}>", val)
    left = re.findall(r"<[A-Z_0-9]+>", text)
    if left:
        raise ValueError(f"{template}: unfilled placeholders {sorted(set(left))}")
    return text


def run_as(who: str, sql: str) -> Tuple[int, str]:
    """Run SQL (stopping at the first error unless the SQL says otherwise) as admin, owner or user."""
    body = "SET FEEDBACK ON SERVEROUTPUT ON VERIFY OFF DEFINE ON\nWHENEVER SQLERROR EXIT FAILURE ROLLBACK\n" + sql
    return exec_sqlplus(TARGETS[who], body, PW.values(), timeout=300)


def no_errors(out: str) -> bool:
    """True when the output holds no ORA-/SP2-/PLS- error or compile warning."""
    return not ERR.search(out)


def steps() -> List[Tuple[str, str, str, Callable[[str], bool]]]:
    """(name, who, sql, check) in order."""
    admin_setup = (f"DEFINE user_pwd = \"{PW['user']}\"\n" + fill("schema_owner_and_roles.sql", VALUES)
                   + f"\nALTER USER {OWNER} IDENTIFIED BY \"{PW['owner']}\";\nGRANT CREATE SESSION TO {OWNER};"
                   f"\nGRANT CREATE PROCEDURE TO {USER};")
    owner_build = "\n".join([
        f"CREATE TABLE {PARENT} ({PARENT}_id NUMBER PRIMARY KEY, name VARCHAR2(100));",
        f"INSERT INTO {PARENT} VALUES (1, 'Parent one');",
        fill("table.sql", VALUES), fill("table.sql", VALUES),             # twice: the guard makes it rerunnable
        fill("view.sql", VALUES), fill("index.sql", VALUES), fill("sequence.sql", VALUES), fill("sequence.sql", VALUES),
        fill("procedure.sql", VALUES), fill("function.sql", VALUES), fill("package.sql", VALUES), fill("trigger.sql", VALUES),
        f"CREATE TABLE {STAGE} (code VARCHAR2(20), name VARCHAR2(100), amount NUMBER(12,2));",
        f"INSERT INTO {STAGE} VALUES ('A100', 'First (staged)', 11);",
        f"INSERT INTO {STAGE} VALUES ('B200', 'Second', 20);",
        fill("data_load.sql", VALUES).replace("SET DEFINE OFF", "SET DEFINE OFF\nWHENEVER SQLERROR EXIT FAILURE ROLLBACK"),
        f"UPDATE {TABLE} SET status = 'I' WHERE code = 'B200';",
        f"VARIABLE r VARCHAR2(200)\nEXEC {VALUES['PROCEDURE']}(1, 5, :r)\nPRINT r",
        f"SELECT {VALUES['FUNCTION']}('A101') nm, {VALUES['PACKAGE']}.active_count cnt FROM dual;",
        "COMMIT;",
        "SELECT object_type || ' ' || object_name || ' ' || status FROM user_objects WHERE status <> 'VALID';",
    ])
    probe = (f"CREATE OR REPLACE PROCEDURE ofw_st_probe IS n NUMBER; BEGIN SELECT COUNT(*) INTO n FROM {OWNER}.{TABLE}; END;\n/")
    return [
        ("Admin: schema_owner_and_roles.sql (owner, roles, user)", "admin", admin_setup, no_errors),
        ("Owner: every object template, data load, calls", "owner", owner_build,
         lambda o: no_errors(o) and "O'Brien" in o),
        ("Admin: grant SELECT to the read role only", "admin", f"GRANT SELECT ON {OWNER}.{TABLE} TO {APP}_read;", no_errors),
        ("User: role-only grant works in SQL", "user", f"SELECT COUNT(*) FROM {OWNER}.{TABLE};", no_errors),
        ("User: role-only grant fails in a definer-rights procedure", "user",
         "WHENEVER SQLERROR CONTINUE\n" + probe + "\nSHOW ERRORS PROCEDURE ofw_st_probe",
         lambda o: "compilation errors" in o and "ORA-00942" in o),
        ("Admin: direct grant", "admin", f"GRANT SELECT ON {OWNER}.{TABLE} TO {USER};", no_errors),
        ("User: the same procedure now compiles", "user", "ALTER PROCEDURE ofw_st_probe COMPILE;\n"
         "SELECT 'STATUS=' || status FROM user_objects WHERE object_name = 'OFW_ST_PROBE';", lambda o: "STATUS=VALID" in o),
        ("Admin: security_hardening.sql (profile, secure app role, VPD, audit)", "admin",
         fill("security_hardening.sql", VALUES), no_errors),
        ("User: VPD hides inactive rows (owner sees 3, user sees 2)", "user",
         f"SELECT 'ROWS=' || COUNT(*) FROM {OWNER}.{TABLE};", lambda o: "ROWS=2" in o),
        ("Owner: owner is exempt from the policy", "owner", f"SELECT 'ROWS=' || COUNT(*) FROM {TABLE};",
         lambda o: "ROWS=3" in o),
        ("User: secure application role is not a default role", "user",
         f"SELECT 'SAR=' || COUNT(*) FROM session_roles WHERE role = '{APP}_EDIT_SAR';", lambda o: "SAR=0" in o),
    ]


def verdict_is(expected: str, when: str) -> bool:
    """Run inspect_db_objects.py access as the test user and check its verdict."""
    res = subprocess.run([sys.executable, str(Path(__file__).with_name("inspect_db_objects.py")), "access",
                          TABLE, "--owner", OWNER], capture_output=True, text=True,
                         env={**os.environ, "DB_USER": USER, "DB_PASSWORD": PW["user"]})
    ok = expected in res.stdout
    print(f"{'PASS' if ok else 'FAIL'}  inspect_db_objects.py access verdict {when}: {expected!r}")
    return ok


def cleanup_sql() -> str:
    """Drop everything the test can create; each statement may fail harmlessly if absent."""
    stmts = [f"NOAUDIT POLICY {APP}_dml_pol", f"NOAUDIT POLICY {APP}_logon_pol", f"DROP AUDIT POLICY {APP}_dml_pol",
             f"DROP AUDIT POLICY {APP}_logon_pol", f"DROP USER {USER} CASCADE", f"DROP USER {OWNER} CASCADE",
             f"DROP ROLE {APP}_read", f"DROP ROLE {APP}_edit", f"DROP ROLE {APP}_edit_sar", f"DROP PROFILE {APP}_users CASCADE"]
    return "WHENEVER SQLERROR CONTINUE\n" + "\n".join(s + ";" for s in stmts) + (
        "\nSELECT 'LEFT=' || (SELECT COUNT(*) FROM all_users WHERE username LIKE 'OFW\\_ST\\_%' ESCAPE '\\') || ',' ||"
        " (SELECT COUNT(*) FROM dba_roles WHERE role LIKE 'OFW\\_ST\\_%' ESCAPE '\\') FROM dual;")


def main(argv: Optional[List[str]] = None) -> int:
    """Run the steps, then clean up."""
    ap = argparse.ArgumentParser(description="Self-test the skill's templates and the role/grant rules (disposable DB only).")
    ap.add_argument("--admin", choices=["db_user", "system"], default="db_user")
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--cleanup-only", action="store_true")
    args = ap.parse_args(argv)
    settings = load_settings()
    ns = argparse.Namespace(as_role="system" if args.admin == "system" else None, alias=None, user=None,
                            db_container="oracle23ai-lite", forms_container=None)
    TARGETS["admin"] = build_target(ns, settings)
    for who in ("owner", "user"):
        TARGETS[who] = Target(TARGETS["admin"].container, TARGETS["admin"].shell_prefix, TARGETS["admin"].connect,
                              OWNER if who == "owner" else USER, PW[who])
    failed = 0
    if not args.cleanup_only:
        run_as("admin", cleanup_sql())                     # leftovers from an interrupted run
        for n, (name, who, sql, check) in enumerate(steps()):
            code, out = run_as(who, sql)
            expect_error = name.startswith("User: role-only grant fails")
            ok = check(out) if expect_error else (code == 0 and check(out))
            print(f"{'PASS' if ok else 'FAIL'}  {name}")
            if expect_error and not verdict_is("Through a role only", "with a role-only grant"):
                failed += 1
            if not ok:
                failed += 1
                print("      " + "\n      ".join(out.splitlines()[-15:]))
                if n < 2:                                  # setup or build failed: later steps cannot run
                    break
        failed += 0 if verdict_is("Granted directly", "after the direct grant") else 1
    if args.keep and not args.cleanup_only:
        print("Kept OFW_ST_* objects (run with --cleanup-only to drop them)")
    else:
        code, out = run_as("admin", cleanup_sql())
        left = re.search(r"LEFT=(\d+),(\d+)", out)
        clean = bool(left) and left.group(1) == "0" and left.group(2) == "0"
        print(f"{'PASS' if clean else 'FAIL'}  Cleanup: OFW_ST_* users and roles dropped")
        failed += 0 if clean else 1
    print(f"\n{'All passed' if not failed else f'{failed} step(s) failed'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
