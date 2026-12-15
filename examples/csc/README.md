# CSC example app: Civic Service Cases

A fictional internal service-case app (case to resolution) built to show **workflow navigation instead of
tabs**: the six chevrons of a Java process bar are the navigation, and each shows only its stage's section.
It re-exercises every oracle-forms skill. Design and decisions: [plan 20](../../docs/plans/done/20-CSC-WORKFLOW-NAVIGATION-EXAMPLE-APP.md).
All people, offices and cases are fictional.

**Status (2026-12-03, macOS): variant 1 built.** Database, rules catalogue and reports, Java beans, forms,
menu and library are built and tested at the database level; the case screen was driven by hand in FSAL.
Not yet done: the 8-tab comparison screen, UI tests, Windows run.

## The process

Capture › Triage › Assigned › Resolve › Review › Closed (`DRAFT`, `TRIAGE`, `ASSIGNED`, `IN_PROGRESS`,
`REVIEW`, `CLOSED`; Review can return the case to Resolve).

| Role | Does | Test accounts (office) |
|---|---|---|
| Intake | Creates, edits and submits own drafts | `csc_intake_a`, `csc_intake_b` (Alder), `csc_intake_c` (Cedar) |
| Coordinator | Classifies, assigns, reassigns before work starts | `csc_coord_a` |
| Officer | Starts work, records and submits the resolution | `csc_officer_a`, `csc_officer_b`, `csc_officer_c` (Cedar) |
| Supervisor | Closes or returns, never their own resolution | `csc_sup_a`; `csc_dual_a` is officer and supervisor |
| Reviewer | Reads | `csc_review_a` |

Passwords: `CSC_TEST_PASSWORD` and `CSC_BUILD_PASSWORD` in the git-ignored `.env`
(`create_env.py --generate`). `csc_build` only compiles.

## How the screen works (variant 1)

- **The chevrons are the navigation.** A click shows that stage's section (a stacked canvas); later stages
  cannot be opened; a click never changes the status. A gold underline marks the section shown.
- **The status and role choose the default section**, editable only when it is the user's step
  (`CSC_API.ACTIONS`); a "Next step" line says whose turn it is.
- **Notes and history** sit in a side panel next to every section.
- **Go to** menu: the same navigation from the keyboard.
- **Rules made visible:** every refusal names its rule, e.g. `CSC-BR-008: High priority needs an explanation`.

## Business rules and tests

24 rules (`CSC-BR-001` to `024`) in [rules/csc-rules.json](rules/csc-rules.json): statement, database
enforcement and error, screen support. Each is enforced only in the database (`CSC_API`, constraints, grants,
VPD) and tagged in the tests. Reports (testing-oracle-forms-apps skill, business-rules reference):

```bash
python3 examples/csc/tests/db_tests.py --json "$OFW_WORK_DIR/test-results/csc-db.json"   # 35/35, all rules covered
M=plugins/oracle-forms/.apm/skills/testing-oracle-forms-apps/scripts
python3 $M/manage_rules.py report examples/csc/rules/csc-rules.json --results "$OFW_WORK_DIR/test-results/csc-db.json" \
  --out "$OFW_WORK_DIR/test-report/csc-rules.html"
python3 $M/build_test_report.py --results "$OFW_WORK_DIR/test-results/csc-db.json" --out "$OFW_WORK_DIR/test-report/csc-tests.html"
```

The owner signs the rules off (`manage_rules.py signoff`) before any build or change.

## Reports

A first **Case register** report exists: [reports/](reports/). It shows only the signed-in account's office.

```bash
./examples/csc/reports/run_report.sh csc_officer_a REVIEW   # build, compile, render a PDF
```

In a browser, with `rwservlet` set up (testbed skill, `reports-server-setup.md`), sign in as any CSC user:
`http://localhost:7001/reports/rwservlet?csclogin&report=csc_case_list.rep&destype=cache&desformat=pdf&P_STATUS=ALL`

Not built yet: role-restricted reports and a Reports menu in the forms. Rules CSC-BR-025 to 027 are **drafts awaiting
the owner's sign-off**, so the catalogue's sign-off shows as changed until then
([plan 25](../../docs/plans/backlog/25-CSC-REPORTS.md)).

## Files

| Path | What |
|---|---|
| `sql/00-08` | Uninstall (ends open CSC sessions first), accounts, tables, `CSC_ACCESS`/`CSC_SEC`/`CSC_API`, views, grants, seed, VPD, audit |
| `data/` | Offices, user access (one row per role), categories (CSV) |
| `install.sh` | (Re)install as `DB_USER` |
| `rules/csc-rules.json` | Business rules catalogue |
| `tests/db_tests.py` | 35 database tests tagged with rule IDs |
| `forms/` | `generate_csc_forms.py` (CSC_SEARCH, CSC_CASE, CSC_MENU), `csc_common.pld`, `build_forms.sh` |
| `components/` | `csc.components.AppHeader`, `csc.components.ProcessBar` (factory kinds `page-header`, `process-bar` with `SELECTED`) |
| `screenshots/` | The look |

## Run it

Setup: [SETUP.md](SETUP.md). Then:

```bash
DB_USER=csc_officer_a DB_PASSWORD="$CSC_TEST_PASSWORD" \
  python3 plugins/oracle-forms/.apm/skills/compiling-and-running-oracle-forms/scripts/launch_fsal.py \
  csc_search.fmx --config csc --width 1400 --height 900
```

Open a case straight away: `csc_case.fmx --param "otherparams=CASE_ID=1004"`.

**macOS:** run the command above in a normal terminal. **Windows:** the same command runs inside Ubuntu WSL (WSLg draws the window), or from PowerShell with one line that wraps it; see [Launch from PowerShell](../../plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/references/windows-wsl-fast-path.md#launch-from-powershell-or-a-mac-terminal). With `--interactive` instead of the `DB_USER` variables, FSAL shows its logon dialog: user from the test-accounts section of `.env`, password `CSC_TEST_PASSWORD`, database `FREEPDB1`.

## Screenshots

Running in FSAL on Windows (WSL2 Podman), signed in as Ari Intake (Alder office) unless noted.

[Case list filter behaviour and design decisions](filter/README.md)

![Case list with the Show, Status and Title filters](screenshots/01-case-list.png)

![Triage stage, read only: the intake user cannot set category, priority or assign](screenshots/02-triage-read-only-wrong-role.png)

![Resolve stage, read only: the wrong role sees the work but cannot save or submit](screenshots/03-resolve-read-only-wrong-role.png)

![Review stage: Close case and Return to officer stay disabled, and typing in a protected field shows FRM-40200 (CSC-BR-017, CSC-BR-015)](screenshots/04-review-close-refused-same-person.png)

Design previews of the beans:

![Process bar states, with the gold underline on the section shown](screenshots/07-process-bar-states-preview.png)

![Header bean](screenshots/08-app-header-preview.png)

## User acceptance

How to run UAT: [UAT.md](UAT.md); the checklist, generated from the rules' acceptance criteria: [UAT-CHECKLIST.md](UAT-CHECKLIST.md); how to sign off the rules and UAT and how to reply: the testing skill's `owner-signoff-and-uat-guide.md` reference.
