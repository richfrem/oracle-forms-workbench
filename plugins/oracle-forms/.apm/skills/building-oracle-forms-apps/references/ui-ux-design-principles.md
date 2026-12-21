# UI and UX design principles for Forms apps

The standard every app follows before a form is built. Lessons come from the JusticeFlow build (Waves 5-6): black rectangles, clipped labels, raw action codes, typed IDs and a desktop look that differed from the headless screenshots. Evidence marked *measured* was seen or computed; *not verified* is a hypothesis.

## Contents

- [Four questions before any form](#four-questions-before-any-form)
- [Design hierarchy](#design-hierarchy)
- [What business users never see](#what-business-users-never-see)
- [Design activities in the lifecycle](#design-activities-in-the-lifecycle)
- [Evidence rules](#evidence-rules)

## Four questions before any form

1. What is the business user trying to accomplish (the task, not the table)?
2. Which native Forms interaction pattern supports it ([native-forms-interaction-patterns.md](native-forms-interaction-patterns.md))?
3. Is a custom component genuinely necessary ([component-selection-guide.md](component-selection-guide.md))?
4. How will usability be verified in the actual runtime (desktop FSAL, not only headless)?

Record the answers per screen in the workspace design (`assets/workspace-design-template.md`) and tick `assets/ui-design-checklist.json`; `scripts/check_ui_design.py` fails an incomplete one.

## Design hierarchy

Use the first level that meets the need.

1. Native Forms items, canvases, alerts, LOVs and editors.
2. Reusable native patterns: property classes, visual attributes, object libraries, one shared PL/SQL library for headings, empty states and the dirty-state prompt.
3. An existing reusable Java component from the catalogue.
4. A new Java component, only for a meaningful usability gap the levels above cannot close.

Java is never the default route to a modern look. Weigh maintainability, accessibility (keyboard, focus), deployment (jar, `formsweb.cfg`, signing), runtime compatibility, test effort and long-term support. Each new component has a native fallback.

## What business users never see

Row versions, idempotency keys, internal action codes, surrogate IDs typed by hand, role or policy names, error codes such as `ORA-20100`, and security mechanics. Show business words, names and dates. Exceptions need an explicit requirement. Choose records from lists; never ask a person to type an ID.

## Design activities in the lifecycle

| Stage | Design activity | Output |
|---|---|---|
| Requirements | Name staff personas, their tasks and usability needs | persona list, task list |
| Design | Pick a native pattern per task; justify any component | workspace designs, component decisions |
| Implementation | Apply the shared conventions ([visual-design-system.md](visual-design-system.md)); layout lint on every build | clean `layout_lint.py` |
| Verification | Real FSAL screenshots on the desktop; exercise the business interactions through persona scenarios | screenshots with environment record |
| Refinement | Persona feedback drives at most three bounded screenshot iterations; remaining polish is queued | iteration log, deferred list |

## Evidence rules

- A clean XML lint or a headless (Xvfb) screenshot is **not** evidence of desktop quality. JusticeFlow's desktop FSAL showed more clipping and overlap than the headless runs. Record both environments with `scripts/display_env.py`.
- Defaults come from runtime measurement on the target platform, not from universal dimensions. Test at the supported screen sizes and display scalings.
- Visual acceptance belongs to the requestor; never report it on their behalf.
