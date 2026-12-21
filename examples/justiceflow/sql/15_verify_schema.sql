-- JusticeFlow Wave 6 verification schema (ADR-013): TEST-ONLY, READ-ONLY account JF_VERIFY.
-- Run as DB_USER (admin) via run_sql_file.py --secret-from-env verify_pwd=JFLOW_VERIFY_PASSWORD. Idempotent: safe to run again.
--   JF_VERIFY_V : NO AUTHENTICATION view owner. Holds the views and SELECT on the base tables the views read. Cannot log in.
--   JF_VERIFY   : login account. CREATE SESSION plus SELECT on the JF_VERIFY_V views only. No DML, no EXECUTE, no roles,
--                 no admin or system privileges, no EXEMPT ACCESS POLICY, no grants to PUBLIC or any JFR_ role.
-- Views expose non-sensitive columns only (no narrative, assessment notes, deliberation or comment text, contact data,
-- document content, job scope or output). VPD stays enabled: tables under a VPD policy have NO view here and are
-- verified through the authorised APIs (see sub-agents/verifier.md).
--   Pure ASCII only. No inline comments after semicolons.

DECLARE
  PROCEDURE drop_user_if_exists(p_user IN VARCHAR2) IS
  BEGIN
    FOR s IN (SELECT sid, serial# FROM v$session WHERE username = p_user) LOOP
      BEGIN
        EXECUTE IMMEDIATE 'ALTER SYSTEM KILL SESSION ''' || s.sid || ',' || s.serial# || ''' IMMEDIATE';
      EXCEPTION
        WHEN OTHERS THEN NULL;
      END;
    END LOOP;
    EXECUTE IMMEDIATE 'DROP USER ' || p_user || ' CASCADE';
  EXCEPTION
    WHEN OTHERS THEN
      IF SQLCODE != -1918 THEN
        RAISE;
      END IF;
  END;
BEGIN
  drop_user_if_exists('JF_VERIFY');
  drop_user_if_exists('JF_VERIFY_V');
END;
/

CREATE USER jf_verify_v NO AUTHENTICATION;
CREATE USER jf_verify IDENTIFIED BY "&verify_pwd" PROFILE jf_user_profile;
GRANT CREATE SESSION TO jf_verify;

-- Base-table SELECT for the view owner only (table level: Oracle has no column-level SELECT grant). WITH GRANT OPTION is
-- required so the owner may grant its views onward; JF_VERIFY_V has no authentication and nobody can connect as it.

GRANT SELECT ON jf_data.jf_allegation TO jf_verify_v WITH GRANT OPTION;
GRANT SELECT ON jf_data.jf_allegation_decision TO jf_verify_v WITH GRANT OPTION;
GRANT SELECT ON jf_data.jf_assessment_version TO jf_verify_v WITH GRANT OPTION;
GRANT SELECT ON jf_data.jf_case_task TO jf_verify_v WITH GRANT OPTION;
GRANT SELECT ON jf_data.jf_charging_release TO jf_verify_v WITH GRANT OPTION;
GRANT SELECT ON jf_data.jf_court_location TO jf_verify_v WITH GRANT OPTION;
GRANT SELECT ON jf_data.jf_crown_intake TO jf_verify_v WITH GRANT OPTION;
GRANT SELECT ON jf_data.jf_hearing TO jf_verify_v WITH GRANT OPTION;
GRANT SELECT ON jf_data.jf_hearing_booking TO jf_verify_v WITH GRANT OPTION;
GRANT SELECT ON jf_data.jf_hearing_outcome TO jf_verify_v WITH GRANT OPTION;
GRANT SELECT ON jf_data.jf_inbox_receipt TO jf_verify_v WITH GRANT OPTION;
GRANT SELECT ON jf_data.jf_outbox_event TO jf_verify_v WITH GRANT OPTION;
GRANT SELECT ON jf_data.jf_registry_receipt TO jf_verify_v WITH GRANT OPTION;
GRANT SELECT ON jf_data.jf_report_job TO jf_verify_v WITH GRANT OPTION;
GRANT SELECT ON jf_data.jf_request_idempotency TO jf_verify_v WITH GRANT OPTION;
GRANT SELECT ON jf_data.jf_supervisory_review TO jf_verify_v WITH GRANT OPTION;
GRANT SELECT ON jf_sec.jf_access_audit_event TO jf_verify_v WITH GRANT OPTION;
GRANT SELECT ON jf_sec.jf_access_request TO jf_verify_v WITH GRANT OPTION;
GRANT SELECT ON jf_sec.jf_business_audit_event TO jf_verify_v WITH GRANT OPTION;
GRANT SELECT ON jf_sec.jf_membership TO jf_verify_v WITH GRANT OPTION;
GRANT SELECT ON jf_sec.jf_role_change_event TO jf_verify_v WITH GRANT OPTION;
GRANT SELECT ON jf_sec.jf_workflow_event TO jf_verify_v WITH GRANT OPTION;

CREATE OR REPLACE VIEW jf_verify_v.JFV_WORKFLOW_EVENT AS
SELECT wf_event_id,
       correlation_id,
       aggregate_name,
       entity_id,
       from_status,
       to_status,
       command_code,
       entity_version,
       actor_principal_id,
       created_at
  FROM jf_sec.jf_workflow_event;

CREATE OR REPLACE VIEW jf_verify_v.JFV_BUSINESS_AUDIT AS
SELECT audit_id,
       correlation_id,
       actor_principal_id,
       actor_username,
       operation_code,
       outcome_code,
       rule_id,
       created_at
  FROM jf_sec.jf_business_audit_event;

CREATE OR REPLACE VIEW jf_verify_v.JFV_ACCESS_AUDIT AS
SELECT access_audit_id,
       actor_principal_id,
       actor_username,
       resource_type,
       resource_ref,
       action_code,
       outcome_code,
       rule_id,
       internal_code,
       created_at
  FROM jf_sec.jf_access_audit_event;

CREATE OR REPLACE VIEW jf_verify_v.JFV_ROLE_CHANGE AS
SELECT role_event_id,
       principal_id,
       role_code,
       action_code,
       actor_principal_id,
       created_at
  FROM jf_sec.jf_role_change_event;

CREATE OR REPLACE VIEW jf_verify_v.JFV_ACCESS_REQUEST AS
SELECT request_id,
       principal_id,
       role_code,
       target_scope,
       status,
       requested_by,
       decided_by,
       decided_at,
       created_at
  FROM jf_sec.jf_access_request;

CREATE OR REPLACE VIEW jf_verify_v.JFV_MEMBERSHIP_COUNT AS
SELECT role_code,region_code,org_unit_code,location_code,active_flag,COUNT(*) AS membership_count
  FROM jf_sec.jf_membership GROUP BY role_code,region_code,org_unit_code,location_code,active_flag;

CREATE OR REPLACE VIEW jf_verify_v.JFV_OUTBOX_EVENT AS
SELECT event_id,
       event_type,
       schema_version,
       correlation_id,
       entity_id,
       entity_version,
       producer_context,
       recipient_context,
       authenticated_actor_id,
       created_at,
       idempotency_key,
       payload_hash,
       release_class
  FROM jf_data.jf_outbox_event;

CREATE OR REPLACE VIEW jf_verify_v.JFV_INBOX_RECEIPT AS
SELECT receipt_event_id,
       event_id,
       recipient_context,
       status,
       processed_at
  FROM jf_data.jf_inbox_receipt;

CREATE OR REPLACE VIEW jf_verify_v.JFV_REQUEST_IDEMPOTENCY AS
SELECT idem_id,
       principal_id,
       operation_code,
       target_ref,
       idempotency_key,
       result_code,
       result_ref,
       created_at
  FROM jf_data.jf_request_idempotency;

CREATE OR REPLACE VIEW jf_verify_v.JFV_REGISTRY_RECEIPT AS
SELECT receipt_id,
       release_id,
       location_id,
       received_version,
       payload_checksum,
       status,
       created_at,
       row_version,
       case_correlation_id,
       sensitivity_tier
  FROM jf_data.jf_registry_receipt;

CREATE OR REPLACE VIEW jf_verify_v.JFV_CHARGING_RELEASE AS
SELECT release_id,
       case_id,
       release_version,
       predecessor_release_id,
       assessment_version_id,
       supervisory_review_id,
       snapshot_hash,
       instrument_ref,
       instrument_confirmed_at,
       status,
       created_at,
       row_version
  FROM jf_data.jf_charging_release;

CREATE OR REPLACE VIEW jf_verify_v.JFV_CROWN_INTAKE AS
SELECT intake_id,
       case_id,
       report_version_id,
       region_id,
       status,
       duplicate_flag,
       decided_at,
       row_version,
       agency_ref
  FROM jf_data.jf_crown_intake;

CREATE OR REPLACE VIEW jf_verify_v.JFV_ALLEGATION_STATUS AS
SELECT allegation_id,
       case_id,
       allegation_code,
       latest_decision_status
  FROM jf_data.jf_allegation;

CREATE OR REPLACE VIEW jf_verify_v.JFV_ALLEGATION_DECISION AS
SELECT decision_id,
       allegation_id,
       assessment_version_id,
       decision_status,
       reason_code,
       review_required_flag,
       decided_at
  FROM jf_data.jf_allegation_decision;

CREATE OR REPLACE VIEW jf_verify_v.JFV_ASSESSMENT_STATUS AS
SELECT assessment_version_id,
       case_id,
       version_no,
       status,
       created_at
  FROM jf_data.jf_assessment_version;

CREATE OR REPLACE VIEW jf_verify_v.JFV_SUPERVISORY_REVIEW AS
SELECT supervisory_review_id,
       assessment_version_id,
       review_outcome,
       reviewed_at
  FROM jf_data.jf_supervisory_review;

CREATE OR REPLACE VIEW jf_verify_v.JFV_HEARING AS
SELECT hearing_id,
       court_file_id,
       location_id,
       predecessor_hearing_id,
       hearing_type,
       duration_minutes,
       status,
       created_at,
       row_version
  FROM jf_data.jf_hearing;

CREATE OR REPLACE VIEW jf_verify_v.JFV_HEARING_BOOKING AS
SELECT booking_id,
       hearing_id,
       location_id,
       start_utc,
       end_utc,
       display_tz,
       booking_status,
       created_at,
       row_version
  FROM jf_data.jf_hearing_booking;

CREATE OR REPLACE VIEW jf_verify_v.JFV_HEARING_OUTCOME AS
SELECT outcome_id,
       hearing_id,
       outcome_code,
       source_ref,
       recorded_at
  FROM jf_data.jf_hearing_outcome;

CREATE OR REPLACE VIEW jf_verify_v.JFV_CASE_TASK AS
SELECT task_id,
       correlation_id,
       owner_context,
       task_type,
       status,
       due_at,
       created_at,
       row_version
  FROM jf_data.jf_case_task;

CREATE OR REPLACE VIEW jf_verify_v.JFV_REPORT_JOB AS
SELECT job_id,
       report_code,
       status,
       expires_at,
       created_at,
       completed_at
  FROM jf_data.jf_report_job;

CREATE OR REPLACE VIEW jf_verify_v.JFV_COURT_LOCATION AS
SELECT location_id,
       region_id,
       location_code,
       active_flag
  FROM jf_data.jf_court_location;

GRANT SELECT ON jf_verify_v.JFV_WORKFLOW_EVENT TO jf_verify;
GRANT SELECT ON jf_verify_v.JFV_BUSINESS_AUDIT TO jf_verify;
GRANT SELECT ON jf_verify_v.JFV_ACCESS_AUDIT TO jf_verify;
GRANT SELECT ON jf_verify_v.JFV_ROLE_CHANGE TO jf_verify;
GRANT SELECT ON jf_verify_v.JFV_ACCESS_REQUEST TO jf_verify;
GRANT SELECT ON jf_verify_v.JFV_MEMBERSHIP_COUNT TO jf_verify;
GRANT SELECT ON jf_verify_v.JFV_OUTBOX_EVENT TO jf_verify;
GRANT SELECT ON jf_verify_v.JFV_INBOX_RECEIPT TO jf_verify;
GRANT SELECT ON jf_verify_v.JFV_REQUEST_IDEMPOTENCY TO jf_verify;
GRANT SELECT ON jf_verify_v.JFV_REGISTRY_RECEIPT TO jf_verify;
GRANT SELECT ON jf_verify_v.JFV_CHARGING_RELEASE TO jf_verify;
GRANT SELECT ON jf_verify_v.JFV_CROWN_INTAKE TO jf_verify;
GRANT SELECT ON jf_verify_v.JFV_ALLEGATION_STATUS TO jf_verify;
GRANT SELECT ON jf_verify_v.JFV_ALLEGATION_DECISION TO jf_verify;
GRANT SELECT ON jf_verify_v.JFV_ASSESSMENT_STATUS TO jf_verify;
GRANT SELECT ON jf_verify_v.JFV_SUPERVISORY_REVIEW TO jf_verify;
GRANT SELECT ON jf_verify_v.JFV_HEARING TO jf_verify;
GRANT SELECT ON jf_verify_v.JFV_HEARING_BOOKING TO jf_verify;
GRANT SELECT ON jf_verify_v.JFV_HEARING_OUTCOME TO jf_verify;
GRANT SELECT ON jf_verify_v.JFV_CASE_TASK TO jf_verify;
GRANT SELECT ON jf_verify_v.JFV_REPORT_JOB TO jf_verify;
GRANT SELECT ON jf_verify_v.JFV_COURT_LOCATION TO jf_verify;
