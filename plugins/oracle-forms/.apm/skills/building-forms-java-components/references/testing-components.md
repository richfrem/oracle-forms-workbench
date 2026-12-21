# Testing a component

Testing follows four independent layers; see [component-testing-lifecycle.mmd](diagrams/component-testing-lifecycle.mmd).

| Layer | Scope | How | Verified |
|---|---|---|---|
| **Layer A — Model** | Empty inputs, malformed strings, status normalization, refresh, stale selection clearing, caps, error state | Standalone `<Class>ModelTest` compiled with `javac --release 17` (no `frmall.jar`) | yes, Profile B reference example (14/14) & `scheduler_calendar` (22/22 combined) |
| **Layer B — Layout** | Minimum/large sizes, font metrics, display scale, overlapping items, hit-test boundary parity, overflow flags | Standalone `<Class>LayoutTest` compiled with `javac --release 17` (no `frmall.jar`) | yes, Profile B reference example (12/12) & `scheduler_calendar` |
| **Layer C — Headless rendering** | Normal, empty, selected, focused, disabled, error, dense, resized layouts + truncation and no-mutation checks | `<Class>PainterTest` + `<Class>Preview` PNG contact sheet (`build_component.py` or standalone `java -Djava.awt.headless=true`) | yes, Profile A (10/10), Profile B (5/5), `scheduler_calendar` preview inspected |
| **Layer D — Oracle Forms (FSAL)** | JAR download, property ingestion, mouse/key event payload contracts, resize, server authorization rejection, `DESCRIPTION` | Live FSAL with `launch_fsal.py --config <section>`, test-mode trace, and SQL checks as test user | legacy FEL/CSC load verified 2026-12-03; **refactored Beans & new profile-generated Beans not yet verified in live FSAL** |

Do not rely solely on pixel-perfect image comparisons across operating systems and fonts; pair visual preview inspection with deterministic Layer A/B/C assertions. When a live FSAL defect is found, convert it into a Layer A, B, or C regression test before closing the fix.

Legacy kind verification summary:

| Check | How | Verified |
|---|---|---|
| Drawing | `build_component.py` renders every `preview.cases` entry headless to a PNG and prints `describe()` per row | yes, 2026-12-03 |
| Load | FSAL log (`launch_fsal.py` output) shows `Downloading archive file <jar>`; no FRM-92xxx "class not found" | yes |
| What the form set | Test-mode trace line, e.g. FEL `STAGES Draft\|Submitted\|Decision = current\|todo\|todo`; a scenario `expect` can match it | written, not yet in a scenario |
| What it shows | `GET_CUSTOM_PROPERTY(item, 1, 'DESCRIPTION')`; accessible description set on every change | written, not verified with the accessibility driver |
| Look in the app | Screenshot (host: owner's screenshot 2026-12-03; container: SikuliX anchor of the bar) | host yes; container not verified |
| Events | Click a stage: the status line explains it (FEL) | to verify |

Test with the trace and the database, not pixels; use an anchor image only to show the bar is drawn.
