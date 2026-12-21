-- JusticeFlow Wave 3 Foundation: idempotent uninstall.
-- Run as DB_USER (admin). Terminates active JF_* sessions before dropping users.

DECLARE
  PROCEDURE kill_user_sessions(p_username VARCHAR2) IS
  BEGIN
    FOR s IN (
      SELECT sid, serial#
        FROM v$session
       WHERE username = UPPER(p_username)
    ) LOOP
      BEGIN
        EXECUTE IMMEDIATE 'ALTER SYSTEM KILL SESSION '''
          || s.sid || ',' || s.serial# || ''' IMMEDIATE';
      EXCEPTION
        WHEN OTHERS THEN
          NULL;
      END;
    END LOOP;
  END;

  PROCEDURE drop_ctx(p_ctx VARCHAR2) IS
  BEGIN
    EXECUTE IMMEDIATE 'DROP CONTEXT ' || p_ctx;
  EXCEPTION
    WHEN OTHERS THEN
      IF SQLCODE NOT IN (-4043, -942) THEN
        NULL;
      END IF;
  END;

  PROCEDURE drop_user_safe(p_username VARCHAR2) IS
  BEGIN
    FOR attempt IN 1..5 LOOP
      BEGIN
        EXECUTE IMMEDIATE 'DROP USER ' || p_username || ' CASCADE';
        RETURN;
      EXCEPTION
        WHEN OTHERS THEN
          IF SQLCODE = -1918 THEN
            RETURN;
          ELSIF SQLCODE = -1940 AND attempt < 5 THEN
            kill_user_sessions(p_username);
            DBMS_SESSION.SLEEP(1);
          ELSE
            RAISE;
          END IF;
      END;
    END LOOP;
  END;

  PROCEDURE drop_role_safe(p_role VARCHAR2) IS
  BEGIN
    EXECUTE IMMEDIATE 'DROP ROLE ' || p_role;
  EXCEPTION
    WHEN OTHERS THEN
      IF SQLCODE != -1919 THEN
        RAISE;
      END IF;
  END;

  PROCEDURE drop_profile_safe(p_profile VARCHAR2) IS
  BEGIN
    EXECUTE IMMEDIATE 'DROP PROFILE ' || p_profile || ' CASCADE';
  EXCEPTION
    WHEN OTHERS THEN
      IF SQLCODE != -2380 THEN
        RAISE;
      END IF;
  END;
BEGIN
  -- Kill any active JF_* sessions first so DROP USER never hits ORA-01940.
  FOR u IN (
    SELECT username
      FROM dba_users
     WHERE username LIKE 'JF\_%' ESCAPE '\'
  ) LOOP
    kill_user_sessions(u.username);
  END LOOP;

  -- Brief pause to allow PMON to clear killed sessions.
  DBMS_SESSION.SLEEP(1);

  drop_ctx('jf_rpt_ctx');

  -- Service and build accounts.
  drop_user_safe('JF_REPORT_SVC');
  drop_user_safe('JF_BUILD');

  -- All 22 named persona users.
  drop_user_safe('JF_N_POL_A');
  drop_user_safe('JF_N_POL_B');
  drop_user_safe('JF_N_POL_SUP');
  drop_user_safe('JF_C_POL_A');
  drop_user_safe('JF_N_INTAKE');
  drop_user_safe('JF_C_INTAKE');
  drop_user_safe('JF_N_CROWN_A');
  drop_user_safe('JF_N_CROWN_B');
  drop_user_safe('JF_C_CROWN_A');
  drop_user_safe('JF_N_CROWN_SUP');
  drop_user_safe('JF_N_SEALED_COUNSEL');
  drop_user_safe('JF_N_REGISTRY');
  drop_user_safe('JF_C_REGISTRY');
  drop_user_safe('JF_N_SCHED_A');
  drop_user_safe('JF_N_SCHED_B');
  drop_user_safe('JF_C_SCHED_A');
  drop_user_safe('JF_N_COURT_CLERK');
  drop_user_safe('JF_N_RECORDS');
  drop_user_safe('JF_N_RECORDS_SUP');
  drop_user_safe('JF_N_AUDITOR');
  drop_user_safe('JF_N_ACCESS_ADMIN_A');
  drop_user_safe('JF_N_ACCESS_ADMIN_B');

  -- Test-only read-only verification account and its view owner (15_verify_schema.sql).
  drop_user_safe('JF_VERIFY');
  drop_user_safe('JF_VERIFY_V');

  -- Schema-only owners (dropping JF_API CASCADE also removes JF_WORKSPACE_API from 10_api_workspace.sql).
  drop_user_safe('JF_API');
  drop_user_safe('JF_SEC');
  drop_user_safe('JF_DATA');

  -- All 13 narrow DB roles.
  drop_role_safe('JFR_REPORT_WORKER');
  drop_role_safe('JFR_ACCESS_ADMIN');
  drop_role_safe('JFR_AUDIT');
  drop_role_safe('JFR_RECORDS_APPROVER');
  drop_role_safe('JFR_RECORDS');
  drop_role_safe('JFR_COURT_CLERK');
  drop_role_safe('JFR_SCHED');
  drop_role_safe('JFR_REGISTRY');
  drop_role_safe('JFR_CROWN_SUP');
  drop_role_safe('JFR_COUNSEL');
  drop_role_safe('JFR_INTAKE');
  drop_role_safe('JFR_POLICE_SUP');
  drop_role_safe('JFR_POLICE');

  drop_profile_safe('JF_USER_PROFILE');
END;
/
