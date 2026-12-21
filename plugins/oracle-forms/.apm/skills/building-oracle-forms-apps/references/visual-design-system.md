# Application visual design system

Conventions that keep generated screens consistent. The numbers are **defaults to confirm**, not universal: they were measured on one headless setup and one macOS Retina desktop, and the two disagreed.

## Contents

- [Conventions](#conventions)
- [Runtime evidence so far](#runtime-evidence-so-far)
- [How to set defaults for a new platform](#how-to-set-defaults-for-a-new-platform)
- [What cannot be automated](#what-cannot-be-automated)

## Conventions

| Area | Convention | Measured or not verified |
|---|---|---|
| Fonts | One family, three sizes (title, body, small). Set through visual attributes, not per item | family choice not verified on Windows |
| Buttons | Height uniform; width = label characters x 7.7 + 24 px at headless scale; labels in sentence case | headless calibration; desktop needs more (see below) |
| Grids | Column width at least heading characters x 6.4 px at headless scale; row height uniform; no raw IDs | headless calibration |
| Headings | Breadcrumb, screen title, subtitle on every form, set from one shared routine | measured |
| Colour | Status colours carry meaning (success, warning, danger, unknown) and never the only cue; set by visual attribute. XML `rNgNbN` colours on items or canvases render **black** | measured |
| Chrome | Same navigation rail, header and footer on every form | measured |
| Windows | Content within 1272 px usable width for a 1280 px screen; modal dialogs centred over the parent | measured, headless |
| Keyboard | Every action reachable by key; a visible focus ring on custom components; a menu key to move to navigation | measured |
| Scaling | Test at each supported scaling; do not assume 1:1 pixels | not verified |

## Runtime evidence so far

- `layout_lint.py` at metric scale 1.0 (headless calibration) was clean on all 15 JusticeFlow forms; at 1.15 it reported 61 findings (buttons and column headings too narrow), at 1.3 it reported 94. Desktop screenshots showed clipping consistent with a wider effective font. The true desktop factor is **not verified**.
- Host: macOS Retina, 2560 x 1600 physical. Headless: Xvfb at 1:1 pixels in a container. Candidate causes, none yet isolated: different font family and metrics, OS display scaling applied to the FSAL window, window or viewport size differences, runtime configuration. Record both with `scripts/display_env.py`.

## How to set defaults for a new platform

1. Record the environment (`display_env.py record`).
2. Build one calibration form with buttons and columns of known label lengths.
3. Take a desktop screenshot and measure the smallest width each label needs.
4. Derive the per-character factor, set `--metric-scale` for the lint, and store the factor with the environment record.
5. Re-run the lint and screenshots at each supported scaling.

## What cannot be automated

Overlap that depends on the real font, readability, focus order feel, colour contrast on the actual display, and whether the screen answers the user's task. These need a person or a persona review of real desktop screenshots; the screenshot-driven refinement stays bounded to three iterations per wave.

See [screen-layout-and-sizing.md](../../compiling-and-running-oracle-forms/references/screen-layout-and-sizing.md) and [modern-look-and-design-system.md](../../compiling-and-running-oracle-forms/references/modern-look-and-design-system.md) for runtime styling mechanics, and [driving-and-testing-fsal.md](../../testing-oracle-forms-apps/references/driving-and-testing-fsal.md) for capture.
