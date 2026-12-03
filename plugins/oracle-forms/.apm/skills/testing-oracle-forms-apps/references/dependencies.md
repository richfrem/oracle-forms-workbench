# Dependencies: `testing-oracle-forms-apps`

Every dependency of this skill, by mode, following the repository's dependency-management rule.

| Mode | Needs | Declared in |
|---|---|---|
| Scenarios, driver | Python 3 standard library only; JDK 17+ on `PATH` (`java` runs `fsal_robot.java`); macOS `osascript`; Accessibility permission; `podman` with the testbed containers (`oracle-forms-14c`, `oracle23ai-lite`); `launch_fsal.py` from compiling-and-running-oracle-forms | This table |
| Robot on host | `robotframework` | `requirements-robot-host.in`, compiled to `requirements-robot-host.txt` (`pip-compile --generate-hashes`; robotframework 7.5.1); install into `.venv-robot/` (git-ignored) with `--require-hashes` |
| Robot in container | Base image `eclipse-temurin:21-jdk-jammy` (`linux/amd64`); apt: Xvfb, x11-utils, scrot, tesseract; Python: robotframework, robotframework-sikulixlibrary, robotframework-databaselibrary, oracledb; the SikuliX IDE 2.0.5 Linux jar (`SIKULIX_JAR_URL`, default the project's Launchpad release `sikulixide-2.0.5-lux.jar`, 88 MB); `frmsal.jar` fetched from the Forms server at run time | `assets/container-runner/Containerfile`, `requirements.in` + lockfile `requirements.txt` (compiled inside the base image; adds jpype1, py4j, sqlparse, cryptography) |
| HTML report | Python 3 standard library only (`build_test_report.py`, `string.Template`) | This table |
| Screenshots | Screen Recording permission (host) or none (container) | [test-screenshots.md](test-screenshots.md) |

Never `pip install` ad hoc: change the `.in`, run `pip-compile`, commit both.


The pip-tools on the host failed against the installed pip (`make_requirement_preparer() missing ... allow_editables`); compile from a fresh venv with current `pip-tools`.
