-- JusticeFlow Wave 4 Domain Engine: strict least-privilege EXECUTE grants on JF_API packages.
-- Run as DB_USER (admin) AFTER 08_api_court_and_ops.sql.
-- Strict invariants:
--   JF-SEC-001: ZERO base-table SELECT/DML grants to runtime roles or users.
--   JF-SEC-007: JFR_ACCESS_ADMIN gets ONLY JF_SESSION_API and JF_ACCESS_ADMIN_API.
--   JF-SEC-010: ZERO grants on JF_HANDOFF_INTERNAL (ACCESSIBLE BY whitelist only).
--   JF-SEC-011: JFR_REPORT_WORKER gets ONLY JF_TYPES, report row types, and JF_REPORT_API.
--   Pure ASCII only. No inline comments after semicolons.

-- Shared SQL types for pipelined reporting
GRANT EXECUTE ON jf_api.jf_rpt_row_obj TO jfr_report_worker, jf_build;
GRANT EXECUTE ON jf_api.jf_rpt_row_tab TO jfr_report_worker, jf_build;

-- JFR_POLICE & JFR_POLICE_SUP
GRANT EXECUTE ON jf_api.jf_types        TO jfr_police, jfr_police_sup;
GRANT EXECUTE ON jf_api.jf_session_api  TO jfr_police, jfr_police_sup;
GRANT EXECUTE ON jf_api.jf_queue_api    TO jfr_police, jfr_police_sup;
GRANT EXECUTE ON jf_api.jf_police_api   TO jfr_police, jfr_police_sup;
GRANT EXECUTE ON jf_api.jf_document_api TO jfr_police, jfr_police_sup;
GRANT EXECUTE ON jf_api.jf_task_api     TO jfr_police, jfr_police_sup;
GRANT EXECUTE ON jf_api.jf_report_api   TO jfr_police, jfr_police_sup;

-- JFR_INTAKE
GRANT EXECUTE ON jf_api.jf_types        TO jfr_intake;
GRANT EXECUTE ON jf_api.jf_session_api  TO jfr_intake;
GRANT EXECUTE ON jf_api.jf_queue_api    TO jfr_intake;
GRANT EXECUTE ON jf_api.jf_crown_api    TO jfr_intake;
GRANT EXECUTE ON jf_api.jf_report_api   TO jfr_intake;

-- JFR_COUNSEL
GRANT EXECUTE ON jf_api.jf_types        TO jfr_counsel;
GRANT EXECUTE ON jf_api.jf_session_api  TO jfr_counsel;
GRANT EXECUTE ON jf_api.jf_queue_api    TO jfr_counsel;
GRANT EXECUTE ON jf_api.jf_crown_api    TO jfr_counsel;
GRANT EXECUTE ON jf_api.jf_document_api TO jfr_counsel;
GRANT EXECUTE ON jf_api.jf_task_api     TO jfr_counsel;
GRANT EXECUTE ON jf_api.jf_report_api   TO jfr_counsel;

-- JFR_CROWN_SUP
GRANT EXECUTE ON jf_api.jf_types        TO jfr_crown_sup;
GRANT EXECUTE ON jf_api.jf_session_api  TO jfr_crown_sup;
GRANT EXECUTE ON jf_api.jf_queue_api    TO jfr_crown_sup;
GRANT EXECUTE ON jf_api.jf_crown_api    TO jfr_crown_sup;
GRANT EXECUTE ON jf_api.jf_review_api   TO jfr_crown_sup;
GRANT EXECUTE ON jf_api.jf_document_api TO jfr_crown_sup;
GRANT EXECUTE ON jf_api.jf_task_api     TO jfr_crown_sup;
GRANT EXECUTE ON jf_api.jf_report_api   TO jfr_crown_sup;

-- JFR_REGISTRY
GRANT EXECUTE ON jf_api.jf_types        TO jfr_registry;
GRANT EXECUTE ON jf_api.jf_session_api  TO jfr_registry;
GRANT EXECUTE ON jf_api.jf_queue_api    TO jfr_registry;
GRANT EXECUTE ON jf_api.jf_registry_api TO jfr_registry;
GRANT EXECUTE ON jf_api.jf_document_api TO jfr_registry;
GRANT EXECUTE ON jf_api.jf_report_api   TO jfr_registry;

-- JFR_SCHED
GRANT EXECUTE ON jf_api.jf_types        TO jfr_sched;
GRANT EXECUTE ON jf_api.jf_session_api  TO jfr_sched;
GRANT EXECUTE ON jf_api.jf_queue_api    TO jfr_sched;
GRANT EXECUTE ON jf_api.jf_schedule_api TO jfr_sched;
GRANT EXECUTE ON jf_api.jf_report_api   TO jfr_sched;

-- JFR_COURT_CLERK
GRANT EXECUTE ON jf_api.jf_types        TO jfr_court_clerk;
GRANT EXECUTE ON jf_api.jf_session_api  TO jfr_court_clerk;
GRANT EXECUTE ON jf_api.jf_queue_api    TO jfr_court_clerk;
GRANT EXECUTE ON jf_api.jf_hearing_api  TO jfr_court_clerk;
GRANT EXECUTE ON jf_api.jf_report_api   TO jfr_court_clerk;

-- JFR_RECORDS & JFR_RECORDS_APPROVER (action-level SoD enforced inside JF_RECORDS_API)
GRANT EXECUTE ON jf_api.jf_types        TO jfr_records, jfr_records_approver;
GRANT EXECUTE ON jf_api.jf_session_api  TO jfr_records, jfr_records_approver;
GRANT EXECUTE ON jf_api.jf_queue_api    TO jfr_records, jfr_records_approver;
GRANT EXECUTE ON jf_api.jf_records_api  TO jfr_records, jfr_records_approver;
GRANT EXECUTE ON jf_api.jf_report_api   TO jfr_records, jfr_records_approver;

-- JFR_AUDIT
GRANT EXECUTE ON jf_api.jf_types           TO jfr_audit;
GRANT EXECUTE ON jf_api.jf_session_api     TO jfr_audit;
GRANT EXECUTE ON jf_api.jf_audit_query_api TO jfr_audit;
GRANT EXECUTE ON jf_api.jf_report_api      TO jfr_audit;

-- JFR_ACCESS_ADMIN (JF-SEC-007: ONLY session & access admin APIs; zero case/doc/report APIs)
GRANT EXECUTE ON jf_api.jf_session_api      TO jfr_access_admin;
GRANT EXECUTE ON jf_api.jf_access_admin_api TO jfr_access_admin;

-- JFR_REPORT_WORKER (JF-SEC-011: ONLY report types and JF_REPORT_API)
GRANT EXECUTE ON jf_api.jf_types      TO jfr_report_worker;
GRANT EXECUTE ON jf_api.jf_report_api TO jfr_report_worker;

-- JF_BUILD (Forms 14c compile-only account; zero base-table grants; zero JF_HANDOFF_INTERNAL)
GRANT EXECUTE ON jf_api.jf_types            TO jf_build;
GRANT EXECUTE ON jf_api.jf_session_api      TO jf_build;
GRANT EXECUTE ON jf_api.jf_queue_api        TO jf_build;
GRANT EXECUTE ON jf_api.jf_police_api       TO jf_build;
GRANT EXECUTE ON jf_api.jf_crown_api        TO jf_build;
GRANT EXECUTE ON jf_api.jf_review_api       TO jf_build;
GRANT EXECUTE ON jf_api.jf_registry_api     TO jf_build;
GRANT EXECUTE ON jf_api.jf_schedule_api     TO jf_build;
GRANT EXECUTE ON jf_api.jf_hearing_api      TO jf_build;
GRANT EXECUTE ON jf_api.jf_document_api     TO jf_build;
GRANT EXECUTE ON jf_api.jf_task_api         TO jf_build;
GRANT EXECUTE ON jf_api.jf_records_api      TO jf_build;
GRANT EXECUTE ON jf_api.jf_access_admin_api TO jf_build;
GRANT EXECUTE ON jf_api.jf_audit_query_api  TO jf_build;
GRANT EXECUTE ON jf_api.jf_report_api       TO jf_build;
