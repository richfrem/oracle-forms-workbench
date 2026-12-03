#!/usr/bin/env python3
"""
inspect_db_objects.py (CLI)
=====================================

Purpose:
    Read-only look into an Oracle schema through SQL*Plus in the testbed containers: list objects,
    describe a table or view (columns, constraints, indexes, triggers), print PL/SQL source or DDL,
    explain how the logged-in account can (or cannot) reach an object (owner, direct grant, role,
    PUBLIC, synonym), list the account's privileges and roles, list invalid objects with their
    compile errors, and show dependencies. Runs SELECTs only. The password comes from .env and is
    sent on stdin inside a CONNECT command, never on a command line; output is redacted.

Layer: Tooling / Skill Script (working-with-oracle-database-objects)

Usage Examples:
    S=plugins/oracle-forms/.apm/skills/working-with-oracle-database-objects/scripts
    python3 $S/inspect_db_objects.py objects                          # everything DB_USER owns
    python3 $S/inspect_db_objects.py objects --type PACKAGE --owner SYS --like DBMS_OUT%
    python3 $S/inspect_db_objects.py describe EMPLOYEES
    python3 $S/inspect_db_objects.py source LOG_ACCOUNT_AUDIT
    python3 $S/inspect_db_objects.py ddl EMPLOYEES
    python3 $S/inspect_db_objects.py access EMPLOYEES --owner HR       # why can (can't) I see HR.EMPLOYEES?
    python3 $S/inspect_db_objects.py privs                            # my system privileges, roles, object grants
    python3 $S/inspect_db_objects.py invalid
    python3 $S/inspect_db_objects.py deps EMPLOYEES
    python3 $S/inspect_db_objects.py --as system objects --owner FORMS_USER
    python3 $S/inspect_db_objects.py --alias DEVDB --user APP_RO privs  # an outside DB via the Forms container (prompts)

Connection options:
    (default)         Database container oracle23ai-lite, localhost/FREEPDB1, DB_USER/DB_PASSWORD from .env
    --as system       SYSTEM with ORACLE_PWD from .env (local database only)
    --alias A         Through the Forms container and its domain tnsnames.ora alias A
    --user U          Log in as U; the password is prompted (getpass) unless U is DB_USER
    --db-container, --forms-container   Container names (defaults: oracle23ai-lite; OFW_FORMS_CONTAINER or forms-server-14c)

Key Input Dependencies:
    - .env at the repository root: DB_USER, DB_PASSWORD, ORACLE_PWD, DB_SERVICE, OFW_FORMS_CONTAINER
    - podman with the database container (default) or the Forms container (--alias) running
    - scripts/oracle_session.py (same folder)

Output / exit codes:
    Aligned tables (or raw text for source/ddl). 0 = query ran, 1 = login or SQL error, 2 = usage error.

Key Functions:
    - run_sql(target: Target, sql: str, raw: bool) -> Tuple[int, str]   (login plumbing: oracle_session.py)
    - print_table(title: str, csv_text: str) -> None
    - cmd_objects / cmd_describe / cmd_source / cmd_ddl / cmd_access / cmd_privs / cmd_invalid / cmd_deps
    - main(argv: Optional[List[str]]) -> int
"""

import argparse
import csv
import io
import re
import sys
from pathlib import Path
from typing import List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from oracle_session import (Target, add_connection_args, build_target, exec_sqlplus, ident,  # noqa: E402
                            load_settings)

SECTION = "=====OFW_SECTION====="


def run_sql(target: Target, sql: str, raw: bool = False) -> Tuple[int, str]:
    """Run SELECTs with display settings for tables (CSV) or raw text; non-zero on any ORA-/SP2- error."""
    settings = ("SET FEEDBACK OFF VERIFY OFF ECHO OFF TAB OFF LINESIZE 32767 TRIMSPOOL ON TRIMOUT ON\n"
                "SET LONG 2000000 LONGCHUNKSIZE 2000000 PAGESIZE 50000\n")
    settings += "SET HEADING OFF PAGESIZE 0\n" if raw else "SET MARKUP CSV ON QUOTE ON\n"
    code, out = exec_sqlplus(target, settings + sql, timeout=120)
    failed = code != 0 or re.search(r"^(ORA-|SP2-|ERROR:)", out, re.MULTILINE)
    return (1 if failed else 0), out


def print_table(title: str, csv_text: str) -> None:
    """Print one CSV result set as an aligned table under a title."""
    rows = [r for r in csv.reader(io.StringIO(csv_text.strip())) if r]
    print(f"\n## {title}")
    if len(rows) <= 1:
        print("(none)")
        return
    cap = 160 if len(rows[0]) == 1 else 60
    widths = [min(cap, max(len(r[i]) if i < len(r) else 0 for r in rows)) for i in range(len(rows[0]))]
    for n, row in enumerate(rows):
        print("  ".join((row[i] if i < len(row) else "")[:cap].ljust(widths[i]) for i in range(len(widths))).rstrip())
        if n == 0:
            print("  ".join("-" * w for w in widths))


def run_sections(target: Target, sections: List[Tuple[str, str]]) -> int:
    """Run several queries in one login and print each as a table.

    DATA_DEFAULT_VC is new in 23ai; on an older database (ORA-00904) the query is re-run without it.
    """
    sql = "\n".join(f"PROMPT {SECTION}\n{query}" for _, query in sections)
    code, out = run_sql(target, sql)
    if code and "ORA-00904" in out and "DATA_DEFAULT_VC" in out.upper():
        code, out = run_sql(target, sql.replace("data_default_vc data_default", "NULL data_default"))
    if code:
        print(out, file=sys.stderr)
        return 1
    parts = out.split(SECTION)[1:]
    for (title, _), part in zip(sections, parts):
        print_table(title, part)
    return 0


def owner_clause(owner: Optional[str]) -> str:
    """SQL expression for the owner: the given one, else the logged-in user."""
    return f"'{ident(owner, False)}'" if owner else "USER"


def cmd_objects(t: Target, a: argparse.Namespace) -> int:
    """List objects of an owner, optionally filtered by type and name pattern."""
    where = [f"owner = {owner_clause(a.owner)}"]
    if a.type:
        where.append(f"object_type = '{a.type.upper().replace('_', ' ')}'" if re.match(r"^[A-Za-z_ ]+$", a.type)
                     else "1=0")
    if a.like:
        where.append(f"object_name LIKE '{ident(a.like, True)}'")
    q = ("SELECT object_type, object_name, status, TO_CHAR(last_ddl_time,'YYYY-MM-DD HH24:MI') last_ddl "
         f"FROM all_objects WHERE {' AND '.join(where)} AND object_name NOT LIKE 'BIN$%' "
         "ORDER BY object_type, object_name;")
    return run_sections(t, [("Objects", q)])


def cmd_describe(t: Target, a: argparse.Namespace) -> int:
    """Columns, constraints, indexes and triggers of a table or view."""
    o, n = owner_clause(a.owner), ident(a.name, False)
    return run_sections(t, [
        ("Object", f"SELECT owner, object_name, object_type, status FROM all_objects WHERE owner = {o} "
                   f"AND object_name = '{n}' AND object_type IN ('TABLE','VIEW','MATERIALIZED VIEW');"),
        ("Columns", "SELECT column_id id, column_name, data_type || CASE WHEN data_type IN ('VARCHAR2','CHAR','NVARCHAR2',"
                    "'RAW') THEN '(' || char_length || DECODE(char_used,'C',' CHAR','') || ')' WHEN data_type = 'NUMBER' "
                    "AND data_precision IS NOT NULL THEN '(' || data_precision || ',' || data_scale || ')' END type, "
                    "nullable, identity_column ident, data_default_vc data_default FROM all_tab_cols "
                    f"WHERE owner = {o} AND table_name = '{n}' AND hidden_column = 'NO' ORDER BY column_id;"),
        ("Constraints", "SELECT c.constraint_name, c.constraint_type t, LISTAGG(cc.column_name, ',') WITHIN GROUP "
                        "(ORDER BY cc.position) columns, c.r_owner || NVL2(c.r_constraint_name,'.','') || "
                        "c.r_constraint_name refs, c.delete_rule, c.status, c.search_condition_vc condition "
                        "FROM all_constraints c LEFT JOIN all_cons_columns cc ON cc.owner = c.owner AND "
                        f"cc.constraint_name = c.constraint_name WHERE c.owner = {o} AND c.table_name = '{n}' "
                        "GROUP BY c.constraint_name, c.constraint_type, c.r_owner, c.r_constraint_name, c.delete_rule, "
                        "c.status, c.search_condition_vc ORDER BY c.constraint_type, c.constraint_name;"),
        ("Indexes", "SELECT i.index_name, i.index_type, i.uniqueness, LISTAGG(ic.column_name, ',') WITHIN GROUP "
                    "(ORDER BY ic.column_position) columns, i.status FROM all_indexes i JOIN all_ind_columns ic ON "
                    "ic.index_owner = i.owner AND ic.index_name = i.index_name "
                    f"WHERE i.table_owner = {o} AND i.table_name = '{n}' "
                    "GROUP BY i.index_name, i.index_type, i.uniqueness, i.status ORDER BY i.index_name;"),
        ("Triggers", "SELECT trigger_name, trigger_type, triggering_event, status FROM all_triggers "
                     f"WHERE table_owner = {o} AND table_name = '{n}' ORDER BY trigger_name;"),
    ])


def cmd_source(t: Target, a: argparse.Namespace) -> int:
    """PL/SQL source (procedure, function, package, package body, trigger, type) or a view's query."""
    o, n = owner_clause(a.owner), ident(a.name, False)
    sql = (f"SELECT text FROM all_source WHERE owner = {o} AND name = '{n}' ORDER BY "
           "DECODE(type,'PACKAGE',1,'TYPE',1,2), type, line;\n"
           f"SELECT 'CREATE OR REPLACE VIEW ' || owner || '.' || view_name || ' AS' FROM all_views WHERE owner = {o} AND view_name = '{n}';\n"
           f"SELECT text FROM all_views WHERE owner = {o} AND view_name = '{n}';")
    code, out = run_sql(t, sql, raw=True)
    print(out if out.strip() else f"No source visible for {n} (not PL/SQL or a view, or no privilege: try `access`)")
    return code


def cmd_ddl(t: Target, a: argparse.Namespace) -> int:
    """DDL from DBMS_METADATA (works for your own objects; others need SELECT_CATALOG_ROLE)."""
    o, n = owner_clause(a.owner), ident(a.name, False)
    sql = ("BEGIN DBMS_METADATA.SET_TRANSFORM_PARAM(DBMS_METADATA.SESSION_TRANSFORM,'SQLTERMINATOR',TRUE);\n"
           "DBMS_METADATA.SET_TRANSFORM_PARAM(DBMS_METADATA.SESSION_TRANSFORM,'SEGMENT_ATTRIBUTES',FALSE); END;\n/\n"
           f"SELECT DBMS_METADATA.GET_DDL(REPLACE(object_type,' ','_'), object_name, owner) FROM all_objects "
           f"WHERE owner = {o} AND object_name = '{n}' AND object_type NOT IN ('PACKAGE BODY','TYPE BODY','INDEX PARTITION',"
           "'TABLE PARTITION','LOB');")
    code, out = run_sql(t, sql, raw=True)
    print(out)
    return code


def cmd_access(t: Target, a: argparse.Namespace) -> int:
    """Every path by which the logged-in account reaches owner.name: own, direct, role, PUBLIC, synonym."""
    n = ident(a.name, False)
    o = f"'{ident(a.owner, False)}'" if a.owner else ("NVL((SELECT table_owner FROM all_synonyms WHERE synonym_name = "
                                                       f"'{n}' AND owner IN (USER,'PUBLIC') ORDER BY DECODE(owner,'PUBLIC',2,1) "
                                                       "FETCH FIRST 1 ROW ONLY), USER)")
    verdict = (f"SELECT CASE WHEN {o} = USER THEN 'You own it' "
               f"WHEN EXISTS (SELECT 1 FROM all_tab_privs WHERE table_schema = {o} AND table_name = '{n}' "
               "AND grantee IN (USER,'PUBLIC')) THEN 'Granted directly or to PUBLIC: usable in SQL, Forms and stored PL/SQL' "
               f"WHEN EXISTS (SELECT 1 FROM role_tab_privs WHERE owner = {o} AND table_name = '{n}' "
               "AND role IN (SELECT role FROM session_roles)) THEN 'Through a role only: fine for SQL and Forms; not in definer-rights PL/SQL (PLS-00201): grant directly only if your stored code uses it' "
               f"WHEN EXISTS (SELECT 1 FROM all_objects WHERE owner = {o} AND object_name = '{n}') "
               "THEN 'Visible through a system privilege (for example SELECT ANY TABLE)' "
               "ELSE 'Not visible to you: does not exist or no privilege (ORA-00942 / PLS-00201)' END verdict FROM dual;")
    return run_sections(t, [
        ("Verdict", verdict),
        ("Object", f"SELECT owner, object_name, object_type, status FROM all_objects WHERE owner = {o} AND object_name = '{n}';"),
        ("Synonyms naming it", "SELECT owner, synonym_name, table_owner || '.' || table_name target FROM all_synonyms "
                               f"WHERE synonym_name = '{n}' OR (table_name = '{n}' AND table_owner = {o});"),
        ("Direct and PUBLIC grants (count in stored PL/SQL)",
         "SELECT grantee, privilege, grantable, grantor FROM all_tab_privs "
         f"WHERE table_schema = {o} AND table_name = '{n}' AND grantee IN (USER,'PUBLIC') ORDER BY grantee, privilege;"),
        ("Grants through enabled roles (count in SQL and Forms, NOT in definer-rights procedures)",
         "SELECT role, privilege, grantable FROM role_tab_privs "
         f"WHERE owner = {o} AND table_name = '{n}' AND role IN (SELECT role FROM session_roles) ORDER BY role;"),
        ("Who I am", "SELECT USER who, SYS_CONTEXT('USERENV','CURRENT_SCHEMA') current_schema, "
                     "SYS_CONTEXT('USERENV','CON_NAME') container FROM dual;"),
    ])


def cmd_privs(t: Target, a: argparse.Namespace) -> int:
    """System privileges, roles (granted and enabled) and object grants received by the logged-in account."""
    return run_sections(t, [
        ("Who I am", "SELECT USER who, SYS_CONTEXT('USERENV','CON_NAME') container, "
                     "SYS_CONTEXT('USERENV','SERVICE_NAME') service FROM dual;"),
        ("System privileges in effect (direct and through roles)", "SELECT privilege FROM session_privs ORDER BY 1;"),
        ("Roles granted", "SELECT granted_role, admin_option, default_role FROM user_role_privs ORDER BY 1;"),
        ("Roles enabled now", "SELECT role FROM session_roles ORDER BY 1;"),
        ("Object grants received directly", "SELECT owner, table_name object, privilege, grantable FROM user_tab_privs_recd "
                                            "ORDER BY owner, table_name, privilege;"),
        ("Quotas", "SELECT tablespace_name, DECODE(max_bytes,-1,'UNLIMITED',max_bytes) max_bytes, bytes used "
                   "FROM user_ts_quotas;"),
    ])


def cmd_invalid(t: Target, a: argparse.Namespace) -> int:
    """Invalid objects and their compile errors."""
    o = owner_clause(a.owner)
    return run_sections(t, [
        ("Invalid objects", f"SELECT object_type, object_name, TO_CHAR(last_ddl_time,'YYYY-MM-DD HH24:MI') last_ddl "
                            f"FROM all_objects WHERE owner = {o} AND status <> 'VALID' ORDER BY 1, 2;"),
        ("Compile errors", "SELECT type, name, line, position, attribute, text FROM all_errors "
                           f"WHERE owner = {o} ORDER BY name, type, sequence;"),
    ])


def cmd_deps(t: Target, a: argparse.Namespace) -> int:
    """What the object uses and what uses it."""
    o, n = owner_clause(a.owner), ident(a.name, False)
    return run_sections(t, [
        ("It depends on", "SELECT referenced_owner, referenced_name, referenced_type, dependency_type FROM all_dependencies "
                          f"WHERE owner = {o} AND name = '{n}' ORDER BY 1, 2;"),
        ("Depends on it", "SELECT owner, name, type FROM all_dependencies "
                          f"WHERE referenced_owner = {o} AND referenced_name = '{n}' ORDER BY 1, 2;"),
    ])


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    """Command-line options."""
    ap = argparse.ArgumentParser(description="Read-only Oracle schema inspection through the testbed containers.")
    add_connection_args(ap)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("objects", help="list objects")
    p.add_argument("--owner"), p.add_argument("--type"), p.add_argument("--like")
    for name in ("describe", "source", "ddl", "access", "deps"):
        s = sub.add_parser(name)
        s.add_argument("name")
        s.add_argument("--owner")
    sub.add_parser("privs", help="my privileges and roles")
    sub.add_parser("invalid", help="invalid objects and compile errors").add_argument("--owner")
    return ap.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    """Dispatch the subcommand."""
    args = parse_args(argv)
    handlers = {"objects": cmd_objects, "describe": cmd_describe, "source": cmd_source, "ddl": cmd_ddl,
                "access": cmd_access, "privs": cmd_privs, "invalid": cmd_invalid, "deps": cmd_deps}
    try:
        target = build_target(args, load_settings())
        return handlers[args.cmd](target, args)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
