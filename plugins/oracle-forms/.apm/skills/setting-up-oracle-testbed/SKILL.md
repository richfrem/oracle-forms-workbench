---
name: setting-up-oracle-testbed
description: "Provisions and configures the complete Oracle Forms 14c and Database 23ai Free container testbed on macOS or on Windows 11 (everything inside WSL2). Use when setting up the database, building the Forms 14c container, relinking runtime libraries, provisioning WebLogic domains, running the Rust workbench next to the testbed, or troubleshooting container errors."
---

# Setting Up Oracle Testbed

Sets up and runs the Oracle Forms 14c and Oracle Database Free testbed in Podman containers, plus the Rust workbench, on macOS or Windows 11. On Windows **everything runs inside the Ubuntu WSL2 distro**: Podman and the containers, Python, Java 21, the Rust app, and your coding agent. The reference pages are the single source of truth; this file only routes.

## Contents

- [Constraints](#constraints)
- [Quick start](#quick-start)
- [Run an example app on any machine](#run-an-example-app-on-any-machine)
- [Workflow](#workflow)
- [Choose your platform](#choose-your-platform)
- [Verification](#verification)

## Constraints

1. **Windows means the Ubuntu WSL shell.** Never PowerShell, never a native Windows build (Visual Studio and C++ were a red herring). Use Ubuntu's `podman`, not the Windows one or `podman-machine-default`.
2. **Credentials only from the git-ignored `.env`.** Never type or commit passwords. `git check-ignore -v .env` must match. **Never overwrite or regenerate `.env`: append only** (`create_env.py` backs it up first). On Windows read [windows-wsl-fast-path.md](references/windows-wsl-fast-path.md) before building an app.
3. **The Oracle Home is a host folder** (5.4 GB) mounted into containers. Updating images or containers never touches it. Where it lives is a setting (`OFW_ORACLE_HOME`). **On Windows install it on Ubuntu's disk from the start; never into the repo folder** (`oracle-reference-stack/oracle_home_14c`, on the slow Windows drive), and never copy it with Windows Explorer.
4. **Extra `FORMS_PATH` dependencies**: set optional `OFW_FORMS_PATH_EXTRA` in `.env` to identify read-only external source folders. The compile tools stage required sources in `<OFW_WORK_DIR>/stage/` outside the repository and publish executables to `<OFW_ORACLE_HOME>/forms_apps/<app_name>/`. See forms-path-and-dependencies.md (`compiling-and-running-oracle-forms` skill, forms-path-and-dependencies reference).
5. **Never remove or replace the owner's containers or images**, or rebuild an image, without saying what will happen first. `start_testbed.py` needs the owner's sudo password on Windows; ask the owner to run it.
6. **Do not test with Save & launch in Oracle**; each click rewrites the form's XML. Use `launch_fsal.py`.
7. **Document every step**: a change-log row and the reference that owns the topic (`.agent/rules/document-every-step.md`). Mark anything not run as not verified.
8. **Forms image and container name**: use the `oracle-forms-14c:latest` image. To name the container `oracle-forms-14c` too, set `OFW_FORMS_CONTAINER=oracle-forms-14c` in `.env`. Existing installations default to `forms-server-14c`. See [the Oracle Home reference](references/oracle-home-location.md) for replacement and mount verification.

## Quick start

From the repo root, in the Ubuntu shell on Windows:

```bash
python3 plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/scripts/create_env.py   # once: creates the git-ignored .env (--generate: local test-account passwords)
set -a; source .env; set +a
python3 start_testbed.py --status        # read-only: what is up
python3 start_testbed.py                 # start everything and confirm each part
```

## Run an example app on any machine

Before "start the CSC / FEL app", run the read-only check `python3 plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/scripts/app_ready.py <app>`. It finds which of four scenarios you are in (1 no Podman, 2 no database or Forms 14c, 3 installed but not running, 4 running but the app is not built on this machine) and prints the next steps. How to handle each: [references/running-an-example-app.md](references/running-an-example-app.md).

## Workflow

1. Read [references/clean-clone-checklist.md](references/clean-clone-checklist.md): the ordered steps from a fresh clone, per platform.
2. Do the host setup for your platform (below), then the shared steps it links: Forms 14c install, database, Rust app.
3. Start and confirm with `python3 start_testbed.py` ([references/starting-the-stack.md](references/starting-the-stack.md)).
4. Verify with `scripts/health_check.py` and the testing guide; fix errors with [references/troubleshooting.md](references/troubleshooting.md).
5. Optional: install the FEL example app (`examples/fel/README.md`) and test it with `testing-oracle-forms-apps` ([checklist](references/clean-clone-checklist.md#optional-the-example-app-and-its-tests)).
6. Record what you did in [references/windows-wsl-change-log.md](references/windows-wsl-change-log.md) and the owning reference.

## Choose your platform

| Host | Runbook |
|---|---|
| macOS (Apple Silicon) | [references/podman-setup-guide.md](references/podman-setup-guide.md): Podman machine with Rosetta 2 |
| Windows 11 | [references/windows-podman-setup.md](references/windows-podman-setup.md): WSL2 + Ubuntu, Podman in Ubuntu, the 16 fixes a fresh install needs. Status: [references/windows-podman-status-log.md](references/windows-podman-status-log.md) |

All references, linked directly (grouped list: [references/index.md](references/index.md)):

- Setup: [installing-forms-14c.md](references/installing-forms-14c.md), [database-23ai.md](references/database-23ai.md) (connections and `tnsnames.ora`: skill `connecting-to-oracle-databases`), [rust-workbench-setup.md](references/rust-workbench-setup.md), [dependencies.md](references/dependencies.md), [oracle-home-location.md](references/oracle-home-location.md), [oracle-reference-stack-map.md](references/oracle-reference-stack-map.md), [legacy-12c.md](references/legacy-12c.md)
- Running and testing: [running-an-example-app.md](references/running-an-example-app.md), [starting-the-stack.md](references/starting-the-stack.md), [external-repository-integration.md](references/external-repository-integration.md), [forms-and-reports-testing-guide.md](references/forms-and-reports-testing-guide.md), [forms-builder-gui.md](references/forms-builder-gui.md), [reports-conversion.md](references/reports-conversion.md), [reports-server-setup.md](references/reports-server-setup.md) (`rwservlet`), [reports-deploy-and-publish.md](references/reports-deploy-and-publish.md), [troubleshooting.md](references/troubleshooting.md)
- Reference and history: [native-rust-workbench-architecture.md](references/native-rust-workbench-architecture.md), [podman-architecture.mmd](references/podman-architecture.mmd), [setting-up-oracle-testbed-flow.mmd](references/setting-up-oracle-testbed-flow.mmd), [acceptance-criteria.md](references/acceptance-criteria.md), [windows-wsl-change-log.md](references/windows-wsl-change-log.md)

Converting and compiling modules that attach other modules: [references/module-dependencies-and-compile-order.md](references/module-dependencies-and-compile-order.md).

## Verification

```bash
python3 plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/scripts/health_check.py   # containers, servlet, database
python3 start_testbed.py --status
```

Verified in WSL (2026-11-14): `health_check.py`, `compile_form.py`, `convert_fmb.py --check`, `ofw_sales.fmb`, the `frmbld` GUI (WSLg), a cold stop and start. **Not verified:** `apply_forms14c_config.sh` and `provision_oracle_home.sh` on a clean Oracle Home, and the whole checklist end to end on a clean machine. Eval cases: `evals/evals.json`.
