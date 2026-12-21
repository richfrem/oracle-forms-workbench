# Property and event contracts

Every custom Java component needs a single, explicit contract shared by scaffolding, standalone tests, `FORMS-USAGE.md`, and Forms PL/SQL integration.

See [component-event-lifecycle.mmd](diagrams/component-event-lifecycle.mmd) for the full sequence diagram.

## Contents

- [Single source of truth (`component-spec.json`)](#single-source-of-truth-component-specjson)
- [String serialization and validation](#string-serialization-and-validation)
- [Stale state and data refresh](#stale-state-and-data-refresh)
- [Event contracts and untrusted intent](#event-contracts-and-untrusted-intent)
- [Native fallback strategy](#native-fallback-strategy)

## Single source of truth (`component-spec.json`)

For profile-based scaffolding (`new_component.py --spec`), define the component once in JSON:

| Field | Required | Type / Values | Purpose |
|---|---|---|---|
| `name` | yes | `PascalCase` Java class name (`^[A-Z][A-Za-z0-9]{1,40}$`) | Bean class prefix (e.g. `StatusBadge`, `ResourceTimeline`). |
| `package` | yes | lowercase dotted Java package | Package for Bean, Model, Layout, Painter, Preview, and Tests. |
| `profile` | yes | `"lightweight"` or `"structured"` | Selects Profile A (Bean + Painter) or Profile B (Bean + Model + Layout + Painter). |
| `jar` | no | plain filename ending in `.jar` | Defaults to `<snake_name>.jar`. |
| `summary` | yes | non-empty string | One-line description for `FORMS-USAGE.md` and `component.json`. |
| `interactive` | yes | boolean | Controls cursor, mouse/keyboard listeners, and focus handling. |
| `min_size` | yes | `{"width": int, "height": int}` | Minimum intended component dimensions (positive integers). |
| `bean_area` | no | `{"width": int, "height": int}` | Suggested default Bean Area dimensions (defaults to `min_size` or larger). |
| `visual_states` | yes | non-empty list of strings | States the painter distinguishes (e.g. `["normal", "empty", "selected", "disabled", "error"]`). |
| `native_fallback` | yes | non-empty string | How the form degrades if the JAR is missing or blocked. |
| `properties` | yes | list of property objects | `name` (`UPPER_SNAKE_CASE`), `direction` (`"set"` \| `"get"`), `type` (`"string"` \| `"int"` \| `"bool"` \| `"float"` \| `"list"`), `default`, `example`, `meaning`. |
| `events` | yes (may be `[]` if non-interactive) | list of event objects | `name` (`UPPER_SNAKE_CASE`), `parameters` (list of `{name, type, meaning}` or strings), `meaning`. |
| `preview` | no | `{"width": int, "height": int, "cases": [...]}` | Headless PNG preview dimensions and representative cases. |

Identifiers are validated against strict regexes (and Java reserved words are rejected). Any unresolved template placeholder (`{{ ... }}` or `{% ... %}`) aborts generation.

## String serialization and validation

In Oracle Forms, `SET_CUSTOM_PROPERTY` and `GET_CUSTOM_PROPERTY` exchange values as strings (confirmed on Forms 14.1.2). Because PL/SQL callers or malformed test inputs can pass empty, out-of-range, or invalid strings:

1. **Never throw `NumberFormatException` from `setProperty()`:** parse integers/floats through a safe helper that falls back to the documented default (or records a validation warning/error flag in the Model) and clamps numeric values to safe bounds (e.g. `FONT_SIZE` in `9..24`, `SCALE` in `0.75..3.0`).
2. **Treat `null` as empty string `""`:** clear lists cleanly when passed `""` so session switches never leak previous records.
3. **Validate delimited records strictly:**
   - Document the delimiter (`|` between entries, `~` between fields).
   - Skip malformed entries with fewer than the required fields.
   - Reject negative or inverted numeric ranges (`end <= start`, negative indices).
   - Enforce an explicit item cap (e.g. `MAX_ITEMS`) to protect client memory and repaint time.
   - Validate foreign indices against the loaded container (e.g. check `laneIdx < lanes.size()` at validation/model time, not only during paint).
4. **Normalize enums/statuses:** lowercase, trim, and map unknown values to an explicit safe state (such as `unknown` or `normal`) rather than silently pretending they are `confirmed` or `success` when visibility matters.
5. **Render strictly as plain text:** never interpret HTML tags in property values.

## Stale state and data refresh

When the server pushes a new dataset (e.g., query refresh, date change, user logout/switch):

- **Revalidate `SELECTED` / `SELECTED_ID` against the new items.** If the previously selected ID no longer exists in the refreshed dataset (or the dataset is empty), clear the selection automatically.
- **Reset or clamp scroll offset** so the view is never stranded past the end of the refreshed list.
- **Reset hover and keyboard cursor** to valid bounds (or `0` when empty).
- **Avoid coupling refresh order:** if Forms sends `ITEMS` and `LANES` in separate `SET_CUSTOM_PROPERTY` calls, retain parsed raw entries or validate cleanly when either list changes so the final state is consistent regardless of call order.
- **Support explicit empty/error/unavailable states** so a failed or empty server load clears old data instead of displaying stale records.

## Event contracts and untrusted intent

- **Event names and parameter names** use `UPPER_SNAKE_CASE` constants registered via `ID.registerProperty(...)`.
- **Stable identifiers over positions** when items can be filtered, sorted, or refreshed (prefer `ITEM_ID` or `SLOT_KEY` in addition to or instead of a raw 0-based index).
- **Action codes or event metadata** describe what was clicked without asserting permission (e.g. `SLOT_SELECTED` with `LANE`, `START_MIN`, `END_MIN`; `ITEM_SELECTED` with `ITEM_ID`, `STATE`).
- **One dispatch path** for mouse and keyboard activation so both produce identical event payloads.
- **Untrusted intent rule:** Forms PL/SQL MUST treat every `WHEN-CUSTOM-ITEM-EVENT` payload as untrusted user input:
  1. Re-validate required fields and bounds in PL/SQL.
  2. Call the authoritative database API package, which enforces roles, row-level access (VPD), and state transitions.
  3. Only update the Bean's displayed selection/state after the server accepts the operation.
  4. On refusal, display the database error message cleanly and keep the Bean showing authoritative state.

## Native fallback strategy

Every component specification must declare how the screen remains usable when the JAR is missing, blocked, or cached stale:

- For **headers/badges**: display the same text in standard Forms display items or window title.
- For **navigation rails**: mirror entries in a Forms menu (`Go to`) or tab pages / standard buttons.
- For **calendars/timelines/grids**: provide a standard Forms multi-record block or LOV showing the same rows and actions.

> **API note:** Oracle Forms `ID.registerProperty`, `VBean.setProperty(ID, Object)`, `VBean.getProperty(ID)`, and `CustomEvent(IHandler, ID)` are documented in the Oracle Forms Java API (`frmall.jar`, Forms 14.1.2) and confirmed on this testbed. The `component-spec.json` format, stale-selection clearing rules, and untrusted-intent pattern are recommendations of this skill.
