# oracle-forms Plugin

Generated via Agent Scaffolder.

## Purpose
Oracle Forms & Reports 14c automation, XML/XSD validation, dependency-ordered manifest builds, headless compilation targeting local or dev DBs, FSAL launching, and Rust `ROS.60050` dual-engine parity.

## Plugin Components
List the self-contained skills, sub-agents, and hooks provided by this plugin here. Do NOT list them in `.claude-plugin/plugin.json` as APM and Claude Code auto-discover primitives under `.apm/`.

### Skills
- **`setting-up-oracle-testbed`**: Podman container orchestration (macOS & Windows WSL2), Oracle Home management, health checking, `start_testbed.py` guidance, and DB 23ai Free seeding.
- **`connecting-to-oracle-databases`**: `tnsnames.ora` aliases from templates (`manage_tns.py` list/show/add/remove/init), read-only checks from the Forms container (`check_tns.py` lint, name lookup, port, SQL*Plus login), `sqlnet.ora`, host client checks and Oracle Instant Client install (`check_client_env.py`: `ORACLE_HOME`, `TNS_ADMIN`, `LD_LIBRARY_PATH`, `libaio`, `DPI-1047`), SQL*Plus usage, connection `ORA-` errors, which Oracle utilities exist in each container, and which database versions the 14c (23.5) client supports.
- **`working-with-oracle-database-objects`**: inspecting (`inspect_db_objects.py`: objects, describe, source, DDL, access verdict, privileges, invalid, dependencies), writing (SQL templates for every object type), running repository `.sql` files (`run_sql_file.py`), loading CSV data (`csv_to_inserts.py`), users, roles and defense-in-depth security (secure application roles, VPD, auditing), and a self-test (`selftest_objects.py`).
- **`converting-oracle-artifacts`**: Authoritative 14c conversion (`Forms2XML`, `XML2Forms`, `convert_pll.py`, `convert_rpt.py` `rwconverter`) for `.fmb`/`.mmb`/`.olb`/`.pll`/`.rdf`, Stage 0–2 dependency-ordered manifest builds (`build_dependency_manifest.py`), XSD extraction, and Rust `ROS.60050` offline conversion guidance.
- **`compiling-and-running-oracle-forms`**: Forms 14c XSD/DTD validation (`validate_forms_xml.py`), headless compilation (`compile_form.py`, `compile_from_manifest.py`) targeting local `FREEPDB1` or non-local dev DBs (`forms_apps/<app_name>/`), and FSAL launch (`run_form.py`, `launch_fsal.py`).
- **`testing-oracle-forms-apps`**: end-to-end tests of a running form: business scenarios (`run_scenario.py`; Given/When/Then, trace checks, refusal cases, SQL proof as the test user), the FSAL driver for macOS (`drive_fsal_ui.py`, `fsal_robot.java`: accessibility tree to find, `java.awt.Robot` to act), Robot Framework on the host (`FsalHostLibrary.py`) or in a headless `linux/amd64` container (`assets/container-runner/`: Xvfb, SikuliX, DatabaseLibrary), test screenshots and a comparison of test tools.
- **`building-oracle-forms-apps`**: the full-cycle orchestrator for a new app: a resumable interview from a decision tree (six entry cases; version 1 builds the new-app path), requirements ingest, rules sign-off gate, an app kit (`new_app.py`, `new_app_forms.py`: SQL, API, tests, forms, scenarios), a build graph (`plan_app.py`, validated by `orchestrating-agent-work`), a hash-chained run log and audit (`run_step.py`, `audit_run.py`), `preflight.py`, `snapshot_diff.py` and `remove_app_forms.py` for a clean uninstall, and `compare_to_reference.py` (structural check against CSC). Uses the other skills by name.
- **`testing-forms-parity`**: Offline `ROS.60050` binary/XML parity (`cargo test -p oracle-forms-binary`, `run_roundtrip.py`, `compare_artifacts.py`) and live Oracle 14c vs. native Rust query/runtime parity (`test_parity.py`).
- **`comparing-forms-features`**: Side-by-side feature comparison, compatibility scoring, built-in subprogram auditing, and latency benchmarking between Oracle Fusion Middleware 14c and the native pure-Rust Oracle Forms Workbench.

### Sub-Agents

### Hooks

## Directory Structure

```text
oracle-forms/
├── .apm/
│   └── skills/
├── .claude-plugin/
│   └── plugin.json
├── apm.yml
└── README.md
```
