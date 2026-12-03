# Completed: FEL example app, Forms skills, testing and Java components (2026-12-02 to 2026-12-03)

What was built and verified for the FEL ("Field equipment loans") example app and the oracle-forms
skills it grew. Each item names its evidence. Open work is in
[19](../in-progress/19-FEL-TESTING-RULES-AND-PROCESS-BAR.md) and [WORK-STATUS-AND-NEXT](../WORK-STATUS-AND-NEXT.md).

## Merged to main (PR #71, squash `d446ad4`)

| # | Item | Evidence |
|---|---|---|
| 1 | FEL database: `FEL_OWNER` schema, roles, five test accounts, `FEL_API` package (every change goes through it; 18 rule errors `ORA-20001`..`20010`), VPD office isolation, unified audit, seed data from CSV | `examples/fel/sql/`, `tests/db_tests.py` all PASS |
| 2 | FEL forms: `FEL_SEARCH`, `FEL_REQUEST`, menu `FEL_MENU`, library `FEL_COMMON`, BC Design System theme library, generated as XML, schema-checked, compiled as `FEL_BUILD` | `examples/fel/forms/build_forms.sh`: 5 compiled, 0 failed |
| 3 | Role-based buttons and menus as presentation only; the database enforces | `fel_common.pld`, AGENTS key findings |
| 4 | Skill `connecting-to-oracle-databases` | audits PASS |
| 5 | Skill `working-with-oracle-database-objects` | audits PASS |
| 6 | Skill `testing-oracle-forms-apps`: scenarios (find, act, see, prove), host driver (accessibility tree + `java.awt.Robot`), test-mode trace, SQL checks | 5 scenarios, 38 checks PASS |

## On branch `feat/fel-container-tests` (not yet committed)

| # | Item | Evidence |
|---|---|---|
| 7 | Host Robot Framework suite (`FsalHostLibrary.py`) | 2/2 PASS |
| 8 | Headless container runner (`linux/amd64`, Xvfb, SikuliX, DatabaseLibrary): anchors captured, FEL suite | 3/3 PASS at `XVFB_SCREEN=1440x1024x24` |
| 9 | `forms-test-net` working after a Forms restart; the two networks explained | `architecture.md` "Containers and networks" |
| 10 | HTML test dashboard: template + `build_test_report.py` | `$OFW_WORK_DIR/test-results/index.html` |
| 11 | How the owner sees the app and the screenshots | `testing-oracle-forms-apps/references/reports-and-seeing-the-app.md` |
| 12 | Independent review by Codex (persona Astra): PASS WITH GAPS; gaps listed in plan 19 section A | review notes in the session scratchpad |
| 13 | Credential leak in Robot logs fixed: `fsal-launch.sh` reads the password from the environment; the entrypoint fails a run whose results contain it | rerun 3/3, 0 hits |
| 14 | Unique purpose per run; exact-row database check; smoke test waits for its anchor | `fel_request.robot`, `00_smoke.robot` |
| 15 | Container results written outside the repo | `compose.yml` volume `$OFW_WORK_DIR/test-results/container` |
| 16 | New skill `building-forms-java-components` (scaffolded with the authoring-skills factory): component factory with kinds `process-bar`, `page-header`, `blank`; build against `frmall.jar` (`--release 17`); headless PNG preview; deploy to `forms/java` + formsweb.cfg section with backup and served check | audits PASS (source, installed); all three kinds build with no javac warnings |
| 17 | FEL process bar (`fel.components.ProcessBar`): full-width Draft › Submitted › Decision strip under the header, set from the request status, a click explains the stage | owner saw Draft, Rejected and Approved in FSAL |
| 18 | FEL application header (`fel.components.AppHeader`, kind `page-header`): white band, BC Sans title, who and where on the right, gold border; replaces the navy display-item band in both forms | owner saw it in FSAL ("looks way better") |
| 19 | formsweb.cfg section `[fel]` (`archive=frmall.jar,fel_process_bar.jar,fel_app_header.jar`); FSAL downloaded both unsigned jars; no server restart | FSAL log, `deploy_component.py` PASS |
| 20 | FEL launchers use `[fel]`: scenario `launch.config`, host Robot `Open Form As ... config=` | written; tests not yet rerun (see next steps) |
| 21 | Docs: AGENTS key findings and skill index, `architecture.md`, README, FEL README, change log rows | this branch |

## Lessons kept in the skills

- `frmall.jar` 14.1.2 is Java 17 bytecode: compile components with `--release 17`.
- Copying a jar to `forms/java` is not enough: the app's formsweb.cfg section must list it in `archive`.
- Keep drawing in a plain-AWT painter class: it previews headless, so the bean was right on its first run.
- Robot logs keyword arguments and process command lines: never pass a password as an argument.
- WebLogic listens only on the networks a container had at start.
