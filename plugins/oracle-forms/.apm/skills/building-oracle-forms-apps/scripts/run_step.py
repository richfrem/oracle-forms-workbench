#!/usr/bin/env python3
"""
run_step.py (CLI)
=====================================

Purpose:
    The only writer of an app build run's evidence. `init` creates the run folder (run.json, checklist.json,
    run-log.jsonl). `run` executes a command for one step and appends a hash-chained entry: step, command,
    exit code, output hash, evidence file hashes, git SHA, image ID, catalogue fingerprint, app, run type.
    `not-verified` records that a step was not run, with the reason. checklist.json is updated from the log;
    audit_run.py checks that it agrees. Evidence comes from commands, never from a typed "done".

Layer: Tooling / Skill Script (building-oracle-forms-apps)

Usage Examples:
    python3 run_step.py init --app-dir examples/demo --catalogue examples/demo/rules/demo-rules.json --run-type simulated
    python3 run_step.py run --run examples/demo/run --step database --evidence reports/db.json -- bash install.sh
    python3 run_step.py not-verified --run examples/demo/run --step handover --reason "Windows steps not run"

CLI Arguments:
    init          : --app-dir, --catalogue, --run-type human|simulated (required), --run DIR (default APP/run),
                    --results PATH (repeatable; the test results the acceptance gate reads), --env-file.
    add-results   : --run DIR --results PATH (repeatable): add result files later (logged).
    run           : --run, --step, --evidence REL (repeatable, relative to the app folder), --image-id, then
                    "--" and the command (run from the app folder).
    not-verified  : --run, --step, --reason.

Output / exit codes:
    0 = recorded and the command succeeded. 1 = the command failed (recorded). 2 = bad input. 3 = declared
    evidence missing after the command (recorded as a failure).
"""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import runlib  # noqa: E402


def cmd_init(a) -> int:
    app = Path(a.app_dir).resolve()
    run_dir = Path(a.run).resolve() if a.run else app / "run"
    if (run_dir / "run.json").exists():
        print(f"FAIL  {run_dir} already has a run", file=sys.stderr)
        return 2
    tpl = runlib.template()
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "run.json").write_text(json.dumps({
        "app": app.name, "app_dir": str(app), "catalogue": str(Path(a.catalogue).resolve()),
        "run_type": a.run_type, "template_hash": runlib.template_hash(tpl),
        "results": [str(Path(r).resolve()) for r in (a.results or [])], "env_file": a.env_file or ".env",
        "created": runlib.now()}, indent=2) + "\n")
    (run_dir / "checklist.json").write_text(json.dumps(
        {"steps": [{"id": s["id"], "status": "pending"} for s in tpl["steps"]]}, indent=2) + "\n")
    (run_dir / "run-log.jsonl").write_text("")
    print(f"run created at {run_dir} ({len(tpl['steps'])} steps, run type {a.run_type})")
    return 0


def cmd_add_results(a) -> int:
    """Add test-result files after init (the acceptance gate reads them); logged in the chain."""
    run_dir = Path(a.run).resolve()
    if not (run_dir / "run.json").exists():
        print("FAIL  need an initialised run", file=sys.stderr)
        return 2
    run = runlib.load_run(run_dir)
    new = [str(Path(r).resolve()) for r in a.results if str(Path(r).resolve()) not in run.get("results", [])]
    run["results"] = run.get("results", []) + new
    (run_dir / "run.json").write_text(json.dumps(run, indent=2) + "\n")
    runlib.append_entry(run_dir, {"kind": "results", "step": "-", "added": new, "app": run["app"], "run_type": run["run_type"],
                                  "fingerprint": runlib.catalogue_fingerprint(Path(run["catalogue"]))})
    print(f"results now: {', '.join(run['results']) or '(none)'}")
    return 0


def runner_image_id() -> str:
    """The headless runner image id, so a form-test step records which image ran (best effort)."""
    try:
        p = subprocess.run(["podman", "image", "inspect", "localhost/forms-ui-runner:latest", "--format", "{{.Id}}"],
                           capture_output=True, text=True, timeout=20)
        return p.stdout.strip()[:19] if p.returncode == 0 and p.stdout.strip() else "none"
    except (OSError, subprocess.SubprocessError):
        return "none"


def set_status(run_dir: Path, step: str, status: str) -> None:
    path = run_dir / "checklist.json"
    data = json.loads(path.read_text())
    for s in data["steps"]:
        if s["id"] == step:
            s["status"] = status
    path.write_text(json.dumps(data, indent=2) + "\n")


def known_step(step: str) -> bool:
    return step in [s["id"] for s in runlib.template()["steps"]]


def cmd_run(a, command) -> int:
    run_dir = Path(a.run).resolve()
    if not (run_dir / "run.json").exists() or not known_step(a.step) or not command:
        print("FAIL  need an initialised run, a known step and a command after '--'", file=sys.stderr)
        return 2
    run = runlib.load_run(run_dir)
    app = Path(run["app_dir"])
    if len(command) == 3 and command[0] in ("bash", "sh") and command[1] == "-c":
        # A pipe (| tee) would hide a failing first command and record the step as done: always use pipefail.
        command = ["bash", "-o", "pipefail", "-c", command[2]]
    proc = subprocess.run(command, cwd=app, capture_output=True, text=True)
    sys.stdout.write(proc.stdout)
    sys.stderr.write(proc.stderr)
    code = proc.returncode
    evidence = runlib.evidence_record(app, a.evidence or []) if code == 0 else []
    if evidence is None:
        print(f"FAIL  declared evidence missing after the command: {', '.join(a.evidence)}", file=sys.stderr)
        code, evidence = 3, []
    runlib.append_entry(run_dir, {
        "kind": "run", "step": a.step, "cmd": command, "exit": code,
        "stdout_sha256": runlib.sha256_text(proc.stdout), "evidence": evidence or [],
        "git_sha": runlib.git_sha(app), "image_id": a.image_id or os.environ.get("OFW_IMAGE_ID") or (runner_image_id() if a.step == "form_tests" else "none"),
        "fingerprint": runlib.catalogue_fingerprint(Path(run["catalogue"])), "app": run["app"],
        "run_type": run["run_type"]})
    set_status(run_dir, a.step, "done" if code == 0 else "failed")
    print(f"step {a.step}: {'done' if code == 0 else 'FAILED'} (exit {code})")
    return 0 if code == 0 else (3 if code == 3 else 1)


def cmd_not_verified(a) -> int:
    run_dir = Path(a.run).resolve()
    if not (run_dir / "run.json").exists() or not known_step(a.step) or not a.reason:
        print("FAIL  need an initialised run, a known step and a --reason", file=sys.stderr)
        return 2
    run = runlib.load_run(run_dir)
    runlib.append_entry(run_dir, {
        "kind": "not_verified", "step": a.step, "reason": a.reason, "app": run["app"], "run_type": run["run_type"],
        "fingerprint": runlib.catalogue_fingerprint(Path(run["catalogue"]))})
    set_status(run_dir, a.step, "not_verified")
    print(f"step {a.step}: labelled not verified: {a.reason}")
    return 0


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    command = []
    if "--" in argv:
        i = argv.index("--")
        argv, command = argv[:i], argv[i + 1:]
    ap = argparse.ArgumentParser(description="Hash-chained run log for an app build.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init")
    p.add_argument("--app-dir", required=True); p.add_argument("--catalogue", required=True)
    p.add_argument("--run-type", required=True, choices=["human", "simulated"]); p.add_argument("--run")
    p.add_argument("--results", action="append"); p.add_argument("--env-file")
    p = sub.add_parser("run")
    p.add_argument("--run", required=True); p.add_argument("--step", required=True)
    p.add_argument("--evidence", action="append"); p.add_argument("--image-id")
    p = sub.add_parser("add-results")
    p.add_argument("--run", required=True); p.add_argument("--results", action="append", required=True)
    p = sub.add_parser("not-verified")
    p.add_argument("--run", required=True); p.add_argument("--step", required=True); p.add_argument("--reason", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "init":
        return cmd_init(a)
    if a.cmd == "add-results":
        return cmd_add_results(a)
    if a.cmd == "run":
        return cmd_run(a, command)
    return cmd_not_verified(a)


if __name__ == "__main__":
    sys.exit(main())
