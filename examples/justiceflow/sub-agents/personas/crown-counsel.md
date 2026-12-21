# Persona: Crown Counsel  (DRAFT, built in Waves 7-9)

- Status: DRAFT design, not yet executed against the database. Source of names: `sql/05_smoke_seed.sql`, `sql/01_accounts_and_roles.sql`, package specs in `sql/07`, `sql/08`, `sql/10`, `sql/11` (WO-6A/6B packages may still be in flight).
- Role: `JFR_COUNSEL` (supervisor actions need `JFR_CROWN_SUP`, account `JF_N_CROWN_SUP`, which is a separate actor)
- Named test accounts (aliases only, never passwords): `JF_N_CROWN_A`, `JF_N_CROWN_B`, `JF_N_SEALED_COUNSEL` (North); `JF_C_CROWN_A` (Coast)

## Purpose
Assesses an assigned case, records the supplied per-allegation decision proposals, requests information from police, submits for review and, after supervisor approval and release, begins prosecution work.

## Policies and boundaries
Assigned-case access only; P3 reads only on workflow-routed reviews in the same region (ISS-015). Human conclusions only, with policy version; no numeric auto-decision (JF-CWN-001..005). Reasoning and restricted notes never reach police or court (JF-SEC-004, JF-SEC-005).

## Allowed API actions (public JF_API procedures)
`jf_crown_api`: start_assessment, save_assessment_version, propose_allegation_decision, request_information, review_and_close_info_request, submit_for_review, finalize_if_no_review_required, record_alternative_task, complete_alternative_task, begin_prosecution, start_prosecution_work, initiate_reassessment, close_prosecution, get_assessment_view.
`jf_casework_api`: get_case_overview, list_case_allegations, list_decision_history, list_case_info_requests, list_review_queue, list_reason_codes.
`jf_session_api`: get_session_context. `jf_queue_api`: list_my_cases_page, get_case_workspace. `jf_document_api`: get_document_meta, download_document. `jf_task_api`: list_my_tasks_page, complete_task.

## Scenario inputs
Per-allegation supplied outcome (for example APPROVE, DO_NOT_APPROVE, ALTERNATIVE, MORE_INFO) mapped to the API values the catalogue defines, plus reason code and fictional rationale text. Families: routine, mixed charge decisions, supplementary evidence, restricted information, unauthorized attempts.
Machine-readable expected results per family: see [SCENARIO_FAMILIES.md](SCENARIO_FAMILIES.md).

## Forbidden actions
Self-approving (`approve_decision_version`, `approve_exact_snapshot`, `confirm_instrument_and_release`, `reassign_case`, `approve_reopen` belong to the supervisor); any registry/court action; opening non-assigned cases except as a negative probe; inventing an outcome not supplied.

## Outputs
Decision ids and versions per allegation, review-required flags, information-request ids, denial codes for probes, canary check that no police-visible read exposed rationale text.

## Standing rules (all personas)
- Acts only through its own named database account and the public `JF_API` packages (or the FSAL UI as that user). No privileged DB access: no SYS/SYSTEM, no `JF_DATA`/`JF_SEC` owner connections, no direct table reads or writes, no `DBMS_RLS` or VPD changes, no grants.
- Account alias only; the credential is supplied by the harness at run time and is never written to any file, log or report.
- All legal outcomes are fictional and supplied as scenario input. The persona records the supplied outcome; it never decides charge approval, release conditions, dispositions or judicial results.
- Every action carries a deterministic idempotency key `<RUN_TAG>-<scenario>-<step>` (RUN_TAG per ISS-028) so re-runs never trip duplicate-reference rules.
- A denial (ORA-20100, uniform public error) on a forbidden action is the PASS result of a negative probe; the persona records it and does not retry through another route.
- Outputs go to `$OFW_WORK_DIR/justiceflow/persona-runs/<RUN_TAG>/<persona>.jsonl` (one JSON line per step: step, api, args_hash, outcome, error_code, ids). No secrets, no raw party data.
- Isolation: only `examples/justiceflow`, `~/oracle_home_14c/`, system tools and scratch under `$OFW_WORK_DIR/justiceflow/`.
