# Users, roles and grants

Run account administration as `SYSTEM` (or another account with `CREATE USER`) in the pluggable database (`FREEPDB1`), never in the container root. Passwords come from `.env` or a prompt; never write one into a committed file.

## Contents

- [Users (schemas)](#users-schemas)
- [System and object privileges](#system-and-object-privileges)
- [Roles and when they do not count](#roles-and-when-they-do-not-count)
- [Error codes for missing privileges](#error-codes-for-missing-privileges)
- [Least privilege for a Forms application](#least-privilege-for-a-forms-application)
- [Inspect](#inspect)

## Users (schemas)

A user owns a schema: the objects it creates. An application usually has an **owner schema** (holds the tables and packages; nobody logs in as it day to day) and **user accounts** that reach the owner's objects through grants and synonyms.

```sql
CREATE USER app_owner IDENTIFIED BY "<password>" DEFAULT TABLESPACE forms_data QUOTA UNLIMITED ON forms_data;
CREATE USER app_user  IDENTIFIED BY "<password>";
-- or UNLOCK
ALTER USER app_user ACCOUNT LOCK;
-- also regenerates 11G/12C password verifiers
ALTER USER app_user IDENTIFIED BY "<new>";
ALTER USER app_user PASSWORD EXPIRE;
-- drops its objects too
DROP USER app_user CASCADE;
```

**23ai** `CREATE USER IF NOT EXISTS` and schema-only accounts `CREATE USER app_owner NO AUTHENTICATION` (cannot log in at all).

## System and object privileges

```sql
GRANT CREATE SESSION, CREATE TABLE, CREATE VIEW, CREATE PROCEDURE, CREATE SEQUENCE, CREATE TRIGGER, CREATE SYNONYM TO app_owner;
GRANT CREATE SESSION TO app_user;
GRANT SELECT, INSERT, UPDATE, DELETE ON app_owner.emp TO app_user;
GRANT EXECUTE ON app_owner.emp_api TO app_user;
-- app_user may grant it on (needed to build views for others)
GRANT SELECT ON app_owner.dept TO app_user WITH GRANT OPTION;
REVOKE DELETE ON app_owner.emp FROM app_user;
```

**23ai** schema privileges: `GRANT SELECT ANY TABLE ON SCHEMA app_owner TO app_role;` covers present and future tables of one schema.

Avoid `ANY` system privileges (`SELECT ANY TABLE`) and `DBA` for application accounts: they hide missing grants in development that then fail in test and production.

## Roles and when they do not count

```sql
CREATE ROLE app_read;
GRANT SELECT ON app_owner.emp TO app_read;
GRANT app_read TO app_user;
-- enable a non-default role in this session
SET ROLE app_read;
ALTER USER app_user DEFAULT ROLE ALL EXCEPT app_admin;
```

| Context | Privileges through roles count? |
|---|---|
| SQL typed in SQL*Plus or run by a Forms block, a Forms trigger or `.pll` code | **Yes** (enabled roles) |
| Compiling and running **definer's-rights** stored procedures, functions, packages, triggers, and creating views | **No**: needs a direct grant to the owner |
| Invoker's-rights (`AUTHID CURRENT_USER`) code | Yes, the caller's enabled roles |

That table explains most "works in SQL*Plus, fails in my package" and "compiles in Forms, `PLS-00201` in the database" reports. `inspect_db_objects.py access <OBJECT> --owner <OWNER>` prints which path exists and a verdict.

Forms can enable password-protected roles at runtime (`FORMS_DDL('SET ROLE app_admin IDENTIFIED BY ...')` or `ON-LOGON` logic); the role then counts for that form's SQL only.

## Error codes for missing privileges

Before 23ai a DML statement without the object privilege fails with `ORA-01031: insufficient privileges`. **23ai names the missing privilege:** `ORA-41900: missing UPDATE privilege on "OWNER"."TABLE"`. Tests and error handlers should accept both. A missing `EXECUTE` on a package is `PLS-00201` (the name is not visible at all).

## Least privilege for a Forms application

1. Owner schema holds tables, views, sequences, packages.
2. One role per job (`app_read`, `app_edit`), granted object privileges by the owner.
3. User accounts get `CREATE SESSION` and the roles, plus synonyms (private or public) so forms can say `emp` instead of `app_owner.emp` ([synonyms-and-name-resolution.md](synonyms-and-name-resolution.md)).
4. Compile forms as an account with the same visibility as real users, or `PL/SQL ERROR 201` appears only in production.

## Inspect

`inspect_db_objects.py privs` (as the account itself): system privileges in effect, roles granted and enabled, object grants received, quotas. As a DBA: `DBA_USERS`, `DBA_SYS_PRIVS`, `DBA_ROLE_PRIVS`, `DBA_TAB_PRIVS` ([data-dictionary.md](data-dictionary.md)).

**Testbed note:** the local `FORMS_USER` was found (2026-12-02) to hold the `DBA` role and a quota on `USERS`, more than `seed_test_schema.sql` grants. Anything compiles locally; test grant problems with a separate, minimal account (the skill's `selftest_objects.py` does).
