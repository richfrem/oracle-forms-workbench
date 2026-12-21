#!/usr/bin/env python3
"""
wave6_session_tests.py (CLI)
=====================================

Purpose:
    WO-6P database test for JF-UI-004: JF_SESSION_API.END_SESSION. Stateless by design (ADR-014): end_session
    returns ENDED and writes exactly one SESSION_ENDED audit event for the caller; get_session_context still works
    afterwards and returns only the caller's own data; an account without the grant (JF_VERIFY) is denied.

Usage Examples:
    python3 examples/justiceflow/tests/wave6_session_tests.py

Output / exit codes:
    One PASS/FAIL line per check and a summary. 0 = all passed, 1 = any failed.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import db_tests as base  # noqa: E402
from db_tests import ADMIN_PWD, TEST_PWD, run, scalar  # noqa: E402
from oracle_session import Target  # noqa: E402

VERIFY_PWD = base.SETTINGS.get("JFLOW_VERIFY_PASSWORD") or ""
_orig_target = base.target


def _target(user: str) -> Target:
    if user.upper() == "JF_VERIFY":
        return Target(base.CONTAINER, "exec sqlplus -s -L /nolog\n", base.CONNECT, "JF_VERIFY", VERIFY_PWD)
    return _orig_target(user)


base.target = _target
if VERIFY_PWD:
    base.SECRETS.append(VERIFY_PWD)

ACCOUNTS = ["JF_N_REGISTRY", "JF_N_SCHED_A", "JF_N_POL_A"]
END_SQL = """DECLARE v_s VARCHAR2(30);
BEGIN
  jf_api.jf_session_api.end_session(v_s);
  DBMS_OUTPUT.PUT_LINE('STATUS:' || v_s || ':END');
END;
/"""
CTX_SQL = """DECLARE
  v_nm VARCHAR2(200); v_rl VARCHAR2(200); v_rg VARCHAR2(60);
  v_un VARCHAR2(60); v_lc VARCHAR2(60); v_nv VARCHAR2(500);
BEGIN
  jf_api.jf_session_api.get_session_context(v_nm, v_rl, v_rg, v_un, v_lc, v_nv);
  DBMS_OUTPUT.PUT_LINE('CTX:' || v_nm || '|' || v_rl || '|' || v_rg || '|' || v_un || '|' || v_lc || ':END');
END;
/"""


def count(user: str) -> int:
    q = ("SELECT COUNT(*) FROM jf_sec.jf_business_audit_event WHERE actor_username = '" + user
         + "' AND operation_code = 'SESSION_ENDED'")
    out = run("ADMIN", q.rstrip(";") + ";")
    nums = re.findall(r"^\s*(\d+)\s*$", out, flags=re.MULTILINE)
    return int(nums[-1]) if nums else -1


def ctx(user: str):
    m = re.search(r"CTX:(.*?):END", run(user, CTX_SQL), flags=re.S)
    return m.group(1) if m else None


def main() -> int:
    if not ADMIN_PWD or not TEST_PWD:
        print("FAIL: missing passwords in .env", file=sys.stderr)
        return 1
    results = []
    before_ctx = {u: ctx(u) for u in ACCOUNTS}
    for u in ACCOUNTS:
        b = count(u)
        out = run(u, END_SQL)
        a = count(u)
        ok = "STATUS:ENDED:END" in out and a - b == 1 and b >= 0
        results.append((f"end_session_{u.lower()}", ok, f"status_ended={'STATUS:ENDED:END' in out} audit_delta={a - b}"))
        after = ctx(u)
        ok2 = after is not None and after == before_ctx[u]
        results.append((f"context_after_{u.lower()}", ok2, f"same_as_before={ok2}"))
    # No data of another account in anyone's context (own name/roles only).
    for u in ACCOUNTS:
        mine = (ctx(u) or "").split("|")
        others = [(ctx(o) or "").split("|") for o in ACCOUNTS if o != u]
        leak = any(mine[0] and mine[0] == o[0] for o in others) or any(
            set(mine[1].split(",")) == set(o[1].split(",")) and mine[1] for o in others if len(o) > 1 and len(mine) > 1)
        results.append((f"no_cross_user_{u.lower()}", bool(mine[0]) and not leak, f"name={mine[0]!r}"))
    if VERIFY_PWD:
        out = run("JF_VERIFY", END_SQL)
        ok = "PLS-00201" in out and "STATUS:ENDED" not in out
        results.append(("end_session_denied_jf_verify", ok, "PLS-00201" if ok else out.strip()[:160]))
    failed = 0
    for name, ok, info in results:
        failed += 0 if ok else 1
        print(f"[{'PASS' if ok else 'FAIL'}] {name} (JF-UI-004): {info}")
    print(f"\nSUMMARY: {len(results) - failed}/{len(results)} passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
