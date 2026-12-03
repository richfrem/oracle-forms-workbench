#!/usr/bin/env python3
"""
manage_tns.py (CLI)
=====================================

Purpose:
    Create, change and query tnsnames.ora files from the templates in ../assets/. Subcommands list and
    show aliases, add (or replace) one alias, remove one, or init a new tnsnames.ora / sqlnet.ora.
    Changes are a preview (a diff) by default; --apply writes them, after copying the old file to
    <file>.bak-<timestamp>. A numeric IP host is refused unless --allow-ip (container IPs go stale).

Layer: Tooling / Skill Script (connecting-to-oracle-databases)

Usage Examples:
    S=plugins/oracle-forms/.apm/skills/connecting-to-oracle-databases/scripts
    python3 $S/manage_tns.py list                                          # the Forms domain file
    python3 $S/manage_tns.py show FREEPDB1
    python3 $S/manage_tns.py add DEVDB --host dbhost.example --service devdb.example      # preview
    python3 $S/manage_tns.py add DEVDB --host dbhost.example --service devdb.example --apply
    python3 $S/manage_tns.py add OLDDB --template sid --host dbhost.example --sid ORCL --apply
    python3 $S/manage_tns.py add FREEPDB1 --host oracle-db-23ai --service FREEPDB1 --replace --apply
    python3 $S/manage_tns.py remove DEVDB --apply
    python3 $S/manage_tns.py init --dir /path/to/new/tns_admin --apply   # tnsnames.ora + sqlnet.ora

Subcommands and options:
    list | show ALIAS | add ALIAS | remove ALIAS | init
    --file PATH       tnsnames.ora (default: <OFW_ORACLE_HOME>/user_projects/domains/base_domain/config/
                      fmwconfig/tnsnames.ora). init uses --dir instead.
    add: --template service|sid|failover (default service), --host, --host2 (failover), --port (1521),
         --service or --sid, --replace (alias exists), --allow-ip
    --apply           Write the change (default: print a diff only)

Key Input Dependencies:
    - .env (optional): OFW_ORACLE_HOME
    - ../assets/tnsnames-{service,sid,failover}.entry, tnsnames.ora.template, sqlnet.ora.template
    - scripts/tnsnames_lib.py (same folder)

Output / exit codes:
    0 = done (or preview printed), 1 = refused (alias exists, IP host, alias missing), 2 = usage/file error.

Key Functions:
    - entry_text(args: argparse.Namespace) -> str
    - write_with_backup(path: Path, new_text: str, apply: bool) -> int
    - cmd_list(path: Path) -> int
    - cmd_show(path: Path, alias: str) -> int
    - cmd_add(path: Path, args: argparse.Namespace) -> int
    - cmd_remove(path: Path, alias: str, apply: bool) -> int
    - cmd_init(folder: Path, apply: bool) -> int
    - parse_args(argv: Optional[List[str]]) -> argparse.Namespace
    - main(argv: Optional[List[str]]) -> int
"""

import argparse
import difflib
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tnsnames_lib import (ASSETS, default_tnsnames_path, is_ip_address, load_settings,  # noqa: E402
                          parse_tnsnames, remove_entry, render_entry)

ALIAS_OK = re.compile(r"^[A-Za-z][A-Za-z0-9_.\-]*$")


# Render the chosen template for add; comment lines at the top of the template are dropped.
def entry_text(args: argparse.Namespace) -> str:
    """Return the alias block for args, or raise ValueError naming the missing option."""
    template = (ASSETS / f"tnsnames-{args.template}.entry").read_text(encoding="utf-8")
    template = "\n".join(ln for ln in template.splitlines() if not ln.startswith("#"))
    need = {"service": ["host", "service"], "sid": ["host", "sid"], "failover": ["host", "host2", "service"]}
    missing = [f"--{n}" for n in need[args.template] if not getattr(args, n)]
    if missing:
        raise ValueError(f"template {args.template} needs {' '.join(missing)}")
    values = {"ALIAS": args.alias.upper(), "HOST": args.host or "", "HOST2": args.host2 or "",
              "PORT": str(args.port), "SERVICE": args.service or "", "SID": args.sid or ""}
    return render_entry(template, values)


# Show a diff; with apply, back up the old file and write the new one.
def write_with_backup(path: Path, new_text: str, apply: bool) -> int:
    """Print the unified diff, then write when apply is set. Returns 0."""
    old_text = path.read_text(encoding="utf-8") if path.is_file() else ""
    diff = difflib.unified_diff(old_text.splitlines(True), new_text.splitlines(True), str(path), str(path) + " (new)")
    sys.stdout.writelines(diff)
    if not apply:
        print("\nPreview only. Add --apply to write it.")
        return 0
    if path.is_file():
        backup = path.with_name(f"{path.name}.bak-{datetime.now():%Y%m%d%H%M%S}")
        shutil.copy2(path, backup)
        print(f"\nBackup: {backup}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(new_text, encoding="utf-8")
    print(f"Written: {path}")
    return 0


def cmd_list(path: Path) -> int:
    """Print one line per alias: name, line, hosts, ports, service or SID."""
    entries, problems = parse_tnsnames(path.read_text(encoding="utf-8", errors="replace"))
    print(f"{'ALIAS':<20} {'LINE':>4}  {'HOST:PORT':<32} TARGET")
    for e in entries:
        addr = ", ".join(f"{h}:{p}" for h, p in zip(e.hosts, e.ports)) or "-"
        target = f"service {e.service_name}" if e.service_name else (f"SID {e.sid}" if e.sid else "-")
        print(f"{e.alias:<20} {e.line:>4}  {addr:<32} {target}")
    for p in problems:
        print(f"PROBLEM: {p}")
    return 0


def cmd_show(path: Path, alias: str) -> int:
    """Print the full text of one alias."""
    text = path.read_text(encoding="utf-8", errors="replace")
    entries, _ = parse_tnsnames(text)
    for e in entries:
        if e.alias.upper() == alias.upper():
            print(text[e.start:e.end])
            return 0
    print(f"{alias} is not defined in {path}", file=sys.stderr)
    return 1


def cmd_add(path: Path, args: argparse.Namespace) -> int:
    """Add (or with --replace, replace) one alias."""
    if not ALIAS_OK.match(args.alias):
        print(f"Not a valid alias name: {args.alias}", file=sys.stderr)
        return 2
    hosts = [h for h in (args.host, args.host2) if h]
    if any(is_ip_address(h) for h in hosts) and not args.allow_ip:
        print("Refused: HOST is an IP address. Use a host name (container IPs change on restart) "
              "or pass --allow-ip for a fixed server address.", file=sys.stderr)
        return 1
    try:
        block = entry_text(args)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    exists = any(e.alias.upper() == args.alias.upper() for e in parse_tnsnames(text)[0])
    if exists and not args.replace:
        print(f"{args.alias.upper()} already exists in {path}; pass --replace to change it.", file=sys.stderr)
        return 1
    if exists:
        entry = next(e for e in parse_tnsnames(text)[0] if e.alias.upper() == args.alias.upper())
        text = text[:entry.start] + block + text[entry.end:].lstrip("\n").join(["\n", ""])
    else:
        text = text.rstrip("\n") + ("\n\n" if text.strip() else "") + block
    return write_with_backup(path, text, args.apply)


def cmd_remove(path: Path, alias: str, apply: bool) -> int:
    """Remove one alias."""
    text = path.read_text(encoding="utf-8")
    new_text = remove_entry(text, alias)
    if new_text == text:
        print(f"{alias} is not defined in {path}", file=sys.stderr)
        return 1
    return write_with_backup(path, new_text, apply)


def cmd_init(folder: Path, apply: bool) -> int:
    """Create tnsnames.ora and sqlnet.ora in a new TNS_ADMIN folder; existing files are left alone."""
    for name in ("tnsnames.ora", "sqlnet.ora"):
        target = folder / name
        if target.exists():
            print(f"Exists, left alone: {target}")
            continue
        write_with_backup(target, (ASSETS / f"{name}.template").read_text(encoding="utf-8"), apply)
    return 0


# Command-line options.
def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    """Parse arguments."""
    ap = argparse.ArgumentParser(description="Create, change and query tnsnames.ora files from templates.")
    ap.add_argument("--file", help="tnsnames.ora (default: the Forms domain file)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="list aliases")
    sub.add_parser("show", help="print one alias").add_argument("alias")
    add = sub.add_parser("add", help="add or replace one alias")
    add.add_argument("alias")
    add.add_argument("--template", choices=["service", "sid", "failover"], default="service")
    add.add_argument("--host")
    add.add_argument("--host2")
    add.add_argument("--port", type=int, default=1521)
    add.add_argument("--service")
    add.add_argument("--sid")
    add.add_argument("--replace", action="store_true")
    add.add_argument("--allow-ip", action="store_true")
    add.add_argument("--apply", action="store_true")
    rm = sub.add_parser("remove", help="remove one alias")
    rm.add_argument("alias")
    rm.add_argument("--apply", action="store_true")
    init = sub.add_parser("init", help="create tnsnames.ora and sqlnet.ora in a folder")
    init.add_argument("--dir", required=True)
    init.add_argument("--apply", action="store_true")
    return ap.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    """Dispatch the subcommand."""
    args = parse_args(argv)
    if args.cmd == "init":
        return cmd_init(Path(args.dir).expanduser(), args.apply)
    path = Path(args.file).expanduser() if args.file else default_tnsnames_path(load_settings())
    if path is None or (args.cmd != "add" and not path.is_file()):
        print(f"tnsnames.ora not found: {path or '(set OFW_ORACLE_HOME or pass --file)'}", file=sys.stderr)
        return 2
    if args.cmd == "list":
        return cmd_list(path)
    if args.cmd == "show":
        return cmd_show(path, args.alias)
    if args.cmd == "add":
        return cmd_add(path, args)
    return cmd_remove(path, args.alias, args.apply)


if __name__ == "__main__":
    sys.exit(main())
