# Handoff to the Wave 7B agent

Status: Wave 7A is **partial**. Nothing here is owner-accepted. Read `docs/wave-summaries/HANDOFF-wave-7.md` (the Wave 7 prompt scope) and `checkpoints/wave-7a.json` first. README for launching the app: `examples/justiceflow/README.md`.

## Standing rules (do not break)
- Project isolation: only `~/Projects/oracle-forms-workbench/` (JusticeFlow under `examples/justiceflow`, skills read-only), `~/oracle_home_14c/` and its Oracle test environment. Never open other projects, other `examples/*` apps, or the oracle-legacy-analysis repo. Put this in every subagent prompt.
- Credentials: never print `.env`, passwords or env vars; read single keys by name. Test passwords: `JFLOW_TEST_PASSWORD`, `JFLOW_BUILD_PASSWORD`, `JFLOW_VERIFY_PASSWORD`.
- No container restarts or rebuilds. Do not run `install.sh` or `00_uninstall.sql` against the live DB; patches run via `run_sql_file.py`.
- `rules/justiceflow-rules.json` is signed and frozen; new rules are `JF-EXT-*` proposals.
- No stash/reset/clean/checkout without permission. Scratch via `mktemp -d`; use `safe_exec.py` for deletes; python3 only.
- FSAL: tell the owner before a visible launch; one window at a time; never touch macOS Screen Recording/Accessibility; never claim owner acceptance.
- Small ~10-minute work orders (`workorder.py`), haiku for mechanical work; compile/deploy/regression stay with the orchestrator.
- Owner decisions pending (present, do not decide): hearing codes (`docs/HEARING_CODES_PROPOSAL.md`), ADR-014 stays partial until server-side context reset and second-user isolation are verified, P3 access baseline stays as signed, `.env.bak-*` credential backups (identify names only, no deletion), safe_exec hook install (no global settings changes), python shim/PyYAML, DBMS_CRYPTO grant for a plain SHA-256, desktop calibration screenshots.
- Commits end with `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`; commit ALL changes; run the git cleanup sweep after merges.

## Done in 7A (verified)
- Structured personas `docs/personas.json` (persona_check OK); work orders `docs/work-orders/w7/`.
- API-driven vertical slice, police to court, separate named accounts: `python3 tests/wave7_slice.py` = 9/9 (re-run after the PLAN refactor). JF_VERIFY independent checks and 8/8 boundary denials.
- ISS-043 fix (sql/19). Synthetic PDFs (`tests/synthetic_docs.py`, 12/12) with independent chain digest in `tests/w7_lib.py`.
- Demo data: `tests/wave7_demo_data.py` (seeded, multiprocess), `sql/21_demo_reference_data.sql` (reference data, deployed). Runs A1+A2: 61 journeys, 48 verified by `tests/wave7_verifier.py`, 0 mismatches. Rows tagged `DEMO7-A1-`/`DEMO7-A2-`. Results are in `$OFW_WORK_DIR/justiceflow/test-results/wave7/`.
- Wave 10 evidence plan and collector (index only; not executed). Calibration form generator (not compiled).
- Skill `testing-oracle-forms-apps`: hybrid deterministic/agentic methodology, six diagrams, nine templates, validator (separate commit).

## NOT done (your queue)
1. **Six reports** (QUEUE_AGING, CROWN_PIPELINE, DAILY_DOCKET, ROOM_UTILIZATION, CASE_AUDIT_HISTORY, RECORDS_RETENTION): `sql/20_report_datasets.sql` was written by an agent and is **uncompiled and untested** (ISS-048). Compile via `run_sql_file.py`, run `tests/wave7_report_dataset_tests.py` (8 tests), fix, add to `install.sh`. Then six report XML templates, a runner generalising `spike/reports/run_spike_report.py`, real PDFs, scope/expiry/entitlement tests, job claim and reconciliation (flow CREATE_JOB, CLAIM_JOB by JF_REPORT_SVC, GET_CLAIMED_ROWS, COMPLETE_JOB, GET_OUTPUT_META), ISS-034.
2. **Baseline repair ISS-044**: wave6_api_tests/wave6_casework_tests fail because demo data shifts counts. Make them dataset-aware; do not weaken VPD.
3. **Persona simulation**: the 7A "personas" are scripted API runners, not LLM agents and not UI-driven. Upgrade per the skill methodology; keep the independent verifier.
4. **Visible FSAL launch** and journeys (tell the owner first). Compile `forms/calibration` only if the owner wants calibration; do not touch macOS permissions.
5. **Missing data**: records holds, role changes, protected-info cases, scheduling-conflict injection; Coast journeys need accounts (ISS-047). Target counts: dataset has hearings 85 (over target) and counts for parties/allegations are manifest-derived (not viewable via JF_VERIFY).
6. Audit coverage gaps (ISS-045), rules report regeneration, living docs (INDEX, TRACEABILITY, SECURITY_MATRIX), re-verify `DOMAIN_GAPS_W7.md` (ISS-049).
7. **7B usability issues**: capture, fix only functional blockers.
8. Wave 10 retrospective: preserve evidence only; do not execute; never open the legacy repo.

## Tools
`workorder.py`, `persona_check.py`, `slice_gate.py` (not yet run for real), `safe_exec.py`, `layout_lint.py`, `display_env.py`, `check_ui_design.py`, `component_catalogue.py` in `plugins/oracle-forms/.apm/skills/building-oracle-forms-apps/scripts`. Orchestrated db run: see the orchestrator under `tests/` (last run: all pass except the two ISS-044 suites).

## Commit state
7A work and the skill are committed and merged through the PR described in the Wave 7A status message; verify with `git log` before starting.

## Update (7B session, branch feat/justiceflow-wave7b, local commits only)
Done: ISS-044 resolved; 13 re-run journeys verified and documented (`docs/DEMO_DATA_VERIFICATION.md`); sql/20 deployed and tested 8/8; six report layouts and `reports/run_reports.py` 6/6. Checkpoint: `checkpoints/wave-7b.json`.
Still open: visible FSAL launch and screenshots (needs owner for Screen Recording), LLM persona experiment, report layout polish (grouping, charts), full orchestrated db re-run, push/PR (needs owner approval).

## Update 2 (process bar work order, branch feat/justiceflow-wave7b-process-bars)
Done: `docs/AGENCY_WORKFLOW_STATE_MAP.md`, `jf_process_api` (sql/22) with 15/15 independent tests, backport proposals, full `orchestrate.sh db` green (0 failed steps; adds wave7_report_dataset_tests and wave7_process_bar_tests). Not done: form integration (ISS-050, design in `checkpoints/wave-7b.json` -> process_bar_forms), headless screenshots, UI regression (an FSAL window was open, so `ui` skipped), LLM persona experiment. Nothing pushed.

## Update 3 - functional close-out (2026-12-21)
- Crown bar migrated onto `jf_process_api.get_process_bar_by_corr` (ISS-052). All three agency bars use one authoritative API.
- Headless Forms tests (`tests/test_wave6_interactive.py`): `bar_police`, `bar_inbox`, `bar_files` (select, next, select on page 2, previous, refresh; every drawn bar equals the API answer), `calendar_cycle` (book, move, cancel by real clicks, open slots chosen dynamically, state restored), `calendar_view_only` (non-scheduler cannot book).
- `tests/wave7_calendar_api_tests.py` 13/13 (overlap refused, unauthorized callers, move, cancel, history). `wave7_process_bar_tests.py` 21/21.
- Calendar (ISS-053): bean click chooses a time, `proposed` bean state, single-room wide view. Booking works for `JF_N_SCHED_A`; the Registry Clerk is view-only by design.
- Regression: `orchestrate.sh db` 13/13 steps; `orchestrate.sh ui` 4/4 (fsal_wave5, fsal_wave6, interactive 13/13, dirty_fp).
- Cosmetic and usability items: `docs/UX_WAVE_BACKLOG.md` (ISS-055). Font scale `JF_FONT_SCALE` default 1.0, 0.75 not approved.
- NOT done: genuine LLM persona simulations (owner approval requested before starting); skipped-stage bean state; adjourned-without-successor data; desktop visual acceptance (owner only).
- Skill findings recorded as Wave 10 backlog in `docs/SKILL_BACKPORT_CANDIDATES.md` items 11-18; `building-forms-java-components` was not modified (separate agent, PRs #91 and #93 already on main).

## Update 4 - persona simulations (2026-12-21)
- `docs/PERSONA_SIMULATION_W7B.md`; actions logs in `docs/persona-sim-w7b/`; CLI `tests/persona_cli.py`.
- Fixed with tests first: ISS-056 (police bar), ISS-057 (`reserve_slot` now enforces OPEN availability, ORA-20129). Open owner questions: ISS-058, ISS-059.
- Deployed to the live DB: sql/22 and the `jf_schedule_api` body from sql/08 (extracted, `run_sql_file.py`). A fresh install picks both up from the files.
- Pending: rerun `orchestrate.sh ui`; the recovered component refactor from the other agent (apply in its own PR after this).

## Closing note (2026-12-21)
Wave 7B is closed on the engineering side. Merged: #94 (process bars, calendar), #96 (persona simulations and fixes), #95 (component refactor by the separate agent, after a failed first regression and a fix), #97 (test safety). Final gate: `orchestrate.sh db` 14/14, `orchestrate.sh ui` 4/4 (interactive 13/13).
Lessons for Wave 10: a component refactor must pass the live click regression before merge (the first #95 build made the calendar scroll and misclicked a seed booking); UI mutation tests must prove they act on the record they created; use the 4 minute `--only` subset for iteration and the 20 minute full run as the gate.
Owner decisions still open are listed in `checkpoints/wave-7b.json` (`owner_decisions_pending`). Waves 8 and 9 have not been run.

## Update (2026-12-21, Wave 10 started)
Owner decided to skip Waves 8 and 9 and start Wave 10 now, with no further full UI run. Skipped scope is listed in `checkpoints/wave-10.json`. Wave 10 drafts are in `docs/wave10/` (Claude review). The ChatGPT review is pending and must not be read first. No source skill modified.
