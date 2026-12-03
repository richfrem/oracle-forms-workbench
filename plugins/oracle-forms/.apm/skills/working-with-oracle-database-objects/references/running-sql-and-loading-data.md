# Keeping SQL in the repository, running it, and loading data

## Contents

- [Where SQL files live](#where-sql-files-live)
- [Layout for an application schema](#layout-for-an-application-schema)
- [Running files](#running-files)
- [Executing procedures](#executing-procedures)
- [Loading data from files](#loading-data-from-files)
- [Creating schemas and users](#creating-schemas-and-users)

## Where SQL files live

| Files | Folder |
|---|---|
| The workbench's own sample schema and demo data | `oracle-reference-stack/sql/` (`seed_test_schema.sql`, `ofw_demo_*.sql`) |
| Synthetic fixtures for tests of this repository | next to the test that uses them |
| SQL belonging to another project | **That project's repository** or a folder outside this one. Never copy it here (`.agent/rules/cross-project-isolation.md`); `run_sql_file.py` runs files from any path |

Logs go to `<OFW_WORK_DIR>/logs/sql/` (outside the repository).

## Layout for an application schema

One object per file, folders in dependency order, and an install script that includes them:

```text
sql/<app>/
  00_admin/   01_users_roles.sql            (run as an administrator)
  10_tables/  dept.sql  emp.sql             (parents before children)
  20_indexes/ emp_indexes.sql
  30_views/   emp_dept_v.sql
  40_code/    emp_api.pks  emp_api.pkb  raise_salary.prc
  50_triggers/ emp_biu.trg
  60_grants/  grants.sql  synonyms.sql
  70_data/    dept_load.sql
  install.sql (@@10_tables/dept.sql, @@10_tables/emp.sql, ...)
```

Start each file from a template in `assets/templates/`. Make files rerunnable (`CREATE OR REPLACE`, the guard block in `table.sql`, `MERGE` for data) so a failed install can be fixed and run again. Load order: tables, indexes, views, package specs, bodies and standalone code, triggers, grants and synonyms, data.

## Running files

```bash
S=plugins/oracle-forms/.apm/skills/working-with-oracle-database-objects/scripts
python3 $S/run_sql_file.py --dry-run sql/<app>/install.sql          # see the expanded script (includes inlined)
python3 $S/run_sql_file.py sql/<app>/install.sql                    # as DB_USER on local FREEPDB1
python3 $S/run_sql_file.py --as system --secret user_pwd sql/<app>/00_admin/01_users_roles.sql
python3 $S/run_sql_file.py --alias DEVDB --user APP_OWNER sql/<app>/install.sql   # another database (prompts)
python3 $S/run_sql_file.py --secret-from-env test_pwd=APP_TEST_PASSWORD sql/<app>/01_accounts.sql   # unattended: value from .env
python3 $S/inspect_db_objects.py --user APP_CLERK --password-env APP_TEST_PASSWORD access APP_API --owner APP_OWNER
python3 $S/inspect_db_objects.py invalid                             # then check nothing is left invalid
```

`--secret` prompts (hidden), so it needs a terminal; agents and scripts use `--secret-from-env NAME=VAR` (and `--password-env VAR` with `--user` for logins), with the values in the git-ignored `.env`. Both are redacted from output and logs.

The script expands `@`, `@@` and `START` includes on the host (the files never need to be inside a container), stops at the first error and rolls back (`--continue-on-error` to carry on), and prints `== OK` or `== FAILED` with the log path. DDL commits implicitly, so "rolled back" covers only the DML of the failing run. By hand, the equivalent is `podman exec -i oracle23ai-lite sqlplus -s -L /nolog < file.sql` with a `CONNECT` first line typed from a prompt; includes then need the files copied into the container.

## SQL*Plus file rules

- **No comment after a `;` on the same line.** `CREATE INDEX i ON t (a);   -- note` does not end the statement: SQL*Plus keeps reading, sends two statements as one, and 23ai answers `ORA-03405: End of query reached; no additional text should follow` (older releases give `ORA-00933`/`ORA-00911`). Put comments on their own line. Found by `selftest_objects.py` on 2026-12-02.
- End every PL/SQL unit (`CREATE ... PROCEDURE/FUNCTION/PACKAGE/TRIGGER`, anonymous blocks) with `/` alone on a line.
- `&` starts a substitution variable: use `SET DEFINE OFF` (or `--no-define`) for data containing `&`.
- A blank line inside a SQL statement ends it in SQL*Plus unless `SET SQLBLANKLINES ON`.

## Executing procedures

```sql
EXEC raise_salary(p_emp_id => 1000, p_pct => 5, p_new => :n)      -- SQL*Plus (VARIABLE n NUMBER first)
BEGIN emp_api.set_status(p_id => 10, p_status => 'I'); COMMIT; END;
/
-- functions in SQL
SELECT dept_headcount(10) FROM dual;
```

Put calls in a `.sql` file and run it with `run_sql_file.py`. `SET SERVEROUTPUT ON` is already set, so `DBMS_OUTPUT` lines print. From Forms: call the procedure in a trigger or program unit; the form commits.

## Loading data from files

The testbed has **no working SQL*Loader, Data Pump or `imp`** (0-byte placeholders in the Forms home, absent from the lite database image; see the `connecting-to-oracle-databases` skill's utilities page). Use:

| Source | Path |
|---|---|
| CSV | `csv_to_inserts.py data.csv --table EMP` (or `OWNER.EMP` when an administrator loads another schema) `[--merge --key EMP_ID] [--date HIRE_DATE=YYYY-MM-DD] [--number SALARY] --out load.sql`, then `run_sql_file.py --no-define load.sql` |
| Hand-written seed rows | `INSERT`/`MERGE` statements from `assets/templates/data_load.sql` |
| Data already in another table or schema | `INSERT INTO t SELECT ...` or `MERGE` |
| Very large files | A full database image (with `sqlldr` and Data Pump) or Oracle Instant Client Tools on the host. **Not set up here** |

`--merge` makes the load rerunnable (update existing keys, insert new ones). `--no-define` stops SQL*Plus treating `&` in data as a variable. Check with `SELECT COUNT(*)` and constraint errors (`ORA-00001` duplicate key, `ORA-02291` missing parent: load parents first).

## Creating schemas and users

A schema is a user. An administrator can build a `NO AUTHENTICATION` owner's objects with `ALTER SESSION SET CURRENT_SCHEMA = <owner>` at the top of each file: unqualified names then land in the owner's schema and the objects belong to it. For an example app, put an uninstall script first (drop users `CASCADE`, roles, profile, audit policies; skip what is missing) so the install reruns cleanly: `examples/fel/install.sh`. An open session of the app's users (an FSAL window still signed in) blocks `DROP USER` (ORA-01940): the uninstall first runs `ALTER SYSTEM KILL SESSION '<sid>,<serial#>' IMMEDIATE` for the app's own users, **then waits** until `v$session` shows none (up to about 30 s), because the kill returns before the session is gone; without the wait the drops and the profile fail and the install stops half done (`examples/csc/sql/00_uninstall.sql`, verified 2026-12-03). Fill in `assets/templates/schema_owner_and_roles.sql` (owner, roles, a user account, grants, synonyms) and run it as an administrator with `--secret` for passwords; harden with `security_hardening.sql`. Background: [users-roles-and-grants.md](users-roles-and-grants.md), [security-hardening.md](security-hardening.md).
