# JusticeFlow (example app)

A fictional justice-administration application on Oracle Forms 14c: police investigations and Reports to Crown Counsel, Crown intake and charge assessment, court registry, scheduling, hearings, documents, records, audit and reports. Three independent contexts (police, Crown, court) exchange only through a trusted handoff. All people, places and facts are fictional.

Status: Waves 1-7A built and tested by scripts; **nothing is owner-accepted**. Read `docs/wave-summaries/` and `checkpoints/` for the current state and `docs/wave-summaries/HANDOFF-wave-7B.md` before changing anything.

## Start and launch

Prerequisites: the two containers are up (`oracle23ai-lite`, `oracle-forms-14c`); the git-ignored repo-root `.env` has `OFW_WORK_DIR`, `JFLOW_TEST_PASSWORD`, `JFLOW_BUILD_PASSWORD`, `JFLOW_VERIFY_PASSWORD` (never print or commit it); forms compiled and deployed (`bash examples/justiceflow/scripts/orchestrate.sh build`); the Java components deployed (`docs/JAVA_COMPONENTS.md`). Do not restart containers or run `install.sh` or `00_uninstall.sql` against the live database.

Launch one form as one user (tell yourself first: FSAL takes over the screen; run one window at a time):

```bash
python3 plugins/oracle-forms/.apm/skills/compiling-and-running-oracle-forms/scripts/launch_fsal.py jf_home.fmx --config justiceflow --interactive --width 1280 --height 800
```

`--interactive` shows the Forms logon dialog: type the database account name from the table below and the test password (the value of `JFLOW_TEST_PASSWORD` in `.env`; the same for every test account). Other start forms: `jf_police_report.fmx`, `jf_queue.fmx`, `jf_assessment.fmx`, `jf_intake.fmx`, `jf_case.fmx`, `jf_review.fmx`, `jf_registry.fmx`, `jf_calendar.fmx`, `jf_hearing.fmx`, `jf_documents.fmx`, `jf_records.fmx`, `jf_access_admin.fmx`, `jf_audit.fmx`, `jf_reports.fmx` (see `forms/`). The side navigation inside the app shows only what the account may open. Sign out with the app's Sign out action so the session is audited and cleared before the next user logs in.

## Test accounts

Each account is one person in one role; what they can see is limited by row-level security. Pick the account for the job you want to try (for example the whole journey: `JF_N_POL_A` -> `JF_N_POL_SUP` -> `JF_N_INTAKE` -> `JF_N_CROWN_A` -> `JF_N_CROWN_SUP` -> `JF_N_REGISTRY` -> `JF_N_SCHED_A` -> `JF_N_COURT_CLERK`).

| Account | Role | Region | Unit | Court | Purpose |
|---|---|---|---|---|---|
| `JF_N_POL_A` | POLICE | NORTH | N_POL_DET_A | - | North detachment A police officer; owns JF-DEMO-001 draft |
| `JF_N_POL_B` | POLICE | NORTH | N_POL_DET_B | - | Isolated same-region police officer in separate unit N_POL_DET_B |
| `JF_N_POL_SUP` | POLICE_SUP | NORTH | N_POL_DET_A | - | North detachment A police supervisor; certifies RCC submissions |
| `JF_C_POL_A` | POLICE | COAST | C_POL_DET_A | - | Coast detachment police officer; cross-region negative fixture |
| `JF_N_INTAKE` | INTAKE | NORTH | N_CROWN_OFFICE | - | North regional Crown intake clerk |
| `JF_C_INTAKE` | INTAKE | COAST | C_CROWN_OFFICE | - | Coast regional Crown intake clerk |
| `JF_N_CROWN_A` | COUNSEL | NORTH | N_CROWN_OFFICE | - | North Crown counsel assigned to JF-DEMO-001; cannot self-approve review-required decisions |
| `JF_N_CROWN_B` | COUNSEL | NORTH | N_CROWN_OFFICE | - | Same-region North Crown counsel NOT assigned to JF-DEMO-001 |
| `JF_C_CROWN_A` | COUNSEL | COAST | C_CROWN_OFFICE | - | Coast regional Crown counsel; cross-region isolation negative fixture |
| `JF_N_CROWN_SUP` | CROWN_SUP | NORTH | N_CROWN_SUP_UNIT | - | North regional Crown supervisor for P2 assignment/oversight and workflow-routed P3 review approvals; NO blanket regional P3/P4 access; cross-region or sealed P4 access requires explicit time-limited JF_CASE_ACCESS_GRANT |
| `JF_N_SEALED_COUNSEL` | COUNSEL | NORTH | N_CROWN_OFFICE | - | Crown counsel holding explicit time-limited sealed grant on JF-DEMO-005 |
| `JF_N_REGISTRY` | REGISTRY | NORTH | N_REGISTRY_UNIT | Northridge Provincial Court | Northridge Provincial Court registry clerk |
| `JF_C_REGISTRY` | REGISTRY | COAST | C_REGISTRY_UNIT | Harbourview Provincial Court | Harbourview Provincial Court registry clerk |
| `JF_N_SCHED_A` | SCHED | NORTH | N_COURT_ADMIN | Northridge Provincial Court | Northridge court scheduler A; paired with N_SCHED_B for concurrency races |
| `JF_N_SCHED_B` | SCHED | NORTH | N_COURT_ADMIN | Northridge Provincial Court | Northridge court scheduler B; paired with N_SCHED_A for concurrency races |
| `JF_C_SCHED_A` | SCHED | COAST | C_COURT_ADMIN | Harbourview Provincial Court | Harbourview court scheduler; cross-location negative fixture |
| `JF_N_COURT_CLERK` | COURT_CLERK | NORTH | N_COURT_ADMIN | Northridge Provincial Court | Northridge court clerk recording source-backed outcomes |
| `JF_N_RECORDS` | RECORDS | NORTH | N_RECORDS_UNIT | - | North records officer; requests hold releases and retention dry-run reviews |
| `JF_N_RECORDS_SUP` | RECORDS_APPROVER | NORTH | N_RECORDS_UNIT | - | Independent second-person records hold release approver |
| `JF_N_AUDITOR` | AUDIT | NORTH | N_AUDIT_OFFICE | - | North scoped read-only audit metadata reviewer; no case content or DML |
| `JF_N_ACCESS_ADMIN_A` | ACCESS_ADMIN | NORTH | N_ACCESS_ADMIN_UNIT | - | Membership administrator A; cannot self-grant or read case content |
| `JF_N_ACCESS_ADMIN_B` | ACCESS_ADMIN | NORTH | N_ACCESS_ADMIN_UNIT | - | Independent membership administrator B for dual-control approval |

Not for people or the app: `JF_VERIFY` (read-only test verification), `JF_BUILD`, `JF_DEPLOY`, the administrator account. Never give those to a persona or a screen user.

## Demonstration data

Curated baseline cases (`JF-DEMO-*`) plus the Wave 7 dataset (references `DEMO-SLICE-*`, `DEMO7-*`), generated through the APIs by `tests/wave7_demo_data.py` and checked by `tests/wave7_verifier.py`. Committed records cannot be deleted; they are identified by reference prefix. Known: the demo data changes absolute counts and first-page contents that some Wave 6 baseline suites assumed (ISS-044).

## Tests

`bash scripts/orchestrate.sh build|db|ui|all` (logs under `$OFW_WORK_DIR/justiceflow/runs/`); `python3 tests/wave7_slice.py` (API vertical slice); `python3 tests/wave7_verifier.py`. Rules: `rules/justiceflow-rules.json` (signed, frozen).
