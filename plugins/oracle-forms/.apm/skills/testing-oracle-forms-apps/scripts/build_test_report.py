#!/usr/bin/env python3
"""
build_test_report.py (CLI)
=====================================

Purpose:
    Merge the results of every way this skill runs tests into one HTML page for people: scenario runs
    (run_scenario.py --json-out), Robot Framework on the host and in the container (output.xml), and
    screenshots. Fills assets/templates/test-report.html (string.Template; standard library only).

Layer: Tooling / Skill Script (testing-oracle-forms-apps)

Usage Examples:
    python3 build_test_report.py --scenarios <dir-or-json> --robot container=<results>/output.xml \\
        --screenshots <results>/screenshots --out <work>/test-report/index.html
    python3 build_test_report.py --robot host=<work>/robot-results/output.xml --out report.html --link-images

CLI Arguments:
    --scenarios PATH     : A scenario result JSON file or a folder of them (repeatable).
    --robot [LABEL=]PATH : A Robot Framework output.xml (repeatable); LABEL names the runner (default: robot).
    --results PATH       : An app's own results JSON, {"suite", "results": [{"name", "rules", "passed", "detail"}]}
                           (repeatable), e.g. a database test suite (examples/csc/tests/db_tests.py --json).
    --screenshots DIR    : PNG folder(s) to show (repeatable).
    --title TEXT         : Page title (default: "Oracle Forms test results").
    --out FILE           : HTML file to write (put it outside the repository, e.g. under OFW_WORK_DIR).
    --link-images        : Link screenshots by path instead of embedding them (smaller file, not portable).

Output / exit codes:
    Writes the HTML and prints its path and the totals. 0 = written (even if tests failed); 2 = no input.
"""

import argparse
import base64
import html
import json
import os
import re
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from string import Template
from typing import Dict, List, Optional

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE.parent / "assets" / "templates" / "test-report.html"
E = html.escape


def load_scenarios(paths: List[str]) -> List[Dict]:
    """Scenario results written by run_scenario.py --json-out."""
    files: List[Path] = []
    for p in map(Path, paths):
        files += sorted(p.glob("*.json")) if p.is_dir() else [p]
    tests = []
    for f in files:
        d = json.loads(f.read_text())
        if d.get("kind") != "scenario":
            continue
        tests.append({"runner": "scenario", "name": d["name"], "status": d["status"], "story": d.get("story", []),
                      "message": next((s["actual"] for s in d["steps"] if s["status"] == "FAIL"), ""),
                      "checks": d["steps"], "source": f.name, "images": []})
    return tests


def load_results(paths: List[str]) -> List[Dict]:
    """Results JSON written by an app's own suite (database tests); rule IDs become the story."""
    tests = []
    for f in map(Path, paths):
        d = json.loads(f.read_text())
        for r in d.get("results", []):
            status = "PASS" if r.get("passed") else "FAIL"
            rules = ", ".join(r.get("rules", []))
            tests.append({"runner": d.get("suite", "results"), "name": r["name"], "status": status,
                          "story": [f"Rules: {rules}"] if rules else [], "message": r.get("detail", ""),
                          "checks": [{"status": status, "step": r["name"], "expected": rules, "actual": r.get("detail", "")}],
                          "source": f.name, "images": []})
    return tests


def load_robot(spec: str) -> List[Dict]:
    """Tests from a Robot Framework output.xml (RF 7 schema): status, message, documentation, images."""
    label, _, path = spec.rpartition("=") if "=" in spec else ("robot", "", spec)
    root = ET.parse(path).getroot()
    base = Path(path).parent
    tests = []
    for suite in root.iter("suite"):
        for t in suite.findall("test"):
            st = t.find("status")
            doc = (t.findtext("doc") or "").strip()
            checks = []
            for kw in t.iter("kw"):
                ks = kw.find("status")
                if kw.get("type") in ("SETUP", "TEARDOWN") or ks is None:
                    continue
                if kw in list(t):  # top-level keywords only: the business steps
                    args = [a.text or "" for a in kw.findall("arg")]
                    checks.append({"status": ks.get("status"), "step": " ".join([kw.get("name", "")] + args),
                                   "expected": "", "actual": ks.text or ""})
            images = []
            for msg in t.iter("msg"):
                if msg.get("html") == "true":
                    for src in re.findall(r'<img src="([^"]+)"', msg.text or ""):
                        p = base / src
                        if p.suffix.lower() == ".png" and p.exists():
                            images.append(p)
            tests.append({"runner": label, "name": f"{suite.get('name')} / {t.get('name')}",
                          "status": st.get("status") if st is not None else "NOT_RUN",
                          "story": [doc] if doc else [], "message": (st.text or "") if st is not None else "",
                          "checks": checks, "source": Path(path).name, "images": images})
    return tests


def image_tag(path: Path, link: bool, out_dir: Path) -> str:
    if link:
        src = os.path.relpath(path, out_dir)
    else:
        src = "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()
    return f'<figure><img src="{E(src)}" alt="{E(path.stem)}"><figcaption>{E(path.name)}</figcaption></figure>'


def render(tests: List[Dict], shots: List[Path], title: str, sources: int, out: Path, link: bool) -> str:
    total = len(tests)
    passed = sum(t["status"] == "PASS" for t in tests)
    failed = sum(t["status"] == "FAIL" for t in tests)
    checks = sum(len(t["checks"]) for t in tests)
    cards = "".join(f'<div class="card {c}"><b>{n}</b>{E(lbl)}</div>' for n, lbl, c in [
        (total, "tests", ""), (passed, "passed", "pass"), (failed, "failed", "fail" if failed else ""),
        (checks, "checks and steps", ""), (len(shots), "screenshots", "")])
    rows = "".join(
        f'<tr data-status="{E(t["status"])}" data-runner="{E(t["runner"])}" '
        f'data-text="{E((t["name"] + " " + " ".join(t["story"]) + " " + t["message"]).lower())}"><td><span class="tag {E(t["status"])}">{E(t["status"])}</span></td><td>{E(t["runner"])}</td>'
        f'<td>{E(t["name"])}</td><td>{sum(c["status"] == "PASS" for c in t["checks"])}/{len(t["checks"])}</td>'
        f'<td>{E(t["message"][:200])}</td></tr>' for t in tests)
    details = []
    for t in tests:
        story = "".join(f"<div>{E(s)}</div>" for s in t["story"])
        steps = "".join(
            f'<tr><td><span class="tag {E(c["status"] or "")}">{E(c["status"] or "")}</span></td><td>{E(c["step"])}</td>'
            f'<td><code>{E(c["expected"])}</code></td><td>{E(str(c["actual"])[:300])}</td></tr>' for c in t["checks"])
        imgs = "".join(image_tag(p, link, out.parent) for p in t["images"])
        details.append(f'<details data-status="{E(t["status"])}" data-runner="{E(t["runner"])}" '
                       f'data-text="{E((t["name"] + " " + " ".join(t["story"]) + " " + t["message"]).lower())}"'
                       f'{" open" if t["status"] == "FAIL" else ""}><summary>'
                       f'<span class="tag {E(t["status"])}">{E(t["status"])}</span> {E(t["name"])} '
                       f'<span class="muted">({E(t["runner"])}, {E(t["source"])})</span></summary>'
                       f'<div class="story">{story}</div><table><tr><th>Status</th><th>Step</th><th>Expected</th>'
                       f'<th>Actual</th></tr>{steps}</table>{imgs}</details>')
    screens = "".join(image_tag(p, link, out.parent) for p in shots) or '<p class="muted">No screenshots.</p>'
    return Template(TEMPLATE.read_text()).substitute(
        title=E(title), generated=time.strftime("%Y-%m-%d %H:%M"), source_count=sources,
        cards=cards, rows=rows, details="".join(details), screens=screens, total=total,
        runner_options="".join(f'<option>{E(r)}</option>' for r in sorted({t["runner"] for t in tests})))


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Build one HTML page from scenario and Robot Framework results.")
    ap.add_argument("--scenarios", action="append", default=[])
    ap.add_argument("--robot", action="append", default=[])
    ap.add_argument("--results", action="append", default=[])
    ap.add_argument("--screenshots", action="append", default=[])
    ap.add_argument("--title", default="Oracle Forms test results")
    ap.add_argument("--out", required=True)
    ap.add_argument("--link-images", action="store_true")
    args = ap.parse_args(argv)
    tests = load_scenarios(args.scenarios) + load_results(args.results)
    for spec in args.robot:
        tests += load_robot(spec)
    shots = [p for d in args.screenshots for p in sorted(Path(d).glob("*.png"))]
    if not tests and not shots:
        print("FAIL  no results given (--scenarios, --results, --robot or --screenshots)", file=sys.stderr)
        return 2
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(tests, shots, args.title, len(args.scenarios) + len(args.results) + len(args.robot), out, args.link_images))
    print(f"wrote {out}: {len(tests)} tests, {sum(t['status'] == 'PASS' for t in tests)} passed, "
          f"{sum(t['status'] == 'FAIL' for t in tests)} failed, {len(shots)} screenshots")
    return 0


if __name__ == "__main__":
    sys.exit(main())
