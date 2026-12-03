# Windows/WSL fast path: build and run an example app (CSC), the pitfalls first

Verified 2026-12-03 on Windows 11 + Ubuntu WSL2 + rootless Podman: `examples/csc` installed, built (5/5 modules), components deployed and the form run in FSAL. The same app had been built on macOS the same morning. Every item below cost real time; each has a one-line fix.

## Contents

- [Run it](#run-it) • [Launch from PowerShell or a Mac terminal](#launch-from-powershell-or-a-mac-terminal) • [Pitfalls and fixes](#pitfalls-and-fixes) • [Driving WSL from PowerShell](#driving-wsl-from-powershell) • [Never do](#never-do)

## Run it

In the Ubuntu shell, from the repo root. Set these once (put them in `.env`, **appended**, never replacing the file):

```bash
export OFW_ORACLE_HOME=$HOME/oracle_home_14c OFW_WORK_DIR=$HOME/oracle_home_14c/ofw-work   # Ubuntu disk, not /mnt/c
export XDG_RUNTIME_DIR=/run/user/$(id -u)
export PATH=$OFW_ORACLE_HOME/oracle_common/jdk/bin:$PATH      # Oracle's bundled JDK 17: no sudo, no apt
python3 start_testbed.py --status                              # containers oracle23ai-lite + forms-server-14c, servlet 7001
bash examples/csc/install.sh                                   # database, accounts, tests (needs .env passwords)
bash examples/csc/forms/build_forms.sh                         # theme, XML, XSD, Stage 2, Stage 3, then step 6 components
```

Step 6 deploys into a folder owned by container root, so run the deploy under `podman unshare`:

```bash
for c in examples/csc/components/*/; do podman unshare python3 plugins/oracle-forms/.apm/skills/building-forms-java-components/scripts/deploy_component.py "$c" --config csc; done
DISPLAY=:0 WAYLAND_DISPLAY=wayland-0 python3 plugins/oracle-forms/.apm/skills/compiling-and-running-oracle-forms/scripts/launch_fsal.py csc_search.fmx --config csc --interactive --width 1400 --height 760
```

WSLg draws the FSAL window on the Windows desktop. Log in with a test user from `.env` (`CSC_USER_*`, password `CSC_TEST_PASSWORD`, database `FREEPDB1`).

## Launch from PowerShell or a Mac terminal

`launch_fsal.py` is the same script on both platforms; only the shell around it differs. Containers must be up (`python3 start_testbed.py --status`).

| Platform | Command |
|---|---|
| macOS | In a terminal at the repo root: `python3 plugins/oracle-forms/.apm/skills/compiling-and-running-oracle-forms/scripts/launch_fsal.py csc_search.fmx --config csc --interactive --width 1400 --height 760` |
| Windows, Ubuntu shell | Same command, with `DISPLAY=:0 WAYLAND_DISPLAY=wayland-0` in front |
| Windows, PowerShell | The one-liner below |

```powershell
wsl -d Ubuntu -- bash -lc 'cd /mnt/c/Users/<you>/source/repos/oracle-forms-workbench && export DISPLAY=:0 WAYLAND_DISPLAY=wayland-0 XDG_RUNTIME_DIR=/mnt/wslg/runtime-dir OFW_ORACLE_HOME=$HOME/oracle_home_14c OFW_WORK_DIR=$HOME/oracle_home_14c/ofw-work && python3 plugins/oracle-forms/.apm/skills/compiling-and-running-oracle-forms/scripts/launch_fsal.py csc_search.fmx --config csc --interactive --width 1400 --height 760'
```

Copy the whole line including the final `'`. A `>>` prompt means PowerShell is still waiting for that closing quote (Ctrl+C and paste again); the command has not run. Running the repo from `/mnt/c` is fine for reading scripts; the Oracle Home and work folder stay on the Ubuntu disk.

## Pitfalls and fixes

| Symptom | Cause | Fix |
|---|---|---|
| `CSC_COMMON` fails `PL/SQL ERROR 201 ... 'BCDS_THEME.APPLY_ITEM' must be declared`, then `FRM-30312`; dependents skipped | Linux is case-sensitive. `.attach LIBRARY BCDS_THEME` did not match `bcds_theme.pll`, so PLD to PLL **dropped the attachment silently** (macOS never shows it) | Fixed in `build_dependency_manifest.py` (exact-case link before each PLD conversion). Check any library: `strings -a x.pll \| grep -c '^BCDS_THEME'` must be non-zero; if zero, rebuild the `.pll`, recompiling does not help |
| `ORA-01005` / `ORA-01017` from `frmcmp_batch` with a correct password | Password has characters that need double quotes | Use `compile_form.format_userid()`; never hand-nest shell quotes, use a script file |
| `build_forms.sh`: `need a JDK 17+ on PATH` | Ubuntu WSL has a JRE only; `sudo` asks for a password | `PATH=$OFW_ORACLE_HOME/oracle_common/jdk/bin:$PATH` (javac 17.0.x) |
| `deploy_component.py`: `PermissionError ... formsapp_14.1.2/config/formsweb.cfg` | `applications/` is `drwxr-x---` owned by uid 100999 | `podman unshare python3 deploy_component.py ...` |
| `set OFW_WORK_DIR in .env` | Not in `.env` | Append `OFW_WORK_DIR` and `OFW_ORACLE_HOME` (Ubuntu paths) |
| `cp`/`rm` refuses to replace a file in `stage/` | Container-written files are owned by uid 100999 | `rm -f` then copy; the folder is writable |
| `frmcmp_batch` start failure, `libig.so.0`, `FRM-91500` | Library path | `LD_LIBRARY_PATH=/oracle_home_14c/lib:/oracle_home_14c/lib32` (already in `compile_form.py`) |
| `.env` does not load in bash | CRLF line endings | `tr -d '\r'`, keep `.env` LF |
| FSAL needs a display | Non-login shell has no `DISPLAY` | `DISPLAY=:0 WAYLAND_DISPLAY=wayland-0` (WSLg) |
| `ORA-28007 password cannot be reused` on `ALTER USER` | The password already matches the database | Nothing to fix: the account is in sync |

## Driving WSL from PowerShell

- `wsl -d Ubuntu -- bash -c "... $(id -u) ..."` in double quotes: PowerShell expands `$(...)` and fails. Use single quotes, or write a `.sh` file and run `tr -d '\r' < file.sh | bash` (files written from Windows are CRLF).
- Pass secrets through `.env` and `--secret-from-env`; never echo them. Mask them in any captured output.
- A long build moved to the background still finishes; read its output when notified.

## Never do

- **Overwrite or regenerate `.env`.** Append only. `create_env.py` backs it up to `.env.bak-<timestamp>` before any write (git-ignored); `--force` is for the owner. Lost generated passwords cannot be recovered; recovery is Windows Previous Versions or another machine's copy.
- Run `podman.exe` or a Windows Podman machine; everything is Ubuntu WSL Podman.
- Put the Oracle Home or work folder under `/mnt/c`.
