---
name: connecting-to-oracle-databases
description: "Configures and troubleshoots Oracle database connections for the Forms 14c testbed and outside databases: tnsnames.ora aliases from templates, sqlnet.ora, Easy Connect, ORACLE_HOME/TNS_ADMIN/LD_LIBRARY_PATH, Oracle Instant Client on macOS and Linux, SQL*Plus logins from the host or the Forms container, and which database versions the 14c client supports. Use when adding, listing or fixing a tnsnames.ora entry, installing or checking Instant Client, connecting with sqlplus, compiling against a dev or older database, or diagnosing ORA-12154, ORA-12541, ORA-12543, ORA-12514, ORA-01017, ORA-28040 or DPI-1047."
---

# Connecting To Oracle Databases

Create, query and check Oracle connections: the Forms domain's `tnsnames.ora`, Easy Connect strings, `sqlnet.ora` and SQL*Plus logins. Installing and seeding the local database container belongs to the skill `setting-up-oracle-testbed` (its database-23ai page); compiling belongs to `compiling-and-running-oracle-forms`. Flow: [references/connecting-to-oracle-databases-flow.mmd](references/connecting-to-oracle-databases-flow.mmd).

## Contents

- [Constraints](#constraints)
- [Quick start](#quick-start)
- [Workflow](#workflow)
- [Scripts and assets](#scripts-and-assets)
- [References](#references)
- [Dependencies](#dependencies) • [Verification](#verification)

## Constraints

1. **Host names, never container IP addresses**, in `tnsnames.ora`. Podman gives a container a new address when it starts; a stale IP gives `ORA-12543`. The local database is `oracle-db-23ai` inside the container network, `localhost` from the host.
2. **Credentials only from the git-ignored `.env`** (`DB_USER`, `DB_PASSWORD`, `ORACLE_PWD`). Never put a password on a command line, in a file in the repo, or in chat; the scripts send it on stdin and redact it.
3. **Preview before writing.** `manage_tns.py` prints a diff; `--apply` writes it and keeps `<file>.bak-<timestamp>`. Changing an outside project's `tnsnames.ora` is the owner's decision.
4. **The Forms 14c client is Oracle Database 23.5.** Oracle supports it against Database 19c (19.23+), 21c and 23ai or later only; older databases need care ([references/database-versions.md](references/database-versions.md)).
5. **There is no working `tnsping`** in either container (the Forms home's is a 0-byte placeholder that exits 0); use `check_tns.py --probe`.
6. **Check from where the connection is made.** A login from the host proves nothing about the Forms container (different `TNS_ADMIN`, DNS and network).
7. Do not copy an outside project's aliases, host names or service names into this repository (`.agent/rules/cross-project-isolation.md`).

## Quick start

```bash
# from the repo root (Ubuntu WSL shell on Windows), with the testbed running
S=plugins/oracle-forms/.apm/skills/connecting-to-oracle-databases/scripts
python3 $S/check_client_env.py                                     # host: ORACLE_HOME, TNS_ADMIN, Instant Client, sqlplus
python3 $S/manage_tns.py list                                      # aliases in the Forms domain tnsnames.ora
python3 $S/check_tns.py --probe --login --alias FREEPDB1           # lint, reach, sqlplus login from the container
python3 $S/manage_tns.py add DEVDB --host <db-host> --service <service>          # preview
python3 $S/manage_tns.py add DEVDB --host <db-host> --service <service> --apply  # write (backup kept)
```

## Workflow

1. **On the host, check the client first** when a host program or `sqlplus` fails to start: `check_client_env.py` ([references/instant-client-and-environment.md](references/instant-client-and-environment.md)).
2. **Pick the connection path** (host, Forms container, outside database) and its `TNS_ADMIN`: [references/connection-paths.md](references/connection-paths.md).
3. **Query** what exists: `manage_tns.py list` / `show ALIAS`.
4. **Create or change** an alias from a template: `manage_tns.py add` (`--template service|sid|failover`, `--replace`), `remove`, or `init --dir` for a new `TNS_ADMIN` folder.
5. **Check** it: `check_tns.py --probe --login --alias ALIAS`. Every line OK means name lookup, port and login all work from the Forms container.
6. **Fix** a failure with [references/ora-errors.md](references/ora-errors.md); for an older database read [references/database-versions.md](references/database-versions.md) first.
7. **Use** it: `compile_form.py <file> -u user@ALIAS` (skill `compiling-and-running-oracle-forms`); interactive SQL with [references/sqlplus.md](references/sqlplus.md).
8. Record what changed in `setting-up-oracle-testbed/references/windows-wsl-change-log.md`.

## Scripts and assets

| File | Purpose |
|---|---|
| `scripts/manage_tns.py` | `list`, `show`, `add` (service, SID or failover template; `--replace`; refuses IP hosts unless `--allow-ip`), `remove`, `init`; preview by default, `--apply` with backup |
| `scripts/check_tns.py` | Read-only: lint (duplicates, unbalanced parentheses, IP hosts, missing HOST/PORT/SERVICE_NAME/SID); `--probe` name lookup and TCP from the Forms container; `--login` SQL*Plus login as `DB_USER`; `--json` |
| `scripts/check_client_env.py` | Read-only report of the host client: `ORACLE_HOME`, `TNS_ADMIN`, library paths, Instant Client folders, `sqlplus -V`, Linux `libaio`; a fix per problem |
| `scripts/tnsnames_lib.py` | Shared parser, `.env` reader and template renderer |
| `assets/tnsnames-{service,sid,failover}.entry` | Alias templates (`${ALIAS}`, `${HOST}`, `${PORT}`, `${SERVICE}`, `${SID}`, `${HOST2}`) |
| `assets/tnsnames.ora.template`, `assets/sqlnet.ora.template` | Starting files for a new `TNS_ADMIN` folder |

The testbed's `setting-up-oracle-testbed/scripts/open_sqlplus.py` and `verify_db_login.py` open a prompt and check logins inside the database container itself.

## References

- [connection-paths.md](references/connection-paths.md): host, Forms container and outside databases; `TNS_ADMIN`; Easy Connect; `sqlnet.ora`.
- [sqlplus.md](references/sqlplus.md): logging in from the host and from containers, `/nolog`, SYSDBA, scripts.
- [ora-errors.md](references/ora-errors.md): symptom, cause and fix for the connection errors.
- [database-versions.md](references/database-versions.md): the local Free database versus older databases; what the 23.5 client supports.
- [instant-client-and-environment.md](references/instant-client-and-environment.md): installing Oracle Instant Client on macOS and Ubuntu, `ORACLE_HOME`/`TNS_ADMIN`/`PATH`/`LD_LIBRARY_PATH`, `DPI-1047`, `libaio`.
- [oracle-client-utilities.md](references/oracle-client-utilities.md): which of `sqlplus`, `tnsping`, `lsnrctl`, `adrci`, `orapki`, Data Pump exist in each container (several Forms-home tools are 0-byte placeholders) and what to use instead.

## Dependencies

Python 3 standard library only; `podman` and the testbed containers (checks run inside the Forms container); `.env` for credentials; templates in `assets/`. A host Oracle Instant Client is optional (`check_client_env.py` reports on it, installs nothing). Done means [acceptance-criteria.md](references/acceptance-criteria.md).

## Verification

Verified on macOS 2026-12-02 with the testbed running: `check_tns.py --probe --login --alias FREEPDB1` all OK (login as the seeded user); `manage_tns.py` `init`, `add` (all three templates), `--replace` in place, `remove`, `list`, `show`, and the refusals (existing alias, IP host, missing option) on a scratch file; lint findings on a broken fixture; `check_client_env.py` on the macOS host (found an Instant Client downloaded but never installed). **Not verified:** an Instant Client install on either platform, Windows WSL, an outside or pre-19c database, `--template sid` and `failover` against a live listener. Evals: `evals/evals.json`.
