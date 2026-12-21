-- JusticeFlow Wave 2 spike: trusted context, security package, and VPD policy function.
-- Run as DB_USER (admin).
-- Prerequisite grant so JF_SEC can verify case region for supervisor operations without circular FK.
GRANT SELECT ON jf_data.jf_spike_case TO jf_sec;

-- Trusted application context used exclusively by JF_API.JF_REPORT_API.CLAIM_JOB
-- via ACCESSIBLE BY-restricted setters in JF_SEC.JF_SEC_PKG (never EXEMPT ACCESS POLICY).
CREATE OR REPLACE CONTEXT jf_rpt_ctx USING jf_sec.jf_sec_pkg;

-- =========================
-- JF_SEC.JF_SEC_PKG
-- =========================
CREATE OR REPLACE PACKAGE jf_sec.jf_sec_pkg AUTHID DEFINER AS
  c_public_denied_code CONSTANT NUMBER := -20100;
  c_public_denied_msg  CONSTANT VARCHAR2(120) := 'JF-ACCESS-DENIED: Resource not found or access not authorized';

  PROCEDURE log_audit_event(
    p_actor         IN VARCHAR2,
    p_rule_id       IN VARCHAR2,
    p_internal_code IN VARCHAR2,
    p_operation     IN VARCHAR2,
    p_outcome       IN VARCHAR2,
    p_case_id       IN NUMBER   DEFAULT NULL,
    p_target        IN VARCHAR2 DEFAULT NULL
  );

  PROCEDURE log_denial_audit(
    p_actor         IN VARCHAR2,
    p_rule_id       IN VARCHAR2,
    p_internal_code IN VARCHAR2,
    p_operation     IN VARCHAR2,
    p_case_id       IN NUMBER   DEFAULT NULL,
    p_target        IN VARCHAR2 DEFAULT NULL
  );

  PROCEDURE raise_public_denial(
    p_actor         IN VARCHAR2,
    p_rule_id       IN VARCHAR2,
    p_internal_code IN VARCHAR2,
    p_operation     IN VARCHAR2,
    p_case_id       IN NUMBER   DEFAULT NULL,
    p_target        IN VARCHAR2 DEFAULT NULL
  );

  FUNCTION get_principal_id(p_db_username IN VARCHAR2) RETURN NUMBER;

  FUNCTION get_active_region(p_principal_id IN NUMBER) RETURN VARCHAR2;

  FUNCTION is_principal_authorized_case(
    p_principal_id IN NUMBER,
    p_case_id      IN NUMBER
  ) RETURN VARCHAR2;

  FUNCTION is_caller_region_sup(
    p_db_username IN VARCHAR2,
    p_region_code IN VARCHAR2
  ) RETURN VARCHAR2;

  FUNCTION get_case_region(p_case_id IN NUMBER) RETURN VARCHAR2;

  -- JF-SEC-011: restricted solely to JF_API.JF_REPORT_API for scoped job claim reads.
  PROCEDURE set_claim_context(
    p_job_id       IN NUMBER,
    p_principal_id IN NUMBER
  ) ACCESSIBLE BY (PACKAGE jf_api.jf_report_api);

  PROCEDURE clear_claim_context
    ACCESSIBLE BY (PACKAGE jf_api.jf_report_api);
END jf_sec_pkg;
/

CREATE OR REPLACE PACKAGE BODY jf_sec.jf_sec_pkg AS

  -- JF-SEC-014: autonomous audit write survives caller rollback; minimal metadata only.
  PROCEDURE log_audit_event(
    p_actor         IN VARCHAR2,
    p_rule_id       IN VARCHAR2,
    p_internal_code IN VARCHAR2,
    p_operation     IN VARCHAR2,
    p_outcome       IN VARCHAR2,
    p_case_id       IN NUMBER   DEFAULT NULL,
    p_target        IN VARCHAR2 DEFAULT NULL
  ) IS
    PRAGMA AUTONOMOUS_TRANSACTION;
  BEGIN
    INSERT INTO jf_sec.jf_access_audit_event (
      actor_username, target_username, case_id, rule_id, internal_code, operation_name, outcome
    ) VALUES (
      SUBSTR(NVL(UPPER(p_actor), 'UNKNOWN'), 1, 128),
      CASE WHEN p_target IS NOT NULL THEN SUBSTR(UPPER(p_target), 1, 128) ELSE NULL END,
      p_case_id,
      SUBSTR(NVL(p_rule_id, 'JF-SEC-000'), 1, 30),
      SUBSTR(NVL(p_internal_code, 'UNSPECIFIED'), 1, 60),
      SUBSTR(NVL(p_operation, 'UNKNOWN'), 1, 80),
      p_outcome
    );
    COMMIT;
  END log_audit_event;

  PROCEDURE log_denial_audit(
    p_actor         IN VARCHAR2,
    p_rule_id       IN VARCHAR2,
    p_internal_code IN VARCHAR2,
    p_operation     IN VARCHAR2,
    p_case_id       IN NUMBER   DEFAULT NULL,
    p_target        IN VARCHAR2 DEFAULT NULL
  ) IS
  BEGIN
    log_audit_event(
      p_actor         => p_actor,
      p_rule_id       => p_rule_id,
      p_internal_code => p_internal_code,
      p_operation     => p_operation,
      p_outcome       => 'DENY',
      p_case_id       => p_case_id,
      p_target        => p_target
    );
  END log_denial_audit;

  -- JF-SEC-004: byte-for-byte uniform public denial ORA-20100; internal rule ID recorded in audit.
  PROCEDURE raise_public_denial(
    p_actor         IN VARCHAR2,
    p_rule_id       IN VARCHAR2,
    p_internal_code IN VARCHAR2,
    p_operation     IN VARCHAR2,
    p_case_id       IN NUMBER   DEFAULT NULL,
    p_target        IN VARCHAR2 DEFAULT NULL
  ) IS
  BEGIN
    log_denial_audit(
      p_actor         => p_actor,
      p_rule_id       => p_rule_id,
      p_internal_code => p_internal_code,
      p_operation     => p_operation,
      p_case_id       => p_case_id,
      p_target        => p_target
    );
    RAISE_APPLICATION_ERROR(c_public_denied_code, c_public_denied_msg);
  END raise_public_denial;

  FUNCTION get_principal_id(p_db_username IN VARCHAR2) RETURN NUMBER IS
    v_pid jf_sec.jf_app_principal.principal_id%TYPE;
  BEGIN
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

  FUNCTION get_active_region(p_principal_id IN NUMBER) RETURN VARCHAR2 IS
    v_region jf_sec.jf_app_principal.region_code%TYPE;
  BEGIN
    SELECT p.region_code
      INTO v_region
      FROM jf_sec.jf_app_principal p
     WHERE p.principal_id = p_principal_id
       AND p.active_flag = 'Y';
    RETURN v_region;
  EXCEPTION
    WHEN NO_DATA_FOUND THEN
      RETURN NULL;
  END get_active_region;

  -- JF-SEC-003: strict case assignment authorization; NO blanket regional read for JFR_CROWN_SUP.
  FUNCTION is_principal_authorized_case(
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
      FROM jf_sec.jf_app_principal p
      JOIN jf_sec.jf_membership m
        ON m.principal_id = p.principal_id
      JOIN jf_sec.jf_case_assignment a
        ON a.principal_id = p.principal_id
     WHERE p.principal_id = p_principal_id
       AND p.active_flag = 'Y'
       AND m.role_code = 'JFR_COUNSEL'
       AND m.active_flag = 'Y'
       AND m.effective_from <= SYSTIMESTAMP
       AND (m.effective_until IS NULL OR m.effective_until > SYSTIMESTAMP)
       AND a.case_id = p_case_id
       AND a.active_flag = 'Y';

    IF v_cnt > 0 THEN
      RETURN 'Y';
    END IF;
    RETURN 'N';
  END is_principal_authorized_case;

  FUNCTION is_caller_region_sup(
    p_db_username IN VARCHAR2,
    p_region_code IN VARCHAR2
  ) RETURN VARCHAR2 IS
    v_cnt PLS_INTEGER;
  BEGIN
    IF p_db_username IS NULL OR p_region_code IS NULL THEN
      RETURN 'N';
    END IF;

    SELECT COUNT(*)
      INTO v_cnt
      FROM jf_sec.jf_app_principal p
      JOIN jf_sec.jf_membership m
        ON m.principal_id = p.principal_id
     WHERE p.db_username = UPPER(p_db_username)
       AND p.active_flag = 'Y'
       AND m.role_code = 'JFR_CROWN_SUP'
       AND m.region_code = UPPER(p_region_code)
       AND m.active_flag = 'Y'
       AND m.effective_from <= SYSTIMESTAMP
       AND (m.effective_until IS NULL OR m.effective_until > SYSTIMESTAMP);

    IF v_cnt > 0 THEN
      RETURN 'Y';
    END IF;
    RETURN 'N';
  END is_caller_region_sup;

  FUNCTION get_case_region(p_case_id IN NUMBER) RETURN VARCHAR2 IS
    v_region jf_data.jf_spike_case.region_code%TYPE;
  BEGIN
    SELECT c.region_code
      INTO v_region
      FROM jf_data.jf_spike_case c
     WHERE c.case_id = p_case_id;
    RETURN v_region;
  EXCEPTION
    WHEN NO_DATA_FOUND THEN
      RETURN NULL;
  END get_case_region;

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
        'SET_CLAIM_CONTEXT'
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

-- =========================
-- JF_SEC.JF_VPD
-- =========================
CREATE OR REPLACE PACKAGE jf_sec.jf_vpd AUTHID DEFINER AS
  FUNCTION case_predicate(
    p_schema IN VARCHAR2,
    p_table  IN VARCHAR2
  ) RETURN VARCHAR2;
END jf_vpd;
/

CREATE OR REPLACE PACKAGE BODY jf_sec.jf_vpd AS

  -- JF-SEC-003: database-enforced row-level security (VPD) on JF_DATA.JF_SPIKE_CASE.
  -- Enforced inside JF_API definer-rights queries because SESSION_USER remains the runtime caller.
  FUNCTION case_predicate(
    p_schema IN VARCHAR2,
    p_table  IN VARCHAR2
  ) RETURN VARCHAR2 IS
    v_user      VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_pid       NUMBER;
    v_sup_reg   VARCHAR2(20);
    v_rpt_flag  VARCHAR2(10);
    v_rpt_pid   VARCHAR2(40);
    v_counsel_c PLS_INTEGER;
  BEGIN
    -- Schema owners and local DBA seed/audit account only.
    IF v_user IN ('JF_DATA', 'JF_SEC', 'SYS', 'SYSTEM') THEN
      RETURN NULL;
    END IF;

    -- Trusted scoped read during JF_REPORT_API.CLAIM_JOB ONLY.
    IF v_user = 'JF_REPORT_SVC' THEN
      v_rpt_flag := SYS_CONTEXT('JF_RPT_CTX', 'ACTIVE_CLAIM');
      v_rpt_pid  := SYS_CONTEXT('JF_RPT_CTX', 'REQ_PID');
      IF v_rpt_flag = 'Y' AND REGEXP_LIKE(v_rpt_pid, '^\d+$') THEN
        RETURN 'case_id IN (SELECT a.case_id FROM jf_sec.jf_case_assignment a WHERE a.principal_id = '
               || v_rpt_pid || ' AND a.active_flag = ''Y'')';
      END IF;
      RETURN '1=0';
    END IF;

    -- Compile-only account always sees 0 rows.
    IF v_user = 'JF_BUILD' THEN
      RETURN '1=0';
    END IF;

    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_user);
    IF v_pid IS NULL THEN
      RETURN '1=0';
    END IF;

    -- Active JFR_CROWN_SUP: regional scope for lock/admin checks (GET_CASE_DETAIL still blocks blanket read).
    BEGIN
      SELECT m.region_code
        INTO v_sup_reg
        FROM jf_sec.jf_membership m
       WHERE m.principal_id = v_pid
         AND m.role_code = 'JFR_CROWN_SUP'
         AND m.active_flag = 'Y'
         AND m.effective_from <= SYSTIMESTAMP
         AND (m.effective_until IS NULL OR m.effective_until > SYSTIMESTAMP)
       FETCH FIRST 1 ROWS ONLY;
      RETURN 'region_code = ''' || REPLACE(v_sup_reg, '''', '''''') || '''';
    EXCEPTION
      WHEN NO_DATA_FOUND THEN
        NULL;
    END;

    -- Active JFR_COUNSEL: assigned cases only.
    SELECT COUNT(*)
      INTO v_counsel_c
      FROM jf_sec.jf_membership m
     WHERE m.principal_id = v_pid
       AND m.role_code = 'JFR_COUNSEL'
       AND m.active_flag = 'Y'
       AND m.effective_from <= SYSTIMESTAMP
       AND (m.effective_until IS NULL OR m.effective_until > SYSTIMESTAMP);

    IF v_counsel_c > 0 THEN
      RETURN 'case_id IN (SELECT a.case_id FROM jf_sec.jf_case_assignment a WHERE a.principal_id = '
             || TO_CHAR(v_pid) || ' AND a.active_flag = ''Y'')';
    END IF;

    RETURN '1=0';
  END case_predicate;

END jf_vpd;
/
