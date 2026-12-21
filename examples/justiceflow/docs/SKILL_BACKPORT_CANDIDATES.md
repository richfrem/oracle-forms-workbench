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
