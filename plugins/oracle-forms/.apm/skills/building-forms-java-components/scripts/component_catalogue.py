#!/usr/bin/env python3
"""
component_catalogue.py (CLI)
=====================================

Purpose:
    Builds and checks the reusable component catalogue (assets/catalogue.json) from the profile
    specs (assets/specs/) and templates (assets/templates/profiles/), and checks a component's
    Java source against the governance contract: no business rules, database access, or
    authorization decisions.

Layer: Tooling / Skill Script (building-forms-java-components)

Usage Examples:
    python3 component_catalogue.py build            # rewrites assets/catalogue.json
    python3 component_catalogue.py check            # catalogue matches specs & templates
    python3 component_catalogue.py contract components/timeline/src

Output / exit codes:
    0 = ok, 1 = findings, 2 = bad input.
"""
import json
import re
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
SPECS = SKILL / "assets" / "specs"
CAT = SKILL / "assets" / "catalogue.json"
FORBIDDEN = [
    (re.compile(r"\bjava\.sql\.|\bjavax\.sql\.|\bjdbc:|DriverManager|oracle\.jdbc"), "database access"),
    (re.compile(r"\b(isAuthorized|hasRole|checkPermission|authorize\w*|isAllowedFor\w*)\b"), "authorization decision"),
    (re.compile(r"\b(ORA-\d{5}|SESSION_USER|VPD)\b"), "database or security mechanism"),
]


def profiles():
    out = []
    for sp in sorted(SPECS.glob("*.json")):
        d = json.loads(sp.read_text(encoding="utf-8"))
        out.append({
            "name": d.get("name", sp.stem),
            "profile": d.get("profile", ""),
            "summary": d.get("summary", ""),
            "properties": [p["name"] for p in d.get("properties", [])],
            "events": [e.get("name", e) if isinstance(e, dict) else e for e in d.get("events", [])],
            "template_dir": f"assets/templates/profiles/{d.get('profile', '')}",
            "spec_file": f"assets/specs/{sp.name}",
            "status": "template",
            "limitations": "Display only; custom events represent untrusted user intent.",
        })
    return out


def cmd_build():
    entries = profiles()
    CAT.write_text(json.dumps({"schema": "component-catalogue/2", "components": entries}, indent=2) + "\n", encoding="utf-8")
    print(f"catalogue written: {len(entries)} profile spec(s)")
    return 0


def cmd_check():
    bad = 0
    live = profiles()
    for k in live:
        for field in ("profile", "summary", "properties"):
            if not k[field]:
                print(f"FAIL  spec {k['name']}: {field} is empty")
                bad += 1
        tdir = SKILL / k["template_dir"]
        if not tdir.is_dir():
            print(f"FAIL  spec {k['name']}: missing template dir {k['template_dir']}")
            bad += 1
    try:
        have = json.loads(CAT.read_text(encoding="utf-8")).get("components", [])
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
    files = sorted(Path(folder).rglob("*.java")) + sorted(Path(folder).rglob("*.java.j2"))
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
