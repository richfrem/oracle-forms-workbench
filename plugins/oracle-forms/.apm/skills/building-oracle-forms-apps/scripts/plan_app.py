#!/usr/bin/env python3
"""
plan_app.py (CLI)
=====================================

Purpose:
    Turns the build graph template (assets/graphs/new-app.graph.json) into this app's graph manifest: fills in
    the app folder, code, run folder, catalogue and repository paths, checks the nodes match the run checklist
    (same steps, same order), and validates the result with orchestrating-agent-work's validate_manifest.py
    when that skill is installed. The graph is the contract; one agent in one session runs it step by step.

Layer: Tooling / Skill Script (building-oracle-forms-apps)

Usage Examples:
    python3 plan_app.py --app-dir "$OFW_WORK_DIR/apps/demo" --code demo --out "$OFW_WORK_DIR/apps/demo/run/graph.json"

CLI Arguments:
    --app-dir    App folder (from new_app.py).
    --code       App code.
    --out        Where to write the manifest.
    --repo-root  Repository root (default: found from this script).
    --work-dir   Work folder (default: OFW_WORK_DIR or <app-dir>/work).
    --validator  Path to validate_manifest.py (default: ~/.claude/skills/orchestrating-agent-work/scripts/).

Output / exit codes:
    0 = written and valid (or written with --no-validate, said so). 1 = validator missing without --no-validate. 1 = mismatch with the checklist or the
    validator rejected it. 2 = bad input.
"""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
SKILL = HERE.parent.parent
REPO = next(p for p in HERE.parents if (p / "plugins/oracle-forms").exists())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("Layer:")[0])
    ap.add_argument("--app-dir", required=True)
    ap.add_argument("--code", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--repo-root", default=str(REPO))
    ap.add_argument("--work-dir")
    ap.add_argument("--no-validate", action="store_true", help="write the manifest without validating it (said in the output)")
    ap.add_argument("--validator", default=str(Path.home() / ".claude/skills/orchestrating-agent-work/scripts/validate_manifest.py"))
    a = ap.parse_args()
    app = Path(a.app_dir).resolve()
    work = a.work_dir or os.environ.get("OFW_WORK_DIR") or str(app / "work")
    sub = {"{app_dir}": str(app), "{code}": a.code, "{run_dir}": str(app / "run"), "{repo_root}": a.repo_root,
           "{work_dir}": work, "{results_dir}": f"{work}/test-results", "{catalogue}": str(app / "rules" / f"{a.code}-rules.json")}
    text = (SKILL / "assets/graphs/new-app.graph.json").read_text()
    for k, v in sub.items():
        text = text.replace(k, v)
    graph = json.loads(text)
    steps = [s["id"] for s in json.loads((SKILL / "assets/run-checklist.json").read_text())["steps"]]
    ids = [n["id"] for n in graph["nodes"]]
    expect = ["owner_approval" if s == "preflight" else s for s in steps]
    if ids != expect:
        print(f"FAIL  graph nodes {ids} differ from the run checklist {expect}")
        sys.exit(1)
    graph["graph_id"] = f"build-{a.code}"
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(graph, indent=1) + "\n")
    print(f"wrote {out} ({len(ids)} nodes)")
    if not Path(a.validator).exists():
        if a.no_validate:
            print("NOT VERIFIED  manifest not validated (--no-validate)")
            return
        print("FAIL  orchestrating-agent-work is not installed, so the manifest is not validated (use --no-validate to accept that)")
        sys.exit(1)
    r = subprocess.run([sys.executable, a.validator, str(out), "--check-approval-none"], capture_output=True, text=True)
    print((r.stdout + r.stderr).strip()[-600:])
    sys.exit(0 if r.returncode == 0 else 1)


if __name__ == "__main__":
    main()
