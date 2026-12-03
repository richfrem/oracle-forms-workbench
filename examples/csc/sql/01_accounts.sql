-- CSC example app: owner schema, role, password profile and accounts. Run as an administrator.
-- Passwords come from .env through run_sql_file.py --secret-from-env (never stored here):
--   &test_pwd  = CSC_TEST_PASSWORD  (all fictional test users)
--   &build_pwd = CSC_BUILD_PASSWORD (compile-only account)

-- Schema-only owner: owns every object, cannot log in (23ai NO AUTHENTICATION).
CREATE USER csc_owner NO AUTHENTICATION DEFAULT TABLESPACE users QUOTA 50M ON users;

-- One database role for every user: read the views, call CSC_API. What each person may DO is decided
-- by CSC_API from CSC_USER_ACCESS (application roles), so a refused call returns a rule message (CSC-BR-002).
CREATE ROLE csc_user_r;

CREATE PROFILE csc_user_profile LIMIT
  FAILED_LOGIN_ATTEMPTS 5  PASSWORD_LOCK_TIME 1
  PASSWORD_LIFE_TIME 90    PASSWORD_REUSE_MAX 10  PASSWORD_REUSE_TIME 365
  PASSWORD_VERIFY_FUNCTION ora12c_verify_function;

-- Fictional test users: Alder (office 10) and Cedar (office 20).
CREATE USER csc_intake_a  IDENTIFIED BY "&test_pwd" PROFILE csc_user_profile;
CREATE USER csc_intake_b  IDENTIFIED BY "&test_pwd" PROFILE csc_user_profile;
CREATE USER csc_intake_c  IDENTIFIED BY "&test_pwd" PROFILE csc_user_profile;
CREATE USER csc_coord_a   IDENTIFIED BY "&test_pwd" PROFILE csc_user_profile;
CREATE USER csc_officer_a IDENTIFIED BY "&test_pwd" PROFILE csc_user_profile;
CREATE USER csc_officer_b IDENTIFIED BY "&test_pwd" PROFILE csc_user_profile;
CREATE USER csc_officer_c IDENTIFIED BY "&test_pwd" PROFILE csc_user_profile;
CREATE USER csc_sup_a     IDENTIFIED BY "&test_pwd" PROFILE csc_user_profile;
CREATE USER csc_dual_a    IDENTIFIED BY "&test_pwd" PROFILE csc_user_profile;
CREATE USER csc_review_a  IDENTIFIED BY "&test_pwd" PROFILE csc_user_profile;
GRANT CREATE SESSION TO csc_intake_a, csc_intake_b, csc_intake_c, csc_coord_a, csc_officer_a,
  csc_officer_b, csc_officer_c, csc_sup_a, csc_dual_a, csc_review_a;
GRANT csc_user_r TO csc_intake_a, csc_intake_b, csc_intake_c, csc_coord_a, csc_officer_a,
  csc_officer_b, csc_officer_c, csc_sup_a, csc_dual_a, csc_review_a;

-- Compile account for Forms: compiles only; not mapped in CSC_USER_ACCESS, so it sees no case rows.
CREATE USER csc_build IDENTIFIED BY "&build_pwd" PROFILE csc_user_profile;
GRANT CREATE SESSION TO csc_build;
