# Oracle Instant Client and the environment variables on the host

The testbed does not need a client on the host: the Forms and database containers carry their own. Install Oracle Instant Client on the host only to run `sqlplus` or a driver (python-oracledb thick mode, ODBC, node-oracledb) outside the containers. Start every diagnosis with:

```bash
python3 plugins/oracle-forms/.apm/skills/connecting-to-oracle-databases/scripts/check_client_env.py
```

It reports the variables, finds Instant Client folders, checks `libclntsh`, `sqlplus -V`, the Linux `libaio` dependency and `TNS_ADMIN`, and prints a fix per problem. Read-only.

## Contents

- [The variables](#the-variables)
- [Install on macOS (Apple Silicon)](#install-on-macos-apple-silicon)
- [Install on Ubuntu (WSL2) or Linux](#install-on-ubuntu-wsl2-or-linux)
- [Errors](#errors)
- [Sources](#sources)

## The variables

| Variable | Instant Client on the host | Full Oracle Home (the Forms container) |
|---|---|---|
| `ORACLE_HOME` | **Leave unset.** Instant Client is not an Oracle Home; setting it to an Instant Client or an empty folder confuses tools | `/oracle_home_14c` |
| `TNS_ADMIN` | Folder with `tnsnames.ora` / `sqlnet.ora` when using aliases; default `<client>/network/admin`. Not needed for Easy Connect | `.../base_domain/config/fmwconfig` |
| `PATH` | Add the Instant Client folder to run its `sqlplus` | `/oracle_home_14c/bin` |
| `LD_LIBRARY_PATH` (Linux) | The Instant Client folder, unless registered with `ldconfig` (preferred) | `/oracle_home_14c/lib` (else `libsqlplus.so: cannot open shared object file`) |
| `DYLD_LIBRARY_PATH` (macOS) | **Not needed and unreliable**: macOS strips it from protected programs. Drivers take the folder as a parameter (`lib_dir`) | n/a |
| `NLS_LANG` | Optional, for example `AMERICAN_AMERICA.AL32UTF8` | Set by the Forms `default.env` |

Put permanent settings in `~/.zshrc` (macOS) or `~/.bashrc` (WSL), never in the repo. Repository tools read the testbed's own settings from `.env`.

## Install on macOS (Apple Silicon)

Oracle ships ARM64 DMGs (Basic is required; SQL*Plus, Tools, ODBC, JDBC are optional) and an `install_ic.sh` that copies everything into one folder. Requires macOS 13.6 or later on `arm64`.

```bash
cd ~/Downloads
curl -LO https://download.oracle.com/otn_software/mac/instantclient/instantclient-basic-macos-arm64.dmg
curl -LO https://download.oracle.com/otn_software/mac/instantclient/instantclient-sqlplus-macos-arm64.dmg
hdiutil mount instantclient-basic-macos-arm64.dmg
hdiutil mount instantclient-sqlplus-macos-arm64.dmg
sh /Volumes/instantclient-basic-macos.arm64-*/install_ic.sh     # run once; copies to ~/Downloads/instantclient_23_<n>
hdiutil unmount /Volumes/instantclient-*
export PATH="$HOME/Downloads/instantclient_23_<n>:$PATH"        # add to ~/.zshrc
sqlplus -V
sqlplus -L forms_user@localhost:1521/FREEPDB1                   # prompts for the password
```

Downloading or mounting a DMG without running `install_ic.sh` leaves no client: `check_client_env.py` reports `ORACLE_HOME ... holds no Oracle client library ... installers next to it, not installed`. Run `install_ic.sh` from the mounted volume, then point `PATH` at the new folder and unset `ORACLE_HOME`. Copy an existing `tnsnames.ora` into the new folder's `network/admin` or keep `TNS_ADMIN` pointing at it.

**Not verified here:** the install itself (the testbed Mac has the 23.3 DMGs downloaded but not installed).

## Install on Ubuntu (WSL2) or Linux

```bash
sudo apt-get install -y unzip libaio1t64 || sudo apt-get install -y unzip libaio1
# Ubuntu 24.04+: the package ships libaio.so.1t64; Instant Client asks for libaio.so.1
[ -e /usr/lib/x86_64-linux-gnu/libaio.so.1 ] || sudo ln -s /usr/lib/x86_64-linux-gnu/libaio.so.1t64 /usr/lib/x86_64-linux-gnu/libaio.so.1
sudo mkdir -p /opt/oracle && cd /opt/oracle
sudo curl -LO https://download.oracle.com/otn_software/linux/instantclient/instantclient-basic-linuxx64.zip
sudo curl -LO https://download.oracle.com/otn_software/linux/instantclient/instantclient-sqlplus-linuxx64.zip
sudo unzip -o instantclient-basic-linuxx64.zip && sudo unzip -o instantclient-sqlplus-linuxx64.zip
echo /opt/oracle/instantclient_23_<n> | sudo tee /etc/ld.so.conf.d/oracle-instantclient.conf && sudo ldconfig
export PATH=/opt/oracle/instantclient_23_<n>:$PATH            # add to ~/.bashrc
sqlplus -V
```

The `sudo` steps are the owner's to run (an agent cannot type the password). **Not verified here** (no WSL host in this session).

## Errors

| Symptom | Cause | Fix |
|---|---|---|
| `DPI-1047: Cannot locate a 64-bit Oracle Client library` | Driver cannot load `libclntsh`: not installed, wrong folder, or (Linux) a dependency missing | `check_client_env.py`; on Linux usually `libaio.so.1` (above) or the folder not in `ldconfig`/`LD_LIBRARY_PATH`; on macOS pass the folder as the driver's `lib_dir` |
| `libaio.so.1: cannot open shared object file` | Ubuntu 24.04+ renamed the library | The `libaio1t64` symlink above |
| `sqlplus: command not found` | Folder not on `PATH`, or the SQL*Plus package not installed | Add to `PATH`; install the SQL*Plus DMG/zip |
| `SP2-0667: Message file sp1<lang>.msb not found` | `ORACLE_HOME` points somewhere that is not this client | Unset `ORACLE_HOME` for Instant Client |
| `ORA-12154` from the host but not from the container | Different `TNS_ADMIN`; the alias is in the container's file only | Use Easy Connect from the host, or copy the alias with `manage_tns.py add --file "$TNS_ADMIN/tnsnames.ora"` |
| macOS: "cannot be opened because the developer cannot be verified" | Quarantine flag on files copied by hand from a DMG | Install with `install_ic.sh` from the mounted DMG (Oracle's DMGs are notarized: `xcrun stapler validate <file>.dmg`) |

Connection errors after the client loads (`ORA-12541`, `ORA-01017`, `ORA-28040` …) are in [ora-errors.md](ora-errors.md); supported database versions in [database-versions.md](database-versions.md).

## Sources

- Instant Client for macOS (ARM64), downloads and install steps: https://www.oracle.com/database/technologies/instant-client/macos-arm64-downloads.html
- Oracle Instant Client installation guide: https://docs.oracle.com/en/database/oracle/oracle-database/23/mxcli/index.html
- Oracle Developers, installing Instant Client on Apple Silicon (scripted, stable "latest" URLs): https://medium.com/oracledevs/installing-oracle-instant-client-for-apple-macos-arm64-m1-m2-m3-2c81f246feb9
- Ubuntu 24.04 `libaio1t64` and the symlink: https://gagor.pro/2024/04/installing-oracle-instant-client-on-ubuntu-24.04/ and https://github.com/oracle/python-oracledb/issues/613
