# Setting up the FEL example app (Windows 11 and macOS)

Step by step from a working testbed to FEL running with its header, process bar and tests. Written for
**Windows 11**, where everything runs inside **Ubuntu on WSL2**; macOS differences are noted per step.

**Status (2026-12-03):** every step was run on macOS (Apple Silicon). On Windows the testbed itself was
verified end to end on 2026-11-13/14 (setting-up-oracle-testbed), but **FEL has not yet been run on
Windows**: the Windows lines below are taken from the verified testbed setup and are **not verified** for FEL.
Record what you find in the testbed change log (`setting-up-oracle-testbed/references/windows-wsl-change-log.md`).

## Contents

- [Before you start](#before-you-start)
- [1. Extra packages in Ubuntu](#1-extra-packages-in-ubuntu)
- [2. BC Sans and the design-system skill](#2-bc-sans-and-the-design-system-skill)
- [3. Passwords in .env](#3-passwords-in-env)
- [4. Database](#4-database)
- [5. Forms, menu, library and Java components](#5-forms-menu-library-and-java-components)
- [6. Run it](#6-run-it)
- [7. Test it](#7-test-it)
- [Checklist](#checklist)
- [Troubleshooting](#troubleshooting)

## Before you start

| Need | Windows 11 | macOS |
|---|---|---|
| Shell | **Ubuntu (WSL2) terminal only**, never PowerShell | Terminal |
| Testbed running | Forms 14c and Oracle Database Free in Podman inside Ubuntu: `plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/references/clean-clone-checklist.md` | same |
| Check | `python3 start_testbed.py --status`: Forms servlet on `:7001`, database `FREEPDB1` up | same |
| `.env` | In the repo root, git-ignored; `OFW_ORACLE_HOME` and `OFW_WORK_DIR` on **Ubuntu's disk** (`/home/<you>/oracle_home_14c`), never under `/mnt/c` | `/Users/<you>/oracle_home_14c` |
| Container names | `.env` `OFW_FORMS_CONTAINER` (older installs: `forms-server-14c`) and `OFW_DB_CONTAINER` (default `oracle23ai-lite`) | same |

Run every command from the repository root after loading `.env`:

```bash
cd /mnt/c/Users/<you>/source/repos/oracle-forms-workbench   # Windows: your clone, seen from Ubuntu
set -a; source .env; set +a
```

## 1. Extra packages in Ubuntu

The testbed needs a Java **runtime**; FEL's Java components need the **JDK** (`javac`, `jar`) as well.

```bash
sudo apt-get update
sudo apt-get install -y openjdk-21-jdk libxml2-utils fontconfig
javac -version          # 17 or later
```

macOS: a JDK 17+ on PATH (`javac -version`); `xmllint` is built in.

## 2. BC Sans and the design-system skill

The build generates the BC Design System theme with the `bc-gov-design-system` skill, and FSAL draws with
fonts installed **on the machine running FSAL** (on Windows that is Ubuntu, shown through WSLg).

1. Install the `bc-gov-design-system` skill for your agent inside Ubuntu (it must be at
   `~/.claude/skills/bc-gov-design-system` or `~/.agents/skills/bc-gov-design-system`, or set
   `BCDS_SKILL_DIR` in `.env`).
2. Install BC Sans for Java: `python3 <that skill>/scripts/install_bc_sans_desktop.py --install`, then
   `fc-cache -f` (Ubuntu). Without it the forms still run, in a substitute font.

## 3. Passwords in .env

```bash
python3 plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/scripts/create_env.py --generate
```

Fills `FEL_TEST_PASSWORD` (the five test accounts) and `FEL_BUILD_PASSWORD` (the compile account) only if
empty, never prints them, and refuses if `.env` is not git-ignored. Never put them on a command line or in
a commit.

## 4. Database

```bash
bash examples/fel/install.sh                 # as DB_USER: accounts, schema, data, VPD, audit; lists invalid objects (expect none)
python3 examples/fel/tests/db_tests.py       # roles, office isolation, business rules, locking, audit: all PASS
```

## 5. Forms, menu, library and Java components

```bash
bash examples/fel/forms/build_forms.sh
```

Six steps: theme, XML, schema check, binaries, compile as `FEL_BUILD` and publish to
`$OFW_ORACLE_HOME/forms_apps/fel`, then the Java components. Step 6 builds `fel_app_header.jar` and
`fel_process_bar.jar`, copies them to `$OFW_ORACLE_HOME/forms/java` (served at
`http://localhost:7001/forms/java/`) and adds them to a `[fel]` section in the AdminServer `formsweb.cfg`
(backup in `$OFW_WORK_DIR/backups`). Expect `5 compiled, 0 failed` and two `PASS ... serves the new jar` lines.

`FORMS_PATH` must include `forms_apps/fel` (setting-up-oracle-testbed, forms path reference).

## 6. Run it

```bash
DB_USER=fel_clerk_a DB_PASSWORD="$FEL_TEST_PASSWORD" \
  python3 plugins/oracle-forms/.apm/skills/compiling-and-running-oracle-forms/scripts/launch_fsal.py \
  fel_search.fmx --config fel --width 1400 --height 900
```

- **`--config fel` is required**: without it the header and process bar cannot load.
- Windows: the FSAL window opens on the Windows desktop through **WSLg** (nothing to install on Windows 11).
- Other accounts: `fel_clerk_b`, `fel_sup_a` (supervisor), `fel_review_a` (read only), `fel_clerk_c`
  (another office); see the FEL README, "Test accounts".
- Open a request from the list to see the process bar. Compare with `screenshots/`.

## 7. Test it

| Test | Windows (WSL2) | macOS |
|---|---|---|
| Database tests (`tests/db_tests.py`) | Runs (Python + Podman) | Verified |
| UI scenarios and host Robot (`run_scenario.py`, `fel_host.robot`) | **Not available**: the host driver uses macOS Accessibility (`osascript`) | Verified (rerun pending after the 2026-12-03 layout change) |
| Headless container runner (Robot + SikuliX on Xvfb) | The way to run UI tests on Windows; `linux/amd64` runs natively | Verified 3/3 before the layout change |

Container runner on Windows (not verified):

```bash
sudo apt-get install -y podman-compose          # if `podman compose` is not available
podman network create forms-test-net
podman network connect --alias oracle14c forms-test-net "${OFW_FORMS_CONTAINER:-forms-server-14c}"
podman network connect --alias oracle23ai forms-test-net "${OFW_DB_CONTAINER:-oracle23ai-lite}"
podman restart "${OFW_FORMS_CONTAINER:-forms-server-14c}"   # WebLogic listens only on networks present at start
mkdir -p "$OFW_WORK_DIR/test-results/container"
cd plugins/oracle-forms/.apm/skills/testing-oracle-forms-apps/assets/container-runner
FORMS_CONFIG=fel XVFB_SCREEN=1440x1024x24 podman compose -f compose.yml run --rm forms-ui-runner tests/suites
```

To watch a run on the Windows desktop instead of Xvfb, see the testing skill's container-runner reference,
"Live debugging on WSLg". Report: `build_test_report.py` (testing skill, reports reference).

## Checklist

| # | Done when |
|---|---|
| 1 | `javac -version` prints 17 or later |
| 2 | The design-system skill is found; BC Sans installed (optional) |
| 3 | `.env` has both FEL passwords (check with `grep -c '^FEL_.*_PASSWORD=.' .env` = 2; never print them) |
| 4 | `install.sh` shows no invalid objects; `db_tests.py` all PASS |
| 5 | `build_forms.sh`: 5 compiled, 0 failed; both jars served |
| 6 | FSAL shows the white header and, on a request, the process bar |
| 7 | Container suites pass (Windows) or scenarios pass (macOS) |

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `bc-gov-design-system skill not found` in step 5 | Skill not installed inside Ubuntu | Install it there, or set `BCDS_SKILL_DIR` |
| `need a JDK 17+` from `build_component.py` | Only the runtime is installed | `sudo apt-get install openjdk-21-jdk` |
| Blank area where the header or bar should be, or a class-not-found message | FSAL started without `--config fel`, or the jars were not deployed | Rerun step 5; launch with `--config fel` |
| Old look after rebuilding | FSAL caches jars | Close FSAL and start it again; if needed delete `/tmp/frmsal/localhost` (Ubuntu) or `$TMPDIR/frmsal/localhost` (macOS) |
| Text in a plain font | BC Sans not installed where FSAL runs | Step 2, then restart FSAL |
| Very slow builds or a Forms server that takes 15+ minutes to start | Oracle Home on `/mnt/c` | Move it to Ubuntu's disk (oracle-home-location reference) |
| Runner cannot reach `oracle14c` | Forms container not on `forms-test-net`, or not restarted after connecting | Step 7 network commands, then restart Forms |
| `compile_from_manifest` logon errors | `FEL_BUILD_PASSWORD` missing or the database reinstalled without it | Step 3, then step 4 |
