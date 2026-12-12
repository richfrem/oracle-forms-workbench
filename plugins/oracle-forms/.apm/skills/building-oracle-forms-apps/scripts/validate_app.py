#!/usr/bin/env python3
"""
validate_app.py (CLI)
=====================================

Purpose:
    Checks an app's app.json. --stage interview: the interview produced a case and acceptance criteria.
    --stage spec: the structured spec is complete (assets/app.schema.json) and consistent: transitions use known
    statuses and roles, screens name known roles, every role has an account list or a reason, the rules
    catalogue exists, and sensitive data means synthetic data.

Layer: Tooling / Skill Script (building-oracle-forms-apps)

Usage Examples:
    python3 validate_app.py examples/csc/app.json --stage spec
    python3 validate_app.py examples/demo/app.json --stage interview

CLI Arguments:
    app_json  Path to app.json.
    --stage   interview | spec (default spec).
    --root    Repository root for the catalogue path check (default: the nearest folder with .git).

Output / exit codes:
    0 = valid. 1 = problems (listed). 2 = bad input.
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List

SCHEMA = Path(__file__).resolve().parent.parent / "assets" / "app.schema.json"


def get_path(data: Dict, dotted: str):
    cur = data
    for p in dotted.split("."):
        if not isinstance(cur, dict) or p not in cur:
            return None
        cur = cur[p]
    return cur


def repo_root(start: Path) -> Path:
    for folder in [start, *start.parents]:
        if (folder / ".git").exists():
            return folder
    return Path.cwd()


def check_part(name: str, value, rule: Dict, problems: List[str]) -> None:
    if value is None:
        problems.append(f"{name}: missing")
        return
    want = {"object": dict, "list": list, "string": str}[rule["type"]]
    if not isinstance(value, want):
        problems.append(f"{name}: must be a {rule['type']}")
        return
    if rule["type"] == "object":
        problems += [f"{name}.{k}: missing" for k in rule.get("required", []) if k not in value or value[k] in (None, "", [])]
    if rule["type"] == "list":
        if len(value) < rule.get("min", 0):
            problems.append(f"{name}: needs at least {rule['min']} item(s)")
        item = rule.get("item")
        for i, it in enumerate(value):
            if item:
                check_part(f"{name}[{i}]", it, item, problems)


def validate(app: Dict, stage: str, root: Path, app_dir: Path = None, need_catalogue: bool = True) -> List[str]:
    schema = json.loads(SCHEMA.read_text())
    problems: List[str] = []
    if stage == "interview":
        for path in schema["interview"]["required_paths"]:
            if get_path(app, path) in (None, "", []):
                problems.append(f"{path}: missing")
        return problems
    for name, rule in schema["spec"].items():
        check_part(name, app.get(name), rule, problems)
    if problems:
        return problems
    code = app["identity"]["code"]
    if not re.fullmatch(r"[a-z][a-z0-9]{2,7}", code):
        problems.append("identity.code: 3 to 8 lowercase letters or digits, starting with a letter")
    roles = {r["code"] for r in app["roles"]}
    statuses = set(app["lifecycle"]["statuses"])
    for t in app["lifecycle"]["transitions"]:
        if t.get("from") is not None and t["from"] not in statuses:
            problems.append(f"transition '{t.get('action')}': unknown from status {t['from']}")
        if t.get("to") not in statuses:
            problems.append(f"transition '{t.get('action')}': unknown to status {t.get('to')}")
        if t.get("actor") not in roles:
            problems.append(f"transition '{t.get('action')}': unknown actor role {t.get('actor')}")
    for s in app["screens"]:
        problems += [f"screen {s['code']}: unknown role {r}" for r in s["roles"] if r not in roles]
    reached = {t["to"] for t in app["lifecycle"]["transitions"]}
    problems += [f"status {s} is never reached by a transition" for s in statuses if s not in reached]
    for t in app["lifecycle"]["transitions"]:
        for i in t.get("inputs", []):
            if not (isinstance(i, str) and i.strip("*").split(":")[0]) and not (isinstance(i, dict) and i.get("name")):
                problems.append(f"transition '{t.get('action')}': an input needs a name (a string 'name[:type]' or an object with name)")
    catalogue = Path(app["rules"]["catalogue"])
    here = app_dir or root
    if need_catalogue and not any(c.is_file() for c in ([catalogue] if catalogue.is_absolute() else [root / catalogue, here / catalogue])):
        problems.append(f"rules.catalogue: {catalogue} not found")
    sens = app["data"]["sensitive"]
    sens = sens.strip().lower() in ("yes", "y", "true") if isinstance(sens, str) else bool(sens)
    if sens and app["data"]["source"] != "synthetic":
        problems.append("data: sensitive data must use synthetic data (data.source = synthetic)")
    return problems


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Validate app.json.")
    ap.add_argument("app_json"); ap.add_argument("--stage", choices=["interview", "spec"], default="spec")
    ap.add_argument("--root")
    ap.add_argument("--no-catalogue", action="store_true", help="do not require the rules catalogue yet (spec shown before the rules are written)")
    a = ap.parse_args(argv)
    path = Path(a.app_json)
    if not path.is_file():
        print(f"FAIL  {path} not found", file=sys.stderr)
        return 2
    problems = validate(json.loads(path.read_text()), a.stage, Path(a.root) if a.root else repo_root(path.resolve().parent), path.resolve().parent, not a.no_catalogue)
    for p in problems:
        print(f"FAIL  {p}")
    print(f"APP OK ({a.stage})" if not problems else f"APP INVALID ({len(problems)} problem(s))")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
