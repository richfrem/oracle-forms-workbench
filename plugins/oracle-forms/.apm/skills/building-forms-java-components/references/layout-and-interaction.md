# Layout, scaling, focus, and interaction patterns

Guidance for preventing text clipping, hard-coded geometry defects, hit-testing mismatches, and inaccessible custom components in Oracle Forms 14c.

## Contents

- [Shared layout result](#shared-layout-result)
- [Font metrics and display scaling](#font-metrics-and-display-scaling)
- [Clipping, truncation, and overflow](#clipping-truncation-and-overflow)
- [Responsive resizing and minimum dimensions](#responsive-resizing-and-minimum-dimensions)
- [Focus, keyboard interaction, and accessibility](#focus-keyboard-interaction-and-accessibility)
- [Modal, embedded, and dedicated workspace patterns](#modal-embedded-and-dedicated-workspace-patterns)

## Shared layout result

The single most common defect in single-class painters is duplicated coordinate math or state mutated during `paint()` (for example caching `titleRight` or `lastH` during `paint()` and reading it later in `hitTest()`).

**Rule:** `Layout.compute(width, height, fontMetrics, scale, model)` is a **pure function** that returns an immutable `LayoutResult` containing:

- Outer region bounds (header, axes, footer, scroll area).
- Every item/cell rectangle (`Rectangle`) in component coordinates.
- Ordered hit targets (`HitTarget`) referencing those exact same rectangles.
- Computed text budgets and overflow/scroll state (`visibleCount`, `scrollOffset`, `hasOverflowAbove`, `hasOverflowBelow`).

Both `Painter.paint(g2d, model, layout)` and `Bean` event handlers (`layout.hitTest(x, y)`) consume the exact same `LayoutResult`. Painting and hit testing cannot disagree when they read the same coordinates.

## Font metrics and display scaling

Never hard-code header heights, row pitches, axis widths, or padding that ignore the active font size or display scale.

- **Derive heights from `FontMetrics`:** e.g. `headerH = max(scaled(minHeaderH), titleFm.getHeight() + scaled(padY) * 2)`.
- **Derive row pitch from `FontMetrics`:** e.g. `rowH = max(scaled(minRowH), itemFm.getHeight() + scaled(rowPadY) * 2)`.
- **Derive axis/label column widths from measured sample strings** (e.g. `fm.stringWidth("00:00") + scaled(axisPad) * 2`), not magic constants like `64`.
- **Apply a positive `displayScale` factor** (default `1.0`, clamped to e.g. `0.75..3.0`) to spacing, stroke widths, corner radii, and minimum sizes.
- **Keep base font size clamped** (e.g. `9..24` pt) so extreme inputs do not collapse the canvas.
- **Provide a default font fallback:** request `"BC Sans"` and rely on JVM fallback to `SansSerif` when BC Sans is not installed on the host or headless container.

## Clipping, truncation, and overflow

- **Always clip per cell/region** (`Shape oldClip = g.getClip(); g.clipRect(...); ... g.setClip(oldClip);`) before drawing text or hatching, and restore the clip afterward.
- **Measure before drawing:** use a safe `truncate(text, fm, maxWidth)` helper that:
  1. Returns `""` when `text` is empty or `maxWidth <= 0`.
  2. Returns `text` unchanged if `fm.stringWidth(text) <= maxWidth`.
  3. Returns `""` or `"..."` safely when `maxWidth` is smaller than the ellipsis width (never overflows past `maxWidth`).
  4. Binary-searches or shrinks cleanly until `fm.stringWidth(prefix + "...") <= maxWidth`.
- **Never render HTML:** draw all strings strictly with `Graphics2D.drawString(...)` so `<script>` or markup characters are displayed literally.
- **Overflow strategies** (choose explicitly in `Layout`):
  - **Truncate with ellipsis:** short single-line labels; expose full text via `DESCRIPTION` or selected-detail panel in Forms.
  - **Scroll with indicators:** vertical lists, rails, and grids; show visible up/down chevrons or scroll arrows and keep wheel/keyboard cursor scrolled into view.
  - **Compact mode:** switch from roomy to compact pitch when total item height exceeds available height before engaging scroll.
  - **Overlapping items in the same lane:** partition overlapping intervals into side-by-side sub-columns (or display an explicit `+N more` overflow chip) rather than silently painting one item over another.

## Responsive resizing and minimum dimensions

- Declare `min_size` (`width`, `height`) in `component-spec.json` and document it in `FORMS-USAGE.md`.
- Handle sub-minimum sizes gracefully without throwing `IllegalArgumentException`, dividing by zero, or producing negative widths/heights:
  - Clamp `width = Math.max(1, w)`, `height = Math.max(1, h)`.
  - If `w` or `h` is below the usable minimum, draw a compact fallback or safe empty frame rather than overlapping text.
- Handle zero-length collections (`items.isEmpty()`, `lanes.isEmpty()`) with an explicit empty-state message and `hitTest()` returning `null`.
- Guard every integer division with `count > 0` and avoid overflow when scaling coordinates (use `long` or `double` intermediates for ratio calculations like `minToY`).

## Focus, keyboard interaction, and accessibility

- **Interactive Profile B components:**
  - Call `setFocusable(true)` in `init(IHandler)` — never in the constructor (prevents `this-escape`).
  - Listen for `FocusEvent` and draw a **non-colour-only focus ring** (e.g. 2 px high-contrast outer outline + 1 px inner contrast line) around the focused cursor element.
  - Support predictable keyboard navigation: `Up`/`Down` or `Left`/`Right` to move cursor, `Home`/`End` to jump, `Enter`/`Space` to activate via the **same event dispatch method** as mouse clicks.
  - Do **not** swallow `Tab` / `Shift+Tab` unless the component manages internal traversal and releases focus cleanly at boundaries.
- **Non-colour-only state encoding:**
  - Pair status colours with text tags (e.g. `[CONFLICT]`, `[BLOCKED]`, `[CANCELLED]`), icons, ticks, dashed borders, or diagonal hatching so state remains legible in monochrome and for colour-vision deficiency.
- **Accessible description:**
  - Update `getAccessibleContext().setAccessibleDescription(model.describe())` whenever properties change (guarding against `null` `getAccessibleContext()`).
  - Return the same plain-language string from `GET_CUSTOM_PROPERTY(..., 'DESCRIPTION')` so tests and assistive technology inspect identical state.
- **Always provide a native keyboard path** in Forms (e.g., menu items, buttons, or standard LOVs/list items) even when the Bean supports keyboard navigation, because `KeyboardNavigable="false"` is common on Bean Areas in Oracle Forms.

## Modal, embedded, and dedicated workspace patterns

| Pattern | When to use | Layout & interaction considerations |
|---|---|---|
| **Embedded** (header, bar, rail on a shared canvas) | Continuous orientation or navigation alongside standard Forms items | Fixed compact height or width; never steal focus on startup; keep event payload minimal; Forms controls sibling canvases. |
| **Dedicated workspace** (full-tab grid, calendar, timeline) | Rich spatial overview where Forms blocks are too rigid | Honor minimum dimensions; use compact mode + scroll; pair with a standard Forms detail panel or side block for editing and confirmation. |
| **Modal / picker dialog** | Transient selection when a native LOV cannot show required visual context | Return selection as untrusted event; let Forms close the dialog only after validating the selection; provide a Cancel/native list fallback. |

> **Recommendation vs confirmed behavior:** Forms 14.1.2 Bean Area `KeyboardNavigable="false"` and `CustomEvent` mechanics are confirmed on this testbed. Whether a specific host JVM + OS accessibility bridge surfaces custom `AccessibleContext` descriptions inside FSAL varies by client platform — mark live accessibility-tree checks as unverified until run against the target FSAL client.
