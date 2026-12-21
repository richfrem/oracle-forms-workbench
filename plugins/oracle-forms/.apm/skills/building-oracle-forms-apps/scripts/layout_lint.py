#!/usr/bin/env python3
"""
layout_lint.py (CLI)
====================

Purpose:
    Deterministic static layout check over generated Forms XML, generalised from the JusticeFlow Wave 5-6
    layout lint. Catches defects that were found only by looking at screens: colours written as rNgNbN on an
    Item, Canvas or Window (they render black), push buttons narrower than their label, items, graphics or
    canvases reaching past the window width (clipping), overlapping buttons on one row, list columns narrower
    than their header prompt, pager text over a button, read-only list blocks with no empty-state item,
    required heading items, and non-ASCII text.
    IMPORTANT LIMIT: this is XML arithmetic with an assumed character width. Headless Xvfb screenshots and
    a clean lint are NOT evidence of desktop quality: the macOS desktop FSAL showed more clipping and overlap
    than the headless runs (JusticeFlow Wave 6). Use --metric-scale above 1.0 to run a stricter pass that
    approximates wider desktop font metrics, and confirm with a desktop screenshot (see
    references/visual-verification.md).

Layer: Tooling / Skill Script (building-oracle-forms-apps)

Usage Examples:
    python3 layout_lint.py "$OFW_WORK_DIR/app/src"/*_fmb.xml
    python3 layout_lint.py --width 1272 --metric-scale 1.15 --headings BREADCRUMB,SCREEN_TITLE src/*_fmb.xml

CLI Arguments:
    --width N          Usable window width in pixels (default 1272, a 1280 px screen minus chrome).
    --metric-scale F   Multiplies the assumed per-character widths (default 1.0 = headless calibration).
    --headings A,B     Names of CTL items that must exist with InitializeValue (default none).
    --no-empty-state   Do not require EMPTY_<block> items on read-only list blocks.
    xml                One or more Forms XML files.

Exit code: 0 clean, 1 findings, 2 usage.
"""
import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

NS = "{http://xmlns.oracle.com/Forms}"
WIN_W = 1272
SCALE = 1.0
HEADINGS: list = []
EMPTY_STATE = True


def check(path: Path) -> list:
    out = []
    raw = path.read_text(encoding="utf-8")
    if not raw.isascii():
        out.append("non-ASCII characters")
    root = ET.fromstring(raw)
    form = root.find(NS + "FormModule")
    if form is None:
        return out
    canv = {c.get("Name"): c for c in form.findall(NS + "Canvas")}
    items = [(b, i) for b in form.findall(NS + "Block") for i in b.findall(NS + "Item")]
    names = {f"{b.get('Name')}.{i.get('Name')}": i for b, i in items}
    for n in HEADINGS:
        it = names.get("CTL." + n)
        if it is None or not it.get("InitializeValue"):
            out.append(f"heading item CTL.{n} missing or empty")
    wnfi = next((t.get("TriggerText", "") for t in form.findall(NS + "Trigger")
                 if t.get("Name") == "WHEN-NEW-FORM-INSTANCE"), "")
    pct = re.compile(r"r\d+g\d+b\d+")
    for b, i in items:
        for a in ("BackColor", "ForegroundColor"):
            if pct.fullmatch(i.get(a, "")):
                out.append(f"{b.get('Name')}.{i.get('Name')} has XML colour {a} (renders black)")
    for c in canv.values():
        if pct.fullmatch(c.get("BackColor", "")):
            out.append(f"canvas {c.get('Name')} has XML BackColor (renders black)")
        vx = int(c.get("ViewportXPosition", "0")) if c.get("CanvasType") == "Stacked" else 0
        if vx + int(c.get("Width", "0")) > WIN_W:
            out.append(f"canvas {c.get('Name')} reaches x={vx + int(c.get('Width', '0'))} > {WIN_W}")
    for w in form.findall(NS + "Window"):
        if int(w.get("Width", "0")) > WIN_W:
            out.append(f"window wider than {WIN_W}")
    btns = {}
    for b, i in items:
        if not i.get("CanvasName") or "XPosition" not in i.attrib:
            continue
        cv = canv.get(i.get("CanvasName"))
        ox = int(cv.get("ViewportXPosition", "0")) if cv is not None and cv.get("CanvasType") == "Stacked" else 0
        x, w = int(i.get("XPosition")), int(i.get("Width", "0"))
        if ox + x + w > WIN_W:
            out.append(f"{i.get('Name')} reaches x={ox + x + w} > {WIN_W}")
        if i.get("ItemType") == "Push Button":
            need = math.ceil(7.7 * SCALE * len(i.get("Label", "")) + 24)
            if w < need:
                out.append(f"button {i.get('Name')} width {w} < {need} for label '{i.get('Label')}'")
            btns.setdefault((i.get("CanvasName"), int(i.get("YPosition"))), []).append((x, w, i.get("Name")))
    for cv in canv.values():
        ox = int(cv.get("ViewportXPosition", "0")) if cv.get("CanvasType") == "Stacked" else 0
        for g in cv.findall(NS + "Graphics"):
            if g.get("GraphicsType") == "Rectangle" and ox + int(g.get("XPosition", "0")) + int(g.get("Width", "0")) > WIN_W:
                out.append(f"graphic {g.get('Name')} reaches past {WIN_W}")
    for key, row in btns.items():
        row.sort()
        for a, b in zip(row, row[1:]):
            if a[0] + a[1] > b[0]:
                out.append(f"buttons {a[2]} and {b[2]} overlap")
    # list column wide enough for its header prompt (about 7 px per character at the shipped scale)
    for b in form.findall(NS + "Block"):
        if b.get("DatabaseBlock") == "false" and int(b.get("RecordsDisplayCount", "1")) > 1:
            for i in b.findall(NS + "Item"):
                p = i.get("Prompt", "")
                if i.get("CanvasName") and p and int(i.get("Width", "0")) < math.ceil(6.4 * SCALE * len(p)):
                    out.append(f"column {b.get('Name')}.{i.get('Name')} width {i.get('Width')} clips prompt '{p}'")
    # pager: a display item must not sit over a push button on the same row
    for cn in canv:
        btn = [(int(i.get("XPosition")), int(i.get("XPosition")) + int(i.get("Width", "0")), int(i.get("YPosition")), i.get("Name"))
               for b, i in items if i.get("CanvasName") == cn and i.get("ItemType") == "Push Button" and "XPosition" in i.attrib]
        for b, i in items:
            if i.get("CanvasName") == cn and i.get("ItemType") == "Display Item" and "XPosition" in i.attrib and \
                    re.search(r"PAGE_INFO|_INFO$", i.get("Name", "")):
                x0, x1 = int(i.get("XPosition")), int(i.get("XPosition")) + int(i.get("Width", "0"))
                y = int(i.get("YPosition"))
                for bx0, bx1, by, bn in btn:
                    if abs(by - y) < 24 and x0 < bx1 and bx0 < x1:
                        out.append(f"pager text {i.get('Name')} overlaps button {bn}")
    for b in form.findall(NS + "Block"):
        if b.get("DatabaseBlock") == "false" and int(b.get("RecordsDisplayCount", "1")) > 1:
            if EMPTY_STATE and any(i.get("CanvasName") for i in b.findall(NS + "Item")) and f"CTL.EMPTY_{b.get('Name')}" not in names:
                out.append(f"list block {b.get('Name')} has no EMPTY_ state item")
    return out


def main(argv) -> int:
    global WIN_W, SCALE, HEADINGS, EMPTY_STATE
    args = list(argv)
    try:
        while args and args[0].startswith("--"):
            o = args.pop(0)
            if o == "--width":
                WIN_W = int(args.pop(0))
            elif o == "--metric-scale":
                SCALE = float(args.pop(0))
            elif o == "--headings":
                HEADINGS = [h for h in args.pop(0).split(",") if h]
            elif o == "--no-empty-state":
                EMPTY_STATE = False
            else:
                print(__doc__)
                return 2
    except (IndexError, ValueError):
        print(__doc__)
        return 2
    if not args:
        print(__doc__)
        return 2
    bad = 0
    for a in args:
        try:
            f = check(Path(a))
        except (OSError, ET.ParseError) as e:
            print(f"ERROR {a}: {e}")
            return 2
        for line in f:
            print(f"FAIL  {Path(a).name}: {line}")
        bad += len(f)
    print(("LAYOUT LINT OK" if not bad else f"LAYOUT LINT: {bad} finding(s)"), f"({len(args)} file(s), width {WIN_W}, metric-scale {SCALE})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
