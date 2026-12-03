#!/usr/bin/env python3
"""
FsalHostLibrary.py (Robot Framework keyword library)
=====================================

Purpose:
    Robot Framework keywords over the verified host method (macOS): find items in the accessibility tree,
    act with java.awt.Robot, check the form's test-mode trace, prove in SQL, and take evidence screenshots.
    Same engine as run_scenario.py, so .robot suites get Robot's reports with the driver that passed the FEL
    scenarios.

Layer: Tooling / Skill Script (testing-oracle-forms-apps)

Usage Examples:
    *** Settings ***
    Library    ${SKILL}/scripts/FsalHostLibrary.py    trace_file=%{OFW_WORK_DIR}/fel/ui-trace.log
    *** Test Cases ***
    Clerk Opens A New Request
        Open Form As    fel_search.fmx    fel_clerk_a    FEL_TEST_PASSWORD
        Click Button    New request
        Trace Should Show    START Loan request

Keywords:
    Open Form As, Close Forms, Click Button, Fill Field, Press Key, Run Key Sequence, Trace Should Show,
    Trace Should Not Show Errors, Button Should Be Enabled, Button Should Be Disabled, Query Should Return,
    Take Evidence Screenshot, Remove Screenshot Folder.

Requirements:
    macOS, Accessibility permission, JDK on PATH, the testbed running, passwords in environment variables.
    Screenshots need Screen Recording permission; without it the keyword fails with a clear message.
"""

import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import drive_fsal_ui as ui  # noqa: E402
import run_scenario as rs  # noqa: E402


def _as_failures(cls):
    """The shared driver stops with SystemExit; in Robot that must be a test failure, not the end of the run."""
    import functools
    for name, fn in list(vars(cls).items()):
        if callable(fn) and not name.startswith("_"):
            def wrap(f):
                @functools.wraps(f)
                def inner(*a, **k):
                    try:
                        return f(*a, **k)
                    except SystemExit as exc:
                        raise AssertionError(str(exc)) from None
                return inner
            setattr(cls, name, wrap(fn))
    return cls


@_as_failures
class FsalHostLibrary:
    """Keywords for driving a running Oracle Form in FSAL on macOS."""

    ROBOT_LIBRARY_SCOPE = "SUITE"

    def __init__(self, trace_file: str = "", screenshot_root: str = ".test-screenshots",
                 db_container: str = "", service: str = "") -> None:
        self.trace = Path(rs.expand(trace_file)) if trace_file else None
        self.mark = 0
        self.shots_root = Path(screenshot_root)
        self.run_dir: Optional[Path] = None
        self.db_container = db_container or os.environ.get("OFW_DB_CONTAINER", "oracle23ai-lite")
        self.service = service or os.environ.get("DB_SERVICE", "FREEPDB1")

    # -- launch ---------------------------------------------------------------------------------------
    def open_form_as(self, form: str, user: str, password_env: str, width: int = 1400, height: int = 900,
                     trace: bool = True, config: str = "") -> str:
        """Close any FSAL, start `form` as `user` (password from env var `password_env`), wait for START.
        `config` is the formsweb.cfg section (default: OFW_FORMS_CONFIG or standaloneapp)."""
        if self.trace is None:
            raise AssertionError("Give trace_file when importing the library")
        sc = {"launch": {"form": form, "user": user, "password_env": password_env, "width": width,
                         "height": height, "config": config,
                         "params": ["otherparams=UI_TRACE=Y"] if trace else []}}
        line = rs.launch(sc, rs.DEFAULT_LAUNCHER, self.trace)
        self._mark()
        return line

    def close_forms(self) -> None:
        """Kill FSAL without answering any dialog (unsaved changes are dropped, never saved)."""
        rs.stop_fsal()

    # -- act ------------------------------------------------------------------------------------------
    def click_button(self, label: str, index: int = 1) -> None:
        self._mark()
        ui.robot("click", *ui.centre(ui.find("AXButton", label, int(index))))

    def fill_field(self, label: str, text: str, index: int = 1) -> None:
        """Replace the text of the Nth visible text item whose hint or prompt starts with `label`."""
        self._mark()
        ui.robot("filltext", *ui.centre(ui.find("AXTextField", label, int(index))), str(text))

    def press_key(self, name: str) -> None:
        self._mark()
        ui.robot("key", name)

    def run_key_sequence(self, *steps: str) -> None:
        """Menus and dialogs, in one Robot run: click:X:Y key:NAME type:TEXT wait:MS."""
        self._mark()
        ui.robot("seq", *steps)

    # -- see ------------------------------------------------------------------------------------------
    def trace_should_show(self, text: str, timeout: float = 15) -> str:
        """A trace line written since the last action contains `text`."""
        line = rs.wait_for(self.trace, self.mark, text, float(timeout))
        if not line:
            raise AssertionError(f"No trace line with '{text}'. New lines: {self._new()}")
        return line

    def trace_should_not_show_errors(self, wait: float = 2) -> None:
        time.sleep(float(wait))
        errors = [l for l in self._new() if " | DANGER:" in l]
        if errors:
            raise AssertionError("Form reported: " + " / ".join(errors))

    def button_should_be_enabled(self, label: str) -> None:
        if not rs.enabled("AXButton", label):
            raise AssertionError(f"Button '{label}' is disabled")

    def button_should_be_disabled(self, label: str) -> None:
        if rs.enabled("AXButton", label):
            raise AssertionError(f"Button '{label}' is enabled")

    # -- prove ----------------------------------------------------------------------------------------
    def query_should_return(self, user: str, password_env: str, query: str, expected_regex: str) -> str:
        """Run one query as `user` in the database container; its output must match `expected_regex`."""
        out = rs.sql_check({"user": user, "password_env": password_env, "query": query},
                           self.db_container, self.service)
        if not re.search(expected_regex, out):
            raise AssertionError(f"Expected /{expected_regex}/, got: {out[:300]}")
        return out

    # -- evidence -------------------------------------------------------------------------------------
    def take_evidence_screenshot(self, name: str) -> str:
        """Capture the screen into this run's folder under .test-screenshots/; fails if no file was written."""
        if self.run_dir is None:
            self.run_dir = self.shots_root / datetime.now().strftime("%Y%m%d-%H%M%S")
            self.run_dir.mkdir(parents=True, exist_ok=True)
        path = self.run_dir / f"{re.sub(r'[^A-Za-z0-9_.-]', '_', name)}.png"
        subprocess.run(["screencapture", "-x", str(path)], capture_output=True)
        if not path.is_file() or path.stat().st_size == 0:
            raise AssertionError("No screenshot written: grant Screen Recording to the terminal app "
                                 "(System Settings > Privacy & Security), or use the container runner")
        return str(path)

    def remove_screenshot_folder(self) -> str:
        """After a passing run: delete this run's folder only, and confirm it is gone."""
        if self.run_dir is None:
            return "no screenshots taken"
        target = self.run_dir.resolve()
        if self.shots_root.resolve() not in target.parents:
            raise AssertionError(f"Refusing to delete outside {self.shots_root}: {target}")
        for f in target.iterdir():
            f.unlink()
        target.rmdir()
        if target.exists():
            raise AssertionError(f"Still there: {target}")
        self.run_dir = None
        return f"deleted {target}"

    # -- helpers --------------------------------------------------------------------------------------
    def _mark(self) -> None:
        self.mark = len(rs.trace_lines(self.trace)) if self.trace else 0

    def _new(self) -> List[str]:
        return rs.trace_lines(self.trace)[self.mark:] if self.trace else []
