# The component factory

`new_component.py` turns a **kind** into a component folder.

```
assets/templates/<kind>/
  kind.json                      summary, Bean Area size, properties, events, preview cases
  __CLASS__.java.tmpl            the VBean adapter
  __CLASS__Painter.java.tmpl     drawing, plain AWT
  __CLASS__Preview.java.tmpl     headless PNG renderer (main)
```

Output (`--out`, kept with the app):

```
<component>/
  src/<package path>/<Class>.java, <Class>Painter.java, <Class>Preview.java
  component.json                 class, jar, java_release, properties, events, preview: read by build and deploy
  FORMS-USAGE.md                 Bean Area XML, SET/GET_CUSTOM_PROPERTY, WHEN-CUSTOM-ITEM-EVENT
```

Templates use `string.Template` placeholders `${PACKAGE}` and `${CLASS}` (Java code has no other `$`).
`--force` regenerates over an existing component: hand edits to generated Java are lost, so change the
kind's templates, or stop regenerating once a component is hand-maintained.

## Kinds (legacy `--kind` templates)

| Kind | Profile | Properties | Events | Use |
|---|---|---|---|---|
| `process-bar` | `structured` (legacy 3-file; use `--profile structured` for new interactive bars) | `STAGES`, `STATES` (done, current, todo, success, danger), `SELECTED` (optional: the stage being shown, gold underline), `FONT_SIZE`; get `DESCRIPTION` | `STAGE_CLICKED` (`STAGE`, `STAGE_LABEL`) | Where a record is in a workflow (Dynamics-style business process bar); with `SELECTED`, also the navigation between stage sections (CSC example) |
| `page-header` | `lightweight` (Profile A: Bean + Painter + Preview) | `TITLE`, `USER_TEXT`; get `DESCRIPTION` | `HEADER_CLICKED` (`AREA`: TITLE or USER) | BC Design System style app header: white band, title, user text, gold border (no logo: an official logo must come from the design system's assets) |
| `side-nav` | `structured` (legacy 3-file; use `--profile structured` for new interactive rails) | `TITLE`, `SUBTITLE`, `ITEMS` (`A|B|C`), `SELECTED` (1-based active entry), `FOOTER`; get `DESCRIPTION` | `ITEM_CLICKED` (`ITEM`, `ITEM_LABEL`) | Dark left navigation rail; the form switches the tab page or section on a click (see Side-nav wiring below) |
| `blank` | `lightweight` (Profile A: Bean + Painter + Preview) | `TEXT`; get `DESCRIPTION` | `CLICKED` (`TEXT`) | Start of a new lightweight component |

Aliases: `process-bar` is also called status chevrons, stage stepper, progress tracker or business process flow;
the kind name stays `process-bar` because shipped apps use it.

## Side-nav wiring

```sql
-- WHEN-NEW-FORM-INSTANCE
SET_CUSTOM_PROPERTY('CTL.SIDE_NAV', 1, 'ITEMS', 'Customers|Orders|Summary');
SET_CUSTOM_PROPERTY('CTL.SIDE_NAV', 1, 'SELECTED', '1');
-- WHEN-CUSTOM-ITEM-EVENT on CTL.SIDE_NAV
IF :SYSTEM.CUSTOM_ITEM_EVENT = 'ITEM_CLICKED' THEN
  -- read ITEM from the parameter list (see FORMS-USAGE.md), then:
  SET_CUSTOM_PROPERTY('CTL.SIDE_NAV', 1, 'SELECTED', v_item);
  GO_ITEM('<first item of that section>');   -- shows its tab page; use SET_TAB_PAGE_PROPERTY for a hidden section
END IF;
```

The rail never changes the section itself: the form does, and sets `SELECTED` back so the highlight follows.

## Architecture profiles (`.j2` templates)

In addition to legacy `--kind` templates (`string.Template` with `.java.tmpl`), `new_component.py` supports `--spec <component-spec.json>` and `--profile lightweight|structured` using Jinja2-compatible `.j2` templates under `assets/templates/profiles/`:

| Profile | Templates | Output |
|---|---|---|
| **Profile A (`lightweight`)** | `Bean.java.j2`, `Painter.java.j2`, `ComponentPreview.java.j2`, `PainterTest.java.j2`, `FORMS-USAGE.md.j2` | Simple headers, badges, status indicators |
| **Profile B (`structured`)** | `Bean.java.j2`, `Model.java.j2`, `Layout.java.j2`, `Painter.java.j2`, `ComponentPreview.java.j2`, `ModelTest.java.j2`, `LayoutTest.java.j2`, `PainterTest.java.j2`, `FORMS-USAGE.md.j2` | Interactive calendars, timelines, resource grids, complex bars, navigation rails |

Sample domain-neutral specs live under `assets/specs/`:
- `assets/specs/example-lightweight-status.json`
- `assets/specs/example-structured-timeline.json`

`new_component.py` validates every identifier against Java naming rules and keywords, verifies `min_size` / `bean_area` / `visual_states` / `native_fallback`, and rejects unresolved `{{ ... }}` or `{% ... %}` tags. It uses `jinja2` (`StrictUndefined`) if installed, and otherwise uses its built-in zero-dependency strict subset renderer (`{{ var }}`, `{% if %}/{% else %}/{% endif %}`, `{% for x in seq %}/{% endfor %}`).

See [component-architecture.md](component-architecture.md) and [property-and-event-contracts.md](property-and-event-contracts.md).

## Java conventions

`.agent/rules/coding-conventions.md` names Python, TS and C#; Java templates follow the same rules: a file
header (Purpose, Key inputs, Usage, Index of every method), a Javadoc line on every method and class,
`camelCase` methods, `PascalCase` classes, `UPPER_SNAKE_CASE` constants, and methods split before 50 lines or
complexity 10. Keep these when adding a kind.

## Adding a kind

1. Copy `blank/` to `assets/templates/<new-kind>/`.
2. Edit `kind.json` (it is the component's documented API) and the three templates.
3. `new_component.py --kind <new-kind> ... --out "$OFW_WORK_DIR/components/src/x"` and
   `build_component.py` it: no javac warnings, a PNG preview that shows each state.
4. Add a row above and a case to `evals/evals.json`.

Ideas not built: a status pill (badge), a mini chart (sparkline), a progress meter, a signature pad.
