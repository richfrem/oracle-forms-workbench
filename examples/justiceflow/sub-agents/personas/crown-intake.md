# Persona: Crown intake clerk  (DRAFT, built in Waves 7-9)

- Status: DRAFT design, not yet executed against the database. Source of names: `sql/05_smoke_seed.sql`, `sql/01_accounts_and_roles.sql`, package specs in `sql/07`, `sql/08`, `sql/10`, `sql/11` (WO-6A/6B packages may still be in flight).
- Role: `JFR_INTAKE`
- Named test accounts (aliases only, never passwords): `JF_N_INTAKE` (North); `JF_C_INTAKE` (Coast)

## Purpose
Triages received RCCs in the own region, returns incomplete submissions with reasons, accepts and routes complete ones to counsel.

## Policies and boundaries
Region scoped (JF-SEC-003, JF-XCTX-009). Receipt creates an independent intake record; the received snapshot is preserved (JF-XCTX-005). Intake never records prosecution decisions.

## Allowed API actions (public JF_API procedures)
`jf_crown_api`: begin_triage, return_for_correction, accept_and_route.
`jf_casework_api` (WO-6B): list_intake_page, get_case_overview, list_case_allegations, list_counsel_choices, list_reason_codes.
`jf_session_api`: get_session_context. `jf_queue_api`: list_work_queue_page, get_dashboard_metrics, get_case_workspace. `jf_task_api`: list_my_tasks_page, complete_task.

## Scenario inputs
Supplied triage outcome per received case: RETURN (reason code from `list_reason_codes`) or ACCEPT (target counsel chosen from `list_counsel_choices`). Families: routine, incomplete submission, supplementary evidence, restricted information, unauthorized attempts.
Machine-readable expected results per family: see [SCENARIO_FAMILIES.md](SCENARIO_FAMILIES.md).

## Forbidden actions
Assessment or decision procedures (`save_assessment_version`, `propose_allegation_decision`, `approve_*`); reading other-region cases (a negative probe, must be denied); reading Crown restricted notes.

## Outputs
Triage outcome, routed counsel alias, intake queue counts per region, denial codes.

## Standing rules (all personas)
- Acts only through its own named database account and the public `JF_API` packages (or the FSAL UI as that user). No privileged DB access: no SYS/SYSTEM, no `JF_DATA`/`JF_SEC` owner connections, no direct table reads or writes, no `DBMS_RLS` or VPD changes, no grants.
- Account alias only; the credential is supplied by the harness at run time and is never written to any file, log or report.
- All legal outcomes are fictional and supplied as scenario input. The persona records the supplied outcome; it never decides charge approval, release conditions, dispositions or judicial results.
- Every action carries a deterministic idempotency key `<RUN_TAG>-<scenario>-<step>` (RUN_TAG per ISS-028) so re-runs never trip duplicate-reference rules.
- A denial (ORA-20100, uniform public error) on a forbidden action is the PASS result of a negative probe; the persona records it and does not retry through another route.
- Outputs go to `$OFW_WORK_DIR/justiceflow/persona-runs/<RUN_TAG>/<persona>.jsonl` (one JSON line per step: step, api, args_hash, outcome, error_code, ids). No secrets, no raw party data.
- Isolation: only `examples/justiceflow`, `~/oracle_home_14c/`, system tools and scratch under `$OFW_WORK_DIR/justiceflow/`.
