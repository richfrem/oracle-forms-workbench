# Work status and next steps (FEL app, Forms skills, testing, Java components)

Last updated: 2026-12-03. Branch: `feat/fel-container-tests` (**nothing committed yet**; commit, push and
PR only when the owner says so). Detailed task list: [19](19-FEL-TESTING-RULES-AND-PROCESS-BAR.md).
Done items: [completed/FEL-APP-SKILLS-AND-JAVA-COMPONENTS-COMPLETED.md](completed/FEL-APP-SKILLS-AND-JAVA-COMPONENTS-COMPLETED.md).

Goal (owner): a new agent session can build an app like FEL from the skills alone and test it easily,
with business rules visibly tied to how they are enforced and to the tests that prove them.

## Where things stand

| Workstream | Status |
|---|---|
| FEL app (database, forms, menu, library, theme) | Done; merged (PR #71) |
| Skills: databases, database objects, testing | Done; merged (PR #71) |
| Host tests: scenarios 5/5, Robot 2/2 | Done before today's layout change; **must be rerun** |
| Container tests 3/3, leak fixed, HTML dashboard | Done before today's layout change; **must be rerun** |
| Java components skill + process bar + BC header | Done; seen by the owner in FSAL |
| Review gaps from the Codex review (plan 19 section A) | Open |
| Business-rule catalogue and rule-to-test report (plan 19 section B) | Open |
| Design-system skill update (plan 19 C6) | Flagged; owner to confirm |

## NEXT (start here)

1. **Rerun every test against the new layout** (plan 19 C4). The request form moved down 36 px, the lines
   show 5 rows, the header is now a Java bean, and the forms must run with `[fel]`.
   - Host scenarios: `run_scenario.py examples/fel/tests/ui_scenarios/*.json` (they now pass `config: fel`).
   - Host Robot: add `config=fel` to `Open Form As` in `assets/robot-host/fel_host.robot`.
   - Container: `FORMS_CONFIG=fel XVFB_SCREEN=1440x1024x24 podman compose run --rm forms-ui-runner tests/suites`;
     recapture anchors that moved (request title, Equipment no., Quantity) with the capture suite.
   - Add a scenario check per status on the trace line `STAGES ... = ...`.
   - Tell the owner before host runs (FSAL takes over the screen); rebuild the dashboard.
2. **Commit checkpoint** when the owner says so (branch, PR, merge).
3. Plan 19 section A, in order: A5 stale status text, A6 close only our FSAL, A4 "not verified" labels,
   A3 report sources, A2 window-only screenshots, A7 contracts; then A1 the end-to-end build guide
   (include the Java components and process-bar pattern, C5).
4. Plan 19 section B: rules catalogue (`rules.json`), `manage_rules.py`, rule ids on tests, HTML rules
   report, implementation reference.
5. C6 (flagged): fold the header and process-bar patterns back into the `bc-gov-design-system` skill
   (that repo's release flow).
6. Close-out (D): audits, second Codex review, owner demo.

## Backlog (owner ideas, not started)

- **Chevron navigation instead of tabs** (owner, 2026-12-03). Legacy forms often have many tab pages
  (eight or more). Replace the tab canvas with a step or section navigator: a chevron bar (Java bean, a new
  factory kind, for example `section-nav`) whose click shows one section and hides the others, so the user
  sees where they are, what is complete and what is next. Ideas to work out:
  - Sections as stacked canvases (`SHOW_VIEW` / `HIDE_VIEW`) or item groups shown and hidden; the bean's
    click event (`STAGE_CLICKED`) calls one `show_section(n)` procedure.
  - Section states: complete, current, has errors, not started; free navigation or gated (a section opens
    only when the previous one is valid), the gate checked in PL/SQL, rules still in the database.
  - Keyboard access: the bean is not keyboard navigable, so add menu items or keys (for example
    Ctrl+Page Down) that call the same procedure; accessible description on the bean.
  - Tests: trace `SECTION n` on every change; a scenario per section path; a screenshot per section.
  - Try it first on a FEL form or a converted legacy form with many tabs; document the pattern in the
    modern-look reference and the design-system skill (with C6).

## Facts to remember tomorrow

- Run FEL with `launch_fsal.py fel_search.fmx --config fel --width 1400 --height 900` (as a test user,
  password from `.env`).
- Jars: `<Oracle Home>/forms/java/fel_process_bar.jar`, `fel_app_header.jar`; section `[fel]` in the
  AdminServer `formsweb.cfg` (backups in `$OFW_WORK_DIR/backups`).
- Component previews: `$OFW_WORK_DIR/components/<name>/<name>-preview.png`.
- Test dashboard: `$OFW_WORK_DIR/test-results/index.html`.
- Screenshots of the current look: `examples/fel/screenshots/` (shown in the FEL README).
