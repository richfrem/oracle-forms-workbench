-- CSC example app: remove everything the install creates, so the install can be rerun cleanly.
-- Run as an administrator (the testbed DB_USER holds DBA). Safe when nothing exists yet.
SET SERVEROUTPUT ON
DECLARE
  v_left NUMBER;
  PROCEDURE run(p_sql IN VARCHAR2) IS
  BEGIN
    EXECUTE IMMEDIATE p_sql;
    DBMS_OUTPUT.PUT_LINE('done: ' || p_sql);
  EXCEPTION
    WHEN OTHERS THEN
      DBMS_OUTPUT.PUT_LINE('skip: ' || p_sql || ' (' || SQLCODE || ')');
  END;
BEGIN
  -- An open session (for example an FSAL window still signed in) blocks DROP USER (ORA-01940): end
  -- the example's own sessions first. Local testbed only.
  FOR s IN (SELECT sid, serial# AS serial FROM v$session WHERE username LIKE 'CSC\_%' ESCAPE '\') LOOP
    run('ALTER SYSTEM KILL SESSION ''' || s.sid || ',' || s.serial || ''' IMMEDIATE');
  END LOOP;
  -- KILL SESSION returns before the session is gone; wait (up to 30 s) or the drops below fail.
  FOR i IN 1 .. 30 LOOP
    SELECT COUNT(*) INTO v_left FROM v$session WHERE username LIKE 'CSC\_%' ESCAPE '\';
    EXIT WHEN v_left = 0;
    DBMS_SESSION.SLEEP(1);
  END LOOP;
  run('NOAUDIT POLICY csc_data_aud');
  run('NOAUDIT POLICY csc_logon_aud');
  run('DROP AUDIT POLICY csc_data_aud');
  run('DROP AUDIT POLICY csc_logon_aud');
  FOR u IN (SELECT username FROM dba_users WHERE username LIKE 'CSC\_%' ESCAPE '\') LOOP
    run('DROP USER ' || u.username || ' CASCADE');
  END LOOP;
  FOR r IN (SELECT role FROM dba_roles WHERE role IN ('CSC_USER_R')) LOOP
    run('DROP ROLE ' || r.role);
  END LOOP;
  run('DROP PROFILE csc_user_profile');
END;
/
