# Running the example apps (FEL, CSC)

One page for "start the app and see it". Each app's README has its own detail; this is the order of steps and what to check. No credentials here: they come from the git-ignored `.env`.

> Quick check on any machine: `python3 plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/scripts/app_ready.py csc` says which of four situations you are in (no Podman, no database or Forms, installed but not running, app not built) and what to do. Full guide: [running-an-example-app.md](../plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/references/running-an-example-app.md).

## 1. Check the stack (from the repo root)

```
python start_testbed.py --status
```

| Line | Needed state | If not |
|---|---|---|
| `oracle23ai-lite` | Up (healthy) | `python start_testbed.py --no-forms` |
| Database port 1521 | open | same |
| Forms servlet (port 7001) | up | Start the Forms container: `python start_testbed.py --no-wait-forms`, then re-check `--status`. WebLogic takes 15 to 45 minutes to boot. |
| Rust server (port 7070) | up | Only for the workbench UI. Not needed to run an example app. |

`forms-server-14c` shows `Exited` after a reboot or `wsl --shutdown`. That is the usual reason a form will not open.

## 2. Check the app is built on this machine

Each machine has its own compiled forms and Oracle Home. A build done on a Mac does not exist on Windows (WSL), and the reverse.

Run these in the Ubuntu WSL shell:

```bash
ls $HOME/oracle_home_14c                       # Oracle Home exists
bash examples/<app>/install.sh                 # only if the database schema/accounts are missing
bash examples/<app>/forms/build_forms.sh       # only if the .fmx files are missing
```

`<app>` is `csc` or `fel`. Setup details: `examples/<app>/SETUP.md`.

## 3. Launch

| From | Command |
|---|---|
| macOS terminal | `python3 plugins/oracle-forms/.apm/skills/compiling-and-running-oracle-forms/scripts/launch_fsal.py <form>.fmx --config <app> --interactive --width 1400 --height 900` |
| Windows, Ubuntu shell | the same command with `DISPLAY=:0 WAYLAND_DISPLAY=wayland-0` in front |
| Windows, PowerShell | the one-liner in [windows-wsl-fast-path.md](../plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/references/windows-wsl-fast-path.md#launch-from-powershell-or-a-mac-terminal) (add `set -a && source .env && set +a` if you use `DB_USER`/`DB_PASSWORD` instead of `--interactive`) |

| App | Start form | `--config` | Open one record |
|---|---|---|---|
| CSC | `csc_search.fmx` | `csc` | `csc_case.fmx --param "otherparams=CASE_ID=1004"` |
| FEL | see `examples/fel/README.md` | `fel` | see its README |

`--interactive` shows the Forms logon dialog: user from the test-accounts section of `.env`, password from the `.env` variable named in the app's README, database `FREEPDB1`.

Only one FSAL window runs at a time. Close the previous one first.

## 4. Common failures

| Symptom | Cause | Fix |
|---|---|---|
| Servlet not answering on 7001 | Forms container stopped or still booting | Step 1 |
| Form not found / FRM-90927 | `.fmx` not built on this machine | `build_forms.sh` (step 2) |
| No window on Windows | WSLg variables missing | Use the PowerShell one-liner, or set `DISPLAY` and `WAYLAND_DISPLAY` |
| Logon fails (ORA-01017) | Accounts not installed, or wrong `.env` password | `install.sh` (step 2) |
| Header or chevron bar missing | Java beans not deployed, or the `--config` section is missing from `formsweb.cfg` | `building-forms-java-components` skill |

## Never

- Click **Save & launch** or **Build & Compile (14c)** in the Rust app on `samples/` to test. It writes `_edited_N` copies. Use `launch_fsal.py`.
- Put passwords or usernames in docs, scripts or SQL. Use `.env`.
