# WO-6A - JF_WORKSPACE_API (Wave 6 read projections and hearing request)

Owner: SQL implementation agent. Lead: Claude Code. Serialised migration authority: only this work order may run SQL against the database while it is open.

## Objective
Give the Wave 6 Forms (non-database blocks filled from package OUT arrays) the list, detail and request procedures that the signed 15-package surface lacks. No existing package is edited.

## Owned paths (write only these)
- `sql/10_api_workspace.sql` (new package `JF_API.JF_WORKSPACE_API`, AUTHID DEFINER, plus its grants)
- `tests/wave6_api_tests.py` (new; same style as `tests/db_tests.py`, per-run tags on every committed fixture, restores its own state)
- `sql/00_uninstall.sql` and `install.sh` are edited ONLY to add the new file (append `10_api_workspace.sql` after `09_api_grants.sql`).

## Not allowed
Editing `rules/*`, other `sql/0*.sql`, forms, docs. `COMMIT`/`ROLLBACK` inside the package (JF-TXN-001; SAVEPOINT only). Table grants to runtime roles or users. Non-ASCII characters. Inline comments after semicolons (project convention). Weakening or skipping any existing test.

## Conventions (copy from `sql/08_api_court_and_ops.sql`)
- Identity only from `SYS_CONTEXT('USERENV','SESSION_USER')` -> `jf_sec.jf_sec_pkg.get_principal_id`; role via `has_role`; location via `get_principal_location`.
- Denial: `jf_sec.jf_sec_pkg.raise_public_denial(...)` (uniform ORA-20100). Unknown, cross-location and unauthorised must be indistinguishable.
- Row security: SQL-pushed. VPD guards `jf_court_file`, `jf_document`, `jf_prosecution_case`, `jf_police_*`; other tables (receipt, hearing, booking, hold, retention review, access, audit, report job) are NOT VPD guarded, so scope them explicitly (location, region, requester) and join through a VPD-guarded parent where one exists.
- Paging: `p_page` (min 1), `p_page_size` (1..100). Strings that carry times are `YYYY-MM-DD HH24:MI` in the court location time zone with the zone abbreviation appended where more than one zone is possible; ASCII only.
- Types: `jf_api.jf_types.t_num_tab` and `t_vc2_tab` (VARCHAR2(400)).
- No raw blobs, contact data, Crown notes, or case narrative in any projection.

## Procedures (exact names and parameters; add OUT arrays only in the order shown)

Registry and court files (roles JFR_REGISTRY, JFR_SCHED, JFR_COURT_CLERK; location-scoped):
1. `list_referral_inbox(p_page, p_page_size, o_total, o_count, o_receipt_ids num, o_release_ids num, o_versions num, o_statuses vc2, o_received_at vc2, o_charge_counts num, o_notes vc2, o_row_versions num)` - JFR_REGISTRY only; receipts for the caller's location, newest first; charge count from `jf_referral_allegation`.
2. `list_court_files_page(p_page, p_page_size, o_total, o_count, o_file_ids num, o_refs vc2, o_statuses vc2, o_tiers vc2, o_release_vers num, o_charge_counts num, o_hearing_counts num, o_row_versions num)`.
3. `list_court_file_charges(p_court_file_id, o_count, o_charge_ids num, o_codes vc2, o_statuses vc2, o_dispositions vc2)` - file must be visible to the caller or ORA-20100.
4. `request_hearing(p_court_file_id, p_hearing_type, p_duration_minutes, p_reason_text, o_hearing_id)` - roles REGISTRY or COURT_CLERK in the file's location; creates a hearing with the status the schema uses for "requested"; writes a business audit event; validates `p_hearing_type` against the existing check constraint values and duration 5..480; a reason is mandatory.

Calendar and hearings (roles JFR_SCHED, JFR_COURT_CLERK, JFR_REGISTRY; location-scoped):
5. `list_location_rooms(o_count, o_resource_ids num, o_codes vc2, o_names vc2, o_types vc2)` - active resources of the caller's location.
6. `list_hearing_docket(p_start_utc TIMESTAMP, p_end_utc TIMESTAMP, p_resource_id NUMBER DEFAULT NULL, o_count, o_hearing_ids num, o_booking_ids num, o_file_refs vc2, o_types vc2, o_statuses vc2, o_rooms vc2, o_starts_local vc2, o_ends_local vc2, o_booking_versions num, o_hearing_versions num)` - ACTIVE bookings overlapping the half-open window.
7. `list_unscheduled_hearings(p_page, p_page_size, o_total, o_count, o_hearing_ids num, o_file_refs vc2, o_types vc2, o_durations num, o_statuses vc2, o_hearing_versions num)` - hearings with no ACTIVE booking that are not terminal.
8. `list_open_slots(p_resource_id, p_day DATE, p_duration_minutes, o_count, o_starts_utc vc2, o_starts_local vc2)` - 30-minute-grid start times on the local day inside the resource's availability rows, not closed (holiday/closure), not overlapping an ACTIVE booking for that resource; at most 48 rows. Use the same overlap semantics as `reserve_slot` ([start,end)). The result is a hint only: `reserve_slot` still decides.
9. `get_hearing_detail(p_hearing_id, o_file_ref, o_hearing_type, o_status, o_duration, o_predecessor_id, o_row_version, o_booking_id, o_booking_version, o_start_local, o_end_local, o_room_name, o_outcome_code, o_charge_count)` - ORA-20100 if not visible.
10. `list_hearing_history(p_hearing_id, o_count, o_when vc2, o_action vc2, o_actor vc2, o_detail vc2)` - merges `jf_hearing_schedule_history` and `jf_hearing_outcome`, oldest first; actor = principal display name.

Documents (any role that can see the parent; VPD does the row scoping):
11. `list_documents_page(p_page, p_page_size, o_total, o_count, o_doc_ids num, o_corr_ids vc2, o_categories vc2, o_tiers vc2, o_active_vers num, o_names vc2, o_sizes num, o_uploaded_at vc2, o_row_versions num)` - name/size/time come from the active version; no blob.
12. `list_document_versions(p_document_id, o_count, o_ver_nos num, o_names vc2, o_mimes vc2, o_sizes num, o_sha_short vc2, o_uploaded_by vc2, o_uploaded_at vc2)` - `sha_short` = first 16 hex chars.
13. `create_document(p_correlation_id, p_category, p_file_name, p_mime_type, p_text_content VARCHAR2, o_document_id, o_doc_ver_id)` - ONLY if no existing procedure creates a `jf_document` row (check `jf_police_api`, `jf_document_api` bodies first and report what you found); must go through the same scope checks and `register_document_version` hashing path; text content becomes a RAW blob with `UTL_RAW.CAST_TO_RAW`.

Records (roles JFR_RECORDS, JFR_RECORDS_APPROVER):
14. `list_holds_page(p_page, p_page_size, o_total, o_count, o_hold_ids num, o_entity_refs vc2, o_reasons vc2, o_statuses vc2, o_created_at vc2, o_row_versions num)`.
15. `list_retention_reviews_page(p_page, p_page_size, o_total, o_count, o_review_ids num, o_corr_ids vc2, o_statuses vc2, o_eligible_dates vc2, o_dry_run vc2, o_row_versions num)`.

Access administration (role JFR_ACCESS_ADMIN; metadata only, never case content):
16. `list_access_requests_page(p_page, p_page_size, o_total, o_count, o_request_ids num, o_principals vc2, o_roles vc2, o_scopes vc2, o_statuses vc2, o_requested_by vc2, o_row_versions num)`.
17. `list_case_grants_page(p_page, p_page_size, o_total, o_count, o_grant_ids num, o_principals vc2, o_scope_classes vc2, o_tiers vc2, o_valid_until vc2, o_state vc2)` - state ACTIVE/EXPIRED/REVOKED; no correlation id of sealed matters beyond what the existing API already exposes.
18. `list_memberships_page(p_page, p_page_size, o_total, o_count, o_membership_ids num, o_principals vc2, o_roles vc2, o_regions vc2, o_locations vc2, o_active vc2)`.
19. `list_principals(o_count, o_principal_ids num, o_names vc2, o_usernames vc2)` - active principals, access admin only (for LOV; 200 max).

Audit (role JFR_AUDIT):
20. `list_audit_events_page(p_page, p_page_size, o_total, o_count, o_audit_ids num, o_when vc2, o_actors vc2, o_operations vc2, o_outcomes vc2, o_rule_ids vc2, o_details vc2)` - same redaction level as `jf_audit_query_api.list_scoped_audit_page`; first inspect what `safe_detail` can contain across the codebase and drop it if any path could place case content, names or contact data there (report which).

Reports (every authenticated role; requester-scoped):
21. `list_report_catalogue(o_count, o_codes vc2, o_titles vc2, o_scopes vc2)` - the six signed report codes exactly as `jf_report_api.create_job` accepts them (read them from that body, do not invent titles; titles come from `rules/workflow-contracts.json` or `docs/REPORTING_AND_TESTING.md`, otherwise use the code), limited to the ones the caller's role may request if that rule exists, else all six.
22. `list_my_report_jobs(p_page, p_page_size, o_total, o_count, o_job_ids num, o_codes vc2, o_statuses vc2, o_created_at vc2, o_expires_at vc2, o_row_counts num)` - requester = caller only; never output_blob.

Grants: `GRANT EXECUTE ON jf_api.jf_workspace_api TO` the same application roles `09_api_grants.sql` grants the other public packages to (match its pattern; no PUBLIC).

## Tests (`tests/wave6_api_tests.py`, tag every test with real rule IDs from `rules/justiceflow-rules.json`)
For each procedure: one positive as the right account, one negative as a wrong-role account (expect ORA-20100), one cross-location or cross-requester negative where scoping applies (`JF_C_REGISTRY` must not see `JF_N_REGISTRY` data). `request_hearing` positive creates a hearing then the test removes or leaves it in a state later tests tolerate (document which). `list_open_slots` never offers a start that `reserve_slot` would reject for overlap (verify against the two seeded bookings). Direct `SELECT` on base tables by app roles must still fail (re-check 2 tables). Output JSON via `--json` like the other suites. Must pass twice in a row.

## Evidence required in the report back
Install exit code and zero invalid objects in JF_API; full test output summary; the existing suites still green (`test_wave3_foundation.py`, `db_tests.py`, `policy_oracle_tests.py`, `concurrency_tests.py`); the list of deviations from this spec with reasons; anything found that looks like a defect in an existing package (report, do not fix).
