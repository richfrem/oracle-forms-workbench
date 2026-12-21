-- JusticeFlow Wave 3 Foundation: schema-only owners, profile, 13 roles, 22 persona users, build and report svc.
-- Run as DB_USER (admin) via run_sql_file.py --secret-from-env:
--   &test_pwd  = JFLOW_TEST_PASSWORD
--   &build_pwd = JFLOW_BUILD_PASSWORD
-- JF-SEC-001: zero base-table DML/SELECT grants to runtime roles/users; zero PUBLIC/ANY/DBA/EXEMPT ACCESS POLICY grants.
-- JF-SEC-002: isolated NO AUTHENTICATION schema owners (JF_DATA, JF_SEC, JF_API).

CREATE USER jf_data NO AUTHENTICATION DEFAULT TABLESPACE users QUOTA 100M ON users;
CREATE USER jf_sec  NO AUTHENTICATION DEFAULT TABLESPACE users QUOTA 50M ON users;
CREATE USER jf_api  NO AUTHENTICATION DEFAULT TABLESPACE users QUOTA 50M ON users;

-- Minimal build-time privileges for schema owners only.
GRANT CREATE TABLE, CREATE TRIGGER, CREATE SEQUENCE TO jf_data;
GRANT CREATE TABLE, CREATE TRIGGER, CREATE SEQUENCE, CREATE PROCEDURE TO jf_sec;
GRANT CREATE TYPE, CREATE PROCEDURE TO jf_api;

-- Password profile aligned with repository security conventions.
CREATE PROFILE jf_user_profile LIMIT
  FAILED_LOGIN_ATTEMPTS 5
  PASSWORD_LOCK_TIME 1
  PASSWORD_LIFE_TIME 90
  PASSWORD_REUSE_MAX 10
  PASSWORD_REUSE_TIME 365
  PASSWORD_VERIFY_FUNCTION ora12c_verify_function;

-- 13 narrow DB roles (package EXECUTE granted in Wave 4; zero table grants).
CREATE ROLE jfr_police;
CREATE ROLE jfr_police_sup;
CREATE ROLE jfr_intake;
CREATE ROLE jfr_counsel;
CREATE ROLE jfr_crown_sup;
CREATE ROLE jfr_registry;
CREATE ROLE jfr_sched;
CREATE ROLE jfr_court_clerk;
CREATE ROLE jfr_records;
CREATE ROLE jfr_records_approver;
CREATE ROLE jfr_audit;
CREATE ROLE jfr_access_admin;
CREATE ROLE jfr_report_worker;

-- 22 named persona users (exact 1-for-1 match with rules/persona-manifest.json, excluding DEPLOY_OP).
CREATE USER jf_n_pol_a          IDENTIFIED BY "&test_pwd" PROFILE jf_user_profile;
CREATE USER jf_n_pol_b          IDENTIFIED BY "&test_pwd" PROFILE jf_user_profile;
CREATE USER jf_n_pol_sup        IDENTIFIED BY "&test_pwd" PROFILE jf_user_profile;
CREATE USER jf_c_pol_a          IDENTIFIED BY "&test_pwd" PROFILE jf_user_profile;
CREATE USER jf_n_intake         IDENTIFIED BY "&test_pwd" PROFILE jf_user_profile;
CREATE USER jf_c_intake         IDENTIFIED BY "&test_pwd" PROFILE jf_user_profile;
CREATE USER jf_n_crown_a        IDENTIFIED BY "&test_pwd" PROFILE jf_user_profile;
CREATE USER jf_n_crown_b        IDENTIFIED BY "&test_pwd" PROFILE jf_user_profile;
CREATE USER jf_c_crown_a        IDENTIFIED BY "&test_pwd" PROFILE jf_user_profile;
CREATE USER jf_n_crown_sup      IDENTIFIED BY "&test_pwd" PROFILE jf_user_profile;
CREATE USER jf_n_sealed_counsel IDENTIFIED BY "&test_pwd" PROFILE jf_user_profile;
CREATE USER jf_n_registry       IDENTIFIED BY "&test_pwd" PROFILE jf_user_profile;
CREATE USER jf_c_registry       IDENTIFIED BY "&test_pwd" PROFILE jf_user_profile;
CREATE USER jf_n_sched_a        IDENTIFIED BY "&test_pwd" PROFILE jf_user_profile;
CREATE USER jf_n_sched_b        IDENTIFIED BY "&test_pwd" PROFILE jf_user_profile;
CREATE USER jf_c_sched_a        IDENTIFIED BY "&test_pwd" PROFILE jf_user_profile;
CREATE USER jf_n_court_clerk    IDENTIFIED BY "&test_pwd" PROFILE jf_user_profile;
CREATE USER jf_n_records        IDENTIFIED BY "&test_pwd" PROFILE jf_user_profile;
CREATE USER jf_n_records_sup    IDENTIFIED BY "&test_pwd" PROFILE jf_user_profile;
CREATE USER jf_n_auditor        IDENTIFIED BY "&test_pwd" PROFILE jf_user_profile;
CREATE USER jf_n_access_admin_a IDENTIFIED BY "&test_pwd" PROFILE jf_user_profile;
CREATE USER jf_n_access_admin_b IDENTIFIED BY "&test_pwd" PROFILE jf_user_profile;

-- CREATE SESSION only.
GRANT CREATE SESSION TO
  jf_n_pol_a, jf_n_pol_b, jf_n_pol_sup, jf_c_pol_a,
  jf_n_intake, jf_c_intake,
  jf_n_crown_a, jf_n_crown_b, jf_c_crown_a, jf_n_crown_sup, jf_n_sealed_counsel,
  jf_n_registry, jf_c_registry,
  jf_n_sched_a, jf_n_sched_b, jf_c_sched_a,
  jf_n_court_clerk,
  jf_n_records, jf_n_records_sup,
  jf_n_auditor,
  jf_n_access_admin_a, jf_n_access_admin_b;

-- Single narrow functional role per persona (mutually exclusive SoD enforced).
-- JF-SEC-007: ACCESS_ADMIN holds no case content or review role.
-- JF-SEC-009: COUNSEL and CROWN_SUP are never co-granted.
-- JF-REC-002: RECORDS and RECORDS_APPROVER are never co-granted.
GRANT jfr_police           TO jf_n_pol_a, jf_n_pol_b, jf_c_pol_a;
GRANT jfr_police_sup       TO jf_n_pol_sup;
GRANT jfr_intake           TO jf_n_intake, jf_c_intake;
GRANT jfr_counsel          TO jf_n_crown_a, jf_n_crown_b, jf_c_crown_a, jf_n_sealed_counsel;
GRANT jfr_crown_sup        TO jf_n_crown_sup;
GRANT jfr_registry         TO jf_n_registry, jf_c_registry;
GRANT jfr_sched            TO jf_n_sched_a, jf_n_sched_b, jf_c_sched_a;
GRANT jfr_court_clerk      TO jf_n_court_clerk;
GRANT jfr_records          TO jf_n_records;
GRANT jfr_records_approver TO jf_n_records_sup;
GRANT jfr_audit            TO jf_n_auditor;
GRANT jfr_access_admin     TO jf_n_access_admin_a, jf_n_access_admin_b;

-- Compile-only account (not in JF_APP_PRINCIPAL, zero table grants).
CREATE USER jf_build IDENTIFIED BY "&build_pwd" PROFILE jf_user_profile;
GRANT CREATE SESSION TO jf_build;

-- Dedicated report worker account (worker role only; zero base-table grants).
CREATE USER jf_report_svc IDENTIFIED BY "&test_pwd" PROFILE jf_user_profile;
GRANT CREATE SESSION TO jf_report_svc;
GRANT jfr_report_worker TO jf_report_svc;
