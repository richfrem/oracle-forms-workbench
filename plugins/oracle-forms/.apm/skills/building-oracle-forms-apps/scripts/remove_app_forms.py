#!/usr/bin/env python3
"""
remove_app_forms.py (CLI)
=====================================

Purpose:
    Removes what an app's forms build added to the Forms 14c Oracle Home: the compiled forms folder
    forms_apps/<code>, the jars <code>_*.jar in forms/java, and the [<code>] section of formsweb.cfg (backed up
    first). Touches nothing else. Pair it with the app's sql/00_uninstall.sql, then run snapshot_diff.py.

Layer: Tooling / Skill Script (building-oracle-forms-apps)

Usage Examples:
    python3 remove_app_forms.py --code dmo [--dry-run]

CLI Arguments:
    --code     App code (3 to 8 lowercase letters or digits).
    --dry-run  Print what would be removed.

Output / exit codes:
    One line per item removed or already absent. 0 = done, 2 = bad input or OFW_ORACLE_HOME not set (load .env).
    Never starts or stops a container; WebLogic rereads formsweb.cfg on the next request.
"""

import argparse
import os
import re
import shutil
import sys
import time
from pathlib import Path

CFG_REL = ("user_projects/domains/base_domain/config/fmwconfig/servers/AdminServer/applications/"
           "formsapp_14.1.2/config/formsweb.cfg")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("Layer:")[0])
    ap.add_argument("--code", required=True)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    home, work = os.environ.get("OFW_ORACLE_HOME"), os.environ.get("OFW_WORK_DIR")
    if not re.fullmatch(r"[a-z][a-z0-9]{2,7}", a.code) or not home or not work:
        print("FAIL  need a valid --code and OFW_ORACLE_HOME / OFW_WORK_DIR (load .env)")
        sys.exit(2)
    home_p = Path(home)
    todo = [("forms folder", home_p / "forms_apps" / a.code)] + [
        (f"jar {j.name}", j) for j in sorted((home_p / "forms/java").glob(f"{a.code}_*.jar"))]
    for what, path in todo:
        if path.exists():
            print(f"{'would remove' if a.dry_run else 'removed'}  {what}: {path}")
            if not a.dry_run:
                shutil.rmtree(path) if path.is_dir() else path.unlink()
        else:
            print(f"absent   {what}")
    cfg = home_p / CFG_REL
    text = cfg.read_text() if cfg.exists() else ""
    pat = re.compile(r"\n*^\[" + re.escape(a.code) + r"\]\s*$.*?(?=^\[|\Z)", re.M | re.S)
    if pat.search(text):
        print(f"{'would remove' if a.dry_run else 'removed'}  formsweb.cfg section [{a.code}]")
        if not a.dry_run:
            backup = Path(work) / "backups" / f"formsweb.cfg.{time.strftime('%Y%m%d-%H%M%S')}"
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(cfg, backup)
            cfg.write_text(pat.sub("\n", text).rstrip("\n") + "\n")
            print(f"backup   {backup}")
    else:
        print(f"absent   formsweb.cfg section [{a.code}]")


if __name__ == "__main__":
    main()
