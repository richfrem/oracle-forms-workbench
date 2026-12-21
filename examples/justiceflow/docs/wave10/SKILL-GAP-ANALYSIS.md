# Skill gap analysis (Wave 10)

Status: **draft; no skill modified.** Skills examined by name only, from `plugins/oracle-forms/.apm/skills`, against JusticeFlow evidence. Item ids refer to `SKILL-IMPROVEMENT-BACKLOG.json` (SIB-nnn) and `docs/SKILL_BACKPORT_CANDIDATES.md` (SB-nnn, items 1-18).

Constraint: `building-forms-java-components` is owned by a separate agent. Findings for it are recorded, not applied.

| Skill | Gap seen in JusticeFlow | Evidence | Backlog |
|---|---|---|---|
| `testing-oracle-forms-apps` | Rules carry one scalar implementation status that mixes layers. `manage_rules.py report` counted a PARTIAL rule as proven ("51 of 54"). Acceptance test names are not resolved to real tests. A `ui` clause is free text. | `TAKEOVER_STATUS.md`, rules JSON | SIB-001, 002, 003 |
| `testing-oracle-forms-apps` | No usability gate before persona simulation; no mutation-safety convention for UI tests; no guidance for dynamic test data. | 7B persona work, PR #97 | SIB-004, 005, 006 |
| `testing-oracle-forms-apps` | Persona sandbox is by instruction only (agents had Bash). Needs a tool-bounded runner pattern (`persona_cli.py`) and a no-secrets-in-agent-environment check. | INC-001, `PERSONA_SIMULATION_W7B.md` | SIB-007 |
| `testing-oracle-forms-apps` | Smoke-level FSAL passes can be tagged as proving rules. | `test_wave5_fsal.py` | SIB-002 |
| `building-oracle-forms-apps` | No design-to-build diff: wireframe lines are not turned into checkable capability rows. | `UI_WIREFRAMES.md` §3 vs forms | SIB-008 |
| `building-oracle-forms-apps` | Process-visualization guidance (items 1-10 of SKILL_BACKPORT_CANDIDATES) is not in the UX reference; bar space must be reserved in every workspace template. | 7B | SIB-009 |
| `building-oracle-forms-apps` | Patch-file ownership check (SB-002) not backported (Wave 9 skipped). Scope: each numbered patch creates only the objects named in its header; marker tests for critical procedures. | ISS-042 | SIB-010 |
| `building-oracle-forms-apps` | Role-gated buttons need a visible reason (status message on first blocked attempt). | owner reported twice | SIB-011 |
| `building-oracle-forms-apps` | `layout_lint.py` is geometric; Retina client clips. No measured-text check. | `UX_WAVE_BACKLOG.md` #1, item 18 | SIB-012 |
| `building-oracle-forms-apps` | Hooks: `safe_exec` hook not installed (owner decision pending). | `HANDOFF-wave-7.md` | SIB-013 |
| `building-forms-java-components` (not edited) | Event emitted but not consumed; no emit/handle pairing test. `proposed` state, `skipped` state, scroll, scale already partly addressed by the other agent's PRs #91/#93/#95. | ISS-053, PR #95 | SIB-014, 015 |
| `compiling-and-running-oracle-forms` | Trace-line-per-refresh pattern and Robot calibration table (landmark offsets, fail loudly on wrong cell) not documented as a recipe. | backport items 15, 16 | SIB-016 |
| `working-with-oracle-database-objects` | Check that a signed enforcement rule is enforced at the **write path**, not only reflected in the offer list. Definer-rights packages under VPD hide rows from admin (0 rows); test accounts must be the owning role. | PSIM-2, ISS-029 | SIB-017 |
| `authoring-subagents` (outside oracle-forms) | Prompt boilerplate: isolation rule, no env dump, no `.env`, safe scratch. | SB-001, INC-001 | SIB-018 |

## Patterns that apply across skills

1. **Status is evidence, not a label.** Every skill that writes "VERIFIED" should write the layer and the commit with it.
2. **Written is not deployed is not tested.** Introduce `WRITTEN`, `COMPILED`, `DEPLOYED`, `TESTED` for agent-authored artifacts (ISS-048).
3. **Independent expectation.** Expected values must come from a source other than the code under test (generated journey plan, read-only view).
4. **Small work orders worked** (~10 min, `workorder.py`) where compile, deploy and regression stayed with the orchestrator.

## Not assessed

Skills outside this repo, including the owner's legacy-analysis plugins. See `LEGACY-ANALYSIS-AND-REPLATFORMING-IMPROVEMENTS.md` for generic requirements only.
