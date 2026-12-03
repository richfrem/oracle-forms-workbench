# AGENTS.md

## Overview

**Oracle Forms Workbench** is a native Rust development workbench for inspecting, reverse-engineering, authoring, modifying, comparing, and running Oracle Forms & Reports artifacts (`.fmb`, `.mmb`, `.olb`, Forms2XML exports, `.pld`, `.pll`, `.rdf`, `.rpt`). The Rust inner loop edits XML/PLD, validates XML against `forms-14c.xsd`, runs native multi-form PL/SQL/DB sessions (`LOGON`/`LOGOUT`/`ON-LOGON`, `NEW_FORM`/`CALL_FORM`/`OPEN_FORM`, `FORMS_DDL` role recovery, `webutil.rs` client equivalents, SID/TNS + OUT-bind Oracle Thin calls, `formsweb.cfg` `otherparams`), and builds offline `ROS.60050` binaries (`export-binary`) for round-trip tests; optional Oracle Fusion Middleware 14c builds Stage 2 source binaries offline (`XML2Forms`), compiles DB-connected Stage 3 executables (`.fmx`/`.mmx`/`.plx`), and launches FSAL. Preserve this full development loop rather than treating the project as read-only.

---

## Architecture & Layout

Read [architecture.md](architecture.md) before any setup, run, Oracle tooling, or Rust task. Two separate apps exist: **App 1** is the Rust workbench (`crates/oracle-forms-*`, `ui/`, `samples/`, port `7070`, zero JVM or Oracle runtime requirement, with `crates/oracle-forms-desktop` planned post-parity per `Plan 11 §7`); **App 2** is the optional Podman stack (`oracle-reference-stack/Containerfile.14c`, `compose.yaml` with `oracle23ai-lite` + `forms-server-14c`, and skills under `plugins/oracle-forms/.apm/skills/`). App 1 invokes App 2 only for **Compile Only (14c)** (`run_form.py --no-launch`), **Build & Compile (14c)** (`run_form.py`), and **Launch in 14c** (`launch_fsal.py`). On macOS, Rust runs natively and Podman runs in a VM with Rosetta; on Windows, **all** tooling (Podman in the `Ubuntu` WSL2 distro—never `podman.exe` or `podman-machine-default`—Python, Java 21 for FSAL, and Rust) MUST run inside Ubuntu WSL2, with `OFW_ORACLE_HOME` and `OFW_WORK_DIR` outside this checkout on Ubuntu's disk (never `/mnt/c`; native Windows Visual Studio builds are unsupported).

---

## Core Commands

```bash
python3 start_testbed.py [--no-forms|--status|--stop-rust|--stop-forms]  # stack lifecycle (needs user for sudo)
cargo run -p oracle-forms-server                                         # native Rust UI on http://127.0.0.1:7070
cargo check && cargo test                                                # required Rust gate (0 warnings)
node --test tests/ui_*.test.cjs && python3 tests/test_reference_pipeline.py  # UI + pipeline test suites
cargo run -p oracle-forms-cli -- inspect samples/orders_fmb.xml          # CLI: inspect | query | dump-sql | export-binary
```

On Windows WSL2, launch Rust with `. "$HOME/.cargo/env"; export XDG_RUNTIME_DIR=/run/user/$(id -u) CARGO_TARGET_DIR=$HOME/ofw-target`. Check status with `start_testbed.py --status` first; if WSL reboots, let the user enter `sudo` to recreate `/run/user/<uid>`. Run Oracle utilities (`frmcmp_batch`, `rwconverter`) inside throwaway `podman run --rm` containers from `oracle-forms-14c:latest`, and provision, copy, or verify `OFW_ORACLE_HOME` (and verify the `forms-server-14c` `/oracle_home_14c` mount) only via `oracle-reference-stack/provision_oracle_home.sh`.

---

## Non-Negotiable Rules & Invariants

- **Mandatory Rules**: ALWAYS read all files in `.agent/rules/` (including [cross-project-isolation.md](.agent/rules/cross-project-isolation.md) [document-every-step.md](.agent/rules/document-every-step.md) and, for form rendering, [ui-layout-and-runtime-parity.md](.agent/rules/ui-layout-and-runtime-parity.md)) first; if instructions conflict, follow the rule, tell the user, answer yes/no first, and confirm rule and change-log compliance at start and end.
- **Document Every Step**: MUST log every change, error, and fix immediately in the change log and owning reference; keep how-to docs once in testbed references, script hand work, and mark anything unverified; see [document-every-step.md](.agent/rules/document-every-step.md).
- **Cross-Project Isolation**: NEVER place external files or outputs in this repo (`samples/`, `temp/`, `context/`); keep `OFW_FORMS_PATH_EXTRA` read-only and direct external outputs to an external `OFW_WORK_DIR`; see [cross-project-isolation.md](.agent/rules/cross-project-isolation.md) and [project-file-inspection-authorization.md](.agent/rules/project-file-inspection-authorization.md).
- **Coding Conventions**: MUST make edits directly in place, follow language headers and style rules, and run `cargo check` and `cargo test` with zero warnings after every modification; see [coding-conventions.md](.agent/rules/coding-conventions.md).
- **Zero Runtime Coupling**: NEVER add JVM, Node.js, or Oracle runtime dependencies to `crates/`; native parsing, PL/SQL, sessions, and Thin/SQLite/Mock DB paths MUST work standalone, leaving Oracle compilation and FSAL strictly optional.
- **Container & Operational Discipline**: NEVER start, stop, remove, or rebuild containers/images without approval; follow documented steps first, reproduce exact blockers (e.g. `GET /api/forms/oracle-preview/readiness`), keep shared macOS code intact, and give concise unblock steps.
- **Save Semantics & Test Discipline**: ALWAYS distinguish Save Form (updates `samples/<form>_fmb.xml` in place; NEVER create `_edited_N`/`_copy`/`_v2` copies, excepting app lossy-summary fallback) from Save Record, and NEVER click Build & Compile (14c) / Save & launch on `samples/` to test.
- **Credentials, Paths & Honest Claims**: NEVER hardcode machine paths or persist passwords (use git-ignored `.env`), keep native sessions read-only without DML opt-in, validate XML against `forms-14c.xsd`, and NEVER overstate parity or build/compile equivalence.

---

## Building and Testing Forms Apps: Key Findings

Verified while building the FEL example app (`examples/fel/`, 2026-12). Details live in the owning skill; this list keeps agents aware of them.

- **Role-based UI is presentation, not access control.** Show, hide or disable buttons and menus per role for usability only; enforce every rule in the database (grants, roles, an API package, VPD, audit). Forms users log in with their own database account, so any SQL tool bypasses the screens. Test the database rules directly as each account (`examples/fel/tests/db_tests.py`).
- **Form parameters reach a form only as `launch_fsal.py --param otherparams=NAME=VALUE`**; a plain `NAME=VALUE` on the URL is ignored (`compiling-and-running-oracle-forms`).
- **`SET_ITEM_PROPERTY(..., FONT_SIZE, n)` takes hundredths of a point** (`1000` = 10 pt); `12` makes text invisible. Exact run-time colours use `'rRgGbB'` 0-255 (`colours-fonts-and-window-size.md`).
- **Never type or click blind in a running form**: find by prompt, hint or label (accessibility tree), act with `java.awt.Robot`, check a test-mode trace (off by default), prove in SQL as the test user; stop at the first surprise. Exit with unsaved changes defaults to saving (`testing-oracle-forms-apps`).
- **Keys depend on the server's key file**: this testbed uses `fmrweb.res` (Enter Query F11, Execute Query Ctrl+F11, Commit Ctrl+S, Exit F4); F7/F8/F10 are `fmrpcweb.res`.
- **Networks**: testbed containers sit on `oracle-reference-stack_oracle-net` and the test network `forms-test-net` (aliases `oracle14c`, `oracle23ai`); WebLogic listens only on networks attached before it started, so attaching a network needs a Forms restart (owner's approval). Table: [architecture.md](architecture.md#containers-and-networks-including-the-test-runner).
- **Headless tests**: the runner container draws FSAL on Xvfb (invisible on the desktop; screenshots need no host permission); the screen must be at least the form's design width; the FSAL logon is resolved by the Forms server's `tnsnames.ora`; WebLogic listens only on networks it had when it started (`container-runner.md`).
- **Test-account passwords**: an agent may generate them with `create_env.py --generate` (only into git-ignored `.env`, never shown, never committed; secret scanners flag them). Administrator passwords stay the owner's.
- **Custom UI that Forms items cannot draw is a Java bean** (`building-forms-java-components`): a `VBean` subclass in a Bean Area item, scaffolded by a component factory, compiled `--release 17` against the Oracle Home's `frmall.jar`, previewed headless as a PNG. Deploy = jar in `<Oracle Home>/forms/java` (served at `/forms/java/`) **and** listed in `archive=` of the app's own formsweb.cfg section (FEL: `[fel]`); launch with `--config <section>`. FSAL 14.1.2 ran the unsigned jar; no server restart needed. Display only: the database still enforces every rule. Verified with the FEL process bar and app header (2026-12-03).
- **Example apps live in `examples/<app>/`**; `samples/` is the workbench's fixture folder. Generated XML and binaries go to `OFW_WORK_DIR` and `forms_apps/<app>`.
- **Dependencies**: every skill documents its dependencies; third-party Python goes through `requirements*.in` + a `pip-compile --generate-hashes` lockfile (`.agent/rules/dependency-management.md`).

---

## On-Demand Skills & Reference Index

- **Setup & Testbed**: `setting-up-oracle-testbed` (`SKILL.md`, `references/index.md`) — start at [`clean-clone-checklist.md`](plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/references/clean-clone-checklist.md), [`starting-the-stack.md`](plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/references/starting-the-stack.md), [`oracle-home-location.md`](plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/references/oracle-home-location.md), [`windows-podman-setup.md`](plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/references/windows-podman-setup.md), [`windows-podman-status-log.md`](plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/references/windows-podman-status-log.md), and [`windows-wsl-change-log.md`](plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/references/windows-wsl-change-log.md).
- **Database Connections**: `connecting-to-oracle-databases` — `tnsnames.ora` aliases (`manage_tns.py`), connection checks from the Forms container (`check_tns.py`), host Instant Client and environment variables (`check_client_env.py`), SQL*Plus, `ORA-121xx`/`ORA-28040`, supported database versions.
- **Database Objects & Security**: `working-with-oracle-database-objects` — SQL templates (tables, views, indexes, sequences, procedures, functions, packages, triggers, users/roles, security, data load), `run_sql_file.py` (run repo `.sql` via SQL*Plus), `csv_to_inserts.py` (load data), `inspect_db_objects.py` (describe, source, access verdict, invalid), `selftest_objects.py`; roles do not count in definer-rights PL/SQL; the testbed `FORMS_USER` holds `DBA`.
- **Testing Running Forms**: `testing-oracle-forms-apps` — `run_scenario.py` (scenario JSON: launch as a test user, steps checked against the form's test-mode trace, refusals with `error_expected`, SQL checks as the test user), `drive_fsal_ui.py` + `fsal_robot.java` (macOS accessibility to find, `java.awt.Robot` to act; never type blind), `FsalHostLibrary.py` and `assets/container-runner/` (Robot Framework on host, 2/2, and in a `linux/amd64` Xvfb container, 3/3; HTML report `build_test_report.py`). Tell the person before a run; never change Screen Recording or Accessibility settings. FEL launches with the `[fel]` formsweb.cfg section (scenario `launch.config`). Example app: `examples/fel/` (setup, test accounts and reset in `examples/fel/README.md`; `install.sh`, `forms/build_forms.sh`, `tests/db_tests.py`, `tests/ui_scenarios/`). Keep example apps in `examples/<app>/`; `samples/` holds only the workbench's fixture files.
- **Java Components**: `building-forms-java-components` — `new_component.py` (component factory; kinds `process-bar`, `page-header`, `blank`), `build_component.py` (javac `--release 17` + `frmall.jar`, jar, headless PNG preview), `deploy_component.py` (jar to `forms/java`, formsweb.cfg `archive`, backup, served check). References: Bean Area XML and PL/SQL (`forms-side.md`), deployment (`deploying-components.md`), dependencies.
- **Conversion, Build & Parity Skills** (under `plugins/oracle-forms/.apm/skills/`): `converting-oracle-artifacts` (FMB/MMB/OLB/PLL/RDF, `test_conversions.py`, schema extraction), `compiling-and-running-oracle-forms` (`validate_forms_xml.py`, `compile_form.py`, `run_form.py` / `--no-launch`, `launch_fsal.py`, `forms-14c.xsd`), `testing-forms-parity`, and `comparing-forms-features`; read each `SKILL.md` and [plugins/oracle-forms/README.md](plugins/oracle-forms/README.md) before using.
- **Run, Config & Architecture**: Read [README.md](README.md) for the end-to-end workflow, [HOW-TO-RUN.md](HOW-TO-RUN.md) for server/CLI/manual launch steps, [architecture.md](architecture.md) for crate/API boundaries, and [DEPENDENCIES.md](DEPENDENCIES.md) for Rust toolchain prerequisites.
- **Plans & Parity Testing**: Read [`vision.md`](docs/plans/vision.md), [`14-MODERN-IDE-DUAL-ENGINE-PLAN.md`](docs/plans/14-MODERN-IDE-DUAL-ENGINE-PLAN.md), [`06-IMPLEMENTATION-ROADMAP-AND-MILESTONES.md`](docs/plans/06-IMPLEMENTATION-ROADMAP-AND-MILESTONES.md), and [`10-NEXT-PHASE-SESSION-PROMPT.md`](docs/plans/10-NEXT-PHASE-SESSION-PROMPT.md) before extending features; run offline binary parity with `experiments/fmb-re-test/run_roundtrip.py`.

