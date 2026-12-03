-- CSC example app: row-level security (Virtual Private Database), CSC-BR-001. Run as an administrator,
-- after seeding. Cases, notes and history are limited to the caller's office, including inside CSC_API.
BEGIN
  FOR t IN (SELECT 'CSC_CASE' AS tab FROM dual UNION ALL SELECT 'CSC_NOTE' FROM dual
            UNION ALL SELECT 'CSC_CASE_EVENT' FROM dual) LOOP
    DBMS_RLS.ADD_POLICY(object_schema => 'CSC_OWNER', object_name => t.tab, policy_name => t.tab || '_VPD',
                        function_schema => 'CSC_OWNER', policy_function => 'CSC_SEC.OFFICE_PREDICATE',
                        statement_types => 'SELECT,INSERT,UPDATE,DELETE', update_check => TRUE);
  END LOOP;
END;
/
