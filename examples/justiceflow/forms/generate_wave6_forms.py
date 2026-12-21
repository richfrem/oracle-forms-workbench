#!/usr/bin/env python3
"""
generate_wave6_forms.py (CLI)
=============================

Purpose:
    Generate the JusticeFlow Wave 6 Forms XML (court, operations and administration workspaces):
    JF_REGISTRY, JF_CALENDAR, JF_HEARING, JF_DOCUMENTS, JF_RECORDS, JF_ACCESS_ADMIN, JF_AUDIT, JF_REPORTS.
    Each workspace lives in its own module w6_<name>.py exposing build(theme_vas) and FORM_FILE, so
    work orders own disjoint files. Modules that are not written yet are skipped with a notice.

Usage Examples:
    python3 examples/justiceflow/forms/generate_wave6_forms.py --theme "$W/theme/bcds_theme_olb.xml" --out "$W/src"

Output:
    jf_<name>_fmb.xml per module under --out (outside the repository). Pure ASCII.
"""

import argparse
import importlib
import sys
from pathlib import Path
from typing import List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate_wave5_forms import theme_visual_attributes, write_xml  # noqa: E402

MODULES = [
    "w6_registry", "w6_calendar", "w6_hearing", "w6_documents",
    "w6_records", "w6_access_admin", "w6_audit", "w6_reports",
    "w6_police", "w6_intake", "w6_assessment", "w6_review",
]


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Generate the JusticeFlow Wave 6 Forms XML.")
    ap.add_argument("--theme", required=True, help="bcds_theme_olb.xml")
    ap.add_argument("--out", required=True, help="Output directory (outside repository)")
    ap.add_argument("--only", default="", help="Comma list of module names to build (default all present)")
    args = ap.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    vas = theme_visual_attributes(Path(args.theme))
    only = {x.strip() for x in args.only.split(",") if x.strip()}
    built = 0
    for name in MODULES:
        if only and name not in only:
            continue
        if not (Path(__file__).resolve().parent / f"{name}.py").exists():
            print(f"SKIP  {name} (module not written yet)")
            continue
        mod = importlib.import_module(name)
        write_xml(mod.build(vas), out / mod.FORM_FILE)
        built += 1
    print(f"OK    Wave 6 forms generated: {built}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
