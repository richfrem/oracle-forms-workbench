#!/usr/bin/env python3
"""
wave6_nav_tests.py (CLI)
=====================================

Purpose:
    WO-6G database test: JF_SESSION_API.GET_SESSION_CONTEXT nav targets per role. SCHEDULER is offered to
    registry, scheduler and court clerk; HEARING_OUTCOME to scheduler and court clerk; nobody else.

Usage Examples:
    python3 examples/justiceflow/tests/wave6_nav_tests.py

Output / exit codes:
    One PASS/FAIL line per account and a summary. 0 = all passed, 1 = any failed.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from db_tests import ADMIN_PWD, TEST_PWD, run  # noqa: E402

EXPECTED = {
    "JF_N_POL_A": "WORK_QUEUE,POLICE_RCC,DOCUMENTS,TASKS,REPORTS",
    "JF_N_INTAKE": "WORK_QUEUE,CROWN_INTAKE,REPORTS",
    "JF_N_REGISTRY": "WORK_QUEUE,REGISTRY_FILE,SCHEDULER,DOCUMENTS,REPORTS",
    "JF_N_SCHED_A": "WORK_QUEUE,SCHEDULER,HEARING_OUTCOME,REPORTS",
    "JF_N_COURT_CLERK": "WORK_QUEUE,SCHEDULER,HEARING_OUTCOME,REPORTS",
}
SQL = """DECLARE
  v_nm VARCHAR2(200); v_rl VARCHAR2(200); v_rg VARCHAR2(60);
  v_un VARCHAR2(60); v_lc VARCHAR2(60); v_nv VARCHAR2(500);
BEGIN
  jf_api.jf_session_api.get_session_context(v_nm, v_rl, v_rg, v_un, v_lc, v_nv);
  DBMS_OUTPUT.PUT_LINE('NAV:' || v_nv || ':END');
END;
/"""


def main() -> int:
    if not ADMIN_PWD or not TEST_PWD:
        print("FAIL: missing passwords in .env", file=sys.stderr)
        return 1
    failed = 0
    for user, exp in EXPECTED.items():
        m = re.search(r"NAV:(.*?):END", run(user, SQL))
        got = m.group(1) if m else None
        good = got is not None and sorted(got.split(",")) == sorted(exp.split(","))
        if user in ("JF_N_POL_A", "JF_N_INTAKE") and got:
            good = good and "SCHEDULER" not in got and "HEARING_OUTCOME" not in got
        failed += 0 if good else 1
        print(f"[{'PASS' if good else 'FAIL'}] nav_{user.lower()} (JF-UI-001): got={got} expected={exp}")
    print(f"\nSUMMARY: {len(EXPECTED) - failed}/{len(EXPECTED)} passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
