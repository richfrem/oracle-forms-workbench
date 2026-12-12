#!/usr/bin/env python3
"""
personalise_components.py (CLI)
=====================================

Purpose:
    The component factory's templates carry sample text from another app (loan stages, an office name). This rewrites
    the new app's component.json files (page-header and process-bar) so the preview pictures and the documented examples
    use the app's own title, roles and lifecycle stages. Run once, right after the factory creates the components.

Layer: Tooling / Skill Script (building-oracle-forms-apps)

Usage Examples:
    python3 personalise_components.py "$APP/model.json" "$APP/components"

CLI Arguments:
    model_json   model.json from new_app.py.
    components   Folder holding one folder per component (each with a component.json).

Output / exit codes:
    One line per file changed. 0 = done, 2 = bad input.
"""

import json
import sys
from pathlib import Path


def label(text: str) -> str:
    return text.replace("_", " ").capitalize()


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2 or not Path(args[0]).is_file() or not Path(args[1]).is_dir():
        print("usage: personalise_components.py MODEL_JSON COMPONENTS_DIR", file=sys.stderr)
        return 2
    m = json.loads(Path(args[0]).read_text())
    stages = [label(s) for s in m["statuses"]]
    out_of = {t["from"] for t in m["transitions"] if t["from"]}
    side = [label(s) for s in m["statuses"] if s not in out_of][:-1]       # side exits such as Rejected
    main_stages = [s for s in stages if s not in side]
    n = len(main_stages)
    cases = ["|".join(main_stages) + ";" + "|".join(["current"] + ["todo"] * (n - 1))]
    if n > 2:
        cases.append("|".join(main_stages) + ";" + "|".join(["done"] * (n // 2) + ["current"] + ["todo"] * (n - n // 2 - 1)))
    cases.append("|".join(main_stages) + ";" + "|".join(["done"] * (n - 1) + ["success"]))
    if side:
        cases.append("|".join(main_stages[:-1] + [side[0]]) + ";" + "|".join(["done"] * (n - 1) + ["danger"]))
    role = label(m["roles"][0]["code"]) if m.get("roles") else "User"
    account = (m["roles"][0]["accounts"][0] if m.get("roles") else "user").upper()
    user_text = f"{account}  |  {role}"
    for f in sorted(Path(args[1]).glob("*/component.json")):
        d = json.loads(f.read_text())
        if d.get("kind") == "process-bar":
            d["preview"]["cases"] = cases
            for p in d["properties"]:
                if p["name"] == "STAGES":
                    p["example"] = "|".join(main_stages)
                if p["name"] == "STATES":
                    p["example"] = cases[0].split(";")[1]
                if p["name"] == "DESCRIPTION":
                    p["example"] = "; ".join(f"{s}: {'current' if i == 0 else 'to do'}" for i, s in enumerate(main_stages))
        elif d.get("kind") == "page-header":
            d["preview"]["cases"] = [f"{m['title']};{user_text}"]
            for p in d["properties"]:
                if p["name"] == "TITLE":
                    p["example"] = m["title"]
                if p["name"] == "USER_TEXT":
                    p["example"] = user_text
                if p["name"] == "DESCRIPTION":
                    p["example"] = f"{m['title']} / {user_text}"
        else:
            continue
        f.write_text(json.dumps(d, indent=2) + "\n")
        print(f"personalised {f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
