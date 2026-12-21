-- JusticeFlow Wave 2 spike: runtime role and compile-only account grants.
-- Run as DB_USER (admin).
-- JF-SEC-001: zero base-table DML/SELECT grants to any runtime role/user; zero PUBLIC grants.

-- JFR_COUNSEL: case API and report creation/meta API only.
GRANT EXECUTE ON jf_api.jf_types      TO jfr_counsel;
GRANT EXECUTE ON jf_api.jf_spike_api  TO jfr_counsel;
GRANT EXECUTE ON jf_api.jf_report_api TO jfr_counsel;

-- JFR_CROWN_SUP: supervisor admin API plus case/report API (case API still enforces JF-SEC-003).
GRANT EXECUTE ON jf_api.jf_types         TO jfr_crown_sup;
GRANT EXECUTE ON jf_api.jf_sec_admin_api TO jfr_crown_sup;
GRANT EXECUTE ON jf_api.jf_spike_api     TO jfr_crown_sup;
GRANT EXECUTE ON jf_api.jf_report_api    TO jfr_crown_sup;

-- JFR_REPORT_WORKER: report API and SQL types ONLY (zero JF_SPIKE_API, zero base tables).
GRANT EXECUTE ON jf_api.jf_types       TO jfr_report_worker;
GRANT EXECUTE ON jf_api.jf_rpt_row_obj TO jfr_report_worker;
GRANT EXECUTE ON jf_api.jf_rpt_row_tab TO jfr_report_worker;
GRANT EXECUTE ON jf_api.jf_report_api  TO jfr_report_worker;

-- JF_BUILD: compile-only account (zero table grants, zero report/admin API grants).
GRANT EXECUTE ON jf_api.jf_types     TO jf_build;
GRANT EXECUTE ON jf_api.jf_spike_api TO jf_build;
