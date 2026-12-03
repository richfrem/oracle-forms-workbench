-- Template: defense in depth for an application schema. Run as an administrator (SYSTEM in the PDB).
-- Replace <OWNER>, <APP>, <TABLE>, <USER>. Read references/security-hardening.md first.

-- 1. Password and login limits for application users.
CREATE PROFILE <APP>_users LIMIT
  FAILED_LOGIN_ATTEMPTS 5  PASSWORD_LOCK_TIME 1/24
  PASSWORD_LIFE_TIME 90    PASSWORD_REUSE_MAX 5  PASSWORD_REUSE_TIME 365
  PASSWORD_VERIFY_FUNCTION ora12c_verify_function
  SESSIONS_PER_USER 5      IDLE_TIME 60;
ALTER USER <USER> PROFILE <APP>_users;

-- 2. Secure application role: enabled only by the owner's package after its own checks.
CREATE OR REPLACE PACKAGE <OWNER>.<APP>_role_ctl AUTHID CURRENT_USER IS
  PROCEDURE enable_edit;
END;
/
CREATE OR REPLACE PACKAGE BODY <OWNER>.<APP>_role_ctl IS
  PROCEDURE enable_edit IS
  BEGIN
    IF SYS_CONTEXT('USERENV','MODULE') LIKE 'frmweb%' OR SYS_CONTEXT('USERENV','IP_ADDRESS') IS NOT NULL THEN
      DBMS_SESSION.SET_ROLE('<APP>_EDIT_SAR');
    ELSE
      RAISE_APPLICATION_ERROR(-20100, 'Edit role not allowed from here');
    END IF;
  END;
END;
/
CREATE ROLE <APP>_edit_sar IDENTIFIED USING <OWNER>.<APP>_role_ctl;
GRANT <APP>_edit_sar TO <USER>;
ALTER USER <USER> DEFAULT ROLE ALL EXCEPT <APP>_edit_sar;
-- Grant DML to <APP>_edit_sar instead of a plain role; the form calls <OWNER>.<APP>_role_ctl.enable_edit.

-- 3. Row-level security (Virtual Private Database): a predicate added to every statement on the table.
CREATE OR REPLACE FUNCTION <OWNER>.<TABLE>_vpd (p_schema IN VARCHAR2, p_object IN VARCHAR2) RETURN VARCHAR2 IS
BEGIN
  IF SYS_CONTEXT('USERENV','SESSION_USER') IN ('<OWNER>', 'SYSTEM') THEN
    -- no filter
    RETURN NULL;
  END IF;
  -- example predicate: only active rows
  RETURN 'status = ''A''';
  -- Per-user rows: RETURN 'dept_id = SYS_CONTEXT(''<APP>_CTX'', ''DEPT_ID'')' with an application context
  -- (CREATE CONTEXT <APP>_ctx USING <OWNER>.<APP>_ctx_pkg; DBMS_SESSION.SET_CONTEXT at logon).
END;
/
BEGIN
  DBMS_RLS.ADD_POLICY(object_schema => '<OWNER>', object_name => '<TABLE>', policy_name => '<TABLE>_by_dept',
                      function_schema => '<OWNER>', policy_function => '<TABLE>_vpd',
                      statement_types => 'SELECT,INSERT,UPDATE,DELETE', update_check => TRUE);
END;
/

-- 4. Audit who changes the table and who fails to log in (unified auditing).
CREATE AUDIT POLICY <APP>_dml_pol ACTIONS INSERT ON <OWNER>.<TABLE>, UPDATE ON <OWNER>.<TABLE>, DELETE ON <OWNER>.<TABLE>;
AUDIT POLICY <APP>_dml_pol;
CREATE AUDIT POLICY <APP>_logon_pol ACTIONS LOGON;
AUDIT POLICY <APP>_logon_pol WHENEVER NOT SUCCESSFUL;
-- Read: SELECT event_timestamp, dbusername, action_name, object_name, return_code FROM unified_audit_trail ORDER BY 1 DESC;

-- 5. Take back what PUBLIC should not have (check application impact first).
-- REVOKE EXECUTE ON UTL_FILE FROM PUBLIC;  REVOKE EXECUTE ON UTL_HTTP FROM PUBLIC;
