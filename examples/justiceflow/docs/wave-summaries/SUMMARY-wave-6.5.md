# Wave 6.5 summary: workbench improvement gate

Status: **COMPLETE (bounded)**. Implemented and unit-tested; NOT yet exercised by JusticeFlow waves (Wave 7 does that). Nothing here is owner-accepted. No push. Skill changes are in their own commit, separate from JusticeFlow files.

## Verification of this wave
- Skill unit tests: building-oracle-forms-apps 102 OK, building-forms-java-components 4 OK, testing-oracle-forms-apps 29 OK (includes Neon's 2 new rule-scan tests).
- `audit_skill.py --mode source`: PASS for all four touched skills (size warnings only: SKILL.md 82/81/82 lines against an 80-line target). `check_skill_map.py`: MAP OK.
- Neon's process-bar template (waiting/unknown states) compiles and renders its preview (jar 8860 bytes) from a fresh scaffold in scratch.
- Not re-run: the JusticeFlow integrated regression (no application code changed this wave).

## Neon's five uncommitted skill changes: reviewed and integrated
| File | Verdict |
|---|---|
| process-bar `__CLASS__Painter.java.tmpl`, `kind.json` | Adds `waiting` and `unknown` states. Compiles and previews. Integrated. |
| `manage_rules.py` + `test_manage_rules_gate.py` | SQL rule-id scan accepts categorised ids (`JF-SEC-001`) and flat ids. 29 tests pass. Integrated. |
| `windows-wsl-change-log.md` | Change-log entry only. Integrated. |

## Improvements (defect, evidence, root cause, owner, implementation, regression test, result, limits)
| WO | Defect and evidence | Root cause | Owning skill | Implementation | Test | Limits |
|---|---|---|---|---|---|---|
| 65A | 24-42 min agent tasks; quota stops lost context; decisions scattered; wall-clock time counted pauses (ledger E001-E010) | no work-order contract, no register, no active-time rule | building-oracle-forms-apps | `scripts/workorder.py` (validate, conflicts, active-time, decisions, resume); `references/orchestration-and-recovery.md` | `tests/test_workorder.py` (5) | Does not run agents. JusticeFlow ledger gives **389.8 active minutes** for Waves 0-6 (103.6 Neon + 286.1 Claude; owner-reported start, quota pause excluded). Ledger timestamps are free text; only ISO prefixes parse |
| 65B | Persona accounts, expectations and verification not formally separated; no early slice gate | persona and scenario docs were prose | testing-oracle-forms-apps | `scripts/persona_check.py`, `scripts/slice_gate.py`, `references/personas-and-vertical-slice.md` | `tests/test_persona_and_slice.py` (7) | Not yet applied to JusticeFlow's persona docs (prose, not JSON): Wave 7 task. Slice gate runs commands; it does not judge them |
| 65C | Desktop FSAL showed more clipping than headless; lint was JusticeFlow-only | headless calibration; one environment | building-oracle-forms-apps (+ pointer in compiling-and-running-oracle-forms) | `scripts/layout_lint.py` (generalised, `--width`, `--metric-scale`, `--headings`), `scripts/display_env.py` (record/compare), `references/visual-design-system.md` | `tests/test_layout_lint.py` (6), `tests/test_display_env.py` (2) | **Measured:** JusticeFlow's 15 forms: 0 findings at scale 1.0, 61 at 1.15, 94 at 1.3. Desktop host: macOS Retina 2560x1600. **Not verified:** the real desktop factor and cause (font family, OS scaling, viewport, runtime config are candidates). I took no desktop screenshots (Screen Recording settings are off limits); a calibration form plus owner or desktop capture is needed |
| 65D | `rm` with wildcards and unresolved paths; `| tail` masking failures; env and credential dumps (INC-001); credentials on argv; no `python` and no PyYAML on this host | no enforcement, only prose | building-oracle-forms-apps | `scripts/safe_exec.py` (rm, path, lint, hook, prereqs) | `tests/test_safe_exec.py` (7) | Pattern checks only; cannot see runtime-built commands; not a sandbox. Hook is **not installed** (owner decision in settings). `prereqs` on this host: `python` MISSING, PyYAML MISSING, `OFW_WORK_DIR` unset in the shell. Fixes not applied (no ad-hoc pip). JusticeFlow scripts lint clean. A false positive on `python@3.14` paths was found and fixed with a test |
| 65E | UX lessons were JusticeFlow-specific | no design standard | building-oracle-forms-apps (design, lifecycle), building-forms-java-components (reuse), compiling-and-running-oracle-forms (display), testing-oracle-forms-apps (acceptance) | references: `ui-ux-design-principles.md`, `native-forms-interaction-patterns.md`, `visual-design-system.md`, `component-selection-guide.md`; assets: `ui-design-checklist.json`, `component-decision-template.md`, `workspace-design-template.md`; `scripts/check_ui_design.py`; java skill: `references/component-governance.md`, `assets/catalogue.json`, `scripts/component_catalogue.py` (build, check, contract) | `test_check_ui_design.py` (3), `test_component_catalogue.py` (4) | Patterns are guidance, not yet proven on a new app: Wave 7B is the first acceptance test. App-local JusticeFlow components (calendar, timeline, metric cards) are not in the catalogue until reused by a second app; refactoring deferred to Wave 9. Pixel defaults are headless calibrations |

## Not done in Wave 6.5 (kept open)
- SB-002 patch-file ownership check (deterministic grep of `CREATE OR REPLACE PACKAGE` names against file headers): queued, not implemented.
- No JusticeFlow application code or database changes. Nothing re-deployed.
- ISS-040 (immutable test versions), ADR-014 second-user isolation, hearing codes, credential `.env.bak-*` cleanup: unchanged, awaiting owner (below).
- Skill `evals/evals.json` routing cases for the new references were not added.

## Owner questions
1. Approve deleting the old `.env.bak-*` files (I will list names only, never contents)?
2. Install the `safe_exec.py hook` as a PreToolUse hook (settings change is yours)?
3. Create a `python` shim or keep `python3` everywhere? Add `pyyaml` to a skill `.in` plus lock?
4. Can you take or authorise desktop FSAL screenshots of a calibration form so the real metric factor is measured?
5. Hearing outcome and disposition codes (`docs/HEARING_CODES_PROPOSAL.md`), ADR-014 sufficiency, and whether the Wave 6 "ability to deliver never implies permission to read" architecture still stands as drawn.
