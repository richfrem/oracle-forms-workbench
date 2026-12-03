---
name: working-with-oracle-database-objects
description: "Inspects, writes and secures Oracle Database schema objects for Forms work: tables, constraints, views, indexes, sequences and identity columns, procedures, functions, packages, triggers, synonyms, users, roles and grants, with SQL templates, a runner for .sql files, CSV data loading, defense-in-depth security and data dictionary queries for 19c and 23ai. Use when creating or describing an object, running repository .sql files with SQL*Plus, loading data from files, creating schemas, users and roles, hardening access, reading PL/SQL source, or diagnosing PL/SQL ERROR 201, PLS-00201, ORA-00942, ORA-01031 or invalid objects."
---

# Working With Oracle Database Objects

Inspect, create, load and secure the database objects behind a Forms application. Connections (aliases, `sqlplus` access, Instant Client) belong to `connecting-to-oracle-databases`; compiling forms belongs to `compiling-and-running-oracle-forms`. Flow: [references/working-with-oracle-database-objects-flow.mmd](references/working-with-oracle-database-objects-flow.mmd).

## Contents

- [Constraints](#constraints) • [Quick start](#quick-start) • [Workflow](#workflow) • [Scripts and assets](#scripts-and-assets) • [References](#references) • [Growing this skill](#growing-this-skill) • [Dependencies](#dependencies) • [Verification](#verification)

## Constraints

1. **Inspect read-only first** (`inspect_db_objects.py`); change a database only when asked, through reviewed `.sql` files run with `run_sql_file.py`.
2. **Passwords only from `.env` or a hidden prompt** (`--secret`, or unattended `--secret-from-env NAME=VAR` and `--user U --password-env VAR`); never in a `.sql` file, a command line or chat. 23ai's verify function needs a special character (`_` is safe).
3. **Another project's SQL, schema names and data stay out of this repository** (`.agent/rules/cross-project-isolation.md`); run its files from where they are. Logs go to `OFW_WORK_DIR`.
4. **Roles do not count in definer-rights PL/SQL or views**: owners need direct grants. Check with `inspect_db_objects.py access`.
5. **The testbed `FORMS_USER` holds `DBA`** (found 2026-12-02): local success hides missing grants. Test privileges with a minimal account.
6. **No comment after `;` on the same line** in SQL*Plus files (`ORA-03405`); end PL/SQL units with `/`.
7. Menu or button visibility in Forms is not access control; enforce in the database ([references/security-hardening.md](references/security-hardening.md)).
8. Never run `selftest_objects.py` against a shared database; it creates and drops accounts.

## Quick start

```bash
S=plugins/oracle-forms/.apm/skills/working-with-oracle-database-objects/scripts
python3 $S/inspect_db_objects.py objects                 # what DB_USER owns
python3 $S/inspect_db_objects.py describe EMPLOYEES      # columns, constraints, indexes, triggers
python3 $S/inspect_db_objects.py access EMPLOYEES        # why I can (not) use it, with a verdict
python3 $S/run_sql_file.py sql/<app>/install.sql         # run repository SQL, stop at first error
python3 $S/csv_to_inserts.py data.csv --table EMP --merge --key EMP_ID --out /tmp/load.sql
```

## Workflow

1. **Look**: `objects`, `describe`, `source`, `ddl`, `deps`, `privs`, `invalid` ([data-dictionary.md](references/data-dictionary.md)).
2. **Write**: copy from `assets/templates/` (one object per file, rerunnable), following the page for the object type.
3. **Run**: `run_sql_file.py` (includes expanded, `--define`, `--secret`, `--alias` for other databases) ([running-sql-and-loading-data.md](references/running-sql-and-loading-data.md)).
4. **Load data**: `csv_to_inserts.py` then `run_sql_file.py --no-define`; check counts.
5. **Secure**: owner, roles and users from `schema_owner_and_roles.sql`; harden with `security_hardening.sql`.
6. **Check**: `invalid` is empty; `access` as the application account; then recompile affected forms ([forms-and-the-database.md](references/forms-and-the-database.md)).

## Scripts and assets

| File | Purpose |
|---|---|
| `scripts/inspect_db_objects.py` | Read-only: `objects`, `describe`, `source`, `ddl`, `access` (verdict), `privs`, `invalid`, `deps`; `--as system`, `--alias`, `--user` |
| `scripts/run_sql_file.py` | Run `.sql` files from the host through SQL*Plus; includes, defines, hidden secrets, stop-and-rollback, log outside the repo, `--dry-run` |
| `scripts/csv_to_inserts.py` | CSV to INSERT or rerunnable MERGE script (dates, numbers, quoting, NULLs) |
| `scripts/selftest_objects.py` | Builds every template with temporary accounts, proves role vs direct grant, VPD, secure role; drops all |
| `scripts/oracle_session.py` | Shared login (`.env`, containers, password on stdin, redaction) |
| `assets/templates/*.sql` | Table, view, index, sequence, procedure, function, package, trigger, schema/roles, security, data load ([README](assets/templates/README.md)) |

## References

- Objects: [tables-and-constraints](references/tables-and-constraints.md) • [views](references/views.md) • [indexes](references/indexes.md) • [sequences-and-identity](references/sequences-and-identity.md) • [procedures-and-functions](references/procedures-and-functions.md) • [packages](references/packages.md) • [triggers](references/triggers.md) • [plsql-essentials](references/plsql-essentials.md) • [synonyms-and-name-resolution](references/synonyms-and-name-resolution.md)
- Security: [users-roles-and-grants](references/users-roles-and-grants.md) • [security-hardening](references/security-hardening.md)
- Working: [running-sql-and-loading-data](references/running-sql-and-loading-data.md) • [data-dictionary](references/data-dictionary.md) • [forms-and-the-database](references/forms-and-the-database.md) • [reading-existing-database-code](references/reading-existing-database-code.md) • [acceptance-criteria](references/acceptance-criteria.md)

## Growing this skill

When work with the database or the Forms skills teaches something reusable (an error and its fix, a template improvement, a 19c/23ai difference), add it here in the same session: the fact in the owning reference page, the fix in the template or script, a self-test step if it can be checked, and a row in `setting-up-oracle-testbed/references/windows-wsl-change-log.md`. Generalize first: no other project's names or code.

## Dependencies

- Scripts: Python 3 standard library only (no third-party packages); `oracle_session.py` is the skill's own helper.
- Tools: `podman` and the database container (SQL*Plus runs inside it through `podman exec`, credentials on standard input); no host Oracle client needed.
- Data: `.env` for passwords; SQL templates in `assets/templates/`.

## Verification

Verified on macOS 2026-12-02 against 23ai Free: `selftest_objects.py` all 14 checks pass (every template, data load, role-only vs direct grant with `access` verdicts, VPD, secure application role, cleanup); `inspect_db_objects.py` every subcommand and the identifier guard; `run_sql_file.py` includes, rerun, stop on error, in-repo log refusal; `csv_to_inserts.py` quoting, `&`, NULL, dates, MERGE rerun. **Not verified:** 19c, `--alias` to another database, `--as system` (the testbed `ORACLE_PWD` does not match), Data Redaction and TDE. Evals: `evals/`.
