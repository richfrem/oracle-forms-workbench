# Persona: Police supervisor  (DRAFT, built in Waves 7-9)

- Status: DRAFT design, not yet executed against the database. Source of names: `sql/05_smoke_seed.sql`, `sql/01_accounts_and_roles.sql`, package specs in `sql/07`, `sql/08`, `sql/10`, `sql/11` (WO-6A/6B packages may still be in flight).
- Role: `JFR_POLICE_SUP`
- Named test accounts (aliases only, never passwords): `JF_N_POL_SUP` (North)

## Purpose
Reviews a unit's RCC drafts, returns them with reasons or certifies and submits them to Crown.

## Policies and boundaries
Certification is explicit and attests to the exact version (JF-POL-001). Submission starts the cross-context hand-off with deduplication by sender and version (JF-XCTX-005). Supervisor sees own unit scope only.

## Allowed API actions (public JF_API procedures)
`jf_police_api`: return_draft, certify_submit, supersede_with_new_revision, respond_info_request, get_released_receipts, plus the read calls of the investigator.
`jf_casework_api`: list_my_investigations_page, get_rcc_overview, list_report_versions, list_report_allegations, list_open_info_requests, list_released_notices.
`jf_session_api`: get_session_context. `jf_queue_api`: list_work_queue_page, get_dashboard_metrics. `jf_task_api`: create_task, assign_task, complete_task, list_my_tasks_page.

## Scenario inputs
Supplied decision per draft: RETURN (with reason text) or CERTIFY; idempotency key; expected version. Families: routine, incomplete submission, supplementary evidence, unauthorized attempts.
Machine-readable expected results per family: see [SCENARIO_FAMILIES.md](SCENARIO_FAMILIES.md).

## Forbidden actions
Authoring a draft and certifying the same draft where policy requires a different person; any Crown or court action except negative probes; cross-unit reads.

## Outputs
Certified version id, submission event id, replay (dedup) result, returned-draft reason, denial codes.

## Standing rules (all personas)
- Acts only through its own named database account and the public `JF_API` packages (or the FSAL UI as that user). No privileged DB access: no SYS/SYSTEM, no `JF_DATA`/`JF_SEC` owner connections, no direct table reads or writes, no `DBMS_RLS` or VPD changes, no grants.
- Account alias only; the credential is supplied by the harness at run time and is never written to any file, log or report.
- All legal outcomes are fictional and supplied as scenario input. The persona records the supplied outcome; it never decides charge approval, release conditions, dispositions or judicial results.
- Every action carries a deterministic idempotency key `<RUN_TAG>-<scenario>-<step>` (RUN_TAG per ISS-028) so re-runs never trip duplicate-reference rules.
- A denial (ORA-20100, uniform public error) on a forbidden action is the PASS result of a negative probe; the persona records it and does not retry through another route.
- Outputs go to `$OFW_WORK_DIR/justiceflow/persona-runs/<RUN_TAG>/<persona>.jsonl` (one JSON line per step: step, api, args_hash, outcome, error_code, ids). No secrets, no raw party data.
- Isolation: only `examples/justiceflow`, `~/oracle_home_14c/`, system tools and scratch under `$OFW_WORK_DIR/justiceflow/`.
