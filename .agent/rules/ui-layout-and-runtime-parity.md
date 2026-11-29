---
trigger: always_on
description: How a running form is laid out and drawn so it looks and behaves like the Oracle Forms runtime; fix the data or the runtime before touching the renderer.
globs: ["ui/**", "crates/oracle-forms-xml/**", "crates/oracle-forms-runtime/**", "crates/oracle-forms-server/**"]
---

# Rule: Live form layout and parity

When a live form does not look like 14c, work down this list in order. Most "layout bugs" are missing data, not drawing.

1. **Check the source first.** A property the XML does not contain cannot be drawn. Compare the form's XML with a 14c
   Forms2XML export of the original binary made **beside its dependencies**
   ([inheriting-forms-and-xml-roundtrip.md](../../plugins/oracle-forms/.apm/skills/compiling-and-running-oracle-forms/references/inheriting-forms-and-xml-roundtrip.md), section 4b).
   If `ParentName` / `ParentModule` are missing from items, canvases or windows, re-export; do not add a fallback for it.
2. **Inheritance is resolved once, in `oracle-forms-xml/src/inherit.rs`**, at attribute level and for every element type:
   own value, then the object's visual attribute, then the same for its parent. NEVER copy inherited properties field by
   field in the server or guess them by name in the UI.
3. **Units.** Centimeter and inch forms store thousandths in the file; PL/SQL passes and reads whole units. Convert only in
   `windows.rs` (`unit_scale`, `unit_px`) and `canvasCoordinateScale`. NEVER add pixel constants before scaling.
4. **Runtime state wins over design time.** Anything `SET_*_PROPERTY`, `SHOW_*`, `HIDE_*` or navigation changes is kept by
   the runtime, sent in the session state, and drawn from there: windows (position, size, title, visible, stacking), views,
   item properties, visual attributes, images. A built-in that "succeeds" without keeping its effect is a bug.
5. **A live form is an MDI desktop** (`ui/mdi.js`): windows at their own position and size, modal windows on top, the caller
   of `CALL_FORM` inert behind, the toolbar canvas and menu from the form, the MDI title from `FORMS_MDI_WINDOW`. The
   single-canvas view is for design time only.
6. **Colours and fonts** go through `normalizeOracleColor` (Oracle names are not CSS names: `gray` is light) and
   `liveFontFamily` / `liveFontSize` (1/100 point at 96 dpi).
7. **Redraws must not lose input.** Do not redraw while the pointer is down; removing a focused field is not leaving it;
   events are sent in order.
8. **Prove it with a picture.** Compare a screenshot of the running form with the 14c screen before calling it fixed; unit
   tests alone do not show layout. Run `cargo test --workspace` and `node --test tests/ui_*.test.cjs`.
