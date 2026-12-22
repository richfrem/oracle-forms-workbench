# Dependencies — `modernizing-oracle-forms-to-apex`

Per `.agent/rules/dependency-management.md`, skill dependencies are declared here at the skill root.

## Mandatory (Skill Scripts)

| Dependency | Type | Version / Constraint | Notes |
|---|---|---|---|
| Python | Runtime (scripts) | `>=3.9` (standard library only) | Zero third-party Python packages; no `.in`/`.txt` lockfile required. |

## Delegated Cross-Plugin Skills & Key References (Not Copied)

Invoke these skills by name (zero copied or symlinked scripts across plugins):

| Skill | Plugin | Relevant Scripts / Reference Topics to Reuse |
|---|---|---|
| `converting-oracle-artifacts` | `oracle-forms` | `convert_fmb.py`, `convert_pll.py`, `convert_rpt.py`, `build_dependency_manifest.py`; `batch-dependency-conversion.md`, `forms-xml-schema.md`, `conversion-notes.md`, `reports-authoring.md`, `reports-build-and-run.md` |
| `compiling-and-running-oracle-forms` | `oracle-forms` | `validate_forms_xml.py`; `forms-path-and-dependencies.md`, `inheriting-forms-and-xml-roundtrip.md`, `colours-fonts-and-window-size.md` |
| `working-with-oracle-database-objects` | `oracle-forms` | `inspect_db_objects.py`, `run_sql_file.py`; `security-hardening.md`, `packages.md`, `reading-existing-database-code.md`, `forms-and-the-database.md`, `data-dictionary.md`, `synonyms-and-name-resolution.md` |
| `connecting-to-oracle-databases` | `oracle-forms` | `connection-paths.md`, `database-versions.md`, `sqlplus.md`, `ora-errors.md` |
| `building-forms-java-components` | `oracle-forms` | `component-architecture.md`, `component-governance.md`, `property-and-event-contracts.md`, `forms-side.md` |
| `testing-oracle-forms-apps` | `oracle-forms` | `manage_rules.py`, `run_scenario.py`, `build_test_report.py`; `business-rules-and-tests.md`, `capability-traceability-and-change-aware-testing.md`, `hybrid-agentic-testing-methodology.md`, `hybrid-persona-business-process-testing.md`, `multi-role-relay-simulation.md`, `persona-modes-and-constrained-runner.md`, `owner-signoff-and-uat-guide.md` |
| `setting-up-oracle-apex-testbed` | `oracle-apex` | Isolated Podman APEX environment provisioning and health checks |

## Optional / External Runtime (Not Bundled)

| Dependency | Type | Minimum / Pin | Notes |
|---|---|---|---|
| SQLcl | Oracle CLI | `>=26.1` | `apex generate`, `validate`, `import`, `export` (verify exact flags on install day). |
| Oracle APEX | Platform | `>=26.1` | Target runtime; match offline validation metadata version. |
| `oracle/skills` | Upstream Git repo (`UPL 1.0`) | Pinned commit `c49153f27308b7cfafa2eb8c583bf22b18d20b88` (`2026-12-14`) | Official `apex/apexlang-router`, `apexlang-26-2-inventory`, `apexlang-26-2-example-applications`, `apexlang-compile`, `apexlang-deploy`. Not vendored here. |
| Playwright + Chromium | Browser E2E runner | Pin in test project lockfile | Layer C/D headless UI tests and pinned-viewport assertions. |

## Verification Status
- Python validators and unit tests: verified locally with Python 3 standard library.
- Live SQLcl APEXlang round-trips, Playwright suites, and pilot migration (`examples/fel-apex/`): **not verified** in this environment.
