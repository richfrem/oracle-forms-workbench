# Completed: CSC example app (variant 1 core) and business-rule traceability (2026-12-03)

Done items from [plan 20](../in-progress/20-CSC-WORKFLOW-NAVIGATION-EXAMPLE-APP.md) and plan 19 section B. Remaining
work stays in those plans and in [plan 21](../backlog/21-STANDARD-APP-BUILD-GRAPH-PROCESS.md). Verified on macOS.

| # | Item | Evidence |
|---|---|---|
| 1 | CSC design chosen (Astra, Codex) and variant 1 decided by the owner: the chevrons are the navigation; variant 2 (`section-nav`) later | plan 20 Decision |
| 2 | Database: `CSC_OWNER` (no login), 11 accounts, one role, tables with version, notes and events append-only, `CSC_API` (11 operations, state machine, rule-ID messages, no commits inside), views, grants, VPD, audit, seed at every status | `examples/csc/sql`, `install.sh` reruns cleanly |
| 3 | Uninstall ends the app's open sessions first (an FSAL window blocked `DROP USER`, ORA-01940, and left a half install) | `00_uninstall.sql` |
| 4 | 24-rule catalogue with database enforcement, error and screen support per rule | `examples/csc/rules/csc-rules.json` |
| 5 | 35 database tests tagged with rule IDs, 35/35, every rule covered | `examples/csc/tests/db_tests.py --json` |
| 6 | `manage_rules.py` (list, add, check, report, signoff) and `rules-report.html` with search and filters, sign-off banner | testing skill; `business-rules-and-tests.md` |
| 7 | Owner sign-off of rules before any build or change: fingerprint, `check` fails when rules change after sign-off | CSC signed off by the owner (2026-12-03, fingerprint `b87adc5bff546729`) |
| 8 | Test report reads an app's results JSON (`--results`), search and status/runner filters; scenario results carry `rules` | `build_test_report.py`, `run_scenario.py` |
| 9 | Process-bar template: optional `SELECTED` stage (gold underline) for chevron navigation; CSC header and bar from the factory, compiled without warnings, deployed to `[csc]` | components skill, previews in `examples/csc/screenshots` |
| 10 | Forms: CSC_SEARCH ("Waiting for me" from `CSC_API.ACTIONS`), CSC_CASE (six stacked-canvas sections driven by the bar, side panel, next-step line, readable history), CSC_MENU (Go to), csc_common; 5/5 compiled first time | owner drove it in FSAL (screenshots in the session) |
| 11 | `create_env.py --generate` makes `CSC_TEST_PASSWORD`, `CSC_BUILD_PASSWORD` and adds keys missing from an older `.env` | testbed skill |
| 12 | CSC README and SETUP | `examples/csc/` |
| 13 | Plan 21 written: standard build and modernize process (spec, skill, graph templates, sign-off gates) | `docs/plans/backlog/21-...` |
| 14 | Form tests: 8 rule-tagged scenarios, 46 checks, all passed; found and fixed `ROLLBACK` clearing the form, `GO_BLOCK` into an all-read-only block, the driver losing Shift, the uninstall not waiting for killed sessions | `examples/csc/tests/ui_scenarios/`; `test-layers-and-coverage.md` |
| 15 | Acceptance criteria with every rule (32, one JSON with review and UAT results); `manage_rules.py` `review`, `uat`, `checklist`, `--all`; generated `UAT-CHECKLIST.md` | `csc-rules.json`, `business-rules-and-tests.md` |
| 16 | Interactive owner review (mode question, one by one or as a set, completeness and improvement questions) | `owner-signoff-and-uat-guide.md` |
| 17 | Owner rules review (24 approved) and rules sign-off; UAT (24 criteria passed as a set) and UAT sign-off; `check --require-uat` passes | 2026-12-03, by the owner |
