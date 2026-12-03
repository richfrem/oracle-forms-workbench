# FEL: field equipment loans (example Oracle Forms 14c app)

A small, complete Forms 14c application built with the oracle-forms skills, to show and test the whole path: database design and security, Forms modules generated as XML, a BC design system theme, compiling, and end-to-end tests. Clerks request field equipment for up to 14 days; a supervisor of the same office approves or rejects; a reviewer can only read. All names, offices and people are fictional.

## Contents

- [What is here](#what-is-here)
- [Why examples/ and not samples/](#why-examples-and-not-samples)
- [Setup](#setup)
- [Test accounts](#test-accounts)
- [Run it](#run-it)
- [Test it](#test-it)
- [Reset](#reset)

## What is here

| Path | What |
|---|---|
| `sql/00_uninstall.sql` … `08_audit.sql` | Owner schema `FEL_OWNER` (no login), roles, test accounts, tables, views, `FEL_API` package (every change goes through it), grants, seed requests, VPD office isolation, unified audit |
| `data/*.csv` | Offices, user access (who is clerk, supervisor, reviewer, in which office), equipment |
| `install.sh` | (Re)installs the database part as `DB_USER`, loading the CSV files |
| `forms/generate_fel_forms.py` | Writes `FEL_SEARCH`, `FEL_REQUEST` and the `FEL_MENU` menu as Forms XML |
| `forms/fel_common.pld` | Shared library: start-up, role-based buttons and menus, status line, stretch to window, test-mode trace |
| `forms/build_forms.sh` | Theme → XML → schema check → binaries → compile as `FEL_BUILD` → publish to `forms_apps/fel` |
| `tests/db_tests.py` | Database tests per account: roles, VPD, business rules, locking, audit |
| `tests/ui_scenarios/*.json` | UI scenarios run against the live forms (testing-oracle-forms-apps skill) |

## Why examples/ and not samples/

`samples/` is a flat folder of fixtures the Rust workbench reads directly (the server scans it for forms and reports, and the conformance tests use it). FEL is a whole application with SQL, data, a generator, a library, a build script and tests, and its Forms XML is **generated** into the work folder at build time, not committed. Copying generated XML into `samples/` would put the app's forms in front of the workbench's fixture scans and go stale on each change.

## Setup

Needs the testbed running (`setting-up-oracle-testbed`: `python3 start_testbed.py --status`) and the `bc-gov-design-system` skill installed (it generates the theme).

1. **Passwords in `.env`** (git-ignored; see `example.env`): `FEL_TEST_PASSWORD` for the five test accounts and `FEL_BUILD_PASSWORD` for the compile account. Let the setup generate them: `python3 plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/scripts/create_env.py --generate` fills them only if empty, never shows them, and refuses when `.env` is not git-ignored. They are fictional local test accounts; never put them on a command line or in a commit (secret scanners flag them).
2. **Database**: `bash examples/fel/install.sh`. As `DB_USER` it drops and recreates the FEL accounts, schema, data, VPD and audit, then lists invalid objects (expect none).
3. **Forms**: `bash examples/fel/forms/build_forms.sh`. Output goes to `$OFW_WORK_DIR/fel/` and the compiled `.fmx/.mmx/.plx` to `<OFW_ORACLE_HOME>/forms_apps/fel`. `FORMS_PATH` must include `forms_apps/fel` (`setting-up-oracle-testbed`, forms path reference).
4. **Check**: `python3 examples/fel/tests/db_tests.py` (all PASS).

## Test accounts

All use `FEL_TEST_PASSWORD`.

| Account | Role | Office | Can |
|---|---|---|---|
| `FEL_CLERK_A`, `FEL_CLERK_B` | Clerk | 10 Alder | Create, change and submit their own drafts |
| `FEL_SUP_A` | Supervisor | 10 Alder | Approve or reject submitted requests of office 10, not their own |
| `FEL_REVIEW_A` | Reviewer | 10 Alder | Read only |
| `FEL_CLERK_C` | Clerk | 20 Cedar | Sees only office 20 (VPD) |
| `FEL_BUILD` | Compile only | — | Compile the forms (`build_forms.sh`) |

Menu and button visibility in the forms is presentation only; the database enforces every rule.

## Run it

```bash
set -a; source .env; set +a
DB_USER=fel_clerk_a DB_PASSWORD="$FEL_TEST_PASSWORD" \
  python3 plugins/oracle-forms/.apm/skills/compiling-and-running-oracle-forms/scripts/launch_fsal.py fel_search.fmx --width 1400 --height 900
```

Add `--param otherparams=UI_TRACE=Y` to write the test trace to `$OFW_WORK_DIR/fel/ui-trace.log`.

## Test it

With the testing-oracle-forms-apps skill (it takes over the screen while it runs):

```bash
R=plugins/oracle-forms/.apm/skills/testing-oracle-forms-apps/scripts/run_scenario.py
for f in examples/fel/tests/ui_scenarios/*.json; do python3 $R "$f" || break; done
```

Robot Framework suites, on the Mac or headless in a container, are described in that skill (`references/container-runner.md`).

## Reset

Tests leave requests behind (the scenarios approve one each run). `bash examples/fel/install.sh` resets everything.
