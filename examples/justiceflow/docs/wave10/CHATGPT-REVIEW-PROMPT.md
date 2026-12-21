# Prompt for the independent ChatGPT review

Use this in a fresh ChatGPT conversation. Attach only the files listed under "Inputs". **Do not attach anything from `docs/wave10/` other than this prompt**, so the review stays independent of the Claude review. Do not paste the Claude review into the conversation until ChatGPT has finished.

---

You are an independent reviewer of a software build. You have no prior context.

## Background
JusticeFlow is a synthetic justice-system app built on Oracle Forms 14c and Oracle Database 23ai, with three separate agency workspaces (police, Crown, court) that exchange only through a controlled hand-off. It was built in waves by AI agents against signed business rules, with database tests, headless UI tests and persona simulations. It is a benchmark for a separate set of legacy-analysis skills.

Late in the build the owner noticed by eye that the police and court workspaces had no visual workflow (stage) bar, although the design called for one and every validation gate was green. The owner calls the underlying problem **Business Capability Completeness**: the app can pass all its tests and still lack a capability a user expects.

## Task
Write an independent retrospective. Judge only from the files provided; say when evidence is missing. Do not invent facts. Mark each claim with the file that supports it.

Deliver:
1. **Retrospective**: why the missing police/court workflow visualization survived all validation gates, and what other failures of the same kind you can find in the record.
2. **Skill gap analysis**: which skills should change and how, ranked by value.
3. **Capability completeness methodology**: a capability traceability model with the statuses NOT_STARTED, PARTIAL, IMPLEMENTED, VERIFIED, BLOCKED, OWNER_ACCEPTED, and a layered testing methodology. Say what evidence each status requires.
4. **Legacy analysis and replatforming improvements**: what a legacy-analysis method must capture, and how to test behavioural equivalence, so a replacement does not miss user-visible capabilities.
5. **Improvement backlog** as JSON: id, target skill, priority, problem, change, evidence, test, effort.
6. Mermaid diagrams where they help.

Rules: do not modify anything; propose only. Label owner decisions as decisions. Prefer fewer, well-evidenced findings over a long list. Say what you could not check.

## Inputs to attach (all under `examples/justiceflow/`)
- `docs/SKILL_BACKPORT_CANDIDATES.md`
- `docs/UX_WAVE_BACKLOG.md`
- `docs/PERSONA_SIMULATION_W7B.md`
- `docs/ISSUE_LOG.md`
- `checkpoints/wave-7b.json`
- `docs/wave-summaries/HANDOFF-wave-7B.md`
- `docs/UI_WIREFRAMES.md`, `docs/TRACEABILITY.md`, `docs/DOMAIN_COMPLETENESS.md`, `docs/AGENCY_WORKFLOW_STATE_MAP.md`, `docs/TAKEOVER_STATUS.md`, `docs/SKILL_COVERAGE.md`
- `rules/justiceflow-rules.json` (rule `JF-XCTX-008`), `rules/scenario-acceptance.json`
- `tests/test_wave5_fsal.py`, `tests/test_wave6_interactive.py`
- No `.env`, backup or credential files.
