#!/usr/bin/env python3
"""
snapshot_diff.py (CLI)
=====================================

Purpose:
    Proves an app left nothing behind after uninstall. `take` records the database users, roles and profiles
    plus the checksum of formsweb.cfg and the file names under the Forms java folder; `diff` compares a later
    state with it. A scratch run is clean when the diff is empty.

Layer: Tooling / Skill Script (building-oracle-forms-apps)

Usage Examples:
    python3 snapshot_diff.py take --out "$OFW_WORK_DIR/snap-before.json" [--prefix csx]
    python3 snapshot_diff.py diff --before "$OFW_WORK_DIR/snap-before.json" [--prefix csx]

CLI Arguments:
    take / diff   Record the state / compare with a recorded one.
    --prefix      Only database names starting with this prefix (default: all non-Oracle-maintained users).
    --out/--before  Snapshot file.

Output / exit codes:
    diff prints added and removed items. 0 = identical, 1 = differences, 2 = cannot read the database or file.
    Needs the running database container; never starts it. The Forms folder part is skipped (and said so)
    when the 14c container is not running.
"""

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
for up in HERE.parents:
    if (up / "plugins/oracle-forms").exists():
        REPO = up
        break
sys.path.insert(0, str(REPO / "plugins/oracle-forms/.apm/skills/working-with-oracle-database-objects/scripts"))
from oracle_session import Target, exec_sqlplus, load_settings  # noqa: E402


def db_items(prefix: str):
    s = load_settings()
    t = Target("oracle23ai-lite", "exec sqlplus -s -L /nolog\n", f"localhost/{s.get('DB_SERVICE') or 'FREEPDB1'}",
               s["DB_USER"], s["DB_PASSWORD"])
    like = (prefix.upper() + "%") if prefix else "%"
    sql = ("SET HEADING OFF FEEDBACK OFF PAGESIZE 0 LINESIZE 200\n"
           f"SELECT 'user:' || username FROM all_users WHERE oracle_maintained = 'N' AND username LIKE '{like}';\n"
           f"SELECT 'role:' || role FROM dba_roles WHERE oracle_maintained = 'N' AND role LIKE '{like}';\n"
           f"SELECT DISTINCT 'profile:' || profile FROM dba_profiles WHERE profile LIKE '{like}';\n")
    code, out = exec_sqlplus(t, sql)
    if code != 0 or "ORA-" in out:
        print(f"FAIL  cannot read the database: {out.strip()[:200]}")
        sys.exit(2)
    return sorted({l.strip() for l in out.splitlines() if l.strip().split(":")[0] in ("user", "role", "profile")})


def forms_items():
    r = subprocess.run(["podman", "ps", "--format", "{{.Names}}"], capture_output=True, text=True)
    if "oracle-forms-14c" not in r.stdout.split():
        return None
    def sh(cmd):
        return subprocess.run(["podman", "exec", "oracle-forms-14c", "bash", "-c", cmd], capture_output=True, text=True).stdout
    home = sh("echo $ORACLE_HOME").strip() or "/u01/oracle/fmw"
    cfg = sh(f"find {home} -name formsweb.cfg -path '*config*' 2>/dev/null | head -1").strip()
    digest = hashlib.sha256(sh(f"cat {cfg}").encode()).hexdigest() if cfg else ""
    jars = sorted(sh(f"ls {home}/forms/java 2>/dev/null").split())
    return {"formsweb_sha256": digest, "java": jars}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("Layer:")[0])
    ap.add_argument("mode", choices=["take", "diff"])
    ap.add_argument("--out")
    ap.add_argument("--before")
    ap.add_argument("--prefix", default="")
    a = ap.parse_args()
    now = {"db": db_items(a.prefix), "forms": forms_items()}
    if a.mode == "take":
        if not a.out:
            print("FAIL  take needs --out")
            sys.exit(2)
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(now, indent=1))
        print(f"OK  snapshot of {len(now['db'])} database items written to {a.out}"
              + ("" if now["forms"] else "  (Forms folder part skipped: 14c container not running)"))
        return
    try:
        before = json.loads(Path(a.before).read_text())
    except (OSError, ValueError, TypeError) as e:
        print(f"FAIL  cannot read --before: {e}")
        sys.exit(2)
    lines = [f"added   {x}" for x in sorted(set(now["db"]) - set(before["db"]))]
    lines += [f"removed {x}" for x in sorted(set(before["db"]) - set(now["db"]))]
    if before.get("forms") and now["forms"]:
        if before["forms"]["formsweb_sha256"] != now["forms"]["formsweb_sha256"]:
            lines.append("changed formsweb.cfg")
        lines += [f"added   java/{x}" for x in sorted(set(now["forms"]["java"]) - set(before["forms"]["java"]))]
        lines += [f"removed java/{x}" for x in sorted(set(before["forms"]["java"]) - set(now["forms"]["java"]))]
    else:
        lines.append("note: Forms folder not compared (not in both snapshots)")
    diffs = [l for l in lines if not l.startswith("note:")]
    print("\n".join(lines) if lines else "identical")
    print("DIFF" if diffs else "CLEAN")
    sys.exit(1 if diffs else 0)


if __name__ == "__main__":
    main()
