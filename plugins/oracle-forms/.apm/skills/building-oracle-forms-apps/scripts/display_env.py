#!/usr/bin/env python3
"""
display_env.py (CLI)
=====================================

Purpose:
    Records the display environment a Forms screenshot or visual test was taken in, so a headless (Xvfb)
    capture and a desktop (macOS/Windows FSAL) capture are never compared or accepted as the same thing.
    It records facts only: host OS, physical resolution, scaling reported by the OS, the headless screen
    geometry you pass, and the form window size you pass. It does not take screenshots and it does not
    change any OS setting (no Screen Recording or Accessibility access is needed).

Layer: Tooling / Skill Script (building-oracle-forms-apps)

Usage Examples:
    python3 display_env.py record --kind desktop --window 1280x800 --out "$OFW_WORK_DIR/app/env-desktop.json"
    python3 display_env.py record --kind headless --screen 1280x800x24 --window 1280x800 --out env-headless.json
    python3 display_env.py compare env-headless.json env-desktop.json

Output / exit codes:
    record: writes JSON, exit 0. compare: prints each differing field and the verdict
    "NOT COMPARABLE: do not accept desktop quality from headless evidence" when scale, resolution or
    kind differ; exit 1 when they differ, 0 when identical, 2 bad input.
"""
import json
import platform
import re
import subprocess
import sys
from pathlib import Path


def host_display():
    d = {"os": platform.system(), "os_release": platform.release()}
    if platform.system() == "Darwin":
        try:
            t = subprocess.run(["system_profiler", "SPDisplaysDataType"], capture_output=True, text=True, timeout=20).stdout
            m = re.search(r"Resolution:\s*(\d+)\s*x\s*(\d+)(\s*Retina)?", t)
            if m:
                d["physical_resolution"] = f"{m.group(1)}x{m.group(2)}"
                d["retina"] = bool(m.group(3))
            s = re.search(r"UI Looks like:\s*(\d+)\s*x\s*(\d+)", t)
            if s:
                d["ui_looks_like"] = f"{s.group(1)}x{s.group(2)}"
        except (OSError, subprocess.TimeoutExpired):
            d["note"] = "system_profiler unavailable"
    return d


def cmd_record(a):
    o = {"kind": None, "window": None, "screen": None, "out": None}
    i = 0
    while i < len(a):
        k = a[i][2:]
        if not a[i].startswith("--") or k not in o or i + 1 >= len(a):
            print(__doc__)
            return 2
        o[k] = a[i + 1]
        i += 2
    if o["kind"] not in ("headless", "desktop") or not o["out"]:
        print("ERROR --kind headless|desktop and --out are required")
        return 2
    rec = {"kind": o["kind"], "form_window": o["window"], "xvfb_screen": o["screen"], "host": host_display(),
           "scale_note": "desktop Retina scale is applied by the OS; headless is 1:1 pixels"}
    Path(o["out"]).write_text(json.dumps(rec, indent=2) + "\n")
    print(f"recorded {o['kind']} environment -> {o['out']}")
    return 0


def cmd_compare(a):
    if len(a) != 2:
        return 2
    x, y = (json.loads(Path(p).read_text()) for p in a)
    diffs = []
    for k in ("kind", "form_window", "xvfb_screen"):
        if x.get(k) != y.get(k):
            diffs.append(f"{k}: {x.get(k)} vs {y.get(k)}")
    for k in ("os", "physical_resolution", "retina", "ui_looks_like"):
        if x["host"].get(k) != y["host"].get(k):
            diffs.append(f"host.{k}: {x['host'].get(k)} vs {y['host'].get(k)}")
    for d in diffs:
        print("DIFF  " + d)
    if diffs:
        print("NOT COMPARABLE: do not accept desktop quality from headless evidence")
        return 1
    print("ENVIRONMENTS IDENTICAL")
    return 0


def main(argv):
    if argv[:1] == ["record"]:
        return cmd_record(argv[1:])
    if argv[:1] == ["compare"]:
        return cmd_compare(argv[1:])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
