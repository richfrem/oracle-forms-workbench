# Modern-looking forms aligned with a design system

How to make a Forms 14c app look like a current web app that follows a design system (here the BC
Government Design System), without leaving Forms. Proven on the FEL example app (2026-12-02 to 12-03,
macOS, FSAL): screenshots in `examples/fel/screenshots/`, shown in the FEL README.

## Contents

- [The layers](#the-layers)
- [1. Theme object library and visual attributes](#1-theme-object-library-and-visual-attributes)
- [2. Exact colours at run time](#2-exact-colours-at-run-time)
- [3. Type](#3-type)
- [4. Layout and full-width strips](#4-layout-and-full-width-strips)
- [5. State shown with colour](#5-state-shown-with-colour)
- [6. Java beans for what items cannot draw](#6-java-beans-for-what-items-cannot-draw)
- [Order of work](#order-of-work)
- [Pitfalls](#pitfalls)

## The layers

| Layer | Gives | Where it lives |
|---|---|---|
| Theme object library | Named visual attributes per role (text, prompt, title, buttons, status colours) | `bc-gov-design-system` skill, Oracle Forms mode: `generate_oracle_forms_theme.py` writes `bcds_theme_olb.xml`, `bcds_theme.pld` and a mapping table |
| Run-time theme library | Exact design-system colours and sizes | `bcds_theme.pld` (`apply_item`, `apply_canvas`, `role_style`, `mark_current_item`) attached to every form |
| App library | Start-up, header text, status line, resize, role-based buttons | the app's own PLL (FEL: `fel_common.pld`) |
| Java beans | Things items cannot draw: a header with a coloured border, a chevron process bar | `building-forms-java-components` skill |
| The database | Every rule | packages, grants, VPD; the look never enforces anything |

## 1. Theme object library and visual attributes

- Generate the theme, then **copy its visual attributes into each form** (FEL's generator does this);
  give every item a design-time visual attribute named `BCDS_VA_<ROLE>` so code knows its role.
- Design-time colours must be palette colours or FSAL draws them black
  ([colours-fonts-and-window-size.md](colours-fonts-and-window-size.md)). The theme picks the nearest
  palette colour for design time; exact colours come at run time.
- Flat look: `Bevel="None"` on display items; prompts above items (`PromptAttachmentEdge="Top"`).

## 2. Exact colours at run time

`SET_ITEM_PROPERTY(item, BACKGROUND_COLOR, 'r1g51b102')` takes **0-255** RGB at run time (unlike the
design-time palette). `bcds_theme.apply_item(item, role)` does this per role; FEL's
`fel_common.theme_block(block)` applies every single-record block from the items' visual attribute names.
Multi-record blocks keep their current-record visual attribute instead.

## 3. Type

- Install the design-system font (BC Sans) **on the client** running FSAL; Forms only names it.
- `FONT_SIZE` at run time is in **hundredths of a point** (`1000` = 10 pt).
- A desktop type scale with a 10 pt body (`--base-size 10`) reads well at 1400 x 900.

## 4. Layout and full-width strips

- Design on a fixed canvas the size of the FSAL content area (FEL: 1400 x 680 for a 1400 x 900 frame).
- Full-width strips (header, process bar, status line, footer) are stretched to the window by one
  procedure called at start and from WHEN-WINDOW-RESIZED (FEL `fit_to_window`); content keeps its layout.
- Keep a status line for messages (`ON-MESSAGE` and `ON-ERROR` write to it) instead of pop-up alerts.

## 5. State shown with colour

- Status fields and result rows: `SET_ITEM_INSTANCE_PROPERTY(item, record, VISUAL_ATTRIBUTE, 'BCDS_VA_<ROLE>')`
  from POST-QUERY, mapping a status to success, warning, danger or info (FEL `status_role`).
- Buttons: primary, secondary, danger and disabled styles set with the enabled state (FEL `enable_button`);
  disabled buttons stay visible so the user sees what exists. Presentation only.

## 6. Java beans for what items cannot draw

Forms items are rectangles in palette colours. A Java bean on a Bean Area item draws anything Java2D can:

| FEL component | What it adds |
|---|---|
| `fel.components.AppHeader` (kind `page-header`) | White header band, bold BC Sans title, who and where on the right, 4 px gold bottom border |
| `fel.components.ProcessBar` (kind `process-bar`) | Full-width Draft › Submitted › Decision chevrons (done ticked, current navy, approved green, rejected red); a click explains the stage, like a Dynamics 365 business process bar |

How, in short (detail in the `building-forms-java-components` skill):

1. Scaffold from a kind with its component factory; change the painter; look at its PNG preview.
2. Add a Bean Area item (`ItemType="Bean Area"`, `ImplementationClass="<package>.<Class>"`) and set its
   properties from PL/SQL (`SET_CUSTOM_PROPERTY`) after the form starts; events arrive in
   WHEN-CUSTOM-ITEM-EVENT.
3. Compile the form as usual (this skill); build the jar against `frmall.jar` with `--release 17`.
4. Deploy: jar into `<Oracle Home>/forms/java`, and the jar in `archive=` of the app's own formsweb.cfg
   section; run with `launch_fsal.py <form> --config <section>`.

## Order of work

1. Theme (generate) → 2. forms with role visual attributes → 3. run-time theme and app library →
4. status colours and button roles → 5. Java beans for the header and process view → 6. screenshots for
the owner (they judge the look; tests judge the behaviour).

## Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| Black canvas, invisible text | Non-palette design-time colour | Palette colours in XML; exact colours at run time |
| Invisible text after a size change | `FONT_SIZE` given in points | Hundredths of a point |
| Empty Bean Area or a class-not-found error | Jar not in the section's `archive`, or FSAL started with another section | Deploy the jar and add it to the section; launch with `--config` |
| Bean draws over other items | Bean Areas paint on top | Leave room in the layout (FEL moved the page down 36 px) |
| Old look after a rebuild | FSAL jar cache | Restart FSAL; clear `$TMPDIR/frmsal/<host>` if needed |
| Bean labels look smaller than Forms text | Forms scales its fonts, the bean does not | A `FONT_SIZE` property on the bean |
