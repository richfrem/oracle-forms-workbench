# Colours, fonts and window size in FSAL

How Forms 14c draws colours and fonts in the Forms Standalone Launcher (FSAL), and how big its window is. Found by building small test forms on macOS on 2026-12-02 (the FEL example app, step 0). All rows below were checked in a running form (screenshots of the two test forms).

## Contents

- [Colours: only palette colours draw](#colours-only-palette-colours-draw)
- [Fonts: the client's operating system must have them](#fonts-the-clients-operating-system-must-have-them)
- [Window size](#window-size)
- [Font size at run time and readable type](#font-size-at-run-time-and-readable-type)
- [Probing run-time properties without a screenshot](#probing-run-time-properties-without-a-screenshot)
- [A form with no navigable item closes at once](#a-form-with-no-navigable-item-closes-at-once)
- [Running FSAL: one instance, credentials](#running-fsal-one-instance-credentials)
- [Test forms](#test-forms)

## Colours: only palette colours draw

| What | Result | Evidence |
|---|---|---|
| `BackColor="#013366"` (hex) in XML | Schema-valid, `XML2Forms` keeps the string, `frmcmp_batch` compiles, **FSAL draws black** | Test form 1, screenshot |
| `BackColor="r0g20b40"` (percentages not in the palette) | Kept and compiled, **FSAL draws black** | Same |
| `ForegroundColor="r100g100b100"` (a palette colour) | Draws white | Same |
| Text in a non-palette `ForegroundColor` on a non-palette background | Black on black: the "black canvas, invisible text" symptom | Same |

The colour names come from the default palette, `<Oracle Home>/guicommon/vgs/admin/resource/US/default.pal` (others in that folder: `col16`, `col256`, `gray`, `cde1`). It holds:

- `rRgGbB` where R and G are each 0, 25, 50, 75, 88 or 100, and B is 0, 50, 75, 88 or 100 (there is **no `b25`**);
- `gray4` to `gray96` in steps of 4, running **light to dark** (`gray4` is 96% white, `gray88` nearly black);
- named colours: `black`, `white`, `red`, `green`, `blue`, `yellow`, `cyan`, `magenta`, `darkred`, `darkgreen`, `darkblue`, `darkyellow`, `darkcyan`, `darkmagenta`, `gray`, `darkgray`, `custom1` to `custom8`.

List them yourself: `strings -n 3 default.pal | grep -oE 'r[0-9]+g[0-9]+b[0-9]+|gray[0-9]+' | sort -u`.

Rules:

1. Use only palette names in XML (`BackColor`, `ForegroundColor`, visual attributes). Map brand colours to the nearest palette entry and check the contrast of each pair you actually use.
2. A canvas whose colour is lost (inherited from a missing object library, or non-palette) draws black. Set every canvas `BackColor` explicitly.
3. **At run time any colour works, in 0–255 values:** `SET_ITEM_PROPERTY('blk.item', BACKGROUND_COLOR, 'r1g51b102')` draws exactly `#013366`. The same string at design time is a percentage and draws black. `'#013366'` at run time is ignored without an error, and `'r0g20b40'` is read as 0–255 (nearly black).
4. So brand colours need two layers: nearest palette names in the XML (object library visual attributes), and exact colours applied in `WHEN-NEW-FORM-INSTANCE` from a PL/SQL library. The `bc-gov-design-system` skill's `oracle-forms` mode generates both (`generate_oracle_forms_theme.py`).

## Fonts: the client's operating system must have them

FSAL is a Java client, so it draws with fonts installed on the machine running FSAL, not the server. A `FontName` that the client lacks is silently replaced. Web fonts (`.woff`, `.woff2`) are no use to Java; install TTF or OTF files. For BC Sans, use the `bc-gov-design-system` skill's `install_bc_sans_desktop.py --install`, which converts its bundled WOFF files and installs them for the current user. Restart FSAL afterwards: Java reads fonts when it starts. Verified on macOS: after installation Java resolves `BC Sans` to `BCSans-Regular` and FSAL draws it. `Segoe UI`, used by many older forms, is not on macOS: Java substitutes `Dialog`, so those forms look different on a Mac than on Windows. Check what Java sees with a few lines of Java: `GraphicsEnvironment.getLocalGraphicsEnvironment().getAvailableFontFamilyNames()` and `new Font("BC Sans", Font.PLAIN, 12).getFontName()`.

On Windows/WSL, install BC Sans inside Ubuntu/WSL for a Linux/WSLg FSAL or Java client. The `install_bc_sans_desktop.py --install` script writes to `~/.local/share/fonts` and runs `fc-cache`; it does not require administrator rights. If FSAL runs in a native Windows Java process instead, install a Windows copy of the converted TTF/OTF through the Windows font interface and restart Java/FSAL.

## Window size

- The FSAL frame size comes from `width` and `height` in `formsweb.cfg` (default section: 750×600). `launch_fsal.py --width 1400 --height 900` passes them on the URL for one launch.
- Maximizing the form window fills only that frame: in `WHEN-NEW-FORM-INSTANCE`, `SET_WINDOW_PROPERTY(FORMS_MDI_WINDOW, WINDOW_STATE, MAXIMIZE); SET_WINDOW_PROPERTY('<window>', WINDOW_STATE, MAXIMIZE);`.
- What is visible: in a 1400 x 900 frame on macOS, the menu bar, the MDI window title and the status line leave about **1400 x 680 pixels** of canvas. Lay out for that (or launch larger); anything lower, such as a footer, is cut off.
- Canvases and items do not stretch with the window: a maximized window wider than the canvas leaves a bare strip. Stretch them in code: read `GET_WINDOW_PROPERTY('<window>', WIDTH/HEIGHT)`, then `SET_CANVAS_PROPERTY(canvas, WIDTH/HEIGHT, ...)` and `SET_ITEM_PROPERTY(item, WIDTH, ...)` / `POSITION` for full-width bands and edge-anchored items. Call it after maximizing in `WHEN-NEW-FORM-INSTANCE` and from a form-level `WHEN-WINDOW-RESIZED`. Verified 2026-12-03 (FEL `fel_common.fit_to_window`): header, status line and footer reached the window edge at start.
- Units: with `<Coordinate RealUnit="Point">`, positions and sizes are points (a 560-point canvas is about 750 pixels), so a layout designed in pixels overflows the frame and gets scrollbars. Use `RealUnit="Pixel"` when you lay out in pixels.

## Font size at run time and readable type

- `SET_ITEM_PROPERTY(item, FONT_SIZE, n)` takes **hundredths of a point**, like `FontSize` in XML: `1200` is 12 pt. Passing `12` gives 0.12 pt and the text disappears (the item and its prompt look empty). Verified 2026-12-03: an item with `FontSize="1200"` reads back `1200` from `GET_ITEM_PROPERTY`, and `12` after `SET ... 12`.
- `GET_ITEM_PROPERTY(item, VISUAL_ATTRIBUTE)` returns the named visual attribute, or `CUSTOM` when the item is styled with its own colour and font attributes. Name a visual attribute on every item whose role your code needs to read back.
- Web type sizes are too big in the Java client: a 16 px (12 pt) body cut off dates in a 120-pixel column. A 10 pt body (header 15, title 18) fitted a ten-column grid in 1400 pixels. The `bc-gov-design-system` generator takes `--base-size 10` for this.

- Display items have no padding. Right-aligned text (`Justification="End"`) sits flush on the item's right edge, and trailing spaces in the value are trimmed, so they cannot pad it. For an inset, end the item short of the band and fill the gap with a small display item in the same visual attribute. Display items also draw a border unless `Bevel="None"`.

## Probing run-time properties without a screenshot

FSAL cannot be captured without Screen Recording permission, but a form can report on itself: in `WHEN-NEW-FORM-INSTANCE`, write `GET_ITEM_PROPERTY` values with `TEXT_IO` to a path in the work folder (`/oracle_home_14c/ofw-work/...` in the container, `<OFW_WORK_DIR>/...` on the host), then `EXIT_FORM`. Run it with `launch_fsal.py` under `timeout` and read the file. For driving a form and following it step by step, use the `testing-oracle-forms-apps` skill. `TEXT_IO` runs where the Forms runtime runs (the container), not on the FSAL client.

## A form with no navigable item closes at once

If no item can take the cursor (for example only display items), Forms ends the form as soon as it starts. FSAL closes with exit code 0 and no message. Give every form at least one enterable text item or button.

## Running FSAL: one instance, credentials

- Only one FSAL runs at a time. A second launch exits quietly while the old window stays open. `launch_fsal.py` now warns when one is running; close it first (it can ignore a normal `kill`, so it may need `kill -9 <pid>`).
- Without `DB_USER`/`DB_PASSWORD` in the environment (`set -a; source .env; set +a`), FSAL shows the logon dialog.
- `launch_fsal.py` passes `userid=user/password@db` on the Java command line, so the process list shows the password to local users. Prefer `--interactive` on shared machines.

## Test forms

Test form 1 (`fel_spike`): one row per colour notation (hex, `rNNgNNbNN`, visual attribute) plus a BC Sans field; everything non-palette drew black. Test form 2 (`fel_spike2`): palette candidates for each brand colour, grays, run-time colours and fonts side by side; it first closed at once because it had only display items. Both are built outside the repository in `<OFW_WORK_DIR>/fel-spike/` (`build_dependency_manifest.py`, `compile_form.py --app-name fel`, `launch_fsal.py`).
