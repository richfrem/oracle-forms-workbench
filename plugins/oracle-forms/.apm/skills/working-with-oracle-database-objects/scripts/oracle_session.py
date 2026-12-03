#!/usr/bin/env python3
"""
oracle_session.py (library)
=====================================

Purpose:
    Shared login plumbing for inspect_db_objects.py and run_sql_file.py: read .env without executing it,
    choose the container and connect identifier (local database container, or the Forms container with a
    tnsnames.ora alias), and run a SQL*Plus script through `podman exec -i` with the password sent on stdin
    inside a CONNECT command and removed from the output. Standard library only.

Layer: Tooling / Skill Script (working-with-oracle-database-objects)

Key Input Dependencies:
    - .env at the repository root: DB_USER, DB_PASSWORD, ORACLE_PWD, DB_SERVICE, OFW_FORMS_CONTAINER
    - podman; database container (default oracle23ai-lite) or the Forms container for --alias

Key Functions:
    - load_settings() -> Dict[str, str]
    - add_connection_args(ap: argparse.ArgumentParser) -> None
    - build_target(args: argparse.Namespace, settings: Dict[str, str]) -> Target
    - exec_sqlplus(target: Target, body: str, secrets: Iterable[str], timeout: int) -> Tuple[int, str]
    - ident(value: str, like: bool) -> str

Consumed by:
    - scripts/inspect_db_objects.py, scripts/run_sql_file.py, scripts/selftest_objects.py
"""

import argparse
import getpass
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, Tuple

IDENT = re.compile(r"^[A-Za-z][A-Za-z0-9_$#]{0,127}$")
LIKE = re.compile(r"^[A-Za-z0-9_$#%]{1,128}$")
FORMS_TNS = "/oracle_home_14c/user_projects/domains/base_domain/config/fmwconfig"


@dataclass
class Target:
    """Where and as whom to connect."""

    container: str
    shell_prefix: str
    connect: str
    user: str
    password: str


def find_repo_root() -> Path:
    """The folder holding .env: the current directory or one above this script."""
    here = Path(__file__).resolve()
    return next((p for p in [Path.cwd(), *here.parents] if (p / ".env").is_file()), Path.cwd())


def load_settings() -> Dict[str, str]:
    """Read .env (without executing it), then let os.environ override."""
    values: Dict[str, str] = {}
    env = find_repo_root() / ".env"
    if env.is_file():
        for raw in env.read_text(encoding="utf-8", errors="replace").splitlines():
            line = raw.strip()
            if line and not line.startswith("#") and "=" in line:
                key, _, val = line.partition("=")
                val = val.strip()
                if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
                    val = val[1:-1]
                values[key.removeprefix("export ").strip()] = val
    values.update({k: v for k, v in os.environ.items() if k.startswith(("DB_", "ORACLE_PWD", "OFW_"))})
    return values


def add_connection_args(ap: argparse.ArgumentParser) -> None:
    """The shared --as system / --alias / --user / container options."""
    ap.add_argument("--as", dest="as_role", choices=["system"], help="log in as SYSTEM with ORACLE_PWD")
    ap.add_argument("--alias", help="connect through the Forms container with this tnsnames.ora alias")
    ap.add_argument("--user", help="log in as this account (password prompted unless it is DB_USER)")
    ap.add_argument("--password-env", metavar="VAR",
                    help="with --user: take the password from this environment/.env variable instead of prompting")
    ap.add_argument("--db-container", default="oracle23ai-lite")
    ap.add_argument("--forms-container")


def ident(value: str, like: bool = False) -> str:
    """Upper-case an identifier (or LIKE pattern) after checking it cannot inject SQL."""
    if not (LIKE if like else IDENT).match(value):
        raise ValueError(f"Not a plain Oracle identifier: {value!r}")
    return value.upper()


def build_target(args: argparse.Namespace, settings: Dict[str, str]) -> Target:
    """Choose container, connect identifier and credentials from the options."""
    if getattr(args, "as_role", None) == "system":
        user, password = "SYSTEM", settings.get("ORACLE_PWD", "")
    elif args.user and args.user.upper() != settings.get("DB_USER", "").upper():
        var = getattr(args, "password_env", None)
        if var:
            password = os.environ.get(var) or settings.get(var, "")
            if not password:
                raise ValueError(f"--password-env: {var} is not set in the environment or .env")
        else:
            password = getpass.getpass(f"Password for {args.user}: ")
        user = args.user
    else:
        user, password = settings.get("DB_USER", ""), settings.get("DB_PASSWORD", "")
    if not user or not password:
        raise ValueError("No credentials: set DB_USER/DB_PASSWORD (or ORACLE_PWD for --as system) in .env")
    if args.alias:
        container = args.forms_container or settings.get("OFW_FORMS_CONTAINER") or "forms-server-14c"
        prefix = (f"export ORACLE_HOME=/oracle_home_14c LD_LIBRARY_PATH=/oracle_home_14c/lib TNS_ADMIN={FORMS_TNS}\n"
                  "exec /oracle_home_14c/bin/sqlplus -s -L /nolog\n")
        return Target(container, prefix, ident(args.alias), user, password)
    service = settings.get("DB_SERVICE", "FREEPDB1")
    return Target(args.db_container, "exec sqlplus -s -L /nolog\n", f"localhost/{service}", user, password)


def exec_sqlplus(target: Target, body: str, secrets: Iterable[str] = (), timeout: int = 600) -> Tuple[int, str]:
    """Log in (stopping if the login fails), run body, exit. Returns (exit code, output with secrets removed)."""
    script = ("WHENEVER SQLERROR EXIT 1\n"
              f'CONNECT {target.user}/"{target.password}"@{target.connect}\n' + body + "\nEXIT\n")
    try:
        res = subprocess.run(["podman", "exec", "-i", "-u", "oracle", target.container, "/bin/sh", "-s"],
                             input=target.shell_prefix + script, text=True, capture_output=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, str(exc)
    out = res.stdout + res.stderr
    for secret in [target.password, *secrets]:
        if secret:
            out = out.replace(secret, "<redacted>")
    out = "\n".join(ln for ln in out.splitlines() if ln.strip() != "Connected.")
    return res.returncode, out.strip("\n")
