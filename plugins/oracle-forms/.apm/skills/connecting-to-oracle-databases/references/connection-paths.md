# Connection paths, TNS_ADMIN, Easy Connect and sqlnet.ora

Where a connection starts decides which configuration it reads. Pick the row first, then check from that place.

## Contents

- [The paths](#the-paths)
- [TNS_ADMIN: which tnsnames.ora is read](#tns_admin-which-tnsnamesora-is-read)
- [Easy Connect or an alias](#easy-connect-or-an-alias)
- [The local database: two names for one database](#the-local-database-two-names-for-one-database)
- [An outside database (dev, test)](#an-outside-database-dev-test)
- [sqlnet.ora](#sqlnetora)

## The paths

| From | Use | Reads |
|---|---|---|
| The host (Rust app, CLI, FSAL logon) | Easy Connect `localhost:1521/FREEPDB1` | No `tnsnames.ora` needed |
| The Forms container (`frmcmp_batch`, `XML2Forms` with logon, the Forms runtime, `sqlplus` there) | Alias `FREEPDB1`, or Easy Connect `oracle-db-23ai:1521/FREEPDB1` | `TNS_ADMIN=/oracle_home_14c/user_projects/domains/base_domain/config/fmwconfig` (on the host: `<OFW_ORACLE_HOME>/user_projects/domains/base_domain/config/fmwconfig/tnsnames.ora`) |
| The database container (`open_sqlplus.py`, seeding) | `localhost/FREEPDB1` inside that container | The database's own Oracle Home |
| An outside database from the Forms container | An alias you add with `manage_tns.py`, or Easy Connect | The same domain `tnsnames.ora` |

The Forms runtime reads `TNS_ADMIN` from `default.env` (`forms/server/default.env` under the domain); the compile scripts export the same folder. Check what the container really uses: `compiling-and-running-oracle-forms/references/forms-path-and-dependencies.md` (container `TNS_ADMIN` and `sqlplus` checks).

## TNS_ADMIN: which tnsnames.ora is read

An Oracle client looks for `tnsnames.ora` and `sqlnet.ora` in the folder named by `TNS_ADMIN`, otherwise in `$ORACLE_HOME/network/admin`. The Forms domain sets `TNS_ADMIN` to `config/fmwconfig`, so an alias added under `network/admin` is invisible to Forms (`ORA-12154`). `manage_tns.py` and `check_tns.py` use the domain file by default; pass `--file` for another.

## Easy Connect or an alias

- **Easy Connect** `host[:port]/service_name` needs no file and suits the host and quick checks. It cannot express SID-only databases (older non-CDB) or failover lists; use an alias for those.
- **An alias** lives in `tnsnames.ora` and is what Forms applications and `formsweb.cfg` `userid` values usually name. Create it from a template: `manage_tns.py add ALIAS --template service|sid|failover`.
- The default naming order is `(tnsnames, ezconnect, ldap)` (Oracle Net Services Reference, `NAMES.DIRECTORY_PATH`), so both work unless a `sqlnet.ora` narrows it.

## The local database: two names for one database

The database container `oracle23ai-lite` is reached as `localhost:1521` from the host (published port) and as `oracle-db-23ai:1521` from containers on the same Podman network. That second name exists only when the database container is attached to the Forms container's network with that alias:

```bash
podman inspect oracle23ai-lite --format '{{range $k,$v := .NetworkSettings.Networks}}{{$k}} {{$v.Aliases}} {{end}}'
podman inspect <forms-container> --format '{{range $k,$v := .NetworkSettings.Networks}}{{$k}} {{end}}'
podman network connect --alias oracle-db-23ai <forms network> oracle23ai-lite   # if not shared; nothing is recreated
```

On macOS a container can also reach the host's published port as `host.containers.internal:1521`. Never write the container's numeric IP into `tnsnames.ora`; `check_tns.py` warns (`ip-host`) and `manage_tns.py add` refuses it.

## An outside database (dev, test)

1. Get host, port and service name (or SID) from its owner; check the version against [database-versions.md](database-versions.md).
2. `manage_tns.py add <ALIAS> --host <db-host> --service <service>` (preview), then `--apply`.
3. `check_tns.py --probe --alias <ALIAS>`: the host must resolve and the port must open **from the Forms container**. VPN access on the host does not imply container access; on macOS the Podman machine must route to it.
4. Log in as the compile account: `compile_form.py <file> -u <user>@<ALIAS>` prompts for the password. `check_tns.py --login` uses `DB_USER`/`DB_PASSWORD` from `.env`, so use it only when those are that database's account.

## sqlnet.ora

`assets/sqlnet.ora.template` sets `NAMES.DIRECTORY_PATH = (TNSNAMES, EZCONNECT)` and 10-second connect timeouts, so an unreachable host fails fast instead of hanging. The domain has no `sqlnet.ora` by default; create one with `manage_tns.py init --dir <folder>` (it never overwrites). Authentication settings for older databases (`SQLNET.ALLOWED_LOGON_VERSION_CLIENT`) are in [database-versions.md](database-versions.md).
