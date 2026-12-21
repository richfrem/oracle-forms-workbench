# JusticeFlow — Skill Coverage & Improvement Opportunities

> **Purpose:** Track which workbench skills have been exercised on JusticeFlow, their honest status, upstream fixes already completed, and open improvement opportunities.

## 1. Skill Coverage Matrix

| Skill | Used in JusticeFlow? | Status | Notes & Evidence |
|---|---|---|---|
| `building-oracle-forms-apps` | Yes | `IMPLEMENTED` | App layout, rules-first workflow, owner sign-off gate |
| `testing-oracle-forms-apps` | Yes | `VERIFIED` (Wave 0 fix) | `manage_rules.py` updated to scan categorized IDs (`JF-SEC-001`, etc.); full DB/FSAL scenario runs pending Wave 2+ |
| `building-forms-java-components` | Yes | `VERIFIED` | Built, previewed, and HTTP-served `jf_process_bar.jar` (9034 B) and `jf_activity_timeline.jar` (12091 B; 31/31 assertions) |
| `setting-up-oracle-testbed` | Yes | `VERIFIED` | Existing 23ai + Forms 14c container stack used for JAR serving and compilation checks |
| `connecting-to-oracle-databases` | Yes | `IMPLEMENTED` | SQL*Plus / container DB alias patterns referenced for Wave 2 DB build |
| `working-with-oracle-database-objects` | Yes | `VERIFIED (Wave 2 Spike)` | Multi-schema packages, VPD (`DBMS_RLS`), lock-ordered revocation, `jf_rpt_ctx`, and grant-audit tests verified (`test_spike_db.py`: 40/40) |
| `converting-oracle-artifacts` | Yes | `VERIFIED (Wave 2 Spike)` | `rwconverter` used live in `run_spike_report.py` to compile spike report |
| `compiling-and-running-oracle-forms` | Yes | `VERIFIED (Wave 2 Spike)` | `build_spike_forms.sh` (0 lint findings, 14c XSD `PASS`, 2 compiled/0 failed) + live headless FSAL `test_spike_fsal.py` (Pass 1 & 2 exit 0) |
| `applying-bc-design-system` | Yes (referenced) | `IMPLEMENTED` | `generate_oracle_forms_theme.py` needs `@bcgov/design-tokens`; fell back to `bcds_theme_olb.xml` |
| `forensic-code-auditor` | Pending | `PROPOSED` | Planned after Wave 2 implementation for cross-entrypoint authority & invariant audit |

## 2. Completed Upstream Fixes (Wave 0)

| # | Target | Change | Status |
|---:|---|---|---|
| 1 | `testing-oracle-forms-apps/scripts/manage_rules.py` | Updated rule-ID regex to support optional category segments (`(?:[A-Z]+-)?\d{3}`), enabling `JF-SEC-001`..`JF-XCTX-009` alongside legacy `CSC-BR-NNN` / `FEL-BR-NNN` (ADR-003). | `VERIFIED` |
| 2 | `building-forms-java-components` (`process-bar`) | Added `waiting` and `unknown` states rendered with a dashed non-color border plus distinct text labels/tooltips (ADR-004). | `VERIFIED` |

## 3. Open Gaps & Improvement Opportunities

1. **Screenshot-driven visual refinement loop (`building-oracle-forms-apps` / `compiling-and-running-oracle-forms`):** High-value Wave 9 skill-backport candidate — proven in Wave 5's 3-pass loop (`ISS-019`..`ISS-027`, 7/7 live headless FSAL PASS). Standardize the bounded 2–3 pass loop: `Generate -> Compile & Launch -> Capture headless FSAL screenshot -> Review visual quality -> Adjust -> Approve`.
2. **Documentation & ADR skill reuse (`documenting-architecture` / `managing-adrs`):** JusticeFlow currently maintains living docs and ADRs manually under `examples/justiceflow/docs/`. Consider reusing standardized ADR numbering/validation or architecture diagram export scripts from `managing-adrs` and `documenting-architecture` in a future pass.
3. **Theme generator path mismatch (`applying-bc-design-system` vs `bc-gov-design-system`):** Align the path/reference used by `applying-bc-design-system` and any Forms theme generator scripts with the installed `bc-gov-design-system` package layout so `BC Sans` and token lookups resolve cleanly across machines.
4. **SQL*Plus operational notes (Wave 3):** Document `SYSTEM` account locked (`ORA-28000`) fallback and `&` in SQL*Plus comments (`SET DEFINE OFF` to prevent interactive prompts) in `working-with-oracle-database-objects`.

## 4. Wave 6 Skill Use (WO-6K)

Status names follow the table in section 1. Where a claim is not backed by a recorded run it is marked `unverified`.

| Skill | Used in Wave 6? | Status | Notes & Evidence |
|---|---|---|---|
| `building-forms-java-components` | Yes | `unverified` (Wave 6) | Side-nav scrolling (up to 64 entries, `components/side_nav/component.json`) and scheduler calendar lane fix (`components/scheduler_calendar`). No Wave 6 FSAL run recorded. |
| `compiling-and-running-oracle-forms` | Yes | `unverified` (Wave 6) | Wave 6 `.fmb`/`.fmx` build via `forms/build_forms.sh` and `generate_wave6_forms.py`. Compile and live-run results for Wave 6 not recorded in `docs/progress/`. |
| `testing-oracle-forms-apps` | Yes | `unverified` (Wave 6) | `tests/wave6_*.py` suites exist (section 3.6 of `API_CONTRACTS.md`); none recorded as passing. `tests/lint_layout.py` used with `forms/w6_finalize.py`. |
| `applying-bc-design-system` | Yes (referenced) | `unverified` (Wave 6) | Theme XML `bcds_theme_olb.xml` passed to `generate_wave6_forms.py --theme`. Token source for Wave 6 not re-checked in this pass. |
