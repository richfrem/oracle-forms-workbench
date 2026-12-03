-- FEL example app: owner schema, roles, password profile and accounts. Run as an administrator.
-- Passwords come from .env through run_sql_file.py --secret-from-env (never stored here):
--   &test_pwd  = FEL_TEST_PASSWORD  (all five fictional test users)
--   &build_pwd = FEL_BUILD_PASSWORD (compile-only account)

-- Schema-only owner: owns every object, cannot log in (23ai NO AUTHENTICATION).
CREATE USER fel_owner NO AUTHENTICATION DEFAULT TABLESPACE users QUOTA 50M ON users;

-- Roles: read is the base; clerk and supervisor add the API. Users never get table DML.
CREATE ROLE fel_read_r;
CREATE ROLE fel_clerk_r;
CREATE ROLE fel_supervisor_r;
GRANT fel_read_r TO fel_clerk_r;
GRANT fel_read_r TO fel_supervisor_r;

-- Login limits and password rules for the application users.
CREATE PROFILE fel_user_profile LIMIT
  FAILED_LOGIN_ATTEMPTS 5  PASSWORD_LOCK_TIME 1
  PASSWORD_LIFE_TIME 90    PASSWORD_REUSE_MAX 10  PASSWORD_REUSE_TIME 365
  PASSWORD_VERIFY_FUNCTION ora12c_verify_function;

-- Fictional test users: two offices (Alder, Cedar).
CREATE USER fel_clerk_a  IDENTIFIED BY "&test_pwd" PROFILE fel_user_profile;
CREATE USER fel_clerk_b  IDENTIFIED BY "&test_pwd" PROFILE fel_user_profile;
CREATE USER fel_sup_a    IDENTIFIED BY "&test_pwd" PROFILE fel_user_profile;
CREATE USER fel_review_a IDENTIFIED BY "&test_pwd" PROFILE fel_user_profile;
CREATE USER fel_clerk_c  IDENTIFIED BY "&test_pwd" PROFILE fel_user_profile;
GRANT CREATE SESSION TO fel_clerk_a, fel_clerk_b, fel_sup_a, fel_review_a, fel_clerk_c;
GRANT fel_clerk_r TO fel_clerk_a, fel_clerk_b, fel_clerk_c;
GRANT fel_supervisor_r TO fel_sup_a;
GRANT fel_read_r TO fel_review_a;

-- Compile account for Forms: logs in to compile only; sees no request rows (not mapped in FEL_USER_ACCESS).
CREATE USER fel_build IDENTIFIED BY "&build_pwd" PROFILE fel_user_profile;
GRANT CREATE SESSION TO fel_build;
