-- JusticeFlow WO-6P: JF_SESSION_API.END_SESSION (rule JF-UI-004). Run as DB_USER (admin) AFTER 17_nav_targets.sql.
-- Re-states ONLY the JF_SESSION_API spec and body (get_session_context copied unchanged from 17); existing grants kept.
-- DESIGN: session context is STATELESS BY DESIGN. get_session_context derives everything from SESSION_USER on each call,
-- so the database holds no cached context to clear. "Clearing context on logout" therefore means: the server holds nothing
-- (nothing to leak into a later session), the form clears its GLOBALs/blocks, and the logout is audited here (SESSION_ENDED).
-- See ADR-014. No COMMIT/ROLLBACK here (JF-TXN-001); the audit row is written by the autonomous audit helper.
--   Pure ASCII only.

CREATE OR REPLACE PACKAGE jf_api.jf_session_api AUTHID DEFINER AS
  PROCEDURE get_session_context(
    o_display_name  OUT VARCHAR2,
    o_roles         OUT VARCHAR2,
    o_region_code   OUT VARCHAR2,
    o_unit_code     OUT VARCHAR2,
    o_location_code OUT VARCHAR2,
    o_nav_targets   OUT VARCHAR2
  );
  PROCEDURE end_session(o_status OUT VARCHAR2);
END jf_session_api;
/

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


  -- JF-UI-004: audited logout. Identity strictly from SESSION_USER (JF-SEC-002); uniform denial for unknown/inactive.
  PROCEDURE end_session(o_status OUT VARCHAR2) IS
    v_user VARCHAR2(128) := UPPER(SYS_CONTEXT('USERENV', 'SESSION_USER'));
    v_pid  NUMBER;
  BEGIN
    v_pid := jf_sec.jf_sec_pkg.get_principal_id(v_user);
    IF v_pid IS NULL THEN
      jf_sec.jf_sec_pkg.raise_public_denial(v_user, 'JF-SEC-002', 'SESSION_PRINCIPAL_INACTIVE', 'SESSION', 'END_SESSION', v_user);
    END IF;
    jf_sec.jf_sec_pkg.log_business_audit(
      'SESSION-' || RAWTOHEX(SYS_GUID()), v_pid, v_user, 'SESSION_ENDED', 'INFO', 'JF-UI-004', 'Logout; no server-side context held'
    );
    o_status := 'ENDED';
  END end_session;

END jf_session_api;
/
