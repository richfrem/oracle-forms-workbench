#!/usr/bin/env python3
"""
gen_calibration.py (CLI)
========================

Purpose:
    Writes the JF_CALIBRATION desktop calibration form (jf_calibration_fmb.xml). It is a single 1272 px
    content canvas with (1) rows of push buttons whose labels are 4, 8, 12, 16, 20 and 24 characters long at
    three widths each (the lint minimum, +15 percent, +30 percent) and (2) a multi-record read-only list
    block whose column prompts are 6, 10, 14 and 18 characters long at three widths each, plus (3) a ruler
    of 100 px marks. Every element shows its own pixel width in its label or prompt, so a desktop
    screenshot is self-explanatory: the smallest variant that does not clip gives the real per-character
    factor of the desktop Forms Standalone Launcher (FSAL). See docs/DESKTOP_CALIBRATION.md.

Key Input Dependencies:
    ../generate_wave5_forms.py (helpers). No database, no library, no menu: the form compiles on its own.
    --check runs layout_lint.py (building-oracle-forms-apps skill) at --metric-scale 1.0 on the output.
    The only key read from the repository .env is OFW_WORK_DIR, and only by name.

Usage Examples:
    python3 gen_calibration.py --out "$OFW_WORK_DIR/justiceflow/src" [--theme path/bcds_theme_olb.xml]
    python3 gen_calibration.py --check            # mktemp -d under OFW_WORK_DIR, generate, lint
    python3 gen_calibration.py --check --out /some/dir

CLI Arguments:
    --out DIR     Output directory (default with --check: a new temporary directory under OFW_WORK_DIR).
    --theme FILE  bcds_theme_olb.xml; when given, the BCDS visual attributes are added to the form.
    --check       Generate then run layout_lint.py at scale 1.0; exit code is the lint result.

Index:
    pad_text, button_widths, column_widths, build, work_dir, main
"""

import argparse
import math
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import List, Optional

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from generate_wave5_forms import (  # noqa: E402
    C_MUTED, C_NAVY, ET, VERSION, card_rect, display_item, el, push_button, static_text,
    text_item, theme_visual_attributes,
)

REPO = HERE.parents[3]
LINT = REPO / "plugins/oracle-forms/.apm/skills/building-oracle-forms-apps/scripts/layout_lint.py"
FORM_FILE = "jf_calibration_fmb.xml"
WIN_W, WIN_H = 1272, 560
BTN_LENGTHS = (4, 8, 12, 16, 20, 24)
COL_LENGTHS = (6, 10, 14, 18)
VARIANTS = (("MIN", 1.0), ("P15", 1.15), ("P30", 1.30))
FILL = "Qetamnoh"          # mixed-width filler so labels look like real text


def pad_text(prefix: str, n: int) -> str:
    """Exactly n ASCII characters, starting with prefix, padded with mixed letters."""
    s = prefix
    i = 0
    while len(s) < n:
        s += FILL[i % len(FILL)]
        i += 1
    return s[:n]


def button_widths(n: int) -> List[int]:
    base = math.ceil(7.7 * n + 24)
    return [base, math.ceil(base * 1.15), math.ceil(base * 1.30)]


def column_widths(n: int) -> List[int]:
    base = math.ceil(6.4 * n)
    return [base, math.ceil(base * 1.15), math.ceil(base * 1.30)]


def build(theme: Optional[Path]) -> ET.Element:
    module = el(None, "Module", version=VERSION)
    form = el(module, "FormModule", Name="JF_CALIBRATION", Title="JusticeFlow - Desktop calibration",
              ConsoleWindow="WIN")
    el(form, "Coordinate", CharacterCellWidth="8", RealUnit="Pixel", DefaultFontScaling="true",
       CharacterCellHeight="16", CoordinateSystem="Real")
    ctl = el(form, "Block", Name="CTL", DatabaseBlock="false", RecordsDisplayCount="1")
    va = (lambda n: n) if theme else (lambda n: None)

    cv = el(form, "Canvas", Name="CV", CanvasType="Content", WindowName="WIN", Width=WIN_W, Height=WIN_H,
            ViewportWidth=WIN_W, ViewportHeight=WIN_H, VisualAttributeName=va("BCDS_VA_CANVAS"), BackColor="white")

    static_text(cv, "T_TITLE", "Desktop calibration: every label starts with its own pixel width", 16, 8, size=1200)

    # Buttons: one row per variant; label starts with the width, total label length is exactly n.
    y = 34
    for vname, _ in VARIANTS:
        idx = [v[0] for v in VARIANTS].index(vname)
        static_text(cv, f"T_BTN_{vname}", {"MIN": "Buttons at the lint minimum width, ceil(7.7*len+24)",
                                           "P15": "Buttons at +15 percent", "P30": "Buttons at +30 percent"}[vname],
                    16, y, size=900, weight="Normal", color=C_MUTED)
        x = 16
        for n in BTN_LENGTHS:
            w = button_widths(n)[idx]
            lab = pad_text(f"{w}px ", n)
            push_button(ctl, f"B{n}_{vname}", lab, x, y + 16, w=w, h=32, role="SECONDARY",
                        VisualAttributeName=va("BCDS_VA_BUTTON_SECONDARY"))
            x += w + 8
        y += 58

    # List block: three records, columns grouped by prompt length, three widths each.
    gy = y + 4
    card_rect(cv, "R_GRID", 16, gy, WIN_W - 32, 150)
    static_text(cv, "T_GRID", "List columns: prompt length 6, 10, 14, 18 at ceil(6.4*len), +15, +30 percent",
                32, gy + 8, size=900, weight="Normal", color=C_MUTED)
    blk = el(form, "Block", Name="LST", DatabaseBlock="false", RecordsDisplayCount="3",
             QueryAllowed="false", DeleteAllowed="false", InsertAllowed="false")
    x = 32
    for n in COL_LENGTHS:
        for idx, (vname, _) in enumerate(VARIANTS):
            w = column_widths(n)[idx]
            prompt = pad_text(f"{w}px ", n)
            text_item(blk, f"C{n}_{vname}", x, gy + 56, w, prompt, length=40, UpdateAllowed="false",
                      InitializeValue=pad_text("data ", max(5, n)), DistanceBetweenRecords="4",
                      VisualAttributeName=va("BCDS_VA_TEXT"), PromptVisualAttributeName=va("BCDS_VA_PROMPT"))
            x += w + 8
    # Empty-state item required by layout_lint for read-only multi-row lists.
    display_item(ctl, "EMPTY_LST", 32, gy + 124, 300, h=18, length=60, BackColor="white",
                 InitializeValue="Empty state placeholder", VisualAttributeName=va("BCDS_VA_DISPLAY"))

    # Ruler: a 1272 px bar with a mark and label every 100 px.
    ry = gy + 170
    static_text(cv, "T_RULER", "Ruler: marks every 100 px from the left edge of the canvas", 16, ry, size=900,
                weight="Normal", color=C_MUTED)
    card_rect(cv, "RULER_BAR", 0, ry + 40, WIN_W, 2, fill=C_NAVY, border=C_NAVY, radius=0)
    for px in range(0, WIN_W, 100):
        card_rect(cv, f"RULER_M{px}", px, ry + 24, 2, 18, fill=C_NAVY, border=C_NAVY, radius=0)
        static_text(cv, f"RULER_L{px}", str(px), px + 4, ry + 22, size=800, weight="Normal", color=C_NAVY)

    el(form, "Window", Name="WIN", Title="JusticeFlow - Desktop calibration", Width=WIN_W, Height=WIN_H,
       PrimaryCanvas="CV", BackColor="white")
    if theme:
        for v in theme_visual_attributes(theme):
            form.append(v)
    return module


def work_dir() -> Path:
    """OFW_WORK_DIR read by name from the repository .env (no other key is read or printed)."""
    env = REPO / ".env"
    if env.is_file():
        for line in env.read_text(encoding="utf-8").splitlines():
            key, sep, val = line.partition("=")
            if sep and key.strip().removeprefix("export ").strip() == "OFW_WORK_DIR":
                return Path(val.strip().strip("'\"")).expanduser()
    raise SystemExit("FAIL  OFW_WORK_DIR not found in the repository .env")


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Generate the JF_CALIBRATION desktop calibration form XML.")
    ap.add_argument("--out", help="Output directory")
    ap.add_argument("--theme", help="bcds_theme_olb.xml (adds the BCDS visual attributes)")
    ap.add_argument("--check", action="store_true", help="Generate and run layout_lint.py at scale 1.0")
    args = ap.parse_args(argv)
    if args.out:
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
    elif args.check:
        base = work_dir()
        base.mkdir(parents=True, exist_ok=True)
        out = Path(tempfile.mkdtemp(prefix="jf_calibration_", dir=str(base)))
    else:
        ap.error("--out is required unless --check is given")
    module = build(Path(args.theme) if args.theme else None)
    ET.indent(module, space="  ")
    data = '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(module, encoding="unicode") + "\n"
    data.encode("ascii")
    path = out / FORM_FILE
    path.write_text(data, encoding="ascii")
    print(f"OK    {path}")
    if args.check:
        r = subprocess.run([sys.executable, str(LINT), "--width", str(WIN_W), "--metric-scale", "1.0", str(path)])
        return r.returncode
    return 0


if __name__ == "__main__":
    sys.exit(main())
