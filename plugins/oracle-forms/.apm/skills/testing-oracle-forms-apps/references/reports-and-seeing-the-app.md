# Test reports and seeing the app

Headless runs are the fastest and most repeatable, but people also want to see the app and the results. This page covers both: the one-page HTML test report, and every way to look at the form. Verified 2026-12-03 on macOS unless marked otherwise.

## Contents

- [The HTML test report](#the-html-test-report)
- [Seeing the app](#seeing-the-app)
- [Which to use when](#which-to-use-when)

## The HTML test report

`scripts/build_test_report.py` fills `assets/templates/test-report.html` (Python standard library only) with every kind of result this skill produces:

| Input | Comes from |
|---|---|
| `--scenarios <dir or file>` | `run_scenario.py <scenario> --json-out <dir>/<name>.json` |
| `--robot host=<output.xml>` | Robot Framework on the Mac (`fel_host.robot`) |
| `--robot container=<output.xml>` | The runner container (`results/output.xml`) |
| `--screenshots <dir>` | Smoke and failure screenshots (`results/screenshots/`) |

```bash
set -a; source .env; set +a
S=plugins/oracle-forms/.apm/skills/testing-oracle-forms-apps
O=$OFW_WORK_DIR/test-results; mkdir -p $O/scenarios
for f in examples/fel/tests/ui_scenarios/*.json; do python3 $S/scripts/run_scenario.py "$f" --json-out $O/scenarios/$(basename $f); done
python3 $S/scripts/build_test_report.py --title "FEL test results" --scenarios $O/scenarios \
  --robot host=$OFW_WORK_DIR/robot-results/output.xml \
  --robot container=$S/assets/container-runner/results/output.xml \
  --screenshots $S/assets/container-runner/results/screenshots --out $O/index.html
open $O/index.html            # macOS; on WSL: explorer.exe "$(wslpath -w $O/index.html)"
```

The page shows summary cards (tests, passed, failed, checks, screenshots), one row per test with its runner, the Given/When/Then story and every step (expected and actual), and the screenshots embedded, so the single file can be shared. Failed tests open by default. `--link-images` links the pictures instead (smaller, not portable). Write it outside the repository (`OFW_WORK_DIR`). Robot's own `report.html` and `log.html` stay next to each `output.xml` for keyword-level detail.

First run (2026-12-03): 10 tests from three runners (5 scenarios, 2 host Robot, 3 container Robot), all passed.

## Seeing the app

| Way | How | Notes |
|---|---|---|
| Run it yourself | `launch_fsal.py fel_search.fmx` as a test user (see `examples/fel/README.md`, "Run it") | The real window on your desktop |
| Watch a host run | `run_scenario.py` or `fel_host.robot` | The window moves by itself. **Do not touch keyboard or mouse**: a stray key goes into the form (seen 2026-12-03: FRM-50016 and FRM-50026, the run stopped safely) |
| Screenshots from a headless run | `results/screenshots/`; `00_smoke.robot` saves the first screen every run; failures save their screen | No host permission needed; open the PNG or the HTML report |
| Capture any screen headless | `tests/capture/*.robot` (opens screens and saves screenshots; not a test) | Also how anchors are made |
| Watch a container run live, Windows | WSLg override: `-e DISPLAY=$DISPLAY -v /tmp/.X11-unix:/tmp/.X11-unix` ([container-runner.md](container-runner.md#live-debugging-on-wslg)) | Not verified |
| Watch a container run live, macOS | XQuartz with network clients allowed, then `-e DISPLAY=host.containers.internal:0` | Not verified; for watching only (anchors are captured on Xvfb) |
| Host screenshots on macOS | `Take Evidence Screenshot` (host library) or `screencapture` | Needs Screen Recording for the terminal; the person's decision |

## Which to use when

- **Checking that it works**: headless container run, then the HTML report.
- **Showing someone the app**: run it yourself, or open the report's screenshots.
- **Debugging a failing test**: the failure screenshot first; then watch a host run or a live container run.
