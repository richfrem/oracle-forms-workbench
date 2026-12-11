#!/usr/bin/env python3
"""
lint_forms.py (CLI)
=====================================

Purpose:
    Static checks on generated Forms XML, run before any compile or screen: the mistakes the first visible runs
    found, caught in seconds. Reports: a bare COMMIT or ROLLBACK in form code (a form commit raises FRM-40401;
    a rollback clears the form; use FORMS_DDL), a database block whose items are all Display Items (cannot be
    entered: GO_BLOCK fails), code that hides items of a block it also enters (FRM-40106), a SET_ITEM_PROPERTY on
    DISPLAYED/VISIBLE before the cursor has left the item (FRM-41016: GO_ITEM to a visible item first), and
    bean items with no ImplementationClass.

Layer: Tooling / Skill Script (building-oracle-forms-apps)

Usage Examples:
    python3 lint_forms.py "$OFW_WORK_DIR/demo/src"/*.xml

CLI Arguments:
    xml  One or more Forms XML files.

Output / exit codes:
    One FAIL line per finding (file, rule, where) and a summary. 0 = clean, 1 = findings, 2 = bad input.
"""

import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

NS = "{http://xmlns.oracle.com/Forms}"
BARE = re.compile(r"(?<![\w'(.])(COMMIT|ROLLBACK)\s*;", re.I)


def code_of(e):
    return (e.get("TriggerText") or "") + "\n" + (e.get("ProgramUnitText") or "") + "\n" + (e.get("MenuItemCode") or "")


def lint(path: Path):
    root = ET.parse(path).getroot()
    out = []
    for e in root.iter():
        text = code_of(e)
        if BARE.search(re.sub(r"--[^\n]*", "", text)):
            out.append(f"{path.name}: bare COMMIT/ROLLBACK in {e.get('Name')}: use FORMS_DDL('COMMIT') / FORMS_DDL('ROLLBACK')")
    all_code = "\n".join(code_of(e) for e in root.iter())
    for b in root.iter(NS + "Block"):
        items = [i for i in b if i.tag == NS + "Item"]
        if b.get("DatabaseBlock") == "true" and items and all(i.get("ItemType") == "Display Item" for i in items):
            out.append(f"{path.name}: database block {b.get('Name')} has only Display Items (cannot be entered; use read-only Text Items)")
        name = b.get("Name")
        if re.search(rf"GO_BLOCK\('{name}'\)", all_code) and re.search(rf"SET_ITEM_PROPERTY\('{name}\.\w+', *(VISIBLE|DISPLAYED), *(PROPERTY_FALSE|CASE)", all_code):
            out.append(f"{path.name}: code hides items of block {name} and also enters it (FRM-40106 when all are hidden); keep them visible")
    for u in root.iter(NS + "ProgramUnit"):
        t = re.sub(r"--[^\n]*", "", u.get("ProgramUnitText") or "")
        m = re.search(r"SET_ITEM_PROPERTY\([^;]*?(VISIBLE|DISPLAYED)", t)
        if m and "GO_ITEM(" not in t[:m.start()]:
            out.append(f"{path.name}: {u.get('Name')} sets VISIBLE before moving the cursor with GO_ITEM (FRM-41016)")
    for i in root.iter(NS + "Item"):
        if i.get("ItemType") == "Bean Area" and not i.get("ImplementationClass"):
            out.append(f"{path.name}: bean item {i.get('Name')} has no ImplementationClass")
    return out


def main() -> None:
    files = [Path(a) for a in sys.argv[1:]]
    if not files or not all(f.is_file() for f in files):
        print("usage: lint_forms.py FORM.xml [...]")
        sys.exit(2)
    found = [f for p in files for f in lint(p)]
    for f in found:
        print("FAIL  " + f)
    print(f"{'LINT FAIL' if found else 'LINT OK'}  {len(files)} file(s), {len(found)} finding(s)")
    sys.exit(1 if found else 0)


if __name__ == "__main__":
    main()
