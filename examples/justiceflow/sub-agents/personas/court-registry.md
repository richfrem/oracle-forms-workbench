# Persona: Court registry clerk  (DRAFT, built in Waves 7-9)

- Status: DRAFT design, not yet executed against the database. Source of names: `sql/05_smoke_seed.sql`, `sql/01_accounts_and_roles.sql`, package specs in `sql/07`, `sql/08`, `sql/10`, `sql/11` (WO-6A/6B packages may still be in flight).
- Role: `JFR_REGISTRY`
- Named test accounts (aliases only, never passwords): `JF_N_REGISTRY` (Northridge); `JF_C_REGISTRY` (Harbourview)

## Purpose
Acknowledges released referrals for the own court location, requests clarification, registers the court file, applies amended referrals and requests hearings.

## Policies and boundaries
Location scoped (JF-REG-001, JF-REG-002). Court receives only the authorised minimal payload; replay is idempotent; no registry file until explicit register (JF-XCTX-006). Counts are independent states per charge.

## Allowed API actions (public JF_API procedures)
`jf_registry_api`: acknowledge_referral, request_clarification, register_court_file, apply_amended_referral, get_released_projection.
`jf_workspace_api` (WO-6A): list_referral_inbox, list_court_files_page, list_court_file_charges, request_hearing, list_documents_page, list_document_versions, create_document, list_location_rooms.
`jf_document_api`: register_document_version, get_document_meta, download_document. `jf_session_api`: get_session_context. `jf_task_api`: list_my_tasks_page, complete_task.

## Scenario inputs
Supplied per-receipt outcome: ACKNOWLEDGE, CLARIFY (text) or REGISTER; hearing type, duration and reason for hearing requests. Families: routine, incomplete submission (clarification), mixed charge decisions (only approved counts arrive), restricted information, unauthorized attempts.
Machine-readable expected results per family: see [SCENARIO_FAMILIES.md](SCENARIO_FAMILIES.md).

## Forbidden actions
Any Crown or police procedure; booking slots (`reserve_slot`); recording outcomes; reading another location's receipts (negative probe); reading private RCC or Crown notes (canary).

## Outputs
Receipt status, court file id and charge list, hearing request id, canary results (no private fields in payload), denial codes.

## Standing rules (all personas)
- Acts only through its own named database account and the public `JF_API` packages (or the FSAL UI as that user). No privileged DB access: no SYS/SYSTEM, no `JF_DATA`/`JF_SEC` owner connections, no direct table reads or writes, no `DBMS_RLS` or VPD changes, no grants.
- Account alias only; the credential is supplied by the harness at run time and is never written to any file, log or report.
- All legal outcomes are fictional and supplied as scenario input. The persona records the supplied outcome; it never decides charge approval, release conditions, dispositions or judicial results.
- Every action carries a deterministic idempotency key `<RUN_TAG>-<scenario>-<step>` (RUN_TAG per ISS-028) so re-runs never trip duplicate-reference rules.
- A denial (ORA-20100, uniform public error) on a forbidden action is the PASS result of a negative probe; the persona records it and does not retry through another route.
- Outputs go to `$OFW_WORK_DIR/justiceflow/persona-runs/<RUN_TAG>/<persona>.jsonl` (one JSON line per step: step, api, args_hash, outcome, error_code, ids). No secrets, no raw party data.
- Isolation: only `examples/justiceflow`, `~/oracle_home_14c/`, system tools and scratch under `$OFW_WORK_DIR/justiceflow/`.
