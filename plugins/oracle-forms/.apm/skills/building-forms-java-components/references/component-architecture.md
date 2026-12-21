# Component architecture and responsibility boundaries

This reference defines the two supported architecture profiles for Oracle Forms 14c custom Java components (`VBean` / PJC), when to prefer native controls, and the boundary between client presentation and server authority.

See diagrams:
- [component-selection.mmd](diagrams/component-selection.mmd) — native vs Profile A vs Profile B decision flow.
- [component-architecture.mmd](diagrams/component-architecture.mmd) — runtime layers and independent test harness.
- [component-dependency-boundaries.mmd](diagrams/component-dependency-boundaries.mmd) — Oracle Forms (`frmall.jar`) vs pure JDK 17+ boundaries.

## Contents

- [Native controls first](#native-controls-first)
- [Profile A — Lightweight](#profile-a--lightweight)
- [Profile B — Structured interactive component](#profile-b--structured-interactive-component)
- [Composition over inheritance](#composition-over-inheritance)
- [Server-side authority](#server-side-authority)
- [Operational and maintenance trade-offs](#operational-and-maintenance-trade-offs)

## Native controls first

Prefer standard Oracle Forms items (display items, buttons, visual attributes, format masks, radio groups, lists, stacked canvases) whenever they meet the functional requirement. Custom Java components introduce JAR build, deployment, `formsweb.cfg`, client cache, accessibility, and maintenance costs. Build a custom component only when usability or functional value clearly outweighs those costs and no existing entry in `assets/catalogue.json` fits.

Do not hand-paint standard text inputs, buttons, LOVs, or simple tables inside a `VBean`.

## Profile A — Lightweight

Use **Profile A** for headers, badges, status pills, simple progress indicators, and decorative controls with minimal state and simple geometry.

| Class | Dependency | Responsibility |
|---|---|---|
| `<Class>.java` (Bean) | `frmall.jar` (compile time) | `VBean` lifecycle (`init`, `setProperty`, `getProperty`, `paint`), string property parsing, optional click event dispatch, accessible description, repaint coordination. |
| `<Class>Painter.java` | Pure JDK 17+ | Visual rendering and simple geometry calculation. Computes bounds from current `width`, `height`, and `FontMetrics` without mutating state during `paint()`. |
| `<Class>Preview.java` | Pure JDK 17+ | Headless PNG renderer for representative states. |
| `PainterTest.java` | Pure JDK 17+ | Standalone assertions for `describe()`, geometry/truncation, and hit-testing (excluded from runtime JAR). |

Do not add separate Model or Layout classes to straightforward Profile A components.

## Profile B — Structured interactive component

Use **Profile B** for calendars, timelines, resource grids, multi-stage interactive process bars, navigation rails, and other stateful or multi-region interactive components.

| Class | Dependency | Responsibility | Must NOT do |
|---|---|---|---|
| `<Class>.java` (Bean / Controller) | `frmall.jar` (compile time) | `VBean` lifecycle (`init`, `destroy`/cleanup if needed), property ingestion, mouse/keyboard/wheel/focus listeners, untrusted `CustomEvent` dispatch, accessible description, repaint coordination, composing Model + Layout + Painter. | Duplicate geometry math, run JDBC, enforce business rules, or optimistically commit authoritative state before the server confirms. |
| `<Class>Model.java` | Pure JDK 17+ | Immutable or encapsulated typed presentation data, input validation and normalization, selection state, refresh/data replacement, stale selection clearing, empty/invalid/error states, plain-language `describe()`. | Import `oracle.forms.*`, import `java.sql.*`, cache render dimensions (`lastH`), or make authorization/workflow decisions. |
| `<Class>Layout.java` | Pure JDK 17+ | Compute a single immutable `LayoutResult` from `(width, height, FontMetrics, displayScale, model)`. Calculate regions, bounds, text boxes, hit targets, clipping, overflow indicators, and scroll metrics. Provide `hitTest(x, y)` directly from the shared `LayoutResult`. | Import `oracle.forms.*`, mutate the model, or rely on fields populated by a previous `paint()` call. |
| `<Class>Painter.java` | Pure JDK 17+ | Draw the component strictly from `(Graphics2D, model, layoutResult)`. Apply colours, typography, borders, hatching/text tags (non-colour-only states), selection, focus ring, hover, disabled, and empty/error states. | Mutate model/layout state during `paint()`, parse raw property strings, or import `oracle.forms.*` / `java.sql.*`. |

## Composition over inheritance

Compose `<Class>` from `<Class>Model`, `<Class>Layout`, and `<Class>Painter` rather than building deep `VBean` inheritance hierarchies. Only the Bean extends `oracle.forms.ui.VBean`. Keep Model, Layout, and Painter `final` with clean value objects (`record` or immutable static classes on Java 17) so each layer is independently compilable and testable.

## Server-side authority

- Custom Java components are **presentation only**.
- Every `CustomEvent` dispatched to Forms represents **untrusted user intent** — it never grants authority or proves an operation is permitted.
- Forms PL/SQL and database API packages validate authorization, state transitions, and business rules on every event, then push the authoritative refreshed state back via `SET_CUSTOM_PROPERTY`.
- Do not optimistically flip authoritative selection or workflow state inside the Bean before the server confirms. For navigation or selection where immediate visual feedback is desired, distinguish transient **hover/focus cursor** (client-local) from **selected/committed state** (server-owned).

## Operational and maintenance trade-offs

| Factor | Native Forms Controls | Profile A (Lightweight) | Profile B (Structured) |
|---|---|---|---|
| Classes in runtime JAR | 0 | 2 (`Bean`, `Painter`) | 4 (`Bean`, `Model`, `Layout`, `Painter`) |
| Standalone compile/test | N/A | Painter only | Model + Layout + Painter separately |
| Hit-testing parity | Built-in | Simple bounds | Guaranteed via shared `LayoutResult` |
| Deployment step | `.fmx` only | JAR + `formsweb.cfg` | JAR + `formsweb.cfg` |
| Maintenance cost | Lowest | Low | Moderate (justified by complexity) |
| Client cache invalidation | N/A | Required on JAR update | Required on JAR update |
| Native fallback | N/A | Mandatory in design | Mandatory in design |

### Verified runtime facts vs recommendations

- **Confirmed on this testbed (Forms 14.1.2, macOS FSAL, JDK 25 compiling `--release 17`):**
  - `frmall.jar` is Java 17 bytecode (class version 61); `--release 17` is required.
  - `VBean` subclasses in an unsigned JAR listed in a dedicated `formsweb.cfg` section `archive=` are downloaded and run by FSAL.
  - `setProperty(ID, Object)` receives string representations; `CustomEvent` delivers parameters via `GET_PARAMETER_LIST(:SYSTEM.CUSTOM_ITEM_EVENT_PARAMETERS)`.
- **Recommendations (architecture guidance, not Forms runtime requirements):**
  - Splitting Profile B into Model, Layout, and Painter classes.
  - Using immutable `LayoutResult` snapshots shared by painting and hit testing.
  - Deferring authoritative selection updates until Forms pushes refreshed state back.
  - Using `>= 1` non-colour-only indicator (border style, hatching, icon, or text tag) per state.
