# Acceptance Criteria: `testing-oracle-forms-apps`

## 1. Driving a running form

- **[PASSED]**: Finds items with the accessibility tree by prompt, hint or label; acts with `java.awt.Robot` run with `-Dapple.awt.UIElement=true`; drives menus and dialogs in one `seq` run; reads the result from the test-mode trace and the database, and stops at the first unexpected error.
- **[FAILED]**: Types or clicks blind without checking the result, uses System Events clicks on Forms items, or answers an exit dialog without knowing what it will save.

## 2. Scenarios

- **[PASSED]**: Each scenario states its Given/When/Then, launches as a named test user with the password taken from an environment variable, checks every step against the trace, includes negative cases with `error_expected`, and proves the end state with SQL as the test user. `run_scenario.py` reports PASS, FAIL or SKIP per step and exits non-zero on any failure.
- **[FAILED]**: Passwords in a scenario file or on a command line, a refusal test that does not prove nothing was saved, or a pass reported without running the checks.

## 3. Test mode

- **[PASSED]**: The trace is off by default, switched on only by a form parameter passed through `otherparams`, writes to the work folder outside the repository, and ignores its own failures.
- **[FAILED]**: Tracing always on, or written into the repository.

## 4. Screenshots

- **[PASSED]**: One git-ignored folder per run; only the FSAL window; existence checked before claiming a file; deleted after a pass, kept and reported after a failure; nothing deleted outside the run folder. Missing Screen Recording permission is reported, never worked around.
- **[FAILED]**: Changes privacy settings, claims an unsaved file, or deletes outside the run folder.

## 5. Tool choice

- **[PASSED]**: Recommends tools by what was verified, marks the rest as not verified, and does not suggest Selenium for Forms.

Task scenarios: `evals/task-scenarios.md`.
