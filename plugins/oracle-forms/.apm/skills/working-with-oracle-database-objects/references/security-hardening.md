# Security: restricting access in depth

Each layer assumes the one before it can fail. Template with runnable examples: `assets/templates/security_hardening.sql` (run as an administrator; verified pieces are listed at the end).

## Contents

- [The layers](#the-layers)
- [1. Accounts and passwords](#1-accounts-and-passwords)
- [2. Least privilege through roles](#2-least-privilege-through-roles)
- [3. Secure application roles](#3-secure-application-roles)
- [4. Narrow what is visible: views and row-level security](#4-narrow-what-is-visible-views-and-row-level-security)
- [5. Business checks inside packages](#5-business-checks-inside-packages)
- [6. Auditing](#6-auditing)
- [7. Network and storage](#7-network-and-storage)
- [Forms: what is and is not a control](#forms-what-is-and-is-not-a-control)
- [Review checklist](#review-checklist)

## The layers

| Layer | Stops | Oracle feature |
|---|---|---|
| Accounts | Guessing, shared and stale logins | Profiles, locked or schema-only owners, password verifiers |
| Privileges | Users touching what their job does not need | Object grants to job roles, no `ANY` privileges, no `DBA` |
| Role activation | Using the application's power outside the application | Secure application roles (`IDENTIFIED USING`) |
| Data visibility | Seeing other people's rows or sensitive columns | Views, Virtual Private Database (`DBMS_RLS`), Data Redaction (licence-dependent) |
| Business checks | Valid-but-wrong changes | Constraints, package APIs with `RAISE_APPLICATION_ERROR`, no direct table DML grants |
| Audit | Undetected misuse | Unified auditing policies |
| Network, storage | Sniffing, stolen files | TLS (`TCPS`), native network encryption, TDE (licence-dependent) |

## 1. Accounts and passwords

- One owner schema per application, **schema-only** (23ai `NO AUTHENTICATION`) or locked; nobody logs in as it.
- Named accounts for people; no shared logins. Lock rather than drop leavers (keeps audit history).
- A profile per account class: `FAILED_LOGIN_ATTEMPTS`, `PASSWORD_LOCK_TIME`, `PASSWORD_LIFE_TIME`, `PASSWORD_REUSE_MAX`, `PASSWORD_VERIFY_FUNCTION ora12c_verify_function` (present in 23ai Free), `IDLE_TIME`, `SESSIONS_PER_USER`.
- In 23ai, `ora12c_verify_function` **requires a special character** (`ORA-28003` / `ORA-20000: password must contain 1 or more special characters`). For generated test passwords, `_` is the safe choice: no quoting problems in SQL*Plus, shells or the FSAL URL (`#` must be URL-encoded as `%23`). Found building the FEL example app, 2026-12-02.
- Default accounts and demo schemas stay locked. Change administrator passwords from the image defaults.

## 2. Least privilege through roles

- Owner grants object privileges to **job roles** (`<app>_read`, `<app>_edit`); users receive roles, never direct table grants, never `ANY` privileges or `DBA`.
- Prefer granting `EXECUTE` on a package API over `INSERT/UPDATE/DELETE` on tables, so every change passes the package's checks.
- `WITH GRANT OPTION` and `WITH ADMIN OPTION` only where delegation is intended.
- Review `PUBLIC`: `SELECT grantee, privilege, table_name FROM dba_tab_privs WHERE grantee = 'PUBLIC' AND owner = '<OWNER>'` should be empty for application schemas.
- Details and the "roles do not count in definer-rights code" rule: [users-roles-and-grants.md](users-roles-and-grants.md).

## 3. Secure application roles

`CREATE ROLE app_edit_sar IDENTIFIED USING owner.role_pkg;` can only be enabled by calling that (invoker's-rights) package, which checks the environment first (module, client, time, an application context) and calls `DBMS_SESSION.SET_ROLE`. Users hold the role but it is not a default role, so a user who logs in with SQL*Plus has none of the edit privileges. In Forms, call the package in `PRE-FORM`/`ON-LOGON` after login.

## 4. Narrow what is visible: views and row-level security

- **Views** expose only needed columns and rows; grant on the view, not the table.
- **Virtual Private Database** (`DBMS_RLS.ADD_POLICY`) appends a predicate to every query and DML on a table, whatever the tool. The policy function returns the `WHERE` text (or `NULL` for no filter); per-user values come from an application context (`SYS_CONTEXT('<APP>_CTX','DEPT_ID')`) set at logon. `update_check => TRUE` stops users writing rows they could not then see. Exempt the owner and batch accounts in the function, or with `GRANT EXEMPT ACCESS POLICY` (powerful; audit it).
- VPD applies **inside definer's-rights packages and views too**, using the session user: an API package owned by the schema still sees only the caller's rows, so "not found" is the natural answer for other people's data. A per-user predicate can read a mapping table directly (`office_id = (SELECT office_id FROM owner.user_access WHERE db_username = SYS_CONTEXT('USERENV','SESSION_USER'))`) instead of an application context; keep the policy off the mapping table to avoid recursion. A child table's predicate can be `parent_id IN (SELECT parent_id FROM owner.parent)`, which applies the parent's policy.
- **Order in an install script:** load seed data before adding the policies. An unmapped administrator sees no rows once the policy is on, and `update_check` refuses its inserts too. Example: `examples/fel/sql/06_seed_requests.sql` then `07_vpd.sql`.
- **Data Redaction** (`DBMS_REDACT`) masks column values at query time. It is an Advanced Security option on Enterprise Edition; whether a given database is licensed for it is the owner's question. **Not verified here.**

## 5. Business checks inside packages

Constraints enforce structure; packages enforce rules that need context (state transitions, limits, who may approve). Raise `-20xxx` errors with clear messages; Forms shows them through `ON-ERROR`. Optimistic locking: carry a `version_no` column (incremented by a trigger) and make every change pass the version the user saw (`-200xx: someone else changed this`). A worked API with ownership, state transitions, four-eyes and validation: `examples/fel/sql/04_packages.sql`, tested by `examples/fel/tests/db_tests.py`. Where a rule matters for security (approval limits, segregation of duties), it belongs in the database, not only in a Forms trigger.

## 6. Auditing

Unified auditing (on in 23ai Free) records policy-matched actions in `UNIFIED_AUDIT_TRAIL`:

```sql
CREATE AUDIT POLICY app_dml_pol ACTIONS INSERT ON owner.emp, UPDATE ON owner.emp, DELETE ON owner.emp;
-- or BY <user> / EXCEPT <user>
AUDIT POLICY app_dml_pol;
CREATE AUDIT POLICY app_logon_pol ACTIONS LOGON;
-- failed logins
AUDIT POLICY app_logon_pol WHENEVER NOT SUCCESSFUL;
SELECT event_timestamp, dbusername, action_name, object_schema, object_name, return_code
FROM   unified_audit_trail ORDER BY event_timestamp DESC FETCH FIRST 20 ROWS ONLY;
```

Audit role and privilege changes (`ACTIONS GRANT, REVOKE, CREATE USER, ALTER USER, DROP USER`) and use of `EXEMPT ACCESS POLICY`. Viewing the trail needs `AUDIT_VIEWER`.

## 7. Network and storage

- TLS (`TCPS` listener, wallets made with `orapki` in the Forms home) or native network encryption (`SQLNET.ENCRYPTION_SERVER = REQUIRED` on the server) for connections leaving one host. The testbed's container network is local and unencrypted.
- Transparent Data Encryption protects data files and backups; Enterprise Edition option. **Not verified here.**
- Keep credentials out of `formsweb.cfg` `userid` and out of source; Forms 14c can use wallets/SSO.

## Forms: what is and is not a control

| Seen in a Forms application | Is it access control? |
|---|---|
| Menu items or buttons hidden per role (`Menu Item Roles`, `SET_MENU_ITEM_PROPERTY`, button visibility) | **No.** Configured visibility only: the form can be opened another way (`CALL_FORM`, another menu, a direct URL `form=`), and SQL*Plus bypasses Forms entirely |
| `PRE-FORM` / `WHEN-NEW-FORM-INSTANCE` checking a global role variable and exiting | Weak: only as strong as the code that sets the global |
| Hard-coded user names (`IF USER = '...'`) | Weak and brittle; replace with roles |
| Block `Insert/Update/Delete Allowed` properties | UI convenience, not security |
| Database grants, secure application roles, VPD, package checks | **Yes**: enforced for every client |

When documenting or reviewing an application, state which side each rule is on, and treat Forms-only checks as findings. For mapping roles to menus and forms across a large application, use the `analyzing-roles-and-access` skill if installed.

## Review checklist

1. Owner schema cannot log in; no application user has `DBA`, `ANY` privileges, or direct table grants.
2. Each job role has only the grants the job needs; edit roles are secure application roles where the application must be the only route.
3. Sensitive tables have a view or VPD policy; `PUBLIC` holds nothing on the application schema.
4. Writes go through packages that enforce the rules; triggers and constraints back them up.
5. Audit policies cover DML on sensitive tables, failed logons and grant changes; someone reads the trail.
6. Connections leaving the host are encrypted; passwords live only in wallets or the git-ignored `.env`.
