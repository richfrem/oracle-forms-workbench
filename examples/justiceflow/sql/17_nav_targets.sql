-- JusticeFlow WO-6G: server-side nav targets. SCHEDULER for JFR_REGISTRY, JFR_SCHED, JFR_COURT_CLERK; HEARING_OUTCOME
-- for JFR_SCHED and JFR_COURT_CLERK. All other roles unchanged. Run as DB_USER (admin) AFTER 16_api_gaps.sql.
-- Re-states only the JF_SESSION_API package body (spec unchanged, grants kept); this file wins over 07.
--   Pure ASCII only. No COMMIT or ROLLBACK.

CREATE OR REPLACE PACKAGE BODY jf_api.jf_session_api AS

  -- JF-SEC-002: identity comes strictly from SESSION_USER; never accepts actor/username parameter.
  PROCEDURE get_session_context(
    o_display_name  OUT VARCHAR2,
    o_roles         OUT VARCHAR2,
    o_region_code   OUT VARCHAR2,
    o_unit_code     OUT VARCHAR2,
    o_location_code OUT VARCHAR2,
    o_nav_targets   OUT VARCHAR2
  ) IS
    v_user VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_pid  NUMBER;
    v_nav  VARCHAR2(500) := '';
  BEGIN
    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_user);
    IF v_pid IS NULL THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-002', 'SESSION_PRINCIPAL_INACTIVE', 'SESSION', 'GET_SESSION_CONTEXT', v_user);
    END IF;

    SELECT p.display_name
      INTO o_display_name
      FROM jf_sec.jf_app_principal p
     WHERE p.principal_id = v_pid
       AND p.active_flag = 'Y';

    SELECT LISTAGG(m.role_code, ',') WITHIN GROUP (ORDER BY m.role_code)
      INTO o_roles
      FROM jf_sec.jf_membership m
     WHERE m.principal_id = v_pid
       AND m.active_flag = 'Y'
       AND m.effective_from <= SYSTIMESTAMP
       AND (m.effective_to IS NULL OR m.effective_to > SYSTIMESTAMP);

    IF o_roles IS NULL THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-006', 'SESSION_NO_ACTIVE_ROLE', 'SESSION', 'GET_SESSION_CONTEXT', v_user);
    END IF;

    o_region_code   := jf_sec.jf_sec_pkg.get_principal_region(v_pid);
    o_unit_code     := jf_sec.jf_sec_pkg.get_principal_unit(v_pid);
    o_location_code := jf_sec.jf_sec_pkg.get_principal_location(v_pid);

    -- Server-derived navigation allowlist (presentation only; DB still enforces every rule).
    IF INSTR(o_roles, 'JFR_POLICE') > 0 THEN
      v_nav := v_nav || 'WORK_QUEUE,POLICE_RCC,DOCUMENTS,TASKS,REPORTS';
    ELSIF INSTR(o_roles, 'JFR_INTAKE') > 0 THEN
      v_nav := v_nav || 'WORK_QUEUE,CROWN_INTAKE,REPORTS';
    ELSIF INSTR(o_roles, 'JFR_COUNSEL') > 0 THEN
      v_nav := v_nav || 'WORK_QUEUE,MY_CASES,CROWN_ASSESS,DOCUMENTS,TASKS,REPORTS';
    ELSIF INSTR(o_roles, 'JFR_CROWN_SUP') > 0 THEN
      v_nav := v_nav || 'WORK_QUEUE,CROWN_REVIEW,REASSIGN,REPORTS';
    ELSIF INSTR(o_roles, 'JFR_REGISTRY') > 0 THEN
      v_nav := v_nav || 'WORK_QUEUE,REGISTRY_FILE,SCHEDULER,DOCUMENTS,REPORTS';
    ELSIF INSTR(o_roles, 'JFR_SCHED') > 0 THEN
      v_nav := v_nav || 'WORK_QUEUE,SCHEDULER,HEARING_OUTCOME,REPORTS';
    ELSIF INSTR(o_roles, 'JFR_COURT_CLERK') > 0 THEN
      v_nav := v_nav || 'WORK_QUEUE,SCHEDULER,HEARING_OUTCOME,REPORTS';
    ELSIF INSTR(o_roles, 'JFR_RECORDS') > 0 OR INSTR(o_roles, 'JFR_RECORDS_APPROVER') > 0 THEN
      v_nav := v_nav || 'WORK_QUEUE,RECORDS_HOLDS,REPORTS';
    ELSIF INSTR(o_roles, 'JFR_AUDIT') > 0 THEN
      v_nav := v_nav || 'AUDIT_LOG,REPORTS';
    ELSIF INSTR(o_roles, 'JFR_ACCESS_ADMIN') > 0 THEN
      v_nav := v_nav || 'ACCESS_ADMIN';
    END IF;

    o_nav_targets := v_nav;
  END get_session_context;

END jf_session_api;
/
