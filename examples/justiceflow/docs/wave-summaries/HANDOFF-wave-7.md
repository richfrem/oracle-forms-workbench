# Handoff: start Wave 7 in a fresh session

Read first: `checkpoints/wave-6.5.json`, `checkpoints/wave-6.json`, `docs/wave-summaries/SUMMARY-wave-6.md`, `SUMMARY-wave-6.5.md`, `docs/DECISIONS.md` (OWNER-DECISIONS-W6, PROCESS-RULES-W6), `docs/ISSUE_LOG.md`, `docs/DOMAIN_COMPLETENESS.md`, `docs/handoff/SCENARIO_CATALOG.md`, `docs/handoff/DOMAIN_REQUIREMENTS.md`, `sub-agents/`.

## Standing rules (unchanged)
Project isolation (only `examples/justiceflow`, repo skills, `~/oracle_home_14c`; ask before anything else; put it in every subagent prompt). Never print `.env`. No push. No container restart. Signed rules file frozen (new proposals `JF-EXT-*`). Do not modify oracle-legacy-analysis. Tell the owner before a visible FSAL launch; one FSAL window at a time. Do not report owner acceptance. Tasks about 10 minutes, haiku for mechanical work, orchestrator-only build/deploy/regression (`scripts/orchestrate.sh`), progress files every 5 minutes. Use the new tools: `workorder.py validate|conflicts` on every work order, `safe_exec.py lint` on scripts, `layout_lint.py` (run at `--metric-scale 1.0` and `1.15`), `display_env.py` for every screenshot set, `persona_check.py`, `slice_gate.py`, `check_ui_design.py` per screen. Cleanup only with `safe_exec.py rm --root`.

## Wave 7 scope
1. **Six scoped reports** run for real (rwservlet testbed per the skills), each with acceptance checks.
2. **Rich deterministic synthetic data:** one fixture generator with a seed; reproducible; no real personal data.
3. **Eight business persona agents** (docs in `sub-agents/`): convert to a `personas.json` that passes `persona_check.py --require-ui-slice`; separate persona accounts from `JF_VERIFY`, admin and build accounts.
4. **Actual workflow-generated transactions:** personas act through named-user APIs and, where practical, the forms; histories come from running SC-01..28, not from SQL inserts.
5. **Independent verification** by a separate verifier using `JF_VERIFY` only; expectations from rules and scenarios, never from current behaviour. First run the early slice gate.
6. **Domain completeness:** update `DOMAIN_COMPLETENESS.md` / `domain-completeness.json` from evidence.
7. **Wave 7B business usability:** the three-iteration bounded visual refinement on real desktop screenshots; first substantial acceptance test of the new design standard (`building-oracle-forms-apps/references/ui-ux-design-principles.md`). Close the gap list (counsel case list, `report_version_id`, pending-release id), allowed-actions API, hearing-code decisions once approved. Calibrate the desktop metric factor (needs desktop screenshots; owner action on Screen Recording is theirs).
8. Open items to carry: ISS-030..037, ISS-040 (do NOT weaken VPD or immutability; use run-tag scoping), ADR-014 second-user isolation test, JF-UI-003/004 partial tests, rules report not regenerated, WO-6K docs unverified, the relaxed security tests need an explicit allowlist and independent review.

## Later waves
- **Wave 8:** 54 rules / 74 acceptance criteria, 44-vector oracle, concurrency, `forensic-code-auditor`, regenerate the rules report, full regression on Wave 5 and 6 suites.
- **Wave 9:** docs; skill backports with tests (including SB-002 patch-ownership check, eval routing cases, any larger component refactoring deferred from 6.5); benchmark fixture plus answer key for the legacy-analysis benchmark (`docs/WAVE9_BENCHMARK_PLAN.md`). Expose no source to a blind discovery agent.
- Summaries and handoffs for each wave go to `temp/wave-summaries-handoffs/` and `docs/wave-summaries/`.

## Known environment facts
`python` is missing and PyYAML is not installed on this host (use `python3`). OFW_WORK_DIR is in `.env`; read single keys only. Headless FSAL renders narrower than the desktop: pass the layout lint at 1.0 and review at 1.15. Active time through Wave 6.5 is 389.8 minutes (`workorder.py active-time docs/RUN_LEDGER.jsonl`).
