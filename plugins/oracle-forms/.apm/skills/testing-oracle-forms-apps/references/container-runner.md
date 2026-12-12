# Robot Framework runners: on the Mac host and in a headless container

Two ways to run plain-English Robot Framework suites against Forms 14c, sharing one rule: **every data-changing test checks the screen and the database**. Status 2026-12-03 on macOS: host suite 2/2 and container suites 3/3 on live forms, on `forms-test-net` (see [Status](#status)).

## Contents

- [Which runner](#which-runner)
- [Host runner (macOS)](#host-runner-macos)
- [Container runner: layout](#container-runner-layout)
- [Platform parity (linux/amd64)](#platform-parity-linuxamd64)
- [Network](#network)
- [WSL2 rules](#wsl2-rules)
- [Headless FSAL](#headless-fsal)
- [Keys](#keys)
- [Anchors and screenshots](#anchors-and-screenshots)
- [Live debugging on WSLg](#live-debugging-on-wslg)
- [Status](#status)

## Which runner

| | Host runner | Container runner |
|---|---|---|
| Files | `scripts/FsalHostLibrary.py`, `assets/robot-host/` | `assets/container-runner/` |
| Finds items by | Accessibility tree (prompt, hint, label) | SikuliX image anchors, then the keyboard |
| Sees | Form trace + SQL | Anchor images + SQL |
| Screenshots | Need Screen Recording permission | Always (the Xvfb screen is the runner's own) |
| Platforms | macOS | macOS (Rosetta 2) and Windows WSL2, same image |
| Robust to theme or font changes | Yes | No: recapture anchors |

Use the host runner to develop and debug on a Mac; the container runner for repeatable runs on both platforms and for screenshot evidence. Diagram of both, with the Podman machine, the testbed containers, the runner container, networks, mounts and ports: [test-architecture.mmd](test-architecture.mmd).

## Host runner (macOS)

`FsalHostLibrary.py` turns the verified driver (the one behind `run_scenario.py`) into keywords: `Open Form As`, `Click Button`, `Fill Field`, `Press Key`, `Run Key Sequence`, `Trace Should Show`, `Trace Should Not Show Errors`, `Button Should Be Enabled/Disabled`, `Query Should Return`, `Take Evidence Screenshot`, `Remove Screenshot Folder`. Driver failures become test failures, not the end of the run.

```bash
set -a; source .env; set +a
robot --outputdir "$OFW_WORK_DIR/robot-results" plugins/oracle-forms/.apm/skills/testing-oracle-forms-apps/assets/robot-host/fel_host.robot
```

On failure the teardown tries a screenshot (rules in [test-screenshots.md](test-screenshots.md)); without Screen Recording it is skipped and the trace and SQL evidence remain.

## Container runner: layout

```
assets/container-runner/
  Containerfile       FROM --platform=linux/amd64 eclipse-temurin:21-jdk-jammy; Xvfb, scrot, tesseract, Robot venv
  compose.yml         platform: linux/amd64; external network forms-test-net; no :Z/:z; env from .env
  entrypoint.sh       fetch frmsal.jar if missing; Xvfb :99 1280x1024x24; exec robot
  requirements.txt    robotframework, robotframework-sikulixlibrary, robotframework-databaselibrary, oracledb
  tests/suites/*.robot              business-readable test cases (Given/When/Then keywords)
  tests/resources/forms_keywords.resource   Open Form As, Press Forms Key, Fill Field After Anchor, Screen Should Show,
                                            Connect To Test Database, Database Should Return, Finish Forms Test
  tests/assets/<form_name>/*.png    cropped anchors captured at 1280x1024 in the runner
```

Copy the folder into the application's repository (FEL: `examples/fel/tests/`), keep `tests/` there, and add `results/` to `.gitignore`.

## Platform parity (linux/amd64)

The Forms 14c image is `linux/amd64` (checked: `podman image inspect` gives `amd64 linux`). The runner is pinned to the same platform in the `Containerfile` (`FROM --platform=linux/amd64`) and in `compose.yml` (`platform: linux/amd64`), so the same image runs under Rosetta 2 in the Podman machine on Apple Silicon and natively on x86_64 WSL2. Build with `podman build --platform=linux/amd64`.

## Network

Containers reach each other by name on a user-defined bridge network, never `localhost` or `host.containers.internal` (those mean different things on a Podman machine and in WSL2). The runner expects:

| Name on `forms-test-net` | Container in this testbed |
|---|---|
| `oracle14c` | `oracle-forms-14c` (Forms, AdminServer port 7001) |
| `oracle23ai` | `oracle23ai-lite` (database, 1521, `FREEPDB1`) |

The testbed containers are already on `oracle-reference-stack_oracle-net`. Adding the test network changes the owner's containers, so do it only with the owner's go-ahead (done here 2026-12-03):

```bash
podman network create forms-test-net
podman network connect --alias oracle14c forms-test-net oracle-forms-14c
podman network connect --alias oracle23ai forms-test-net oracle23ai-lite
```

**WebLogic listens only on the interfaces it had when it started.** After connecting the running Forms container to the new network, `oracle14c` resolved but port 7001 refused connections: the server was bound to localhost and its address on the original network. It answers on the new network after the Forms server's next restart (the owner's call). Until then point the runner at the existing network, by container name:

```bash
export FORMS_TEST_NET=oracle-reference-stack_oracle-net FORMS_HOST=oracle-forms-14c DB_HOST=oracle23ai-lite
```

The logon in the FSAL URL is resolved by the **Forms server**, not the runner: `Open Form As` uses `FORMS_DB_CONNECT` (default `DB_SERVICE`, a `tnsnames.ora` alias on the Forms server), as `launch_fsal.py` does.

## WSL2 rules

- Keep the repository under `/home/<user>/...` inside Ubuntu, **never `/mnt/c/...`**: the Windows drive is reached over 9P and is many times slower, and file permissions do not map.
- Use one Podman mode for everything: if the testbed runs rootless as your user, run the runner rootless too (and the reverse). Rootless and rootful Podman have separate images, networks and containers; a network created in one is invisible to the other. Check with `podman info --format '{{.Host.Security.Rootless}}'`.
- No `:Z`/`:z` on volumes: Ubuntu and Debian do not use SELinux, and macOS VirtioFS mounts reject relabelling.

## Headless FSAL

`entrypoint.sh` starts `Xvfb :99 -screen 0 $XVFB_SCREEN` (default `1280x1024x24`) and sets `DISPLAY=:99`, so every run has the same resolution and DPI whatever the host display (Retina, Windows scaling). It fetches `frmsal.jar` from the Forms server when it is missing, so the jar always matches the server and is never committed:

- **14c serves it at `http://<host>:7001/forms/java/frmsal.jar`** (checked: 200). `/forms/frmsal.jar` gives 404 on this testbed; the entrypoint tries it second for servers that publish it there.
- **Port 7001, not 9001**: this testbed runs Forms on the AdminServer (7001). Port 9001 is mapped but nothing answers (checked). Set `FORMS_PORT` for a managed `WLS_FORMS` server.

**The screen must be at least as wide as the form's design.** FEL is designed 1400 px wide: at 1280 the New request button and the header were cut off (seen in the smoke screenshot); with `XVFB_SCREEN=1440x1024x24` the whole form shows. FSAL is started by the `Open Form As` keyword (`java -jar frmsal.jar -url http://oracle14c:7001/forms/frmservlet?config=standaloneapp&form=...&width=<screen>&height=<screen>&userid=...`), as `launch_fsal.py` does on the host. The logon is on the command line inside the container only; use a test account.

## Keys

Keyboard first: anchors find a starting field or confirm the screen; Tab, Enter and the Forms function keys do the rest. Which key runs which function depends on the key resource file the server uses (`term=` in `formsweb.cfg`). Checked on this testbed (`term=` empty, so `fmrweb.res`):

| Function | `fmrweb.res` (14c default, testbed) | `fmrpcweb.res` (PC style) |
|---|---|---|
| Next / previous field | Tab / Shift+Tab | Tab / Shift+Tab |
| Enter Query | **F11** | F7 |
| Execute Query | **Ctrl+F11** | F8 |
| Commit | Ctrl+S | F10 |
| Exit | F4 | Ctrl+Q |
| List of Values | Ctrl+L | F9 |
| Show Keys | Ctrl+K | Ctrl+F1 |

F7/F8 with Ctrl+S/F4 is not one map. `Press Forms Key` reads the map named by `FORMS_KEYMAP` (`fmrweb` default). Read your server's file (`<oracle_home>/forms/fmrweb.res`, plain text) before writing tests.

## Anchors and screenshots

- Capture anchors **inside the runner** at 1280x1024: start a shell in the runner (`podman compose run --rm --entrypoint bash forms-ui-runner`), start Xvfb and FSAL, `scrot` the screen, crop the prompt, button or message to a small PNG in `tests/assets/<form_name>/`. Crop labels and messages, not data.
- `tests/suites/00_smoke.robot` needs no anchors: it opens the first form and saves `results/screenshots/00_search_form.png`, the picture to crop anchors from.
- **Anchors that change are no anchors.** A focused item's prompt changes colour (FEL highlights it), so never anchor on the prompt of the field the cursor starts in: type there and Tab on. Anchor on titles, buttons, column prompts of other blocks, and status-line messages.
- Crop with `python3 scripts/crop_anchor.py shot.png X Y WIDTH HEIGHT assets/<app>/<name>.png` (X first; standard library only; works on macOS, Windows WSL and Linux). It refuses a flat crop. `sips --cropOffset` takes **Y then X** and a swapped crop of a flat area matches anywhere at 100%. Then look at the crop before using it. `tests/capture/fel_request_screens.robot` opens the request form to crop from; failing tests save the screen with the message to crop.

### SikuliXLibrary facts (read from its source, 2.0.0)

- **Special keys must be written `SikuliXJClass.Key.TAB`** (`.F11`, `.END`, `.HOME`, `.ENTER`), and a modifier goes in its own argument: `Region Type    text=s    modifier=SikuliXJClass.Key.CTRL` is Ctrl+S. Anything else is typed as literal text. A dry run cannot catch this. The resource's key maps use `KEY|MODIFIER` in this notation.
- **Click offsets are measured from the anchor's top-left corner by default.** `Set OffsetCenterMode    ${True}` (done in `Open Form As`) makes `dx`/`dy` relative to the centre. Without it, "27 px below the prompt" landed just left of the field and the cursor never moved.
- Robot converts `${dx}=0` arguments to integers because the keyword default is an integer.

- On a failed test `Finish Forms Test` saves `results/screenshots/<test>.png` and shows it in the Robot log. `results/` is the run folder: delete it after a pass, keep and report it after a failure ([test-screenshots.md](test-screenshots.md)).

## Live debugging on WSLg

To watch the run on Windows 11, give the runner WSLg's display for one run, without editing `compose.yml`; the entrypoint then skips Xvfb:

```bash
podman compose run --rm -e DISPLAY=$DISPLAY -v /tmp/.X11-unix:/tmp/.X11-unix forms-ui-runner
```

Anchors captured on Xvfb may not match on the WSLg screen (different size and fonts): use it to watch, not for the real run.

## Status

| Check | Result |
|---|---|
| Forms image architecture `amd64 linux` | Checked |
| `frmsal.jar` URL and port | Checked (7001, `/forms/java/`); the entrypoint fetches it each run |
| Key maps | Read from the testbed's `fmrweb.res` and `fmrpcweb.res`; Ctrl+S commit used for real |
| Lockfiles | Compiled with `pip-compile --generate-hashes`: host on macOS, container inside the base image (Python 3.10) |
| Host suite `assets/robot-host/fel_host.robot` | 2/2 on live FSAL |
| Image build (`linux/amd64` under Rosetta 2) | Built |
| Container suites on `forms-test-net` (`oracle14c`, `oracle23ai`), `XVFB_SCREEN=1440x1024x24` | 3/3: smoke; clerk saves a draft (UI message + database row); quantity 9 refused (UI message + nothing saved) |
| `forms-test-net` | Works after `podman restart oracle-forms-14c` (servlet back in 110 s) |
| WSL2, WSLg and XQuartz live viewing | Not run |

## Lessons from the parking app (2026-12-11)

- **Works without touching the owner's containers when `forms-test-net` is already connected**: run the runner image with `podman run --rm --platform linux/amd64 --network oracle-reference-stack_oracle-net` and `FORMS_HOST=oracle-forms-14c`, `DB_HOST=oracle23ai-lite`, `FORMS_CONFIG=<app config section>`, `XVFB_SCREEN=1440x1024x24`, and the app's test password as `TEST_DB_PASSWORD`.
- **Headless found a bug the visible run missed**: FRM-41033 (setting ENABLED on a hidden item) sat on the status line, seen by reading the headless screenshot. `Screen Should Not Show A Forms Error` (OCR for FRM-/ORA- text) was added to catch this, but the image only had the tesseract library, not the `tesseract` command, so the check passed vacuously until the second run (eqr) noticed. It now fails when OCR cannot run, and the Containerfile installs `tesseract-ocr`; rebuild the runner image to get it. A check that cannot read the screen must fail, not pass.
- **A focused button changes its look, so an anchor of the whole button fails** (InvocationTargetException on click): crop the label text only.
- **Do not set up anchors in zsh loops with `set -- $var`** (zsh does not word-split): use bash.
- Chain scenarios on one request (employee requests, clerk checks, manager rejects without a reason, approves) after resetting the test rows; each step checks the screen and the database.

## Anchors, the capture pass and rows (from the second app)

- **Capture pass, then strict:** run once with `--variable STRICT:false` (missing anchors are warnings, the screenshots show what
  to crop), crop anchors with `crop_anchor.py`, then run strict (the default). Anchors for message lines need this two-pass loop.
- **Click offsets must be integers** (`${25}`, not `25`): a string offset silently does nothing and the typed text goes to
  whatever item has focus.
- **Anchor the label text of a button, not the whole button**: a focused button gets a dotted border and the whole-button anchor
  stops matching (an InvocationTargetException on click).
- **Open the Nth row of the kit's search list** with `Open Row Under Open Button    <open anchor>    row=N` (rows are 28 px apart).
  It depends on the kit's layout; chain stories so the row under test is the newest, or give a hand-built list its own offsets.
- **OCR:** SikuliX `Get Text` read only the menu strip of the screen; the `tesseract` command is not in the image until it is rebuilt
  with the `tesseract-ocr` package (the Containerfile now installs it). `Screen Should Not Show A Forms Error` fails when OCR cannot run.
- **Time:** about a minute per story (FSAL start); run the suite in the background.
