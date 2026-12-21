# Skill backport candidates (from the JusticeFlow build)

Owner asked (2026-12-20) that recurring unsafe patterns be recorded as workbench skill improvements. Do not edit skills until Wave 9 backports (with regression tests); this file is the queue.

## SB-001 Unsafe scratch cleanup (recurring)
- **Pattern:** agents proposed `rm -rf` on shared or pre-existing scratch directories, with unquoted or unresolved paths, and re-ran non-idempotent in-place source edits.
- **Safe convention (propagate to every subagent prompt):**
  1. Never delete existing scratch contents.
  2. Create a fresh dir: `S="$(mktemp -d "$OFW_WORK_DIR/justiceflow/scratch.XXXXXX")"` (authorized work dir only); quote all paths.
  3. Before any removal: resolve with `realpath`, assert it is inside `"$S"`, remove only files you created.
  4. Source-modifying scripts must be idempotent (guard markers / exact-match replace-once) and followed by a `git diff` verification.
  5. Use `set -o pipefail`; never let `| tail` mask a generator failure; check exit codes.
  6. Regression-test every wave a shared helper/finalizer touches (Wave 5 and Wave 6 for the layout finalizer).
- **Skill targets:** compiling-and-running-oracle-forms, building-oracle-forms-apps, testing-oracle-forms-apps (add "safe scratch + pipefail" section and a lint/test), authoring-subagents (prompt boilerplate).

## SB-002 Numbered patch files must not restate unrelated package bodies
- **Pattern:** a patch file was built by copying from a later part of an older file and silently reinstalled stale bodies of other packages (ISS-042).
- **Convention:** each patch file creates only the objects named in its header; a deterministic check (grep CREATE OR REPLACE PACKAGE names per file vs header) and a marker test per critical procedure (e.g. replay_check present in certify_submit) run in the orchestrated regression.
- **Skill targets:** building-oracle-forms-apps (database patch convention), testing-oracle-forms-apps.

## Status after Wave 6.5 (2026-12-21)
- SB-001 backported: `building-oracle-forms-apps/scripts/safe_exec.py` + tests; convention in `references/orchestration-and-recovery.md`. Hook not installed (owner decision).
- SB-002 NOT yet backported (patch-file ownership check): Wave 9.
- Also backported: workorder.py, layout_lint.py, display_env.py, persona_check.py, slice_gate.py, check_ui_design.py, component_catalogue.py, UI design standard references. See `docs/wave-summaries/SUMMARY-wave-6.5.md`.

## Wave 7B proposals: per-context process visualization (for the retrospective; not applied)
Target skills: `building-oracle-forms-apps` (UX/architecture reference) and `building-forms-java-components` (process-bar kind). Generic wording only.
1. **Visualization is not enforcement.** A process bar reads recorded state from the database; actions go through the same authorized APIs as buttons. A click may select or open, never transition.
2. **One state machine per bounded context.** Do not build a global status. Each context gets its own stage list and its own data procedure; the same business key may legitimately show different states in different contexts.
3. **Derive stages from the data model, not from slides.** Group stages from status constraints and recorded events; merge illustrative stages that have no lifecycle of their own (document the merge).
4. **Recorded milestones, not inference.** Never mark earlier stages done because a later one is reached; use an explicit `unknown` for "past it but no record". Distinguish `unknown/unauthorized` from `todo/not started`.
5. **Cross-context projection** only from authorised, released milestones (handoff rows the context already owns); test that no foreign status vocabulary appears.
6. **Configurable component, thin adapter.** One generic bean (stages string, states string, selected index, description); a per-context data procedure returns `stages|states|detail`; the form only copies the strings into the bean. Candidate generic extension: a `skipped` state (backward-compatible).
7. **Non-linear flows** (returned, waiting for information, repeated or adjourned events, reopened): represent as `waiting` on the stage that is blocked and show counts in a detail line; test with independent data.
8. **Native vs custom:** use native Forms items when the content is a single status or a short list; use the process bar when the stage sequence itself is the point and there are at least four stages. Always keep the plain status text item (the bar is not the only cue).
9. **Layout lesson:** reserve the bar's vertical space in the template for every workspace from the start; retrofitting a 40 px bar into a full-height form needs list rows or cards to shrink.
10. **Testing pattern:** expected states come from the generated journey's planned stage plus an independent read-only view (not from the code under test).

## Wave 7B additions (Wave 10 backlog; `building-forms-java-components` left untouched while the separate Antigravity agent works)
11. **Bean events must be consumed, not just emitted.** The calendar bean sent `START_MIN` but the form ignored it, so slots could not be chosen. Skill test: every bean event parameter has a form handler and a headless click test that asserts the downstream trace.
12. **Disabled buttons need a reason.** Role-gated buttons that merely grey out look like defects (owner reported it twice). Template: a status message naming the missing role on the first blocked attempt.
13. **Usability gate before persona simulation:** visual (readable, unclipped), interaction (select, navigate, complete), business outcome (authorised DB result). A scheduler that cannot be operated invalidates the business simulation.
14. **Dynamic test data:** UI mutation tests must choose open slots from the API and restore state (book, move, cancel) instead of hard-coding times.
15. **Trace line per visual refresh** (`PROCESS_BAR ctx key states`) lets headless tests compare what the form drew with the authoritative API without reading pixels.
16. **Calibrated pixel offsets from a landmark** (rail origin) work for Robot clicks but must be re-measured after any layout change; keep them in one table and fail loudly (assert the trace) when a click lands in the wrong cell.
17. **Bean `proposed`/chosen state** is a general scheduler need (preview of an unconfirmed selection); belongs in the component catalogue with an explicit text tag, not colour alone.
18. **Measured text clipping check** (real client metrics) is still missing from the layout lint; geometric estimates pass while the Retina client clips.
