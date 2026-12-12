# Business rules tied to the database and the tests

How to document an app's business rules so that each rule says where the database enforces it, how the
screen supports it and which tests prove it, and how to keep that true. Verified on the CSC example app
(2026-12-03, macOS): 24 rules, 35 database tests, every rule proven (`examples/csc/rules/csc-rules.json`).

## Contents

- [The idea](#the-idea)
- [1. Write the catalogue first](#1-write-the-catalogue-first)
- [2. Enforce each rule in the database, by name](#2-enforce-each-rule-in-the-database-by-name)
- [3. Support it on the screen](#3-support-it-on-the-screen)
- [4. Tag the tests](#4-tag-the-tests)
- [5. Check and report](#5-check-and-report)
- [Owner sign-off](#owner-sign-off)
- [Form tests and user acceptance (UAT)](#form-tests-and-user-acceptance-uat)
- [Catalogue format](#catalogue-format)
- [Pitfalls](#pitfalls)

## The idea

Legacy apps hide their rules in triggers and packages; nobody can say which rules exist or which are tested.
Here every rule has one ID used in four places: the catalogue, the database error message, the screen text
and the tests. `manage_rules.py` checks that they line up and writes an HTML report a business reader can use.

## 1. Write the catalogue first

Before tables exist: one entry per rule, with a plain-language statement, the stages it applies to, the
planned database enforcement and error code, and how the screen will help. The owner approves it.

```bash
M=plugins/oracle-forms/.apm/skills/testing-oracle-forms-apps/scripts/manage_rules.py
python3 $M add examples/<app>/rules/<app>-rules.json --title "High priority needs a reason" \
  --statement "High priority needs an explanation." --error ORA-20108 --enforced-in "CSC_API.ASSIGN_CASE" \
  --ui "Choosing High shows the rule and moves to the reason field." --stages Triage
python3 $M list examples/<app>/rules/<app>-rules.json
```

## 2. Enforce each rule in the database, by name

- The database is the only place a rule is enforced (API package, constraints, grants, VPD).
- The refusal names the rule: `CSC-BR-008: High priority needs an explanation ...` with error `-20108`
  (rule number + 20100 keeps codes and IDs aligned). One `fail(n, text)` helper builds both.
- Mark the place in the SQL with a comment `-- CSC-BR-008`, so `check` can show where each rule lives.
  Rules enforced only by grants or constraints are named in the grants or table file comments.

## 3. Support it on the screen

Presentation only: buttons and editable fields follow what the API says is allowed (CSC: `CSC_API.ACTIONS`);
field labels and checklists name the rule (`Still needed before submitting: location (CSC-BR-004)`); the
error handler shows the database message unchanged, so the user sees the rule ID.

## 4. Tag the tests

| Test kind | How it names its rules |
|---|---|
| Database suite (`examples/<app>/tests/db_tests.py`) | `@test("name", 8, 22)`; `--json` writes `{"suite", "results": [{"name", "rules", "passed"}]}` |
| Scenario (`run_scenario.py`) | a `"rules": ["CSC-BR-004"]` list in the scenario JSON (copied into its result) |
| Robot Framework | `[Tags]  CSC-BR-004` |

Each refusal test satisfies every earlier check, so it fails for the intended rule, and asserts the rule ID
in the message as well as the error code.

## 5. Check and report

```bash
python3 examples/csc/tests/db_tests.py --json "$OFW_WORK_DIR/test-results/csc-db.json"
python3 $M check examples/csc/rules/csc-rules.json --results "$OFW_WORK_DIR/test-results/csc-db.json"
python3 $M report examples/csc/rules/csc-rules.json --results "$OFW_WORK_DIR/test-results/csc-db.json" \
  --out "$OFW_WORK_DIR/test-report/csc-rules.html"
python3 plugins/oracle-forms/.apm/skills/testing-oracle-forms-apps/scripts/build_test_report.py \
  --results "$OFW_WORK_DIR/test-results/csc-db.json" --out "$OFW_WORK_DIR/test-report/csc-tests.html"
```

`check` fails (exit 1) on a rule no test covers or a test naming an unknown rule; it warns on a rule ID in
the SQL that the catalogue lacks, and lists catalogue rules the SQL never names. The report shows one card
per rule: statement, database enforcement and error, screen support, tests with their last result; gaps in red.

## Owner sign-off

Before building or changing an app or a form, the owner reviews the rules report (search and filter by text,
result and stage) and signs off:

```bash
python3 $M signoff examples/csc/rules/csc-rules.json --by "<owner name>" --note "Reviewed 24 rules"
```

The catalogue then holds `"signoff": {"by", "at", "fingerprint", "rule_count", "note"}`. Any later change to
the rules makes `check` fail and the report show "changed since sign-off" until the owner signs off again.
An agent never runs `signoff` for the owner; it shows the report and waits.

## Form tests and user acceptance (UAT)

Database tests prove the rules; they do not prove the screens. Every app also needs form tests, then the owner's
own use of the app:

1. **Form tests (automated)**, one scenario per screen behaviour, tagged with rule IDs
   ([scenarios.md](scenarios.md)): the menus and buttons work; each role sees only what fits it (enabled and
   disabled buttons, read-only sections); the workflow opens on the right step and later steps cannot be opened;
   a refusal shows its rule ID. These check the screen's guidance (UI/UX), not access control, which the
   database enforces. Screenshots are the evidence in the test report: the container runner always takes them;
   on the host they need the person's Screen Recording permission.
2. **UAT (the owner)**: after the automated tests pass, the owner uses the app themselves (their own
   checklist, the test report and its screenshots as a guide) and signs off:
   `manage_rules.py signoff <catalogue> --stage uat --by <owner> --results <all results>`. It is refused unless
   the rules are signed off, every rule has a test and every given test passes. A later rule change marks the UAT
   stale; `check --require-uat` is the release gate. Agents never sign off for the owner.

The owner's own step-by-step guide, with the reply formats the agent expects: [owner-signoff-and-uat-guide.md](owner-signoff-and-uat-guide.md); each app keeps its checklist in `examples/<app>/UAT.md`.

Order for every case (new app, app revision, new form, form revision): rules signed off -> build -> database
and form tests pass -> owner UAT sign-off -> release.

## Catalogue format

```json
{"app": "csc", "title": "Civic Service Cases: business rules", "prefix": "CSC-BR-", "sql": ["examples/csc/sql"],
 "rules": [{"id": "CSC-BR-008", "title": "High priority needs a reason", "statement": "...", "stages": "Triage",
            "database": {"enforced_in": ["CSC_API.CHECK_CLASSIFICATION"], "error": "ORA-20108"},
            "ui": "...", "source": "...",
            "acceptance": [{"id": "CSC-BR-008.AC1", "as": "the coordinator", "given": "a case is in Triage",
                            "when": "they choose High with no reason and click Assign",
                            "then": "refused: CSC-BR-008; with a reason it is assigned",
                            "tests": ["high_priority_needs_reason"],
                            "uat": {"check": true, "result": null, "note": "", "by": "", "at": ""}}],
            "review": {"decision": null, "note": "", "by": "", "at": ""}}],
 "signoff": {}, "uat_signoff": {}}
```

**One JSON, symmetric.** A rule and its acceptance criteria are written together, at the start (the
interview), and approved together; the same criteria are what the tests prove and what UAT checks:

| Step | Rule level | Criterion level | Command |
|---|---|---|---|
| Define | `statement`, `database`, `ui` | `as`, `given`, `when`, `then`, `tests`, `uat.check` | `add`, or the interview |
| Owner review | `review.decision` (approve, change, question, remove) | (reviewed with its rule) | `review --id ... --decision ...` |
| Rules sign-off | needs every rule approved | | `signoff` |
| Tests | rule IDs on every test | test names in `tests` | `check` (warns on unknown test names) |
| UAT | | `uat.result` (pass, issue, accepted, skip) | `uat --ac ... --result ...` |
| UAT sign-off | | needs every `uat.check` criterion passed or accepted | `signoff --stage uat` |

`checklist --out <app>/UAT-CHECKLIST.md` generates the UAT checklist from the criteria, so UAT checks exactly
what was approved. A criterion with `"check": false` is proven by tests only (for example append-only history
or no direct DML). The fingerprint covers definitions, not answers: recording a review or a UAT result never
marks the rules as changed.

`sql` folders are relative to the repository root. Modernizing a legacy app: write the **as-is** rules into
the same format from its triggers and packages, then write characterization tests before changing anything.

## Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| Every rule shows "with a failing test" | The database was half installed (an open session blocked the uninstall), so most tests failed | End the app's sessions in the uninstall; reinstall; rerun |
| A rule is "not named in the SQL" | The check builds IDs only from literal text | Add a `-- <ID>` comment where it is enforced |
| A refusal test passes for the wrong reason | An earlier check refused first | Satisfy earlier checks; assert the rule ID in the message |


## Gates and who signed (`gate`, `--actor`)

`check` reports gaps; it cannot be a build gate, because before the build no tests exist (every rule counts as
untested) and a missing sign-off is only a warning. Use `gate` instead:

```bash
python3 manage_rules.py gate <catalogue> --stage build          # rules signed off and fingerprint current; results ignored
python3 manage_rules.py gate <catalogue> --stage uat --results <db.json> --results <scenario.json> [--require-human]
```

`--stage uat` also needs database tests and form tests, all passing, every rule tested, every UAT criterion passed
or accepted one at a time (`uat --all` marks records `bulk` and is refused unless `--allow-bulk`) and a current UAT
sign-off. `--actor human|simulated` on `signoff`, `review` and `uat` records who acted. The requestor signs off. A
person's records are `human` (the default; older records count as human). An agent running its own rehearsal or eval
is not a person: use `simulated`; the records are labelled, `gate` prints the run type, and a simulated run is never
an acceptance by a person (`--require-human` refuses it). The scripts cannot prove who typed a command.
Tests: `python3 -m unittest discover -s <skill>/tests -v` (14 cases).

## Adding criteria, and tagging Robot tests

- `manage_rules.py add-ac CATALOGUE --rule ID --as ... --given ... --when ... --then ... --test <name>` appends a numbered
  acceptance criterion (`--tests-only`: proven by tests, left off the UAT checklist). The building skill ships a catalogue template.
- Tag each Robot test with its rule ids (`[Tags]    EQR-BR-001`) and pass the run's `output.xml` to `--results`; any `robot:` suite counts as form
  tests for the UAT gate. Do not write a converter.
- Accepting criteria "as a set" (`uat --all`) is marked bulk: `gate` needs `--allow-bulk`, and `audit_run.py` needs `--allow-bulk` too.
