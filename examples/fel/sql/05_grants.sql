-- FEL example app: least-privilege grants. Run as an administrator.
-- Users read through views and tables (filtered by VPD) and change data only through FEL_API.
GRANT SELECT ON fel_owner.fel_request_summary_v TO fel_read_r;
GRANT SELECT ON fel_owner.fel_active_equipment_v TO fel_read_r;
GRANT SELECT ON fel_owner.fel_request TO fel_read_r;
GRANT SELECT ON fel_owner.fel_request_line TO fel_read_r;
GRANT SELECT ON fel_owner.fel_office TO fel_read_r;
GRANT EXECUTE ON fel_owner.fel_access TO fel_read_r;
GRANT EXECUTE ON fel_owner.fel_loan_days TO fel_read_r;
GRANT EXECUTE ON fel_owner.fel_api TO fel_clerk_r;
GRANT EXECUTE ON fel_owner.fel_api TO fel_supervisor_r;

-- The compile account gets direct grants (no roles), so Forms PL/SQL resolves; it is not mapped, so it sees no rows.
GRANT SELECT ON fel_owner.fel_request_summary_v TO fel_build;
GRANT SELECT ON fel_owner.fel_active_equipment_v TO fel_build;
GRANT SELECT ON fel_owner.fel_request TO fel_build;
GRANT SELECT ON fel_owner.fel_request_line TO fel_build;
GRANT SELECT ON fel_owner.fel_office TO fel_build;
GRANT EXECUTE ON fel_owner.fel_access TO fel_build;
GRANT EXECUTE ON fel_owner.fel_loan_days TO fel_build;
GRANT EXECUTE ON fel_owner.fel_api TO fel_build;
