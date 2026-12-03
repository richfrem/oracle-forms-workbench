# The local Free database versus older Oracle databases

Forms 14.1.2 runs on an embedded **Oracle Database 23.5 client** (`frmcmp_batch` prints `Oracle CORE 23.0.0.0.0`). That client, not the Forms version, decides which databases you can reach.

## Contents

- [What is supported](#what-is-supported)
- [How the local Free database differs from an older one](#how-the-local-free-database-differs-from-an-older-one)
- [Connecting to an older database anyway](#connecting-to-an-older-database-anyway)
- [Sources](#sources)

## What is supported

| Database | With the Forms 14c (23.5) client | Notes |
|---|---|---|
| 23ai / 26ai (the local Free container reports `23.0.0.0.0`) | Supported | The testbed database |
| 21c | Supported by the client matrix | Not named in the Forms 14.1.2 announcement |
| 19c (19.23 or later) | Supported | Named by Oracle for Forms 14.1.2 data access |
| 18c, 12.2, 12.1, 11.2 and older | **Not supported** by the 23ai client matrix | May still connect; failures are on you (see below) |

From Oracle's support blog and the client/server interoperability matrix (My Oracle Support note 207303.1, read through public copies). Oracle's own certification pages do not fully agree with each other on 19c; check the current FMW 14.1.2 certification matrix before promising a combination. **Not verified here:** no database other than the local Free container has been connected from this testbed.

## How the local Free database differs from an older one

| | Local Free (23ai) | Typical older database (11g, 12c non-CDB) |
|---|---|---|
| Architecture | Container database; your data is in the pluggable database `FREEPDB1` | Often a single non-CDB database |
| Connect by | Service name `FREEPDB1` (template `service`) | Often a SID (template `sid`), sometimes a service name |
| Administration | `SYSTEM` in the PDB; `SYS AS SYSDBA` in the root, then `ALTER SESSION SET CONTAINER` | Single database |
| Password verifiers | `11G` and `12C` (default `SQLNET.ALLOWED_LOGON_VERSION_SERVER=12`); `10G` is desupported in 26ai | Accounts may still have only `10G` (case-insensitive) verifiers |
| Tablespaces | The Free PDB has no `USERS`; the seed script creates `FORMS_DATA` | `USERS` usually exists |
| Limits | Free edition limits CPU, memory and user data size | Edition-dependent |

Forms modules compiled against one database run against another only if the objects they reference exist and the account can see them; recompile against the target (`compile_form.py -u user@ALIAS`).

## Connecting to an older database anyway

1. Add the alias by SID if it has no service: `manage_tns.py add OLDDB --template sid --host <h> --sid <SID> --apply`.
2. If login fails with `ORA-28040`, the client refuses the database's protocol. On the client side (a `sqlnet.ora` in the domain's `config/fmwconfig`, created with `manage_tns.py init --dir`), Oracle documents `SQLNET.ALLOWED_LOGON_VERSION_CLIENT` (default `12`; `12a` is stricter) as the minimum protocol the client accepts. Lowering it is outside Oracle's support for pre-19c databases and is **not verified** here.
3. If login fails with `ORA-01017` for a correct password, the account may only have a `10G` verifier. The database owner resets the password on the database so it gets an `11G`/`12C` verifier (check `password_versions` in `dba_users`).
4. The supported way out is a 19c or 21c client (not part of Forms 14c) or upgrading the database.

## Sources

- Oracle Fusion Middleware support blog, "Oracle FMW Forms and Reports 14.1.2 has been released": https://blogs.oracle.com/fusionmiddlewaresupport/announcement-oracle-fmw-forms-and-reports-1412-has-been-released
- Oracle Forms 14.1.2 Release Notes (23.5 client, regenerate modules): https://docs.oracle.com/en/middleware/developer-tools/forms/14.1.2/releasenotes-fnr/release-notes-oracle-forms.pdf
- Oracle Net Services Reference, `sqlnet.ora` parameters (`SQLNET.ALLOWED_LOGON_VERSION_CLIENT`/`_SERVER`, `NAMES.DIRECTORY_PATH`): https://docs.oracle.com/en/database/oracle/oracle-database/23/netrf/parameters-for-the-sqlnet.ora.html
- Client/Server Interoperability Support Matrix (MOS 207303.1), public summaries: https://oraclefact.wordpress.com/2018/04/05/client-server-interoperability-support-matrix-for-different-oracle-versions-doc-id-207303-1/ and https://dohdatabase.com/2025/12/11/how-to-prepare-your-oracle-database-for-release-26ai/
- Oracle GitHub issue (23ai client supports 19c and later; verifier causes of ORA-28040): https://github.com/oracle/dotnet-db-samples/issues/379
- Oracle Forums thread on 14.1.2 certification disagreement: https://forums.oracle.com/ords/r/apexds/community/q?question=forms-14-1-2-certified-oracle-database-version-19c-and-or-2-6317
