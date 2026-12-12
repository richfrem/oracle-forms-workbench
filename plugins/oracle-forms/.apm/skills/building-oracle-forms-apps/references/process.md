# The app build process: order, gates, failure and handover

## Contents

- [Order of work](#order-of-work)
- [Rules first](#rules-first)
- [Running a build with evidence](#running-a-build-with-evidence)
- [Order traps](#order-traps)
- [Failure and resume](#failure-and-resume)
- [Handover](#handover)
- [Cases other than a new app](#cases-other-than-a-new-app)

## Order of work

The run's steps are in `assets/run-checklist.json`: preflight, interview, rules, signoff, database, db_tests, components,
forms, form_tests, acceptance, architecture_review, handover, retrospective. Each step names the skill that owns the how-to
in [skill-map.md](skill-map.md). Never reorder them: the database comes before the forms because the forms are generated
against it; the rules are signed off before either because the database is where rules are enforced.

## Rules first

1. Write the catalogue (`manage_rules.py add`) from the interview and any ingested documents, each rule with acceptance
   criteria (as, given, when, then) and the test names that will prove it.
2. The requestor reviews the rules (`review`, one at a time or the whole set after reading the HTML report) and signs off
   (`signoff`). The requestor signs, never the agent for a person. An agent-run rehearsal uses `--actor simulated` on every
   command, and the run is labelled simulated.
3. The build gate is `manage_rules.py gate <catalogue> --stage build`, not `check`: `check` fails before any test exists.
4. Enforce each rule only in the database, with the rule ID in the message (`CSC-BR-008: ...`) and a `-- <ID>` comment where
   enforced. Screens show or hide things for usability; they never carry a rule.
5. A rule edited after sign-off makes the fingerprint stale: the steps after the interview go stale, and the build resumes
   from the first step that depends on the changed rules after the requestor signs again.

## Running a build with evidence

Every step is a command run through `scripts/run_step.py`, so the log (not the agent) is the evidence:

```bash
S=plugins/oracle-forms/.apm/skills/building-oracle-forms-apps/scripts
python3 $S/run_step.py init --app-dir examples/<app> --catalogue examples/<app>/rules/<app>-rules.json \
  --run-type human|simulated --results <db results.json> --results <scenario.json> --env-file <path to .env>
python3 $S/run_step.py run --run examples/<app>/run --step database --evidence reports/db-install.log -- bash examples/<app>/install.sh
python3 $S/audit_run.py --run examples/<app>/run            # at each gate
python3 $S/audit_run.py --run examples/<app>/run --complete # before calling the run complete
```

A step that cannot run is recorded with `run_step.py not-verified --reason ...`; it is listed in the handover. Passwords for
test accounts are generated into the git-ignored repository `.env` (`create_env.py --generate`), never shown, and never
written into any other file; the audit scans the app folder for them.

## The test ladder (cheapest first; stop at the first failure)

1. **Unit tests of the generator and kit** (`python3 -m unittest discover -s tests` in this skill): they check the XML and code the kit writes, including the known form mistakes.
2. **Static form lint** (`lint_forms.py`, run by `forms/build_forms.sh` before the schema check and compile): bare COMMIT/ROLLBACK, display-only blocks, hiding the block you enter, setting a property of the current item.
3. **Database tests** (`tests/db_tests.py`): one script run per rule, every rule has a test; the gate reads the results.
4. **Headless form tests** (`testing-oracle-forms-apps`, container runner): repeatable, with screenshots, no screen takeover. Needs image anchors and the test network (owner approves network changes); if not run, record it not verified.
5. **Visible form scenarios** (`tests/run_scenarios.sh`, FSAL): tell the owner first; needs the terminal app's Accessibility permission (the owner grants it).
6. **Owner's look and UAT**: the requestor accepts each criterion one at a time.

Headless run on the parking app found FRM-41033 that the visible run missed; the generator is fixed and a unit test guards it.

Every bug found at a higher rung becomes a check at a lower one (the three FRM errors of the first run are now lint rules and tests).

## Order traps

- **Start:** `preflight.py --code <code> --stage start` (the app's passwords do not exist yet: they are INFO). Generate them
  (`create_env.py --generate --app <code>`, either case) once the code is final, then `preflight.py` without the flag.
- **Show the spec before the rules exist:** `validate_app.py --stage spec --no-catalogue`.
- **`run_step.py init`:** give every results file you know now (`--results`); add more later with `run_step.py add-results`
  (logged). A form-test results file is the Robot `output.xml` itself (tag each test with its rule ids; any `robot:` suite counts
  as form tests): pass `output.xml` to `--results`, do not convert it.
- **Commands run through `run_step.py`** are given `set -o pipefail` when they are `bash -c "..."`, so `| tee` cannot hide a
  failure. Tests find the repository from `OFW_REPO`, the current folder, or where the skill was when they were generated.
- **Long steps** (a headless run is about a minute per story) exceed a foreground tool limit of about two minutes: run them in
  the background and read the log; do not shorten the suite to fit.
- **Components and forms are two steps:** `build_forms.sh <repo> components` then `... forms`.
- **Uninstalling:** `00_uninstall.sql` fails with ORA-01940 while a Forms server session still holds the test account. Ask
  the owner, or (for your own scratch account only) kill that one session, then rerun.
- **An audit of a run where the requestor accepted some criteria "as a set"** fails unless you run `audit_run.py --allow-bulk`
  (the report then says so). Use it only when the requestor asked for set acceptance; a person's UAT should be one by one.

## Failure and resume

- Every node is safe to repeat: the install uninstalls first (ending the app's open sessions, or `DROP USER` fails with
  ORA-01940), the compile overwrites, the deploy backs up `formsweb.cfg` first.
- A failed step is recorded as failed. Fix the cause, run the same step again, then go on; the audit uses the latest entry.
- If the containers are down: stop and ask the owner. Never start, stop or rebuild them.
- Roll back a half-done database with the app's uninstall script, then `remove_app_forms.py --code <code>` for the Forms side, and check `snapshot_diff.py diff` shows no leftovers (take the snapshot with `take` before the first install).

## Handover

README, SETUP (how to rerun on macOS and on Windows WSL, labelled not verified when not run), the rules report, the test
report with screenshots, where the credentials live, the list of not-verified steps, and the audit result. The agent stops
before any production deployment.

## Cases other than a new app

Version 1 runs the interview for every case. For an existing app or form (change or document), work on a copy under
`OFW_WORK_DIR`, read [ingesting-requirements.md](ingesting-requirements.md), extract the as-is rules, and have the requestor
confirm each. Their build stages (characterization tests before and after a change) come in a later version.

## Lessons from the first simulated run (parking permits)

- **Order:** pick a provisional code, then preflight, interview, rules; generate passwords (`create_env.py --generate --app <code>`)
  once the code is final.
- **Evidence paths:** `run_step.py run --evidence` takes paths inside the app folder; commands run with the app folder as the
  working directory, so use absolute script paths. Copy test results into the app folder (`reports/`) and pass them to `init --results`.
- **Editing the catalogue after sign-off** (even a harmless field) changes the fingerprint or marks the `rules` entry tampered:
  re-run `rules`, `signoff`, `database`, `db_tests` in that order.
- **The graph and the run checklist share step names but not commands:** the `components` step runs `forms/build_forms.sh`,
  which also generates and compiles the forms; the `forms` node is only the generator. Run what the app's own scripts say.
- **Visible runs:** `run_scenario.py` drives FSAL by accessibility. The terminal app needs Accessibility permission (System
  Settings, Privacy & Security); the owner grants it. Scenarios leave rows behind; reset test rows with the owner's go-ahead.
- **Review findings to carry into the next version:** hand-written rules live inside generated files; keep the app under git;
  refuse test cleanups that delete rows on a non-disposable database; give every generated view a visibility test.
