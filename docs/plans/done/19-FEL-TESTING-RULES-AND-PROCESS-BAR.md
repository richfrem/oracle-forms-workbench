# 19: FEL testing hardening, business-rule traceability and a process bar

**Status (2026-12-11): closed.** The FEL app, skills, Java components, container runner, dashboard and rule traceability (B2-B5) are done. Open items moved: A1, C5 and B1 to [plan 21](../in-progress/21-STANDARD-APP-BUILD-GRAPH-PROCESS.md) (21.15, 21.16); the test rerun C4 and review fixes A2-A7 to [plan 24](../backlog/24-FEL-TEST-RERUN-AND-REVIEW-FIXES.md); C6 (design-system skill, separate repo) is flagged for the owner and listed in plan 24; close-out D goes with whichever plan finishes.

Tracks the work on branch `feat/fel-container-tests` after PR #71 (FEL example app and the
`testing-oracle-forms-apps` skill). Update the status column as each item lands; mark anything not
run as **not verified**.

Success criterion (owner): a new agent session can build an app like FEL from the skills alone and
test it easily, and every documented business rule is visibly tied to how it is enforced and to the
tests that prove it.

## Done

| # | Item | Evidence |
|---|---|---|
| 1 | FEL app: schema, VPD, audit, BC theme OLB, PLL, menu, 2 forms | PR #71 (`d446ad4`) |
| 2 | New skills: connecting-to-oracle-databases, working-with-oracle-database-objects, testing-oracle-forms-apps | PR #71 |
| 3 | Host scenarios 5/5 and host Robot suite 2/2 | `$OFW_WORK_DIR/test-results/scenarios`, `robot-results` |
| 4 | Container runner (Xvfb, SikuliX, DatabaseLibrary): anchors captured, 3/3 | 2026-12-03, `XVFB_SCREEN=1440x1024x24` |
| 5 | `forms-test-net` working (Forms restart); the two networks explained | `architecture.md`, AGENTS, README |
| 6 | HTML test dashboard: template plus `build_test_report.py` | `$OFW_WORK_DIR/test-results/index.html` |
| 7 | Reference: reports and how the owner sees the app | `references/reports-and-seeing-the-app.md` |
| 8 | Independent review (Codex, persona Astra): PASS WITH GAPS | scratchpad `astra-review/final.md` |
| 9 | Credential leak in Robot logs fixed: `fsal-launch.sh` reads the password from the environment; entrypoint fails the run if any result file contains it | rerun 3/3, 0 hits (2026-12-03) |
| 10 | Unique purpose per run; database check asserts exactly one row | `fel_request.robot` |
| 11 | Smoke test waits for the `search_ready` anchor instead of a fixed sleep | `00_smoke.robot` |
| 12 | Container results written outside the repo | `compose.yml` volume `$OFW_WORK_DIR/test-results/container` |
| 13 | New skill `building-forms-java-components`, scaffolded with the authoring-skills factory: component factory (`new_component.py`, kinds `process-bar` and `blank`), `build_component.py` (javac `--release 17` against `frmall.jar`, jar, headless PNG preview), `deploy_component.py` (jar to `forms/java`, formsweb.cfg section, backup, served check) | audits PASS (source and installed), 2026-12-03 |
| 14 | FEL process bar: Java bean `fel.components.ProcessBar` as a full-width strip under the header, driven by `SHOW_STAGES` from the request status, click explains the stage; jar `fel_process_bar.jar`, section `[fel]` | seen by the owner in FSAL: Draft, Rejected, Approved (2026-12-03) |
| 15 | FEL launchers use `[fel]`: scenario `launch.config`, host Robot `Open Form As ... config=` | written; scenarios not yet rerun |
| 16 | Third factory kind `page-header`; FEL header is now the Java bean `fel.components.AppHeader` (white band, BC Sans title, who and where, gold border) in both forms; `[fel]` lists both jars | owner saw it in FSAL with the process bar (2026-12-03) |

## A. Remaining review items

| # | Item | Status |
|---|---|---|
| A1 | End-to-end build guide `compiling-and-running-oracle-forms/references/building-a-forms-application.md` with a worked vertical slice, linked from the skills and the FEL README | open |
| A2 | Host screenshots: window only (no whole-desktop fallback); default root under `OFW_WORK_DIR` | open |
| A3 | Report: run id, sources table with timestamps, screenshots embedded | open |
| A4 | Scenario steps without `expect` labelled "no error observed (not verified)"; expects required at checkpoints; unique scenario data | open |
| A5 | Stale status text: AGENTS, SKILL constraint 7, `test-frameworks.md`, `test-architecture.mmd`, container-runner anchor text (1440), generator docstring | open |
| A6 | `run_scenario.py` closes only the FSAL it started (`--replace-running`) | open |
| A7 | Expected-error contract for the host Robot library; `security-hardening.md` secure-role wording; unattended compile path | open |

## B. Business-rule traceability (owner request 2026-12-03)

Today the 18 rules raised by FEL's database code (`ORA-20001`..`20010`) and the role table in the FEL README are
not numbered, and no test names the rule it proves.

| # | Item | Status |
|---|---|---|
| B1 | Rules catalogue per app (`examples/fel/rules/rules.json`): id, statement, roles, database enforcement (object, error code), UI support, source | done for CSC (`examples/csc/rules/csc-rules.json`); FEL catalogue open |
| B2 | `manage_rules.py` in testing-oracle-forms-apps: add, list, check (rule without a test, test naming an unknown rule, error code without a rule) | done (`manage_rules.py` list, add, check, report, signoff) |
| B3 | Rule ids on every test: scenario `rules` field, Robot `[Tags]`, `db_tests.py` | done for CSC database tests; scenario `rules` field supported; Robot tags documented |
| B4 | HTML rules report (BC style): one card per rule with enforcement, UI, tests and last result; gaps in red; linked from the test dashboard | done (`rules-report.html`, search and filters, sign-off banner; test report reads `--results`) |
| B5 | Reference: how each rule is implemented in the database and in the UI; rule-first workflow in the build guide | done (`business-rules-and-tests.md`); build-guide part moves to plan 21 |

## C. Process bar (owner request 2026-12-03; built as a Java bean)

A stage bar across the top of the request form (Draft, Submitted, Decision), like a business process flow
in Dynamics 365: done stages ticked, the current one highlighted, a one-line "next step" hint and the
next action button enabled only when its rule is met. Display only; the database still enforces
every transition (B1 rules).

| # | Item | Status |
|---|---|---|
| C1 | Options compared (styled items, iconic chevron buttons, Java bean); owner chose the Java bean | done |
| C2 | Built as a Java bean (the owner's choice) instead of option 1: items 13-14 above | done |
| C3 | Chevron icon spike | dropped: the bean draws real chevrons |
| C4 | Tests: scenario `expect` on the `STAGES ... = ...` trace line per status; container anchor of the bar; rerun scenarios, host Robot and container with `[fel]` (`FORMS_CONFIG=fel`) | **next** |
| C5 | Fold the pattern into the build guide (A1) | open |
| C6 | **Flag: update back to the `bc-gov-design-system` skill** (its Oracle Forms mode): add the process-bar pattern, its colours per state and a pointer to building-forms-java-components; release through that repo's flow (branch, PR, merge, global install) | flagged, owner to confirm |
| C8 | Chevron section navigator instead of many tab pages | done in CSC (plan [20](../done/20-CSC-WORKFLOW-NAVIGATION-EXAMPLE-APP.md), variant 1) |
| C7 | Bar label size: Forms scales its fonts, the bean does not; set `FONT_SIZE` from the form if the owner wants it larger | open (owner called the look "perfect") |

## D. Close-out

Audits (authoring-skills, authoring-plugins), rebuild the dashboard, change log, a second review pass,
then commit and PR when the owner says so.

## Order

Next: **C4** (rerun every test with `[fel]` against the new layout and header, recapture moved anchors,
add stage checks); see [WORK-STATUS-AND-NEXT](../WORK-STATUS-AND-NEXT.md). Docs for items 13-16 are done. Then A5, A6, A4, A3, A2, A7 (small, unblock the reports),
then A1 (the guide B and C add to), then B1-B5, then C5-C7, then D.
