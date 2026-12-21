-- JusticeFlow Wave 2 spike: idempotent uninstall. Run as DB_USER (admin).
-- Ends any open sessions for spike accounts before dropping users (avoids ORA-01940).

DECLARE
  PROCEDURE kill_user_sessions(p_username VARCHAR2) IS
  BEGIN
    FOR s IN (SELECT sid, serial# FROM v$session WHERE username = UPPER(p_username)) LOOP
      BEGIN
        EXECUTE IMMEDIATE 'ALTER SYSTEM KILL SESSION ''' || s.sid || ',' || s.serial# || ''' IMMEDIATE';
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
    kill_user_sessions(p_username);
    EXECUTE IMMEDIATE 'DROP USER ' || p_username || ' CASCADE';
  EXCEPTION
    WHEN OTHERS THEN
      IF SQLCODE != -1918 THEN
        RAISE;
      END IF;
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
  drop_ctx('jf_rpt_ctx');

  drop_user_safe('JF_REPORT_SVC');
  drop_user_safe('JF_BUILD');
  drop_user_safe('JF_N_CROWN_SUP');
  drop_user_safe('JF_C_CROWN_A');
  drop_user_safe('JF_N_CROWN_B');
  drop_user_safe('JF_N_CROWN_A');

  drop_user_safe('JF_API');
  drop_user_safe('JF_SEC');
  drop_user_safe('JF_DATA');

  drop_role_safe('JFR_REPORT_WORKER');
  drop_role_safe('JFR_CROWN_SUP');
  drop_role_safe('JFR_COUNSEL');

  drop_profile_safe('JF_USER_PROFILE');
END;
/
