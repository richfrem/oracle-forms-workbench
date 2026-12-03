-- CSC example app: least-privilege grants. Run as an administrator.
-- Users read through views and the append-only tables (all filtered by VPD) and change data only through
-- CSC_API: no INSERT, UPDATE or DELETE on any table (CSC-BR-020, CSC-BR-023).
GRANT SELECT ON csc_owner.csc_case_v TO csc_user_r;
GRANT SELECT ON csc_owner.csc_officer_v TO csc_user_r;
GRANT SELECT ON csc_owner.csc_active_category_v TO csc_user_r;
GRANT SELECT ON csc_owner.csc_case TO csc_user_r;
GRANT SELECT ON csc_owner.csc_note TO csc_user_r;
GRANT SELECT ON csc_owner.csc_case_event TO csc_user_r;
GRANT SELECT ON csc_owner.csc_category TO csc_user_r;
GRANT SELECT ON csc_owner.csc_office TO csc_user_r;
GRANT EXECUTE ON csc_owner.csc_access TO csc_user_r;
GRANT EXECUTE ON csc_owner.csc_api TO csc_user_r;

-- The compile account gets direct grants (no roles), so Forms PL/SQL resolves; it is not mapped, so it sees no rows.
GRANT SELECT ON csc_owner.csc_case_v TO csc_build;
GRANT SELECT ON csc_owner.csc_officer_v TO csc_build;
GRANT SELECT ON csc_owner.csc_active_category_v TO csc_build;
GRANT SELECT ON csc_owner.csc_case TO csc_build;
GRANT SELECT ON csc_owner.csc_note TO csc_build;
GRANT SELECT ON csc_owner.csc_case_event TO csc_build;
GRANT SELECT ON csc_owner.csc_category TO csc_build;
GRANT SELECT ON csc_owner.csc_office TO csc_build;
GRANT EXECUTE ON csc_owner.csc_access TO csc_build;
GRANT EXECUTE ON csc_owner.csc_api TO csc_build;
