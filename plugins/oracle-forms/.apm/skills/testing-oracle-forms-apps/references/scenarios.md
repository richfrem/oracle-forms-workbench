# Scenarios: business tests for a running form

A scenario is one business story, written so a person can read it and a script can run it. `scripts/run_scenario.py` runs one scenario file against FSAL on macOS and reports pass or fail per step. Verified 2026-12-03 on the FEL example app: five scenarios (`examples/fel/tests/ui_scenarios/`), 38 checks, all passed.

## Contents

- [Why scenarios](#why-scenarios)
- [File format](#file-format)
- [Steps](#steps)
- [SQL checks](#sql-checks)
- [Running](#running)
- [Writing good scenarios](#writing-good-scenarios)
- [What a scenario needs from the form](#what-a-scenario-needs-from-the-form)

## Why scenarios

Ad-hoc clicking found the method but went wrong twice: stray keystrokes changed a field and an exit dialog saved it. A scenario fixes the steps in advance, states what each step must produce, stops at the first surprise, and proves the end state in the database. It also doubles as documentation of the business rule it tests.

## File format

JSON, one scenario per file, named `NN_what_happens.json`:

```json
{
  "name": "Quantity over the equipment limit is refused",
  "story": ["Given clerk A is signed in",
            "When they ask for 9 measuring wheels (at most 4) and save",
            "Then the form shows 'Quantity must be between 1 and 4' and nothing is saved"],
  "launch": {"form": "fel_search.fmx", "user": "fel_clerk_a", "password_env": "FEL_TEST_PASSWORD",
             "params": ["otherparams=UI_TRACE=Y"], "trace_file": "${OFW_WORK_DIR}/fel/ui-trace.log",
             "width": 1400, "height": 900},
  "steps": [
    {"say": "Open a new request", "do": ["click", "AXButton", "New request"], "expect": "START Loan request"},
    {"say": "Ask for 9", "do": ["fill", "Quantity", "9", "1"]},
    {"say": "Save", "do": ["click", "AXButton", "Save draft"],
     "expect": "Quantity must be between 1 and 4", "error_expected": true}
  ],
  "sql": [{"say": "nothing was saved", "user": "fel_clerk_a", "password_env": "FEL_TEST_PASSWORD",
           "query": "SELECT 'count=' || COUNT(*) FROM fel_owner.fel_request WHERE purpose = 'Scenario 03: too many wheels'",
           "expect": "^count=0$"}]
}
```

- `story`: Given / When / Then, in business words. Printed at the start of the run.
- `rules` (optional): the business-rule IDs the scenario proves, e.g. `["CSC-BR-004"]`; copied into the result JSON so `manage_rules.py` can line rules up with tests ([business-rules-and-tests.md](business-rules-and-tests.md)).
- `launch`: the first form, the database user, the **name** of the environment variable holding the password (never the password), form parameters (the trace switch must go through `otherparams`), and the trace file (`${VAR}` is expanded).

## Steps

| Key | Meaning |
|---|---|
| `say` | What the step does, in plain words (the report label) |
| `do` | A `drive_fsal_ui.py` step: `click ROLE DESC [N]`, `dclick`, `fill DESC TEXT [N]`, `key NAME`, `seq STEP...` |
| `expect` | Text a **new** trace line must contain within `timeout` seconds (default 15) |
| `error_expected` | `true` for a negative step: an error in the trace is the expected outcome, not a failure |
| `check_enabled` | `[ROLE, DESC, true/false]` instead of `do`: whether the visible element is enabled (reads the accessibility tree) |

Without `expect`, a step passes if the form reports no error within 2 seconds. Any `DANGER:` trace line fails a step that does not expect it. After the first failure the remaining steps and checks are skipped.

Menus: `"do": ["seq", "click:112:77", "wait:600", "key:down", "key:enter"]` opens a menu by its screen position and chooses an item with the keyboard, in one Robot run (see [driving-and-testing-fsal.md](driving-and-testing-fsal.md)).

## SQL checks

Each check runs one query as the given user, in the database container (`podman exec ... sqlplus /nolog`, the password sent on standard input, never on a command line), and matches the output against the `expect` regular expression. Query as the test user: row-level security hides other users' rows. Make the query return one line that says what it found (`'count=' || COUNT(*)`, `status || ' ' || decided_by`), so the report shows the evidence.

## Running

```bash
set -a; source .env; set +a                     # passwords and OFW_WORK_DIR, never printed
R=plugins/oracle-forms/.apm/skills/testing-oracle-forms-apps/scripts/run_scenario.py
python3 $R --dry-run examples/fel/tests/ui_scenarios/01_clerk_submits_request.json   # check the file only
for f in examples/fel/tests/ui_scenarios/*.json; do python3 $R "$f" || break; done
```

The runner closes any running FSAL first (one runs at a time), launches the form as the scenario's user, runs the steps, runs the SQL checks and closes FSAL (`--keep-open` to leave it). Exit 0 = all passed, 1 = a failure, 2 = setup problem. Tell the person before a run: the FSAL window takes over the screen, and a click from them during the run will break it.

## Writing good scenarios

- **One business rule per scenario**, and both sides of it: the happy path and the refusals (too many, too long, wrong role, missing reason).
- **Prove the result in the database**, not only on the screen; for a refusal, prove nothing was saved.
- **Make test data findable**: a unique purpose (`Scenario 03: ...`) and dates that sort first (the FEL search orders by start date, newest first) so "open the first row" opens the scenario's row.
- **Order matters when scenarios build on each other** (FEL 02 decides the request 01 submitted). Say so in the `Given`.
- **Check role-based buttons with `check_enabled`**; remember that a disabled button is presentation, not access control. Test the rule in the database too.
- Scenarios leave data behind (FEL: approved request 1012). Use a test database you can reset.

## What a scenario needs from the form

- Prompts, hints and labels that say what each item is: they are the locators.
- A test-mode trace that records form starts, status messages and errors (FEL: `UI_TRACE`), off by default.
- Messages that state the rule (`Quantity must be between 1 and 4`), so `expect` can match them.
