#!/usr/bin/env python3
"""
deploy_component.py (CLI)
=====================================

Purpose:
    Deploys a built component to the Forms 14c testbed: copies the jar into <Oracle Home>/forms/java
    (served at /forms/java/), adds the jar to the `archive` of a formsweb.cfg section (creating the
    section from the base FSAL section when missing), backs up whatever it changes, and checks that
    the server hands out the new jar.

Layer: Tooling / Skill Script (building-forms-java-components)

Usage Examples:
    set -a; source .env; set +a
    python3 deploy_component.py examples/fel/components/process_bar --config fel --dry-run
    python3 deploy_component.py examples/fel/components/process_bar --config fel

CLI Arguments:
    component     : Component folder (component.json).
    --config      : formsweb.cfg section the app runs with (FSAL: launch_fsal.py --config <section>).
    --base        : Section to copy baseSAAfile and fsalcheck from when creating one (default: standaloneapp).
    --jar         : Built jar (default: $OFW_WORK_DIR/components/<name>/<jar>).
    --cfg         : formsweb.cfg (default: the AdminServer copy under $OFW_ORACLE_HOME/user_projects).
    --url         : Server base URL for the check (default: http://localhost:7001).
    --dry-run     : Show what would change; change nothing.

Output / exit codes:
    What changed, the backups and the check. 0 = deployed and served; 1 = the server does not serve
    the jar; 2 = setup problem.

Requirements:
    Python 3.8+ standard library. The testbed running (setting-up-oracle-testbed). The Oracle Home is a
    host folder mounted into the Forms container, so files are copied on the host. The Forms servlet
    rereads formsweb.cfg on its next request; no restart is needed for a new section.
"""

import argparse
import json
import os
import re
import shutil
import sys
import time
import urllib.request
from pathlib import Path
from typing import List, Optional

CFG_REL = ("user_projects/domains/base_domain/config/fmwconfig/servers/AdminServer/applications/"
           "formsapp_14.1.2/config/formsweb.cfg")


def sections(text: str) -> List[str]:
    return re.findall(r"^\[([^\]]+)\]\s*$", text, flags=re.M)


def section_body(text: str, name: str) -> Optional[str]:
    m = re.search(r"^\[" + re.escape(name) + r"\]\s*$(.*?)(?=^\[|\Z)", text, flags=re.M | re.S)
    return m.group(1) if m else None


def setting(body: str, key: str) -> Optional[str]:
    m = re.search(r"^" + re.escape(key) + r"=(.*)$", body, flags=re.M)
    return m.group(1).strip() if m else None


def update_cfg(text: str, config: str, base: str, jar: str) -> (str, str):
    """Return (new text, what changed). Adds the jar to [config] archive; creates the section if needed."""
    body = section_body(text, config)
    if body is None:
        base_body = section_body(text, base)
        if base_body is None:
            raise SystemExit(f"FAIL  base section [{base}] not found in formsweb.cfg")
        lines = [f"[{config}]", "# Added by building-forms-java-components: FSAL with custom Java components"]
        for key in ("baseSAAfile", "fsalcheck"):
            val = setting(base_body, key)
            if val is not None:
                lines.append(f"{key}={val}")
        lines.append(f"archive=frmall.jar,{jar}")
        return text.rstrip("\n") + "\n\n" + "\n".join(lines) + "\n", f"added section [{config}]"
    current = setting(body, "archive")
    if current is None:
        new_body = body.rstrip("\n") + f"\narchive=frmall.jar,{jar}\n\n"
        change = f"added archive to [{config}]"
    else:
        jars = [j.strip() for j in current.split(",") if j.strip()]
        if jar in jars:
            return text, f"[{config}] already lists {jar}"
        new_body = re.sub(r"^archive=.*$", "archive=" + ",".join(jars + [jar]), body, count=1, flags=re.M)
        change = f"added {jar} to the archive of [{config}]"
    start = text.index(body, text.index(f"[{config}]"))
    return text[:start] + new_body + text[start + len(body):], change


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Deploy a Forms Java component to the testbed.")
    ap.add_argument("component")
    ap.add_argument("--config", required=True)
    ap.add_argument("--base", default="standaloneapp")
    ap.add_argument("--jar")
    ap.add_argument("--cfg")
    ap.add_argument("--url", default=os.environ.get("OFW_FORMS_URL", "http://localhost:7001"))
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)

    if not re.fullmatch(r"[A-Za-z0-9_]+", a.config):
        print("FAIL  --config must be letters, digits and underscores", file=sys.stderr)
        return 2
    home, work = os.environ.get("OFW_ORACLE_HOME"), os.environ.get("OFW_WORK_DIR")
    if not home or not work:
        print("FAIL  OFW_ORACLE_HOME and OFW_WORK_DIR must be set (load .env)", file=sys.stderr)
        return 2
    meta = json.loads((Path(a.component) / "component.json").read_text())
    jar = Path(a.jar or Path(work) / "components" / meta["jar"][:-4] / meta["jar"])
    if not jar.is_file():
        print(f"FAIL  {jar} not found (run build_component.py first)", file=sys.stderr)
        return 2
    java_dir = Path(home) / "forms" / "java"
    cfg = Path(a.cfg or Path(home) / CFG_REL)
    if not java_dir.is_dir() or not cfg.is_file():
        print(f"FAIL  {java_dir} or {cfg} not found", file=sys.stderr)
        return 2

    text = cfg.read_text()
    new_text, change = update_cfg(text, a.config, a.base, meta["jar"])
    target = java_dir / meta["jar"]
    print(f"jar:  {jar} -> {target}")
    print(f"cfg:  {cfg}: {change}")
    if a.dry_run:
        print("dry run: nothing changed")
        return 0

    backups = Path(work) / "backups"
    backups.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    if target.exists():
        shutil.copy2(target, backups / f"{target.name}.{stamp}")
    shutil.copyfile(jar, target)
    os.chmod(target, 0o644)
    if new_text != text:
        shutil.copy2(cfg, backups / f"formsweb.cfg.{stamp}")
        cfg.write_text(new_text)
        print(f"backup: {backups / ('formsweb.cfg.' + stamp)}")

    url = f"{a.url.rstrip('/')}/forms/java/{meta['jar']}"
    try:
        with urllib.request.urlopen(url, timeout=30) as resp:
            served = resp.read()
    except OSError as exc:
        print(f"FAIL  {url}: {exc}", file=sys.stderr)
        return 1
    if served != target.read_bytes():
        print(f"FAIL  {url} serves {len(served)} bytes, not the new jar ({target.stat().st_size})", file=sys.stderr)
        return 1
    print(f"PASS  {url} serves the new jar ({len(served)} bytes)")
    print(f"run:  launch_fsal.py <form>.fmx --config {a.config}   (compiling-and-running-oracle-forms)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
