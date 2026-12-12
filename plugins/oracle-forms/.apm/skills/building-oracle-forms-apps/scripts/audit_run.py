#!/usr/bin/env python3
"""
audit_run.py (CLI)
=====================================

Purpose:
    Audits an app build run from its run folder (written only by run_step.py). It fails when: the run's step
    list differs from the template (a step deleted or reordered); the hash chain of the run log is broken;
    an entry names another app or run type; evidence files changed after they were recorded; a step ran before
    the steps it requires; a step is stale because the rules changed after it ran; checklist.json claims a
    status the log does not support; a gate no longer passes (build gate after sign-off, uat gate at
    acceptance); a step was neither run nor labelled "not verified" (with --complete); a generated secret
    appears in the app folder; or, with --require-human, the run was simulated.
    It proves evidence exists, is current and agrees with the rules. It does not prove a test is a good test
    or who typed a sign-off command, and the log is tamper-evident, not tamper-proof.

Layer: Tooling / Skill Script (building-oracle-forms-apps)

Usage Examples:
    python3 audit_run.py --run examples/demo/run
    python3 audit_run.py --run examples/demo/run --complete --require-human

CLI Arguments:
    --run DIR        The run folder.
    --complete       The run is finished: every step must be done or labelled not verified; the acceptance gate
                     is re-run.
    --require-human  Fail unless the run is human.
    --strict         Fail when any step is labelled not verified.
    --allow-bulk     Accept a run where the requestor accepted some criteria "as a set" (uat --all). Without it
                     such a run fails the audit; with it the report says so. Use only when the requestor asked.

Output / exit codes:
    0 = AUDIT PASS (the run type and any not-verified steps are printed). 1 = AUDIT FAIL. 2 = bad input.
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent))
import runlib  # noqa: E402

SECRET_KEY = re.compile(r"PASS|PWD|SECRET|TOKEN", re.I)


class Report:
    def __init__(self) -> None:
        self.fails: List[str] = []

    def ok(self, text: str) -> None:
        print(f"PASS  {text}")

    def fail(self, text: str) -> None:
        self.fails.append(text)
        print(f"FAIL  {text}")


def check_chain(entries: List[Dict], run: Dict, rep: Report) -> None:
    prev = "genesis"
    for i, e in enumerate(entries, 1):
        if e.get("seq") != i or e.get("prev") != prev or e.get("hash") != runlib.entry_hash(prev, e):
            rep.fail(f"run log chain broken at entry {i}")
            return
        prev = e["hash"]
        if e.get("app") != run["app"]:
            rep.fail(f"entry {i} belongs to app '{e.get('app')}', not '{run['app']}'")
            return
        if e.get("run_type") != run["run_type"]:
            rep.fail(f"entry {i} has run type '{e.get('run_type')}', the run is '{run['run_type']}'")
            return
    rep.ok(f"run log chain intact ({len(entries)} entries)")


def derive(steps: List[Dict], entries: List[Dict], app: Path, current_fp: str, rep: Report) -> Dict[str, str]:
    """Status per step from the log: done, stale, failed, not_verified, pending."""
    latest = {}
    for e in entries:
        latest[e["step"]] = e
    status: Dict[str, str] = {}
    for s in steps:
        e = latest.get(s["id"])
        if e is None:
            status[s["id"]] = "pending"
        elif e["kind"] == "not_verified":
            status[s["id"]] = "not_verified"
        elif e["exit"] != 0:
            status[s["id"]] = "failed"
        else:
            bad = [ev["path"] for ev in e["evidence"]
                   if not (app / ev["path"]).is_file() or runlib.sha256_file(app / ev["path"]) != ev["sha256"]]
            if bad:
                rep.fail(f"step {s['id']}: evidence changed or missing since it was recorded: {', '.join(bad)}")
                status[s["id"]] = "tampered"
            elif s.get("fingerprint_bound") and e["fingerprint"] != current_fp:
                rep.fail(f"step {s['id']}: stale, the rules changed after it ran (re-run it and the steps after it)")
                status[s["id"]] = "stale"
            else:
                status[s["id"]] = "done"
    for s in steps:
        if status[s["id"]] != "done":
            continue
        for req in s["requires"]:
            if status[req] not in ("done", "not_verified") or latest[req]["seq"] > latest[s["id"]]["seq"]:
                rep.fail(f"step {s['id']} was recorded before, or without, its required step {req}")
    return status


def run_gate(stage: str, run: Dict, require_human: bool, rep: Report, allow_bulk: bool = False) -> None:
    cmd = [sys.executable, str(runlib.manage_rules_path()), "gate", run["catalogue"], "--stage", stage]
    for r in run.get("results", []):
        cmd += ["--results", r]
    if require_human:
        cmd.append("--require-human")
    if allow_bulk:
        cmd.append("--allow-bulk")
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode == 0:
        rep.ok(f"{stage} gate still passes" + (" (bulk acceptance allowed: the requestor accepted some criteria as a set)" if allow_bulk else ""))
    else:
        rep.fail(f"{stage} gate no longer passes: " + " | ".join(l for l in p.stdout.splitlines() if l.startswith("FAIL")))


def scan_secrets(app: Path, env_file: str, rep: Report) -> None:
    env = app / env_file
    if not env.is_file():
        rep.ok("secret scan: no .env file to scan for")
        return
    secrets = {}
    for line in env.read_text(errors="replace").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            v = v.strip().strip("'\"")
            if SECRET_KEY.search(k) and len(v) >= 6:
                secrets[k.strip()] = v
    leaks = []
    for f in app.rglob("*"):
        if not f.is_file() or f.resolve() == env.resolve() or ".git" in f.parts or f.stat().st_size > 5_000_000:
            continue
        text = f.read_text(errors="ignore")
        leaks += [f"{f.relative_to(app)} ({k})" for k, v in secrets.items() if v in text]
    if leaks:
        rep.fail("a generated secret appears in: " + ", ".join(leaks))
    else:
        rep.ok(f"secret scan: {len(secrets)} secret(s) not found in the app folder")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Audit an app build run.")
    ap.add_argument("--run", required=True)
    ap.add_argument("--complete", action="store_true")
    ap.add_argument("--require-human", action="store_true")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--allow-bulk", action="store_true")
    a = ap.parse_args(argv)
    run_dir = Path(a.run).resolve()
    if not all((run_dir / f).exists() for f in runlib.RUN_FILES):
        print(f"FAIL  {run_dir} is not a run folder (needs {', '.join(runlib.RUN_FILES)})", file=sys.stderr)
        return 2
    rep = Report()
    run = runlib.load_run(run_dir)
    app = Path(run["app_dir"])
    tpl = runlib.template()
    steps = tpl["steps"]
    claimed = {s["id"]: s["status"] for s in (__import__("json").loads((run_dir / "checklist.json").read_text()))["steps"]}
    if run["template_hash"] != runlib.template_hash(tpl):
        rep.fail("the run was made from a different step list than the current template")
    if list(claimed) != [s["id"] for s in steps]:
        rep.fail("checklist.json steps differ from the template (a step was deleted, added or reordered)")
    else:
        rep.ok("step list matches the template")
    entries = runlib.read_log(run_dir)
    check_chain(entries, run, rep)
    try:
        fp = runlib.catalogue_fingerprint(Path(run["catalogue"]))
        cat_type = runlib.catalogue_run_type(Path(run["catalogue"]))
    except (OSError, SystemExit, ValueError) as exc:
        rep.fail(f"cannot read the rules catalogue: {exc}")
        fp, cat_type = "", run["run_type"]
    if run["run_type"] == "human" and cat_type == "simulated":
        rep.fail("the run is labelled human but the catalogue holds simulated sign-off or acceptance records")
    status = derive(steps, entries, app, fp, rep)
    for sid, st in claimed.items():
        if sid in status and st != status[sid]:
            rep.fail(f"checklist.json says '{sid}' is {st}, the log supports {status[sid]}")
    if status.get("signoff") == "done":
        run_gate("build", run, False, rep)
    if status.get("acceptance") == "done":
        if not run.get("results"):
            rep.fail("acceptance is recorded but the run lists no test results for the uat gate")
        else:
            run_gate("uat", run, False, rep, a.allow_bulk)
    nv = [s for s, st in status.items() if st == "not_verified"]
    if a.complete:
        for s in steps:
            if status[s["id"]] not in ("done", "not_verified"):
                rep.fail(f"step {s['id']} is {status[s['id']]}: not run and not labelled not verified")
    if a.strict and nv:
        rep.fail(f"steps labelled not verified: {', '.join(nv)}")
    scan_secrets(app, run.get("env_file", ".env"), rep)
    if a.require_human and run["run_type"] != "human":
        rep.fail("the run is simulated; --require-human needs a person's run")
    done = [s for s, st in status.items() if st == "done"]
    print(f"steps: {len(done)} done, {len(nv)} not verified, {len(steps) - len(done) - len(nv)} other")
    note = "" if run["run_type"] == "human" else " (SIMULATED: a rehearsal, not an acceptance by a person)"
    print(f"{'AUDIT FAIL' if rep.fails else 'AUDIT PASS'}  run type: {run['run_type']}{note}"
          + (f"; not verified: {', '.join(nv)}" if nv else ""))
    return 1 if rep.fails else 0


if __name__ == "__main__":
    sys.exit(main())
