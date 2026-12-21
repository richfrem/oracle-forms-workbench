# JusticeFlow — developer shift change
## Read this first (Claude Code or Gemini Neon)
Prepared 2026-12-20 for Richard Fremmerlid. This is an additive continuation pack, not a new application specification. Original repo: https://github.com/richfrem/oracle-forms-workbench. Local checkout reported: ~/Projects/oracle-forms-workbench. Project: examples/justiceflow. Oracle work area: ~/oracle_home_14c/ofw-work/justiceflow.

**Objective:** finish the existing build through Waves 6–9, preserve the signed Wave 1 baseline, complete real FSAL workflows, and establish a reproducible test asset for legacy-analysis skills. Do not rebuild completed modules from scratch.

Files:
- HANDOFF_PROMPT.md — primary instructions to paste or ask the new agent to read.
- NEON_LAST_STATUS.txt — owner's supplied last session output, unmodified (reported, not independently verified).
- VERIFIED_STATE_TO_RECHECK.md — condensed takeover checklist and known unfinished items.
- DOMAIN_REQUIREMENTS.md — detailed BC-inspired functional requirements supplement.
- DOMAIN_ENTITY_CATALOG.json — proposed structured field inventory for gap analysis; NOT a migration.
- SCENARIO_CATALOG.md — independent synthetic scenario and expected results suggestions.
- SOURCES.md — evidence and policy links; design vs official source differentiation.
- BENCHMARK_AND_CLOCK.md — legacy analysis benchmark and active-time accounting.

Unzip outside the repo (or into an untracked working folder deliberately chosen by owner). Work in the existing checkout. Stop the old Neon session and its writing children before opening Claude Code there. Inspect before changing anything. Do not blindly clean, stash, reset, re-install the DB, discard dirty files, or run a second concurrent writer. The user's credentials, local DB, live app, original signed rule file and existing skill versions must be preserved.

Suggested initial message to Claude Code:
“Read START_HERE.md, HANDOFF_PROMPT.md and all companion files in this extracted handoff folder. Take over the existing JusticeFlow project from Neon, reconcile the actual repository and runtime, then continue the original plan. I authorize continuing the approved implementation; request approval for material rule amendments or destructive/unplanned operations. Keep a build clock excluding quota waits. Show me Wave 6 running in FSAL when ready.”
