-- JusticeFlow Wave 3 Foundation: JF_SEC security package, trusted context, and VPD policy functions.
-- Run as DB_USER (admin).
-- Direct table-level grants so JF_SEC definer-rights code can read reference/scope tables cleanly.
GRANT SELECT ON jf_data.jf_region                   TO jf_sec;
GRANT SELECT ON jf_data.jf_org_unit                 TO jf_sec;
GRANT SELECT ON jf_data.jf_court_location           TO jf_sec;
GRANT SELECT ON jf_data.jf_police_investigation     TO jf_sec;
GRANT SELECT ON jf_data.jf_police_report            TO jf_sec;
GRANT SELECT ON jf_data.jf_prosecution_case         TO jf_sec;
GRANT SELECT ON jf_data.jf_assessment_version       TO jf_sec;
GRANT SELECT ON jf_data.jf_supervisory_review       TO jf_sec;
GRANT SELECT ON jf_data.jf_court_file               TO jf_sec;
GRANT SELECT ON jf_data.jf_document                 TO jf_sec;
GRANT SELECT ON jf_data.jf_party_contacts_restricted TO jf_sec;

-- Trusted application context used exclusively by JF_API.JF_REPORT_API via ACCESSIBLE BY.
-- JF-SEC-011: never EXEMPT ACCESS POLICY.
CREATE OR REPLACE CONTEXT jf_rpt_ctx USING jf_sec.jf_sec_pkg;

-- =========================================================================
-- JF_SEC.JF_SEC_PKG
-- =========================================================================

CREATE OR REPLACE PACKAGE jf_sec.jf_sec_pkg AUTHID DEFINER AS
  c_public_denied_code CONSTANT NUMBER := -20100;
  c_public_denied_msg  CONSTANT VARCHAR2(120) := 'JF-ACCESS-DENIED: Resource not found or access not authorized';

  FUNCTION get_principal_id(
    p_db_username IN VARCHAR2
  ) RETURN NUMBER;

  FUNCTION has_role(
    p_principal_id IN NUMBER,
    p_role_code    IN VARCHAR2
  ) RETURN VARCHAR2;

  FUNCTION get_principal_region(
    p_principal_id IN NUMBER
  ) RETURN VARCHAR2;

  FUNCTION get_principal_unit(
    p_principal_id IN NUMBER
  ) RETURN VARCHAR2;

  FUNCTION get_principal_location(
    p_principal_id IN NUMBER
  ) RETURN VARCHAR2;

  FUNCTION has_active_assignment(
    p_principal_id IN NUMBER,
    p_case_id      IN NUMBER
  ) RETURN VARCHAR2;

  FUNCTION has_valid_grant(
    p_principal_id   IN NUMBER,
    p_correlation_id IN VARCHAR2,
    p_tier           IN VARCHAR2
  ) RETURN VARCHAR2;

  FUNCTION can_access_p3_crown(
    p_principal_id IN NUMBER,
    p_case_id      IN NUMBER
  ) RETURN VARCHAR2;

  FUNCTION can_access_p4_sealed(
    p_principal_id   IN NUMBER,
    p_correlation_id IN VARCHAR2
  ) RETURN VARCHAR2;

  FUNCTION revalidate_principal_scope(
    p_principal_id IN NUMBER,
    p_role_code    IN VARCHAR2 DEFAULT NULL
  ) RETURN VARCHAR2;

  PROCEDURE log_business_audit(
    p_correlation_id IN VARCHAR2,
    p_actor_pid      IN NUMBER,
    p_actor_username IN VARCHAR2,
    p_operation_code IN VARCHAR2,
    p_outcome_code   IN VARCHAR2,
    p_rule_id        IN VARCHAR2 DEFAULT NULL,
    p_safe_detail    IN VARCHAR2 DEFAULT NULL
  );

  PROCEDURE log_access_audit(
    p_actor_pid      IN NUMBER,
    p_actor_username IN VARCHAR2,
    p_resource_type  IN VARCHAR2,
    p_resource_ref   IN VARCHAR2,
    p_action_code    IN VARCHAR2,
    p_outcome_code   IN VARCHAR2,
    p_rule_id        IN VARCHAR2,
    p_internal_code  IN VARCHAR2
  );

  PROCEDURE raise_public_denial(
    p_actor_username IN VARCHAR2,
    p_rule_id        IN VARCHAR2,
    p_internal_code  IN VARCHAR2,
    p_resource_type  IN VARCHAR2,
    p_action_code    IN VARCHAR2,
    p_resource_ref   IN VARCHAR2 DEFAULT NULL
  );

  -- JF-SEC-011: restricted strictly to JF_API.JF_REPORT_API (forward-referenced for Wave 4).
  PROCEDURE set_claim_context(
    p_job_id       IN NUMBER,
    p_principal_id IN NUMBER
  ) ACCESSIBLE BY (PACKAGE jf_api.jf_report_api);

  PROCEDURE clear_claim_context
    ACCESSIBLE BY (PACKAGE jf_api.jf_report_api);
END jf_sec_pkg;
/

CREATE OR REPLACE PACKAGE BODY jf_sec.jf_sec_pkg AS

  -- JF-SEC-006: resolves active principal from live table (no stale session cache).
  FUNCTION get_principal_id(
    p_db_username IN VARCHAR2
  ) RETURN NUMBER IS
    v_pid jf_sec.jf_app_principal.principal_id%TYPE;
  BEGIN
    IF p_db_username IS NULL THEN
      RETURN NULL;
    END IF;
    SELECT p.principal_id
      INTO v_pid
      FROM jf_sec.jf_app_principal p
     WHERE p.db_username = UPPER(p_db_username)
       AND p.active_flag = 'Y';
    RETURN v_pid;
  EXCEPTION
    WHEN NO_DATA_FOUND THEN
      RETURN NULL;
  END get_principal_id;

  FUNCTION has_role(
    p_principal_id IN NUMBER,
    p_role_code    IN VARCHAR2
  ) RETURN VARCHAR2 IS
    v_cnt PLS_INTEGER;
  BEGIN
    IF p_principal_id IS NULL OR p_role_code IS NULL THEN
      RETURN 'N';
    END IF;
    SELECT COUNT(*)
      INTO v_cnt
      FROM jf_sec.jf_app_principal p
      JOIN jf_sec.jf_membership m
        ON m.principal_id = p.principal_id
     WHERE p.principal_id = p_principal_id
       AND p.active_flag = 'Y'
       AND m.role_code = UPPER(p_role_code)
       AND m.active_flag = 'Y'
       AND m.effective_from <= SYSTIMESTAMP
       AND (m.effective_to IS NULL OR m.effective_to > SYSTIMESTAMP);
    IF v_cnt > 0 THEN
      RETURN 'Y';
    END IF;
    RETURN 'N';
  END has_role;

  FUNCTION get_principal_region(
    p_principal_id IN NUMBER
  ) RETURN VARCHAR2 IS
    v_region jf_sec.jf_membership.region_code%TYPE;
  BEGIN
    IF p_principal_id IS NULL THEN
      RETURN NULL;
    END IF;
    SELECT m.region_code
      INTO v_region
      FROM jf_sec.jf_app_principal p
      JOIN jf_sec.jf_membership m
        ON m.principal_id = p.principal_id
     WHERE p.principal_id = p_principal_id
       AND p.active_flag = 'Y'
       AND m.active_flag = 'Y'
       AND m.effective_from <= SYSTIMESTAMP
       AND (m.effective_to IS NULL OR m.effective_to > SYSTIMESTAMP)
     FETCH FIRST 1 ROWS ONLY;
    RETURN v_region;
  EXCEPTION
    WHEN NO_DATA_FOUND THEN
      RETURN NULL;
  END get_principal_region;

  FUNCTION get_principal_unit(
    p_principal_id IN NUMBER
  ) RETURN VARCHAR2 IS
    v_unit jf_sec.jf_membership.org_unit_code%TYPE;
  BEGIN
    IF p_principal_id IS NULL THEN
      RETURN NULL;
    END IF;
    SELECT m.org_unit_code
      INTO v_unit
      FROM jf_sec.jf_app_principal p
      JOIN jf_sec.jf_membership m
        ON m.principal_id = p.principal_id
     WHERE p.principal_id = p_principal_id
       AND p.active_flag = 'Y'
       AND m.active_flag = 'Y'
       AND m.effective_from <= SYSTIMESTAMP
       AND (m.effective_to IS NULL OR m.effective_to > SYSTIMESTAMP)
     FETCH FIRST 1 ROWS ONLY;
    RETURN v_unit;
  EXCEPTION
    WHEN NO_DATA_FOUND THEN
      RETURN NULL;
  END get_principal_unit;

  FUNCTION get_principal_location(
    p_principal_id IN NUMBER
  ) RETURN VARCHAR2 IS
    v_loc jf_sec.jf_membership.location_code%TYPE;
  BEGIN
    IF p_principal_id IS NULL THEN
      RETURN NULL;
    END IF;
    SELECT m.location_code
      INTO v_loc
      FROM jf_sec.jf_app_principal p
      JOIN jf_sec.jf_membership m
        ON m.principal_id = p.principal_id
     WHERE p.principal_id = p_principal_id
       AND p.active_flag = 'Y'
       AND m.active_flag = 'Y'
       AND m.effective_from <= SYSTIMESTAMP
       AND (m.effective_to IS NULL OR m.effective_to > SYSTIMESTAMP)
     FETCH FIRST 1 ROWS ONLY;
    RETURN v_loc;
  EXCEPTION
    WHEN NO_DATA_FOUND THEN
      RETURN NULL;
  END get_principal_location;

  FUNCTION has_active_assignment(
    p_principal_id IN NUMBER,
    p_case_id      IN NUMBER
  ) RETURN VARCHAR2 IS
    v_cnt PLS_INTEGER;
  BEGIN
    IF p_principal_id IS NULL OR p_case_id IS NULL THEN
      RETURN 'N';
    END IF;
    SELECT COUNT(*)
      INTO v_cnt
      FROM jf_sec.jf_case_assignment a
     WHERE a.assignee_id = p_principal_id
       AND a.case_id = p_case_id
       AND a.active_flag = 'Y'
       AND a.valid_from <= SYSTIMESTAMP
       AND (a.valid_to IS NULL OR a.valid_to > SYSTIMESTAMP);
    IF v_cnt > 0 THEN
      RETURN 'Y';
    END IF;
    RETURN 'N';
  END has_active_assignment;

  -- JF-SEC-005: validates explicit, time-limited, non-revoked access grant.
  FUNCTION has_valid_grant(
    p_principal_id   IN NUMBER,
    p_correlation_id IN VARCHAR2,
    p_tier           IN VARCHAR2
  ) RETURN VARCHAR2 IS
    v_cnt PLS_INTEGER;
  BEGIN
    IF p_principal_id IS NULL OR p_correlation_id IS NULL OR p_tier IS NULL THEN
      RETURN 'N';
    END IF;
    SELECT COUNT(*)
      INTO v_cnt
      FROM jf_sec.jf_case_access_grant g
     WHERE g.principal_id = p_principal_id
       AND g.correlation_id = p_correlation_id
       AND g.sensitivity_tier = UPPER(p_tier)
       AND g.revoked_at IS NULL
       AND g.valid_until > SYSTIMESTAMP
       AND g.approved_by != g.principal_id;
    IF v_cnt > 0 THEN
      RETURN 'Y';
    END IF;
    RETURN 'N';
  END has_valid_grant;

  -- JF-SEC-003: P3 Crown access requires active assignment, workflow-routed review (CROWN_SUP), or explicit P3 grant; no blanket regional read.
  FUNCTION can_access_p3_crown(
    p_principal_id IN NUMBER,
    p_case_id      IN NUMBER
  ) RETURN VARCHAR2 IS
    v_corr    jf_data.jf_prosecution_case.correlation_id%TYPE;
    v_region  jf_data.jf_region.region_code%TYPE;
    v_astatus jf_data.jf_prosecution_case.assessment_status%TYPE;
    v_cnt     PLS_INTEGER;
  BEGIN
    IF p_principal_id IS NULL OR p_case_id IS NULL THEN
      RETURN 'N';
    END IF;
    IF has_active_assignment(p_principal_id, p_case_id) = 'Y'
       AND has_role(p_principal_id, 'JFR_COUNSEL') = 'Y' THEN
      RETURN 'Y';
    END IF;
    BEGIN
      SELECT c.correlation_id, reg.region_code, c.assessment_status
        INTO v_corr, v_region, v_astatus
        FROM jf_data.jf_prosecution_case c
        JOIN jf_data.jf_region reg
          ON reg.region_id = c.region_id
       WHERE c.case_id = p_case_id;
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        RETURN 'N';
    END;
    IF has_role(p_principal_id, 'JFR_CROWN_SUP') = 'Y'
       AND get_principal_region(p_principal_id) = v_region
       AND v_astatus = 'REVIEW_REQUIRED' THEN
      SELECT COUNT(*)
        INTO v_cnt
        FROM jf_data.jf_supervisory_review r
        JOIN jf_data.jf_assessment_version v
          ON v.assessment_version_id = r.assessment_version_id
       WHERE v.case_id = p_case_id
         AND r.review_outcome = 'PENDING'
         AND r.proposed_by_principal_id != p_principal_id;
      IF v_cnt > 0 THEN
        RETURN 'Y';
      END IF;
    END IF;
    IF has_valid_grant(p_principal_id, v_corr, 'P3') = 'Y' THEN
      RETURN 'Y';
    END IF;
    RETURN 'N';
  END can_access_p3_crown;

  -- JF-SEC-005: P4 sealed access ALWAYS requires explicit active, time-limited JF_CASE_ACCESS_GRANT.
  FUNCTION can_access_p4_sealed(
    p_principal_id   IN NUMBER,
    p_correlation_id IN VARCHAR2
  ) RETURN VARCHAR2 IS
  BEGIN
    IF p_principal_id IS NULL OR p_correlation_id IS NULL THEN
      RETURN 'N';
    END IF;
    IF revalidate_principal_scope(p_principal_id, NULL) != 'Y' THEN
      RETURN 'N';
    END IF;
    RETURN has_valid_grant(p_principal_id, p_correlation_id, 'P4');
  END can_access_p4_sealed;

  -- JF-SEC-006: per-call revalidation helper used by APIs and report worker.
  FUNCTION revalidate_principal_scope(
    p_principal_id IN NUMBER,
    p_role_code    IN VARCHAR2 DEFAULT NULL
  ) RETURN VARCHAR2 IS
    v_cnt PLS_INTEGER;
  BEGIN
    IF p_principal_id IS NULL THEN
      RETURN 'N';
    END IF;
    SELECT COUNT(*)
      INTO v_cnt
      FROM jf_sec.jf_app_principal p
      JOIN jf_sec.jf_membership m
        ON m.principal_id = p.principal_id
     WHERE p.principal_id = p_principal_id
       AND p.active_flag = 'Y'
       AND m.active_flag = 'Y'
       AND m.effective_from <= SYSTIMESTAMP
       AND (m.effective_to IS NULL OR m.effective_to > SYSTIMESTAMP)
       AND (p_role_code IS NULL OR m.role_code = UPPER(p_role_code));
    IF v_cnt > 0 THEN
      RETURN 'Y';
    END IF;
    RETURN 'N';
  END revalidate_principal_scope;

  -- JF-SEC-014: autonomous business audit log survives caller rollback.
  PROCEDURE log_business_audit(
    p_correlation_id IN VARCHAR2,
    p_actor_pid      IN NUMBER,
    p_actor_username IN VARCHAR2,
    p_operation_code IN VARCHAR2,
    p_outcome_code   IN VARCHAR2,
    p_rule_id        IN VARCHAR2 DEFAULT NULL,
    p_safe_detail    IN VARCHAR2 DEFAULT NULL
  ) IS
    PRAGMA AUTONOMOUS_TRANSACTION;
  BEGIN
    INSERT INTO jf_sec.jf_business_audit_event (
      correlation_id, actor_principal_id, actor_username,
      operation_code, outcome_code, rule_id, safe_detail
    ) VALUES (
      SUBSTR(p_correlation_id, 1, 60),
      p_actor_pid,
      SUBSTR(NVL(UPPER(p_actor_username), 'UNKNOWN'), 1, 128),
      SUBSTR(NVL(p_operation_code, 'UNKNOWN'), 1, 80),
      p_outcome_code,
      SUBSTR(p_rule_id, 1, 30),
      SUBSTR(p_safe_detail, 1, 500)
    );
    COMMIT;
  END log_business_audit;

  -- JF-SEC-014: autonomous access audit log survives caller rollback.
  PROCEDURE log_access_audit(
    p_actor_pid      IN NUMBER,
    p_actor_username IN VARCHAR2,
    p_resource_type  IN VARCHAR2,
    p_resource_ref   IN VARCHAR2,
    p_action_code    IN VARCHAR2,
    p_outcome_code   IN VARCHAR2,
    p_rule_id        IN VARCHAR2,
    p_internal_code  IN VARCHAR2
  ) IS
    PRAGMA AUTONOMOUS_TRANSACTION;
  BEGIN
    INSERT INTO jf_sec.jf_access_audit_event (
      actor_principal_id, actor_username, resource_type, resource_ref,
      action_code, outcome_code, rule_id, internal_code
    ) VALUES (
      p_actor_pid,
      SUBSTR(NVL(UPPER(p_actor_username), 'UNKNOWN'), 1, 128),
      SUBSTR(NVL(p_resource_type, 'UNKNOWN'), 1, 60),
      SUBSTR(p_resource_ref, 1, 120),
      SUBSTR(NVL(p_action_code, 'UNKNOWN'), 1, 60),
      p_outcome_code,
      SUBSTR(NVL(p_rule_id, 'JF-SEC-000'), 1, 30),
      SUBSTR(NVL(p_internal_code, 'UNSPECIFIED'), 1, 60)
    );
    COMMIT;
  END log_access_audit;

  -- JF-SEC-004: byte-for-byte uniform public denial ORA-20100; internal rule ID audited.
  PROCEDURE raise_public_denial(
    p_actor_username IN VARCHAR2,
    p_rule_id        IN VARCHAR2,
    p_internal_code  IN VARCHAR2,
    p_resource_type  IN VARCHAR2,
    p_action_code    IN VARCHAR2,
    p_resource_ref   IN VARCHAR2 DEFAULT NULL
  ) IS
    v_pid NUMBER;
  BEGIN
    v_pid := get_principal_id(p_actor_username);
    log_access_audit(
      p_actor_pid      => v_pid,
      p_actor_username => p_actor_username,
      p_resource_type  => p_resource_type,
      p_resource_ref   => p_resource_ref,
      p_action_code    => p_action_code,
      p_outcome_code   => 'DENY',
      p_rule_id        => p_rule_id,
      p_internal_code  => p_internal_code
    );
    RAISE_APPLICATION_ERROR(c_public_denied_code, c_public_denied_msg);
  END raise_public_denial;

  PROCEDURE set_claim_context(
    p_job_id       IN NUMBER,
    p_principal_id IN NUMBER
  ) ACCESSIBLE BY (PACKAGE jf_api.jf_report_api) IS
  BEGIN
    IF SYS_CONTEXT('USERENV', 'SESSION_USER') != 'JF_REPORT_SVC' THEN
      raise_public_denial(
        SYS_CONTEXT('USERENV', 'SESSION_USER'),
        'JF-SEC-011',
        'CTX_CALLER_NOT_WORKER',
        'CONTEXT',
        'SET_CLAIM_CONTEXT',
        TO_CHAR(p_job_id)
      );
    END IF;
    DBMS_SESSION.SET_CONTEXT('JF_RPT_CTX', 'ACTIVE_CLAIM', 'Y');
    DBMS_SESSION.SET_CONTEXT('JF_RPT_CTX', 'JOB_ID', TO_CHAR(p_job_id));
    DBMS_SESSION.SET_CONTEXT('JF_RPT_CTX', 'REQ_PID', TO_CHAR(p_principal_id));
  END set_claim_context;

  PROCEDURE clear_claim_context
    ACCESSIBLE BY (PACKAGE jf_api.jf_report_api) IS
  BEGIN
    DBMS_SESSION.CLEAR_CONTEXT('JF_RPT_CTX');
  END clear_claim_context;

END jf_sec_pkg;
/

-- =========================================================================
-- JF_SEC.JF_VPD (Defense-in-Depth Row-Level Security Predicates)
-- =========================================================================

CREATE OR REPLACE PACKAGE jf_sec.jf_vpd AUTHID DEFINER AS
  FUNCTION police_inv_predicate(p_schema IN VARCHAR2, p_table IN VARCHAR2) RETURN VARCHAR2;
  FUNCTION police_rpt_predicate(p_schema IN VARCHAR2, p_table IN VARCHAR2) RETURN VARCHAR2;
  FUNCTION prosecution_case_predicate(p_schema IN VARCHAR2, p_table IN VARCHAR2) RETURN VARCHAR2;
  FUNCTION court_file_predicate(p_schema IN VARCHAR2, p_table IN VARCHAR2) RETURN VARCHAR2;
  FUNCTION document_predicate(p_schema IN VARCHAR2, p_table IN VARCHAR2) RETURN VARCHAR2;
  FUNCTION party_contact_predicate(p_schema IN VARCHAR2, p_table IN VARCHAR2) RETURN VARCHAR2;
END jf_vpd;
/

CREATE OR REPLACE PACKAGE BODY jf_sec.jf_vpd AS

  FUNCTION is_privileged_owner(p_user IN VARCHAR2) RETURN BOOLEAN IS
  BEGIN
    RETURN p_user IN ('JF_DATA', 'JF_SEC', 'SYS', 'SYSTEM');
  END is_privileged_owner;

  FUNCTION is_report_claim_active(p_pid OUT VARCHAR2) RETURN BOOLEAN IS
  BEGIN
    IF SYS_CONTEXT('JF_RPT_CTX', 'ACTIVE_CLAIM') = 'Y'
       AND REGEXP_LIKE(SYS_CONTEXT('JF_RPT_CTX', 'REQ_PID'), '^\d+$') THEN
      p_pid := SYS_CONTEXT('JF_RPT_CTX', 'REQ_PID');
      RETURN TRUE;
    END IF;
    p_pid := NULL;
    RETURN FALSE;
  END is_report_claim_active;

  -- JF-SEC-003, JF-SEC-010: police investigation scoped to own unit.
  FUNCTION police_inv_predicate(p_schema IN VARCHAR2, p_table IN VARCHAR2) RETURN VARCHAR2 IS
    v_user VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_pid  NUMBER;
    v_unit VARCHAR2(40);
    v_rpid VARCHAR2(40);
  BEGIN
    IF is_privileged_owner(v_user) THEN
      RETURN NULL;
    END IF;
    IF v_user = 'JF_BUILD' THEN
      RETURN '1=0';
    END IF;
    IF v_user = 'JF_REPORT_SVC' THEN
      IF is_report_claim_active(v_rpid) THEN
        RETURN 'sensitivity_tier != ''P4''';
      END IF;
      RETURN '1=0';
    END IF;
    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_user);
    IF v_pid IS NULL THEN
      RETURN '1=0';
    END IF;
    IF jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_POLICE') = 'Y'
       OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_POLICE_SUP') = 'Y' THEN
      v_unit := jf_sec.jf_sec_pkg.get_principal_unit(v_pid);
      IF v_unit IS NULL THEN
        RETURN '1=0';
      END IF;
      RETURN 'org_unit_id IN (SELECT u.org_unit_id FROM jf_data.jf_org_unit u WHERE u.unit_code = '''
             || REPLACE(v_unit, '''', '''''') || ''')';
    END IF;
    RETURN '1=0';
  END police_inv_predicate;

  -- JF-SEC-003, JF-SEC-010: police report scoped to own unit; intake sees submitted/acknowledged in region.
  FUNCTION police_rpt_predicate(p_schema IN VARCHAR2, p_table IN VARCHAR2) RETURN VARCHAR2 IS
    v_user VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_pid  NUMBER;
    v_unit VARCHAR2(40);
    v_reg  VARCHAR2(30);
    v_rpid VARCHAR2(40);
  BEGIN
    IF is_privileged_owner(v_user) THEN
      RETURN NULL;
    END IF;
    IF v_user = 'JF_BUILD' THEN
      RETURN '1=0';
    END IF;
    IF v_user = 'JF_REPORT_SVC' THEN
      IF is_report_claim_active(v_rpid) THEN
        RETURN 'sensitivity_tier != ''P4''';
      END IF;
      RETURN '1=0';
    END IF;
    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_user);
    IF v_pid IS NULL THEN
      RETURN '1=0';
    END IF;
    IF jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_POLICE') = 'Y'
       OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_POLICE_SUP') = 'Y' THEN
      v_unit := jf_sec.jf_sec_pkg.get_principal_unit(v_pid);
      IF v_unit IS NULL THEN
        RETURN '1=0';
      END IF;
      RETURN 'org_unit_id IN (SELECT u.org_unit_id FROM jf_data.jf_org_unit u WHERE u.unit_code = '''
             || REPLACE(v_unit, '''', '''''') || ''')';
    END IF;
    IF jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_INTAKE') = 'Y' THEN
      v_reg := jf_sec.jf_sec_pkg.get_principal_region(v_pid);
      IF v_reg IS NULL THEN
        RETURN '1=0';
      END IF;
      RETURN 'status IN (''SUBMITTED'',''ACKNOWLEDGED'',''RETURNED'',''SUPERSEDED'') AND region_id IN (SELECT r.region_id FROM jf_data.jf_region r WHERE r.region_code = '''
             || REPLACE(v_reg, '''', '''''') || ''')';
    END IF;
    RETURN '1=0';
  END police_rpt_predicate;

  -- JF-SEC-003, JF-SEC-005, JF-SEC-010: prosecution case scoped by assignment, P4 grant, or regional supervisor/intake P2 scope.
  FUNCTION prosecution_case_predicate(p_schema IN VARCHAR2, p_table IN VARCHAR2) RETURN VARCHAR2 IS
    v_user VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_pid  NUMBER;
    v_reg  VARCHAR2(30);
    v_rpid VARCHAR2(40);
  BEGIN
    IF is_privileged_owner(v_user) THEN
      RETURN NULL;
    END IF;
    IF v_user = 'JF_BUILD' THEN
      RETURN '1=0';
    END IF;
    IF v_user = 'JF_REPORT_SVC' THEN
      IF is_report_claim_active(v_rpid) THEN
        RETURN 'sensitivity_tier != ''P4'' AND case_id IN (SELECT a.case_id FROM jf_sec.jf_case_assignment a WHERE a.assignee_id = '
               || v_rpid || ' AND a.active_flag = ''Y'')';
      END IF;
      RETURN '1=0';
    END IF;
    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_user);
    IF v_pid IS NULL THEN
      RETURN '1=0';
    END IF;
    v_reg := jf_sec.jf_sec_pkg.get_principal_region(v_pid);
    IF jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_CROWN_SUP') = 'Y'
       OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_INTAKE') = 'Y' THEN
      IF v_reg IS NULL THEN
        RETURN '1=0';
      END IF;
      RETURN 'region_id IN (SELECT r.region_id FROM jf_data.jf_region r WHERE r.region_code = '''
             || REPLACE(v_reg, '''', '''''') || ''') AND (sensitivity_tier != ''P4'' OR correlation_id IN ('
             || 'SELECT g.correlation_id FROM jf_sec.jf_case_access_grant g WHERE g.principal_id = '
             || TO_CHAR(v_pid) || ' AND g.sensitivity_tier = ''P4'' AND g.revoked_at IS NULL AND g.valid_until > SYSTIMESTAMP))';
    END IF;
    IF jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_COUNSEL') = 'Y' THEN
      RETURN '(case_id IN (SELECT a.case_id FROM jf_sec.jf_case_assignment a WHERE a.assignee_id = '
             || TO_CHAR(v_pid) || ' AND a.active_flag = ''Y'') AND sensitivity_tier != ''P4'')'
             || ' OR correlation_id IN (SELECT g.correlation_id FROM jf_sec.jf_case_access_grant g WHERE g.principal_id = '
             || TO_CHAR(v_pid) || ' AND g.sensitivity_tier = ''P4'' AND g.revoked_at IS NULL AND g.valid_until > SYSTIMESTAMP)';
    END IF;
    RETURN '1=0';
  END prosecution_case_predicate;

  -- JF-SEC-003, JF-SEC-010: court file scoped to assigned venue for registry/scheduler/court clerk.
  FUNCTION court_file_predicate(p_schema IN VARCHAR2, p_table IN VARCHAR2) RETURN VARCHAR2 IS
    v_user VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_pid  NUMBER;
    v_loc  VARCHAR2(40);
    v_rpid VARCHAR2(40);
  BEGIN
    IF is_privileged_owner(v_user) THEN
      RETURN NULL;
    END IF;
    IF v_user = 'JF_BUILD' THEN
      RETURN '1=0';
    END IF;
    IF v_user = 'JF_REPORT_SVC' THEN
      IF is_report_claim_active(v_rpid) THEN
        RETURN 'sensitivity_tier != ''P4''';
      END IF;
      RETURN '1=0';
    END IF;
    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_user);
    IF v_pid IS NULL THEN
      RETURN '1=0';
    END IF;
    IF jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_REGISTRY') = 'Y'
       OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_SCHED') = 'Y'
       OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_COURT_CLERK') = 'Y' THEN
      v_loc := jf_sec.jf_sec_pkg.get_principal_location(v_pid);
      IF v_loc IS NULL THEN
        RETURN '1=0';
      END IF;
      RETURN 'location_id IN (SELECT l.location_id FROM jf_data.jf_court_location l WHERE l.location_code = '''
             || REPLACE(v_loc, '''', '''''') || ''')';
    END IF;
    RETURN '1=0';
  END court_file_predicate;

  -- JF-SEC-003, JF-SEC-005, JF-SEC-010: documents fail closed unless authorized context or active P4 grant.
  FUNCTION document_predicate(p_schema IN VARCHAR2, p_table IN VARCHAR2) RETURN VARCHAR2 IS
    v_user VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_pid  NUMBER;
    v_reg  VARCHAR2(30);
    v_unit VARCHAR2(40);
    v_rpid VARCHAR2(40);
  BEGIN
    IF is_privileged_owner(v_user) THEN
      RETURN NULL;
    END IF;
    IF v_user = 'JF_BUILD' THEN
      RETURN '1=0';
    END IF;
    IF v_user = 'JF_REPORT_SVC' THEN
      IF is_report_claim_active(v_rpid) THEN
        RETURN 'sensitivity_tier IN (''P1'',''P2'')';
      END IF;
      RETURN '1=0';
    END IF;
    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_user);
    IF v_pid IS NULL THEN
      RETURN '1=0';
    END IF;
    IF jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_POLICE') = 'Y'
       OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_POLICE_SUP') = 'Y' THEN
      v_unit := jf_sec.jf_sec_pkg.get_principal_unit(v_pid);
      IF v_unit IS NULL THEN
        RETURN '1=0';
      END IF;
      RETURN 'owner_context = ''POLICE'' AND sensitivity_tier != ''P4'' AND org_unit_id IN (SELECT u.org_unit_id FROM jf_data.jf_org_unit u WHERE u.unit_code = '''
             || REPLACE(v_unit, '''', '''''') || ''')';
    END IF;
    IF jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_COUNSEL') = 'Y'
       OR jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_CROWN_SUP') = 'Y' THEN
      v_reg := jf_sec.jf_sec_pkg.get_principal_region(v_pid);
      IF v_reg IS NULL THEN
        RETURN '1=0';
      END IF;
      RETURN 'region_id IN (SELECT r.region_id FROM jf_data.jf_region r WHERE r.region_code = '''
             || REPLACE(v_reg, '''', '''''') || ''') AND (sensitivity_tier IN (''P1'',''P2'',''P3'')'
             || ' OR correlation_id IN (SELECT g.correlation_id FROM jf_sec.jf_case_access_grant g WHERE g.principal_id = '
             || TO_CHAR(v_pid) || ' AND g.sensitivity_tier = ''P4'' AND g.revoked_at IS NULL AND g.valid_until > SYSTIMESTAMP))';
    END IF;
    RETURN '1=0';
  END document_predicate;

  -- JF-SEC-003, JF-SEC-005: restricted party contacts strictly protected (P3/P4 grant or regional Crown owner).
  FUNCTION party_contact_predicate(p_schema IN VARCHAR2, p_table IN VARCHAR2) RETURN VARCHAR2 IS
    v_user VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_pid  NUMBER;
    v_reg  VARCHAR2(30);
  BEGIN
    IF is_privileged_owner(v_user) THEN
      RETURN NULL;
    END IF;
    IF v_user IN ('JF_BUILD', 'JF_REPORT_SVC') THEN
      RETURN '1=0';
    END IF;
    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_user);
    IF v_pid IS NULL THEN
      RETURN '1=0';
    END IF;
    IF jf_sec.jf_sec_pkg.has_role(v_pid, 'JFR_COUNSEL') = 'Y' THEN
      v_reg := jf_sec.jf_sec_pkg.get_principal_region(v_pid);
      RETURN '(sensitivity_tier = ''P3'' AND region_id IN (SELECT r.region_id FROM jf_data.jf_region r WHERE r.region_code = '''
             || REPLACE(NVL(v_reg, 'NONE'), '''', '''''') || '''))'
             || ' OR correlation_id IN (SELECT g.correlation_id FROM jf_sec.jf_case_access_grant g WHERE g.principal_id = '
             || TO_CHAR(v_pid) || ' AND g.sensitivity_tier = ''P4'' AND g.revoked_at IS NULL AND g.valid_until > SYSTIMESTAMP)';
    END IF;
    RETURN '1=0';
  END party_contact_predicate;

END jf_vpd;
/
