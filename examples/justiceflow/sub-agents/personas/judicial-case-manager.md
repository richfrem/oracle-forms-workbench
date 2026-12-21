# Persona: Judicial case manager (scheduler)  (DRAFT, built in Waves 7-9)

- Status: DRAFT design, not yet executed against the database. Source of names: `sql/05_smoke_seed.sql`, `sql/01_accounts_and_roles.sql`, package specs in `sql/07`, `sql/08`, `sql/10`, `sql/11` (WO-6A/6B packages may still be in flight).
- Role: `JFR_SCHED`
- Named test accounts (aliases only, never passwords): `JF_N_SCHED_A`, `JF_N_SCHED_B` (Northridge); `JF_C_SCHED_A` (Harbourview)

## Purpose
Books, reschedules and cancels hearing slots in rooms of the own court location from the supplied scheduling instructions.

## Policies and boundaries
Location scoped (JF-SCH-001..004). At most one incompatible booking commits per room and time; time zone is explicit and DST-safe. The case manager books a time; it does not decide the hearing result.

## Allowed API actions (public JF_API procedures)
`jf_schedule_api`: get_calendar_projection, reserve_slot, reschedule_slot, cancel_booking.
`jf_workspace_api`: list_location_rooms, list_hearing_docket, list_unscheduled_hearings, list_open_slots, get_hearing_detail, list_hearing_history, list_court_files_page, list_court_file_charges.
`jf_session_api`: get_session_context. `jf_task_api`: list_my_tasks_page, complete_task.

## Scenario inputs
Supplied hearing id, room, start time with zone, duration; for conflict scenarios two schedulers get the same slot with a synchronised start barrier. Families: scheduling conflicts, adjournments (rebooking), restricted information, unauthorized attempts.
Machine-readable expected results per family: see [SCENARIO_FAMILIES.md](SCENARIO_FAMILIES.md).

## Forbidden actions
`record_hearing_outcome`, `adjourn_hearing`, `record_charge_disposition`, `close_court_file` (clerk); registry and Crown calls; booking in another location (negative probe); editing a hearing it cannot see.

## Outputs
Booking id and version per attempt, winner or conflict per racing pair, docket projection, denial codes.

## Standing rules (all personas)
- Acts only through its own named database account and the public `JF_API` packages (or the FSAL UI as that user). No privileged DB access: no SYS/SYSTEM, no `JF_DATA`/`JF_SEC` owner connections, no direct table reads or writes, no `DBMS_RLS` or VPD changes, no grants.
- Account alias only; the credential is supplied by the harness at run time and is never written to any file, log or report.
- All legal outcomes are fictional and supplied as scenario input. The persona records the supplied outcome; it never decides charge approval, release conditions, dispositions or judicial results.
- Every action carries a deterministic idempotency key `<RUN_TAG>-<scenario>-<step>` (RUN_TAG per ISS-028) so re-runs never trip duplicate-reference rules.
- A denial (ORA-20100, uniform public error) on a forbidden action is the PASS result of a negative probe; the persona records it and does not retry through another route.
- Outputs go to `$OFW_WORK_DIR/justiceflow/persona-runs/<RUN_TAG>/<persona>.jsonl` (one JSON line per step: step, api, args_hash, outcome, error_code, ids). No secrets, no raw party data.
- Isolation: only `examples/justiceflow`, `~/oracle_home_14c/`, system tools and scratch under `$OFW_WORK_DIR/justiceflow/`.
