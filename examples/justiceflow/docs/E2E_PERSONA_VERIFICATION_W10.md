# End-to-end verification after Wave 10 (2026-12-21)

Bounded check requested by the owner. No full regression, no application change. Owner acceptance **not** claimed; desktop visual acceptance not attempted.

## What ran
| Layer | Run | Result |
|---|---|---|
| API journey | `tests/wave7_slice.py` (police to Crown to court, separate named accounts, JF_VERIFY reads) | **9/9 stages pass**, 8/8 boundary denials. Committed demo rows `DEMO-SLICE-885238` (documented behaviour of that script) |
| Headless Forms (Robot, trace-asserting) | `test_wave6_interactive.py --only bar_police,bar_inbox,bar_files,calendar_view_only` | **4/4 pass**; every drawn bar equals the API answer (`mismatches=[]`: 5, 5 and 6 draws) |
| Persona simulation, **API only** | police (31 calls), Crown intake (about 19), court registry (20); whitelisted `tests/persona_cli.py` (Crown and court ops added today, read-only) | findings below |

Not covered: no LLM drove the real Forms client; no Crown bar interaction run exists; the full 20-minute UI regression and the db suite were not run; validator checks were not re-run.

## Persona findings, adjudicated
Adjudication: by reading `sql/22_process_bar_api.sql` and the known-issue record. Hearing data for the court case was not queried.

| # | Persona | Finding | Verdict | Action |
|---|---|---|---|---|
| E1 | court | Files 10035 and 10031 (one hearing, 0 completed) show **Scheduling and Hearings both `current`**; files with 2+ hearings show Scheduling `done` | **Confirmed by code**: `s4` is `current` whenever any hearing exists (`n_h > 0`, includes REQUESTED), while `s3` stays `current` until one is scheduled. A requested-but-unscheduled hearing should leave Hearings `todo` | New defect, low. **FIXED 2026-12-21** test-first in `sql/22`: `s4` is `todo` until a hearing is scheduled (`n_sched = 0`); regression `e1_*` in `wave7b_persona_regression_tests.py` |
| E2 | Crown | Case 3: Supervisory Review `done` although no review milestone is listed | **Inference, documented in the SQL**: `FINALIZED` assessment or a released row counts as the review milestone. It conflicts with the "recorded milestones, not inference" principle | **RESOLVED 2026-12-21** (owner asked for the fix): a FINALIZED assessment alone is not a review record, so Supervisory Review shows `unknown` unless a review id or a release row past DRAFT exists; regression `e2_*`. The underlying gap (milestone rarely recorded, ISS-051) stays open |
| E3 | police | Older demo rows (inv 2, 4) show `unknown` for passed stages | Known: baseline fixtures have few workflow events (state map) | none |
| E4 | police | Investigation stage always `done`; investigation status unchanged while report ACKNOWLEDGED | ISS-058 (open owner question) | none |
| E5 | police | Titles "state routed / returned / certified" on ACKNOWLEDGED rows | Seeded showcase titles, not a status leak found | none; demo data |
| E6 | Crown | RECEIVED and TRIAGE bars identical (Intake current) | By design: both are Intake current; the detail line differs | usability note |
| E7 | Crown | Bars readable for cases not on the intake list | Likely false positive: the intake list is only the triage queue; scope is enforced by the DB (denials uniform `ORA-20100`). Not tested with a forbidden-but-existing id | none |
| E8 | court | Hearings never advance to Disposition/Closure in visible files | Data: all visible files REGISTERED except file 1 (ACTIVE) | none |
| E9 | all | Persona CLI crashes with a traceback on a non-numeric id; police agent used 31 of 30 calls | Test-harness only. The CLI has no call budget or input validation (the new `persona_runner_template.py` does) | harness hardening, backlog |
| E10 | all | No unauthorized Crown/court/police vocabulary found in another context's view; denial wording identical for unknown ids | Positive | none |

## Reading the result
- Both the API journey and the bar interaction tests still pass after Wave 10; the Wave 10 skill changes touched no application code.
- The personas found **one new low-severity defect (E1)** and **one inference to decide (E2)**. They found no leak across bounded contexts.
- The Crown bar was verified through the API only. A Crown interaction run is still missing at the UI layer.

## Cross-context consistency check (added)
`tests/relay_consistency_check.py JF-632BC7017931` (read-only; the correlation id of `DEMO-SLICE-885238`): the case was read through the police, Crown and court accounts with `get_process_bar_by_corr`, and compared with expectations taken from the slice plan, not from `sql/22`.
- police: Investigation, RCC Draft, Unit Review, Submitted `done`; Acknowledged `success`. PASS
- Crown: Intake, Assessment, Supervisory Review, Release `done`; Prosecution `todo`. PASS
- court: Referral, Registration, Scheduling `done`; Hearings `current`; Disposition, Closure `todo`. PASS
- no foreign stage vocabulary in any context; police asking for the court view of the same case gets the uniform `ORA-20100` denial. PASS

This is a **cross-context consistency check on one scripted case**, not a generative relay simulation: no persona agent carried the case between roles. The reusable pattern and its limits are in `testing-oracle-forms-apps/references/multi-role-relay-simulation.md`.

