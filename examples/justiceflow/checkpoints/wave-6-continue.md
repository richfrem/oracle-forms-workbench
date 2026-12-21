# Wave 6 continue (DRAFT - Wave 6 is NOT closed)

Snapshot 2026-12-20 22:05 MST (machine clock). Machine-readable twin: [wave-6-draft.json](wave-6-draft.json). Schema: [SCHEMA.md](SCHEMA.md).

## Where we are
JusticeFlow (`examples/justiceflow`, branch `feat/justiceflow-app`, HEAD `e5f96b1`, whole app untracked, 5 Neon skill edits left dirty). Taken over from Gemini Neon at 21:23:51 after Wave 5. Wave 6 = real workspaces: read-side APIs (WO-6A, WO-6B), forms (WO-6C), hand-off delivery (WO-6D).

| WO | State (evidence, not confirmed closed) |
|---|---|
| 6A JF_WORKSPACE_API | `sql/10_api_workspace.sql`, `tests/wave6_api_tests.py` exist; closure unconfirmed |
| 6B JF_CASEWORK_API | `sql/11_api_casework.sql`, `tests/wave6_casework_tests.py` exist; reported 5 defects (ISS-029..033, details pending) |
| 6C Forms | 8 `forms/w6_*.py` modules written; lint/compile/FSAL unconfirmed; stray empty `forms/6_documents.py` |
| 6D Hand-off | not started (no `sql/12_*`) |

Active clock (provisional): I1 103.6 min lower bound (19:22:00-21:05:38, Neon) + I2 41.1 min open (from 21:23:51). Gap 21:05:38-21:23:51 excluded. Do not quote as exact. Ledger: `docs/RUN_LEDGER.jsonl` (last event E006).

## First steps for any agent
1. Read `docs/TAKEOVER_STATUS.md`, `docs/ISSUE_LOG.md`, `docs/work-orders/`, and the isolation rule in `sub-agents/README.md` (only this app, `~/oracle_home_14c/`, system tools, scratch under `$OFW_WORK_DIR/justiceflow/`; no other projects, no `$HOME` searches, never print env or passwords).
2. `git status` (do not commit, stash, reset, clean or checkout unless the owner asks). Compare against `git.tracked_dirty_diff_sha256_prefix` in the JSON.
3. Append a ledger `resume` event with your driver name and the machine time before working.
4. Containers `oracle23ai-lite` and `oracle-forms-14c` should be up; do not restart them or reinstall the schema without need. Only one SQL writer at a time.

## Do next (ordered)
1. Close WO-6A: install exit 0, 0 invalid objects, `wave6_api_tests.py` green twice, existing suites still green.
2. Fill ISS-029..033 with the actual 6B defects; land WO-6B (two green runs), then WO-6D.
3. Apply the ISS-028 `RUN_TAG` fix to `tests/db_tests.py` and `tests/concurrency_tests.py` (no assertion changes).
4. Forms: lint, `validate_forms_xml.py`, build, FSAL run, screenshots, shared nav.
5. At the gate write final `wave-6.json` + `wave-6-continue.md`, supersede this draft, add a ledger event.

## Resume by agent
- **Claude Code**: `cd ~/Projects/oracle-forms-workbench`, start `claude`; CLAUDE.md points to AGENTS.md. Say "Resume JusticeFlow Wave 6 from examples/justiceflow/checkpoints/wave-6-draft-continue.md". Sub-agent definitions: `sub-agents/*.md`.
- **Gemini Antigravity**: open the repo folder, point the agent at `AGENTS.md` then this file; use the same isolation rule; Antigravity may leave the earlier Neon hub process running, do not kill it.
- **Codex**: run from the repo root with the trusted-folder setting (`--cwd` the repo); first prompt: read AGENTS.md, this file and `docs/work-orders/`. Same no-commit rule.

## Persona and verifier docs (new, design only)
`sub-agents/personas/*.md`, `sub-agents/personas/SCENARIO_FAMILIES.md`, `sub-agents/verifier.md`, `sub-agents/fixtures-generator.md` define Wave 7-9 testing. Nothing there has been executed yet.

## UPDATE 2026-12-20 22:08 (lead, context nearly exhausted)

- WO-6A and WO-6B: closed, verified (see JSON). WO-6C: agent F3 running; WO-6D: SQL agent running. If the session ended, check `git status`/file mtimes under `forms/` and `sql/12_api_handoff.sql`, `tests/wave6_handoff_tests.py`; re-run the suites (wave3, db_tests, policy_oracle_tests, concurrency_tests, wave6_api_tests, wave6_casework_tests, wave6_handoff_tests) before trusting them.
- Owner visual review (conditional acceptance) items and pending owner decisions are in the JSON (`owner_review`, `pending_owner_decisions`, `remaining_wave6`). Do NOT claim owner acceptance.
- Isolation: JusticeFlow + ~/oracle_home_14c only; put the rule in every subagent prompt.
- A visible FSAL window (jf_registry, as JF_N_REGISTRY) was opened for the owner; only one FSAL at a time.
- No commits made; owner permission required. Credentials live only in the git-ignored root `.env`.

## FINAL (2026-12-21 02:10): Wave 6 closed with open items
Full orchestrated regression run.n44TID: 16/16 PASS on rotated credentials. See `checkpoints/wave-6.json`, `temp/wave-summaries-handoffs/SUMMARY-wave-6.md`. Orchestrate with `bash examples/justiceflow/scripts/orchestrate.sh build|db|ui|all`. Next: Wave 6.5 (owner instructions) before Wave 7.
