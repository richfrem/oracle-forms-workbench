#!/usr/bin/env python3
"""
check_ui_design.py (CLI)
=====================================

Purpose:
    Deterministic gate for the UI design standard. `checklist` validates a filled assets/ui-design-checklist.json
    for one screen (persona, task, pattern, states, lint, desktop evidence, keyboard path, business wording).
    `component` validates a filled component decision (every section answered, a decision stated, a native
    fallback named). It checks that the design work was done and recorded; it cannot judge visual quality.

Layer: Tooling / Skill Script (building-oracle-forms-apps)

Usage Examples:
    python3 check_ui_design.py checklist docs/ui/registry.json
    python3 check_ui_design.py checklist docs/ui/registry.json --stage design     # before build: no evidence needed yet
    python3 check_ui_design.py component docs/ui/component-calendar.md

Output / exit codes:
    0 = complete for the stage, 1 = findings, 2 = bad input.
"""
import json
import re
import sys
from pathlib import Path

LEVELS = {"native", "shared-native", "existing-component", "new-component"}
SECTIONS = ["Business usability requirement", "Native Forms alternatives considered",
            "Existing catalogue components considered", "Expected reuse across applications",
            "Maintenance and deployment cost", "Native fallback",
            "Accessibility and keyboard interaction", "Testing and configuration contract", "Decision"]


def cmd_checklist(path, stage):
    try:
        c = json.loads(Path(path).read_text())
    except (OSError, ValueError) as e:
        print(f"ERROR {e}")
        return 2
    out = []
    for k in ("screen", "task", "pattern"):
        if not str(c.get(k, "")).strip():
            out.append(f"{k} is empty")
    if not c.get("personas"):
        out.append("personas is empty")
    if c.get("hierarchy_level") not in LEVELS:
        out.append(f"hierarchy_level must be one of {sorted(LEVELS)}")
    if c.get("hierarchy_level") in ("existing-component", "new-component") and not c.get("component_decision_file"):
        out.append("a component level needs component_decision_file")
    st = c.get("states") or {}
    for k in ("empty", "denied", "conflict"):
        if not str(st.get(k, "")).strip():
            out.append(f"states.{k} message missing")
    if stage in ("build", "verify"):
        if not c.get("business_wording_only"):
            out.append("business_wording_only is not confirmed")
        if not c.get("layout_lint_clean"):
            out.append("layout_lint_clean is false")
    if stage == "verify":
        if not c.get("desktop_screenshot"):
            out.append("no desktop screenshot recorded (headless alone is not enough)")
        if len(c.get("environments_recorded", [])) < 2:
            out.append("environments_recorded needs both headless and desktop records")
        if not c.get("keyboard_path_checked"):
            out.append("keyboard_path_checked is false")
    for x in out:
        print("FAIL  " + x)
    print(f"UI CHECKLIST OK ({stage})" if not out else f"UI CHECKLIST: {len(out)} finding(s) ({stage})")
    return 1 if out else 0


def cmd_component(path):
    try:
        t = Path(path).read_text()
    except OSError as e:
        print(f"ERROR {e}")
        return 2
    out = []
    for s in SECTIONS:
        m = re.search(r"\*\*" + re.escape(s) + r":\*\*\s*(.*)", t)
        v = (m.group(1).strip() if m else "")
        if not v:
            out.append(f"section '{s}' missing or empty")
    m = re.search(r"\*\*Decision:\*\*\s*(.*)", t)
    if m and "|" in m.group(1):
        out.append("Decision still lists all options: choose one")
    for x in out:
        print("FAIL  " + x)
    print("COMPONENT DECISION OK" if not out else f"COMPONENT DECISION: {len(out)} finding(s)")
    return 1 if out else 0


def main(a):
    if len(a) >= 2 and a[0] == "checklist":
        stage = a[a.index("--stage") + 1] if "--stage" in a else "verify"
        if stage not in ("design", "build", "verify"):
            return 2
        return cmd_checklist(a[1], stage)
    if len(a) == 2 and a[0] == "component":
        return cmd_component(a[1])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
