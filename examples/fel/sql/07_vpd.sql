-- FEL example app: row-level security (Virtual Private Database). Run as an administrator, after seeding.
-- Every SELECT, INSERT, UPDATE and DELETE on the two tables is limited to the caller's office,
-- including statements inside the definer's-rights API and the views.
BEGIN
  DBMS_RLS.ADD_POLICY(object_schema => 'FEL_OWNER', object_name => 'FEL_REQUEST', policy_name => 'FEL_REQUEST_VPD',
                      function_schema => 'FEL_OWNER', policy_function => 'FEL_SEC.REQUEST_PREDICATE',
                      statement_types => 'SELECT,INSERT,UPDATE,DELETE', update_check => TRUE);
  DBMS_RLS.ADD_POLICY(object_schema => 'FEL_OWNER', object_name => 'FEL_REQUEST_LINE', policy_name => 'FEL_LINE_VPD',
                      function_schema => 'FEL_OWNER', policy_function => 'FEL_SEC.LINE_PREDICATE',
                      statement_types => 'SELECT,INSERT,UPDATE,DELETE', update_check => TRUE);
END;
/
