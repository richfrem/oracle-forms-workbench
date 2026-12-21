# UI interaction correctness

How to keep headless and Robot-driven UI tests from passing for the wrong
reason. Evidence source: the JusticeFlow Wave 10 retrospective (see its
`docs/ISSUE_LOG` ISS-053 and PR #97). Only the lessons are restated here; no
JusticeFlow files are copied.

```mermaid
flowchart TD
    A[Choose record from API, tagged for this run] --> B[Assert record identity before acting]
    B -->|mismatch| X[Abort and restore]
    B -->|match| C[mark trace cursor]
    C --> D[Perform UI action]
    D --> E[wait_for NEW trace line only]
    E -->|timeout or wrong key| X
    E -->|expected line| F[Compare drawn state with API]
    F --> G[Compare with independent read-only view]
    G --> H[Restore state, label evidence]
```

## 1. Fresh trace boundary per action
- Waiting on an accumulated trace lets an older marker satisfy a later wait
  (hypothesis from the retrospective; cheap to rule out, so rule it out).
- Take a mark immediately before each action. Wait only on lines after it.
- A timeout is a failure, never a silent false. Use `scripts/trace_wait.py`
  (`TraceCursor.mark`, `wait_for`, `expect`).
- Handle rotation: if the file shrinks, reset to the start and report it.

## 2. Expected identity per step
- Every trace line that matters should carry the record key (and context).
- Each step states the key it expects and asserts it from the new line
  (`assert_identity`). "Some save happened" is not evidence for "my save".

## 3. Mutation safety
- Act only on a record the test created in this run (per-run tag in a text field).
- Before mutating (move, cancel, delete, approve), assert the target is that
  record: read it back through the API and compare tag and key.
- If the assertion fails, abort. Do not "find another one".
- Restore state afterwards, in a `finally`, even on failure. A restore that
  fails is reported as its own failure.
- JusticeFlow ISS-053 / PR #97: a UI mutation test moved a seed record it had
  not created; the fix restricted the action to the booking it created.

## 4. Dynamic test data
- Choose records from the API at run time (query, then pick). Do not rely on
  fixed ids that data changes can remove.
- Page through ALL rows when searching; the first page is not the data set.
- Never hard-code times or dates. Derive them from "now" or from the API
  (next free slot), so a data refresh cannot break the test.
- Tag created data per run (`T<run-id>`) so cleanup and assertions are exact.

## 5. A trace line per visual refresh
- Have each component emit one line each time it redraws, carrying what it
  drew: `REFRESH comp=stagebar key=1042 stage=3`.
- Headless tests can then compare drawn state with the API without pixels.
- Limit: this proves the screen agrees with the application's own API. It is
  consistency, not independent correctness; if both share a bug they agree.
- Add an independent read-only view (a separate query or report path that
  does not share the code under test) and compare against it too.

## 6. Calibrated Robot offsets
- Click offsets depend on layout; any layout change invalidates them.
- Keep offsets in one table, each defined relative to a named landmark
  (window origin, a located label), plus the date and screen size measured.
- Re-measure after any layout, font, theme or window-size change.
- Fail loudly: after a click, the trace must name the expected cell/item. A
  wrong cell is a test failure, not a retry.

## 7. Cover every context's component
- A component used in several contexts (tabs, roles, modes, blocks) must be
  exercised in each. One passing context says nothing about the others.
- List contexts explicitly in the scenario and report one result per context.

## 8. Evidence strength labels
Label every UI claim in the report:

| Label | Meaning |
|---|---|
| smoke | It ran and nothing crashed; no value checked |
| asserts | Specific values asserted from the trace and/or API |
| independent | Confirmed through a second path that shares no code with the one under test |

Never present smoke or asserts as independent.

## Execution feedback for long headless runs
- **Enforced termination.** Run long suites through `scripts/run_with_deadline.py --max-seconds N [--stall-seconds M] -- COMMAND`; at the deadline, or when no output arrives for M seconds, the whole process group is terminated (exit 124 deadline, 125 stalled). A hung FSAL session must not hold the run for the unattended timeout.
- **Incremental progress.** Each output line is echoed immediately with an elapsed timestamp; suites should print one line per check as it finishes (a 20-minute run that writes its log only at the end gives no signal).
- **Stop rules.** A targeted run that fails with no isolated cause is a full-regression trigger; do not retry the same failing run more than once without a change.

