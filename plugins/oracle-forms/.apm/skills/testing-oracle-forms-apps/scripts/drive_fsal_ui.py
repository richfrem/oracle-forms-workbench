#!/usr/bin/env python3
"""
drive_fsal_ui.py (CLI)
=====================================

Purpose:
    Operate a running Forms Standalone Launcher (FSAL) window on macOS without screenshots, for tests.
    FIND: the macOS accessibility tree (System Events) lists Forms items by prompt, hint or label with their
          screen position and size (not their values).
    ACT:  java.awt.Robot (fsal_robot.java) sends real mouse and keyboard events. System Events clicks do not
          reach Forms items (they have no press action).
    SEE:  an optional trace file written by the form itself (see references/driving-and-testing-fsal.md);
          after each step the new trace lines are printed, and the run stops at an unexpected error.

Layer: Tooling / Skill Script (testing-oracle-forms-apps)

Usage Examples:
    python3 drive_fsal_ui.py list
    python3 drive_fsal_ui.py --trace <work>/app/ui-trace.log click AXButton "New request"
    python3 drive_fsal_ui.py --trace <work>/app/ui-trace.log fill "Why the equipment is needed" "Culvert survey"
    python3 drive_fsal_ui.py fill "Quantity" 2 3                 # third row of a multi-record block
    python3 drive_fsal_ui.py seq click:112:77 wait:600 key:down key:enter   # a menu, in one Robot run

CLI Arguments:
    --trace <file>      : Trace file to watch (default: OFW_UI_TRACE_FILE); without it no checks are made.
    --expect-error      : Do not stop when the step makes the form report an error (negative tests).
    list                : role | description | x | y | w | h of every element in the window.
    click ROLE DESC [N] : Click the Nth visible element with that role and description (AXButton, AXTextField).
    dclick ROLE DESC [N]: Double-click it.
    fill DESC TEXT [N]  : Click the Nth visible text field, replace its text, type TEXT.
    key NAME            : tab, enter, escape, up, down, f9.
    seq STEP...         : Robot steps in one run: click:X:Y key:NAME type:TEXT wait:MS (menus, dialogs).

Output / exit codes:
    "OK    <step>", then "TRACE <line>" per new trace line. Exit 0 = done; 1 = "STOP" (unexpected error in the
    trace, element not found, or an accessibility call timed out: usually a modal dialog is open).

Requirements:
    macOS; Accessibility permission for the terminal (System Settings > Privacy & Security > Accessibility);
    a JDK on PATH (java runs fsal_robot.java directly). Screen Recording is NOT needed.
"""

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import List, Optional, Tuple

ROBOT = Path(__file__).with_name("fsal_robot.java")
Row = Tuple[str, str, int, int, int, int]

WALK = r'''
on walk(e)
  tell application "System Events"
    set out to ""
    set n to count of UI elements of e
    if n = 0 then return ""
    set rs to role of every UI element of e
    set ds to description of every UI element of e
    set ps to position of every UI element of e
    set ss to size of every UI element of e
    repeat with i from 1 to n
      set p to item i of ps
      set z to item i of ss
      set out to out & (item i of rs) & tab & ((item i of ds) as text) & tab & (item 1 of p) & tab & (item 2 of p) & tab & (item 1 of z) & tab & (item 2 of z) & linefeed
      if (item i of rs) is in {"AXGroup", "AXScrollArea", "AXWindow"} then set out to out & my walk(UI element i of e)
    end repeat
    return out
  end tell
end walk
tell application "System Events" to set w to window 1 of @PROC@
return my walk(w)'''


def fsal_proc() -> str:
    """The FSAL process, found by its pid. Any other Java app that is open (for example WebLogic Remote Console)
    is also called "java" to System Events, so `process "java"` can pick the wrong one."""
    r = subprocess.run(["pgrep", "-f", "frmsal.jar"], capture_output=True, text=True)
    pids = r.stdout.split()
    return f"(first process whose unix id is {pids[0]})" if pids else 'process "java"'


def osa(script: str, timeout: int = 20) -> str:
    """Run AppleScript; a timeout usually means a modal Forms dialog is open."""
    try:
        r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise SystemExit(f"STOP  accessibility call took over {timeout}s: a dialog may be open")
    if r.returncode:
        raise SystemExit(f"STOP  osascript: {r.stderr.strip()}")
    return r.stdout.strip()


def elements() -> List[Row]:
    """Every element of the FSAL window. Properties are fetched in bulk per container: one Apple event per
    element took over 20 s on a 12-row grid; in bulk it takes about 3 s."""
    rows = []
    for line in osa(WALK.replace("@PROC@", fsal_proc()), timeout=90).splitlines():
        parts = line.split("\t")
        if len(parts) == 6:
            rows.append((parts[0], parts[1], *map(int, parts[2:])))
    return rows


def find(role: str, desc: str, index: int = 1) -> Row:
    """Nth visible match. A hidden calling form reports 0,0; Forms appends ' Required' to required items."""
    hits = [r for r in elements() if r[0] == role and (r[1] == desc or r[1].startswith(desc + " "))
            and (r[2], r[3]) != (0, 0)]
    if len(hits) < index:
        raise SystemExit(f"STOP  no visible {role} '{desc}' #{index} (found {len(hits)})")
    return hits[index - 1]


def robot(*args: str) -> None:
    """Bring FSAL to the front, then run one Robot command. -Dapple.awt.UIElement=true keeps the Robot JVM
    from becoming the active app (it would take the keyboard focus, and the keystrokes would be lost)."""
    osa(f'tell application "System Events" to set frontmost of {fsal_proc()} to true')
    time.sleep(0.4)
    subprocess.run(["java", "-Dapple.awt.UIElement=true", str(ROBOT), *args], check=True,
                   stderr=subprocess.DEVNULL)


def centre(row: Row) -> Tuple[str, str]:
    _, _, x, y, w, h = row
    return str(x + w // 2), str(y + h // 2)


def run_step(argv: List[str]) -> None:
    """One step."""
    cmd, rest = argv[0], argv[1:]
    nth = lambda i: int(rest[i]) if len(rest) > i else 1  # noqa: E731
    if cmd == "list":
        for r in elements():
            print(" | ".join(map(str, r)))
        return
    if cmd in ("click", "dclick"):
        robot(cmd, *centre(find(rest[0], rest[1], nth(2))))
    elif cmd == "fill":
        robot("filltext", *centre(find("AXTextField", rest[0], nth(2))), rest[1])
    elif cmd == "key":
        robot("key", rest[0])
    elif cmd == "seq":
        robot("seq", *rest)
    else:
        raise SystemExit(f"STOP  unknown step {cmd}")
    print(f"OK    {' '.join(argv)}")


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Drive a running FSAL window (macOS).")
    ap.add_argument("--trace", default=os.environ.get("OFW_UI_TRACE_FILE"))
    ap.add_argument("--expect-error", action="store_true")
    ap.add_argument("step", nargs=argparse.REMAINDER)
    args = ap.parse_args(argv)
    if not args.step:
        ap.error("give a step: list, click, dclick, fill, key, seq")
    trace = Path(args.trace) if args.trace else None
    lines = lambda: trace.read_text(errors="replace").splitlines() if trace and trace.exists() else []  # noqa: E731
    before = len(lines())
    run_step(args.step)
    if trace is None or args.step[0] == "list":
        return 0
    time.sleep(2.0)
    new = lines()[before:]
    for line in new:
        print(f"TRACE {line}")
    if any(" | DANGER:" in line for line in new) and not args.expect_error:
        print("STOP  the form reported an error; not continuing", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
