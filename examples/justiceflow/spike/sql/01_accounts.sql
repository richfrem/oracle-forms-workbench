-- JusticeFlow Wave 2 spike: schema-only owners, profile, roles, and runtime accounts.
-- Run as DB_USER (admin) via run_sql_file.py --secret-from-env:
--   &test_pwd  = JFLOW_TEST_PASSWORD  (runtime accounts & report worker)
--   &build_pwd = JFLOW_BUILD_PASSWORD (compile-only account)
-- JF-SEC-001: zero base-table grants to runtime roles/users; zero PUBLIC/ANY/DBA/EXEMPT ACCESS POLICY grants.
-- JF-SEC-002: isolated NO AUTHENTICATION schema owners (JF_DATA, JF_SEC, JF_API).

-- Schema-only owners (cannot log in).
CREATE USER jf_data NO AUTHENTICATION DEFAULT TABLESPACE users QUOTA 20M ON users;
CREATE USER jf_sec  NO AUTHENTICATION DEFAULT TABLESPACE users QUOTA 20M ON users;
CREATE USER jf_api  NO AUTHENTICATION DEFAULT TABLESPACE users QUOTA 20M ON users;

-- Minimal build-time privileges for schema owners (no ANY, no DBA, no EXEMPT ACCESS POLICY).
GRANT CREATE TABLE TO jf_data;
GRANT CREATE TABLE, CREATE PROCEDURE TO jf_sec;
GRANT CREATE TYPE, CREATE PROCEDURE TO jf_api;

-- Password profile aligned with repo security conventions.
CREATE PROFILE jf_user_profile LIMIT
  FAILED_LOGIN_ATTEMPTS 5  PASSWORD_LOCK_TIME 1
  PASSWORD_LIFE_TIME 90    PASSWORD_REUSE_MAX 10  PASSWORD_REUSE_TIME 365
  PASSWORD_VERIFY_FUNCTION ora12c_verify_function;

-- Narrow functional roles (package EXECUTE only; granted in 05_grants.sql).
CREATE ROLE jfr_counsel;
CREATE ROLE jfr_crown_sup;
CREATE ROLE jfr_report_worker;

-- Runtime accounts (CREATE SESSION + single narrow role ONLY).
CREATE USER jf_n_crown_a   IDENTIFIED BY "&test_pwd" PROFILE jf_user_profile;
CREATE USER jf_n_crown_b   IDENTIFIED BY "&test_pwd" PROFILE jf_user_profile;
CREATE USER jf_c_crown_a   IDENTIFIED BY "&test_pwd" PROFILE jf_user_profile;
CREATE USER jf_n_crown_sup IDENTIFIED BY "&test_pwd" PROFILE jf_user_profile;

GRANT CREATE SESSION TO jf_n_crown_a, jf_n_crown_b, jf_c_crown_a, jf_n_crown_sup;
GRANT jfr_counsel    TO jf_n_crown_a, jf_n_crown_b, jf_c_crown_a;
GRANT jfr_crown_sup  TO jf_n_crown_sup;

-- Compile-only account (not in JF_APP_PRINCIPAL, zero table grants).
CREATE USER jf_build IDENTIFIED BY "&build_pwd" PROFILE jf_user_profile;
GRANT CREATE SESSION TO jf_build;

-- Report worker account (worker role ONLY; zero JF_SPIKE_API and zero base-table grants).
CREATE USER jf_report_svc IDENTIFIED BY "&test_pwd" PROFILE jf_user_profile;
GRANT CREATE SESSION TO jf_report_svc;
GRANT jfr_report_worker TO jf_report_svc;
