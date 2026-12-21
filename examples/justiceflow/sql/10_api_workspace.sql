-- JusticeFlow Wave 6 Workspace API: read projections, hearing request and document creation for the Forms workspaces.
-- Run as DB_USER (admin) AFTER 09_api_grants.sql.
-- Strict invariants:
--   JF-SEC-001: ZERO base-table grants to runtime roles or users (EXECUTE on the package only).
--   JF-SEC-002: Identity derived exclusively from SESSION_USER; no actor parameter.
--   JF-SEC-004: Uniform ORA-20100 for unknown, cross-scope and unauthorised probes.
--   JF-TXN-001: NO COMMIT or ROLLBACK inside the package (SAVEPOINT / ROLLBACK TO only).
--   Pure ASCII only. No inline comments after semicolons.
-- Error codes used for caller input mistakes: -20170 (missing or invalid input), -20171 (closed court file).
-- Time strings: 'YYYY-MM-DD HH24:MI' plus the zone abbreviation. Roles without a court location are shown in UTC.

CREATE OR REPLACE PACKAGE jf_api.jf_workspace_api AUTHID DEFINER AS

  -- 1. Registry referral inbox (JFR_REGISTRY, own location)
  PROCEDURE list_referral_inbox(
    p_page          IN  NUMBER,
    p_page_size     IN  NUMBER,
    o_total         OUT NUMBER,
    o_count         OUT NUMBER,
    o_receipt_ids   OUT jf_api.jf_types.t_num_tab,
    o_release_ids   OUT jf_api.jf_types.t_num_tab,
    o_versions      OUT jf_api.jf_types.t_num_tab,
    o_statuses      OUT jf_api.jf_types.t_vc2_tab,
    o_received_at   OUT jf_api.jf_types.t_vc2_tab,
    o_charge_counts OUT jf_api.jf_types.t_num_tab,
    o_notes         OUT jf_api.jf_types.t_vc2_tab,
    o_row_versions  OUT jf_api.jf_types.t_num_tab
  );

  -- 2. Court files at the caller's location
  PROCEDURE list_court_files_page(
    p_page           IN  NUMBER,
    p_page_size      IN  NUMBER,
    o_total          OUT NUMBER,
    o_count          OUT NUMBER,
    o_file_ids       OUT jf_api.jf_types.t_num_tab,
    o_refs           OUT jf_api.jf_types.t_vc2_tab,
    o_statuses       OUT jf_api.jf_types.t_vc2_tab,
    o_tiers          OUT jf_api.jf_types.t_vc2_tab,
    o_release_vers   OUT jf_api.jf_types.t_num_tab,
    o_charge_counts  OUT jf_api.jf_types.t_num_tab,
    o_hearing_counts OUT jf_api.jf_types.t_num_tab,
    o_row_versions   OUT jf_api.jf_types.t_num_tab
  );

  -- 3. Charges of one court file
  PROCEDURE list_court_file_charges(
    p_court_file_id IN  NUMBER,
    o_count         OUT NUMBER,
    o_charge_ids    OUT jf_api.jf_types.t_num_tab,
    o_codes         OUT jf_api.jf_types.t_vc2_tab,
    o_statuses      OUT jf_api.jf_types.t_vc2_tab,
    o_dispositions  OUT jf_api.jf_types.t_vc2_tab
  );

  -- 4. Request a hearing (REQUESTED status)
  PROCEDURE request_hearing(
    p_court_file_id    IN  NUMBER,
    p_hearing_type     IN  VARCHAR2,
    p_duration_minutes IN  NUMBER,
    p_reason_text      IN  VARCHAR2,
    o_hearing_id       OUT NUMBER
  );

  -- 5. Rooms and other active resources of the caller's location
  PROCEDURE list_location_rooms(
    o_count        OUT NUMBER,
    o_resource_ids OUT jf_api.jf_types.t_num_tab,
    o_codes        OUT jf_api.jf_types.t_vc2_tab,
    o_names        OUT jf_api.jf_types.t_vc2_tab,
    o_types        OUT jf_api.jf_types.t_vc2_tab
  );

  -- 6. Hearing docket for a half-open UTC window
  PROCEDURE list_hearing_docket(
    p_start_utc        IN  TIMESTAMP,
    p_end_utc          IN  TIMESTAMP,
    p_resource_id      IN  NUMBER DEFAULT NULL,
    o_count            OUT NUMBER,
    o_hearing_ids      OUT jf_api.jf_types.t_num_tab,
    o_booking_ids      OUT jf_api.jf_types.t_num_tab,
    o_file_refs        OUT jf_api.jf_types.t_vc2_tab,
    o_types            OUT jf_api.jf_types.t_vc2_tab,
    o_statuses         OUT jf_api.jf_types.t_vc2_tab,
    o_rooms            OUT jf_api.jf_types.t_vc2_tab,
    o_starts_local     OUT jf_api.jf_types.t_vc2_tab,
    o_ends_local       OUT jf_api.jf_types.t_vc2_tab,
    o_booking_versions OUT jf_api.jf_types.t_num_tab,
    o_hearing_versions OUT jf_api.jf_types.t_num_tab
  );

  -- 7. Hearings with no active booking that are not terminal
  PROCEDURE list_unscheduled_hearings(
    p_page             IN  NUMBER,
    p_page_size        IN  NUMBER,
    o_total            OUT NUMBER,
    o_count            OUT NUMBER,
    o_hearing_ids      OUT jf_api.jf_types.t_num_tab,
    o_file_refs        OUT jf_api.jf_types.t_vc2_tab,
    o_types            OUT jf_api.jf_types.t_vc2_tab,
    o_durations        OUT jf_api.jf_types.t_num_tab,
    o_statuses         OUT jf_api.jf_types.t_vc2_tab,
    o_hearing_versions OUT jf_api.jf_types.t_num_tab
  );

  -- 8. Open 30-minute-grid starts for one resource on one local day (hint only)
  PROCEDURE list_open_slots(
    p_resource_id      IN  NUMBER,
    p_day              IN  DATE,
    p_duration_minutes IN  NUMBER,
    o_count            OUT NUMBER,
    o_starts_utc       OUT jf_api.jf_types.t_vc2_tab,
    o_starts_local     OUT jf_api.jf_types.t_vc2_tab
  );

  -- 9. One hearing in detail
  PROCEDURE get_hearing_detail(
    p_hearing_id      IN  NUMBER,
    o_file_ref        OUT VARCHAR2,
    o_hearing_type    OUT VARCHAR2,
    o_status          OUT VARCHAR2,
    o_duration        OUT NUMBER,
    o_predecessor_id  OUT NUMBER,
    o_row_version     OUT NUMBER,
    o_booking_id      OUT NUMBER,
    o_booking_version OUT NUMBER,
    o_start_local     OUT VARCHAR2,
    o_end_local       OUT VARCHAR2,
    o_room_name       OUT VARCHAR2,
    o_outcome_code    OUT VARCHAR2,
    o_charge_count    OUT NUMBER
  );

  -- 10. Schedule history merged with outcomes, oldest first
  PROCEDURE list_hearing_history(
    p_hearing_id IN  NUMBER,
    o_count      OUT NUMBER,
    o_when       OUT jf_api.jf_types.t_vc2_tab,
    o_action     OUT jf_api.jf_types.t_vc2_tab,
    o_actor      OUT jf_api.jf_types.t_vc2_tab,
    o_detail     OUT jf_api.jf_types.t_vc2_tab
  );

  -- 11. Documents visible to the caller (VPD scoped), metadata of the active version only
  PROCEDURE list_documents_page(
    p_page         IN  NUMBER,
    p_page_size    IN  NUMBER,
    o_total        OUT NUMBER,
    o_count        OUT NUMBER,
    o_doc_ids      OUT jf_api.jf_types.t_num_tab,
    o_corr_ids     OUT jf_api.jf_types.t_vc2_tab,
    o_categories   OUT jf_api.jf_types.t_vc2_tab,
    o_tiers        OUT jf_api.jf_types.t_vc2_tab,
    o_active_vers  OUT jf_api.jf_types.t_num_tab,
    o_names        OUT jf_api.jf_types.t_vc2_tab,
    o_sizes        OUT jf_api.jf_types.t_num_tab,
    o_uploaded_at  OUT jf_api.jf_types.t_vc2_tab,
    o_row_versions OUT jf_api.jf_types.t_num_tab
  );

  -- 12. Versions of one document
  PROCEDURE list_document_versions(
    p_document_id IN  NUMBER,
    o_count       OUT NUMBER,
    o_ver_nos     OUT jf_api.jf_types.t_num_tab,
    o_names       OUT jf_api.jf_types.t_vc2_tab,
    o_mimes       OUT jf_api.jf_types.t_vc2_tab,
    o_sizes       OUT jf_api.jf_types.t_num_tab,
    o_sha_short   OUT jf_api.jf_types.t_vc2_tab,
    o_uploaded_by OUT jf_api.jf_types.t_vc2_tab,
    o_uploaded_at OUT jf_api.jf_types.t_vc2_tab
  );

  -- 13. Create a document with its first version (no other API creates a JF_DOCUMENT row)
  PROCEDURE create_document(
    p_correlation_id IN  VARCHAR2,
    p_category       IN  VARCHAR2,
    p_file_name      IN  VARCHAR2,
    p_mime_type      IN  VARCHAR2,
    p_text_content   IN  VARCHAR2,
    o_document_id    OUT NUMBER,
    o_doc_ver_id     OUT NUMBER
  );

  -- 14. Record holds
  PROCEDURE list_holds_page(
    p_page         IN  NUMBER,
    p_page_size    IN  NUMBER,
    o_total        OUT NUMBER,
    o_count        OUT NUMBER,
    o_hold_ids     OUT jf_api.jf_types.t_num_tab,
    o_entity_refs  OUT jf_api.jf_types.t_vc2_tab,
    o_reasons      OUT jf_api.jf_types.t_vc2_tab,
    o_statuses     OUT jf_api.jf_types.t_vc2_tab,
    o_created_at   OUT jf_api.jf_types.t_vc2_tab,
    o_row_versions OUT jf_api.jf_types.t_num_tab
  );

  -- 15. Retention reviews
  PROCEDURE list_retention_reviews_page(
    p_page          IN  NUMBER,
    p_page_size     IN  NUMBER,
    o_total         OUT NUMBER,
    o_count         OUT NUMBER,
    o_review_ids    OUT jf_api.jf_types.t_num_tab,
    o_corr_ids      OUT jf_api.jf_types.t_vc2_tab,
    o_statuses      OUT jf_api.jf_types.t_vc2_tab,
    o_eligible_dates OUT jf_api.jf_types.t_vc2_tab,
    o_dry_run       OUT jf_api.jf_types.t_vc2_tab,
    o_row_versions  OUT jf_api.jf_types.t_num_tab
  );

  -- 16. Access requests (metadata only)
  PROCEDURE list_access_requests_page(
    p_page         IN  NUMBER,
    p_page_size    IN  NUMBER,
    o_total        OUT NUMBER,
    o_count        OUT NUMBER,
    o_request_ids  OUT jf_api.jf_types.t_num_tab,
    o_principals   OUT jf_api.jf_types.t_vc2_tab,
    o_roles        OUT jf_api.jf_types.t_vc2_tab,
    o_scopes       OUT jf_api.jf_types.t_vc2_tab,
    o_statuses     OUT jf_api.jf_types.t_vc2_tab,
    o_requested_by OUT jf_api.jf_types.t_vc2_tab,
    o_row_versions OUT jf_api.jf_types.t_num_tab
  );

  -- 17. Case access grants (no correlation id is returned)
  PROCEDURE list_case_grants_page(
    p_page          IN  NUMBER,
    p_page_size     IN  NUMBER,
    o_total         OUT NUMBER,
    o_count         OUT NUMBER,
    o_grant_ids     OUT jf_api.jf_types.t_num_tab,
    o_principals    OUT jf_api.jf_types.t_vc2_tab,
    o_scope_classes OUT jf_api.jf_types.t_vc2_tab,
    o_tiers         OUT jf_api.jf_types.t_vc2_tab,
    o_valid_until   OUT jf_api.jf_types.t_vc2_tab,
    o_state         OUT jf_api.jf_types.t_vc2_tab
  );

  -- 18. Memberships
  PROCEDURE list_memberships_page(
    p_page            IN  NUMBER,
    p_page_size       IN  NUMBER,
    o_total           OUT NUMBER,
    o_count           OUT NUMBER,
    o_membership_ids  OUT jf_api.jf_types.t_num_tab,
    o_principals      OUT jf_api.jf_types.t_vc2_tab,
    o_roles           OUT jf_api.jf_types.t_vc2_tab,
    o_regions         OUT jf_api.jf_types.t_vc2_tab,
    o_locations       OUT jf_api.jf_types.t_vc2_tab,
    o_active          OUT jf_api.jf_types.t_vc2_tab
  );

  -- 19. Active principals for a list of values (200 max)
  PROCEDURE list_principals(
    o_count         OUT NUMBER,
    o_principal_ids OUT jf_api.jf_types.t_num_tab,
    o_names         OUT jf_api.jf_types.t_vc2_tab,
    o_usernames     OUT jf_api.jf_types.t_vc2_tab
  );

  -- 20. Business audit events (redacted; no detail text is ever returned)
  PROCEDURE list_audit_events_page(
    p_page        IN  NUMBER,
    p_page_size   IN  NUMBER,
    o_total       OUT NUMBER,
    o_count       OUT NUMBER,
    o_audit_ids   OUT jf_api.jf_types.t_num_tab,
    o_when        OUT jf_api.jf_types.t_vc2_tab,
    o_actors      OUT jf_api.jf_types.t_vc2_tab,
    o_operations  OUT jf_api.jf_types.t_vc2_tab,
    o_outcomes    OUT jf_api.jf_types.t_vc2_tab,
    o_rule_ids    OUT jf_api.jf_types.t_vc2_tab,
    o_details     OUT jf_api.jf_types.t_vc2_tab
  );

  -- 21. Report catalogue
  PROCEDURE list_report_catalogue(
    o_count  OUT NUMBER,
    o_codes  OUT jf_api.jf_types.t_vc2_tab,
    o_titles OUT jf_api.jf_types.t_vc2_tab,
    o_scopes OUT jf_api.jf_types.t_vc2_tab
  );

  -- 22. The caller's own report jobs
  PROCEDURE list_my_report_jobs(
    p_page        IN  NUMBER,
    p_page_size   IN  NUMBER,
    o_total       OUT NUMBER,
    o_count       OUT NUMBER,
    o_job_ids     OUT jf_api.jf_types.t_num_tab,
    o_codes       OUT jf_api.jf_types.t_vc2_tab,
    o_statuses    OUT jf_api.jf_types.t_vc2_tab,
    o_created_at  OUT jf_api.jf_types.t_vc2_tab,
    o_expires_at  OUT jf_api.jf_types.t_vc2_tab,
    o_row_counts  OUT jf_api.jf_types.t_num_tab
  );
END jf_workspace_api;
/

CREATE OR REPLACE PACKAGE BODY jf_api.jf_workspace_api AS

  c_str_max CONSTANT PLS_INTEGER := 400;

  -- ------------------------------------------------------------------
  -- Private helpers
  -- ------------------------------------------------------------------

  FUNCTION clip(p_text IN VARCHAR2) RETURN VARCHAR2 IS
  BEGIN
    RETURN SUBSTR(p_text, 1, c_str_max);
  END clip;

  -- Oracle prints the abbreviation GMT for the UTC region, so UTC is labelled explicitly.
  FUNCTION fmt_zone(p_ts IN TIMESTAMP WITH TIME ZONE, p_tz IN VARCHAR2) RETURN VARCHAR2 IS
  BEGIN
    IF NVL(p_tz, 'UTC') = 'UTC' THEN
      RETURN TO_CHAR(p_ts AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI') || ' UTC';
    END IF;
    RETURN TO_CHAR(p_ts AT TIME ZONE p_tz, 'YYYY-MM-DD HH24:MI TZD');
  END fmt_zone;

  -- Timestamp stored by SYSTIMESTAMP defaults (database server time) shown in the given zone.
  FUNCTION fmt_db(p_ts IN TIMESTAMP, p_tz IN VARCHAR2 DEFAULT 'UTC') RETURN VARCHAR2 IS
  BEGIN
    IF p_ts IS NULL THEN
      RETURN NULL;
    END IF;
    RETURN fmt_zone(FROM_TZ(p_ts, TO_CHAR(SYSTIMESTAMP, 'TZR')), p_tz);
  END fmt_db;

  -- Timestamp stored explicitly as UTC shown in the given zone.
  FUNCTION fmt_utc(p_ts IN TIMESTAMP, p_tz IN VARCHAR2 DEFAULT 'UTC') RETURN VARCHAR2 IS
  BEGIN
    IF p_ts IS NULL THEN
      RETURN NULL;
    END IF;
    RETURN fmt_zone(FROM_TZ(p_ts, 'UTC'), p_tz);
  END fmt_utc;

  PROCEDURE norm_page(
    p_page      IN  NUMBER,
    p_page_size IN  NUMBER,
    o_size      OUT PLS_INTEGER,
    o_offset    OUT PLS_INTEGER
  ) IS
    v_page PLS_INTEGER := LEAST(GREATEST(TRUNC(NVL(p_page, 1)), 1), 1000000);
  BEGIN
    o_size   := LEAST(GREATEST(TRUNC(NVL(p_page_size, 25)), 1), 100);
    o_offset := (v_page - 1) * o_size;
  END norm_page;

  -- Resolves the caller. p_roles is a comma list: the caller needs ANY of them.
  -- p_need_loc = 'Y' also resolves the caller's court location and its time zone.
  FUNCTION require_ctx(
    p_action   IN  VARCHAR2,
    p_ref      IN  VARCHAR2,
    p_roles    IN  VARCHAR2,
    p_need_loc IN  VARCHAR2,
    o_user     OUT VARCHAR2,
    o_loc_id   OUT NUMBER,
    o_tz       OUT VARCHAR2
  ) RETURN NUMBER IS
    v_pid  NUMBER;
    v_ok   BOOLEAN := FALSE;
    v_i    PLS_INTEGER := 1;
    v_role VARCHAR2(40);
    v_lcd  VARCHAR2(40);
  BEGIN
    o_user   := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    o_loc_id := NULL;
    o_tz     := 'UTC';
    v_pid    := jf_sec.jf_sec_pkg.get_principal_id(o_user);
    IF v_pid IS NULL THEN
      jf_sec.jf_sec_pkg.raise_public_denial(o_user, 'JF-SEC-002', 'WS_NO_PRINCIPAL', 'WORKSPACE', p_action, p_ref);
    END IF;
    LOOP
      v_role := REGEXP_SUBSTR(p_roles, '[^,]+', 1, v_i);
      EXIT WHEN v_role IS NULL;
      IF jf_sec.jf_sec_pkg.has_role(v_pid, v_role) = 'Y' THEN
        v_ok := TRUE;
        EXIT;
      END IF;
      v_i := v_i + 1;
    END LOOP;
    IF NOT v_ok THEN
      jf_sec.jf_sec_pkg.raise_public_denial(o_user, 'JF-SEC-003', 'WS_ROLE_REQUIRED', 'WORKSPACE', p_action, p_ref);
    END IF;
    IF p_need_loc = 'Y' THEN
      v_lcd := jf_sec.jf_sec_pkg.get_principal_location(v_pid);
      IF v_lcd IS NULL THEN
        jf_sec.jf_sec_pkg.raise_public_denial(o_user, 'JF-SEC-003', 'WS_NO_LOCATION', 'WORKSPACE', p_action, p_ref);
      END IF;
      BEGIN
        SELECT l.location_id, l.time_zone
          INTO o_loc_id, o_tz
          FROM jf_data.jf_court_location l
         WHERE l.location_code = v_lcd
           AND l.active_flag = 'Y';
      EXCEPTION
        WHEN NO_DATA_FOUND THEN
          jf_sec.jf_sec_pkg.raise_public_denial(o_user, 'JF-SEC-003', 'WS_LOCATION_INACTIVE', 'WORKSPACE', p_action, p_ref);
      END;
    END IF;
    RETURN v_pid;
  END require_ctx;

  -- ------------------------------------------------------------------
  -- 1. Referral inbox
  -- ------------------------------------------------------------------
  PROCEDURE list_referral_inbox(
    p_page          IN  NUMBER,
    p_page_size     IN  NUMBER,
    o_total         OUT NUMBER,
    o_count         OUT NUMBER,
    o_receipt_ids   OUT jf_api.jf_types.t_num_tab,
    o_release_ids   OUT jf_api.jf_types.t_num_tab,
    o_versions      OUT jf_api.jf_types.t_num_tab,
    o_statuses      OUT jf_api.jf_types.t_vc2_tab,
    o_received_at   OUT jf_api.jf_types.t_vc2_tab,
    o_charge_counts OUT jf_api.jf_types.t_num_tab,
    o_notes         OUT jf_api.jf_types.t_vc2_tab,
    o_row_versions  OUT jf_api.jf_types.t_num_tab
  ) IS
    v_user   VARCHAR2(128);
    v_loc    NUMBER;
    v_tz     VARCHAR2(60);
    v_pid    NUMBER;
    v_size   PLS_INTEGER;
    v_offset PLS_INTEGER;
    v_idx    PLS_INTEGER := 0;
  BEGIN
    o_total := 0;
    o_count := 0;
    v_pid := require_ctx('LIST_REFERRAL_INBOX', NULL, 'JFR_REGISTRY', 'Y', v_user, v_loc, v_tz);
    norm_page(p_page, p_page_size, v_size, v_offset);

    SELECT COUNT(*) INTO o_total
      FROM jf_data.jf_registry_receipt r
     WHERE r.location_id = v_loc;

    FOR r IN (
      SELECT x.receipt_id, x.release_id, x.received_version, x.status, x.created_at,
             x.clarification_note, x.row_version,
             (SELECT COUNT(*)
                FROM jf_data.jf_referral_allegation ra
               WHERE ra.release_id = x.release_id) AS charge_cnt
        FROM jf_data.jf_registry_receipt x
       WHERE x.location_id = v_loc
       ORDER BY x.created_at DESC, x.receipt_id DESC
      OFFSET v_offset ROWS FETCH NEXT v_size ROWS ONLY
    ) LOOP
      v_idx := v_idx + 1;
      o_receipt_ids(v_idx)   := r.receipt_id;
      o_release_ids(v_idx)   := r.release_id;
      o_versions(v_idx)      := r.received_version;
      o_statuses(v_idx)      := r.status;
      o_received_at(v_idx)   := fmt_db(r.created_at, v_tz);
      o_charge_counts(v_idx) := r.charge_cnt;
      o_notes(v_idx)         := clip(r.clarification_note);
      o_row_versions(v_idx)  := r.row_version;
    END LOOP;
    o_count := v_idx;
  END list_referral_inbox;

  -- ------------------------------------------------------------------
  -- 2. Court files page
  -- ------------------------------------------------------------------
  PROCEDURE list_court_files_page(
    p_page           IN  NUMBER,
    p_page_size      IN  NUMBER,
    o_total          OUT NUMBER,
    o_count          OUT NUMBER,
    o_file_ids       OUT jf_api.jf_types.t_num_tab,
    o_refs           OUT jf_api.jf_types.t_vc2_tab,
    o_statuses       OUT jf_api.jf_types.t_vc2_tab,
    o_tiers          OUT jf_api.jf_types.t_vc2_tab,
    o_release_vers   OUT jf_api.jf_types.t_num_tab,
    o_charge_counts  OUT jf_api.jf_types.t_num_tab,
    o_hearing_counts OUT jf_api.jf_types.t_num_tab,
    o_row_versions   OUT jf_api.jf_types.t_num_tab
  ) IS
    v_user   VARCHAR2(128);
    v_loc    NUMBER;
    v_tz     VARCHAR2(60);
    v_pid    NUMBER;
    v_size   PLS_INTEGER;
    v_offset PLS_INTEGER;
    v_idx    PLS_INTEGER := 0;
  BEGIN
    o_total := 0;
    o_count := 0;
    v_pid := require_ctx('LIST_COURT_FILES', NULL, 'JFR_REGISTRY,JFR_SCHED,JFR_COURT_CLERK', 'Y', v_user, v_loc, v_tz);
    norm_page(p_page, p_page_size, v_size, v_offset);

    SELECT COUNT(*) INTO o_total
      FROM jf_data.jf_court_file f
     WHERE f.location_id = v_loc;

    FOR r IN (
      SELECT f.court_file_id, f.court_file_ref, f.status, f.sensitivity_tier,
             f.current_release_version, f.row_version,
             (SELECT COUNT(*) FROM jf_data.jf_court_case_charge c
               WHERE c.court_file_id = f.court_file_id) AS charge_cnt,
             (SELECT COUNT(*) FROM jf_data.jf_hearing h
               WHERE h.court_file_id = f.court_file_id) AS hearing_cnt
        FROM jf_data.jf_court_file f
       WHERE f.location_id = v_loc
       ORDER BY f.court_file_id DESC
      OFFSET v_offset ROWS FETCH NEXT v_size ROWS ONLY
    ) LOOP
      v_idx := v_idx + 1;
      o_file_ids(v_idx)       := r.court_file_id;
      o_refs(v_idx)           := r.court_file_ref;
      o_statuses(v_idx)       := r.status;
      o_tiers(v_idx)          := r.sensitivity_tier;
      o_release_vers(v_idx)   := r.current_release_version;
      o_charge_counts(v_idx)  := r.charge_cnt;
      o_hearing_counts(v_idx) := r.hearing_cnt;
      o_row_versions(v_idx)   := r.row_version;
    END LOOP;
    o_count := v_idx;
  END list_court_files_page;

  -- ------------------------------------------------------------------
  -- 3. Charges of a court file
  -- ------------------------------------------------------------------
  PROCEDURE list_court_file_charges(
    p_court_file_id IN  NUMBER,
    o_count         OUT NUMBER,
    o_charge_ids    OUT jf_api.jf_types.t_num_tab,
    o_codes         OUT jf_api.jf_types.t_vc2_tab,
    o_statuses      OUT jf_api.jf_types.t_vc2_tab,
    o_dispositions  OUT jf_api.jf_types.t_vc2_tab
  ) IS
    v_user VARCHAR2(128);
    v_loc  NUMBER;
    v_tz   VARCHAR2(60);
    v_pid  NUMBER;
    v_fid  NUMBER;
    v_idx  PLS_INTEGER := 0;
  BEGIN
    o_count := 0;
    v_pid := require_ctx('LIST_COURT_FILE_CHARGES', TO_CHAR(p_court_file_id), 'JFR_REGISTRY,JFR_SCHED,JFR_COURT_CLERK', 'Y', v_user, v_loc, v_tz);

    BEGIN
      SELECT f.court_file_id INTO v_fid
        FROM jf_data.jf_court_file f
       WHERE f.court_file_id = p_court_file_id
         AND f.location_id = v_loc;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-008', 'WS_CFILE_NOT_VISIBLE', 'COURT_FILE', 'LIST_COURT_FILE_CHARGES', TO_CHAR(p_court_file_id));
    END;

    FOR r IN (
      SELECT c.court_charge_id, c.charge_code, c.status, c.disposition_code
        FROM jf_data.jf_court_case_charge c
       WHERE c.court_file_id = v_fid
       ORDER BY c.court_charge_id
    ) LOOP
      v_idx := v_idx + 1;
      o_charge_ids(v_idx)   := r.court_charge_id;
      o_codes(v_idx)        := r.charge_code;
      o_statuses(v_idx)     := r.status;
      o_dispositions(v_idx) := NVL(r.disposition_code, '-');
    END LOOP;
    o_count := v_idx;
  END list_court_file_charges;

  -- ------------------------------------------------------------------
  -- 4. Request a hearing
  -- ------------------------------------------------------------------
  PROCEDURE request_hearing(
    p_court_file_id    IN  NUMBER,
    p_hearing_type     IN  VARCHAR2,
    p_duration_minutes IN  NUMBER,
    p_reason_text      IN  VARCHAR2,
    o_hearing_id       OUT NUMBER
  ) IS
    v_user   VARCHAR2(128);
    v_loc    NUMBER;
    v_tz     VARCHAR2(60);
    v_pid    NUMBER;
    v_type   VARCHAR2(40) := UPPER(TRIM(p_hearing_type));
    v_reason VARCHAR2(400) := SUBSTR(TRIM(p_reason_text), 1, 400);
    v_cnt    PLS_INTEGER;
    v_corr   VARCHAR2(60);
    v_status VARCHAR2(30);
  BEGIN
    SAVEPOINT sp_ws_req_hearing;
    v_pid := require_ctx('REQUEST_HEARING', TO_CHAR(p_court_file_id), 'JFR_REGISTRY,JFR_COURT_CLERK', 'Y', v_user, v_loc, v_tz);

    IF v_type IS NULL THEN
      RAISE_APPLICATION_ERROR(-20170, 'JF-SCH-001: Hearing type is required');
    END IF;
    SELECT COUNT(*) INTO v_cnt
      FROM jf_data.jf_config_lookup k
     WHERE k.domain_code = 'HEARING_TYPE'
       AND k.lookup_code = v_type
       AND k.active_flag = 'Y';
    IF v_cnt = 0 THEN
      RAISE_APPLICATION_ERROR(-20170, 'JF-SCH-001: Unsupported hearing type');
    END IF;
    IF p_duration_minutes IS NULL OR p_duration_minutes != TRUNC(p_duration_minutes)
       OR p_duration_minutes < 5 OR p_duration_minutes > 480 THEN
      RAISE_APPLICATION_ERROR(-20170, 'JF-SCH-001: Duration must be a whole number of minutes from 5 to 480');
    END IF;
    IF v_reason IS NULL THEN
      RAISE_APPLICATION_ERROR(-20170, 'JF-SCH-001: A reason is required');
    END IF;

    BEGIN
      SELECT f.correlation_id, f.status
        INTO v_corr, v_status
        FROM jf_data.jf_court_file f
       WHERE f.court_file_id = p_court_file_id
         AND f.location_id = v_loc
       FOR UPDATE OF f.status WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-008', 'WS_CFILE_NOT_IN_LOC', 'COURT_FILE', 'REQUEST_HEARING', TO_CHAR(p_court_file_id));
    END;

    IF v_status = 'ADMIN_CLOSED' THEN
      RAISE_APPLICATION_ERROR(-20171, 'JF-XCTX-002: Court file is closed');
    END IF;

    INSERT INTO jf_data.jf_hearing (
      court_file_id, location_id, hearing_type, duration_minutes, status
    ) VALUES (
      p_court_file_id, v_loc, v_type, p_duration_minutes, 'REQUESTED'
    )
    RETURNING hearing_id INTO o_hearing_id;

    INSERT INTO jf_data.jf_hearing_schedule_history (
      hearing_id, action_code, old_start_utc, new_start_utc, reason_text, actor_principal_id
    ) VALUES (
      o_hearing_id, 'REQUEST', NULL, NULL, v_reason, v_pid
    );

    jf_sec.jf_sec_pkg.log_business_audit(
      v_corr, v_pid, v_user, 'REQUEST_HEARING', 'ALLOW', 'JF-SCH-002',
      'hearing_id=' || o_hearing_id || ';type=' || v_type || ';minutes=' || p_duration_minutes
    );
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_ws_req_hearing;
      RAISE;
  END request_hearing;

  -- ------------------------------------------------------------------
  -- 5. Location rooms
  -- ------------------------------------------------------------------
  PROCEDURE list_location_rooms(
    o_count        OUT NUMBER,
    o_resource_ids OUT jf_api.jf_types.t_num_tab,
    o_codes        OUT jf_api.jf_types.t_vc2_tab,
    o_names        OUT jf_api.jf_types.t_vc2_tab,
    o_types        OUT jf_api.jf_types.t_vc2_tab
  ) IS
    v_user VARCHAR2(128);
    v_loc  NUMBER;
    v_tz   VARCHAR2(60);
    v_pid  NUMBER;
    v_idx  PLS_INTEGER := 0;
  BEGIN
    o_count := 0;
    v_pid := require_ctx('LIST_LOCATION_ROOMS', NULL, 'JFR_SCHED,JFR_COURT_CLERK,JFR_REGISTRY', 'Y', v_user, v_loc, v_tz);

    FOR r IN (
      SELECT x.resource_id, x.resource_code, x.display_name, x.resource_type
        FROM jf_data.jf_resource x
       WHERE x.location_id = v_loc
         AND x.active_flag = 'Y'
       ORDER BY x.resource_code
    ) LOOP
      v_idx := v_idx + 1;
      o_resource_ids(v_idx) := r.resource_id;
      o_codes(v_idx)        := r.resource_code;
      o_names(v_idx)        := r.display_name;
      o_types(v_idx)        := r.resource_type;
    END LOOP;
    o_count := v_idx;
  END list_location_rooms;

  -- ------------------------------------------------------------------
  -- 6. Hearing docket
  -- ------------------------------------------------------------------
  PROCEDURE list_hearing_docket(
    p_start_utc        IN  TIMESTAMP,
    p_end_utc          IN  TIMESTAMP,
    p_resource_id      IN  NUMBER DEFAULT NULL,
    o_count            OUT NUMBER,
    o_hearing_ids      OUT jf_api.jf_types.t_num_tab,
    o_booking_ids      OUT jf_api.jf_types.t_num_tab,
    o_file_refs        OUT jf_api.jf_types.t_vc2_tab,
    o_types            OUT jf_api.jf_types.t_vc2_tab,
    o_statuses         OUT jf_api.jf_types.t_vc2_tab,
    o_rooms            OUT jf_api.jf_types.t_vc2_tab,
    o_starts_local     OUT jf_api.jf_types.t_vc2_tab,
    o_ends_local       OUT jf_api.jf_types.t_vc2_tab,
    o_booking_versions OUT jf_api.jf_types.t_num_tab,
    o_hearing_versions OUT jf_api.jf_types.t_num_tab
  ) IS
    v_user VARCHAR2(128);
    v_loc  NUMBER;
    v_tz   VARCHAR2(60);
    v_pid  NUMBER;
    v_idx  PLS_INTEGER := 0;
    v_rid  NUMBER;
  BEGIN
    o_count := 0;
    v_pid := require_ctx('LIST_HEARING_DOCKET', NULL, 'JFR_SCHED,JFR_COURT_CLERK,JFR_REGISTRY', 'Y', v_user, v_loc, v_tz);

    IF p_start_utc IS NULL OR p_end_utc IS NULL OR p_end_utc <= p_start_utc THEN
      RAISE_APPLICATION_ERROR(-20170, 'JF-SCH-001: A valid half-open window (end after start) is required');
    END IF;

    IF p_resource_id IS NOT NULL THEN
      BEGIN
        SELECT x.resource_id INTO v_rid
          FROM jf_data.jf_resource x
         WHERE x.resource_id = p_resource_id
           AND x.location_id = v_loc
           AND x.active_flag = 'Y';
      EXCEPTION
        WHEN NO_DATA_FOUND THEN
          jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SCH-002', 'WS_RES_NOT_IN_LOC', 'RESOURCE', 'LIST_HEARING_DOCKET', TO_CHAR(p_resource_id));
      END;
    END IF;

    FOR r IN (
      SELECT b.booking_id, b.hearing_id, f.court_file_ref, h.hearing_type, h.status AS hearing_status,
             b.start_utc, b.end_utc, b.display_tz, b.row_version AS booking_ver, h.row_version AS hearing_ver,
             (SELECT LISTAGG(rs.display_name, ', ' ON OVERFLOW TRUNCATE '...') WITHIN GROUP (ORDER BY rs.resource_id)
                FROM jf_data.jf_booking_resource br
                JOIN jf_data.jf_resource rs ON rs.resource_id = br.resource_id
               WHERE br.booking_id = b.booking_id) AS rooms
        FROM jf_data.jf_hearing_booking b
        JOIN jf_data.jf_hearing h
          ON h.hearing_id = b.hearing_id
         AND h.location_id = b.location_id
        JOIN jf_data.jf_court_file f
          ON f.court_file_id = h.court_file_id
       WHERE b.location_id = v_loc
         AND b.booking_status = 'ACTIVE'
         AND b.start_utc < p_end_utc
         AND b.end_utc > p_start_utc
         AND (v_rid IS NULL OR EXISTS (
               SELECT 1 FROM jf_data.jf_booking_resource br2
                WHERE br2.booking_id = b.booking_id
                  AND br2.resource_id = v_rid))
       ORDER BY b.start_utc, b.booking_id
       FETCH FIRST 500 ROWS ONLY
    ) LOOP
      v_idx := v_idx + 1;
      o_hearing_ids(v_idx)      := r.hearing_id;
      o_booking_ids(v_idx)      := r.booking_id;
      o_file_refs(v_idx)        := r.court_file_ref;
      o_types(v_idx)            := r.hearing_type;
      o_statuses(v_idx)         := r.hearing_status;
      o_rooms(v_idx)            := clip(r.rooms);
      o_starts_local(v_idx)     := fmt_utc(r.start_utc, NVL(r.display_tz, v_tz));
      o_ends_local(v_idx)       := fmt_utc(r.end_utc, NVL(r.display_tz, v_tz));
      o_booking_versions(v_idx) := r.booking_ver;
      o_hearing_versions(v_idx) := r.hearing_ver;
    END LOOP;
    o_count := v_idx;
  END list_hearing_docket;

  -- ------------------------------------------------------------------
  -- 7. Unscheduled hearings
  -- ------------------------------------------------------------------
  PROCEDURE list_unscheduled_hearings(
    p_page             IN  NUMBER,
    p_page_size        IN  NUMBER,
    o_total            OUT NUMBER,
    o_count            OUT NUMBER,
    o_hearing_ids      OUT jf_api.jf_types.t_num_tab,
    o_file_refs        OUT jf_api.jf_types.t_vc2_tab,
    o_types            OUT jf_api.jf_types.t_vc2_tab,
    o_durations        OUT jf_api.jf_types.t_num_tab,
    o_statuses         OUT jf_api.jf_types.t_vc2_tab,
    o_hearing_versions OUT jf_api.jf_types.t_num_tab
  ) IS
    v_user   VARCHAR2(128);
    v_loc    NUMBER;
    v_tz     VARCHAR2(60);
    v_pid    NUMBER;
    v_size   PLS_INTEGER;
    v_offset PLS_INTEGER;
    v_idx    PLS_INTEGER := 0;
  BEGIN
    o_total := 0;
    o_count := 0;
    v_pid := require_ctx('LIST_UNSCHEDULED_HEARINGS', NULL, 'JFR_SCHED,JFR_COURT_CLERK,JFR_REGISTRY', 'Y', v_user, v_loc, v_tz);
    norm_page(p_page, p_page_size, v_size, v_offset);

    SELECT COUNT(*) INTO o_total
      FROM jf_data.jf_hearing h
      JOIN jf_data.jf_court_file f ON f.court_file_id = h.court_file_id
     WHERE h.location_id = v_loc
       AND h.status IN ('REQUESTED', 'SCHEDULED')
       AND NOT EXISTS (
             SELECT 1 FROM jf_data.jf_hearing_booking b
              WHERE b.hearing_id = h.hearing_id
                AND b.booking_status = 'ACTIVE');

    FOR r IN (
      SELECT h.hearing_id, f.court_file_ref, h.hearing_type, h.duration_minutes, h.status, h.row_version
        FROM jf_data.jf_hearing h
        JOIN jf_data.jf_court_file f ON f.court_file_id = h.court_file_id
       WHERE h.location_id = v_loc
         AND h.status IN ('REQUESTED', 'SCHEDULED')
         AND NOT EXISTS (
               SELECT 1 FROM jf_data.jf_hearing_booking b
                WHERE b.hearing_id = h.hearing_id
                  AND b.booking_status = 'ACTIVE')
       ORDER BY h.hearing_id DESC
      OFFSET v_offset ROWS FETCH NEXT v_size ROWS ONLY
    ) LOOP
      v_idx := v_idx + 1;
      o_hearing_ids(v_idx)      := r.hearing_id;
      o_file_refs(v_idx)        := r.court_file_ref;
      o_types(v_idx)            := r.hearing_type;
      o_durations(v_idx)        := r.duration_minutes;
      o_statuses(v_idx)         := r.status;
      o_hearing_versions(v_idx) := r.row_version;
    END LOOP;
    o_count := v_idx;
  END list_unscheduled_hearings;

  -- ------------------------------------------------------------------
  -- 8. Open slots (a hint only: reserve_slot still decides)
  -- ------------------------------------------------------------------
  PROCEDURE list_open_slots(
    p_resource_id      IN  NUMBER,
    p_day              IN  DATE,
    p_duration_minutes IN  NUMBER,
    o_count            OUT NUMBER,
    o_starts_utc       OUT jf_api.jf_types.t_vc2_tab,
    o_starts_local     OUT jf_api.jf_types.t_vc2_tab
  ) IS
    v_user   VARCHAR2(128);
    v_loc    NUMBER;
    v_tz     VARCHAR2(60);
    v_pid    NUMBER;
    v_rid    NUMBER;
    v_base   TIMESTAMP;
    v_next   TIMESTAMP;
    v_iv     INTERVAL DAY TO SECOND;
    v_n      PLS_INTEGER;
    v_idx    PLS_INTEGER := 0;
    v_day    DATE;
  BEGIN
    o_count := 0;
    v_pid := require_ctx('LIST_OPEN_SLOTS', TO_CHAR(p_resource_id), 'JFR_SCHED,JFR_COURT_CLERK,JFR_REGISTRY', 'Y', v_user, v_loc, v_tz);

    IF p_day IS NULL THEN
      RAISE_APPLICATION_ERROR(-20170, 'JF-SCH-002: A day is required');
    END IF;
    IF p_duration_minutes IS NULL OR p_duration_minutes != TRUNC(p_duration_minutes)
       OR p_duration_minutes < 5 OR p_duration_minutes > 480 THEN
      RAISE_APPLICATION_ERROR(-20170, 'JF-SCH-002: Duration must be a whole number of minutes from 5 to 480');
    END IF;

    BEGIN
      SELECT x.resource_id INTO v_rid
        FROM jf_data.jf_resource x
       WHERE x.resource_id = p_resource_id
         AND x.location_id = v_loc
         AND x.active_flag = 'Y';
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SCH-002', 'WS_RES_NOT_IN_LOC', 'RESOURCE', 'LIST_OPEN_SLOTS', TO_CHAR(p_resource_id));
    END;

    v_day := TRUNC(p_day);
    BEGIN
      SELECT CAST(FROM_TZ(CAST(v_day AS TIMESTAMP), v_tz) AT TIME ZONE 'UTC' AS TIMESTAMP),
             CAST(FROM_TZ(CAST(v_day + 1 AS TIMESTAMP), v_tz) AT TIME ZONE 'UTC' AS TIMESTAMP)
        INTO v_base, v_next
        FROM dual;
    EXCEPTION
      WHEN OTHERS THEN
        RAISE_APPLICATION_ERROR(-20170, 'JF-SCH-002: The day is not valid in the court time zone');
    END;
    v_iv := v_next - v_base;
    v_n  := LEAST(FLOOR((EXTRACT(DAY FROM v_iv) * 1440 + EXTRACT(HOUR FROM v_iv) * 60 + EXTRACT(MINUTE FROM v_iv)) / 30), 50);

    FOR r IN (
      SELECT s.start_ts
        FROM (SELECT v_base + NUMTODSINTERVAL((LEVEL - 1) * 30, 'MINUTE') AS start_ts
                FROM dual
             CONNECT BY LEVEL <= v_n) s
       WHERE EXISTS (
               SELECT 1 FROM jf_data.jf_resource_availability a
                WHERE a.resource_id = v_rid
                  AND a.availability_type = 'OPEN'
                  AND a.start_utc <= s.start_ts
                  AND a.end_utc >= s.start_ts + NUMTODSINTERVAL(p_duration_minutes, 'MINUTE'))
         AND NOT EXISTS (
               SELECT 1 FROM jf_data.jf_resource_availability a2
                WHERE a2.resource_id = v_rid
                  AND a2.availability_type IN ('BLACKOUT', 'MAINTENANCE', 'LEAVE')
                  AND a2.start_utc < s.start_ts + NUMTODSINTERVAL(p_duration_minutes, 'MINUTE')
                  AND a2.end_utc > s.start_ts)
         AND NOT EXISTS (
               SELECT 1 FROM jf_data.jf_hearing_booking b
                 JOIN jf_data.jf_booking_resource br ON br.booking_id = b.booking_id
                WHERE br.resource_id = v_rid
                  AND b.booking_status = 'ACTIVE'
                  AND b.start_utc < s.start_ts + NUMTODSINTERVAL(p_duration_minutes, 'MINUTE')
                  AND b.end_utc > s.start_ts)
         AND NOT EXISTS (
               SELECT 1 FROM jf_data.jf_holiday_calendar hc
                WHERE hc.location_id = v_loc
                  AND (hc.holiday_date = TRUNC(s.start_ts) OR hc.holiday_date = v_day))
       ORDER BY s.start_ts
       FETCH FIRST 48 ROWS ONLY
    ) LOOP
      v_idx := v_idx + 1;
      o_starts_utc(v_idx)   := TO_CHAR(r.start_ts, 'YYYY-MM-DD HH24:MI');
      o_starts_local(v_idx) := fmt_utc(r.start_ts, v_tz);
    END LOOP;
    o_count := v_idx;
  END list_open_slots;

  -- ------------------------------------------------------------------
  -- 9. Hearing detail
  -- ------------------------------------------------------------------
  PROCEDURE get_hearing_detail(
    p_hearing_id      IN  NUMBER,
    o_file_ref        OUT VARCHAR2,
    o_hearing_type    OUT VARCHAR2,
    o_status          OUT VARCHAR2,
    o_duration        OUT NUMBER,
    o_predecessor_id  OUT NUMBER,
    o_row_version     OUT NUMBER,
    o_booking_id      OUT NUMBER,
    o_booking_version OUT NUMBER,
    o_start_local     OUT VARCHAR2,
    o_end_local       OUT VARCHAR2,
    o_room_name       OUT VARCHAR2,
    o_outcome_code    OUT VARCHAR2,
    o_charge_count    OUT NUMBER
  ) IS
    v_user  VARCHAR2(128);
    v_loc   NUMBER;
    v_tz    VARCHAR2(60);
    v_pid   NUMBER;
    v_cfid  NUMBER;
    v_s     TIMESTAMP;
    v_e     TIMESTAMP;
    v_dtz   VARCHAR2(60);
  BEGIN
    v_pid := require_ctx('GET_HEARING_DETAIL', TO_CHAR(p_hearing_id), 'JFR_SCHED,JFR_COURT_CLERK,JFR_REGISTRY', 'Y', v_user, v_loc, v_tz);

    BEGIN
      SELECT f.court_file_ref, h.hearing_type, h.status, h.duration_minutes,
             h.predecessor_hearing_id, h.row_version, h.court_file_id
        INTO o_file_ref, o_hearing_type, o_status, o_duration,
             o_predecessor_id, o_row_version, v_cfid
        FROM jf_data.jf_hearing h
        JOIN jf_data.jf_court_file f ON f.court_file_id = h.court_file_id
       WHERE h.hearing_id = p_hearing_id
         AND h.location_id = v_loc;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-008', 'WS_HEARING_NOT_VISIBLE', 'HEARING', 'GET_HEARING_DETAIL', TO_CHAR(p_hearing_id));
    END;

    BEGIN
      SELECT b.booking_id, b.row_version, b.start_utc, b.end_utc, b.display_tz
        INTO o_booking_id, o_booking_version, v_s, v_e, v_dtz
        FROM jf_data.jf_hearing_booking b
       WHERE b.hearing_id = p_hearing_id
         AND b.booking_status = 'ACTIVE'
       ORDER BY b.booking_id DESC
       FETCH FIRST 1 ROWS ONLY;
      o_start_local := fmt_utc(v_s, NVL(v_dtz, v_tz));
      o_end_local   := fmt_utc(v_e, NVL(v_dtz, v_tz));
      SELECT SUBSTR(LISTAGG(rs.display_name, ', ' ON OVERFLOW TRUNCATE '...') WITHIN GROUP (ORDER BY rs.resource_id), 1, c_str_max)
        INTO o_room_name
        FROM jf_data.jf_booking_resource br
        JOIN jf_data.jf_resource rs ON rs.resource_id = br.resource_id
       WHERE br.booking_id = o_booking_id;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        o_booking_id      := NULL;
        o_booking_version := NULL;
        o_start_local     := NULL;
        o_end_local       := NULL;
        o_room_name       := NULL;
    END;

    BEGIN
      SELECT o.outcome_code INTO o_outcome_code
        FROM jf_data.jf_hearing_outcome o
       WHERE o.hearing_id = p_hearing_id
       ORDER BY o.outcome_id DESC
       FETCH FIRST 1 ROWS ONLY;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        o_outcome_code := NULL;
    END;

    SELECT COUNT(*) INTO o_charge_count
      FROM jf_data.jf_court_case_charge c
     WHERE c.court_file_id = v_cfid;
  END get_hearing_detail;

  -- ------------------------------------------------------------------
  -- 10. Hearing history
  -- ------------------------------------------------------------------
  PROCEDURE list_hearing_history(
    p_hearing_id IN  NUMBER,
    o_count      OUT NUMBER,
    o_when       OUT jf_api.jf_types.t_vc2_tab,
    o_action     OUT jf_api.jf_types.t_vc2_tab,
    o_actor      OUT jf_api.jf_types.t_vc2_tab,
    o_detail     OUT jf_api.jf_types.t_vc2_tab
  ) IS
    v_user VARCHAR2(128);
    v_loc  NUMBER;
    v_tz   VARCHAR2(60);
    v_pid  NUMBER;
    v_hid  NUMBER;
    v_idx  PLS_INTEGER := 0;
  BEGIN
    o_count := 0;
    v_pid := require_ctx('LIST_HEARING_HISTORY', TO_CHAR(p_hearing_id), 'JFR_SCHED,JFR_COURT_CLERK,JFR_REGISTRY', 'Y', v_user, v_loc, v_tz);

    BEGIN
      SELECT h.hearing_id INTO v_hid
        FROM jf_data.jf_hearing h
        JOIN jf_data.jf_court_file f ON f.court_file_id = h.court_file_id
       WHERE h.hearing_id = p_hearing_id
         AND h.location_id = v_loc;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-008', 'WS_HEARING_NOT_VISIBLE', 'HEARING', 'LIST_HEARING_HISTORY', TO_CHAR(p_hearing_id));
    END;

    FOR r IN (
      SELECT t.ts, t.action_code, p.display_name AS actor_name, t.detail_text
        FROM (
          SELECT sh.created_at AS ts, sh.sched_hist_id AS seq_no, 1 AS src,
                 sh.action_code AS action_code, sh.actor_principal_id AS actor_id,
                 sh.reason_text AS detail_text
            FROM jf_data.jf_hearing_schedule_history sh
           WHERE sh.hearing_id = v_hid
          UNION ALL
          SELECT ho.recorded_at, ho.outcome_id, 2,
                 'OUTCOME ' || ho.outcome_code, ho.recorded_by,
                 'source ' || ho.source_ref
            FROM jf_data.jf_hearing_outcome ho
           WHERE ho.hearing_id = v_hid
        ) t
        LEFT JOIN jf_sec.jf_app_principal p ON p.principal_id = t.actor_id
       ORDER BY t.ts, t.src, t.seq_no
    ) LOOP
      v_idx := v_idx + 1;
      o_when(v_idx)   := fmt_db(r.ts, v_tz);
      o_action(v_idx) := clip(r.action_code);
      o_actor(v_idx)  := clip(NVL(r.actor_name, 'UNKNOWN'));
      o_detail(v_idx) := clip(NVL(r.detail_text, '-'));
    END LOOP;
    o_count := v_idx;
  END list_hearing_history;

  -- ------------------------------------------------------------------
  -- 11. Documents page
  -- ------------------------------------------------------------------
  PROCEDURE list_documents_page(
    p_page         IN  NUMBER,
    p_page_size    IN  NUMBER,
    o_total        OUT NUMBER,
    o_count        OUT NUMBER,
    o_doc_ids      OUT jf_api.jf_types.t_num_tab,
    o_corr_ids     OUT jf_api.jf_types.t_vc2_tab,
    o_categories   OUT jf_api.jf_types.t_vc2_tab,
    o_tiers        OUT jf_api.jf_types.t_vc2_tab,
    o_active_vers  OUT jf_api.jf_types.t_num_tab,
    o_names        OUT jf_api.jf_types.t_vc2_tab,
    o_sizes        OUT jf_api.jf_types.t_num_tab,
    o_uploaded_at  OUT jf_api.jf_types.t_vc2_tab,
    o_row_versions OUT jf_api.jf_types.t_num_tab
  ) IS
    v_user   VARCHAR2(128);
    v_loc    NUMBER;
    v_tz     VARCHAR2(60);
    v_pid    NUMBER;
    v_size   PLS_INTEGER;
    v_offset PLS_INTEGER;
    v_idx    PLS_INTEGER := 0;
  BEGIN
    o_total := 0;
    o_count := 0;
    v_pid := require_ctx('LIST_DOCUMENTS', NULL, 'JFR_POLICE,JFR_POLICE_SUP,JFR_COUNSEL,JFR_CROWN_SUP', 'N', v_user, v_loc, v_tz);
    norm_page(p_page, p_page_size, v_size, v_offset);

    SELECT COUNT(*) INTO o_total
      FROM jf_data.jf_document d;

    FOR r IN (
      SELECT d.document_id, d.correlation_id, d.category, d.sensitivity_tier, d.active_version_no,
             d.row_version, v.sanitized_name, v.byte_size, v.uploaded_at
        FROM jf_data.jf_document d
        LEFT JOIN jf_data.jf_document_version v
          ON v.document_id = d.document_id
         AND v.version_no = d.active_version_no
       ORDER BY d.document_id DESC
      OFFSET v_offset ROWS FETCH NEXT v_size ROWS ONLY
    ) LOOP
      v_idx := v_idx + 1;
      o_doc_ids(v_idx)      := r.document_id;
      o_corr_ids(v_idx)     := r.correlation_id;
      o_categories(v_idx)   := r.category;
      o_tiers(v_idx)        := r.sensitivity_tier;
      o_active_vers(v_idx)  := r.active_version_no;
      o_names(v_idx)        := clip(NVL(r.sanitized_name, '-'));
      o_sizes(v_idx)        := r.byte_size;
      o_uploaded_at(v_idx)  := fmt_db(r.uploaded_at, 'UTC');
      o_row_versions(v_idx) := r.row_version;
    END LOOP;
    o_count := v_idx;
  END list_documents_page;

  -- ------------------------------------------------------------------
  -- 12. Document versions
  -- ------------------------------------------------------------------
  PROCEDURE list_document_versions(
    p_document_id IN  NUMBER,
    o_count       OUT NUMBER,
    o_ver_nos     OUT jf_api.jf_types.t_num_tab,
    o_names       OUT jf_api.jf_types.t_vc2_tab,
    o_mimes       OUT jf_api.jf_types.t_vc2_tab,
    o_sizes       OUT jf_api.jf_types.t_num_tab,
    o_sha_short   OUT jf_api.jf_types.t_vc2_tab,
    o_uploaded_by OUT jf_api.jf_types.t_vc2_tab,
    o_uploaded_at OUT jf_api.jf_types.t_vc2_tab
  ) IS
    v_user VARCHAR2(128);
    v_loc  NUMBER;
    v_tz   VARCHAR2(60);
    v_pid  NUMBER;
    v_did  NUMBER;
    v_tier VARCHAR2(4);
    v_corr VARCHAR2(60);
    v_idx  PLS_INTEGER := 0;
  BEGIN
    o_count := 0;
    v_pid := require_ctx('LIST_DOCUMENT_VERSIONS', TO_CHAR(p_document_id), 'JFR_POLICE,JFR_POLICE_SUP,JFR_COUNSEL,JFR_CROWN_SUP', 'N', v_user, v_loc, v_tz);

    BEGIN
      SELECT d.document_id, d.sensitivity_tier, d.correlation_id
        INTO v_did, v_tier, v_corr
        FROM jf_data.jf_document d
       WHERE d.document_id = p_document_id;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-008', 'WS_DOC_NOT_VISIBLE', 'DOCUMENT', 'LIST_DOCUMENT_VERSIONS', TO_CHAR(p_document_id));
    END;
    IF v_tier = 'P4' AND jf_sec.jf_sec_pkg.can_access_p4_sealed(v_pid, v_corr) != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-005', 'WS_DOC_P4_DENIED', 'DOCUMENT', 'LIST_DOCUMENT_VERSIONS', v_corr);
    END IF;

    FOR r IN (
      SELECT v.version_no, v.sanitized_name, v.mime_type, v.byte_size, v.content_sha256,
             p.display_name AS uploader, v.uploaded_at
        FROM jf_data.jf_document_version v
        LEFT JOIN jf_sec.jf_app_principal p ON p.principal_id = v.uploaded_by
       WHERE v.document_id = v_did
       ORDER BY v.version_no DESC
    ) LOOP
      v_idx := v_idx + 1;
      o_ver_nos(v_idx)     := r.version_no;
      o_names(v_idx)       := clip(r.sanitized_name);
      o_mimes(v_idx)       := r.mime_type;
      o_sizes(v_idx)       := r.byte_size;
      o_sha_short(v_idx)   := SUBSTR(r.content_sha256, 1, 16);
      o_uploaded_by(v_idx) := clip(NVL(r.uploader, 'UNKNOWN'));
      o_uploaded_at(v_idx) := fmt_db(r.uploaded_at, 'UTC');
    END LOOP;
    o_count := v_idx;
  END list_document_versions;

  -- ------------------------------------------------------------------
  -- 13. Create document
  -- ------------------------------------------------------------------
  PROCEDURE create_document(
    p_correlation_id IN  VARCHAR2,
    p_category       IN  VARCHAR2,
    p_file_name      IN  VARCHAR2,
    p_mime_type      IN  VARCHAR2,
    p_text_content   IN  VARCHAR2,
    o_document_id    OUT NUMBER,
    o_doc_ver_id     OUT NUMBER
  ) IS
    v_user   VARCHAR2(128);
    v_loc    NUMBER;
    v_tz     VARCHAR2(60);
    v_pid    NUMBER;
    v_corr   VARCHAR2(60) := TRIM(p_correlation_id);
    v_cat    VARCHAR2(40) := UPPER(TRIM(p_category));
    v_reg    NUMBER;
    v_unit   NUMBER;
    v_tier   VARCHAR2(4);
    v_ctx    VARCHAR2(30);
    v_case   NUMBER;
    v_found  BOOLEAN := FALSE;
    v_blob   BLOB;
    v_raw    RAW(32767);
    v_sha    VARCHAR2(64);
  BEGIN
    SAVEPOINT sp_ws_create_doc;
    v_pid := require_ctx('CREATE_DOCUMENT', v_corr, 'JFR_POLICE,JFR_POLICE_SUP,JFR_COUNSEL,JFR_CROWN_SUP', 'N', v_user, v_loc, v_tz);

    IF v_corr IS NULL OR v_cat IS NULL OR NOT REGEXP_LIKE(v_cat, '^[A-Z0-9_]{1,40}$') THEN
      RAISE_APPLICATION_ERROR(-20170, 'JF-DOC-001: Correlation id and a simple category code are required');
    END IF;
    IF p_text_content IS NULL OR LENGTH(p_text_content) = 0 THEN
      RAISE_APPLICATION_ERROR(-20170, 'JF-DOC-001: Document content is required');
    END IF;

    -- Police: the parent is an investigation inside the caller's own unit (VPD scoped); sealed P4 parents are refused.
    IF jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_POLICE') = 'Y'
       OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_POLICE_SUP') = 'Y' THEN
      BEGIN
        SELECT i.region_id, i.org_unit_id, i.sensitivity_tier
          INTO v_reg, v_unit, v_tier
          FROM jf_data.jf_police_investigation i
         WHERE i.correlation_id = v_corr
         FETCH FIRST 1 ROWS ONLY;
        IF v_tier != 'P4' THEN
          v_ctx   := 'POLICE';
          v_found := TRUE;
        END IF;
      EXCEPTION
        WHEN NO_DATA_FOUND THEN
          NULL;
      END;
    END IF;

    -- Crown: the parent is a prosecution case the caller can see (assignment, region supervisor, or sealed grant).
    IF NOT v_found
       AND (jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_COUNSEL') = 'Y'
            OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_CROWN_SUP') = 'Y') THEN
      BEGIN
        SELECT c.case_id, c.region_id, c.sensitivity_tier
          INTO v_case, v_reg, v_tier
          FROM jf_data.jf_prosecution_case c
         WHERE c.correlation_id = v_corr;
        v_unit := NULL;
        IF v_tier = 'P4' THEN
          IF jf_sec.jf_sec_pkg.can_access_p4_sealed(v_pid, v_corr) = 'Y' THEN
            v_ctx   := 'CROWN';
            v_found := TRUE;
          END IF;
        ELSIF v_tier = 'P3' THEN
          IF jf_sec.jf_sec_pkg.can_access_p3_crown(v_pid, v_case) = 'Y' THEN
            v_ctx   := 'CROWN';
            v_found := TRUE;
          END IF;
        ELSE
          v_ctx   := 'CROWN';
          v_found := TRUE;
        END IF;
      EXCEPTION
        WHEN NO_DATA_FOUND THEN
          NULL;
      END;
    END IF;

    IF NOT v_found THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-008', 'WS_CREATE_DOC_PARENT_DENIED', 'DOCUMENT', 'CREATE_DOCUMENT', v_corr);
    END IF;

    INSERT INTO jf_data.jf_document (
      correlation_id, region_id, org_unit_id, owner_context, category, sensitivity_tier, active_version_no
    ) VALUES (
      v_corr, v_reg, v_unit, v_ctx, v_cat, v_tier, 0
    )
    RETURNING document_id INTO o_document_id;

    v_raw := UTL_RAW.CAST_TO_RAW(p_text_content);
    DBMS_LOB.CREATETEMPORARY(v_blob, TRUE);
    DBMS_LOB.WRITEAPPEND(v_blob, UTL_RAW.LENGTH(v_raw), v_raw);

    jf_api.jf_document_api.register_document_version(
      o_document_id, p_file_name, p_mime_type, v_blob, o_doc_ver_id, v_sha
    );

    DBMS_LOB.FREETEMPORARY(v_blob);

    jf_sec.jf_sec_pkg.log_business_audit(
      v_corr, v_pid, v_user, 'CREATE_DOCUMENT', 'ALLOW', 'JF-DOC-001',
      'document_id=' || o_document_id || ';version_id=' || o_doc_ver_id
    );
  EXCEPTION
    WHEN OTHERS THEN
      IF v_blob IS NOT NULL THEN
        IF DBMS_LOB.ISTEMPORARY(v_blob) = 1 THEN
          DBMS_LOB.FREETEMPORARY(v_blob);
        END IF;
      END IF;
      ROLLBACK TO sp_ws_create_doc;
      RAISE;
  END create_document;

  -- ------------------------------------------------------------------
  -- 14. Holds
  -- ------------------------------------------------------------------
  PROCEDURE list_holds_page(
    p_page         IN  NUMBER,
    p_page_size    IN  NUMBER,
    o_total        OUT NUMBER,
    o_count        OUT NUMBER,
    o_hold_ids     OUT jf_api.jf_types.t_num_tab,
    o_entity_refs  OUT jf_api.jf_types.t_vc2_tab,
    o_reasons      OUT jf_api.jf_types.t_vc2_tab,
    o_statuses     OUT jf_api.jf_types.t_vc2_tab,
    o_created_at   OUT jf_api.jf_types.t_vc2_tab,
    o_row_versions OUT jf_api.jf_types.t_num_tab
  ) IS
    v_user   VARCHAR2(128);
    v_loc    NUMBER;
    v_tz     VARCHAR2(60);
    v_pid    NUMBER;
    v_size   PLS_INTEGER;
    v_offset PLS_INTEGER;
    v_idx    PLS_INTEGER := 0;
  BEGIN
    o_total := 0;
    o_count := 0;
    v_pid := require_ctx('LIST_HOLDS', NULL, 'JFR_RECORDS,JFR_RECORDS_APPROVER', 'N', v_user, v_loc, v_tz);
    norm_page(p_page, p_page_size, v_size, v_offset);

    SELECT COUNT(*) INTO o_total FROM jf_data.jf_record_hold h;

    FOR r IN (
      SELECT h.hold_id, h.domain_entity_ref, h.hold_reason, h.status, h.created_at, h.row_version
        FROM jf_data.jf_record_hold h
       ORDER BY h.hold_id DESC
      OFFSET v_offset ROWS FETCH NEXT v_size ROWS ONLY
    ) LOOP
      v_idx := v_idx + 1;
      o_hold_ids(v_idx)     := r.hold_id;
      o_entity_refs(v_idx)  := clip(r.domain_entity_ref);
      o_reasons(v_idx)      := clip(r.hold_reason);
      o_statuses(v_idx)     := r.status;
      o_created_at(v_idx)   := fmt_db(r.created_at, 'UTC');
      o_row_versions(v_idx) := r.row_version;
    END LOOP;
    o_count := v_idx;
  END list_holds_page;

  -- ------------------------------------------------------------------
  -- 15. Retention reviews
  -- ------------------------------------------------------------------
  PROCEDURE list_retention_reviews_page(
    p_page           IN  NUMBER,
    p_page_size      IN  NUMBER,
    o_total          OUT NUMBER,
    o_count          OUT NUMBER,
    o_review_ids     OUT jf_api.jf_types.t_num_tab,
    o_corr_ids       OUT jf_api.jf_types.t_vc2_tab,
    o_statuses       OUT jf_api.jf_types.t_vc2_tab,
    o_eligible_dates OUT jf_api.jf_types.t_vc2_tab,
    o_dry_run        OUT jf_api.jf_types.t_vc2_tab,
    o_row_versions   OUT jf_api.jf_types.t_num_tab
  ) IS
    v_user   VARCHAR2(128);
    v_loc    NUMBER;
    v_tz     VARCHAR2(60);
    v_pid    NUMBER;
    v_size   PLS_INTEGER;
    v_offset PLS_INTEGER;
    v_idx    PLS_INTEGER := 0;
  BEGIN
    o_total := 0;
    o_count := 0;
    v_pid := require_ctx('LIST_RETENTION_REVIEWS', NULL, 'JFR_RECORDS,JFR_RECORDS_APPROVER', 'N', v_user, v_loc, v_tz);
    norm_page(p_page, p_page_size, v_size, v_offset);

    SELECT COUNT(*) INTO o_total FROM jf_data.jf_retention_review r;

    FOR r IN (
      SELECT x.retention_review_id, x.correlation_id, x.status, x.eligible_date, x.dry_run_flag, x.row_version
        FROM jf_data.jf_retention_review x
       ORDER BY x.retention_review_id DESC
      OFFSET v_offset ROWS FETCH NEXT v_size ROWS ONLY
    ) LOOP
      v_idx := v_idx + 1;
      o_review_ids(v_idx)     := r.retention_review_id;
      o_corr_ids(v_idx)       := r.correlation_id;
      o_statuses(v_idx)       := r.status;
      o_eligible_dates(v_idx) := TO_CHAR(r.eligible_date, 'YYYY-MM-DD');
      o_dry_run(v_idx)        := r.dry_run_flag;
      o_row_versions(v_idx)   := r.row_version;
    END LOOP;
    o_count := v_idx;
  END list_retention_reviews_page;

  -- ------------------------------------------------------------------
  -- 16. Access requests
  -- ------------------------------------------------------------------
  PROCEDURE list_access_requests_page(
    p_page         IN  NUMBER,
    p_page_size    IN  NUMBER,
    o_total        OUT NUMBER,
    o_count        OUT NUMBER,
    o_request_ids  OUT jf_api.jf_types.t_num_tab,
    o_principals   OUT jf_api.jf_types.t_vc2_tab,
    o_roles        OUT jf_api.jf_types.t_vc2_tab,
    o_scopes       OUT jf_api.jf_types.t_vc2_tab,
    o_statuses     OUT jf_api.jf_types.t_vc2_tab,
    o_requested_by OUT jf_api.jf_types.t_vc2_tab,
    o_row_versions OUT jf_api.jf_types.t_num_tab
  ) IS
    v_user   VARCHAR2(128);
    v_loc    NUMBER;
    v_tz     VARCHAR2(60);
    v_pid    NUMBER;
    v_size   PLS_INTEGER;
    v_offset PLS_INTEGER;
    v_idx    PLS_INTEGER := 0;
  BEGIN
    o_total := 0;
    o_count := 0;
    v_pid := require_ctx('LIST_ACCESS_REQUESTS', NULL, 'JFR_ACCESS_ADMIN', 'N', v_user, v_loc, v_tz);
    norm_page(p_page, p_page_size, v_size, v_offset);

    SELECT COUNT(*) INTO o_total FROM jf_sec.jf_access_request q;

    FOR r IN (
      SELECT q.request_id, tp.display_name AS target_name, q.role_code, q.target_scope, q.status,
             rp.display_name AS requester_name, q.row_version
        FROM jf_sec.jf_access_request q
        JOIN jf_sec.jf_app_principal tp ON tp.principal_id = q.principal_id
        JOIN jf_sec.jf_app_principal rp ON rp.principal_id = q.requested_by
       ORDER BY q.request_id DESC
      OFFSET v_offset ROWS FETCH NEXT v_size ROWS ONLY
    ) LOOP
      v_idx := v_idx + 1;
      o_request_ids(v_idx)  := r.request_id;
      o_principals(v_idx)   := clip(r.target_name);
      o_roles(v_idx)        := r.role_code;
      o_scopes(v_idx)       := clip(r.target_scope);
      o_statuses(v_idx)     := r.status;
      o_requested_by(v_idx) := clip(r.requester_name);
      o_row_versions(v_idx) := r.row_version;
    END LOOP;
    o_count := v_idx;
  END list_access_requests_page;

  -- ------------------------------------------------------------------
  -- 17. Case grants
  -- ------------------------------------------------------------------
  PROCEDURE list_case_grants_page(
    p_page          IN  NUMBER,
    p_page_size     IN  NUMBER,
    o_total         OUT NUMBER,
    o_count         OUT NUMBER,
    o_grant_ids     OUT jf_api.jf_types.t_num_tab,
    o_principals    OUT jf_api.jf_types.t_vc2_tab,
    o_scope_classes OUT jf_api.jf_types.t_vc2_tab,
    o_tiers         OUT jf_api.jf_types.t_vc2_tab,
    o_valid_until   OUT jf_api.jf_types.t_vc2_tab,
    o_state         OUT jf_api.jf_types.t_vc2_tab
  ) IS
    v_user   VARCHAR2(128);
    v_loc    NUMBER;
    v_tz     VARCHAR2(60);
    v_pid    NUMBER;
    v_size   PLS_INTEGER;
    v_offset PLS_INTEGER;
    v_idx    PLS_INTEGER := 0;
  BEGIN
    o_total := 0;
    o_count := 0;
    v_pid := require_ctx('LIST_CASE_GRANTS', NULL, 'JFR_ACCESS_ADMIN', 'N', v_user, v_loc, v_tz);
    norm_page(p_page, p_page_size, v_size, v_offset);

    SELECT COUNT(*) INTO o_total FROM jf_sec.jf_case_access_grant g;

    FOR r IN (
      SELECT g.grant_id, p.display_name, g.scope_class, g.sensitivity_tier, g.valid_until,
             CASE
               WHEN g.revoked_at IS NOT NULL THEN 'REVOKED'
               WHEN g.valid_until <= SYSTIMESTAMP THEN 'EXPIRED'
               ELSE 'ACTIVE'
             END AS grant_state
        FROM jf_sec.jf_case_access_grant g
        JOIN jf_sec.jf_app_principal p ON p.principal_id = g.principal_id
       ORDER BY g.grant_id DESC
      OFFSET v_offset ROWS FETCH NEXT v_size ROWS ONLY
    ) LOOP
      v_idx := v_idx + 1;
      o_grant_ids(v_idx)     := r.grant_id;
      o_principals(v_idx)    := clip(r.display_name);
      o_scope_classes(v_idx) := r.scope_class;
      o_tiers(v_idx)         := r.sensitivity_tier;
      o_valid_until(v_idx)   := fmt_db(r.valid_until, 'UTC');
      o_state(v_idx)         := r.grant_state;
    END LOOP;
    o_count := v_idx;
  END list_case_grants_page;

  -- ------------------------------------------------------------------
  -- 18. Memberships
  -- ------------------------------------------------------------------
  PROCEDURE list_memberships_page(
    p_page           IN  NUMBER,
    p_page_size      IN  NUMBER,
    o_total          OUT NUMBER,
    o_count          OUT NUMBER,
    o_membership_ids OUT jf_api.jf_types.t_num_tab,
    o_principals     OUT jf_api.jf_types.t_vc2_tab,
    o_roles          OUT jf_api.jf_types.t_vc2_tab,
    o_regions        OUT jf_api.jf_types.t_vc2_tab,
    o_locations      OUT jf_api.jf_types.t_vc2_tab,
    o_active         OUT jf_api.jf_types.t_vc2_tab
  ) IS
    v_user   VARCHAR2(128);
    v_loc    NUMBER;
    v_tz     VARCHAR2(60);
    v_pid    NUMBER;
    v_size   PLS_INTEGER;
    v_offset PLS_INTEGER;
    v_idx    PLS_INTEGER := 0;
  BEGIN
    o_total := 0;
    o_count := 0;
    v_pid := require_ctx('LIST_MEMBERSHIPS', NULL, 'JFR_ACCESS_ADMIN', 'N', v_user, v_loc, v_tz);
    norm_page(p_page, p_page_size, v_size, v_offset);

    SELECT COUNT(*) INTO o_total FROM jf_sec.jf_membership m;

    FOR r IN (
      SELECT m.membership_id, p.display_name, m.role_code, m.region_code, m.location_code,
             CASE
               WHEN m.active_flag = 'Y'
                AND m.effective_from <= SYSTIMESTAMP
                AND (m.effective_to IS NULL OR m.effective_to > SYSTIMESTAMP) THEN 'Y'
               ELSE 'N'
             END AS is_active
        FROM jf_sec.jf_membership m
        JOIN jf_sec.jf_app_principal p ON p.principal_id = m.principal_id
       ORDER BY m.membership_id
      OFFSET v_offset ROWS FETCH NEXT v_size ROWS ONLY
    ) LOOP
      v_idx := v_idx + 1;
      o_membership_ids(v_idx) := r.membership_id;
      o_principals(v_idx)     := clip(r.display_name);
      o_roles(v_idx)          := r.role_code;
      o_regions(v_idx)        := r.region_code;
      o_locations(v_idx)      := NVL(r.location_code, '-');
      o_active(v_idx)         := r.is_active;
    END LOOP;
    o_count := v_idx;
  END list_memberships_page;

  -- ------------------------------------------------------------------
  -- 19. Principals LOV
  -- ------------------------------------------------------------------
  PROCEDURE list_principals(
    o_count         OUT NUMBER,
    o_principal_ids OUT jf_api.jf_types.t_num_tab,
    o_names         OUT jf_api.jf_types.t_vc2_tab,
    o_usernames     OUT jf_api.jf_types.t_vc2_tab
  ) IS
    v_user VARCHAR2(128);
    v_loc  NUMBER;
    v_tz   VARCHAR2(60);
    v_pid  NUMBER;
    v_idx  PLS_INTEGER := 0;
  BEGIN
    o_count := 0;
    v_pid := require_ctx('LIST_PRINCIPALS', NULL, 'JFR_ACCESS_ADMIN', 'N', v_user, v_loc, v_tz);

    FOR r IN (
      SELECT p.principal_id, p.display_name, p.db_username
        FROM jf_sec.jf_app_principal p
       WHERE p.active_flag = 'Y'
       ORDER BY p.display_name, p.principal_id
       FETCH FIRST 200 ROWS ONLY
    ) LOOP
      v_idx := v_idx + 1;
      o_principal_ids(v_idx) := r.principal_id;
      o_names(v_idx)         := clip(r.display_name);
      o_usernames(v_idx)     := clip(r.db_username);
    END LOOP;
    o_count := v_idx;
  END list_principals;

  -- ------------------------------------------------------------------
  -- 20. Audit events (safe_detail is deliberately never returned:
  --     JF_SEC_PKG.LOG_BUSINESS_AUDIT accepts free text from any JF_API caller, so no
  --     structural guarantee keeps case content, names or contact data out of it)
  -- ------------------------------------------------------------------
  PROCEDURE list_audit_events_page(
    p_page        IN  NUMBER,
    p_page_size   IN  NUMBER,
    o_total       OUT NUMBER,
    o_count       OUT NUMBER,
    o_audit_ids   OUT jf_api.jf_types.t_num_tab,
    o_when        OUT jf_api.jf_types.t_vc2_tab,
    o_actors      OUT jf_api.jf_types.t_vc2_tab,
    o_operations  OUT jf_api.jf_types.t_vc2_tab,
    o_outcomes    OUT jf_api.jf_types.t_vc2_tab,
    o_rule_ids    OUT jf_api.jf_types.t_vc2_tab,
    o_details     OUT jf_api.jf_types.t_vc2_tab
  ) IS
    v_user   VARCHAR2(128);
    v_loc    NUMBER;
    v_tz     VARCHAR2(60);
    v_pid    NUMBER;
    v_size   PLS_INTEGER;
    v_offset PLS_INTEGER;
    v_idx    PLS_INTEGER := 0;
  BEGIN
    o_total := 0;
    o_count := 0;
    v_pid := require_ctx('LIST_AUDIT_EVENTS', NULL, 'JFR_AUDIT', 'N', v_user, v_loc, v_tz);
    norm_page(p_page, p_page_size, v_size, v_offset);

    SELECT COUNT(*) INTO o_total FROM jf_sec.jf_business_audit_event a;

    FOR r IN (
      SELECT a.audit_id, a.created_at, a.actor_username, a.operation_code, a.outcome_code, a.rule_id
        FROM jf_sec.jf_business_audit_event a
       ORDER BY a.audit_id DESC
      OFFSET v_offset ROWS FETCH NEXT v_size ROWS ONLY
    ) LOOP
      v_idx := v_idx + 1;
      o_audit_ids(v_idx)  := r.audit_id;
      o_when(v_idx)       := fmt_db(r.created_at, 'UTC');
      o_actors(v_idx)     := clip(r.actor_username);
      o_operations(v_idx) := clip(r.operation_code);
      o_outcomes(v_idx)   := r.outcome_code;
      o_rule_ids(v_idx)   := NVL(r.rule_id, 'JF-SEC-014');
      o_details(v_idx)    := '-';
    END LOOP;
    o_count := v_idx;
  END list_audit_events_page;

  -- ------------------------------------------------------------------
  -- 21. Report catalogue (the six codes JF_REPORT_API.CREATE_JOB accepts)
  -- ------------------------------------------------------------------
  PROCEDURE list_report_catalogue(
    o_count  OUT NUMBER,
    o_codes  OUT jf_api.jf_types.t_vc2_tab,
    o_titles OUT jf_api.jf_types.t_vc2_tab,
    o_scopes OUT jf_api.jf_types.t_vc2_tab
  ) IS
    v_user  VARCHAR2(128);
    v_loc   NUMBER;
    v_tz    VARCHAR2(60);
    v_pid   NUMBER;
    v_scope VARCHAR2(60);
    TYPE t_codes IS VARRAY(6) OF VARCHAR2(50);
    v_list  t_codes := t_codes('QUEUE_AGING', 'CROWN_PIPELINE', 'DAILY_DOCKET', 'ROOM_UTILIZATION', 'CASE_AUDIT_HISTORY', 'RECORDS_RETENTION');
  BEGIN
    o_count := 0;
    v_pid := require_ctx(
      'LIST_REPORT_CATALOGUE', NULL,
      'JFR_POLICE,JFR_POLICE_SUP,JFR_INTAKE,JFR_COUNSEL,JFR_CROWN_SUP,JFR_REGISTRY,JFR_SCHED,JFR_COURT_CLERK,JFR_RECORDS,JFR_RECORDS_APPROVER,JFR_AUDIT',
      'N', v_user, v_loc, v_tz);
    v_scope := 'SCOPE=' || NVL(jf_sec.jf_sec_pkg.get_principal_region(v_pid), 'NONE');

    FOR i IN 1 .. v_list.COUNT LOOP
      o_codes(i)  := v_list(i);
      o_titles(i) := v_list(i);
      o_scopes(i) := v_scope;
    END LOOP;
    o_count := v_list.COUNT;
  END list_report_catalogue;

  -- ------------------------------------------------------------------
  -- 22. The caller's own report jobs
  -- ------------------------------------------------------------------
  PROCEDURE list_my_report_jobs(
    p_page        IN  NUMBER,
    p_page_size   IN  NUMBER,
    o_total       OUT NUMBER,
    o_count       OUT NUMBER,
    o_job_ids     OUT jf_api.jf_types.t_num_tab,
    o_codes       OUT jf_api.jf_types.t_vc2_tab,
    o_statuses    OUT jf_api.jf_types.t_vc2_tab,
    o_created_at  OUT jf_api.jf_types.t_vc2_tab,
    o_expires_at  OUT jf_api.jf_types.t_vc2_tab,
    o_row_counts  OUT jf_api.jf_types.t_num_tab
  ) IS
    v_user   VARCHAR2(128);
    v_loc    NUMBER;
    v_tz     VARCHAR2(60);
    v_pid    NUMBER;
    v_size   PLS_INTEGER;
    v_offset PLS_INTEGER;
    v_idx    PLS_INTEGER := 0;
    v_rows   VARCHAR2(40);
  BEGIN
    o_total := 0;
    o_count := 0;
    v_pid := require_ctx(
      'LIST_MY_REPORT_JOBS', NULL,
      'JFR_POLICE,JFR_POLICE_SUP,JFR_INTAKE,JFR_COUNSEL,JFR_CROWN_SUP,JFR_REGISTRY,JFR_SCHED,JFR_COURT_CLERK,JFR_RECORDS,JFR_RECORDS_APPROVER,JFR_AUDIT',
      'N', v_user, v_loc, v_tz);
    norm_page(p_page, p_page_size, v_size, v_offset);

    SELECT COUNT(*) INTO o_total
      FROM jf_data.jf_report_job j
     WHERE j.requester_principal_id = v_pid;

    FOR r IN (
      SELECT j.job_id, j.report_code, j.status, j.created_at, j.expires_at,
             REGEXP_SUBSTR(j.scope_snapshot, '(^|\|)ROWS=([0-9]+)', 1, 1, NULL, 2) AS row_txt
        FROM jf_data.jf_report_job j
       WHERE j.requester_principal_id = v_pid
       ORDER BY j.job_id DESC
      OFFSET v_offset ROWS FETCH NEXT v_size ROWS ONLY
    ) LOOP
      v_idx := v_idx + 1;
      o_job_ids(v_idx)    := r.job_id;
      o_codes(v_idx)      := r.report_code;
      IF r.status IN ('PENDING', 'CLAIMED') AND r.expires_at <= SYSTIMESTAMP THEN
        o_statuses(v_idx) := 'EXPIRED';
      ELSE
        o_statuses(v_idx) := r.status;
      END IF;
      o_created_at(v_idx) := fmt_db(r.created_at, 'UTC');
      o_expires_at(v_idx) := fmt_db(r.expires_at, 'UTC');
      v_rows := r.row_txt;
      IF v_rows IS NULL THEN
        o_row_counts(v_idx) := NULL;
      ELSE
        o_row_counts(v_idx) := TO_NUMBER(v_rows);
      END IF;
    END LOOP;
    o_count := v_idx;
  END list_my_report_jobs;

END jf_workspace_api;
/

-- =========================================================================
-- Grants: EXECUTE only, to the same application roles as 09_api_grants.sql (no PUBLIC, no table grants).
-- JFR_REPORT_WORKER receives nothing (JF-SEC-011).
-- JFR_ACCESS_ADMIN also needs JF_TYPES to declare the array types the access-admin procedures return.
-- =========================================================================

GRANT EXECUTE ON jf_api.jf_types         TO jfr_access_admin;

GRANT EXECUTE ON jf_api.jf_workspace_api TO jfr_police, jfr_police_sup;
GRANT EXECUTE ON jf_api.jf_workspace_api TO jfr_intake;
GRANT EXECUTE ON jf_api.jf_workspace_api TO jfr_counsel, jfr_crown_sup;
GRANT EXECUTE ON jf_api.jf_workspace_api TO jfr_registry, jfr_sched, jfr_court_clerk;
GRANT EXECUTE ON jf_api.jf_workspace_api TO jfr_records, jfr_records_approver;
GRANT EXECUTE ON jf_api.jf_workspace_api TO jfr_audit;
GRANT EXECUTE ON jf_api.jf_workspace_api TO jfr_access_admin;
GRANT EXECUTE ON jf_api.jf_workspace_api TO jf_build;
