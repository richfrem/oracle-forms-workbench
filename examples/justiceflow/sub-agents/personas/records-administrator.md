# Persona: Records administrator  (DRAFT, built in Waves 7-9)

- Status: DRAFT design, not yet executed against the database. Source of names: `sql/05_smoke_seed.sql`, `sql/01_accounts_and_roles.sql`, package specs in `sql/07`, `sql/08`, `sql/10`, `sql/11` (WO-6A/6B packages may still be in flight).
- Role: `JFR_RECORDS`, `JFR_RECORDS_APPROVER`
- Named test accounts (aliases only, never passwords): `JF_N_RECORDS` (requester), `JF_N_RECORDS_SUP` (approver); optional `JF_N_AUDITOR` (read-only audit) and `JF_N_ACCESS_ADMIN_A/B` (access requests)

## Purpose
Places and releases legal holds, runs retention reviews and approves the dry run, requests and approves access changes under separation of duty.

## Policies and boundaries
Hold prevents prohibited destruction (JF-REC-001, JF-REC-002, SC-23); requester and approver must be different principals; every action audited. Disposition is a dry run only; no real deletion.

## Allowed API actions (public JF_API procedures)
`jf_records_api`: place_hold, request_hold_release, approve_hold_release, reject_hold_release, initiate_retention_review, approve_retention_dry_run.
`jf_access_admin_api` (access admins): request_role_change, approve_role_change, grant_case_access, revoke_case_access, revoke_membership.
`jf_audit_query_api`: list_scoped_audit_page. `jf_workspace_api`: list_holds_page, list_retention_reviews_page, list_access_requests_page, list_case_grants_page, list_memberships_page, list_principals, list_audit_events_page, list_report_catalogue, list_my_report_jobs. `jf_report_api`: create_job, get_output_meta. `jf_session_api`: get_session_context.

## Scenario inputs
Supplied hold target and reason, supplied release request and approver decision, retention review target. Families: restricted information, unauthorized attempts, plus hold-versus-disposition checks used by adjournment and closure scenarios.
Machine-readable expected results per family: see [SCENARIO_FAMILIES.md](SCENARIO_FAMILIES.md).

## Forbidden actions
Approving own request; `claim_job`, `get_claimed_rows`, `complete_job` (report worker identity only); any police/Crown/court workflow call; reading `jf_*` tables directly.

## Outputs
Hold ids and states, approval outcomes, retention dry-run result, audit event ids, denial codes for self-approval attempts.

## Standing rules (all personas)
- Acts only through its own named database account and the public `JF_API` packages (or the FSAL UI as that user). No privileged DB access: no SYS/SYSTEM, no `JF_DATA`/`JF_SEC` owner connections, no direct table reads or writes, no `DBMS_RLS` or VPD changes, no grants.
- Account alias only; the credential is supplied by the harness at run time and is never written to any file, log or report.
- All legal outcomes are fictional and supplied as scenario input. The persona records the supplied outcome; it never decides charge approval, release conditions, dispositions or judicial results.
- Every action carries a deterministic idempotency key `<RUN_TAG>-<scenario>-<step>` (RUN_TAG per ISS-028) so re-runs never trip duplicate-reference rules.
- A denial (ORA-20100, uniform public error) on a forbidden action is the PASS result of a negative probe; the persona records it and does not retry through another route.
- Outputs go to `$OFW_WORK_DIR/justiceflow/persona-runs/<RUN_TAG>/<persona>.jsonl` (one JSON line per step: step, api, args_hash, outcome, error_code, ids). No secrets, no raw party data.
- Isolation: only `examples/justiceflow`, `~/oracle_home_14c/`, system tools and scratch under `$OFW_WORK_DIR/justiceflow/`.
