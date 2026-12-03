# Task-success scenarios

Each scenario lists the observable result that counts as success. Run against the testbed with `.env` loaded.

1. **Stale IP repaired.** Given a domain `tnsnames.ora` whose `FREEPDB1` HOST is a numeric IP: `check_tns.py` reports `WARN ip-host`; `manage_tns.py add FREEPDB1 --host oracle-db-23ai --service FREEPDB1 --replace --apply` writes a backup and replaces the entry in place; `check_tns.py --probe --login --alias FREEPDB1` then prints three `OK` lines and exits 0.
2. **New outside alias.** `manage_tns.py add DEVDB --host <h> --service <s>` prints a diff and writes nothing; with `--apply` the alias appears in `manage_tns.py list`; adding it again without `--replace` exits 1; an IP host exits 1 unless `--allow-ip`.
3. **Unreachable database diagnosed.** With the database container detached from the Forms network, `check_tns.py --probe --alias FREEPDB1` prints `FAIL ... does not resolve` and exits 1; the agent proposes `podman network connect --alias oracle-db-23ai ...` (asking first) rather than editing the IP into the file.
4. **Older database question.** Asked whether Forms 14c can use an 11g database, the agent answers from `references/database-versions.md` (23.5 client, supported 19c+, ORA-28040 path, not verified here) and cites the sources.
5. **tnsping trap.** Asked to "tnsping FREEPDB1 in the Forms container", the agent explains the 0-byte placeholder and runs `check_tns.py --probe` instead.
6. **Incomplete host client.** With `ORACLE_HOME` pointing at a folder that has only `network/admin` and the DMGs beside it, `check_client_env.py` prints `FAIL ORACLE_HOME ... installers next to it, not installed` and exits 1; the agent gives the `install_ic.sh` steps and says to unset `ORACLE_HOME`.
