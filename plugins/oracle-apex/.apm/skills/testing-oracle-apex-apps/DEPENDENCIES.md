# Dependencies — `testing-oracle-apex-apps`

Per `.agent/rules/dependency-management.md`, skill dependencies are declared here at the skill root.

## Mandatory (Skill Scripts)

| Dependency | Type | Version / Constraint | Notes |
|---|---|---|---|
| Python | Runtime (scripts) | `>=3.9` (standard library only) | Zero third-party Python packages; no `.in`/`.txt` lockfile required. |

## Delegated Companion Skills (Not Copied)

| Skill | Plugin | Purpose |
|---|---|---|
| `testing-oracle-forms-apps` | `oracle-forms` | Forms FSAL baseline screenshots, rule IDs (`business-rules-and-tests.md`), persona testing (`hybrid-agentic-testing-methodology.md`), and owner UAT (`owner-signoff-and-uat-guide.md`) |
| `setting-up-oracle-apex-testbed` | `oracle-apex` | Running `apex-db` (`APEXPDB1`) and ORDS on `127.0.0.1:8181` |
| `modernizing-oracle-forms-to-apex` | `oracle-apex` | Acceptance gates (`migration-acceptance-gates.md`) and scenario contracts |

## Optional / External Runtime (Not Bundled)

| Dependency | Type | Minimum / Pin | Notes |
|---|---|---|---|
| SQLcl | Oracle CLI | `>=26.1` (verified `26.3.2.0`) | Runs pooled-session `apex_session` VPD proofs and DB API allow/deny tests |
| Playwright + Chromium **or** `/browser` | Browser runner | Tool-dependent | Choose Playwright for headless CI regressions or `/browser` for interactive CLI agent visual checks |

## Verification Status
- `scripts/check_parity_report.py` and unit tests: verified locally with Python 3 stdlib.
- Pooled-session VPD proof pattern: verified live on `APEXPDB1` / `FEL104` (4/4 PASS, 2026-12-21).
- Automated headless Playwright suite: **not yet implemented / unverified**.
