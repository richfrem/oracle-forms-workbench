# WO-6B - JF_CASEWORK_API (Police RCC and Crown assessment read projections, party registration)

Owner: SQL implementation agent (starts only after WO-6A is closed; one SQL writer at a time). Lead: Claude Code.

## Why
Wave 5 forms make the officer or counsel type internal IDs (report id, report version id, allegation id, idempotency key) because the signed API surface has no read side: there is no way to list an officer's investigations, an RCC's allegations, parties, a case's allegations with decisions, or information requests. Wave 6 needs real master-detail screens.

## Owned paths
`sql/11_api_casework.sql` (new package `JF_API.JF_CASEWORK_API`, AUTHID DEFINER, plus grants), `tests/wave6_casework_tests.py`, and appending the new file to `install.sh`. Nothing else.

## Conventions
Same as WO-6A (identity from SESSION_USER, uniform ORA-20100, SQL-pushed scope, no COMMIT/ROLLBACK, ASCII, JF_TYPES arrays, strings for times `YYYY-MM-DD HH24:MI`). Police tables and Crown tables are VPD-guarded: read through them so VPD applies, and add the explicit role check anyway. No Crown restricted notes or assessment reasoning may reach a police role (JF-SEC-004, JF-SEC-005); no contact details for any role.

## Procedures
Police (JFR_POLICE, JFR_POLICE_SUP):
1. `list_my_investigations_page(p_page, p_page_size, o_total, o_count, o_inv_ids num, o_refs vc2, o_titles vc2, o_statuses vc2, o_tiers vc2, o_inv_versions num, o_report_ids num, o_report_statuses vc2, o_report_versions num)` - latest RCC (if any) per investigation.
2. `get_rcc_overview(p_report_id, o_agency_ref, o_status, o_row_version, o_inv_id, o_corr_id, o_latest_ver_id, o_latest_ver_no, o_narrative vc2(4000), o_allegation_count, o_submitted_at)`.
3. `list_report_versions(p_report_id, o_count, o_ver_ids num, o_ver_nos num, o_states vc2, o_created_at vc2)`.
4. `list_report_allegations(p_report_ver_id, o_count, o_ids num, o_party_ids num, o_party_names vc2, o_codes vc2, o_descriptions vc2)`.
5. `list_party_choices(o_count, o_party_ids num, o_names vc2, o_refs vc2)` - display name and synthetic reference only, max 200, nothing from `jf_party_contacts_restricted`.
6. `register_party(p_display_name, o_party_id)` - police roles; synthetic reference generated server-side with a clear `DEMO-` prefix; length and character validation; audit event. Inspect `jf_party` columns first and say what you did about required columns.
7. `list_open_info_requests(o_count, o_request_ids num, o_corr_ids vc2, o_prompts vc2, o_due_at vc2, o_statuses vc2)` - requests the officer may answer (same rule as `jf_police_api.respond_info_request`).
8. `list_released_notices(p_corr_id, o_count, o_when vc2, o_event vc2)` - what the officer may see of Crown progress (released events only, as `get_released_receipts` allows).

Crown (JFR_INTAKE, JFR_COUNSEL, JFR_CROWN_SUP):
9. `list_intake_page(p_page, p_page_size, o_total, o_count, o_case_ids num, o_corr_ids vc2, o_statuses vc2, o_tiers vc2, o_row_versions num, o_received_at vc2, o_allegation_counts num)` - cases awaiting triage/routing in the caller's region (JFR_INTAKE, JFR_CROWN_SUP).
10. `get_case_overview(p_case_id, o_corr_id, o_assessment_status, o_prosecution_status, o_tier, o_row_version, o_agency_ref, o_report_ver_no, o_allegation_count, o_decided_count, o_review_required_count, o_assignee, o_latest_aver_id, o_latest_aver_no, o_release_status)` - for counsel/supervisor only the existing workflow-routed P3 rule applies (reuse `can_access_p3_crown`; do not widen it).
11. `list_case_allegations(p_case_id, o_count, o_allegation_ids num, o_seqs num, o_party_names vc2, o_codes vc2, o_police_text vc2, o_decision_ids num, o_decision_statuses vc2, o_reason_codes vc2, o_reason_texts vc2, o_review_required vc2, o_decision_versions num)` - latest decision per allegation; reason text only for counsel/supervisor roles.
12. `list_decision_history(p_allegation_id, o_count, o_when vc2, o_status vc2, o_reason_code vc2, o_by vc2)`.
13. `list_case_info_requests(p_case_id, o_count, o_request_ids num, o_prompts vc2, o_status vc2, o_due_at vc2, o_response_text vc2, o_responded_at vc2)`.
14. `list_review_queue(p_page, p_page_size, o_total, o_count, o_aver_ids num, o_case_ids num, o_corr_ids vc2, o_submitted_by vc2, o_submitted_at vc2, o_row_versions num)` - JFR_CROWN_SUP only, exactly the reviews that supervisor may act on (never their own: same exclusion `approve_decision_version` applies).
15. `list_counsel_choices(o_count, o_principal_ids num, o_names vc2)` - counsel principals in the caller's region, for routing.
16. `list_reason_codes(o_count, o_codes vc2, o_labels vc2)` - the reason codes `propose_allegation_decision` accepts (read from its validation or the lookup table; do not invent).

## Tests
Positive as the right account, negative as wrong role (police cannot call Crown procedures and vice versa; registry cannot call either), cross-unit and cross-region negatives (`JF_N_POL_B` must not see `JF_N_POL_A` reports unless the existing predicate allows it; `JF_C_CROWN_A` must not see NORTH cases), restricted-notes canary: a police account never receives text that exists only in `restricted_notes`. Re-run all existing suites. Must pass twice in a row. Report anything that looks like a defect in an existing package.

## Evidence
Same as WO-6A.
