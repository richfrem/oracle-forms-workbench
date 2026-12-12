# Tutorial: one build, start to finish (written from two simulated runs)

For an agent starting cold. Each step says what to run, what to say to the requestor, and what "done" looks like. The how-to of
each step stays in the skill that owns it ([skill-map.md](skill-map.md)); this page is the order and the traps.

## Contents

- [Before you start](#before-you-start)
- [1. Preflight and the run](#1-preflight-and-the-run)
- [2. Interview and documents](#2-interview-and-documents)
- [3. Rules and sign-off](#3-rules-and-sign-off)
- [4. Generate and build the database](#4-generate-and-build-the-database)
- [5. Components and forms](#5-components-and-forms)
- [6. The test ladder](#6-the-test-ladder)
- [7. Acceptance, review, handover](#7-acceptance-review-handover)
- [Stuck?](#stuck)

## Before you start

Set `S=plugins/oracle-forms/.apm/skills/building-oracle-forms-apps/scripts`. The app lives outside the repository:
`$OFW_WORK_DIR/apps/<code>`. You may not start, stop or rebuild a container, show a visible form on the owner's screen without
telling them, show passwords, sign off for a person, or edit the skill during a run (write what is wrong in `run/friction.md`).
Pick a provisional 3 to 8 letter lowercase code (rename before passwords exist if the requestor chooses another).

## 1. Preflight and the run

```bash
python3 $S/preflight.py --code <code> --stage start        # passwords are INFO now
```

Say: nothing yet. Done: READY (containers up, database answers, no user starts with the code). Create the folder and
`run_step.py init` after step 3, when the catalogue exists, with every results path you know.

## 2. Interview and documents

```bash
python3 $S/interview_state.py next   --app-dir <app> --count 3
python3 $S/interview_state.py answer --app-dir <app> --node n_users --value "Clerk: enters" --value "Manager: approves"
```

With a requirements document, draft answers from it with `--extracted`, write `extracted.json` (source passage, conflicts),
and ask only what is missing: lending or other data the rules depend on, whether one person holds two roles, a worked example
through every status. Questions go a few at a time; the requestor's words are theirs, yours are labelled drafts.
Done: `interview_state.py status` says done; `validate_app.py <app>/app.json --stage interview` passes.

## 3. Rules and sign-off

Write the structured spec (roles with accounts, lifecycle with `inputs` for steps that record something, entities, screens,
acceptance criteria): [app-spec.md](app-spec.md). Check it: `validate_app.py <app>/app.json --stage spec --no-catalogue`.
Then the catalogue from `assets/rules-catalogue.template.json` and `manage_rules.py add` / `add-ac`.
Present the rules in **one confirmation round** (see [ingesting-requirements.md](ingesting-requirements.md)); record each answer with
`review --id`. Ask the completeness and improvement questions, then the sign-off. Say: "sign off" is theirs to give.
A simulated run uses `--actor simulated --by "requestor (simulated)"` on every command.
Done: `manage_rules.py gate <catalogue> --stage build` passes. After sign-off, `create_env.py --generate --app <code>`,
`preflight.py --code <code>`, then `run_step.py init ...` and record preflight, interview, rules and signoff.

## 4. Generate and build the database

```bash
python3 $S/new_app.py <app>/app.json --target $OFW_WORK_DIR/apps          # tables, accounts, API, views, seed, tests, forms model
python3 $S/run_step.py run --run <app>/run --step database --evidence reports/db-install.log -- bash install.sh <repo>
```

Hand-write what the kit cannot: the rule checks at each `RULE-HOOK`, row security in the views, seed data that meets your rules,
one test per rule in `tests/db_tests.py` (tagged with the rule id; the generated ones are `KIT ...` and carry no rule id).
Done: the install log has no compile errors; `db_tests.py` passes; `manage_rules.py check` shows every rule proven.

## 5. Components and forms

```bash
python3 $S/run_step.py run --run <app>/run --step components -- bash forms/build_forms.sh <repo> components
python3 $S/run_step.py run --run <app>/run --step forms      -- bash forms/build_forms.sh <repo> forms
```

`build_forms.sh` generates the XML, lints it, validates it against the schema, compiles it. Done: "N compiled, 0 failed".
Look at a screenshot of each form before calling it done: the layout bugs are visible, the lint cannot see all of them.

## 6. The test ladder

Cheapest first: kit unit tests, form lint (inside the build), database tests, headless form tests, a visible run only with the
owner's say. The headless runner is `podman run` of the existing image on the network the testbed already uses
([container-runner.md](../../testing-oracle-forms-apps/references/container-runner.md)); crop anchors with `crop_anchor.py`;
tag each Robot test with rule ids and pass `output.xml` to the run (`--results`). Long runs go in the background.
Say: nothing; this is yours. Done: every test passes, `gate --stage build` passes, the form-test step is recorded.

## 7. Acceptance, review, handover

The requestor accepts each criterion (`manage_rules.py uat --ac <id> --result pass|issue`), one at a time, with its evidence in front
of them (test name, story id, screenshot). "Accept the rest as a set" is theirs to say, never yours, and needs `--allow-bulk` on both
the gate and the audit. Then the architecture review (`architect-review`), the handover (a real README for the app, labelled
simulated if it was), and the retrospective with stage times. Finish: `audit_run.py --run <app>/run --complete`.

## Stuck?

| Symptom | Likely cause and fix |
|---|---|
| `preflight` fails on `<CODE>_TEST_PASSWORD` | Expected before sign-off: use `--stage start`. |
| `validate_app --stage spec` says catalogue not found | Use `--no-catalogue` until the rules are written. |
| Install log: package body created with compilation errors | Query `all_errors` for the owner; usually a column the entity lacks (a step input must be a field of the entity). |
| ORA-06508 in every generated test | The package body did not compile: same as above. |
| `FRM-41016` / `FRM-40106` / `FRM-40401` / `FRM-41033` | Lint rules in `lint_forms.py`; see [app-spec.md](app-spec.md) "Form screens". |
| A headless click does nothing | Offsets are strings (use `${25}`) or the anchor matched somewhere else (view the crop). |
| A step is recorded done but the test failed | A pipe hid it: `run_step.py` now adds pipefail to `bash -c` commands. |
| `audit_run` fails the UAT gate on bulk acceptance | Intended unless the requestor asked for set acceptance; then `--allow-bulk`. |
| `00_uninstall.sql`: ORA-01940 | A Forms session holds the account; ask the owner or kill your scratch account's session. |
