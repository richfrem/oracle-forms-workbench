# SQL*Plus: logging in from the host and from the containers

Passwords come from `.env` and are typed at a prompt or sent on stdin; never on the command line (it shows in `ps` and shell history).

## Contents

- [Which sqlplus](#which-sqlplus)
- [Interactive prompt](#interactive-prompt)
- [From the Forms container](#from-the-forms-container)
- [Running a script](#running-a-script)
- [Useful checks once logged in](#useful-checks-once-logged-in)

## Which sqlplus

| Where | Command | Notes |
|---|---|---|
| Database container | `podman exec -it oracle23ai-lite sqlplus ...` | Always present; the simplest place for SQL against the local database |
| Forms container | `/oracle_home_14c/bin/sqlplus` | Needs `ORACLE_HOME=/oracle_home_14c`, `LD_LIBRARY_PATH=/oracle_home_14c/lib` (else `libsqlplus.so: cannot open shared object file`) and the domain `TNS_ADMIN`. Use it to test what Forms sees |
| Host | Not installed by this repo | Oracle Instant Client is optional; the host path uses Easy Connect `localhost:1521/FREEPDB1` |

## Interactive prompt

The testbed scripts read `.env` and open a prompt in the database container:

```bash
python3 plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/scripts/open_sqlplus.py            # DB_USER
python3 plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/scripts/open_sqlplus.py --as system
python3 plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/scripts/verify_db_login.py         # check both logins
```

By hand, start without credentials and connect at the prompt (SQL*Plus asks for the password):

```bash
podman exec -it oracle23ai-lite sqlplus /nolog
SQL> CONNECT forms_user@localhost/FREEPDB1
SQL> CONNECT system@localhost/FREEPDB1
SQL> CONNECT / AS SYSDBA            -- OS authentication inside the database container (CDB root)
SQL> ALTER SESSION SET CONTAINER = FREEPDB1;
```

`-L` makes SQL*Plus give up after one failed logon instead of prompting again; use it in scripts.

## From the Forms container

The fastest full check is `check_tns.py --probe --login --alias <ALIAS>`. By hand (prompts for the password):

```bash
podman exec -it -u oracle <forms-container> sh -c 'export ORACLE_HOME=/oracle_home_14c LD_LIBRARY_PATH=/oracle_home_14c/lib TNS_ADMIN=/oracle_home_14c/user_projects/domains/base_domain/config/fmwconfig; exec /oracle_home_14c/bin/sqlplus -L /nolog'
SQL> CONNECT forms_user@FREEPDB1
```

`<forms-container>` is `OFW_FORMS_CONTAINER` from `.env` (default `forms-server-14c`).

## Running a script

Pipe the script on stdin; put substitution variables first with `DEFINE` so no password is on the command line (the seed step in `setting-up-oracle-testbed/references/database-23ai.md` does this):

```bash
podman exec -i oracle23ai-lite sqlplus -s -L /nolog <<'SQL'
CONNECT forms_user/"<from .env>"@localhost/FREEPDB1
WHENEVER SQLERROR EXIT FAILURE
SELECT COUNT(*) FROM employees;
EXIT
SQL
```

In automation build that text from `.env` in a script (as `check_tns.py` does) rather than typing the password.

## Useful checks once logged in

```sql
SELECT USER, SYS_CONTEXT('USERENV','CON_NAME') con, SYS_CONTEXT('USERENV','SERVICE_NAME') svc FROM dual;
SELECT banner_full FROM v$version;                         -- database version (needs SELECT on v$version)
SELECT role FROM session_roles;                            -- roles the session has (compile visibility)
SELECT owner, object_name, object_type FROM all_objects WHERE object_name = UPPER('&name');
SELECT username, password_versions FROM dba_users WHERE username = UPPER('&user');   -- as SYSTEM: 11G/12C verifiers
```
