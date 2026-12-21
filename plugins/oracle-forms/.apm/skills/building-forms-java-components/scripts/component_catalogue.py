#!/usr/bin/env python3
"""
component_catalogue.py (CLI)
=====================================

Purpose:
    Builds and checks the reusable component catalogue (assets/catalogue.json) from the kind templates, and
    checks a component's Java source against the governance contract: a reusable component must not hold
    application business rules, database access or authorization decisions, and each kind must declare
    properties, events and a preview. Run `build` after a template changes and `check` in CI; run
    `contract` on a generated or hand-written component before it is deployed.

Layer: Tooling / Skill Script (building-forms-java-components)

Usage Examples:
    python3 component_catalogue.py build            # rewrites assets/catalogue.json
    python3 component_catalogue.py check            # catalogue matches the templates; each kind complete
    python3 component_catalogue.py contract components/side_nav/src

Output / exit codes:
    0 = ok, 1 = findings, 2 = bad input.
"""
import json
import re
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
TPL = SKILL / "assets" / "templates"
CAT = SKILL / "assets" / "catalogue.json"
FORBIDDEN = [
    (re.compile(r"\bjava\.sql\.|\bjavax\.sql\.|\bjdbc:|DriverManager|oracle\.jdbc"), "database access"),
    (re.compile(r"\b(isAuthorized|hasRole|checkPermission|authorize\w*|isAllowedFor\w*)\b"), "authorization decision"),
    (re.compile(r"\b(ORA-\d{5}|SESSION_USER|VPD)\b"), "database or security mechanism"),
]


def kinds():
    out = []
    for kj in sorted(TPL.glob("*/kind.json")):
        d = json.loads(kj.read_text())
        out.append({
            "kind": d.get("kind", kj.parent.name),
            "profile": d.get("profile", "lightweight"),
            "summary": d.get("summary", ""),
            "properties": [p["name"] for p in d.get("properties", [])],
            "events": [e.get("name", e) if isinstance(e, dict) else e for e in d.get("events", [])],
            "preview_examples": d.get("preview", {}).get("cases", []) if isinstance(d.get("preview"), dict) else [],
            "template_dir": f"assets/templates/{kj.parent.name}",
            "status": "template",
            "limitations": "Display only; keyboard and fallback behaviour per kind.json and how-java-components-work.md",
        })
    return out


def cmd_build():
    CAT.write_text(json.dumps({"schema": "component-catalogue/1", "components": kinds()}, indent=2) + "\n")
    print(f"catalogue written: {len(kinds())} kind(s)")
    return 0


def cmd_check():
    bad = 0
    live = kinds()
    for k in live:
        for field in ("summary", "properties", "events"):
            if not k[field]:
                print(f"FAIL  kind {k['kind']}: {field} is empty")
                bad += 1
    try:
        have = json.loads(CAT.read_text()).get("components", [])
    except (OSError, ValueError):
        print("FAIL  assets/catalogue.json missing or invalid: run `build`")
        return 1
    if have != live:
        print("FAIL  assets/catalogue.json is stale: run `build`")
        bad += 1
    print("CATALOGUE OK" if not bad else f"CATALOGUE: {bad} finding(s)")
    return 1 if bad else 0


def cmd_contract(folder):
    bad = 0
    files = (sorted(Path(folder).rglob("*.java"))
             + sorted(Path(folder).rglob("*.java.tmpl"))
             + sorted(Path(folder).rglob("*.java.j2")))
    if not files:
        print(f"ERROR no Java sources under {folder}")
        return 2
    for f in files:
        for n, line in enumerate(f.read_text(errors="replace").splitlines(), 1):
            code = re.sub(r"//.*|/\*.*?\*/", "", line)
            for rx, what in FORBIDDEN:
                if rx.search(code):
                    print(f"FAIL  {f.name}:{n}: {what} in a reusable component: {line.strip()[:90]}")
                    bad += 1
    print("COMPONENT CONTRACT OK" if not bad else f"COMPONENT CONTRACT: {bad} finding(s)")
    return 1 if bad else 0


def main(a):
    if a[:1] == ["build"]:
        return cmd_build()
    if a[:1] == ["check"]:
        return cmd_check()
    if a[:1] == ["contract"] and len(a) == 2:
        return cmd_contract(a[1])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
