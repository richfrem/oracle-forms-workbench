# Oracle utilities in the testbed: what exists, what works, what to use instead

Checked on macOS 2026-12-02 by listing `bin/` and running each tool. **Several tools in the Forms Oracle Home are 0-byte placeholders**: they run, print nothing and exit `0`, so a "successful" `tnsping` there proves nothing.

## Contents

- [Inventory](#inventory)
- [Instead of tnsping](#instead-of-tnsping)
- [lsnrctl: what the listener offers](#lsnrctl-what-the-listener-offers)
- [sqlplus](#sqlplus)
- [Other working tools](#other-working-tools)
- [Missing tools](#missing-tools)

## Inventory

| Tool | Forms container `/oracle_home_14c/bin` | Database container (`free:latest-lite`) | Use it for |
|---|---|---|---|
| `sqlplus` | Works (needs `LD_LIBRARY_PATH=/oracle_home_14c/lib`) | Works | Logins, SQL, scripts ([sqlplus.md](sqlplus.md)) |
| `tnsping` | **0-byte placeholder** | Absent | Use `check_tns.py --probe` |
| `lsnrctl` | **0-byte placeholder** | Works (version 23.26) | Listener status and registered services |
| `sqlldr`, `exp`, `imp`, `expdp`, `impdp` | **0-byte placeholders** | Absent | Not available in the testbed; see [Missing tools](#missing-tools) |
| `adrci` | Works (no ADR homes by default) | Absent | Client trace/diagnostic repository |
| `orapki`, `mkstore` | Work (Oracle PKI Tool 23.0) | Absent | Wallets for TLS (TCPS) and stored credentials |
| `orapwd` | Absent | Present | Password file of the database (administrators only) |
| `frmcmp_batch`, `rwconverter` | Work | Absent | Forms compile, Reports convert (other skills) |

Re-check a home with: `podman exec <container> sh -c 'cd <oracle_home>/bin && for t in sqlplus tnsping lsnrctl; do printf "%s %s\n" $t $(stat -c %s $t); done'` (size `0` means placeholder).

## Instead of tnsping

`tnsping <alias>` would resolve an alias and touch the listener without logging in. Here the same questions are answered by:

```bash
S=plugins/oracle-forms/.apm/skills/connecting-to-oracle-databases/scripts
python3 $S/check_tns.py --probe --alias FREEPDB1          # alias parses, host resolves, port opens (from the Forms container)
python3 $S/check_tns.py --probe --login --alias FREEPDB1  # and the login works
```

`check_tns.py` goes further than `tnsping`: it flags IP-address hosts and duplicate aliases, and `--login` proves the service name is right (`tnsping` succeeds even with a wrong service name, because it only reaches the listener).

## lsnrctl: what the listener offers

Run it in the database container, where it works:

```bash
podman exec oracle23ai-lite lsnrctl status      # version, uptime, endpoints, registered services
podman exec oracle23ai-lite lsnrctl services    # handlers per service
```

The local database registers `FREE` (the container database root), `FREEXDB`, `freepdb1` (your data) and a GUID-named service. Connect with `FREEPDB1`; `FREE` is the root (administration only). Service names are case-insensitive. An `ORA-12514` means the name you used is not in this list.

## sqlplus

Covered in [sqlplus.md](sqlplus.md). Key switches: `-L` (one logon attempt, for scripts), `-S` (silent), `/nolog` (start without connecting, then `CONNECT`). `sqlplus -V` prints the client version.

## Other working tools

- **`adrci`** (Forms container): `adrci exec="show homes"`; client-side traces appear only after `sqlnet.ora` tracing is enabled.
- **`orapki` / `mkstore`** (Forms container): create an Oracle wallet for TLS (`TCPS`) connections to an outside database or to store a credential. Wallet files hold secrets; keep them outside the repository (in `OFW_WORK_DIR` or the Oracle Home), never in git.

## Missing tools

- **`tnsping`**: use `check_tns.py --probe`.
- **Data Pump (`expdp`/`impdp`), `exp`/`imp`, `sqlldr`**: placeholders in the Forms home and absent from the lite database image. For the test schema, re-run the seed SQL (`setting-up-oracle-testbed/references/database-23ai.md`). Moving data needs a full database image or Oracle Instant Client Tools on the host; **not set up or verified here**.
- **SQLcl (`sql`)**: absent from both; optional on the host (Java).
