#!/usr/bin/env python3
"""
preflight.py (CLI)
=====================================

Purpose:
    Read-only checks before a build: the two containers are running (never started here), the database answers,
    .env has the app's passwords, the work folder is outside the repository and not under /mnt/c, and the app
    code is free in the database. It reports what is missing and what the owner must approve; it changes nothing.

Layer: Tooling / Skill Script (building-oracle-forms-apps)

Usage Examples:
    python3 preflight.py --code demo [--work-dir "$OFW_WORK_DIR"]

CLI Arguments:
    --code      App code (3 to 8 lowercase letters or digits).
    --work-dir  Work folder (default: OFW_WORK_DIR from .env or the environment).

Output / exit codes:
    One OK / FAIL / WARN line per check. 0 = ready, 1 = a blocking check failed (the owner must act), 2 = bad input.
    A container that is down is reported, never started: starting it needs the owner's approval.
"""

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
REPO = next(p for p in HERE.parents if (p / "plugins/oracle-forms").exists())
sys.path.insert(0, str(REPO / "plugins/oracle-forms/.apm/skills/working-with-oracle-database-objects/scripts"))
from oracle_session import Target, exec_sqlplus, load_settings  # noqa: E402


def line(level: str, text: str) -> int:
    print(f"{level:<5} {text}")
    return 1 if level == "FAIL" else 0


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("Layer:")[0])
    ap.add_argument("--code", required=True, type=str.lower)
    ap.add_argument("--work-dir")
    ap.add_argument("--stage", choices=["start", "build"], default="build",
                    help="start: the app's passwords do not exist yet (create_env.py --generate comes after the code is final), so missing ones are INFO")
    a = ap.parse_args()
    if not re.match(r"^[a-z][a-z0-9]{2,7}$", a.code):
        print("FAIL  --code must be 3 to 8 lowercase letters or digits, starting with a letter")
        sys.exit(2)
    bad = 0
    up = subprocess.run(["podman", "ps", "--format", "{{.Names}} {{.Status}}"], capture_output=True, text=True)
    if up.returncode != 0:
        bad += line("FAIL", "podman is not answering; the owner must start the machine (not done here)")
    for name in ("oracle23ai-lite", "oracle-forms-14c"):
        row = next((l for l in up.stdout.splitlines() if l.startswith(name + " ")), "")
        bad += line("OK" if "Up" in row else "FAIL",
                    f"container {name}: {row.split(' ', 1)[1] if row else 'not running; ask the owner to start it (never started here)'}")
    s = load_settings()
    for key in ("DB_USER", "DB_PASSWORD", f"{a.code.upper()}_TEST_PASSWORD", f"{a.code.upper()}_BUILD_PASSWORD"):
        if s.get(key):
            line("OK", f".env has {key}")
        else:
            mine = key.startswith(a.code.upper())
            hint = f"; run create_env.py --generate --app {a.code}" if mine else ""
            if mine and a.stage == "start":
                line("INFO", f".env lacks {key} (expected now{hint})")
            else:
                bad += line("FAIL", f".env lacks {key}{hint}")
    work = a.work_dir or s.get("OFW_WORK_DIR") or os.environ.get("OFW_WORK_DIR", "")
    if not work:
        bad += line("FAIL", "OFW_WORK_DIR is not set")
    else:
        w = Path(work).resolve()
        if str(w).startswith(str(REPO)):
            bad += line("FAIL", f"work folder {w} is inside the repository; generated files must stay outside it")
        elif str(w).startswith("/mnt/c"):
            bad += line("FAIL", f"work folder {w} is on the Windows drive; use the WSL home (builds there are slow and break permissions)")
        else:
            line("OK", f"work folder {w}")
    if s.get("DB_USER") and s.get("DB_PASSWORD") and "Up" in up.stdout:
        t = Target("oracle23ai-lite", "exec sqlplus -s -L /nolog\n", f"localhost/{s.get('DB_SERVICE') or 'FREEPDB1'}", s["DB_USER"], s["DB_PASSWORD"])
        code, out = exec_sqlplus(t, f"SET HEADING OFF FEEDBACK OFF PAGESIZE 0\nSELECT 'USERS=' || COUNT(*) FROM all_users WHERE username LIKE '{a.code.upper()}%';\n")
        m = re.search(r"USERS=(\d+)", out)
        if not m:
            bad += line("FAIL", f"database did not answer: {out.strip()[:120]}")
        elif int(m.group(1)):
            bad += line("FAIL", f"{m.group(1)} database user(s) already start with {a.code.upper()}; pick another code or uninstall first")
        else:
            line("OK", f"database answers and no user starts with {a.code.upper()}")
    skill = Path.home() / ".claude/skills/orchestrating-agent-work"
    line("OK" if skill.exists() else "WARN", "orchestrating-agent-work " + ("installed" if skill.exists() else "not found; graph validation is skipped"))
    line("INFO", "needs owner approval: container start/stop/rebuild (none done here); a visible host FSAL run takes over the screen")
    print("READY" if not bad else f"NOT READY ({bad} blocking)")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
