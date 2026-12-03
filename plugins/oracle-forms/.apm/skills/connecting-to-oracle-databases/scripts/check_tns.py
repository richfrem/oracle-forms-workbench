#!/usr/bin/env python3
"""
check_tns.py (CLI)
=====================================

Purpose:
    Read-only check of a tnsnames.ora file and, optionally, of each alias from inside the Forms 14c
    container. Lints first (duplicate aliases, unbalanced parentheses, numeric IP hosts that go stale
    when a container restarts, missing HOST/PORT/SERVICE_NAME or SID), then probes: does the host
    name resolve in the container, does the port accept a TCP connection, and (with --login) does
    SQL*Plus log in with DB_USER/DB_PASSWORD. Never changes the file and never prints a password.

Layer: Tooling / Skill Script (connecting-to-oracle-databases)

Usage Examples:
    python3 plugins/oracle-forms/.apm/skills/connecting-to-oracle-databases/scripts/check_tns.py
    python3 .../check_tns.py --probe                       # lint + name lookup + port, in the Forms container
    python3 .../check_tns.py --probe --login --alias FREEPDB1
    python3 .../check_tns.py --file /path/to/tnsnames.ora  # any file; lint only unless --probe
    python3 .../check_tns.py --probe --json

CLI Arguments:
    --file PATH        tnsnames.ora to check (default: <OFW_ORACLE_HOME>/user_projects/domains/base_domain/
                       config/fmwconfig/tnsnames.ora, the file the Forms container reads as TNS_ADMIN)
    --alias NAME       Check only this alias (repeatable)
    --probe            Resolve each HOST and open each PORT from inside the Forms container
    --login            Also log in with sqlplus -L as DB_USER (password sent on stdin, never on the command line)
    --container NAME   Forms container (default: OFW_FORMS_CONTAINER, else forms-server-14c)
    --json             Machine-readable output

Key Input Dependencies:
    - .env (optional): OFW_ORACLE_HOME, OFW_FORMS_CONTAINER, DB_USER, DB_PASSWORD
    - podman and a running Forms container, for --probe and --login only
    - scripts/tnsnames_lib.py (same folder)

Output / exit codes:
    One line per finding (OK, WARN, FAIL). 0 = no FAIL, 1 = at least one FAIL, 2 = file missing or usage error.

Key Functions:
    - lint_entries(entries: List[TnsEntry], problems: List[str]) -> List[Finding]
    - probe_entry(entry: TnsEntry, container: str) -> List[Finding]
    - login_entry(entry: TnsEntry, container: str, user: str, password: str) -> Finding
    - parse_args(argv: Optional[List[str]]) -> argparse.Namespace
    - main(argv: Optional[List[str]]) -> int
"""

import argparse
import json
import shlex
import subprocess
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tnsnames_lib import (TnsEntry, default_tnsnames_path, forms_container, is_ip_address,  # noqa: E402
                          load_settings, parse_tnsnames)

TNS_ADMIN = "/oracle_home_14c/user_projects/domains/base_domain/config/fmwconfig"


@dataclass
class Finding:
    """One result line."""

    status: str
    alias: str
    check: str
    detail: str


# Static checks that need no container.
def lint_entries(entries: List[TnsEntry], problems: List[str]) -> List[Finding]:
    """Return lint findings for parsed entries plus parser problems."""
    findings = [Finding("FAIL", p.split(" ")[0], "syntax", p) for p in problems]
    counts = Counter(e.alias.upper() for e in entries)
    for alias, n in counts.items():
        if n > 1:
            findings.append(Finding("FAIL", alias, "duplicate", f"alias defined {n} times; Oracle uses the first"))
    for e in entries:
        if not e.hosts or not e.ports:
            findings.append(Finding("FAIL", e.alias, "address", f"line {e.line}: no HOST or no PORT"))
        for host in e.hosts:
            if is_ip_address(host):
                findings.append(Finding("WARN", e.alias, "ip-host",
                                        f"HOST is the IP address {host}; container addresses change on restart, "
                                        "use a host name (oracle-db-23ai for the local database)"))
        if not e.service_name and not e.sid:
            findings.append(Finding("FAIL", e.alias, "connect-data", f"line {e.line}: no SERVICE_NAME or SID"))
        if not any(f.alias == e.alias and f.status != "OK" for f in findings):
            target = e.service_name or f"SID {e.sid}"
            findings.append(Finding("OK", e.alias, "lint", f"{','.join(e.hosts)}:{','.join(e.ports)}/{target}"))
    return findings


# Run a shell snippet in the container; returns (exit code, combined output).
def _exec(container: str, script: str, stdin: str = "") -> "tuple[int, str]":
    """podman exec -i <container> /bin/sh -s with script (and optional extra stdin)."""
    try:
        res = subprocess.run(["podman", "exec", "-i", "-u", "oracle", container, "/bin/sh", "-s"],
                             input=script + stdin, text=True, capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 127, str(exc)
    return res.returncode, (res.stdout + res.stderr).strip()


# Name lookup and TCP connect for every address of an alias, from inside the Forms container.
def probe_entry(entry: TnsEntry, container: str) -> List[Finding]:
    """Return one finding per HOST:PORT pair."""
    findings: List[Finding] = []
    for host, port in zip(entry.hosts, entry.ports or ["1521"] * len(entry.hosts)):
        h, p = shlex.quote(host.lower()), shlex.quote(port)
        script = (f"getent hosts {h} >/dev/null || {{ echo NORESOLVE; exit 3; }}\n"
                  f"timeout 5 bash -c 'exec 3<>/dev/tcp/'{h}'/'{p} 2>/dev/null || {{ echo NOPORT; exit 4; }}\n"
                  "echo REACHABLE\n")
        code, out = _exec(container, script)
        if "REACHABLE" in out:
            findings.append(Finding("OK", entry.alias, "reach", f"{host}:{port} resolves and accepts TCP in {container}"))
        elif "NORESOLVE" in out:
            findings.append(Finding("FAIL", entry.alias, "reach",
                                    f"{host} does not resolve in {container} (ORA-12543/12545); "
                                    "is the database on the same Podman network with that alias?"))
        elif "NOPORT" in out:
            findings.append(Finding("FAIL", entry.alias, "reach",
                                    f"{host} resolves but port {port} refuses or times out (ORA-12541/12543)"))
        else:
            findings.append(Finding("FAIL", entry.alias, "reach", f"probe failed (exit {code}): {out[:200]}"))
    return findings


# SQL*Plus login through the alias; the password travels on stdin inside a CONNECT command.
def login_entry(entry: TnsEntry, container: str, user: str, password: str) -> Finding:
    """Return OK when sqlplus connects as user through the alias."""
    script = (f"export ORACLE_HOME=/oracle_home_14c TNS_ADMIN={TNS_ADMIN} LD_LIBRARY_PATH=/oracle_home_14c/lib\n"
              "exec /oracle_home_14c/bin/sqlplus -L -S /nolog\n")
    sql = (f'CONNECT {user}/"{password}"@{entry.alias}\n'
           "SELECT 'LOGIN_OK '||USER FROM dual;\nEXIT\n")
    code, out = _exec(container, script, sql)
    out = out.replace(password, "<redacted>")
    if "LOGIN_OK" in out:
        return Finding("OK", entry.alias, "login", f"sqlplus logged in as {user.upper()}")
    err = next((ln for ln in out.splitlines() if ln.startswith(("ORA-", "SP2-"))), out[:200])
    return Finding("FAIL", entry.alias, "login", err)


# Command-line options.
def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    """Parse arguments."""
    ap = argparse.ArgumentParser(description="Check a tnsnames.ora file and probe its aliases (read-only).")
    ap.add_argument("--file", help="tnsnames.ora to check (default: the Forms domain file)")
    ap.add_argument("--alias", action="append", default=[], help="only this alias (repeatable)")
    ap.add_argument("--probe", action="store_true", help="resolve hosts and open ports in the Forms container")
    ap.add_argument("--login", action="store_true", help="also log in with sqlplus as DB_USER")
    ap.add_argument("--container", help="Forms container name")
    ap.add_argument("--json", action="store_true", help="JSON output")
    return ap.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    """Lint, optionally probe, print findings, return the exit code."""
    args = parse_args(argv)
    settings = load_settings()
    path = Path(args.file).expanduser() if args.file else default_tnsnames_path(settings)
    if path is None or not path.is_file():
        print(f"tnsnames.ora not found: {path or '(set OFW_ORACLE_HOME or pass --file)'}", file=sys.stderr)
        return 2
    entries, problems = parse_tnsnames(path.read_text(encoding="utf-8", errors="replace"))
    if args.alias:
        wanted = {a.upper() for a in args.alias}
        missing = wanted - {e.alias.upper() for e in entries}
        entries = [e for e in entries if e.alias.upper() in wanted]
        problems += [f"{a} not defined in this file (ORA-12154)" for a in sorted(missing)]
    findings = lint_entries(entries, problems)
    container = args.container or forms_container(settings)
    if args.probe or args.login:
        for e in entries:
            findings += probe_entry(e, container)
    if args.login:
        user, password = settings.get("DB_USER", ""), settings.get("DB_PASSWORD", "")
        if not user or not password:
            findings.append(Finding("FAIL", "-", "login", "DB_USER/DB_PASSWORD not set in .env"))
        else:
            findings += [login_entry(e, container, user, password) for e in entries]
    if args.json:
        print(json.dumps({"file": str(path), "findings": [asdict(f) for f in findings]}, indent=2))
    else:
        print(f"File: {path}")
        for f in findings:
            print(f"{f.status:<5} {f.alias:<20} {f.check:<12} {f.detail}")
    return 1 if any(f.status == "FAIL" for f in findings) else 0


if __name__ == "__main__":
    sys.exit(main())
