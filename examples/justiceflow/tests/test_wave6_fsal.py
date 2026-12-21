#!/usr/bin/env python3
"""
test_wave6_fsal.py (CLI)
========================

Purpose:
    Headless (invisible Xvfb) live FSAL render of the JusticeFlow Wave 6 workspaces as the right named
    account for each, reusing the Wave 5 harness. Evidence of rendering and a clean form start, not proof
    of transactions: those are covered by the database suites and the interaction scenarios.

Usage Examples:
    python3 examples/justiceflow/tests/test_wave6_fsal.py [--only registry,calendar]

Output:
    Screenshots in $OFW_WORK_DIR/justiceflow/screenshots/wave6/, results JSON jf-wave6-ui.json.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_wave5_fsal as base  # noqa: E402

base.SHOT_DIR = base.JF_WORK / "screenshots" / "wave6"
base.RESULTS_PATH = base.JF_WORK / "test-results" / "jf-wave6-ui.json"


def run(tag, user, form, shot, rules, w=1440, h=900):
    return {"tag": tag, "user": user, "form": form, "width": w, "height": h, "shot": shot, "rules": rules}


base.RUNS = [
    run("registry_n", "JF_N_REGISTRY", "jf_registry.fmx", "01_registry.png", ["JF-UI-001", "JF-REG-001"]),
    run("calendar_n", "JF_N_SCHED_A", "jf_calendar.fmx", "02_calendar.png", ["JF-UI-001", "JF-UI-003", "JF-SCH-001"]),
    run("calendar_1280", "JF_N_SCHED_A", "jf_calendar.fmx", "03_calendar_1280.png", ["JF-UI-003"], 1280, 800),
    run("hearing_n", "JF_N_COURT_CLERK", "jf_hearing.fmx", "04_hearing.png", ["JF-UI-001", "JF-CRT-001"]),
    run("documents_n", "JF_N_CROWN_A", "jf_documents.fmx", "05_documents.png", ["JF-UI-001", "JF-DOC-001"]),
    run("records_n", "JF_N_RECORDS", "jf_records.fmx", "06_records.png", ["JF-UI-001", "JF-REC-001"]),
    run("access_n", "JF_N_ACCESS_ADMIN_A", "jf_access_admin.fmx", "07_access_admin.png", ["JF-UI-001", "JF-SEC-006"]),
    run("audit_n", "JF_N_AUDITOR", "jf_audit.fmx", "08_audit.png", ["JF-UI-001", "JF-SEC-014"]),
    run("reports_n", "JF_N_CROWN_A", "jf_reports.fmx", "09_reports.png", ["JF-UI-001", "JF-RPT-001"]),
]
base.REQUIRED_JARS = ["jf_app_header.jar", "jf_side_nav.jar"]

if __name__ == "__main__":
    sys.exit(base.main())
