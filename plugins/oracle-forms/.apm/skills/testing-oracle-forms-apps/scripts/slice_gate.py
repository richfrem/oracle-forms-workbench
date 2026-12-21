#!/usr/bin/env python3
"""
slice_gate.py (CLI)
=====================================

Purpose:
    Runs the early vertical-slice acceptance gate: an ordered list of commands (database, API, form) that
    must pass for one thin end-to-end slice BEFORE more modules are built. It runs each command as an argv
    list (no shell), stops at the first failure, refuses commands that carry a credential on the command
    line, and writes a machine-readable result. Layers whose runner is not available can be declared
    "not_verified" with a reason; they are reported, never counted as passed.

Layer: Tooling / Skill Script (testing-oracle-forms-apps)

Usage Examples:
    python3 slice_gate.py docs/slice-gate.json --out "$OFW_WORK_DIR/app/slice-result.json"
    python3 slice_gate.py docs/slice-gate.json --list

Manifest: {"slice": "SC-01", "steps": [{"name": "db", "layer": "db", "argv": ["python3", "tests/db_tests.py"],
           "expect_exit": 0, "timeout_s": 600}, {"name": "ui", "layer": "fsal", "not_verified": "no display"}]}

Output / exit codes:
    0 = every step passed (not_verified steps are printed and make the gate PARTIAL, still exit 0 only with
    --allow-partial), 1 = a step failed or the gate is partial, 2 = bad input or a refused command.
"""
import json
import re
import subprocess
import sys
import time
from pathlib import Path

CRED = re.compile(r"^(--password|--passwd|-p\S+|\w+/[^\s@/]{4,}@)", re.I)  # anchored: python@3.14 in a path is not a credential


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    try:
        m = json.loads(Path(argv[0]).read_text())
    except (OSError, ValueError) as e:
        print(f"ERROR {e}")
        return 2
    out = argv[argv.index("--out") + 1] if "--out" in argv else None
    steps = m.get("steps", [])
    for s in steps:
        a = s.get("argv", [])
        if any(CRED.search(x) for x in a):
            print(f"REFUSED step {s.get('name')}: credential on the command line (use the git-ignored .env)")
            return 2
    if "--list" in argv:
        for s in steps:
            print(s.get("name"), s.get("layer"), s.get("argv") or f"NOT VERIFIED: {s.get('not_verified')}")
        return 0
    results, failed, partial = [], False, False
    for s in steps:
        if s.get("not_verified"):
            results.append({"name": s["name"], "layer": s.get("layer"), "status": "not_verified", "reason": s["not_verified"]})
            partial = True
            print(f"NOT VERIFIED  {s['name']}: {s['not_verified']}")
            continue
        t0 = time.time()
        try:
            r = subprocess.run(s["argv"], capture_output=True, text=True, timeout=s.get("timeout_s", 600))
            code = r.returncode
        except (OSError, subprocess.TimeoutExpired) as e:
            code = 124
            print(f"ERROR {s['name']}: {e}")
        ok = code == s.get("expect_exit", 0)
        results.append({"name": s["name"], "layer": s.get("layer"), "status": "pass" if ok else "fail",
                        "exit": code, "seconds": round(time.time() - t0, 1)})
        print(f"{'PASS' if ok else 'FAIL'}  {s['name']} (exit {code})")
        if not ok:
            failed = True
            break
    status = "FAIL" if failed else "PARTIAL" if partial else "PASS"
    res = {"slice": m.get("slice"), "status": status, "steps": results}
    if out:
        Path(out).write_text(json.dumps(res, indent=2) + "\n")
    print(f"SLICE GATE {status}")
    return 1 if failed or (partial and "--allow-partial" not in argv) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
