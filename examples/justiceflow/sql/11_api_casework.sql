-- JusticeFlow Wave 6 Casework API: Police RCC and Crown assessment read projections, party registration.
-- Run as DB_USER (admin) AFTER 10_api_workspace.sql.
-- Strict invariants:
--   JF-SEC-001: ZERO base-table grants to runtime roles or users (EXECUTE on the package only).
--   JF-SEC-002: Identity derived exclusively from SESSION_USER; no actor parameter.
--   JF-SEC-004: Uniform ORA-20100 for unknown, cross-scope and unauthorised probes.
--   JF-SEC-005: No assessment restricted_notes and no contact data is ever returned.
--   JF-TXN-001: NO COMMIT or ROLLBACK inside the package (SAVEPOINT / ROLLBACK TO only).
--   Pure ASCII only. No inline comments after semicolons.
-- Error code used for caller input mistakes: -20170 (missing or invalid input).
-- Time strings: 'YYYY-MM-DD HH24:MI UTC'. Police and Crown principals have no court location, so UTC is used.
-- Row security: the VPD guarded tables (police investigation and report, prosecution case, document) are read
-- directly so the policies apply to the calling session, and every procedure also checks role and scope itself.

-- REGISTER_PARTY is the only writer of JF_PARTY; JF_API (the definer schema, not a runtime role) needs INSERT and UPDATE.
GRANT INSERT, UPDATE ON jf_data.jf_party TO jf_api;

CREATE OR REPLACE PACKAGE jf_api.jf_casework_api AUTHID DEFINER AS

  -- ===== Police (JFR_POLICE, JFR_POLICE_SUP) =====

  -- 1. Investigations of the caller's unit with the latest RCC of each
  PROCEDURE list_my_investigations_page(
    p_page            IN  NUMBER,
    p_page_size       IN  NUMBER,
    o_total           OUT NUMBER,
    o_count           OUT NUMBER,
    o_inv_ids         OUT jf_api.jf_types.t_num_tab,
    o_refs            OUT jf_api.jf_types.t_vc2_tab,
    o_titles          OUT jf_api.jf_types.t_vc2_tab,
    o_statuses        OUT jf_api.jf_types.t_vc2_tab,
    o_tiers           OUT jf_api.jf_types.t_vc2_tab,
    o_inv_versions    OUT jf_api.jf_types.t_num_tab,
    o_report_ids      OUT jf_api.jf_types.t_num_tab,
    o_report_statuses OUT jf_api.jf_types.t_vc2_tab,
    o_report_versions OUT jf_api.jf_types.t_num_tab
  );

  -- 2. One RCC with its latest version
  PROCEDURE get_rcc_overview(
    p_report_id        IN  NUMBER,
    o_agency_ref       OUT VARCHAR2,
    o_status           OUT VARCHAR2,
    o_row_version      OUT NUMBER,
    o_inv_id           OUT NUMBER,
    o_corr_id          OUT VARCHAR2,
    o_latest_ver_id    OUT NUMBER,
    o_latest_ver_no    OUT NUMBER,
    o_narrative        OUT VARCHAR2,
    o_allegation_count OUT NUMBER,
    o_submitted_at     OUT VARCHAR2
  );

  -- 3. Versions of one RCC
  PROCEDURE list_report_versions(
    p_report_id  IN  NUMBER,
    o_count      OUT NUMBER,
    o_ver_ids    OUT jf_api.jf_types.t_num_tab,
    o_ver_nos    OUT jf_api.jf_types.t_num_tab,
    o_states     OUT jf_api.jf_types.t_vc2_tab,
    o_created_at OUT jf_api.jf_types.t_vc2_tab
  );

  -- 4. Allegations of one RCC version
  PROCEDURE list_report_allegations(
    p_report_ver_id IN  NUMBER,
    o_count         OUT NUMBER,
    o_ids           OUT jf_api.jf_types.t_num_tab,
    o_party_ids     OUT jf_api.jf_types.t_num_tab,
    o_party_names   OUT jf_api.jf_types.t_vc2_tab,
    o_codes         OUT jf_api.jf_types.t_vc2_tab,
    o_descriptions  OUT jf_api.jf_types.t_vc2_tab
  );

  -- 5. Parties the officer may pick (name and synthetic reference only, 200 max)
  PROCEDURE list_party_choices(
    o_count     OUT NUMBER,
    o_party_ids OUT jf_api.jf_types.t_num_tab,
    o_names     OUT jf_api.jf_types.t_vc2_tab,
    o_refs      OUT jf_api.jf_types.t_vc2_tab
  );

  -- 6. Register a synthetic party
  PROCEDURE register_party(
    p_display_name IN  VARCHAR2,
    o_party_id     OUT NUMBER
  );

  -- 7. Information requests the officer may answer
  PROCEDURE list_open_info_requests(
    o_count       OUT NUMBER,
    o_request_ids OUT jf_api.jf_types.t_num_tab,
    o_corr_ids    OUT jf_api.jf_types.t_vc2_tab,
    o_prompts     OUT jf_api.jf_types.t_vc2_tab,
    o_due_at      OUT jf_api.jf_types.t_vc2_tab,
    o_statuses    OUT jf_api.jf_types.t_vc2_tab
  );

  -- 8. Crown progress notices addressed to police (event type and time only)
  PROCEDURE list_released_notices(
    p_corr_id IN  VARCHAR2,
    o_count   OUT NUMBER,
    o_when    OUT jf_api.jf_types.t_vc2_tab,
    o_event   OUT jf_api.jf_types.t_vc2_tab
  );

  -- ===== Crown (JFR_INTAKE, JFR_COUNSEL, JFR_CROWN_SUP) =====

  -- 9. Cases awaiting triage or routing in the caller's region
  PROCEDURE list_intake_page(
    p_page             IN  NUMBER,
    p_page_size        IN  NUMBER,
    o_total            OUT NUMBER,
    o_count            OUT NUMBER,
    o_case_ids         OUT jf_api.jf_types.t_num_tab,
    o_corr_ids         OUT jf_api.jf_types.t_vc2_tab,
    o_statuses         OUT jf_api.jf_types.t_vc2_tab,
    o_tiers            OUT jf_api.jf_types.t_vc2_tab,
    o_row_versions     OUT jf_api.jf_types.t_num_tab,
    o_received_at      OUT jf_api.jf_types.t_vc2_tab,
    o_allegation_counts OUT jf_api.jf_types.t_num_tab
  );

  -- 10. One case in overview
  PROCEDURE get_case_overview(
    p_case_id               IN  NUMBER,
    o_corr_id               OUT VARCHAR2,
    o_assessment_status     OUT VARCHAR2,
    o_prosecution_status    OUT VARCHAR2,
    o_tier                  OUT VARCHAR2,
    o_row_version           OUT NUMBER,
    o_agency_ref            OUT VARCHAR2,
    o_report_ver_no         OUT NUMBER,
    o_allegation_count      OUT NUMBER,
    o_decided_count         OUT NUMBER,
    o_review_required_count OUT NUMBER,
    o_assignee              OUT VARCHAR2,
    o_latest_aver_id        OUT NUMBER,
    o_latest_aver_no        OUT NUMBER,
    o_release_status        OUT VARCHAR2
  );

  -- 11. Allegations of one case with the latest decision of each
  PROCEDURE list_case_allegations(
    p_case_id           IN  NUMBER,
    o_count             OUT NUMBER,
    o_allegation_ids    OUT jf_api.jf_types.t_num_tab,
    o_seqs              OUT jf_api.jf_types.t_num_tab,
    o_party_names       OUT jf_api.jf_types.t_vc2_tab,
    o_codes             OUT jf_api.jf_types.t_vc2_tab,
    o_police_text       OUT jf_api.jf_types.t_vc2_tab,
    o_decision_ids      OUT jf_api.jf_types.t_num_tab,
    o_decision_statuses OUT jf_api.jf_types.t_vc2_tab,
    o_reason_codes      OUT jf_api.jf_types.t_vc2_tab,
    o_reason_texts      OUT jf_api.jf_types.t_vc2_tab,
    o_review_required   OUT jf_api.jf_types.t_vc2_tab,
    o_decision_versions OUT jf_api.jf_types.t_num_tab
  );

  -- 12. Decision history of one allegation, oldest first
  PROCEDURE list_decision_history(
    p_allegation_id IN  NUMBER,
    o_count         OUT NUMBER,
    o_when          OUT jf_api.jf_types.t_vc2_tab,
    o_status        OUT jf_api.jf_types.t_vc2_tab,
    o_reason_code   OUT jf_api.jf_types.t_vc2_tab,
    o_by            OUT jf_api.jf_types.t_vc2_tab
  );

  -- 13. Information requests of one case with the latest response
  PROCEDURE list_case_info_requests(
    p_case_id      IN  NUMBER,
    o_count        OUT NUMBER,
    o_request_ids  OUT jf_api.jf_types.t_num_tab,
    o_prompts      OUT jf_api.jf_types.t_vc2_tab,
    o_status       OUT jf_api.jf_types.t_vc2_tab,
    o_due_at       OUT jf_api.jf_types.t_vc2_tab,
    o_response_text OUT jf_api.jf_types.t_vc2_tab,
    o_responded_at OUT jf_api.jf_types.t_vc2_tab
  );

  -- 14. Supervisory reviews the calling supervisor may act on
  PROCEDURE list_review_queue(
    p_page         IN  NUMBER,
    p_page_size    IN  NUMBER,
    o_total        OUT NUMBER,
    o_count        OUT NUMBER,
    o_aver_ids     OUT jf_api.jf_types.t_num_tab,
    o_case_ids     OUT jf_api.jf_types.t_num_tab,
    o_corr_ids     OUT jf_api.jf_types.t_vc2_tab,
    o_submitted_by OUT jf_api.jf_types.t_vc2_tab,
    o_submitted_at OUT jf_api.jf_types.t_vc2_tab,
    o_row_versions OUT jf_api.jf_types.t_num_tab
  );

  -- 15. Counsel principals in the caller's region (routing targets)
  PROCEDURE list_counsel_choices(
    o_count         OUT NUMBER,
    o_principal_ids OUT jf_api.jf_types.t_num_tab,
    o_names         OUT jf_api.jf_types.t_vc2_tab
  );

  -- 16. Decision reason codes
  PROCEDURE list_reason_codes(
    o_count  OUT NUMBER,
    o_codes  OUT jf_api.jf_types.t_vc2_tab,
    o_labels OUT jf_api.jf_types.t_vc2_tab
  );
END jf_casework_api;
/

CREATE OR REPLACE PACKAGE BODY jf_api.jf_casework_api AS

  c_str_max   CONSTANT PLS_INTEGER := 400;
  c_police    CONSTANT VARCHAR2(60) := 'JFR_POLICE,JFR_POLICE_SUP';
  c_crown_all CONSTANT VARCHAR2(80) := 'JFR_INTAKE,JFR_COUNSEL,JFR_CROWN_SUP';
  c_crown_wrk CONSTANT VARCHAR2(60) := 'JFR_COUNSEL,JFR_CROWN_SUP';

  -- ------------------------------------------------------------------
  -- Private helpers
  -- ------------------------------------------------------------------

  FUNCTION clip(p_text IN VARCHAR2) RETURN VARCHAR2 IS
  BEGIN
    RETURN SUBSTR(p_text, 1, c_str_max);
  END clip;

  FUNCTION fmt_db(p_ts IN TIMESTAMP) RETURN VARCHAR2 IS
  BEGIN
    IF p_ts IS NULL THEN
      RETURN NULL;
    END IF;
    RETURN TO_CHAR(FROM_TZ(p_ts, TO_CHAR(SYSTIMESTAMP, 'TZR')) AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI') || ' UTC';
  END fmt_db;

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
  -- p_scope = 'UNIT' resolves the caller's organisation unit id, 'REGION' the caller's region code.
  FUNCTION require_ctx(
    p_action  IN  VARCHAR2,
    p_ref     IN  VARCHAR2,
    p_roles   IN  VARCHAR2,
    p_scope   IN  VARCHAR2,
    o_user    OUT VARCHAR2,
    o_unit_id OUT NUMBER,
    o_region  OUT VARCHAR2
  ) RETURN NUMBER IS
    v_pid  NUMBER;
    v_ok   BOOLEAN := FALSE;
    v_i    PLS_INTEGER := 1;
    v_role VARCHAR2(40);
    v_unit VARCHAR2(40);
  BEGIN
    o_user    := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    o_unit_id := NULL;
    o_region  := NULL;
    v_pid     := jf_sec.jf_sec_pkg.get_principal_id(o_user);
    IF v_pid IS NULL THEN
      jf_sec.jf_sec_pkg.raise_public_denial(o_user, 'JF-SEC-002', 'CW_NO_PRINCIPAL', 'CASEWORK', p_action, p_ref);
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
      jf_sec.jf_sec_pkg.raise_public_denial(o_user, 'JF-SEC-003', 'CW_ROLE_REQUIRED', 'CASEWORK', p_action, p_ref);
    END IF;
    IF p_scope = 'UNIT' THEN
      v_unit := jf_sec.jf_sec_pkg.get_principal_unit(v_pid);
      IF v_unit IS NULL THEN
        jf_sec.jf_sec_pkg.raise_public_denial(o_user, 'JF-SEC-003', 'CW_NO_UNIT', 'CASEWORK', p_action, p_ref);
      END IF;
      BEGIN
        SELECT u.org_unit_id INTO o_unit_id
          FROM jf_data.jf_org_unit u
         WHERE u.unit_code = v_unit;
      EXCEPTION
        WHEN NO_DATA_FOUND THEN
          jf_sec.jf_sec_pkg.raise_public_denial(o_user, 'JF-SEC-003', 'CW_UNIT_UNKNOWN', 'CASEWORK', p_action, p_ref);
      END;
    ELSIF p_scope = 'REGION' THEN
      o_region := jf_sec.jf_sec_pkg.get_principal_region(v_pid);
      IF o_region IS NULL THEN
        jf_sec.jf_sec_pkg.raise_public_denial(o_user, 'JF-SEC-003', 'CW_NO_REGION', 'CASEWORK', p_action, p_ref);
      END IF;
    END IF;
    RETURN v_pid;
  END require_ctx;

  -- Police: the report must belong to the caller's unit (VPD applies on top).
  PROCEDURE chk_report(
    p_user    IN VARCHAR2,
    p_action  IN VARCHAR2,
    p_unit_id IN NUMBER,
    p_rpt_id  IN NUMBER
  ) IS
    v_cnt PLS_INTEGER;
  BEGIN
    SELECT COUNT(*) INTO v_cnt
      FROM jf_data.jf_police_report r
     WHERE r.report_id = p_rpt_id
       AND r.org_unit_id = p_unit_id;
    IF v_cnt = 0 THEN
      jf_sec.jf_sec_pkg.raise_public_denial(p_user, 'JF-SEC-003', 'CW_RPT_NOT_IN_UNIT', 'RCC', p_action, TO_CHAR(p_rpt_id));
    END IF;
  END chk_report;

  -- Crown: resolves one prosecution case the caller may see. Reuses the existing P3 and P4 rules (never widens them).
  -- Intake clerks are not subject to the routed P3 rule (the VPD policy gives them the regional intake scope only).
  PROCEDURE load_case(
    p_pid     IN  NUMBER,
    p_user    IN  VARCHAR2,
    p_action  IN  VARCHAR2,
    p_region  IN  VARCHAR2,
    p_case_id IN  NUMBER,
    o_corr    OUT VARCHAR2,
    o_tier    OUT VARCHAR2,
    o_astat   OUT VARCHAR2,
    o_pstat   OUT VARCHAR2,
    o_ver     OUT NUMBER,
    o_cur_ver OUT NUMBER
  ) IS
    v_counsel VARCHAR2(1) := jf_sec.jf_sec_pkg.has_role(p_pid, 'JFR_COUNSEL');
    v_sup     VARCHAR2(1) := jf_sec.jf_sec_pkg.has_role(p_pid, 'JFR_CROWN_SUP');
    v_reg     VARCHAR2(30);
  BEGIN
    BEGIN
      SELECT c.correlation_id, c.sensitivity_tier, c.assessment_status, c.prosecution_status,
             c.row_version, c.current_version_id, g.region_code
        INTO o_corr, o_tier, o_astat, o_pstat, o_ver, o_cur_ver, v_reg
        FROM jf_data.jf_prosecution_case c
        JOIN jf_data.jf_region g ON g.region_id = c.region_id
       WHERE c.case_id = p_case_id;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(p_user, 'JF-SEC-004', 'CW_CASE_NOT_VISIBLE', 'CASE', p_action, TO_CHAR(p_case_id));
    END;

    IF v_counsel = 'Y' AND v_sup != 'Y' THEN
      IF jf_sec.jf_sec_pkg.has_active_assignment(p_pid, p_case_id) != 'Y' AND o_tier != 'P4' THEN
        jf_sec.jf_sec_pkg.raise_public_denial(p_user, 'JF-SEC-004', 'CW_NOT_ASSIGNED', 'CASE', p_action, TO_CHAR(p_case_id));
      END IF;
    ELSIF v_reg != p_region THEN
      jf_sec.jf_sec_pkg.raise_public_denial(p_user, 'JF-SEC-004', 'CW_CASE_OTHER_REGION', 'CASE', p_action, TO_CHAR(p_case_id));
    END IF;

    IF o_tier = 'P4' AND jf_sec.jf_sec_pkg.can_access_p4_sealed(p_pid, o_corr) != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(p_user, 'JF-SEC-005', 'CW_P4_GRANT_REQUIRED', 'CASE', p_action, o_corr);
    END IF;
    IF o_tier = 'P3' AND (v_counsel = 'Y' OR v_sup = 'Y')
       AND jf_sec.jf_sec_pkg.can_access_p3_crown(p_pid, p_case_id) != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(p_user, 'JF-SEC-004', 'CW_P3_DENIED', 'CASE', p_action, o_corr);
    END IF;
  END load_case;

  -- ------------------------------------------------------------------
  -- 1. My investigations
  -- ------------------------------------------------------------------
  PROCEDURE list_my_investigations_page(
    p_page            IN  NUMBER,
    p_page_size       IN  NUMBER,
    o_total           OUT NUMBER,
    o_count           OUT NUMBER,
    o_inv_ids         OUT jf_api.jf_types.t_num_tab,
    o_refs            OUT jf_api.jf_types.t_vc2_tab,
    o_titles          OUT jf_api.jf_types.t_vc2_tab,
    o_statuses        OUT jf_api.jf_types.t_vc2_tab,
    o_tiers           OUT jf_api.jf_types.t_vc2_tab,
    o_inv_versions    OUT jf_api.jf_types.t_num_tab,
    o_report_ids      OUT jf_api.jf_types.t_num_tab,
    o_report_statuses OUT jf_api.jf_types.t_vc2_tab,
    o_report_versions OUT jf_api.jf_types.t_num_tab
  ) IS
    v_user   VARCHAR2(128);
    v_unit   NUMBER;
    v_reg    VARCHAR2(30);
    v_pid    NUMBER;
    v_size   PLS_INTEGER;
    v_offset PLS_INTEGER;
    v_idx    PLS_INTEGER := 0;
  BEGIN
    o_total := 0;
    o_count := 0;
    v_pid := require_ctx('LIST_MY_INVESTIGATIONS', NULL, c_police, 'UNIT', v_user, v_unit, v_reg);
    norm_page(p_page, p_page_size, v_size, v_offset);

    SELECT COUNT(*) INTO o_total
      FROM jf_data.jf_police_investigation i
     WHERE i.org_unit_id = v_unit;

    FOR r IN (
      SELECT i.investigation_id, i.external_ref, i.title_summary, i.status, i.sensitivity_tier, i.row_version,
             rp.report_id, rp.status AS rpt_status, rp.current_version
        FROM jf_data.jf_police_investigation i
        LEFT JOIN (
               SELECT x.report_id, x.investigation_id, x.status, x.current_version,
                      ROW_NUMBER() OVER (PARTITION BY x.investigation_id ORDER BY x.created_at DESC, x.report_id DESC) AS rn
                 FROM jf_data.jf_police_report x
                WHERE x.org_unit_id = v_unit
             ) rp ON rp.investigation_id = i.investigation_id AND rp.rn = 1
       WHERE i.org_unit_id = v_unit
       ORDER BY i.investigation_id DESC
      OFFSET v_offset ROWS FETCH NEXT v_size ROWS ONLY
    ) LOOP
      v_idx := v_idx + 1;
      o_inv_ids(v_idx)         := r.investigation_id;
      o_refs(v_idx)            := clip(r.external_ref);
      o_titles(v_idx)          := clip(r.title_summary);
      o_statuses(v_idx)        := r.status;
      o_tiers(v_idx)           := r.sensitivity_tier;
      o_inv_versions(v_idx)    := r.row_version;
      o_report_ids(v_idx)      := r.report_id;
      o_report_statuses(v_idx) := r.rpt_status;
      o_report_versions(v_idx) := r.current_version;
    END LOOP;
    o_count := v_idx;
  END list_my_investigations_page;

  -- ------------------------------------------------------------------
  -- 2. RCC overview
  -- ------------------------------------------------------------------
  PROCEDURE get_rcc_overview(
    p_report_id        IN  NUMBER,
    o_agency_ref       OUT VARCHAR2,
    o_status           OUT VARCHAR2,
    o_row_version      OUT NUMBER,
    o_inv_id           OUT NUMBER,
    o_corr_id          OUT VARCHAR2,
    o_latest_ver_id    OUT NUMBER,
    o_latest_ver_no    OUT NUMBER,
    o_narrative        OUT VARCHAR2,
    o_allegation_count OUT NUMBER,
    o_submitted_at     OUT VARCHAR2
  ) IS
    v_user VARCHAR2(128);
    v_unit NUMBER;
    v_reg  VARCHAR2(30);
    v_pid  NUMBER;
    v_text VARCHAR2(32767);
    v_sub  TIMESTAMP;
  BEGIN
    v_pid := require_ctx('GET_RCC_OVERVIEW', TO_CHAR(p_report_id), c_police, 'UNIT', v_user, v_unit, v_reg);

    BEGIN
      SELECT r.agency_ref, r.status, r.row_version, r.investigation_id, r.correlation_id
        INTO o_agency_ref, o_status, o_row_version, o_inv_id, o_corr_id
        FROM jf_data.jf_police_report r
       WHERE r.report_id = p_report_id
         AND r.org_unit_id = v_unit;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'CW_RPT_NOT_IN_UNIT', 'RCC', 'GET_RCC_OVERVIEW', TO_CHAR(p_report_id));
    END;

    BEGIN
      SELECT v.report_version_id, v.version_no, DBMS_LOB.SUBSTR(v.narrative_text, 4000, 1), v.submitted_at
        INTO o_latest_ver_id, o_latest_ver_no, v_text, v_sub
        FROM jf_data.jf_police_report_version v
       WHERE v.report_id = p_report_id
       ORDER BY v.version_no DESC
       FETCH FIRST 1 ROWS ONLY;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        o_latest_ver_id := NULL;
        o_latest_ver_no := NULL;
        v_text          := NULL;
        v_sub           := NULL;
    END;
    o_narrative    := SUBSTRB(v_text, 1, 4000);
    o_submitted_at := fmt_db(v_sub);

    IF o_latest_ver_id IS NULL THEN
      o_allegation_count := 0;
    ELSE
      SELECT COUNT(*) INTO o_allegation_count
        FROM jf_data.jf_report_allegation a
       WHERE a.report_version_id = o_latest_ver_id;
    END IF;
  END get_rcc_overview;

  -- ------------------------------------------------------------------
  -- 3. Report versions
  -- ------------------------------------------------------------------
  PROCEDURE list_report_versions(
    p_report_id  IN  NUMBER,
    o_count      OUT NUMBER,
    o_ver_ids    OUT jf_api.jf_types.t_num_tab,
    o_ver_nos    OUT jf_api.jf_types.t_num_tab,
    o_states     OUT jf_api.jf_types.t_vc2_tab,
    o_created_at OUT jf_api.jf_types.t_vc2_tab
  ) IS
    v_user VARCHAR2(128);
    v_unit NUMBER;
    v_reg  VARCHAR2(30);
    v_pid  NUMBER;
    v_idx  PLS_INTEGER := 0;
  BEGIN
    o_count := 0;
    v_pid := require_ctx('LIST_REPORT_VERSIONS', TO_CHAR(p_report_id), c_police, 'UNIT', v_user, v_unit, v_reg);
    chk_report(v_user, 'LIST_REPORT_VERSIONS', v_unit, p_report_id);

    FOR r IN (
      SELECT v.report_version_id, v.version_no, v.version_status, v.created_at
        FROM jf_data.jf_police_report_version v
       WHERE v.report_id = p_report_id
       ORDER BY v.version_no
    ) LOOP
      v_idx := v_idx + 1;
      o_ver_ids(v_idx)    := r.report_version_id;
      o_ver_nos(v_idx)    := r.version_no;
      o_states(v_idx)     := r.version_status;
      o_created_at(v_idx) := fmt_db(r.created_at);
    END LOOP;
    o_count := v_idx;
  END list_report_versions;

  -- ------------------------------------------------------------------
  -- 4. Report allegations
  -- ------------------------------------------------------------------
  PROCEDURE list_report_allegations(
    p_report_ver_id IN  NUMBER,
    o_count         OUT NUMBER,
    o_ids           OUT jf_api.jf_types.t_num_tab,
    o_party_ids     OUT jf_api.jf_types.t_num_tab,
    o_party_names   OUT jf_api.jf_types.t_vc2_tab,
    o_codes         OUT jf_api.jf_types.t_vc2_tab,
    o_descriptions  OUT jf_api.jf_types.t_vc2_tab
  ) IS
    v_user VARCHAR2(128);
    v_unit NUMBER;
    v_reg  VARCHAR2(30);
    v_pid  NUMBER;
    v_rpt  NUMBER;
    v_idx  PLS_INTEGER := 0;
  BEGIN
    o_count := 0;
    v_pid := require_ctx('LIST_REPORT_ALLEGATIONS', TO_CHAR(p_report_ver_id), c_police, 'UNIT', v_user, v_unit, v_reg);

    BEGIN
      SELECT v.report_id INTO v_rpt
        FROM jf_data.jf_police_report_version v
        JOIN jf_data.jf_police_report r ON r.report_id = v.report_id
       WHERE v.report_version_id = p_report_ver_id
         AND r.org_unit_id = v_unit;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-008', 'CW_RVER_NOT_IN_UNIT', 'REPORT_VERSION', 'LIST_REPORT_ALLEGATIONS', TO_CHAR(p_report_ver_id));
    END;

    FOR r IN (
      SELECT a.report_allegation_id, a.party_id, p.display_name, a.allegation_code, a.description_text
        FROM jf_data.jf_report_allegation a
        JOIN jf_data.jf_party p ON p.party_id = a.party_id
       WHERE a.report_version_id = p_report_ver_id
       ORDER BY a.report_allegation_id
    ) LOOP
      v_idx := v_idx + 1;
      o_ids(v_idx)          := r.report_allegation_id;
      o_party_ids(v_idx)    := r.party_id;
      o_party_names(v_idx)  := clip(r.display_name);
      o_codes(v_idx)        := r.allegation_code;
      o_descriptions(v_idx) := clip(r.description_text);
    END LOOP;
    o_count := v_idx;
  END list_report_allegations;

  -- ------------------------------------------------------------------
  -- 5. Party choices
  -- A party is offered when it is tied to the caller's unit (report allegation or case party of one of the
  -- unit's reports or investigations) or when it is in no case at all (the shared pool of newly registered
  -- parties) and is not P3 or P4. Parties of other units are never listed.
  -- ------------------------------------------------------------------
  PROCEDURE list_party_choices(
    o_count     OUT NUMBER,
    o_party_ids OUT jf_api.jf_types.t_num_tab,
    o_names     OUT jf_api.jf_types.t_vc2_tab,
    o_refs      OUT jf_api.jf_types.t_vc2_tab
  ) IS
    v_user VARCHAR2(128);
    v_unit NUMBER;
    v_reg  VARCHAR2(30);
    v_pid  NUMBER;
    v_idx  PLS_INTEGER := 0;
  BEGIN
    o_count := 0;
    v_pid := require_ctx('LIST_PARTY_CHOICES', NULL, c_police, 'UNIT', v_user, v_unit, v_reg);

    FOR r IN (
      SELECT p.party_id, p.display_name, p.party_ref
        FROM jf_data.jf_party p
       WHERE p.party_id IN (
               SELECT ra.party_id
                 FROM jf_data.jf_report_allegation ra
                 JOIN jf_data.jf_police_report_version v ON v.report_version_id = ra.report_version_id
                 JOIN jf_data.jf_police_report rp ON rp.report_id = v.report_id
                WHERE rp.org_unit_id = v_unit)
          OR p.party_id IN (
               SELECT cp.party_id
                 FROM jf_data.jf_case_party cp
                 JOIN jf_data.jf_police_investigation i ON i.correlation_id = cp.correlation_id
                WHERE i.org_unit_id = v_unit
                  AND cp.owner_context = 'POLICE')
          OR (p.sensitivity_tier IN ('P1', 'P2')
              AND NOT EXISTS (SELECT 1 FROM jf_data.jf_case_party cp2 WHERE cp2.party_id = p.party_id)
              AND NOT EXISTS (SELECT 1 FROM jf_data.jf_report_allegation ra2 WHERE ra2.party_id = p.party_id)
              AND NOT EXISTS (SELECT 1 FROM jf_data.jf_allegation al2 WHERE al2.party_id = p.party_id))
       ORDER BY p.display_name, p.party_id
       FETCH FIRST 200 ROWS ONLY
    ) LOOP
      v_idx := v_idx + 1;
      o_party_ids(v_idx) := r.party_id;
      o_names(v_idx)     := clip(r.display_name);
      o_refs(v_idx)      := clip(r.party_ref);
    END LOOP;
    o_count := v_idx;
  END list_party_choices;

  -- ------------------------------------------------------------------
  -- 6. Register a synthetic party
  -- JF_PARTY required columns: party_ref (unique, generated here as DEMO-<party_id>), display_name (validated),
  -- sensitivity_tier (table default P2) and synthetic_flag (explicit Y, the only value the table allows).
  -- ------------------------------------------------------------------
  PROCEDURE register_party(
    p_display_name IN  VARCHAR2,
    o_party_id     OUT NUMBER
  ) IS
    v_user VARCHAR2(128);
    v_unit NUMBER;
    v_reg  VARCHAR2(30);
    v_pid  NUMBER;
    v_name VARCHAR2(400);
  BEGIN
    SAVEPOINT sp_cw_reg_party;
    v_pid := require_ctx('REGISTER_PARTY', NULL, c_police, 'UNIT', v_user, v_unit, v_reg);

    v_name := TRIM(REGEXP_REPLACE(p_display_name, '[[:space:]]+', ' '));
    IF v_name IS NULL THEN
      RAISE_APPLICATION_ERROR(-20170, 'JF-UI-002: A party name is required');
    END IF;
    IF LENGTH(v_name) < 3 OR LENGTH(v_name) > 120 THEN
      RAISE_APPLICATION_ERROR(-20170, 'JF-UI-002: Party name must be 3 to 120 characters');
    END IF;
    IF NOT REGEXP_LIKE(v_name, '^[A-Za-z0-9][A-Za-z0-9 .,()''-]*$') THEN
      RAISE_APPLICATION_ERROR(-20170, 'JF-UI-002: Party name may contain only letters, digits, spaces and . , ( ) '' -');
    END IF;

    INSERT INTO jf_data.jf_party (party_ref, display_name, synthetic_flag)
    VALUES ('TMP-' || RAWTOHEX(SYS_GUID()), v_name, 'Y')
    RETURNING party_id INTO o_party_id;

    UPDATE jf_data.jf_party
       SET party_ref = 'DEMO-' || LPAD(TO_CHAR(o_party_id), 6, '0')
     WHERE party_id = o_party_id;

    jf_sec.jf_sec_pkg.log_business_audit(
      NULL, v_pid, v_user, 'REGISTER_PARTY', 'ALLOW', 'JF-UI-002',
      'party_id=' || o_party_id
    );
  EXCEPTION
    WHEN OTHERS THEN
      ROLLBACK TO sp_cw_reg_party;
      RAISE;
  END register_party;

  -- ------------------------------------------------------------------
  -- 7. Open information requests (same scope rule as JF_POLICE_API.RESPOND_INFO_REQUEST: the request belongs to a
  --    report of the caller's unit and is not CLOSED)
  -- ------------------------------------------------------------------
  PROCEDURE list_open_info_requests(
    o_count       OUT NUMBER,
    o_request_ids OUT jf_api.jf_types.t_num_tab,
    o_corr_ids    OUT jf_api.jf_types.t_vc2_tab,
    o_prompts     OUT jf_api.jf_types.t_vc2_tab,
    o_due_at      OUT jf_api.jf_types.t_vc2_tab,
    o_statuses    OUT jf_api.jf_types.t_vc2_tab
  ) IS
    v_user VARCHAR2(128);
    v_unit NUMBER;
    v_reg  VARCHAR2(30);
    v_pid  NUMBER;
    v_idx  PLS_INTEGER := 0;
  BEGIN
    o_count := 0;
    v_pid := require_ctx('LIST_OPEN_INFO_REQUESTS', NULL, c_police, 'UNIT', v_user, v_unit, v_reg);

    FOR r IN (
      SELECT q.request_id, q.correlation_id, q.prompt_text, q.due_at, q.status
        FROM jf_data.jf_information_request q
        JOIN jf_data.jf_police_report_version v ON v.report_version_id = q.report_version_id
        JOIN jf_data.jf_police_report rp ON rp.report_id = v.report_id
       WHERE rp.org_unit_id = v_unit
         AND q.status != 'CLOSED'
       ORDER BY NVL(q.due_at, TIMESTAMP '9999-12-31 00:00:00'), q.request_id
       FETCH FIRST 200 ROWS ONLY
    ) LOOP
      v_idx := v_idx + 1;
      o_request_ids(v_idx) := r.request_id;
      o_corr_ids(v_idx)    := r.correlation_id;
      o_prompts(v_idx)     := clip(r.prompt_text);
      o_due_at(v_idx)      := fmt_db(r.due_at);
      o_statuses(v_idx)    := r.status;
    END LOOP;
    o_count := v_idx;
  END list_open_info_requests;

  -- ------------------------------------------------------------------
  -- 8. Released notices (same scope rule as JF_POLICE_API.GET_RELEASED_RECEIPTS; event type and time only,
  --    never the payload hash or anything else of the outbox row)
  -- ------------------------------------------------------------------
  PROCEDURE list_released_notices(
    p_corr_id IN  VARCHAR2,
    o_count   OUT NUMBER,
    o_when    OUT jf_api.jf_types.t_vc2_tab,
    o_event   OUT jf_api.jf_types.t_vc2_tab
  ) IS
    v_user VARCHAR2(128);
    v_unit NUMBER;
    v_reg  VARCHAR2(30);
    v_pid  NUMBER;
    v_chk  PLS_INTEGER;
    v_idx  PLS_INTEGER := 0;
  BEGIN
    o_count := 0;
    v_pid := require_ctx('LIST_RELEASED_NOTICES', p_corr_id, c_police, 'UNIT', v_user, v_unit, v_reg);

    SELECT COUNT(*) INTO v_chk
      FROM jf_data.jf_police_report r
     WHERE r.correlation_id = p_corr_id
       AND r.org_unit_id = v_unit;
    IF v_chk = 0 THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-003', 'CW_NOTICE_NOT_IN_UNIT', 'RECEIPT', 'LIST_RELEASED_NOTICES', p_corr_id);
    END IF;

    FOR r IN (
      SELECT e.created_at, e.event_type
        FROM jf_data.jf_outbox_event e
       WHERE e.correlation_id = p_corr_id
         AND e.recipient_context = 'POLICE'
       ORDER BY e.created_at DESC, e.event_id DESC
       FETCH FIRST 100 ROWS ONLY
    ) LOOP
      v_idx := v_idx + 1;
      o_when(v_idx)  := fmt_db(r.created_at);
      o_event(v_idx) := r.event_type;
    END LOOP;
    o_count := v_idx;
  END list_released_notices;

  -- ------------------------------------------------------------------
  -- 9. Intake page
  -- ------------------------------------------------------------------
  PROCEDURE list_intake_page(
    p_page              IN  NUMBER,
    p_page_size         IN  NUMBER,
    o_total             OUT NUMBER,
    o_count             OUT NUMBER,
    o_case_ids          OUT jf_api.jf_types.t_num_tab,
    o_corr_ids          OUT jf_api.jf_types.t_vc2_tab,
    o_statuses          OUT jf_api.jf_types.t_vc2_tab,
    o_tiers             OUT jf_api.jf_types.t_vc2_tab,
    o_row_versions      OUT jf_api.jf_types.t_num_tab,
    o_received_at       OUT jf_api.jf_types.t_vc2_tab,
    o_allegation_counts OUT jf_api.jf_types.t_num_tab
  ) IS
    v_user   VARCHAR2(128);
    v_unit   NUMBER;
    v_reg    VARCHAR2(30);
    v_pid    NUMBER;
    v_size   PLS_INTEGER;
    v_offset PLS_INTEGER;
    v_idx    PLS_INTEGER := 0;
    v_p3     VARCHAR2(1);
  BEGIN
    o_total := 0;
    o_count := 0;
    v_pid := require_ctx('LIST_INTAKE_PAGE', NULL, 'JFR_INTAKE,JFR_CROWN_SUP', 'REGION', v_user, v_unit, v_reg);
    norm_page(p_page, p_page_size, v_size, v_offset);
    IF jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_CROWN_SUP') = 'Y' THEN
      v_p3 := 'Y';
    ELSE
      v_p3 := 'N';
    END IF;

    SELECT COUNT(*) INTO o_total
      FROM jf_data.jf_crown_intake i
      JOIN jf_data.jf_prosecution_case c ON c.case_id = i.case_id
      JOIN jf_data.jf_region g ON g.region_id = c.region_id
     WHERE g.region_code = v_reg
       AND i.status IN ('RECEIVED', 'TRIAGE')
       AND (c.sensitivity_tier != 'P4' OR jf_sec.jf_sec_pkg.can_access_p4_sealed(v_pid, c.correlation_id) = 'Y')
       AND (v_p3 = 'N' OR c.sensitivity_tier != 'P3' OR jf_sec.jf_sec_pkg.can_access_p3_crown(v_pid, c.case_id) = 'Y');

    FOR r IN (
      SELECT c.case_id, c.correlation_id, i.status, c.sensitivity_tier, i.row_version, c.created_at,
             (SELECT COUNT(*) FROM jf_data.jf_report_allegation ra
               WHERE ra.report_version_id = i.report_version_id) AS alleg_cnt
        FROM jf_data.jf_crown_intake i
        JOIN jf_data.jf_prosecution_case c ON c.case_id = i.case_id
        JOIN jf_data.jf_region g ON g.region_id = c.region_id
       WHERE g.region_code = v_reg
         AND i.status IN ('RECEIVED', 'TRIAGE')
         AND (c.sensitivity_tier != 'P4' OR jf_sec.jf_sec_pkg.can_access_p4_sealed(v_pid, c.correlation_id) = 'Y')
         AND (v_p3 = 'N' OR c.sensitivity_tier != 'P3' OR jf_sec.jf_sec_pkg.can_access_p3_crown(v_pid, c.case_id) = 'Y')
       ORDER BY c.created_at, c.case_id
      OFFSET v_offset ROWS FETCH NEXT v_size ROWS ONLY
    ) LOOP
      v_idx := v_idx + 1;
      o_case_ids(v_idx)          := r.case_id;
      o_corr_ids(v_idx)          := r.correlation_id;
      o_statuses(v_idx)          := r.status;
      o_tiers(v_idx)             := r.sensitivity_tier;
      o_row_versions(v_idx)      := r.row_version;
      o_received_at(v_idx)       := fmt_db(r.created_at);
      o_allegation_counts(v_idx) := r.alleg_cnt;
    END LOOP;
    o_count := v_idx;
  END list_intake_page;

  -- ------------------------------------------------------------------
  -- 10. Case overview
  -- ------------------------------------------------------------------
  PROCEDURE get_case_overview(
    p_case_id               IN  NUMBER,
    o_corr_id               OUT VARCHAR2,
    o_assessment_status     OUT VARCHAR2,
    o_prosecution_status    OUT VARCHAR2,
    o_tier                  OUT VARCHAR2,
    o_row_version           OUT NUMBER,
    o_agency_ref            OUT VARCHAR2,
    o_report_ver_no         OUT NUMBER,
    o_allegation_count      OUT NUMBER,
    o_decided_count         OUT NUMBER,
    o_review_required_count OUT NUMBER,
    o_assignee              OUT VARCHAR2,
    o_latest_aver_id        OUT NUMBER,
    o_latest_aver_no        OUT NUMBER,
    o_release_status        OUT VARCHAR2
  ) IS
    v_user VARCHAR2(128);
    v_unit NUMBER;
    v_reg  VARCHAR2(30);
    v_pid  NUMBER;
    v_cur  NUMBER;
  BEGIN
    v_pid := require_ctx('GET_CASE_OVERVIEW', TO_CHAR(p_case_id), c_crown_all, 'REGION', v_user, v_unit, v_reg);
    load_case(v_pid, v_user, 'GET_CASE_OVERVIEW', v_reg, p_case_id,
              o_corr_id, o_tier, o_assessment_status, o_prosecution_status, o_row_version, v_cur);

    -- The origin report row is read through its VPD policy: roles the policy does not admit (counsel, supervisor)
    -- receive no agency reference, only the version number taken from the intake record.
    BEGIN
      SELECT rv.version_no, rp.agency_ref
        INTO o_report_ver_no, o_agency_ref
        FROM jf_data.jf_crown_intake i
        JOIN jf_data.jf_police_report_version rv ON rv.report_version_id = i.report_version_id
        LEFT JOIN jf_data.jf_police_report rp ON rp.report_id = rv.report_id
       WHERE i.case_id = p_case_id;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        o_report_ver_no := NULL;
        o_agency_ref    := NULL;
    END;

    SELECT COUNT(*),
           NVL(SUM(CASE WHEN a.latest_decision_status != 'PENDING' THEN 1 ELSE 0 END), 0)
      INTO o_allegation_count, o_decided_count
      FROM jf_data.jf_allegation a
     WHERE a.case_id = p_case_id;

    SELECT COUNT(*)
      INTO o_review_required_count
      FROM (
        SELECT d.review_required_flag,
               ROW_NUMBER() OVER (PARTITION BY d.allegation_id ORDER BY d.decision_id DESC) AS rn
          FROM jf_data.jf_allegation_decision d
          JOIN jf_data.jf_allegation a ON a.allegation_id = d.allegation_id
         WHERE a.case_id = p_case_id
      ) x
     WHERE x.rn = 1
       AND x.review_required_flag = 'Y';

    BEGIN
      SELECT p.display_name
        INTO o_assignee
        FROM jf_sec.jf_case_assignment s
        JOIN jf_sec.jf_app_principal p ON p.principal_id = s.assignee_id
       WHERE s.case_id = p_case_id
         AND s.active_flag = 'Y'
         AND s.valid_from <= SYSTIMESTAMP
         AND (s.valid_to IS NULL OR s.valid_to > SYSTIMESTAMP)
       ORDER BY s.assignment_id DESC
       FETCH FIRST 1 ROWS ONLY;
      o_assignee := clip(o_assignee);
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        o_assignee := NULL;
    END;

    BEGIN
      SELECT v.assessment_version_id, v.version_no
        INTO o_latest_aver_id, o_latest_aver_no
        FROM jf_data.jf_assessment_version v
       WHERE v.case_id = p_case_id
       ORDER BY v.version_no DESC
       FETCH FIRST 1 ROWS ONLY;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        o_latest_aver_id := NULL;
        o_latest_aver_no := NULL;
    END;

    BEGIN
      SELECT r.status
        INTO o_release_status
        FROM jf_data.jf_charging_release r
       WHERE r.case_id = p_case_id
       ORDER BY r.release_version DESC
       FETCH FIRST 1 ROWS ONLY;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        o_release_status := 'NONE';
    END;
  END get_case_overview;

  -- ------------------------------------------------------------------
  -- 11. Case allegations with the latest decision
  -- ------------------------------------------------------------------
  PROCEDURE list_case_allegations(
    p_case_id           IN  NUMBER,
    o_count             OUT NUMBER,
    o_allegation_ids    OUT jf_api.jf_types.t_num_tab,
    o_seqs              OUT jf_api.jf_types.t_num_tab,
    o_party_names       OUT jf_api.jf_types.t_vc2_tab,
    o_codes             OUT jf_api.jf_types.t_vc2_tab,
    o_police_text       OUT jf_api.jf_types.t_vc2_tab,
    o_decision_ids      OUT jf_api.jf_types.t_num_tab,
    o_decision_statuses OUT jf_api.jf_types.t_vc2_tab,
    o_reason_codes      OUT jf_api.jf_types.t_vc2_tab,
    o_reason_texts      OUT jf_api.jf_types.t_vc2_tab,
    o_review_required   OUT jf_api.jf_types.t_vc2_tab,
    o_decision_versions OUT jf_api.jf_types.t_num_tab
  ) IS
    v_user  VARCHAR2(128);
    v_unit  NUMBER;
    v_reg   VARCHAR2(30);
    v_pid   NUMBER;
    v_corr  VARCHAR2(60);
    v_tier  VARCHAR2(4);
    v_as    VARCHAR2(30);
    v_ps    VARCHAR2(30);
    v_ver   NUMBER;
    v_cur   NUMBER;
    v_text  BOOLEAN;
    v_idx   PLS_INTEGER := 0;
  BEGIN
    o_count := 0;
    v_pid := require_ctx('LIST_CASE_ALLEGATIONS', TO_CHAR(p_case_id), c_crown_all, 'REGION', v_user, v_unit, v_reg);
    load_case(v_pid, v_user, 'LIST_CASE_ALLEGATIONS', v_reg, p_case_id, v_corr, v_tier, v_as, v_ps, v_ver, v_cur);
    v_text := jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_COUNSEL') = 'Y'
              OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_CROWN_SUP') = 'Y';

    FOR r IN (
      SELECT a.allegation_id,
             ROW_NUMBER() OVER (ORDER BY a.allegation_id) AS seq,
             p.display_name, a.allegation_code, a.summary_text, a.latest_decision_status,
             d.decision_id, d.decision_status, d.reason_code, d.reason_text, d.review_required_flag,
             v.version_no
        FROM jf_data.jf_allegation a
        JOIN jf_data.jf_party p ON p.party_id = a.party_id
        LEFT JOIN (
               SELECT dd.decision_id, dd.allegation_id, dd.assessment_version_id, dd.decision_status,
                      dd.reason_code, dd.reason_text, dd.review_required_flag,
                      ROW_NUMBER() OVER (PARTITION BY dd.allegation_id ORDER BY dd.decision_id DESC) AS rn
                 FROM jf_data.jf_allegation_decision dd
             ) d ON d.allegation_id = a.allegation_id AND d.rn = 1
        LEFT JOIN jf_data.jf_assessment_version v ON v.assessment_version_id = d.assessment_version_id
       WHERE a.case_id = p_case_id
       ORDER BY a.allegation_id
    ) LOOP
      v_idx := v_idx + 1;
      o_allegation_ids(v_idx)    := r.allegation_id;
      o_seqs(v_idx)              := r.seq;
      o_party_names(v_idx)       := clip(r.display_name);
      o_codes(v_idx)             := r.allegation_code;
      o_police_text(v_idx)       := clip(r.summary_text);
      o_decision_ids(v_idx)      := r.decision_id;
      o_decision_statuses(v_idx) := NVL(r.decision_status, r.latest_decision_status);
      o_reason_codes(v_idx)      := NVL(r.reason_code, '-');
      IF v_text THEN
        o_reason_texts(v_idx)    := NVL(clip(r.reason_text), '-');
      ELSE
        o_reason_texts(v_idx)    := '-';
      END IF;
      o_review_required(v_idx)   := NVL(r.review_required_flag, 'N');
      o_decision_versions(v_idx) := r.version_no;
    END LOOP;
    o_count := v_idx;
  END list_case_allegations;

  -- ------------------------------------------------------------------
  -- 12. Decision history of one allegation
  -- ------------------------------------------------------------------
  PROCEDURE list_decision_history(
    p_allegation_id IN  NUMBER,
    o_count         OUT NUMBER,
    o_when          OUT jf_api.jf_types.t_vc2_tab,
    o_status        OUT jf_api.jf_types.t_vc2_tab,
    o_reason_code   OUT jf_api.jf_types.t_vc2_tab,
    o_by            OUT jf_api.jf_types.t_vc2_tab
  ) IS
    v_user  VARCHAR2(128);
    v_unit  NUMBER;
    v_reg   VARCHAR2(30);
    v_pid   NUMBER;
    v_case  NUMBER;
    v_corr  VARCHAR2(60);
    v_tier  VARCHAR2(4);
    v_as    VARCHAR2(30);
    v_ps    VARCHAR2(30);
    v_ver   NUMBER;
    v_cur   NUMBER;
    v_idx   PLS_INTEGER := 0;
  BEGIN
    o_count := 0;
    v_pid := require_ctx('LIST_DECISION_HISTORY', TO_CHAR(p_allegation_id), c_crown_wrk, 'REGION', v_user, v_unit, v_reg);

    BEGIN
      SELECT a.case_id INTO v_case
        FROM jf_data.jf_allegation a
       WHERE a.allegation_id = p_allegation_id;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-004', 'CW_ALLEG_NOT_VISIBLE', 'ALLEGATION', 'LIST_DECISION_HISTORY', TO_CHAR(p_allegation_id));
    END;
    load_case(v_pid, v_user, 'LIST_DECISION_HISTORY', v_reg, v_case, v_corr, v_tier, v_as, v_ps, v_ver, v_cur);

    FOR r IN (
      SELECT d.decided_at, d.decision_status, d.reason_code, p.display_name
        FROM jf_data.jf_allegation_decision d
        JOIN jf_sec.jf_app_principal p ON p.principal_id = d.decided_by
       WHERE d.allegation_id = p_allegation_id
       ORDER BY d.decision_id
    ) LOOP
      v_idx := v_idx + 1;
      o_when(v_idx)        := fmt_db(r.decided_at);
      o_status(v_idx)      := r.decision_status;
      o_reason_code(v_idx) := r.reason_code;
      o_by(v_idx)          := clip(r.display_name);
    END LOOP;
    o_count := v_idx;
  END list_decision_history;

  -- ------------------------------------------------------------------
  -- 13. Case information requests with the latest response
  -- ------------------------------------------------------------------
  PROCEDURE list_case_info_requests(
    p_case_id       IN  NUMBER,
    o_count         OUT NUMBER,
    o_request_ids   OUT jf_api.jf_types.t_num_tab,
    o_prompts       OUT jf_api.jf_types.t_vc2_tab,
    o_status        OUT jf_api.jf_types.t_vc2_tab,
    o_due_at        OUT jf_api.jf_types.t_vc2_tab,
    o_response_text OUT jf_api.jf_types.t_vc2_tab,
    o_responded_at  OUT jf_api.jf_types.t_vc2_tab
  ) IS
    v_user  VARCHAR2(128);
    v_unit  NUMBER;
    v_reg   VARCHAR2(30);
    v_pid   NUMBER;
    v_corr  VARCHAR2(60);
    v_tier  VARCHAR2(4);
    v_as    VARCHAR2(30);
    v_ps    VARCHAR2(30);
    v_ver   NUMBER;
    v_cur   NUMBER;
    v_idx   PLS_INTEGER := 0;
  BEGIN
    o_count := 0;
    v_pid := require_ctx('LIST_CASE_INFO_REQUESTS', TO_CHAR(p_case_id), c_crown_wrk, 'REGION', v_user, v_unit, v_reg);
    load_case(v_pid, v_user, 'LIST_CASE_INFO_REQUESTS', v_reg, p_case_id, v_corr, v_tier, v_as, v_ps, v_ver, v_cur);

    FOR r IN (
      SELECT q.request_id, q.prompt_text, q.status, q.due_at, s.response_text, s.responded_at
        FROM jf_data.jf_information_request q
        LEFT JOIN (
               SELECT x.request_id, x.response_text, x.responded_at,
                      ROW_NUMBER() OVER (PARTITION BY x.request_id ORDER BY x.response_id DESC) AS rn
                 FROM jf_data.jf_information_response x
             ) s ON s.request_id = q.request_id AND s.rn = 1
       WHERE q.correlation_id = v_corr
       ORDER BY q.request_id
    ) LOOP
      v_idx := v_idx + 1;
      o_request_ids(v_idx)   := r.request_id;
      o_prompts(v_idx)       := clip(r.prompt_text);
      o_status(v_idx)        := r.status;
      o_due_at(v_idx)        := fmt_db(r.due_at);
      o_response_text(v_idx) := clip(r.response_text);
      o_responded_at(v_idx)  := fmt_db(r.responded_at);
    END LOOP;
    o_count := v_idx;
  END list_case_info_requests;

  -- ------------------------------------------------------------------
  -- 14. Review queue (JFR_CROWN_SUP only)
  -- A review is the newest assessment version (highest version_no, not the case pointer column) of a case in REVIEW_REQUIRED, in the supervisor's region, created by
  -- somebody else (JF_REVIEW_API.APPROVE_DECISION_VERSION refuses the proposer). Rows the supervisor could not
  -- open through the existing P3 or P4 rules are left out, so the queue never widens those rules.
  -- ------------------------------------------------------------------
  PROCEDURE list_review_queue(
    p_page         IN  NUMBER,
    p_page_size    IN  NUMBER,
    o_total        OUT NUMBER,
    o_count        OUT NUMBER,
    o_aver_ids     OUT jf_api.jf_types.t_num_tab,
    o_case_ids     OUT jf_api.jf_types.t_num_tab,
    o_corr_ids     OUT jf_api.jf_types.t_vc2_tab,
    o_submitted_by OUT jf_api.jf_types.t_vc2_tab,
    o_submitted_at OUT jf_api.jf_types.t_vc2_tab,
    o_row_versions OUT jf_api.jf_types.t_num_tab
  ) IS
    v_user   VARCHAR2(128);
    v_unit   NUMBER;
    v_reg    VARCHAR2(30);
    v_pid    NUMBER;
    v_size   PLS_INTEGER;
    v_offset PLS_INTEGER;
    v_idx    PLS_INTEGER := 0;
  BEGIN
    o_total := 0;
    o_count := 0;
    v_pid := require_ctx('LIST_REVIEW_QUEUE', NULL, 'JFR_CROWN_SUP', 'REGION', v_user, v_unit, v_reg);
    norm_page(p_page, p_page_size, v_size, v_offset);

    SELECT COUNT(*) INTO o_total
      FROM jf_data.jf_prosecution_case c
      JOIN jf_data.jf_region g ON g.region_id = c.region_id
      JOIN jf_data.jf_assessment_version v ON v.case_id = c.case_id
                                               AND v.version_no = (SELECT MAX(w.version_no) FROM jf_data.jf_assessment_version w WHERE w.case_id = c.case_id)
     WHERE g.region_code = v_reg
       AND c.assessment_status = 'REVIEW_REQUIRED'
       AND v.created_by != v_pid
       AND (c.sensitivity_tier != 'P4' OR jf_sec.jf_sec_pkg.can_access_p4_sealed(v_pid, c.correlation_id) = 'Y')
       AND (c.sensitivity_tier != 'P3' OR jf_sec.jf_sec_pkg.can_access_p3_crown(v_pid, c.case_id) = 'Y');

    FOR r IN (
      SELECT v.assessment_version_id, c.case_id, c.correlation_id, p.display_name, v.created_at, c.row_version
        FROM jf_data.jf_prosecution_case c
        JOIN jf_data.jf_region g ON g.region_id = c.region_id
        JOIN jf_data.jf_assessment_version v ON v.case_id = c.case_id
                                               AND v.version_no = (SELECT MAX(w.version_no) FROM jf_data.jf_assessment_version w WHERE w.case_id = c.case_id)
        JOIN jf_sec.jf_app_principal p ON p.principal_id = v.created_by
       WHERE g.region_code = v_reg
         AND c.assessment_status = 'REVIEW_REQUIRED'
         AND v.created_by != v_pid
         AND (c.sensitivity_tier != 'P4' OR jf_sec.jf_sec_pkg.can_access_p4_sealed(v_pid, c.correlation_id) = 'Y')
         AND (c.sensitivity_tier != 'P3' OR jf_sec.jf_sec_pkg.can_access_p3_crown(v_pid, c.case_id) = 'Y')
       ORDER BY v.created_at, v.assessment_version_id
      OFFSET v_offset ROWS FETCH NEXT v_size ROWS ONLY
    ) LOOP
      v_idx := v_idx + 1;
      o_aver_ids(v_idx)     := r.assessment_version_id;
      o_case_ids(v_idx)     := r.case_id;
      o_corr_ids(v_idx)     := r.correlation_id;
      o_submitted_by(v_idx) := clip(r.display_name);
      o_submitted_at(v_idx) := fmt_db(r.created_at);
      o_row_versions(v_idx) := r.row_version;
    END LOOP;
    o_count := v_idx;
  END list_review_queue;

  -- ------------------------------------------------------------------
  -- 15. Counsel choices (same eligibility as JF_CROWN_API.ACCEPT_AND_ROUTE: active JFR_COUNSEL in the same region)
  -- ------------------------------------------------------------------
  PROCEDURE list_counsel_choices(
    o_count         OUT NUMBER,
    o_principal_ids OUT jf_api.jf_types.t_num_tab,
    o_names         OUT jf_api.jf_types.t_vc2_tab
  ) IS
    v_user VARCHAR2(128);
    v_unit NUMBER;
    v_reg  VARCHAR2(30);
    v_pid  NUMBER;
    v_idx  PLS_INTEGER := 0;
  BEGIN
    o_count := 0;
    v_pid := require_ctx('LIST_COUNSEL_CHOICES', NULL, 'JFR_INTAKE,JFR_CROWN_SUP', 'REGION', v_user, v_unit, v_reg);

    FOR r IN (
      SELECT p.principal_id, p.display_name
        FROM jf_sec.jf_app_principal p
       WHERE p.active_flag = 'Y'
         AND EXISTS (
               SELECT 1
                 FROM jf_sec.jf_membership m
                WHERE m.principal_id = p.principal_id
                  AND m.role_code = 'JFR_COUNSEL'
                  AND m.region_code = v_reg
                  AND m.active_flag = 'Y'
                  AND m.effective_from <= SYSTIMESTAMP
                  AND (m.effective_to IS NULL OR m.effective_to > SYSTIMESTAMP))
       ORDER BY p.display_name, p.principal_id
       FETCH FIRST 200 ROWS ONLY
    ) LOOP
      v_idx := v_idx + 1;
      o_principal_ids(v_idx) := r.principal_id;
      o_names(v_idx)         := clip(r.display_name);
    END LOOP;
    o_count := v_idx;
  END list_counsel_choices;

  -- ------------------------------------------------------------------
  -- 16. Reason codes (JF_CROWN_API.PROPOSE_ALLEGATION_DECISION only requires a non-empty code; the signed list
  --     is the DECISION_REASON domain of JF_CONFIG_LOOKUP)
  -- ------------------------------------------------------------------
  PROCEDURE list_reason_codes(
    o_count  OUT NUMBER,
    o_codes  OUT jf_api.jf_types.t_vc2_tab,
    o_labels OUT jf_api.jf_types.t_vc2_tab
  ) IS
    v_user VARCHAR2(128);
    v_unit NUMBER;
    v_reg  VARCHAR2(30);
    v_pid  NUMBER;
    v_idx  PLS_INTEGER := 0;
  BEGIN
    o_count := 0;
    v_pid := require_ctx('LIST_REASON_CODES', NULL, c_crown_wrk, 'NONE', v_user, v_unit, v_reg);

    FOR r IN (
      SELECT k.lookup_code, k.display_label
        FROM jf_data.jf_config_lookup k
       WHERE k.domain_code = 'DECISION_REASON'
         AND k.active_flag = 'Y'
       ORDER BY k.sort_order, k.lookup_code
    ) LOOP
      v_idx := v_idx + 1;
      o_codes(v_idx)  := r.lookup_code;
      o_labels(v_idx) := clip(r.display_label);
    END LOOP;
    o_count := v_idx;
  END list_reason_codes;

END jf_casework_api;
/

-- =========================================================================
-- Grants: EXECUTE only, to the application roles that may call the package (no PUBLIC, no table grants).
-- Registry, scheduler, clerk, records, audit, access admin and the report worker receive nothing.
-- The roles below already hold EXECUTE on JF_TYPES (09_api_grants.sql).
-- =========================================================================

GRANT EXECUTE ON jf_api.jf_casework_api TO jfr_police, jfr_police_sup;
GRANT EXECUTE ON jf_api.jf_casework_api TO jfr_intake;
GRANT EXECUTE ON jf_api.jf_casework_api TO jfr_counsel, jfr_crown_sup;
GRANT EXECUTE ON jf_api.jf_casework_api TO jf_build;
