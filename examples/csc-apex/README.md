# CSC-APEX Modernization Package (Offline Analysis — Not Yet Deployed)

Source application: [`examples/csc/`](../csc/README.md) (read-only; untouched).
Generated using [`modernizing-oracle-forms-to-apex`](../../plugins/oracle-apex/.apm/skills/modernizing-oracle-forms-to-apex/SKILL.md).

## Status
- **Layer A (offline contract artifacts):** Generated & validated with `validate_migration_artifacts.py`.
- **Layer B–D (live DB, SQLcl `apex generate/validate/import/export`, Playwright, pooled-session security):** **NOT YET RUN / UNVERIFIED** (requires Wave A1/A2 isolated APEX testbed + SQLcl `>=26.1`).

## Contents
- `source-manifest.json` — SHA-256 inventory of 26 source files in `examples/csc/`.
- `capability-matrix.json` — 30 mapped capabilities (all rules from `examples/csc/rules/csc-rules.json` + `process_bar` + `app_header` + `csc_case_list.xml` report).
- `migration-risk-register.json` — 4 risks (critical: `SYS_CONTEXT('USERENV','SESSION_USER')` in `csc_access`, `csc_sec`, and `csc_api` under pooled ORDS sessions).
- `scenario-contract.json` — 7 allow/deny equivalence scenarios with pinned `1280x720` default viewports.
- `db/apex_identity_bridge_draft.sql` — Draft `APEX$SESSION` identity bridge (NOT executed or verified yet).
- `apexlang/` — Reserved for SQLcl `apex generate` output in Wave A2/A4.

## Key Findings from Source Inspection
1. **Pooled-session identity (critical):** `csc_access`, `csc_sec` (VPD `CSC-BR-001`), and `csc_api` read `SYS_CONTEXT('USERENV', 'SESSION_USER')`. Under ORDS pooling, that returns the parsing schema — adapt to a fail-closed request-scoped `APEX$SESSION` helper before deployment and test cross-user pool reuse.
2. **6-stage chevron navigation:** `process_bar` + stacked canvases map cleanly to native APEX step/tab regions where clicks never mutate case status and `CSC_API.ACTIONS` drives visibility.
3. **Commit-free API:** `CSC_API` already contains no internal commits — ideal for atomic APEX page submits with `version_no` optimistic locking (`CSC-BR-021`).
4. **Report:** `examples/csc/reports/csc_case_list.xml` maps to an Interactive Report with native print/PDF preserving `CSC_CASE_VPD`.
