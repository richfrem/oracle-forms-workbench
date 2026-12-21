# Wave 7B Phase C: LLM persona simulations

Method: `testing-oracle-forms-apps` hybrid methodology, Phase C (generative persona simulation), Phase E (adjudication) and Phase F (regression conversion).

## What ran
| Persona | Account (alias) | Mode | Scenario | Commands used |
|---|---|---|---|---|
| Court scheduler (North) | JF_N_SCHED_A | **API-driven** | book 6 unscheduled hearings on 12-23/12-24, move one later with a reason, cancel one, summarise the calendar | 23 logged (budget 40) |
| Police officer (North) | JF_N_POL_A | **API-driven** | for 6 investigations in different states explain where each stands with Crown; compare list, overview and process bar | 26 logged (budget 30) |

- Both were Claude Sonnet subagents. They chose their own commands; no script was given.
- They acted only through `tests/persona_cli.py`: a whitelist of authorised API calls, credential read inside the process (never shown to the agent), every call logged (`docs/persona-sim-w7b/*-actions.jsonl`).
- **Not UI-driven.** These runs say nothing about the screen. The Forms UI was exercised by the deterministic headless tests (`calendar_cycle`, `bar_*`), not by an LLM. An LLM driving the real Forms client by pixels was not attempted.
- Limitation: the agents had Bash, so "do not read .env" was an instruction, not a technical barrier. They reported no such access.
- Cost: about 62k tokens and under one minute of agent time each.

## Findings and adjudication (Phase E)
Adjudicated by the orchestrator by independent reproduction through a different code path (direct API tests, JF_VERIFY views, source and rule reading), not by a third agent.

| # | Source | Finding | Classification | Action |
|---|---|---|---|---|
| PSIM-1 | police | Bar showed the stage of the report's current status (SUBMITTED, ACKNOWLEDGED) as `unknown`; for 150+ investigations the bar picked a SUPERSEDED report instead of the current one, so list status and bar disagreed | **Confirmed defect** (reproduced for ACKNOWLEDGED rows 18, 19, 20 and investigation 2) | test `psim1_*` written and seen failing, then `sql/22` fixed (current report = latest non-superseded; current-status stage is recorded by the report row) |
| PSIM-2 | scheduler | `list_open_slots` offered nothing for room 2, yet `reserve_slot` booked there (and at any time outside availability) | **Confirmed defect** against signed JF-SCH-002 "availability enforced" (reproduced on 2027-06-30 with a rolled-back probe) | test `psim2_*` written and seen failing, then `reserve_slot` requires an OPEN window (ORA-20129). Side effect: `concurrency_tests` raced in room 2 outside any window; it now races inside the sql/21 business-hours windows |
| 3 | scheduler | Slots offered around the clock on 12-22..12-24 | Existing known demo data (ISS-046): sql/21 windows start 2026-12-29; earlier days carry the original 24h seed window. The persona's date choice exposed it. Not a code defect | none; noted |
| 4 | scheduler | Hearing 10231 SCHEDULED but listed as unscheduled | Existing known (ISS-036, hearing status not reverted on cancel). Created by my own earlier cancel test | none; still open |
| 5 | both | Investigation status not in step with report status (e.g. OPEN while report ACKNOWLEDGED, REPORT_PREPARATION while SUBMITTED) | Unresolved: possible missing requirement (no rule says report events move the investigation) | owner question, ISS-056 |
| 6 | scheduler | TRIAL booked before the same file's ARRAIGN | Missing requirement candidate: no signed rule orders hearing types | owner question, ISS-057 |
| 7 | scheduler | Move returns a new booking id | Intended (JF-SCH-003 history) | none |
| 8 | scheduler/police | Docket mixes completed and adjourned; no filter/sort on 192 investigations; "RCC" unexplained; RETURNED shows as `waiting` on RCC Draft; a returned-then-redrafted report looks like a plain draft | Usability | `docs/UX_WAVE_BACKLOG.md` |
| 9 | police | Submitted time looks future-dated; submitted report with 0 allegations | False positive / demo data (clock is the test machine's; seed row) | none |
| 10 | scheduler | `book` text uses two time columns (`start=` UTC and `local=`) | Not a product defect (artifact of the CLI output). The real form shows local time only | none |

Defects found and converted: 2 (both low-to-medium severity). Confirmed false positives: 2. No defects were invented; the agents themselves marked their confidence.

## Regression tests
`tests/wave7b_persona_regression_tests.py` (4 checks, in `orchestrate.sh db`). `concurrency_tests.py` adjusted for PSIM-2. Full `orchestrate.sh db`: 14/14 steps.
