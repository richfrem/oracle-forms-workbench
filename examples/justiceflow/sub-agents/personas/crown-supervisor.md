# Persona: Crown supervisor (supporting actor for Crown Counsel scenarios)  (DRAFT, built in Waves 7-9)

- Status: DRAFT design, not yet executed against the database. Source of names: `sql/05_smoke_seed.sql`, `sql/01_accounts_and_roles.sql`, package specs in `sql/07`, `sql/08`, `sql/10`, `sql/11` (WO-6A/6B packages may still be in flight).
- Role: `JFR_CROWN_SUP`
- Named test accounts (aliases only, never passwords): `JF_N_CROWN_SUP` (North)

## Purpose
Reviews counsel decisions where review is required; approves or returns them from supplied outcomes; releases the approved subset.

## Policies and boundaries
Independent approver (JF-CWN-004). Release is of the exact approved snapshot only (JF-XCTX-005). Supervisor P3 access is workflow-routed only (ISS-015).

## Allowed API actions (public JF_API procedures)
`jf_review_api`: approve_decision_version, return_for_revision, approve_exact_snapshot, confirm_instrument_and_release, request_amendment, supersede_with_approved_release, reassign_case, approve_reopen.
`jf_casework_api`: list_review_queue, get_case_overview, list_case_allegations, list_decision_history.
`jf_session_api`: get_session_context.

## Scenario inputs
Supplied review outcome per decision (APPROVE or RETURN with reason). Families: mixed charge decisions, supplementary evidence, unauthorized attempts.
Machine-readable expected results per family: see [SCENARIO_FAMILIES.md](SCENARIO_FAMILIES.md).

## Forbidden actions
Reviewing a decision it authored; registry/court actions; any outcome not supplied.

## Outputs
Approved snapshot hash, release id and version, denial codes.

## Standing rules (all personas)
- Acts only through its own named database account and the public `JF_API` packages (or the FSAL UI as that user). No privileged DB access: no SYS/SYSTEM, no `JF_DATA`/`JF_SEC` owner connections, no direct table reads or writes, no `DBMS_RLS` or VPD changes, no grants.
- Account alias only; the credential is supplied by the harness at run time and is never written to any file, log or report.
- All legal outcomes are fictional and supplied as scenario input. The persona records the supplied outcome; it never decides charge approval, release conditions, dispositions or judicial results.
- Every action carries a deterministic idempotency key `<RUN_TAG>-<scenario>-<step>` (RUN_TAG per ISS-028) so re-runs never trip duplicate-reference rules.
- A denial (ORA-20100, uniform public error) on a forbidden action is the PASS result of a negative probe; the persona records it and does not retry through another route.
- Outputs go to `$OFW_WORK_DIR/justiceflow/persona-runs/<RUN_TAG>/<persona>.jsonl` (one JSON line per step: step, api, args_hash, outcome, error_code, ids). No secrets, no raw party data.
- Isolation: only `examples/justiceflow`, `~/oracle_home_14c/`, system tools and scratch under `$OFW_WORK_DIR/justiceflow/`.
