# Connection errors: symptom, cause, fix

Run `check_tns.py --probe --login --alias <ALIAS>` first; its `lint`, `reach` and `login` lines say which layer fails.

| Symptom | Cause | Fix |
|---|---|---|
| `ORA-12154: Cannot find alias <ALIAS>` (also `TNS:could not resolve the connect identifier`) | The alias is not in the `tnsnames.ora` under the `TNS_ADMIN` the client reads (often added to `network/admin` instead of the domain's `config/fmwconfig`), or misspelt, or the entry does not parse | `manage_tns.py list`; add it with `manage_tns.py add`; `check_tns.py` reports `not defined` and unbalanced parentheses. For the local database, `apply_forms14c_config.sh` adds `FREEPDB1` |
| `ORA-12543: TNS:destination host unreachable` when compiling (`Form not created`), database `OK` in `start_testbed.py` | The entry's HOST is a stale container IP, or the database container is not on the Forms container's network with alias `oracle-db-23ai` | `check_tns.py` warns `ip-host`; replace with `manage_tns.py add FREEPDB1 --host oracle-db-23ai --service FREEPDB1 --replace --apply`. If `reach` says the name does not resolve: `podman network connect --alias oracle-db-23ai <forms network> oracle23ai-lite` ([connection-paths.md](connection-paths.md)). Verified on macOS 2026-12-02 |
| `ORA-12545: Connect failed because target host or object does not exist` | The host name does not resolve where the client runs | Same as the name-lookup part of `ORA-12543`; for an outside database, check DNS and VPN from inside the container |
| `ORA-12541: Cannot connect. No listener at host <h> port <p>` | Host resolves but nothing listens on that port: database container stopped or still starting, wrong port, firewall | `python3 start_testbed.py --status`; wait for `DATABASE IS READY TO USE`; check the port with the database owner |
| `ORA-12514: Cannot connect to database. Service <s> is not registered with the listener` | Wrong `SERVICE_NAME` (for example the CDB name instead of the PDB `FREEPDB1`), or the database has not registered yet after start | Use the PDB service name; a SID-only database needs `--template sid` ([database-versions.md](database-versions.md)) |
| `ORA-12505: ... SID <s> is not registered` | `SID` given for a database known by service name, or the wrong SID | Use `SERVICE_NAME` (the default template) |
| `ORA-12170` / connect hangs then times out | Packets dropped (firewall, VPN not routed into the Podman machine) | Probe from the container; add `sqlnet.ora` timeouts (`manage_tns.py init`) so it fails fast |
| `ORA-01017: invalid credential or not authorized; logon denied` | Wrong user or password; `.env` value not loaded; special characters split by the shell; or (older databases) the account only has an old password verifier | Check `.env` with `verify_db_login.py`; the scripts quote the password; for older databases see [database-versions.md](database-versions.md) |
| `ORA-28040: No matching authentication protocol` | Client and database share no authentication protocol: usually the 23.5 Forms client against a pre-12c database, or the reverse | [database-versions.md](database-versions.md); not supported by Oracle for databases older than 19c |
| `ORA-28000: The account is locked` / `ORA-28001: password has expired` | Account state | As SYSTEM: `ALTER USER <u> ACCOUNT UNLOCK;` / `ALTER USER <u> IDENTIFIED BY <new>;` (local database only) |
| `libsqlplus.so: cannot open shared object file` running sqlplus in the Forms container | `LD_LIBRARY_PATH` not set | `export LD_LIBRARY_PATH=/oracle_home_14c/lib` ([sqlplus.md](sqlplus.md)) |
| `PL/SQL ERROR 201 ... must be declared` at compile, login works | Connected, but the compile account cannot see the object | Not a connection fault: `compiling-and-running-oracle-forms/references/forms-path-and-dependencies.md` |

Error texts are as printed by the 23.5 client; older clients word some of them differently (`ORA-01017: invalid username/password`).
