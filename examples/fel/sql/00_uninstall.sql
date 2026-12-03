-- FEL example app: remove everything the install creates, so the install can be rerun cleanly.
-- Run as an administrator (the testbed DB_USER holds DBA). Safe when nothing exists yet.
SET SERVEROUTPUT ON
DECLARE
  PROCEDURE run(p_sql IN VARCHAR2) IS
  BEGIN
    EXECUTE IMMEDIATE p_sql;
    DBMS_OUTPUT.PUT_LINE('done: ' || p_sql);
  EXCEPTION
    WHEN OTHERS THEN
      DBMS_OUTPUT.PUT_LINE('skip: ' || p_sql || ' (' || SQLCODE || ')');
  END;
BEGIN
  run('NOAUDIT POLICY fel_data_aud');
  run('NOAUDIT POLICY fel_logon_aud');
  run('DROP AUDIT POLICY fel_data_aud');
  run('DROP AUDIT POLICY fel_logon_aud');
  FOR u IN (SELECT username FROM dba_users
             WHERE username IN ('FEL_CLERK_A','FEL_CLERK_B','FEL_SUP_A','FEL_REVIEW_A','FEL_CLERK_C','FEL_BUILD','FEL_OWNER')) LOOP
    run('DROP USER ' || u.username || ' CASCADE');
  END LOOP;
  FOR r IN (SELECT role FROM dba_roles WHERE role IN ('FEL_READ_R','FEL_CLERK_R','FEL_SUPERVISOR_R')) LOOP
    run('DROP ROLE ' || r.role);
  END LOOP;
  run('DROP PROFILE fel_user_profile');
END;
/
