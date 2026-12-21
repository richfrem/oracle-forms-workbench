# JusticeFlow handoff - Wave 6 CLOSED WITH OPEN ITEMS (2026-12-21 02:10)
Resume: read examples/justiceflow/checkpoints/wave-6-draft.json + wave-6-draft-continue.md, docs/DECISIONS.md (OWNER-DECISIONS-W6, PROCESS-RULES-W6, ADR-011..013), docs/ISSUE_LOG.md, docs/RUN_LEDGER.jsonl.
## Rules (owner)
- Isolation: only ~/Projects/oracle-forms-workbench (examples/justiceflow + skills read-only), ~/oracle_home_14c, handoff bundle. NEVER other projects. Put in every subagent prompt.
- Safe scratch: mktemp -d, no rm of existing scratch, idempotent edits, pipefail.
- Tasks <= ~10 min, progress file, orchestrator-only build/regression: `bash examples/justiceflow/scripts/orchestrate.sh build|db|ui|all`.
- Scope freeze Wave 6; polish -> Wave 7B. Local commit allowed after review (no push, no credentials). Credential rotation approved. Owner will send Wave 6.5 instructions: STOP after Wave 6 close until given (or proceed per owner overnight authorization: all waves authorized; do 6.5 only with instructions, else note as open question).
## State
Wave 6 closed: orchestrated run.n44TID 16/16 PASS (rotated credentials). Final checkpoint: examples/justiceflow/checkpoints/wave-6.json + wave-6-continue.md. Summary: SUMMARY-wave-6.md. Open items: summary section "Known open / partial".
Next: Wave 6.5 workbench improvement gate (owner instructions not yet received - ask/list as open question; do NOT start Wave 7 data work blindly), then Wave 7 (six reports real, fixtures generator, personas, verifier), Wave 8 verification (rules report regen, 54 rules/74 ACs, oracle vectors, forensic-code-auditor), Wave 9 docs/backports/benchmark. Subagents: tasks <=10 min, progress files under examples/justiceflow/docs/progress/, orchestrator-only build/regression (scripts/orchestrate.sh), haiku for mechanical/review tasks, isolation rule in every prompt.
Credentials: rotated; use scripts/rotate_credentials.py if needed (never print). Commit: local only, no push, verify no credentials.
