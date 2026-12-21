#!/usr/bin/env python3
"""
lint_layout.py (CLI)
====================

Purpose:
    Deterministic regression check over the generated JusticeFlow form XML (both waves). Fails on the layout
    defects seen in the Wave 6 screenshots so they cannot return silently:
      - heading items missing or without text (BREADCRUMB, SCREEN_TITLE, SUBTITLE) or no set_heading call
      - colours written as rNgNbN on an Item, Canvas or Window (they render black)
      - a push button narrower than its label needs
      - any item, graphic or canvas reaching past the 1272 px window (clipping at 1280 x 800)
      - two push buttons overlapping on one canvas
      - a list column narrower than its header prompt; pager text overlapping a button
      - a read-only list block with no EMPTY_<block> empty-state item
      - non-ASCII text

Usage Examples:
    python3 examples/justiceflow/tests/lint_layout.py "$OFW_WORK_DIR/justiceflow/src"/jf_*_fmb.xml

Exit code: 0 clean, 1 findings, 2 usage.
"""
import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

NS = "{http://xmlns.oracle.com/Forms}"
WIN_W = 1272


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
    for n in ("BREADCRUMB", "SCREEN_TITLE", "SUBTITLE"):
        it = names.get("CTL." + n)
        if it is None or not it.get("InitializeValue"):
            out.append(f"heading item CTL.{n} missing or empty")
    wnfi = next((t.get("TriggerText", "") for t in form.findall(NS + "Trigger")
                 if t.get("Name") == "WHEN-NEW-FORM-INSTANCE"), "")
    if "set_heading" not in wnfi or "style_ui" not in wnfi:
        out.append("WHEN-NEW-FORM-INSTANCE lacks set_heading/style_ui")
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
            need = math.ceil(7.7 * len(i.get("Label", "")) + 24)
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
                if i.get("CanvasName") and p and int(i.get("Width", "0")) < math.ceil(6.4 * len(p)):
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
            if any(i.get("CanvasName") for i in b.findall(NS + "Item")) and f"CTL.EMPTY_{b.get('Name')}" not in names:
                out.append(f"list block {b.get('Name')} has no EMPTY_ state item")
    return out


def main(argv) -> int:
    if not argv:
        print(__doc__)
        return 2
    bad = 0
    for a in argv:
        f = check(Path(a))
        for line in f:
            print(f"FAIL  {Path(a).name}: {line}")
        bad += len(f)
    print(("LAYOUT LINT OK" if not bad else f"LAYOUT LINT: {bad} finding(s)"), f"({len(argv)} file(s))")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
