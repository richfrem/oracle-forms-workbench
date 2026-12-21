-- JusticeFlow Wave 2 spike: JF_API types and packages.
-- Run as DB_USER (admin).
-- IMPORTANT: NO COMMIT or ROLLBACK inside reusable API packages (JF-TXN-004).

-- Internal cross-schema grants needed by JF_API definer-rights packages.
-- ZERO grants to runtime roles/users here (those live solely in 05_grants.sql).
GRANT EXECUTE ON jf_sec.jf_sec_pkg TO jf_api;
GRANT SELECT, UPDATE ON jf_sec.jf_app_principal TO jf_api;
GRANT SELECT ON jf_sec.jf_membership TO jf_api;
GRANT SELECT, UPDATE ON jf_sec.jf_case_assignment TO jf_api;
GRANT SELECT, INSERT, UPDATE ON jf_data.jf_spike_case TO jf_api;
GRANT SELECT, INSERT ON jf_data.jf_spike_timeline TO jf_api;
GRANT SELECT, INSERT, UPDATE ON jf_data.jf_report_job TO jf_api;
GRANT SELECT, INSERT ON jf_data.jf_report_job_row TO jf_api;

-- SQL-level object/table types for pipelined GET_CLAIMED_ROWS (usable in Oracle Reports SQL).
CREATE OR REPLACE TYPE jf_api.jf_rpt_row_obj AS OBJECT (
  job_id       NUMBER(12),
  seq_no       NUMBER(10),
  case_id      NUMBER(12),
  case_ref     VARCHAR2(40),
  title        VARCHAR2(200),
  region_code  VARCHAR2(20),
  status_code  VARCHAR2(30)
);
/

CREATE OR REPLACE TYPE jf_api.jf_rpt_row_tab AS TABLE OF jf_api.jf_rpt_row_obj;
/

-- =========================
-- JF_API.JF_TYPES
-- =========================
CREATE OR REPLACE PACKAGE jf_api.jf_types AS
  TYPE t_num_tab IS TABLE OF NUMBER INDEX BY PLS_INTEGER;
  TYPE t_vc2_tab IS TABLE OF VARCHAR2(400) INDEX BY PLS_INTEGER;
END jf_types;
/

-- =========================
-- JF_API.JF_SPIKE_API
-- =========================
CREATE OR REPLACE PACKAGE jf_api.jf_spike_api AUTHID DEFINER AS
  c_stale_version_code CONSTANT NUMBER := -20135;

  PROCEDURE list_cases_page(
    p_page        IN  NUMBER,
    p_page_size   IN  NUMBER,
    o_total_count OUT NUMBER,
    o_row_count   OUT NUMBER,
    o_case_ids    OUT jf_api.jf_types.t_num_tab,
    o_case_refs   OUT jf_api.jf_types.t_vc2_tab,
    o_titles      OUT jf_api.jf_types.t_vc2_tab,
    o_regions     OUT jf_api.jf_types.t_vc2_tab,
    o_statuses    OUT jf_api.jf_types.t_vc2_tab,
    o_versions    OUT jf_api.jf_types.t_num_tab
  );

  PROCEDURE get_case_detail(
    p_case_id      IN  NUMBER,
    o_case_ref     OUT VARCHAR2,
    o_title        OUT VARCHAR2,
    o_region       OUT VARCHAR2,
    o_status       OUT VARCHAR2,
    o_version      OUT NUMBER,
    o_stages       OUT VARCHAR2,
    o_states       OUT VARCHAR2,
    o_timeline_str OUT VARCHAR2
  );

  PROCEDURE update_case_title(
    p_case_id          IN  NUMBER,
    p_expected_version IN  NUMBER,
    p_new_title        IN  VARCHAR2,
    o_new_version      OUT NUMBER,
    o_corr_id          OUT VARCHAR2
  );

  PROCEDURE handle_ui_action(
    p_case_id     IN  NUMBER,
    p_action_code IN  VARCHAR2,
    p_event_id    IN  NUMBER DEFAULT NULL,
    o_message     OUT VARCHAR2
  );
END jf_spike_api;
/

CREATE OR REPLACE PACKAGE BODY jf_api.jf_spike_api AS

  FUNCTION caller_username RETURN VARCHAR2 IS
  BEGIN
    RETURN UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
  END caller_username;

  -- Safe plain-text sanitizer for pipe/tilde-delimited timeline strings.
  FUNCTION clean_token(p_text IN VARCHAR2, p_max_len IN PLS_INTEGER) RETURN VARCHAR2 IS
    v_out VARCHAR2(400);
  BEGIN
    v_out := REPLACE(REPLACE(REPLACE(REPLACE(NVL(p_text, ''), '|', ' '), '~', ' '), CHR(10), ' '), CHR(13), ' ');
    RETURN SUBSTR(v_out, 1, p_max_len);
  END clean_token;

  PROCEDURE list_cases_page(
    p_page        IN  NUMBER,
    p_page_size   IN  NUMBER,
    o_total_count OUT NUMBER,
    o_row_count   OUT NUMBER,
    o_case_ids    OUT jf_api.jf_types.t_num_tab,
    o_case_refs   OUT jf_api.jf_types.t_vc2_tab,
    o_titles      OUT jf_api.jf_types.t_vc2_tab,
    o_regions     OUT jf_api.jf_types.t_vc2_tab,
    o_statuses    OUT jf_api.jf_types.t_vc2_tab,
    o_versions    OUT jf_api.jf_types.t_num_tab
  ) IS
    v_actor  VARCHAR2(128) := caller_username;
    v_pid    NUMBER;
    v_page   PLS_INTEGER := GREATEST(TRUNC(NVL(p_page, 1)), 1);
    v_size   PLS_INTEGER := LEAST(GREATEST(TRUNC(NVL(p_page_size, 25)), 1), 100);
    v_offset PLS_INTEGER;
    v_idx    PLS_INTEGER := 0;
  BEGIN
    o_total_count := 0;
    o_row_count   := 0;

    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_actor);
    IF v_pid IS NULL THEN
      RETURN;
    END IF;

    -- JF-SEC-003: strict per-case assignment join (in addition to VPD policy).
    SELECT COUNT(*)
      INTO o_total_count
      FROM jf_data.jf_spike_case c
     WHERE jf_sec.jf_sec_pkg.is_principal_authorized_case(v_pid, c.case_id) = 'Y';

    v_offset := (v_page - 1) * v_size;

    FOR r IN (
      SELECT c.case_id, c.case_ref, c.title, c.region_code, c.status_code, c.version_no
        FROM jf_data.jf_spike_case c
       WHERE jf_sec.jf_sec_pkg.is_principal_authorized_case(v_pid, c.case_id) = 'Y'
       ORDER BY c.case_id
      OFFSET v_offset ROWS FETCH NEXT v_size ROWS ONLY
    ) LOOP
      v_idx := v_idx + 1;
      o_case_ids(v_idx)  := r.case_id;
      o_case_refs(v_idx) := r.case_ref;
      o_titles(v_idx)    := r.title;
      o_regions(v_idx)   := r.region_code;
      o_statuses(v_idx)  := r.status_code;
      o_versions(v_idx)  := r.version_no;
    END LOOP;

    o_row_count := v_idx;
  END list_cases_page;

  PROCEDURE get_case_detail(
    p_case_id      IN  NUMBER,
    o_case_ref     OUT VARCHAR2,
    o_title        OUT VARCHAR2,
    o_region       OUT VARCHAR2,
    o_status       OUT VARCHAR2,
    o_version      OUT NUMBER,
    o_stages       OUT VARCHAR2,
    o_states       OUT VARCHAR2,
    o_timeline_str OUT VARCHAR2
  ) IS
    v_actor VARCHAR2(128) := caller_username;
    v_pid   NUMBER;
    v_buf   VARCHAR2(32000) := '';
    v_entry VARCHAR2(600);
    v_cnt   PLS_INTEGER := 0;
  BEGIN
    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_actor);
    IF v_pid IS NULL THEN
      -- JF-SEC-004: uniform denial for unmapped/inactive principal.
      jf_sec.jf_sec_pkg.raise_public_denial(v_actor, 'JF-SEC-003', 'PRINCIPAL_INACTIVE', 'GET_CASE_DETAIL', p_case_id);
    END IF;

    IF jf_sec.jf_sec_pkg.is_principal_authorized_case(v_pid, p_case_id) != 'Y' THEN
      -- JF-SEC-004: uniform denial whether case is nonexistent, revoked, or assigned to another counsel.
      jf_sec.jf_sec_pkg.raise_public_denial(v_actor, 'JF-SEC-003', 'CASE_NOT_AUTHORIZED', 'GET_CASE_DETAIL', p_case_id);
    END IF;

    BEGIN
      SELECT c.case_ref, c.title, c.region_code, c.status_code, c.version_no, c.stages_str, c.states_str
        INTO o_case_ref, o_title, o_region, o_status, o_version, o_stages, o_states
        FROM jf_data.jf_spike_case c
       WHERE c.case_id = p_case_id;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_actor, 'JF-SEC-004', 'CASE_NOT_FOUND', 'GET_CASE_DETAIL', p_case_id);
    END;

    -- Bounded plain-text timeline (max 50 items, safely truncated).
    FOR e IN (
      SELECT t.event_id,
             TO_CHAR(t.event_ts, 'YYYY-MM-DD HH24:MI:SS') AS ts_str,
             t.actor_display,
             t.category_code,
             t.summary_text
        FROM jf_data.jf_spike_timeline t
       WHERE t.case_id = p_case_id
       ORDER BY t.event_ts DESC, t.event_id DESC
       FETCH FIRST 50 ROWS ONLY
    ) LOOP
      v_entry := e.event_id || '~'
                 || clean_token(e.ts_str, 20) || '~'
                 || clean_token(e.actor_display, 40) || '~'
                 || clean_token(e.category_code, 20) || '~'
                 || clean_token(e.summary_text, 120);
      IF v_cnt = 0 THEN
        v_buf := v_entry;
      ELSIF LENGTH(v_buf) + 1 + LENGTH(v_entry) <= 31500 THEN
        v_buf := v_buf || '|' || v_entry;
      ELSE
        EXIT;
      END IF;
      v_cnt := v_cnt + 1;
    END LOOP;

    o_timeline_str := v_buf;
  END get_case_detail;

  -- JF-SEC-006: deterministic lock order (1) principal -> (2) assignment -> (3) case,
  --             then revalidate active principal + active assignment + expected_version.
  -- JF-TXN-002: optimistic locking raises ORA-20135 on stale version.
  -- JF-TXN-004: NO COMMIT/ROLLBACK inside package.
  PROCEDURE update_case_title(
    p_case_id          IN  NUMBER,
    p_expected_version IN  NUMBER,
    p_new_title        IN  VARCHAR2,
    o_new_version      OUT NUMBER,
    o_corr_id          OUT VARCHAR2
  ) IS
    v_actor       VARCHAR2(128) := caller_username;
    v_pid         NUMBER;
    v_p_active    CHAR(1);
    v_a_active    CHAR(1);
    v_display     VARCHAR2(120);
    v_cur_ver     NUMBER;
    v_clean_title VARCHAR2(200);
    v_corr        VARCHAR2(32) := SUBSTR(RAWTOHEX(SYS_GUID()), 1, 16);
  BEGIN
    v_clean_title := TRIM(p_new_title);
    IF v_clean_title IS NULL OR LENGTH(v_clean_title) > 200 THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_actor, 'JF-SEC-013', 'INVALID_TITLE_INPUT', 'UPDATE_CASE_TITLE', p_case_id);
    END IF;

    -- Lock (1): caller principal row.
    BEGIN
      SELECT p.principal_id, p.active_flag, p.display_name
        INTO v_pid, v_p_active, v_display
        FROM jf_sec.jf_app_principal p
       WHERE p.db_username = v_actor
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_actor, 'JF-SEC-006', 'PRINCIPAL_MISSING_AT_MUTATION', 'UPDATE_CASE_TITLE', p_case_id);
    END;

    -- Lock (2): caller case assignment row.
    BEGIN
      SELECT a.active_flag
        INTO v_a_active
        FROM jf_sec.jf_case_assignment a
       WHERE a.case_id = p_case_id
         AND a.principal_id = v_pid
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_actor, 'JF-SEC-006', 'ASSIGNMENT_MISSING_AT_MUTATION', 'UPDATE_CASE_TITLE', p_case_id);
    END;

    -- Re-evaluate principal + assignment + membership AFTER acquiring locks.
    IF v_p_active != 'Y' OR v_a_active != 'Y'
       OR jf_sec.jf_sec_pkg.is_principal_authorized_case(v_pid, p_case_id) != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_actor, 'JF-SEC-006', 'REVOKED_OR_INACTIVE_AT_MUTATION', 'UPDATE_CASE_TITLE', p_case_id);
    END IF;

    -- Lock (3): case row (VPD-filtered).
    BEGIN
      SELECT c.version_no
        INTO v_cur_ver
        FROM jf_data.jf_spike_case c
       WHERE c.case_id = p_case_id
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_actor, 'JF-SEC-006', 'CASE_MISSING_AT_MUTATION', 'UPDATE_CASE_TITLE', p_case_id);
    END;

    IF v_cur_ver != NVL(p_expected_version, -1) THEN
      jf_sec.jf_sec_pkg.log_denial_audit(v_actor, 'JF-TXN-002', 'STALE_VERSION', 'UPDATE_CASE_TITLE', p_case_id);
      RAISE_APPLICATION_ERROR(
        c_stale_version_code,
        'JF-TXN-002: Case version conflict; refresh and retry'
      );
    END IF;

    UPDATE jf_data.jf_spike_case c
       SET c.title      = v_clean_title,
           c.version_no = c.version_no + 1,
           c.updated_by = v_actor,
           c.updated_at = SYSTIMESTAMP
     WHERE c.case_id = p_case_id
     RETURNING c.version_no INTO o_new_version;

    INSERT INTO jf_data.jf_spike_timeline (
      case_id, event_ts, actor_display, category_code, summary_text
    ) VALUES (
      p_case_id, SYSTIMESTAMP, v_display, 'UPDATE', 'Case title updated (ref ' || v_corr || ')'
    );

    o_corr_id := v_corr;
  END update_case_title;

  -- JF-SEC-013: strict action allowlist; JF-SEC-008: verify event belongs to authorized case.
  PROCEDURE handle_ui_action(
    p_case_id     IN  NUMBER,
    p_action_code IN  VARCHAR2,
    p_event_id    IN  NUMBER DEFAULT NULL,
    o_message     OUT VARCHAR2
  ) IS
    v_actor VARCHAR2(128) := caller_username;
    v_pid   NUMBER;
    v_act   VARCHAR2(40) := UPPER(TRIM(p_action_code));
    v_cnt   PLS_INTEGER;
  BEGIN
    IF v_act NOT IN ('OPEN_STAGE', 'SELECT_EVENT') OR v_act IS NULL THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_actor, 'JF-SEC-013', 'ACTION_NOT_ALLOWLISTED', 'HANDLE_UI_ACTION', p_case_id);
    END IF;

    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_actor);
    IF v_pid IS NULL OR jf_sec.jf_sec_pkg.is_principal_authorized_case(v_pid, p_case_id) != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_actor, 'JF-SEC-008', 'ACTION_CASE_UNAUTHORIZED', 'HANDLE_UI_ACTION', p_case_id);
    END IF;

    IF p_event_id IS NOT NULL THEN
      SELECT COUNT(*)
        INTO v_cnt
        FROM jf_data.jf_spike_timeline t
       WHERE t.event_id = p_event_id
         AND t.case_id = p_case_id;
      IF v_cnt = 0 THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_actor, 'JF-SEC-008', 'EVENT_CASE_MISMATCH', 'HANDLE_UI_ACTION', p_case_id);
      END IF;
    END IF;

    o_message := 'OK:' || v_act;
  END handle_ui_action;

END jf_spike_api;
/

-- =========================
-- JF_API.JF_SEC_ADMIN_API (granted ONLY to JFR_CROWN_SUP)
-- =========================
CREATE OR REPLACE PACKAGE jf_api.jf_sec_admin_api AUTHID DEFINER AS
  PROCEDURE revoke_case_assignment(
    p_target_username IN VARCHAR2,
    p_case_id         IN NUMBER,
    p_reason          IN VARCHAR2
  );

  PROCEDURE restore_case_assignment(
    p_target_username IN VARCHAR2,
    p_case_id         IN NUMBER
  );
END jf_sec_admin_api;
/

CREATE OR REPLACE PACKAGE BODY jf_api.jf_sec_admin_api AS

  -- JF-SEC-006 / JF-TXN-004: locks (1) AFFECTED principal -> (2) AFFECTED assignment -> (3) case.
  -- NO COMMIT inside package (caller owns transaction).
  PROCEDURE revoke_case_assignment(
    p_target_username IN VARCHAR2,
    p_case_id         IN NUMBER,
    p_reason          IN VARCHAR2
  ) IS
    v_actor  VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_target VARCHAR2(128) := UPPER(TRIM(p_target_username));
    v_region VARCHAR2(20);
    v_t_pid  NUMBER;
    v_a_id   NUMBER;
    v_c_id   NUMBER;
  BEGIN
    v_region := jf_sec.jf_sec_pkg.get_case_region(p_case_id);
    IF v_region IS NULL OR jf_sec.jf_sec_pkg.is_caller_region_sup(v_actor, v_region) != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_actor, 'JF-SEC-003', 'NOT_REGION_SUPERVISOR', 'REVOKE_CASE_ASSIGNMENT', p_case_id, v_target);
    END IF;

    -- Lock (1): affected principal row (NOT the supervisor's).
    BEGIN
      SELECT p.principal_id
        INTO v_t_pid
        FROM jf_sec.jf_app_principal p
       WHERE p.db_username = v_target
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_actor, 'JF-SEC-004', 'TARGET_PRINCIPAL_NOT_FOUND', 'REVOKE_CASE_ASSIGNMENT', p_case_id, v_target);
    END;

    -- Lock (2): affected assignment row.
    BEGIN
      SELECT a.assignment_id
        INTO v_a_id
        FROM jf_sec.jf_case_assignment a
       WHERE a.case_id = p_case_id
         AND a.principal_id = v_t_pid
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_actor, 'JF-SEC-004', 'TARGET_ASSIGNMENT_NOT_FOUND', 'REVOKE_CASE_ASSIGNMENT', p_case_id, v_target);
    END;

    -- Lock (3): case row (same lock order as UPDATE_CASE_TITLE).
    SELECT c.case_id
      INTO v_c_id
      FROM jf_data.jf_spike_case c
     WHERE c.case_id = p_case_id
     FOR UPDATE WAIT 5;

    UPDATE jf_sec.jf_case_assignment a
       SET a.active_flag   = 'N',
           a.revoked_at    = SYSTIMESTAMP,
           a.revoke_reason = SUBSTR(NVL(p_reason, 'Revoked by supervisor'), 1, 240)
     WHERE a.assignment_id = v_a_id;

    jf_sec.jf_sec_pkg.log_audit_event(
      p_actor         => v_actor,
      p_rule_id       => 'JF-SEC-006',
      p_internal_code => 'ASSIGNMENT_REVOKED',
      p_operation     => 'REVOKE_CASE_ASSIGNMENT',
      p_outcome       => 'REVOKE',
      p_case_id       => p_case_id,
      p_target        => v_target
    );
  END revoke_case_assignment;

  PROCEDURE restore_case_assignment(
    p_target_username IN VARCHAR2,
    p_case_id         IN NUMBER
  ) IS
    v_actor  VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_target VARCHAR2(128) := UPPER(TRIM(p_target_username));
    v_region VARCHAR2(20);
    v_t_pid  NUMBER;
    v_a_id   NUMBER;
    v_c_id   NUMBER;
  BEGIN
    v_region := jf_sec.jf_sec_pkg.get_case_region(p_case_id);
    IF v_region IS NULL OR jf_sec.jf_sec_pkg.is_caller_region_sup(v_actor, v_region) != 'Y' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_actor, 'JF-SEC-003', 'NOT_REGION_SUPERVISOR', 'RESTORE_CASE_ASSIGNMENT', p_case_id, v_target);
    END IF;

    -- Lock (1): affected principal row.
    BEGIN
      SELECT p.principal_id
        INTO v_t_pid
        FROM jf_sec.jf_app_principal p
       WHERE p.db_username = v_target
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_actor, 'JF-SEC-004', 'TARGET_PRINCIPAL_NOT_FOUND', 'RESTORE_CASE_ASSIGNMENT', p_case_id, v_target);
    END;

    -- Lock (2): affected assignment row.
    BEGIN
      SELECT a.assignment_id
        INTO v_a_id
        FROM jf_sec.jf_case_assignment a
       WHERE a.case_id = p_case_id
         AND a.principal_id = v_t_pid
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_actor, 'JF-SEC-004', 'TARGET_ASSIGNMENT_NOT_FOUND', 'RESTORE_CASE_ASSIGNMENT', p_case_id, v_target);
    END;

    -- Lock (3): case row.
    SELECT c.case_id
      INTO v_c_id
      FROM jf_data.jf_spike_case c
     WHERE c.case_id = p_case_id
     FOR UPDATE WAIT 5;

    UPDATE jf_sec.jf_case_assignment a
       SET a.active_flag   = 'Y',
           a.revoked_at    = NULL,
           a.revoke_reason = NULL
     WHERE a.assignment_id = v_a_id;

    jf_sec.jf_sec_pkg.log_audit_event(
      p_actor         => v_actor,
      p_rule_id       => 'JF-SEC-006',
      p_internal_code => 'ASSIGNMENT_RESTORED',
      p_operation     => 'RESTORE_CASE_ASSIGNMENT',
      p_outcome       => 'RESTORE',
      p_case_id       => p_case_id,
      p_target        => v_target
    );
  END restore_case_assignment;

END jf_sec_admin_api;
/

-- =========================
-- JF_API.JF_REPORT_API (trusted job-claim report isolation)
-- =========================
CREATE OR REPLACE PACKAGE jf_api.jf_report_api AUTHID DEFINER AS
  PROCEDURE create_job(
    p_report_code IN  VARCHAR2,
    p_ttl_seconds IN  NUMBER DEFAULT 900,
    o_job_id      OUT NUMBER
  );

  PROCEDURE claim_job(
    p_job_id      IN  NUMBER,
    o_claim_token OUT VARCHAR2
  );

  FUNCTION get_claimed_rows(
    p_job_id      IN NUMBER,
    p_claim_token IN VARCHAR2
  ) RETURN jf_api.jf_rpt_row_tab PIPELINED;

  PROCEDURE complete_job(
    p_job_id      IN NUMBER,
    p_claim_token IN VARCHAR2,
    p_output_hash IN VARCHAR2
  );

  PROCEDURE get_output_meta(
    p_job_id      IN  NUMBER,
    o_status      OUT VARCHAR2,
    o_row_count   OUT NUMBER,
    o_output_hash OUT VARCHAR2
  );
END jf_report_api;
/

CREATE OR REPLACE PACKAGE BODY jf_api.jf_report_api AS

  FUNCTION sha256_hex(p_val IN VARCHAR2) RETURN VARCHAR2 IS
    v_hex VARCHAR2(128);
  BEGIN
    SELECT STANDARD_HASH(p_val, 'SHA256') INTO v_hex FROM dual;
    RETURN LOWER(v_hex);
  END sha256_hex;

  -- JF-SEC-011: worker account and unmapped/inactive users cannot create jobs.
  PROCEDURE create_job(
    p_report_code IN  VARCHAR2,
    p_ttl_seconds IN  NUMBER DEFAULT 900,
    o_job_id      OUT NUMBER
  ) IS
    v_actor VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_pid   NUMBER;
    v_ttl   NUMBER := LEAST(GREATEST(NVL(p_ttl_seconds, 900), 1), 3600);
  BEGIN
    IF v_actor = 'JF_REPORT_SVC' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_actor, 'JF-SEC-011', 'WORKER_CANNOT_CREATE_JOB', 'CREATE_JOB');
    END IF;

    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_actor);
    IF v_pid IS NULL THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_actor, 'JF-SEC-011', 'UNMAPPED_PRINCIPAL_CREATE_JOB', 'CREATE_JOB');
    END IF;

    INSERT INTO jf_data.jf_report_job (
      report_code, requester_principal_id, status_code, expires_at
    ) VALUES (
      SUBSTR(NVL(UPPER(TRIM(p_report_code)), 'CASE_SUMMARY'), 1, 40),
      v_pid,
      'PENDING',
      SYSTIMESTAMP + NUMTODSINTERVAL(v_ttl, 'SECOND')
    )
    RETURNING job_id INTO o_job_id;
  END create_job;

  -- JF-SEC-011: only JF_REPORT_SVC can claim PENDING, unexpired jobs whose requester has active scope.
  -- Uses ACCESSIBLE BY-restricted JF_RPT_CTX cleared on BOTH normal return and exception paths.
  PROCEDURE claim_job(
    p_job_id      IN  NUMBER,
    o_claim_token OUT VARCHAR2
  ) IS
    v_actor      VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_req_pid    NUMBER;
    v_status     VARCHAR2(20);
    v_expires_at TIMESTAMP(6);
    v_token      VARCHAR2(32);
    v_token_hash VARCHAR2(128);
    v_seq        PLS_INTEGER := 0;
  BEGIN
    IF v_actor != 'JF_REPORT_SVC' THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_actor, 'JF-SEC-011', 'NON_WORKER_CLAIM_ATTEMPT', 'CLAIM_JOB');
    END IF;

    BEGIN
      SELECT j.requester_principal_id, j.status_code, j.expires_at
        INTO v_req_pid, v_status, v_expires_at
        FROM jf_data.jf_report_job j
       WHERE j.job_id = p_job_id
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_actor, 'JF-SEC-011', 'JOB_NOT_FOUND_AT_CLAIM', 'CLAIM_JOB');
    END;

    IF v_status != 'PENDING' OR v_expires_at <= SYSTIMESTAMP THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_actor, 'JF-SEC-011', 'JOB_NOT_PENDING_OR_EXPIRED', 'CLAIM_JOB');
    END IF;

    -- Revalidate requester is still active before materializing scoped rows.
    IF jf_sec.jf_sec_pkg.get_active_region(v_req_pid) IS NULL THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_actor, 'JF-SEC-011', 'REQUESTER_INACTIVE_AT_CLAIM', 'CLAIM_JOB');
    END IF;

    -- Generate 32-hex claim token (SHA-256 of two SYS_GUIDs + timestamp + job_id).
    v_token := SUBSTR(
      sha256_hex(RAWTOHEX(SYS_GUID()) || ':' || RAWTOHEX(SYS_GUID()) || ':'
                 || TO_CHAR(SYSTIMESTAMP, 'YYYYMMDDHH24MISSFF9') || ':' || TO_CHAR(p_job_id)),
      1, 32
    );
    v_token_hash := sha256_hex(v_token);

    BEGIN
      jf_sec.jf_sec_pkg.set_claim_context(p_job_id, v_req_pid);

      FOR r IN (
        SELECT c.case_id, c.case_ref, c.title, c.region_code, c.status_code
          FROM jf_data.jf_spike_case c
         WHERE jf_sec.jf_sec_pkg.is_principal_authorized_case(v_req_pid, c.case_id) = 'Y'
         ORDER BY c.case_id
      ) LOOP
        v_seq := v_seq + 1;
        INSERT INTO jf_data.jf_report_job_row (
          job_id, seq_no, case_id, case_ref, title, region_code, status_code
        ) VALUES (
          p_job_id, v_seq, r.case_id, r.case_ref, r.title, r.region_code, r.status_code
        );
      END LOOP;

      jf_sec.jf_sec_pkg.clear_claim_context;
    EXCEPTION
      WHEN OTHERS THEN
        jf_sec.jf_sec_pkg.clear_claim_context;
        RAISE;
    END;

    -- Refuse claim if requester has zero currently authorized cases (e.g. revoked before claim).
    IF v_seq = 0 THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_actor, 'JF-SEC-011', 'REQUESTER_ZERO_SCOPE_AT_CLAIM', 'CLAIM_JOB');
    END IF;

    UPDATE jf_data.jf_report_job j
       SET j.assigned_worker_username = v_actor,
           j.status_code              = 'CLAIMED',
           j.claim_token_hash         = v_token_hash,
           j.row_count                = v_seq,
           j.claimed_at               = SYSTIMESTAMP
     WHERE j.job_id = p_job_id;

    o_claim_token := v_token;
  END claim_job;

  -- JF-SEC-011: returns 0 rows on ANY caller/status/expiry/hash/scope mismatch.
  FUNCTION get_claimed_rows(
    p_job_id      IN NUMBER,
    p_claim_token IN VARCHAR2
  ) RETURN jf_api.jf_rpt_row_tab PIPELINED IS
    v_actor      VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_req_pid    NUMBER;
    v_status     VARCHAR2(20);
    v_hash       VARCHAR2(128);
    v_expires_at TIMESTAMP(6);
    v_worker     VARCHAR2(128);
  BEGIN
    IF v_actor != 'JF_REPORT_SVC' OR p_claim_token IS NULL THEN
      RETURN;
    END IF;

    BEGIN
      SELECT j.requester_principal_id, j.status_code, j.claim_token_hash,
             j.expires_at, j.assigned_worker_username
        INTO v_req_pid, v_status, v_hash, v_expires_at, v_worker
        FROM jf_data.jf_report_job j
       WHERE j.job_id = p_job_id;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        RETURN;
    END;

    IF v_status != 'CLAIMED'
       OR v_worker != v_actor
       OR v_expires_at <= SYSTIMESTAMP
       OR v_hash IS NULL
       OR v_hash != sha256_hex(p_claim_token) THEN
      RETURN;
    END IF;

    FOR r IN (
      SELECT jr.job_id, jr.seq_no, jr.case_id, jr.case_ref, jr.title, jr.region_code, jr.status_code
        FROM jf_data.jf_report_job_row jr
       WHERE jr.job_id = p_job_id
         AND jf_sec.jf_sec_pkg.is_principal_authorized_case(v_req_pid, jr.case_id) = 'Y'
       ORDER BY jr.seq_no
    ) LOOP
      PIPE ROW (jf_api.jf_rpt_row_obj(
        r.job_id, r.seq_no, r.case_id, r.case_ref, r.title, r.region_code, r.status_code
      ));
    END LOOP;

    RETURN;
  END get_claimed_rows;

  -- JF-SEC-011: transitions CLAIMED -> COMPLETED and clears claim_token_hash so token cannot be reused.
  PROCEDURE complete_job(
    p_job_id      IN NUMBER,
    p_claim_token IN VARCHAR2,
    p_output_hash IN VARCHAR2
  ) IS
    v_actor  VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_status VARCHAR2(20);
    v_hash   VARCHAR2(128);
    v_worker VARCHAR2(128);
  BEGIN
    IF v_actor != 'JF_REPORT_SVC' OR p_claim_token IS NULL THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_actor, 'JF-SEC-011', 'UNAUTHORIZED_COMPLETE_JOB', 'COMPLETE_JOB');
    END IF;

    BEGIN
      SELECT j.status_code, j.claim_token_hash, j.assigned_worker_username
        INTO v_status, v_hash, v_worker
        FROM jf_data.jf_report_job j
       WHERE j.job_id = p_job_id
       FOR UPDATE WAIT 5;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_actor, 'JF-SEC-011', 'JOB_NOT_FOUND_AT_COMPLETE', 'COMPLETE_JOB');
    END;

    IF v_status != 'CLAIMED'
       OR v_worker != v_actor
       OR v_hash IS NULL
       OR v_hash != sha256_hex(p_claim_token) THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_actor, 'JF-SEC-011', 'INVALID_CLAIM_TOKEN_AT_COMPLETE', 'COMPLETE_JOB');
    END IF;

    UPDATE jf_data.jf_report_job j
       SET j.status_code      = 'COMPLETED',
           j.claim_token_hash = NULL,
           j.output_hash      = SUBSTR(p_output_hash, 1, 128),
           j.completed_at     = SYSTIMESTAMP
     WHERE j.job_id = p_job_id;
  END complete_job;

  -- JF-SEC-011: only bound requester with unexpired job AND still-active case scope may fetch metadata.
  PROCEDURE get_output_meta(
    p_job_id      IN  NUMBER,
    o_status      OUT VARCHAR2,
    o_row_count   OUT NUMBER,
    o_output_hash OUT VARCHAR2
  ) IS
    v_actor      VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_caller_pid NUMBER;
    v_req_pid    NUMBER;
    v_expires_at TIMESTAMP(6);
    v_auth_rows  PLS_INTEGER;
  BEGIN
    v_caller_pid := jf_sec.jf_sec_pkg.get_principal_id(v_actor);
    IF v_caller_pid IS NULL THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_actor, 'JF-SEC-011', 'UNMAPPED_CALLER_OUTPUT_META', 'GET_OUTPUT_META');
    END IF;

    BEGIN
      SELECT j.requester_principal_id, j.status_code, j.row_count, j.output_hash, j.expires_at
        INTO v_req_pid, o_status, o_row_count, o_output_hash, v_expires_at
        FROM jf_data.jf_report_job j
       WHERE j.job_id = p_job_id;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        jf_sec.jf_sec_pkg.raise_public_denial(v_actor, 'JF-SEC-011', 'JOB_NOT_FOUND_OUTPUT_META', 'GET_OUTPUT_META');
    END;

    IF v_caller_pid != v_req_pid OR v_expires_at <= SYSTIMESTAMP THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_actor, 'JF-SEC-011', 'CALLER_MISMATCH_OR_EXPIRED_META', 'GET_OUTPUT_META');
    END IF;

    -- Revalidate requester still holds active scope on all materialized rows.
    SELECT COUNT(*)
      INTO v_auth_rows
      FROM jf_data.jf_report_job_row jr
     WHERE jr.job_id = p_job_id
       AND jf_sec.jf_sec_pkg.is_principal_authorized_case(v_caller_pid, jr.case_id) = 'Y';

    IF o_row_count > 0 AND v_auth_rows < o_row_count THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_actor, 'JF-SEC-011', 'REQUESTER_SCOPE_REVOKED_META', 'GET_OUTPUT_META');
    END IF;
  END get_output_meta;

END jf_report_api;
/
