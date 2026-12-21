# JusticeFlow — PL/SQL API Surface Contracts

> **Status:** `VERIFIED (Wave 4 DB)` on Oracle AI Database 26ai Free (`FREEPDB1`).
> **Installer:** `bash examples/justiceflow/install.sh` (all 9 SQL files `00`..`09`: exit `0`, `0 error line(s)`, **0 invalid objects** across `JF_DATA`, `JF_SEC`, `JF_API`).
> **Test verification:** **98/98 PASS, 0 FAIL** across `test_wave3_foundation.py` (`18/18`), `db_tests.py` (`31/31`), `policy_oracle_tests.py` (`45/45` incl. `AO-001`..`044` + `JF-SEC-016`), and `concurrency_tests.py` (`4/4`).
> **Execution model:** `AUTHID DEFINER` packages owned by `JF_API` (`07_api_types_and_core.sql`, `08_api_court_and_ops.sql`, `09_api_grants.sql`). Uniform public `ORA-20100` on unauthorized/cross-scope/sealed/nonexistent probes; deterministic lock-then-authorize ordering.

## 1. Wave 4 `JF_API` Packages (15 Public + `JF_HANDOFF_INTERNAL`)

| # | Package | Responsibility | Primary Rules | Status |
|---:|---|---|---|---|
| 1 | `JF_TYPES` | Shared `INDEX BY PLS_INTEGER` table types, constants, and public error codes (`ORA-20100`..`ORA-20154`) | `JF-SEC-003`, `JF-XCTX-001`, `JF-UI-002` | `VERIFIED (Wave 4 DB)` |
| 2 | `JF_HANDOFF_INTERNAL` | `ACCESSIBLE BY` whitelist internal handoff package (**ZERO human grants**) | `JF-SEC-010`, `JF-XCTX-005`, `JF-XCTX-006` | `VERIFIED (Wave 4 DB)` |
| 3 | `JF_SESSION_API` | Trusted session initialization (`SESSION_USER`), module-launch authorization, capability lookup | `JF-SEC-002`, `JF-SEC-013`, `JF-UI-001` | `VERIFIED (Wave 4 DB)` |
| 4 | `JF_QUEUE_API` | Authorized queues, counts, derived journey state, PJC event allowlist validation | `JF-SEC-003`, `JF-SEC-013`, `JF-XCTX-008` | `VERIFIED (Wave 4 DB)` |
| 5 | `JF_POLICE_API` | Draft RCC authoring, validation, unit review/submission, follow-up & closure | `JF-POL-001`, `JF-POL-002`, `JF-XCTX-002` | `VERIFIED (Wave 4 DB)` |
| 6 | `JF_CROWN_API` | Per-allegation assessment (`GET_ASSESSMENT_VIEW` workflow-routed P3 only), info requests, alternative measures, release projection | `JF-CWN-001`..`005`, `JF-SEC-004`, `JF-XCTX-009` | `VERIFIED (Wave 4 DB)` |
| 7 | `JF_REVIEW_API` | Independent supervisory review and exact-version decision approval (no self-approval) | `JF-SEC-009`, `JF-CWN-003` | `VERIFIED (Wave 4 DB)` |
| 8 | `JF_REGISTRY_API` | Referral receipt, clarification return, idempotent court-file registration & versioned amendments | `JF-REG-001`, `JF-REG-002`, `JF-XCTX-003`, `JF-XCTX-006` | `VERIFIED (Wave 4 DB)` |
| 9 | `JF_SCHEDULE_API` | Half-open conflict-free room/official booking (10/10 races won cleanly), closures, TZ checks, reschedule, adjournment | `JF-SCH-001`..`004`, `JF-TXN-004` | `VERIFIED (Wave 4 DB)` |
| 10 | `JF_HEARING_API` | Source-backed hearing/charge outcome recording and court closure prerequisites | `JF-CRT-001`, `JF-XCTX-007` | `VERIFIED (Wave 4 DB)` |
| 11 | `JF_DOCUMENT_API` | Immutable hashed bounded documents, fail-closed `RELEASE_DOCUMENT_VERSION` (`ORA-20100`), P4/scope enforcement | `JF-DOC-001`, `JF-SEC-005`, `JF-SEC-008` | `VERIFIED (Wave 4 DB)` |
| 12 | `JF_TASK_API` | Auxiliary follow-up tasks (incl. alternative-measures tasks without auto-referral) | `JF-XCTX-009`, `JF-CWN-002` | `VERIFIED (Wave 4 DB)` |
| 13 | `JF_RECORDS_API` | Closure checks, audited reopen, legal holds, two-person hold release, dry-run disposal eligibility | `JF-REC-001`, `JF-REC-002` | `VERIFIED (Wave 4 DB)` |
| 14 | `JF_ACCESS_ADMIN_API` | Scoped role/grant requests, independent approval (no self-grant), lock-ordered revocation | `JF-SEC-006`, `JF-SEC-007` | `VERIFIED (Wave 4 DB)` |
| 15 | `JF_AUDIT_QUERY_API` | Read-only scoped/redacted business and access audit queries | `JF-SEC-001`, `JF-SEC-014` | `VERIFIED (Wave 4 DB)` |
| 16 | `JF_REPORT_API` | Trusted job-claim report isolation for **all 6 report codes** (`CREATE_JOB -> CLAIM_JOB -> GET_CLAIMED_ROWS -> COMPLETE_JOB -> GET_OUTPUT_META`) | `JF-SEC-011`, `JF-RPT-001` | `VERIFIED (Wave 4 DB)` |

## 2. Related Documents

- [DATA_MODEL.md](DATA_MODEL.md) — `JF_SEC` & `JF_DATA` schemas, VPD policies, smoke seeds
- [SECURITY_MATRIX.md](SECURITY_MATRIX.md) — Role and sensitivity tier permissions
- [TRACEABILITY.md](TRACEABILITY.md) — Mapping of all 54 business rules to verified Wave 4 DB evidence
- [ISSUE_LOG.md](ISSUE_LOG.md) — 4 real Wave 4 SQL defects caught by tests and fixed

## 3. Wave 6 APIs and Trusted Handoff (WO-6K)

Status: Wave 6 DB test suites are **unverified** (no passing run recorded in `docs/progress/`; WO-6J was diagnosing `db_tests`/wave6 failures). Source files below are the reference.

### 3.1 `JF_WORKSPACE_API` (`sql/10_api_workspace.sql`, 22 procedures)

`list_referral_inbox`, `list_court_files_page`, `list_court_file_charges`, `request_hearing`, `list_location_rooms`, `list_hearing_docket`, `list_unscheduled_hearings`, `list_open_slots`, `get_hearing_detail`, `list_hearing_history`, `list_documents_page`, `list_document_versions`, `create_document`, `list_holds_page`, `list_retention_reviews_page`, `list_access_requests_page`, `list_case_grants_page`, `list_memberships_page`, `list_principals`, `list_audit_events_page`, `list_report_catalogue`, `list_my_report_jobs`.

Patch in `sql/16_api_gaps.sql` (WO-6E), signatures changed:

- `list_document_versions` gained `o_doc_ver_ids OUT jf_api.jf_types.t_num_tab` placed after `o_ver_nos`. Values are `jf_document_version` primary keys in the same order as `o_ver_nos`. Authorization unchanged.
- `get_hearing_detail` gained `o_court_file_id OUT NUMBER` as the last parameter.

### 3.2 `JF_CASEWORK_API` (`sql/11_api_casework.sql`, 16 procedures)

`list_my_investigations_page`, `get_rcc_overview`, `list_report_versions`, `list_report_allegations`, `list_party_choices`, `register_party`, `list_open_info_requests`, `list_released_notices`, `list_intake_page`, `get_case_overview`, `list_case_allegations`, `list_decision_history`, `list_case_info_requests`, `list_review_queue`, `list_counsel_choices`, `list_reason_codes`.

### 3.3 Trusted cross-context handoff (`sql/12`, `13`, `14`)

- `sql/12_api_handoff.sql`: first `JF_API.JF_HANDOFF_INTERNAL` (cross-context delivery, ADR-011). Its header notes `deliver_rcc_to_crown` is delivered but not yet called from `certify_submit` (VPD insert blocker).
- `sql/13_trusted_handoff_security.sql` (ADR-012, ISS-038/039):
  - `JF_SEC.JF_HANDOFF_PKG` is `AUTHID DEFINER` with `ACCESSIBLE BY (PACKAGE jf_api.jf_handoff_internal)`. `EXECUTE` is granted to `JF_API` only.
  - Context `JF_HANDOFF_CTX` is `USING jf_sec.jf_handoff_pkg`.
  - Policy `JF_VPD_PROS_CASE_INS` is added on `JF_DATA.JF_PROSECUTION_CASE` via `DBMS_RLS` (package `JF_SEC.JF_VPD_HANDOFF`).
- `sql/14_api_handoff_trusted.sql`: replaces the `JF_HANDOFF_INTERNAL` body to set and clear the context through `jf_sec.jf_handoff_pkg` (`begin_insert_case`, `end_operation`). Also replaces `JF_REVIEW_API`, `JF_POLICE_API`, `JF_REGISTRY_API` bodies (replay check, Crown case path, `emit_released_milestone`).

### 3.4 Verification account (`sql/15_verify_schema.sql`, ADR-013)

- `JF_VERIFY_V`: owner of the views, `NO AUTHENTICATION`. Holds `SELECT ... WITH GRANT OPTION` on the base tables (`JF_DATA` and `JF_SEC` tables).
- `JF_VERIFY`: login account with `CREATE SESSION` and `SELECT` on the `JF_VERIFY_V` views only. No DML, no `EXECUTE`, no roles.

### 3.5 Navigation targets (`sql/17_nav_targets.sql`, WO-6G)

Re-states the `JF_SESSION_API` package body (spec and grants unchanged). Server-side nav targets: `SCHEDULER` for `JFR_REGISTRY`, `JFR_SCHED`, `JFR_COURT_CLERK`; `HEARING_OUTCOME` for `JFR_SCHED` and `JFR_COURT_CLERK`. Other roles unchanged. Run after `16_api_gaps.sql`.

Open item: WO-6J found that `sql/17` re-creates full bodies, and the `JF_POLICE_API.certify_submit` body in it lacks the `replay_check` and Crown-case path from `sql/14`. Unverified whether this is fixed.

### 3.6 Wave 6 test suites (not yet passing per progress logs)

| Suite | Covers | Status |
|---|---|---|
| `tests/wave6_api_tests.py` | Workspace API (3.1) | unverified |
| `tests/wave6_casework_tests.py` | Casework API (3.2) | unverified |
| `tests/wave6_handoff_tests.py` | Trusted handoff (3.3) | unverified |
| `tests/wave6_verify_schema_tests.py` | JF_VERIFY views (3.4) | unverified |
| `tests/wave6_nav_tests.py` | Nav targets (3.5) | unverified |
