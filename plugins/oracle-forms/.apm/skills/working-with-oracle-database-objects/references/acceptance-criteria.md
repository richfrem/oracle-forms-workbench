# Acceptance Criteria: `working-with-oracle-database-objects`

## 1. Inspecting

- **[PASSED]**: `inspect_db_objects.py` answers object, structure, source, DDL, access, privilege, invalid and dependency questions with SELECTs only, validates identifiers (exit 2 on anything else), stops on a failed login, and never prints a password. `access` gives a verdict that distinguishes owner, direct/PUBLIC grant, role-only grant and no access.
- **[FAILED]**: Changes the database while inspecting, or claims an object is missing when the account lacks a privilege.

## 2. Writing objects and running SQL

- **[PASSED]**: New objects start from `assets/templates/`, are saved one object per file in the right repository (never another project's SQL in this one), and run with `run_sql_file.py`, which stops at the first error, expands includes, keeps the log outside the repository and takes passwords through `--secret`; `inspect_db_objects.py invalid` is clean afterwards.
- **[FAILED]**: Passwords in a `.sql` file or command line, unnamed constraints in new tables, or `COMMIT` inside code called from Forms.

## 3. Loading data

- **[PASSED]**: CSV goes through `csv_to_inserts.py` (MERGE for rerunnable loads) and `run_sql_file.py --no-define`; counts and constraint errors are checked.
- **[FAILED]**: Assumes `sqlldr`/Data Pump work in the testbed.

## 4. Security

- **[PASSED]**: Recommends and builds owner/role/user separation, least privilege, secure application roles, views/VPD, package-enforced rules and audit policies; states that Forms menu/button visibility is not access control; marks licence-dependent features (Redaction, TDE) as such.
- **[FAILED]**: Grants `DBA` or `ANY` privileges to application accounts, or treats a hidden menu item as a control.

## 5. Self-test

- **[PASSED]**: `selftest_objects.py` creates its temporary accounts, runs the templates, proves role-only versus direct grant behaviour, and drops everything it created, reporting each step.

Task scenarios: `evals/task-scenarios.md`.
