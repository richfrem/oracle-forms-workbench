#!/usr/bin/env python3
"""
build_component.py (CLI)
=====================================

Purpose:
    Compiles a component made by new_component.py against the Oracle Forms client library
    (frmall.jar), packs the jar with a Forms-style manifest, and draws the PNG preview headless
    (the <Class>Preview program, which needs no Forms classes).

Layer: Tooling / Skill Script (building-forms-java-components)

Usage Examples:
    set -a; source .env; set +a
    python3 build_component.py examples/fel/components/process_bar
    python3 build_component.py <component> --out /tmp/build --no-preview

CLI Arguments:
    component     : Component folder (has component.json and src/).
    --frmall      : frmall.jar (default: $OFW_ORACLE_HOME/forms/java/frmall.jar).
    --out         : Build folder (default: $OFW_WORK_DIR/components/<jar name without .jar>); outside the repo.
    --no-preview  : Skip the PNG preview.

Output / exit codes:
    The jar and preview paths. 0 = built; 1 = javac, jar or the preview failed; 2 = setup problem
    (no JDK 17+, no frmall.jar, bad component folder).

Requirements:
    A JDK 17 or later on PATH (javac, jar, java): frmall.jar of Forms 14c is Java 17 bytecode, so the
    component is compiled with --release 17. frmall.jar from the Oracle Home (compile-time only; the
    Forms client already has it at run time). Python 3.8+ standard library.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import List, Optional


def run(cmd: List[str]) -> int:
    print("$ " + " ".join(cmd))
    return subprocess.run(cmd).returncode


def jdk_release() -> int:
    """Major version of javac on PATH, or 0."""
    if not shutil.which("javac") or not shutil.which("jar"):
        return 0
    out = subprocess.run(["javac", "-version"], capture_output=True, text=True)
    m = re.search(r"javac (\d+)", out.stdout + out.stderr)
    return int(m.group(1)) if m else 0


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Compile, jar and preview a Forms Java component.")
    ap.add_argument("component")
    ap.add_argument("--frmall")
    ap.add_argument("--out")
    ap.add_argument("--no-preview", action="store_true")
    a = ap.parse_args(argv)

    comp = Path(a.component).resolve()
    meta_file = comp / "component.json"
    if not meta_file.is_file():
        print(f"FAIL  {meta_file} not found (make the component with new_component.py)", file=sys.stderr)
        return 2
    meta = json.loads(meta_file.read_text())
    release = int(meta.get("java_release", 17))
    found = jdk_release()
    if found < release:
        print(f"FAIL  need a JDK {release}+ on PATH (javac, jar); found {found or 'none'}", file=sys.stderr)
        return 2
    home = os.environ.get("OFW_ORACLE_HOME", "")
    frmall = Path(a.frmall or (Path(home) / "forms" / "java" / "frmall.jar"))
    if not frmall.is_file():
        print(f"FAIL  frmall.jar not found at {frmall} (load .env or pass --frmall)", file=sys.stderr)
        return 2
    work = os.environ.get("OFW_WORK_DIR")
    if not (a.out or work):
        print("FAIL  set OFW_WORK_DIR (load .env) or pass --out", file=sys.stderr)
        return 2
    out = Path(a.out or Path(work) / "components" / meta["jar"][:-4]).resolve()
    classes = out / "classes"
    if classes.exists():
        shutil.rmtree(classes)
    classes.mkdir(parents=True)

    sources = sorted(str(p) for p in (comp / "src").rglob("*.java"))
    if run(["javac", "--release", str(release), "-Xlint:all,-options,-serial", "-encoding", "UTF-8",
            "-cp", str(frmall), "-d", str(classes)] + sources):
        print("FAIL  javac", file=sys.stderr)
        return 1

    manifest = out / "MANIFEST.MF"
    manifest.write_text("Manifest-Version: 1.0\n"
                        f"Application-Name: {meta['name']}\n"
                        "Permissions: all-permissions\n"
                        "Codebase: *\n"
                        f"Implementation-Title: {meta['class']}\n"
                        "Created-By: building-forms-java-components\n")
    jar = out / meta["jar"]
    if jar.exists():
        jar.unlink()
    if run(["jar", "--create", "--file", str(jar), "--manifest", str(manifest), "-C", str(classes), "."]):
        print("FAIL  jar", file=sys.stderr)
        return 1
    print(f"jar     {jar} ({jar.stat().st_size} bytes)")

    if not a.no_preview:
        pv = meta["preview"]
        png = out / f"{meta['jar'][:-4]}-preview.png"
        if run(["java", "-Djava.awt.headless=true", "-cp", str(classes), meta["preview_class"], str(png),
                str(pv["width"]), str(pv["height"])] + pv["cases"]):
            print("FAIL  preview", file=sys.stderr)
            return 1
        print(f"preview {png}")
    print(f"next: python3 {Path(__file__).parent / 'deploy_component.py'} {a.component} --config <section>")
    return 0


if __name__ == "__main__":
    sys.exit(main())
