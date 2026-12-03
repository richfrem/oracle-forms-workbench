-- Template: owner schema, roles, a user account, grants and synonyms. Run as an administrator
-- (SYSTEM in the PDB). The password is never stored here: run with
--   run_sql_file.py --as system --secret user_pwd schema_owner_and_roles.sql   (prompts, hidden, redacted)
-- Unattended (value in the git-ignored .env): --secret-from-env user_pwd=APP_USER_PASSWORD
-- 23ai's ora12c_verify_function requires a special character in the password (use _ ).
-- Replace <OWNER>, <APP>, <USER>, <TABLESPACE>. 23ai: NO AUTHENTICATION makes a schema-only owner.
CREATE USER <OWNER> NO AUTHENTICATION DEFAULT TABLESPACE <TABLESPACE> QUOTA UNLIMITED ON <TABLESPACE>;
-- 19c: CREATE USER <OWNER> IDENTIFIED BY "..." ... then ALTER USER <OWNER> ACCOUNT LOCK;
GRANT CREATE TABLE, CREATE VIEW, CREATE SEQUENCE, CREATE PROCEDURE, CREATE TRIGGER, CREATE SYNONYM TO <OWNER>;

CREATE ROLE <APP>_read;
CREATE ROLE <APP>_edit;
-- edit includes read
GRANT <APP>_read TO <APP>_edit;

CREATE USER <USER> IDENTIFIED BY "&user_pwd";
GRANT CREATE SESSION TO <USER>;
GRANT <APP>_read TO <USER>;
ALTER USER <USER> DEFAULT ROLE ALL;

-- After the owner's objects exist (run as an administrator or the owner via proxy):
-- GRANT SELECT ON <OWNER>.<TABLE> TO <APP>_read;
-- GRANT INSERT, UPDATE, DELETE ON <OWNER>.<TABLE> TO <APP>_edit;
-- GRANT EXECUTE ON <OWNER>.<PACKAGE> TO <APP>_edit;
-- 23ai, whole schema at once: GRANT SELECT ANY TABLE ON SCHEMA <OWNER> TO <APP>_read;
-- Synonyms so forms can use unqualified names:
-- CREATE SYNONYM <USER>.<TABLE> FOR <OWNER>.<TABLE>;   (needs CREATE ANY SYNONYM) or a PUBLIC synonym
UNDEFINE user_pwd
