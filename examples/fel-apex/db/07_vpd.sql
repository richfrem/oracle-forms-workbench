-- Reproducible DBMS_RLS VPD policy definition for FEL-APEX in APEXPDB1.
-- Run as SYSDBA after install_fel_apex.sql.
-- Enforces fail-closed office isolation via fel_current_user (APEX$SESSION.APP_USER first,
-- then USERENV.SESSION_USER). Unmapped/cleared sessions see 0 rows.

ALTER SESSION SET CONTAINER = APEXPDB1;
ALTER SESSION SET CURRENT_SCHEMA = APEX_DEV_OWNER;

CREATE OR REPLACE PACKAGE fel_sec IS
  FUNCTION request_predicate (p_schema IN VARCHAR2, p_object IN VARCHAR2) RETURN VARCHAR2;
  FUNCTION line_predicate (p_schema IN VARCHAR2, p_object IN VARCHAR2) RETURN VARCHAR2;
END fel_sec;
/
CREATE OR REPLACE PACKAGE BODY fel_sec IS
  FUNCTION request_predicate (p_schema IN VARCHAR2, p_object IN VARCHAR2) RETURN VARCHAR2 IS
  BEGIN
    RETURN 'office_id = (SELECT ua.office_id FROM apex_dev_owner.fel_user_access ua '
        || 'WHERE ua.db_username = apex_dev_owner.fel_current_user AND ua.active_flag = ''Y'')';
  END;

  FUNCTION line_predicate (p_schema IN VARCHAR2, p_object IN VARCHAR2) RETURN VARCHAR2 IS
  BEGIN
    RETURN 'request_id IN (SELECT r.request_id FROM apex_dev_owner.fel_request r)';
  END;
END fel_sec;
/

BEGIN
  BEGIN
    DBMS_RLS.DROP_POLICY('APEX_DEV_OWNER', 'FEL_REQUEST', 'FEL_REQUEST_VPD');
  EXCEPTION WHEN OTHERS THEN NULL;
  END;
  BEGIN
    DBMS_RLS.DROP_POLICY('APEX_DEV_OWNER', 'FEL_REQUEST_LINE', 'FEL_LINE_VPD');
  EXCEPTION WHEN OTHERS THEN NULL;
  END;
  DBMS_RLS.ADD_POLICY(
    object_schema   => 'APEX_DEV_OWNER',
    object_name     => 'FEL_REQUEST',
    policy_name     => 'FEL_REQUEST_VPD',
    function_schema => 'APEX_DEV_OWNER',
    policy_function => 'FEL_SEC.REQUEST_PREDICATE',
    statement_types => 'SELECT,INSERT,UPDATE,DELETE',
    update_check    => TRUE
  );
  DBMS_RLS.ADD_POLICY(
    object_schema   => 'APEX_DEV_OWNER',
    object_name     => 'FEL_REQUEST_LINE',
    policy_name     => 'FEL_LINE_VPD',
    function_schema => 'APEX_DEV_OWNER',
    policy_function => 'FEL_SEC.LINE_PREDICATE',
    statement_types => 'SELECT,INSERT,UPDATE,DELETE',
    update_check    => TRUE
  );
END;
/
