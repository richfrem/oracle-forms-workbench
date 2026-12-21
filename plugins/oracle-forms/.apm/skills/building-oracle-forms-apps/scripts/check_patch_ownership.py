#!/usr/bin/env python3
"""
check_patch_ownership.py (CLI)
=====================================

Purpose:
    Checks a directory of numbered SQL patch files (for example 17_fix_orders.sql) so that a later patch cannot
    silently overwrite a newer, trusted object body with a stale copy. Each patch declares which objects it owns
    in a header comment; the script compares that declaration with the CREATE statements it really contains.

Header convention (comment lines, anywhere in the file, usually at the top):
    -- OWNS: order_pkg, order_audit_trg
    -- SUPERSEDES: 12_orders.sql          (optional; needed when this file owns an object an earlier file also owns)

    Names are case-insensitive and a schema prefix is ignored. A package spec and its body are one object
    (the package name). Several OWNS / SUPERSEDES lines are allowed and are merged.

Fails (exit 1) when:
    - a file creates an object that is not in its OWNS list;
    - OWNS names an object the file never creates;
    - two files own the same object and the later one has no SUPERSEDES naming the earlier owner;
    - a --marker regex no longer appears in the LAST file that owns the object;
    - a file has no OWNS header (a warning, a failure with --strict).
    Files are processed in natural sort order of the file name, which is the order the patch runner installs them.
    CREATE statements inside comments and quoted strings are ignored.

Layer: Tooling / Skill Script (building-oracle-forms-apps)

Usage Examples:
    python3 check_patch_ownership.py --dir sql
    python3 check_patch_ownership.py --dir sql --strict --json
    python3 check_patch_ownership.py --dir sql --marker "ORDER_PKG:PROCEDURE\\s+hand_off"

CLI Arguments:
    --dir DIR       Directory holding the *.sql patch files (not recursive).
    --strict        A file with no OWNS header is a failure, not a warning.
    --marker O:RE   Repeatable. Object name O, then a regex that must match in the last file owning O.
    --json          Print the report as JSON.

Output / exit codes:
    0 = clean (warnings may be printed). 1 = at least one failure. 2 = bad input.
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional

CREATE_RE = re.compile(
    r"\bCREATE\s+(?:OR\s+REPLACE\s+)?(?:(?:NO\s+)?FORCE\s+)?(?:NON)?(?:EDITIONABLE\s+|EDITIONING\s+)?"
    r"(?:UNIQUE\s+|BITMAP\s+|GLOBAL\s+TEMPORARY\s+)?"
    r"(PACKAGE\s+BODY|PACKAGE|PROCEDURE|FUNCTION|TRIGGER|MATERIALIZED\s+VIEW|VIEW|TYPE\s+BODY|TYPE|TABLE|SEQUENCE|INDEX)\s+"
    r"((?:\"[^\"]+\"|[A-Za-z][\w$#]*)(?:\s*\.\s*(?:\"[^\"]+\"|[A-Za-z][\w$#]*))?)",
    re.I,
)
OWNS_RE = re.compile(r"^\s*--\s*OWNS\s*:\s*(.*)$", re.I | re.M)
SUPERSEDES_RE = re.compile(r"^\s*--\s*SUPERSEDES\s*:\s*(.*)$", re.I | re.M)


def natural_key(name: str):
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", name)]


def norm(name: str) -> str:
    """Upper-case object name without schema prefix or quotes."""
    last = name.split(".")[-1].strip().strip('"')
    return last.upper()


def strip_noncode(sql: str) -> str:
    """Remove comments and quoted strings so CREATE text inside them is not seen."""
    out = re.sub(r"/\*.*?\*/", " ", sql, flags=re.S)
    out = re.sub(r"--[^\n]*", " ", out)
    out = re.sub(r"'(?:[^']|'')*'", "''", out)
    return out


def parse_file(path: Path) -> Dict:
    text = path.read_text(encoding="utf-8", errors="replace")
    owns_lines = OWNS_RE.findall(text)
    owns = [norm(x) for line in owns_lines for x in re.split(r"[,\s]+", line.strip()) if x]
    sup = [x.strip() for line in SUPERSEDES_RE.findall(text) for x in re.split(r"[,\s]+", line.strip()) if x.strip()]
    created: List[str] = []
    for m in CREATE_RE.finditer(strip_noncode(text)):
        n = norm(m.group(2))
        if n not in created:
            created.append(n)
    return {"file": path.name, "has_header": bool(owns_lines), "owns": owns, "supersedes": sup,
            "created": created, "text": text}


def names_file(ref: str, fname: str) -> bool:
    ref = ref.strip()
    return ref == fname or Path(ref).stem == Path(fname).stem


def check(directory: Path, strict: bool = False, markers: Optional[List[str]] = None) -> Dict:
    fails: List[str] = []
    warns: List[str] = []
    files = sorted(directory.glob("*.sql"), key=lambda p: natural_key(p.name))
    parsed = [parse_file(p) for p in files]
    owners: Dict[str, List[Dict]] = {}
    for f in parsed:
        if not f["has_header"]:
            (fails if strict else warns).append(f"{f['file']}: no '-- OWNS:' header")
            continue
        for obj in f["created"]:
            if obj not in f["owns"]:
                fails.append(f"{f['file']}: creates {obj} but does not list it in OWNS")
        for obj in f["owns"]:
            if obj not in f["created"]:
                fails.append(f"{f['file']}: OWNS {obj} but never creates it")
            owners.setdefault(obj, []).append(f)
    for obj, fl in sorted(owners.items()):
        for i in range(1, len(fl)):
            prev = [p["file"] for p in fl[:i]]
            sup = fl[i]["supersedes"]
            missing = [p for p in prev if not any(names_file(s, p) for s in sup)]
            # only the immediately preceding owner must be named; older ones are covered transitively
            if fl[i - 1]["file"] in missing:
                fails.append(f"{fl[i]['file']}: owns {obj} also owned by {fl[i - 1]['file']} "
                             f"without '-- SUPERSEDES: {fl[i - 1]['file']}'")
    for spec in markers or []:
        obj, _, rx = spec.partition(":")
        key = norm(obj)
        if not rx or key not in owners:
            fails.append(f"marker {spec!r}: no file owns {key} (or marker has no regex)")
            continue
        last = owners[key][-1]
        if not re.search(rx, last["text"], re.I | re.S):
            fails.append(f"marker {rx!r} not found in {last['file']}, the last owner of {key} "
                         f"(a stale body may have overwritten a newer one)")
    return {"ok": not fails, "files": [f["file"] for f in parsed], "failures": fails, "warnings": warns,
            "owners": {k: [f["file"] for f in v] for k, v in sorted(owners.items())}}


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Check SQL patch files for object ownership conflicts.")
    ap.add_argument("--dir", required=True)
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--marker", action="append", default=[])
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    d = Path(a.dir)
    if not d.is_dir():
        print(f"not a directory: {d}", file=sys.stderr)
        return 2
    rep = check(d, a.strict, a.marker)
    if a.json:
        print(json.dumps(rep, indent=2))
    else:
        for w in rep["warnings"]:
            print(f"WARN  {w}")
        for f in rep["failures"]:
            print(f"FAIL  {f}")
        print(f"{'PASS' if rep['ok'] else 'FAIL'}  {len(rep['files'])} patch file(s), "
              f"{len(rep['owners'])} owned object(s)")
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
