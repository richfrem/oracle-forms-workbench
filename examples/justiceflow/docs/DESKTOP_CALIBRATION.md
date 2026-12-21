# Desktop calibration (JF_CALIBRATION)

Why: the layout lint assumes about 7.7 px per label character on buttons and 6.4 px per character on list
column prompts. Headless screenshots and a clean lint are not proof of the macOS desktop look: the desktop
Forms Standalone Launcher (FSAL) has drawn wider text than the headless runs. This one form measures the real
per-character factor so the lint scale can be set from evidence.

## What the form shows

One 1272 px window, nothing else, no database or login needed.

- Three rows of push buttons, one row per width variant. Each row has six buttons whose labels are 4, 8, 12,
  16, 20 and 24 characters long. The label starts with the button width in pixels (for example `209px Qetam`).
  - Row 1: the lint minimum width, `ceil(7.7 * length + 24)`.
  - Row 2: that width plus 15 percent.
  - Row 3: that width plus 30 percent.
- A list of three read-only records with four groups of column prompts, 6, 10, 14 and 18 characters long. Each
  group has three columns at `ceil(6.4 * length)`, plus 15 percent and plus 30 percent. The prompt starts with
  the column width in pixels.
- A ruler with a mark and a number every 100 px across the full 1272 px, so you can check the window is drawn
  at 1272 px and that nothing is cut off at the right.

## Steps for the owner

1. The orchestrator compiles the form (`jf_calibration_fmb.xml` from `forms/calibration/gen_calibration.py`)
   and tells you the launch command. It is the same launch you use for the other JusticeFlow forms in desktop
   FSAL; only the form name differs (`JF_CALIBRATION`).
2. Launch it in desktop FSAL on the screen you normally use, at your normal display scaling.
3. Take screenshots with your own tools (for example the macOS screenshot shortcut Shift-Command-4, or
   Shift-Command-5). Take one of the whole window and, if the text is small, one close crop of the buttons and
   one of the list header. Do not resize the window.
4. Save the files with these names and send them back:
   - `cal_full.png` - the whole window
   - `cal_buttons.png` - the three button rows
   - `cal_grid.png` - the list columns and the ruler
5. Also note your display: Mac model or monitor, resolution, and the "Looks like" scaling in System Settings,
   Displays (read only, do not change anything).

This procedure does not change any macOS permission. Nothing here uses Screen Recording or Accessibility
access: you take the screenshots yourself with tools you already have, and the agents never capture your
screen. Do not grant any new permission for this.

## How to read the result

A button clips when its label is cut off, shows an ellipsis or touches the border. A column clips when its
prompt is cut off.

For buttons, find in each label length (4, 8, 12, 16, 20, 24) the smallest width variant whose label is fully
visible with a small margin:

- If the minimum row (row 1) never clips, the lint factor 7.7 is safe on this desktop.
- If row 1 clips but row 2 (+15 percent) is clean, the real factor is about 1.15 times the lint value:
  set the lint `--metric-scale` to 1.15.
- If only row 3 (+30 percent) is clean, use 1.30.
- If longer labels need more headroom than short ones, the fixed 24 px padding is too small. Report this: it
  shows as clipping at 24 characters in row 2 while 4 characters is clean.

The same rule applies to the list prompts: the smallest of the three widths in each prompt-length group that
shows the whole prompt gives the factor for columns (lint value is 6.4 px per character).

The real per-character factor is the pixel width of the smallest clean variant divided by its label length
(minus the padding for buttons). The width printed in each label makes this a read-off from the screenshot.

## Notes

- To regenerate the form: `python3 forms/calibration/gen_calibration.py --out <dir>` (add `--theme` for the BCDS
  visual attributes). `--check` writes to a temporary folder under `OFW_WORK_DIR` and runs the layout lint at
  metric scale 1.0, which passes.
- The form has no commit, no database call and no menu, so it is safe to open and close repeatedly.
