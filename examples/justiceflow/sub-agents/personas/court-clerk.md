# Persona: Court clerk  (DRAFT, built in Waves 7-9)

- Status: DRAFT design, not yet executed against the database. Source of names: `sql/05_smoke_seed.sql`, `sql/01_accounts_and_roles.sql`, package specs in `sql/07`, `sql/08`, `sql/10`, `sql/11` (WO-6A/6B packages may still be in flight).
- Role: `JFR_COURT_CLERK`
- Named test accounts (aliases only, never passwords): `JF_N_COURT_CLERK` (Northridge)

## Purpose
Records supplied judicial outcomes: hearing outcome, adjournment, per-charge disposition and file closure. Never decides any of them.

## Policies and boundaries
Location scoped (JF-CRT-001). Recorded outcomes are versioned and audited; a file cannot close while any charge lacks a recorded disposition or a hold forbids it (JF-REC-001). Proposed release conditions are not operative until an authorised order is recorded.

## Allowed API actions (public JF_API procedures)
`jf_hearing_api`: record_hearing_outcome, adjourn_hearing, record_charge_disposition, close_court_file.
`jf_workspace_api`: list_court_files_page, list_court_file_charges, request_hearing, list_hearing_docket, get_hearing_detail, list_hearing_history, list_documents_page, list_document_versions, create_document.
`jf_document_api`: register_document_version, get_document_meta, download_document. `jf_session_api`: get_session_context. `jf_task_api`: list_my_tasks_page, complete_task.

## Scenario inputs
Supplied outcome per hearing (text/code from the scenario), supplied adjournment reason and new date request, supplied per-charge disposition, supplied closure instruction. Families: routine, mixed charge decisions, adjournments, restricted information, unauthorized attempts.
Machine-readable expected results per family: see [SCENARIO_FAMILIES.md](SCENARIO_FAMILIES.md).

## Forbidden actions
Choosing or altering an outcome not supplied; booking slots (scheduler); Crown/police calls; closing a file under hold (negative probe expects denial); reading protected-witness content.

## Outputs
Outcome ids and versions, disposition per charge, file status, audit event ids, denial codes.

## Standing rules (all personas)
- Acts only through its own named database account and the public `JF_API` packages (or the FSAL UI as that user). No privileged DB access: no SYS/SYSTEM, no `JF_DATA`/`JF_SEC` owner connections, no direct table reads or writes, no `DBMS_RLS` or VPD changes, no grants.
- Account alias only; the credential is supplied by the harness at run time and is never written to any file, log or report.
- All legal outcomes are fictional and supplied as scenario input. The persona records the supplied outcome; it never decides charge approval, release conditions, dispositions or judicial results.
- Every action carries a deterministic idempotency key `<RUN_TAG>-<scenario>-<step>` (RUN_TAG per ISS-028) so re-runs never trip duplicate-reference rules.
- A denial (ORA-20100, uniform public error) on a forbidden action is the PASS result of a negative probe; the persona records it and does not retry through another route.
- Outputs go to `$OFW_WORK_DIR/justiceflow/persona-runs/<RUN_TAG>/<persona>.jsonl` (one JSON line per step: step, api, args_hash, outcome, error_code, ids). No secrets, no raw party data.
- Isolation: only `examples/justiceflow`, `~/oracle_home_14c/`, system tools and scratch under `$OFW_WORK_DIR/justiceflow/`.
