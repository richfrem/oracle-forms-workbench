#!/usr/bin/env python3
"""
run_scenario.py (CLI)
=====================================

Purpose:
    Run a business scenario against a live Oracle Forms app in FSAL (macOS) and report pass or fail per step.
    A scenario is a JSON file: a Given/When/Then story, how to launch the form (user, password variable, trace
    parameter), UI steps for drive_fsal_ui.py with the trace line each step must produce, and SQL checks
    that prove the result. Format: references/scenarios.md.

Layer: Tooling / Skill Script (testing-oracle-forms-apps)

Usage Examples:
    set -a; source .env; set +a
    python3 run_scenario.py examples/fel/tests/ui_scenarios/01_clerk_submits_supervisor_approves.json
    python3 run_scenario.py --dry-run <scenario>.json        # check the file, print the story, run nothing

CLI Arguments:
    scenario          : Scenario JSON file.
    --dry-run         : Validate and print the plan only.
    --keep-open       : Leave FSAL running at the end (default: close it).
    --json-out FILE   : Also write the results as JSON (input for build_test_report.py).

Output / exit codes:
    One line per step: "PASS", "FAIL" or "SKIP" with the step, expected and actual result; a summary.
    0 = every step passed; 1 = a step failed (later steps are skipped); 2 = bad scenario file or setup.

Requirements:
    The FSAL and database containers running; launch_fsal.py from the compiling-and-running-oracle-forms
    skill (found beside this skill or with --launcher); Accessibility permission for the terminal;
    passwords in environment variables (load the git-ignored .env); never in the scenario file.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import drive_fsal_ui as ui  # noqa: E402

DEFAULT_LAUNCHER = HERE.parent.parent / "compiling-and-running-oracle-forms" / "scripts" / "launch_fsal.py"


def expand(text: str) -> str:
    """Expand ${VAR} from the environment."""
    return re.sub(r"\$\{(\w+)\}", lambda m: os.environ.get(m.group(1), ""), text)


def load(path: Path) -> Dict:
    """Read and check a scenario."""
    sc = json.loads(path.read_text())
    for key in ("name", "story", "launch", "steps"):
        if key not in sc:
            raise SystemExit(f"FAIL  {path}: missing '{key}'")
    for key in ("form", "user", "password_env", "trace_file"):
        if key not in sc["launch"]:
            raise SystemExit(f"FAIL  {path}: launch needs '{key}'")
    for i, st in enumerate(sc["steps"], 1):
        if not ({"do", "check_enabled"} & st.keys()):
            raise SystemExit(f"FAIL  {path}: step {i} needs 'do' or 'check_enabled'")
    return sc


def fsal_running() -> bool:
    return subprocess.run(["pgrep", "-f", "frmsal.jar"], capture_output=True).returncode == 0


def stop_fsal() -> None:
    """Only one FSAL runs at a time; it may ignore a normal kill."""
    subprocess.run(["pkill", "-9", "-f", "frmsal.jar"], capture_output=True)
    for _ in range(20):
        if not fsal_running():
            return
        time.sleep(0.5)


def trace_lines(trace: Path) -> List[str]:
    return trace.read_text(errors="replace").splitlines() if trace.exists() else []


def wait_for(trace: Path, start: int, pattern: str, seconds: float) -> Optional[str]:
    """First new trace line containing pattern, or None."""
    end = time.time() + seconds
    while time.time() < end:
        for line in trace_lines(trace)[start:]:
            if pattern in line:
                return line
        time.sleep(0.5)
    return None


def launch(sc: Dict, launcher: Path, trace: Path) -> str:
    """Start FSAL as the scenario's user; returns the first trace line of the form."""
    lc = sc["launch"]
    password = os.environ.get(lc["password_env"])
    if not password:
        raise SystemExit(f"FAIL  environment variable {lc['password_env']} is empty (load .env)")
    stop_fsal()
    env = dict(os.environ, DB_USER=lc["user"], DB_PASSWORD=password)
    args = [sys.executable, str(launcher), lc["form"], "--width", str(lc.get("width", 1400)),
            "--height", str(lc.get("height", 900))]
    if lc.get("config"):
        args += ["--config", lc["config"]]  # formsweb.cfg section, e.g. one that lists the app's Java components
    for p in lc.get("params", []):
        args += ["--param", p]
    start = len(trace_lines(trace))
    subprocess.Popen(args, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    line = wait_for(trace, start, lc.get("expect_start", "START"), 60)
    if not line:
        raise SystemExit("FAIL  the form did not start (no START line in the trace; is UI_TRACE passed?)")
    time.sleep(1.5)
    return line


def sql_check(chk: Dict, db_container: str, service: str) -> str:
    """Run one query as a test user (credentials on stdin, not the command line); return the output."""
    password = os.environ.get(chk["password_env"], "")
    script = ("set -e\nexec sqlplus -s -L /nolog <<'EOSQL'\nWHENEVER SQLERROR EXIT 1\n"
              f'CONNECT {chk["user"]}/"{password}"@localhost/{service}\n'
              "SET HEADING OFF FEEDBACK OFF PAGESIZE 0 LINESIZE 400 TRIMSPOOL ON\n"
              f"{chk['query'].rstrip().rstrip(';')};\nEXIT\nEOSQL\n")
    res = subprocess.run(["podman", "exec", "-i", "-u", "oracle", db_container, "/bin/sh", "-s"],
                         input=script, text=True, capture_output=True, timeout=120)
    out = (res.stdout + res.stderr).replace(password, "<redacted>") if password else res.stdout + res.stderr
    return "\n".join(l.strip() for l in out.splitlines() if l.strip() and l.strip() != "Connected.")


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Run a Forms UI scenario (macOS, FSAL).")
    ap.add_argument("scenario")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--keep-open", action="store_true")
    ap.add_argument("--json-out", help="Write the results as JSON for build_test_report.py")
    ap.add_argument("--launcher", default=str(DEFAULT_LAUNCHER))
    ap.add_argument("--db-container", default=os.environ.get("OFW_DB_CONTAINER", "oracle23ai-lite"))
    ap.add_argument("--service", default=os.environ.get("DB_SERVICE", "FREEPDB1"))
    args = ap.parse_args(argv)

    sc = load(Path(args.scenario))
    trace = Path(expand(sc["launch"]["trace_file"]))
    print(f"SCENARIO {sc['name']}")
    for line in sc["story"]:
        print(f"  {line}")
    if args.dry_run:
        for i, st in enumerate(sc["steps"], 1):
            print(f"  step {i}: {st.get('say', st.get('do', st.get('check_enabled')))}")
        return 0
    if not Path(args.launcher).is_file():
        print(f"FAIL  launcher not found: {args.launcher}", file=sys.stderr)
        return 2

    results = []
    started = time.strftime("%Y-%m-%dT%H:%M:%S")
    try:
        results.append(("PASS", "launch as " + sc["launch"]["user"], "form starts", launch(sc, Path(args.launcher), trace)))
        failed = False
        for i, st in enumerate(sc["steps"], 1):
            label = st.get("say", " ".join(st.get("do", [])))
            if failed:
                results.append(("SKIP", f"{i}. {label}", "", "earlier step failed"))
                continue
            if "check_enabled" in st:
                role, desc, want = st["check_enabled"]
                got = enabled(role, desc)
                ok = got == want
                results.append(("PASS" if ok else "FAIL", f"{i}. {label}", f"enabled={want}", f"enabled={got}"))
                failed = not ok
                continue
            start = len(trace_lines(trace))
            ui.run_step(st["do"])
            expect = st.get("expect")
            new = []
            if expect:
                hit = wait_for(trace, start, expect, st.get("timeout", 15))
                new = trace_lines(trace)[start:]
                ok = hit is not None
            else:
                time.sleep(2)
                new = trace_lines(trace)[start:]
                ok = True
            errors = [l for l in new if " | DANGER:" in l]
            if errors and not st.get("error_expected") and not (expect and "DANGER" in expect):
                ok = False
            actual = " / ".join(l.split(" | ", 1)[-1] for l in new) or "(no trace)"
            results.append(("PASS" if ok else "FAIL", f"{i}. {label}", expect or "no error", actual))
            failed = not ok
        for chk in sc.get("sql", []):
            if failed:
                results.append(("SKIP", "SQL: " + chk.get("say", chk["query"]), chk["expect"], "earlier step failed"))
                continue
            out = sql_check(chk, args.db_container, args.service)
            ok = re.search(chk["expect"], out) is not None
            results.append(("PASS" if ok else "FAIL", "SQL: " + chk.get("say", chk["query"]), chk["expect"],
                            out.replace("\n", " | ")[:200]))
            failed = failed or not ok
    finally:
        if not args.keep_open:
            stop_fsal()

    for status, step, expected, actual in results:
        print(f"{status:5} {step}\n      expected: {expected}\n      actual:   {actual}")
    n_fail = sum(r[0] == "FAIL" for r in results)
    if args.json_out:
        Path(args.json_out).write_text(json.dumps({
            "kind": "scenario", "name": sc["name"], "file": Path(args.scenario).name, "story": sc["story"],
            "rules": sc.get("rules", []),
            "user": sc["launch"]["user"], "started": started, "finished": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "status": "FAIL" if n_fail else "PASS",
            "steps": [{"status": r[0], "step": r[1], "expected": r[2], "actual": r[3]} for r in results],
        }, indent=2) + "\n")
    print(f"SUMMARY {sc['name']}: {sum(r[0] == 'PASS' for r in results)} passed, {n_fail} failed, "
          f"{sum(r[0] == 'SKIP' for r in results)} skipped")
    return 1 if n_fail else 0


def enabled(role: str, desc: str) -> bool:
    """Whether the first visible element with that role and description is enabled."""
    _, _, x, y, _, _ = ui.find(role, desc)
    script = r'''
on hunt(e, x, y)
  tell application "System Events"
    repeat with k in (UI elements of e)
      try
        set p to position of k
        if (item 1 of p) = x and (item 2 of p) = y and (role of k) is "%s" then return (enabled of k) as text
      end try
      if (role of k) is in {"AXGroup", "AXScrollArea"} then
        set r to my hunt(k, x, y)
        if r is not "" then return r
      end if
    end repeat
    return ""
  end tell
end hunt
tell application "System Events" to return my hunt(window 1 of process "java", %d, %d)''' % (role, x, y)
    got = ui.osa(script, timeout=90)
    if got not in ("true", "false"):
        raise SystemExit(f"STOP  could not read whether {role} '{desc}' is enabled")
    return got == "true"


if __name__ == "__main__":
    sys.exit(main())
