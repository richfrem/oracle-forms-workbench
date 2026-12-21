-- JusticeFlow Wave 3 Foundation: attach DBMS_RLS VPD policies on all 6 scoped JF_DATA tables.
-- Run as DB_USER (admin) AFTER 05_smoke_seed.sql.
-- JF-SEC-003, JF-SEC-005, JF-SEC-010: defense-in-depth row-level security; zero EXEMPT ACCESS POLICY grants.

BEGIN
  DBMS_RLS.ADD_POLICY(
    object_schema   => 'JF_DATA',
    object_name     => 'JF_POLICE_INVESTIGATION',
    policy_name     => 'JF_VPD_POL_INV',
    function_schema => 'JF_SEC',
    policy_function => 'JF_VPD.POLICE_INV_PREDICATE',
    statement_types => 'SELECT,INSERT,UPDATE,DELETE',
    update_check    => TRUE
  );

  DBMS_RLS.ADD_POLICY(
    object_schema   => 'JF_DATA',
    object_name     => 'JF_POLICE_REPORT',
    policy_name     => 'JF_VPD_POL_RPT',
    function_schema => 'JF_SEC',
    policy_function => 'JF_VPD.POLICE_RPT_PREDICATE',
    statement_types => 'SELECT,INSERT,UPDATE,DELETE',
    update_check    => TRUE
  );

  DBMS_RLS.ADD_POLICY(
    object_schema   => 'JF_DATA',
    object_name     => 'JF_PROSECUTION_CASE',
    policy_name     => 'JF_VPD_PROS_CASE',
    function_schema => 'JF_SEC',
    policy_function => 'JF_VPD.PROSECUTION_CASE_PREDICATE',
    statement_types => 'SELECT,INSERT,UPDATE,DELETE',
    update_check    => TRUE
  );

  DBMS_RLS.ADD_POLICY(
    object_schema   => 'JF_DATA',
    object_name     => 'JF_COURT_FILE',
    policy_name     => 'JF_VPD_COURT_FILE',
    function_schema => 'JF_SEC',
    policy_function => 'JF_VPD.COURT_FILE_PREDICATE',
    statement_types => 'SELECT,INSERT,UPDATE,DELETE',
    update_check    => TRUE
  );

  DBMS_RLS.ADD_POLICY(
    object_schema   => 'JF_DATA',
    object_name     => 'JF_DOCUMENT',
    policy_name     => 'JF_VPD_DOCUMENT',
    function_schema => 'JF_SEC',
    policy_function => 'JF_VPD.DOCUMENT_PREDICATE',
    statement_types => 'SELECT,INSERT,UPDATE,DELETE',
    update_check    => TRUE
  );

  DBMS_RLS.ADD_POLICY(
    object_schema   => 'JF_DATA',
    object_name     => 'JF_PARTY_CONTACTS_RESTRICTED',
    policy_name     => 'JF_VPD_PARTY_CONTACT',
    function_schema => 'JF_SEC',
    policy_function => 'JF_VPD.PARTY_CONTACT_PREDICATE',
    statement_types => 'SELECT,INSERT,UPDATE,DELETE',
    update_check    => TRUE
  );
END;
/
