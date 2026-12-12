# Running an example app (CSC, FEL) on a machine you have not used before

Start here when someone says "start the app so I can see it", on any computer. Compiled output, the Oracle Home and the containers are per machine: a build done on a Mac does not exist in WSL, and the reverse.

Run the read-only check first, in the Ubuntu WSL shell on Windows or a normal terminal on macOS and Linux, from the repo root:

```bash
python3 plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/scripts/app_ready.py csc    # or fel
```

It stops at the first failing scenario and prints the next steps. Exit code: 0 ready, otherwise the scenario number (1 to 4). It starts and changes nothing, and never prints a password. Do the steps for that scenario, then rerun until it says READY.

| # | Situation | Check that fails |
|---|---|---|
| 1 | No Podman | `podman` missing, or `podman info` fails |
| 2 | Podman, but no database or Forms 14c | a container or the Oracle Home is missing |
| 3 | Installed, not running | a container stopped, port 1521 or the servlet on 7001 down |
| 4 | Running, app not built here | schema, accounts, generated XML, compiled forms or `formsweb.cfg` section missing |

## Scenario 1: no Podman

1. Windows 11: [windows-podman-setup.md](windows-podman-setup.md). WSL2 and Ubuntu first, then Podman inside Ubuntu. Never the Windows Podman, never PowerShell, never a native Windows build.
2. macOS (Apple Silicon): [podman-setup-guide.md](podman-setup-guide.md). Podman machine with Rosetta 2.
3. Create the git-ignored `.env` once: `python3 plugins/oracle-forms/.apm/skills/setting-up-oracle-testbed/scripts/create_env.py --generate`. It appends and backs up; never overwrite `.env`.
4. Podman installed but `podman info` fails: after a reboot or `wsl --shutdown` the runtime directory `/run/user/<uid>` is gone. `python3 start_testbed.py --no-forms` recreates it (it asks for the WSL sudo password in your terminal). On macOS run `podman machine start`.

## Scenario 2: Podman works, no database or Forms 14c

1. Set `OFW_ORACLE_HOME` and `OFW_WORK_DIR` in `.env` as absolute paths on the Linux disk, never inside the repo ([clean-clone-checklist.md](clean-clone-checklist.md), "Quick `.env` path reference").
2. Database 23ai container `oracle23ai-lite`: [database-23ai.md](database-23ai.md).
3. Forms 14c image, container (`forms-server-14c`), the 5.4 GB Oracle Home and the WebLogic domain: [installing-forms-14c.md](installing-forms-14c.md). Needs the owner's Oracle downloads and takes a long time.
4. Confirm both exist: `python3 start_testbed.py --status`.
5. Never remove or replace an existing container or image without telling the owner what will happen first.

## Scenario 3: installed, not running

1. `python3 start_testbed.py` starts everything and confirms each part. Add `--no-wait-forms` to return at once.
2. WebLogic takes 15 to 45 minutes to reach RUNNING after a cold start; the database about a minute. A stopped `forms-server-14c` ("Exited") is the usual reason an app will not open after a reboot.
3. Watch it with `python3 start_testbed.py --status`. Done when it shows `Forms servlet (port 7001): up`.
4. The Rust workbench (port 7070) is not needed to run an example app.

## Scenario 4: running, but the app is not built on this machine

The check lists each missing piece. The fixes:

| Missing | Fix |
|---|---|
| `<APP>_TEST_PASSWORD` / `<APP>_BUILD_PASSWORD` in `.env` | `create_env.py --generate` (values are never shown) |
| Schema `<APP>_OWNER` or the test accounts | `bash examples/<app>/install.sh` (database, accounts, data, tests) |
| Generated XML in `$OFW_WORK_DIR/<app>/src` | `bash examples/<app>/forms/build_forms.sh` |
| Compiled `.fmx` in `<OFW_ORACLE_HOME>/forms_apps/<app>` | same `build_forms.sh` |
| `[<app>]` section in `formsweb.cfg` (Java beans) | same `build_forms.sh`, step 6 |

Each app's `SETUP.md` has the full step by step, including the JDK and fonts.

## READY: launch

The check prints the exact command. For CSC on Windows (WSLg draws the window):

```bash
DISPLAY=:0 WAYLAND_DISPLAY=wayland-0 python3 plugins/oracle-forms/.apm/skills/compiling-and-running-oracle-forms/scripts/launch_fsal.py csc_search.fmx --config csc --interactive --width 1400 --height 900
```

From PowerShell, wrap it as in [windows-wsl-fast-path.md](windows-wsl-fast-path.md#launch-from-powershell-or-a-mac-terminal).

- **Do not wrap it in `timeout`.** With `--interactive` the launcher stays running while the window is open; killing it closes the window.
- **Only one FSAL runs at a time.** A second launch exits silently while the old window stays open. Close the first (`kill <pid>` from the warning it prints).
- **Logon:** a test account from the `<APP>_USER_*` names in `.env`, password `<APP>_TEST_PASSWORD`, database `FREEPDB1`. CSC roles and accounts: `examples/csc/app.json`.
- **Never** test with Save & launch or Build & Compile (14c) in the Rust app; use `launch_fsal.py`.

Not verified: scenarios 1 and 2 were written from the setup references, not run on a machine without Podman or without the Oracle install.
