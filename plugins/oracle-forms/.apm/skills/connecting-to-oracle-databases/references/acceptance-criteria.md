# Acceptance Criteria: `connecting-to-oracle-databases`

## 1. Querying and changing tnsnames.ora

- **[PASSED]**: `manage_tns.py` lists and shows aliases, adds from the service, SID or failover template, replaces in place with `--replace`, removes, and creates new `TNS_ADMIN` files with `init`; every change is a diff until `--apply`, which keeps `<file>.bak-<timestamp>`; an existing alias, a numeric IP host (without `--allow-ip`) and a missing option are refused with a non-zero exit.
- **[FAILED]**: Edits `tnsnames.ora` by hand without a backup, writes a container IP address, or changes an outside project's file without the owner's go-ahead.

## 2. Checking a connection from where it is made

- **[PASSED]**: `check_tns.py --probe --login --alias <A>` runs from the Forms container, reports lint, name lookup, port and login separately, sends the password on stdin and redacts it, and exits 1 on any FAIL; the agent fixes the failing layer (alias, network alias, listener, account) using `references/ora-errors.md`.
- **[FAILED]**: Treats a host-side login or a silent `tnsping` (a 0-byte placeholder in the Forms home) as proof that Forms can connect, or puts a password on a command line.

## 3. Host client environment

- **[PASSED]**: `check_client_env.py` reports `ORACLE_HOME`, `TNS_ADMIN`, library paths, Instant Client folders, `sqlplus -V` and `libaio`, and names the fix; the agent leaves `ORACLE_HOME` unset for Instant Client and gives the owner the `sudo` steps to run.
- **[FAILED]**: Sets `DYLD_LIBRARY_PATH` on macOS as the fix, points `ORACLE_HOME` at an Instant Client, or runs `sudo` installs on the owner's behalf.

## 4. Database versions

- **[PASSED]**: Answers about older databases from `references/database-versions.md`: the Forms 14c client is 23.5, Oracle supports 19c and later, `ORA-28040`/verifier causes, sources cited, and "not verified here" stated.
- **[FAILED]**: Promises that Forms 14c works with 11g or 12c, or lowers `SQLNET.ALLOWED_LOGON_VERSION_CLIENT` without saying it is unsupported.

Task scenarios: `evals/task-scenarios.md`.
