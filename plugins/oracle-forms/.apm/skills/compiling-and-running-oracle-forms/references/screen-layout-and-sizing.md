# Screen layout and sizing for Forms screens

Lessons from restyling `samples/ofw_sales` into a "sales cockpit" (2026-12-11) and from the owner's Mac screenshots. Everything here was seen on screen; items marked *not verified* were not.

## Contents

- [Design in pixels, not points](#design-in-pixels-not-points)
- [Size budget](#size-budget)
- [Check the layout where the person looks](#check-the-layout-where-the-person-looks)
- [Layout patterns that fit a small screen](#layout-patterns-that-fit-a-small-screen)
- [Compile errors a layout change causes](#compile-errors-a-layout-change-causes)
- [Beans and the layout](#beans-and-the-layout)
- [Retrofitting an existing form](#retrofitting-an-existing-form)

## Design in pixels, not points

A form laid out with `<Coordinate RealUnit="Point">` is drawn at a different size on different screens. The same cockpit form looked about a quarter larger on the owner's Mac than in the headless runner (Linux, 96 dpi), so a layout that fitted the runner needed scrolling on the Mac. After the whole form was converted to `RealUnit="Pixel"` (every position and size multiplied by 4/3) it fitted. Pixels are the same on every client.

Rule: new forms and retrofits use `RealUnit="Pixel"`. Convert a Point form once, with the one factor, and check all of these: `XPosition`, `YPosition`, `Width`, `Height`, the canvas `Viewport*` values, `Scrollbar*` values, `DistanceBetweenRecords`, `PromptAttachmentOffset`. Font sizes stay in points.

## Size budget

- The owner's Mac showed roughly **1,400 pixels wide by 640 high** of canvas below the menu, toolbar and window title once the frame was raised to its maximum; a 1,175 x 640 canvas fitted with room to spare. Design for about **1,200 x 640** and treat anything taller as scrolling.
- Small laptops and scaled displays show less. Ask the person for their screen size, or ask for a screenshot of the first build, before polishing a layout.
- `launch_fsal.py --width/--height` is a request: macOS clamps the frame to the screen. A canvas taller than the frame gets scrollbars and cuts off the footer.
- The footer text of the B.C. acknowledgment needs about 1,050 pixels on one line. On a narrower canvas make the display item `MultiLine="true"` (or it is cut off mid-sentence).

## Check the layout where the person looks

The headless runner (`testing-oracle-forms-apps`) is good for structure, but its screenshots are not the person's screen. After a layout change:

1. Take the headless screenshot at the size you are designing for (`XVFB_SCREEN=1280x780x24`) and look for scrollbars and a cut-off footer.
2. Launch it on the host (tell the owner first: it takes over the screen) and ask for a screenshot.
3. Compare. A difference in size between the two means a unit problem (see the first section), not a layout bug.

Take one screenshot at a time. Four FSAL sessions plus compiles at once ran the Forms container out of memory (it was killed and had to be restarted with the owner's approval).

## Layout patterns that fit a small screen

- A grid of 2 or 3 rows with a scrollbar, not 6.
- One wide banner (identity, four KPI tiles, a timeline) instead of a tall card plus tiles.
- Search fields and their buttons on one row; remove frame boxes that only repeat a heading.
- Hide display items that repeat what a bean shows (`Visible="false"`; setting `ENABLED` on a hidden item fails with FRM-41033).
- Keep a native detail tab only where the data needs entering or scrolling; show summaries in a bean.

## Compile errors a layout change causes

| Message | Cause | Fix |
|---|---|---|
| `FRM-30041: Position of item places it off of canvas` | an item or a widened button ends past the canvas (or a tab-canvas item past the tab height) | grow the canvas and window, or move the item; widening buttons can push the last one off |
| `FRM-30368: Item specifies a tab page that does not exist` | a new item was put on a Tab canvas (the window's primary canvas was a tab canvas) | add the item to a content canvas; restyle only forms whose primary canvas is a content canvas |
| `PLS ... 'DECODE' may be used inside a SQL statement only` | Forms client-side PL/SQL has no `DECODE` outside SQL | use `IF ... ELSIF` or `CASE` |
| `FRM-30085: Unable to adjust form for output` | follows any of the above | read the message before it |

When a compile step "passes" in a script but the screenshot is unchanged, the compile failed: read the full compiler output, not only the summary line.

## Beans and the layout

- A Bean Area's size is the item's `Width` x `Height`, in the form's units. Draw the bean to its size (the painter receives it) and give it a compact mode for short areas.
- Properties are strings: one `key=value;key=value` property set from PL/SQL keeps the glue small.
- The FSAL cache downloads a changed jar again at the next launch; the log shows "Downloading archive file".
- The Forms menu bar, toolbar and the ORACLE logo are FSAL's, not the form's, and cannot be restyled.

## Retrofitting an existing form

Changing only the look of a form that works: keep its blocks, items, triggers and database bindings; write the result to a new module name (items that inherit from the module's own property classes need `ParentModule` renamed too); never edit `samples/` in place for testing. Wrap existing triggers rather than rewrite them (`BEGIN <new call>; <original> END;`). Verified steps: validate the XML, build, compile, screenshot, compare with the baseline.
