# Work status and next steps (FEL app, Forms skills, testing, Java components)

Last updated: 2026-12-03 (evening). Priorities: [ROADMAP.md](ROADMAP.md); board: [README.md](README.md). Branch: `feat/csc-example-app`. Task lists: [19](done/19-FEL-TESTING-RULES-AND-PROCESS-BAR.md) (closed), [24](backlog/24-FEL-TEST-RERUN-AND-REVIEW-FIXES.md),
[20](done/20-CSC-WORKFLOW-NAVIGATION-EXAMPLE-APP.md) (done), [23](backlog/23-CSC-TABS-COMPARISON-AND-ROBOT-TESTS.md), [21](in-progress/21-STANDARD-APP-BUILD-GRAPH-PROCESS.md) (in progress).
Done items: [FEL](done/FEL-APP-SKILLS-AND-JAVA-COMPONENTS-COMPLETED.md),
[CSC and rules](done/CSC-EXAMPLE-APP-AND-RULES-COMPLETED.md).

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
| Business-rule catalogue, `manage_rules.py`, rules report, sign-off (plan 19 section B) | Done with CSC |
| CSC example app, variant 1 (plan 20) | Rules and UAT signed off; about 90%: database, rules, 35/35 database tests, 8/8 form scenarios (46 checks), beans, forms built; tabs screen, Robot tests, screenshots open |
| Standard build process (plan 21) | Backlog |
| Design-system skill update (plan 19 C6) | Flagged; owner to confirm |

## NEXT (start here)

0. Done 2026-12-03: CSC rules reviewed and signed off, UAT signed off (`check --require-uat` passes).
   Optional: owner screenshots 01-05 for the CSC README.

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
4. Plan 19 section B: done with CSC; still to do: a rules catalogue for FEL.
5. C6 (flagged): fold the header and process-bar patterns back into the `bc-gov-design-system` skill
   (that repo's release flow).
6. Close-out (D): audits, second Codex review, owner demo.
7. **Finish CSC variant 1** (now plan [23](backlog/23-CSC-TABS-COMPARISON-AND-ROBOT-TESTS.md); plan 20 is done): `CSC_CASE_TABS` comparison screen,
   Robot tests, screenshots; rerun FEL's scenarios (the driver's typing changed; not verified since).
7b. **Plan 21 (backlog): standard build and modernize process**: app spec, `building-oracle-forms-apps` skill
   with an app kit, graph templates run with `orchestrating-agent-work`, owner sign-off before each build;
   an interactive interview for six cases, with rules reviewed one by one or per form (21.11).
8. Field-usage-by-status query for legacy forms (which fields matter in which status): part of plan 21.7.

## Ideas delivered

The chevron-navigation backlog idea (show what fits the status and role instead of many tabs) was built as
CSC variant 1 (plan 20); its design notes are in that plan and the Java components skill's `forms-side.md`.

## Facts to remember tomorrow

- Run FEL with `launch_fsal.py fel_search.fmx --config fel --width 1400 --height 900` (as a test user,
  password from `.env`).
- Jars: `<Oracle Home>/forms/java/fel_process_bar.jar`, `fel_app_header.jar`; section `[fel]` in the
  AdminServer `formsweb.cfg` (backups in `$OFW_WORK_DIR/backups`).
- Component previews: `$OFW_WORK_DIR/components/<name>/<name>-preview.png`.
- Test dashboard: `$OFW_WORK_DIR/test-results/index.html`.
- Screenshots of the current look: `examples/fel/screenshots/` (shown in the FEL README).
- Setup on another machine, including Windows 11 (WSL2): `examples/fel/SETUP.md` (Windows steps not yet run for FEL).
