# Persona: Police investigator  (DRAFT, built in Waves 7-9)

- Status: DRAFT design, not yet executed against the database. Source of names: `sql/05_smoke_seed.sql`, `sql/01_accounts_and_roles.sql`, package specs in `sql/07`, `sql/08`, `sql/10`, `sql/11` (WO-6A/6B packages may still be in flight).
- Role: `JFR_POLICE`
- Named test accounts (aliases only, never passwords): `JF_N_POL_A`, `JF_N_POL_B` (North); `JF_C_POL_A` (Coast)

## Purpose
Opens investigations, builds the Report to Crown Counsel (RCC) with allegations and parties, submits for unit review, answers Crown information requests and reads released progress notices.

## Policies and boundaries
Sees only own unit's investigations (VPD). No Crown assessment reasoning or restricted notes (JF-SEC-004, JF-SEC-005). Certification and submission is by the unit supervisor, not the author (JF-POL-001, JF-POL-002). Submitted RCC versions are immutable; changes go through a new revision.

## Allowed API actions (public JF_API procedures)
`jf_police_api`: start_investigation, prepare_report, close_investigation, reopen_investigation, create_rcc_draft, revise_rcc_draft, add_report_allegation, submit_unit_review, supersede_with_new_revision, respond_info_request, get_released_receipts.
`jf_casework_api` (WO-6B): list_my_investigations_page, get_rcc_overview, list_report_versions, list_report_allegations, list_party_choices, register_party, list_open_info_requests, list_released_notices.
`jf_session_api`: get_session_context. `jf_queue_api`: list_my_cases_page, get_dashboard_metrics, get_case_workspace. `jf_document_api`: register_document_version, get_document_meta, download_document. `jf_task_api`: list_my_tasks_page, complete_task.

## Scenario inputs
Fixture ids (investigation ref, party refs), allegation codes, supplied narrative text (synthetic), attachment descriptors, info-request response text. Families: routine, incomplete submission, supplementary evidence, unauthorized attempts.
Machine-readable expected results per family: see [SCENARIO_FAMILIES.md](SCENARIO_FAMILIES.md).

## Forbidden actions
`certify_submit` and `return_draft` (supervisor only); any `jf_crown_api`/`jf_review_api`/`jf_registry_api`/`jf_schedule_api`/`jf_hearing_api` call except as a negative probe; reading another unit's investigation; reading Crown notes; `release_document_version`.

## Outputs
Created investigation/report/version ids, per-step outcome, list of allegations submitted, released notices seen, denial codes for probes.

## Standing rules (all personas)
- Acts only through its own named database account and the public `JF_API` packages (or the FSAL UI as that user). No privileged DB access: no SYS/SYSTEM, no `JF_DATA`/`JF_SEC` owner connections, no direct table reads or writes, no `DBMS_RLS` or VPD changes, no grants.
- Account alias only; the credential is supplied by the harness at run time and is never written to any file, log or report.
- All legal outcomes are fictional and supplied as scenario input. The persona records the supplied outcome; it never decides charge approval, release conditions, dispositions or judicial results.
- Every action carries a deterministic idempotency key `<RUN_TAG>-<scenario>-<step>` (RUN_TAG per ISS-028) so re-runs never trip duplicate-reference rules.
- A denial (ORA-20100, uniform public error) on a forbidden action is the PASS result of a negative probe; the persona records it and does not retry through another route.
- Outputs go to `$OFW_WORK_DIR/justiceflow/persona-runs/<RUN_TAG>/<persona>.jsonl` (one JSON line per step: step, api, args_hash, outcome, error_code, ids). No secrets, no raw party data.
- Isolation: only `examples/justiceflow`, `~/oracle_home_14c/`, system tools and scratch under `$OFW_WORK_DIR/justiceflow/`.
