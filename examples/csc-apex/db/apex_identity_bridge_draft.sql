-- DRAFT ONLY — NOT EXECUTED OR VERIFIED AGAINST A LIVE APEX/ORDS DATABASE.
-- Replaces direct SYS_CONTEXT('USERENV', 'SESSION_USER') assumptions in CSC
-- (examples/csc/sql/03_packages.sql) for pooled ORDS/APEX requests (CSC-BR-001).
-- Security rule: fail closed if no trusted authenticated user is present.

CREATE OR REPLACE FUNCTION csc_current_user RETURN VARCHAR2 IS
  l_apex_user VARCHAR2(255) := SYS_CONTEXT('APEX$SESSION', 'APP_USER');
BEGIN
  -- In APEX requests, APEX$SESSION.APP_USER identifies the authenticated user.
  -- Outside APEX (e.g., direct Forms/SQL*Plus tests), fall back to SESSION_USER.
  IF l_apex_user IS NOT NULL THEN
    RETURN UPPER(l_apex_user);
  END IF;
  RETURN SYS_CONTEXT('USERENV', 'SESSION_USER');
END csc_current_user;
/
