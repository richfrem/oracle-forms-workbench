#!/usr/bin/env python3
"""
run_sql_file.py (CLI)
=====================================

Purpose:
    Run .sql files (DDL, PL/SQL, data loads) from the host through SQL*Plus in the testbed containers.
    The files stay on the host: their text, with nested @file / @@file includes expanded, is sent on stdin,
    so no copy into a container or the repository is needed. Stops at the first error by default
    (WHENEVER SQLERROR EXIT ROLLBACK), keeps a redacted log outside the repository, and never puts a
    password on a command line: --secret NAME prompts for a value and passes it as &NAME.

Layer: Tooling / Skill Script (working-with-oracle-database-objects)

Usage Examples:
    S=plugins/oracle-forms/.apm/skills/working-with-oracle-database-objects/scripts
    python3 $S/run_sql_file.py oracle-reference-stack/sql/ofw_demo_employees.sql          # as DB_USER, local FREEPDB1
    python3 $S/run_sql_file.py ddl/01_tables.sql ddl/02_views.sql data/load.sql            # in order; stops at first error
    python3 $S/run_sql_file.py --dry-run ddl/01_tables.sql                                 # show the expanded script only
    python3 $S/run_sql_file.py --define owner=APP_OWNER --define ts=FORMS_DATA admin/schema.sql --as system
    python3 $S/run_sql_file.py --secret user_pwd admin/create_user.sql --as system          # prompts; used as &user_pwd
    python3 $S/run_sql_file.py --secret-from-env test_pwd=FEL_TEST_PASSWORD install.sql      # value from .env, never shown
    python3 $S/run_sql_file.py --alias DEVDB --user APP_OWNER ddl/01_tables.sql             # outside DB via the Forms container
    python3 $S/run_sql_file.py --continue-on-error cleanup.sql

CLI Arguments:
    files                  .sql files, run in the order given, in one session
    --define NAME=VALUE    SQL*Plus substitution variable (repeatable)
    --secret NAME          Prompt for a value (hidden) and DEFINE it; redacted from output and log (repeatable)
    --secret-from-env NAME=VAR  DEFINE NAME from environment/.env variable VAR (no prompt; for unattended
                           runs such as test accounts); redacted like --secret (repeatable)
    --continue-on-error    WHENEVER SQLERROR CONTINUE (default: exit and roll back at the first error)
    --no-define            SET DEFINE OFF (files containing literal & characters, e.g. generated INSERTs)
    --dry-run              Print the expanded script (no login)
    --log-dir DIR          Default <OFW_WORK_DIR>/logs/sql; refused inside the repository
    Connection: --as system | --alias A | --user U | --db-container | --forms-container (see oracle_session.py)

Key Input Dependencies:
    - .env (DB_USER, DB_PASSWORD, ORACLE_PWD, OFW_WORK_DIR, OFW_FORMS_CONTAINER); scripts/oracle_session.py
    - podman with the database container (default) or the Forms container (--alias)

Output / exit codes:
    The SQL*Plus output (echo on), a summary line and the log path. 0 = no ORA-/SP2-/PLS- error, 1 = errors, 2 = usage.

Key Functions:
    - expand_includes(path: Path, seen: Set[Path]) -> str
    - build_body(args: argparse.Namespace, secrets: Dict[str, str]) -> str
    - log_path(settings: Dict[str, str], explicit: Optional[str], repo: Path) -> Optional[Path]
    - main(argv: Optional[List[str]]) -> int
"""

import argparse
import getpass
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Set

sys.path.insert(0, str(Path(__file__).resolve().parent))
from oracle_session import add_connection_args, build_target, exec_sqlplus, find_repo_root, load_settings  # noqa: E402

INCLUDE = re.compile(r"^\s*(@@?|START\s+)(\S+)\s*$", re.IGNORECASE)
NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,29}$")
ERRORS = re.compile(r"^(ORA-\d+|SP2-\d+|PLS-\d+|Warning: .* with compilation errors)", re.MULTILINE)


def expand_includes(path: Path, seen: Set[Path]) -> str:
    """Return the file's text with @file, @@file and START file lines replaced by those files (recursively)."""
    path = path.resolve()
    if path in seen:
        raise ValueError(f"Include loop at {path}")
    if not path.is_file():
        raise ValueError(f"SQL file not found: {path}")
    seen = seen | {path}
    lines: List[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        match = INCLUDE.match(line)
        if match:
            name = match.group(2)
            target = Path(name if name.lower().endswith(".sql") else name + ".sql")
            target = target if target.is_absolute() else path.parent / target
            lines.append(f"PROMPT -- begin {target.name}")
            lines.append(expand_includes(target, seen))
            lines.append(f"PROMPT -- end {target.name}")
        else:
            lines.append(line)
    return "\n".join(lines)


def build_body(args: argparse.Namespace, secrets: Dict[str, str]) -> str:
    """Session settings, DEFINEs and the expanded files."""
    head = ["SET ECHO ON FEEDBACK ON SERVEROUTPUT ON SIZE UNLIMITED VERIFY OFF LINESIZE 200 PAGESIZE 100 TAB OFF"]
    head.append("WHENEVER SQLERROR CONTINUE" if args.continue_on_error else "WHENEVER SQLERROR EXIT FAILURE ROLLBACK")
    head.append("SET DEFINE OFF" if args.no_define else "SET DEFINE ON")
    for item in args.define:
        name, _, value = item.partition("=")
        if not NAME.match(name):
            raise ValueError(f"Bad --define name: {name!r}")
        head.append(f'DEFINE {name} = "{value}"')
    for name, value in secrets.items():
        head.append("SET ECHO OFF")
        head.append(f'DEFINE {name} = "{value}"')
        head.append("SET ECHO ON")
    parts = [f"PROMPT == {Path(f).name}\n{expand_includes(Path(f), set())}" for f in args.files]
    return "\n".join(head) + "\n" + "\n".join(parts) + "\n"


def log_path(settings: Dict[str, str], explicit: Optional[str], repo: Path) -> Optional[Path]:
    """Log folder outside the repository (OFW_WORK_DIR/logs/sql by default); None when no safe place exists."""
    base = Path(explicit).expanduser() if explicit else (
        Path(settings["OFW_WORK_DIR"]).expanduser() / "logs" / "sql" if settings.get("OFW_WORK_DIR") else None)
    if base is None:
        return None
    if base.resolve().is_relative_to(repo.resolve()):
        raise ValueError(f"Log folder {base} is inside the repository; choose one outside it")
    base.mkdir(parents=True, exist_ok=True)
    return base / f"run-{datetime.now():%Y%m%d-%H%M%S-%f}.log"


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    """Command-line options."""
    ap = argparse.ArgumentParser(description="Run .sql files through SQL*Plus in the testbed containers.")
    ap.add_argument("files", nargs="+")
    ap.add_argument("--define", action="append", default=[], metavar="NAME=VALUE")
    ap.add_argument("--secret", action="append", default=[], metavar="NAME")
    ap.add_argument("--secret-from-env", action="append", default=[], metavar="NAME=VAR")
    ap.add_argument("--continue-on-error", action="store_true")
    ap.add_argument("--no-define", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--log-dir")
    add_connection_args(ap)
    return ap.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    """Expand, run, summarize, log."""
    args = parse_args(argv)
    settings = load_settings()
    try:
        env_secrets = {}
        for item in args.secret_from_env:
            name, _, var = item.partition("=")
            if not NAME.match(name) or not var:
                raise ValueError(f"Bad --secret-from-env {item!r}; expected NAME=VAR")
            value = os.environ.get(var) or settings.get(var)
            if not value:
                raise ValueError(f"--secret-from-env: {var} is not set in the environment or .env")
            env_secrets[name] = value
        if args.dry_run:
            print(build_body(args, {name: "<secret>" for name in [*args.secret, *env_secrets]}))
            return 0
        secrets = dict(env_secrets)
        for name in args.secret:
            if not NAME.match(name):
                raise ValueError(f"Bad --secret name: {name!r}")
            secrets[name] = getpass.getpass(f"Value for &{name}: ")
        body = build_body(args, secrets)
        log = log_path(settings, args.log_dir, find_repo_root())
        target = build_target(args, settings)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2
    code, out = exec_sqlplus(target, body, secrets.values())
    print(out)
    errors = ERRORS.findall(out)
    status = "FAILED" if code or errors else "OK"
    print(f"\n== {status}: {len(args.files)} file(s) as {target.user.upper()}@{target.connect}; "
          f"{len(errors)} error line(s){'; stopped at the first error and rolled back' if code and not args.continue_on_error else ''}")
    if log:
        log.write_text(out + "\n", encoding="utf-8")
        print(f"== Log: {log}")
    return 1 if status == "FAILED" else 0


if __name__ == "__main__":
    sys.exit(main())
