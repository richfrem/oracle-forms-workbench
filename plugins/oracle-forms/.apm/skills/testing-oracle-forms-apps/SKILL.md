---
name: testing-oracle-forms-apps
description: "Tests running Oracle Forms applications end to end on macOS: writes and runs business scenarios (Given/When/Then, happy path and refusals) that drive the Forms Standalone Launcher (FSAL) without screenshots: the accessibility tree to find items, java.awt.Robot to act, a test-mode trace to see, SQL as the test user to prove. Also covers test screenshots and choosing tools (Robot Framework, SikuliX, Java Access Bridge, OATS). Also keeps a business-rules catalogue (JSON) tied to the database and the tests, with an HTML rules report. Use when asked to test, verify or demo a form or Forms app, drive its menus and buttons, check a role's buttons, write UI tests, or document business rules against tests. Not for compiling or launching forms (use compiling-and-running-oracle-forms), database objects (use working-with-oracle-database-objects) or Rust-vs-14c parity (use testing-forms-parity)."
---

# Testing Oracle Forms Apps

Drives a live form in FSAL like a user and proves the result, with scenarios that a person can read and a script can run. Verified on the FEL example app (5 scenarios, 38 checks) and CSC (8 scenarios, 46 checks, plus 35 rule-tagged database tests), 2026-12-03, all passed.

## Contents

- [Constraints](#constraints) • [Quick start](#quick-start) • [Modes](#modes) • [Workflow](#workflow) • [Scripts](#scripts) • [Dependencies](#dependencies) • [Verification](#verification) • [References](#references)

## Constraints

1. **Find, act, see, prove.** Never type or click blind: every step is checked against the form's trace, and the end state against the database. Stop at the first surprise.
2. **Passwords only from environment variables** (load the git-ignored `.env`); scenario files name the variable, never the value. SQL checks send credentials on standard input.
3. **Tell the person before a run**: FSAL takes over the screen, and a click from them breaks the run. One FSAL runs at a time; the runner closes any open one.
4. **The trace is test mode only**: off by default, switched on with a form parameter passed as `otherparams=UI_TRACE=Y`, written outside the repository.
5. **Screen Recording and Accessibility permissions are the person's to grant**; never change them. Without Screen Recording there are no screenshots: say so, ask the person for one when the look matters.
6. **Menus and dialogs in one Robot run** (`seq`); an exit dialog's default button saves.
7. Mark anything not run as not verified (Windows, Robot Framework, SikuliX, OATS).

## Quick start

```bash
set -a; source .env; set +a; S=plugins/oracle-forms/.apm/skills/testing-oracle-forms-apps/scripts
python3 $S/run_scenario.py examples/fel/tests/ui_scenarios/01_clerk_submits_request.json
python3 $S/drive_fsal_ui.py list                                  # what is on screen, by role and label
python3 $S/drive_fsal_ui.py --trace "$OFW_WORK_DIR/fel/ui-trace.log" click AXButton "Search"
```

## Workflow

1. Make sure the form can be tested: items have prompts, hints or labels; the form has a test-mode trace ([driving-and-testing-fsal.md](references/driving-and-testing-fsal.md#see-a-trace-test-mode-in-the-form)); it is compiled and deployed (compiling-and-running-oracle-forms).
2. Explore once by hand with `drive_fsal_ui.py list` and single steps to learn the locators and trace messages.
3. Write one scenario per business rule, happy path and refusals ([scenarios.md](references/scenarios.md)), tagged with the rule IDs from the app's rules catalogue ([business-rules-and-tests.md](references/business-rules-and-tests.md)). `--dry-run` it.
4. Run it with `run_scenario.py`; read PASS/FAIL per step. On a failure, fix the form or the scenario, not the check.
5. Build the test and rules reports and show them, with screenshots ([reports-and-seeing-the-app.md](references/reports-and-seeing-the-app.md), [test-screenshots.md](references/test-screenshots.md)); the owner then does UAT and signs off, guided by [owner-signoff-and-uat-guide.md](references/owner-signoff-and-uat-guide.md).
6. Record what you ran and learned in the change log and the owning reference.

## Modes

| Mode | Use when | Entry point | Status |
|---|---|---|---|
| Scenarios (host) | Develop and prove rules on a Mac | `scripts/run_scenario.py` | Verified, 38/38 checks |
| Robot on host | Robot reports over the same driver | `scripts/FsalHostLibrary.py`, `assets/robot-host/` | Verified, 2/2 |
| Robot in container | Same run on macOS and WSL2, headless, screenshots | `assets/container-runner/` | Verified on macOS, 3/3 |

Container and Robot details: [container-runner.md](references/container-runner.md). Every data-changing test checks the screen **and** the database.

## Scripts

| Script | Purpose |
|---|---|
| `scripts/run_scenario.py` | Run one scenario JSON: launch as the test user, steps with trace checks, SQL checks, PASS/FAIL/SKIP report; exit 1 on failure |
| `scripts/drive_fsal_ui.py` | One step at a time: `list`, `click`, `dclick`, `fill`, `key`, `seq`; prints new trace lines, stops on an unexpected error |
| `scripts/fsal_robot.java` | `java.awt.Robot` commands (run as a source file with `-Dapple.awt.UIElement=true`) |
| `scripts/FsalHostLibrary.py` | Robot Framework keyword library over the same driver, with evidence screenshots |
| `scripts/build_test_report.py` | One HTML page from scenario JSON, an app's results JSON (`--results`), Robot `output.xml` files and screenshots (`assets/templates/test-report.html`) |
| `scripts/manage_rules.py` | Business rules catalogue: `list`, `add`, `check` (rules without tests, unknown IDs, IDs in the SQL; `--require-uat`), `report` (HTML), `signoff` (owner: rules, then `--stage uat`) |

## Dependencies

Scenarios and the driver need only the Python standard library, a JDK, macOS Accessibility permission, the testbed and `launch_fsal.py` (compiling-and-running-oracle-forms); the Robot runners add pinned packages (`requirements-robot-host.in`, `assets/container-runner/requirements.in`, each compiled to a lockfile with `pip-compile`). Full list: [dependencies.md](references/dependencies.md).

## Verification

```bash
for f in examples/fel/tests/ui_scenarios/*.json; do python3 $S/run_scenario.py "$f" || break; done
```

Every scenario ends with `SUMMARY ...: N passed, 0 failed, 0 skipped`. Check [acceptance-criteria.md](references/acceptance-criteria.md); eval cases in `evals/evals.json` and `evals/task-scenarios.md`.

## References

- [hybrid-agentic-testing-methodology.md](references/hybrid-agentic-testing-methodology.md): phases A-F (build, deterministic, persona simulation, adversarial, adjudication, regression), profiles new/legacy/replatform, headless vs desktop, templates in `assets/templates/`, `check_test_artifacts.py`, diagrams in `references/diagrams/`
- [personas-and-vertical-slice.md](references/personas-and-vertical-slice.md): early slice gate (`slice_gate.py`), persona definitions (`persona_check.py`), desktop vs headless acceptance
- [driving-and-testing-fsal.md](references/driving-and-testing-fsal.md): find/act/see/prove, pitfalls • [scenarios.md](references/scenarios.md): scenario format and SQL checks
- [business-rules-and-tests.md](references/business-rules-and-tests.md): rules catalogue, rule IDs, rules report, sign-offs • [test-layers-and-coverage.md](references/test-layers-and-coverage.md): database, form and UAT layers, role checks, lessons • [owner-signoff-and-uat-guide.md](references/owner-signoff-and-uat-guide.md): the owner's steps and reply formats
- [reports-and-seeing-the-app.md](references/reports-and-seeing-the-app.md): HTML report, ways to see the app • [test-screenshots.md](references/test-screenshots.md): run folders, cleanup • [container-runner.md](references/container-runner.md): Robot on host and in a linux/amd64 Xvfb container • [test-frameworks.md](references/test-frameworks.md): tool comparison
- [dependencies.md](references/dependencies.md) • [acceptance-criteria.md](references/acceptance-criteria.md) • [testing-oracle-forms-apps-flow.mmd](references/testing-oracle-forms-apps-flow.mmd) • [test-architecture.mmd](references/test-architecture.mmd): host runners, testbed and runner containers, networks
- [capability-traceability-and-change-aware-testing.md](references/capability-traceability-and-change-aware-testing.md): capabilities, derived statuses, evidence strength, `validate_capability_coverage.py`, tiers and full-regression triggers, cost ledger • [ui-interaction-correctness.md](references/ui-interaction-correctness.md): fresh trace boundary (`trace_wait.py`), mutation safety, dynamic data • [persona-modes-and-constrained-runner.md](references/persona-modes-and-constrained-runner.md): API vs UI personas, usability gate, `assets/persona_runner_template.py`
- Wave 10 follow-up: [multi-role-relay-simulation.md](references/multi-role-relay-simulation.md) • [test-data-isolation.md](references/test-data-isolation.md) • `assets/persona-finding.schema.json`, `assets/persona-adjudication-template.md`, `assets/process-stage-decision-table.template.json` • `scripts/check_stage_decision_table.py`, `scripts/run_with_deadline.py`
- [hybrid-persona-business-process-testing.md](references/hybrid-persona-business-process-testing.md): HPBPT methodology, related research, JusticeFlow case study, proposed evaluation design
