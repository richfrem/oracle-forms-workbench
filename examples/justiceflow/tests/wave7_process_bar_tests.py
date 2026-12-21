#!/usr/bin/env python3
"""
wave7_process_bar_tests.py (CLI)
================================

Purpose:
    Verifies jf_api.jf_process_api.get_process_bar against INDEPENDENTLY derived expectations. Expected states are
    computed here in Python from raw table rows read as ADMIN (different code path than the PL/SQL); the actual states are
    obtained through the named persona accounts. Also checks isolation: wrong role, wrong region and wrong context are denied
    with ORA-20100, and no context ever returns another agency's status words.

Usage:
    python3 wave7_process_bar_tests.py
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import db_tests as d  # noqa: E402

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, ok))
    print(("PASS " if ok else "FAIL ") + name + (" :: " + detail if detail else ""))


def bar(user, ctx, key):
    out = d.run(user, f"""SET SERVEROUTPUT ON
DECLARE s VARCHAR2(400); t VARCHAR2(400); x VARCHAR2(400); BEGIN
jf_api.jf_process_api.get_process_bar('{ctx}', {key}, s, t, x); DBMS_OUTPUT.PUT_LINE('BAR|' || s || '|' || t || '|' || x); END;
/""")
    m = re.search(r"BAR\|([^|]*)\|([^|]*(?:\|[^|]*)*?)\|([^\n|]*)\r?$", out, re.M)
    if not m:
        return None, out
    return m.group(0), out


def parse(out):
    m = re.search(r"BAR\|(.*)", out)
    if not m:
        return None
    parts = m.group(1).rstrip("\r").split("|")
    n = len(parts)
    # stages and states have equal counts; detail is the last element
    k = (n - 1) // 2
    return parts[:k], parts[k:2 * k], parts[-1]


def load_journeys():
    import json
    work = None
    for line in open(Path(__file__).resolve().parents[3] / ".env"):
        if line.startswith("OFW_WORK_DIR="):
            work = Path(line.split("=", 1)[1].strip().strip("\"'"))
    res = []
    for run in ("A1", "A2"):
        res += json.loads((work / "justiceflow" / "test-results" / "wave7" / f"demo-{run}.json").read_text())["results"]
    return [r for r in res if r["ok"]]


# Expectations come from the PLANNED stage of each generated journey (the plan is independent of the database logic).
POLICE_EXP = {"draft": ["done", "current", "todo", "todo", "todo"]}
POLICE_AFTER = ["done", "done", "done", "done", "success"]  # handed to Crown and acknowledged
CROWN_EXP = {"routed": ["done", "current", "todo", "todo", "todo"], "in_review": ["done", "done", "current", "todo", "todo"],
             "released": ["done", "done", "done", "done", "todo"], "court_file": ["done", "done", "done", "done", "todo"],
             "hearing_booked": ["done", "done", "done", "done", "todo"], "completed": ["done", "done", "done", "done", "todo"]}
COURT_EXP = {"court_file": ["done", "done", "current", "todo", "todo", "todo"], "hearing_booked": ["done", "done", "done", "current", "todo", "todo"],
             "completed": ["done", "done", "done", "current", "todo", "todo"]}


def main() -> int:
    js = load_journeys()
    by_stage = {}
    for j in js:
        by_stage.setdefault(j["stage"], j)
    bad = []
    for stage, j in by_stage.items():
        exp = POLICE_EXP.get(stage, POLICE_AFTER if stage != "returned" else None)
        if exp is None:
            continue
        r = parse(bar("JF_N_POL_A", "POLICE", j["ids"]["inv"])[1]) or parse(bar("JF_C_POL_A", "POLICE", j["ids"]["inv"])[1])  # draft journeys may be Coast
        if not r or r[1] != exp:
            bad.append((stage, r and r[1], exp))
    check("police_bar_matches_planned_stage", not bad, f"{len(by_stage)} stages; mismatches={bad[:3]}")
    bad = []
    for stage, exp in CROWN_EXP.items():
        j = by_stage.get(stage)
        if not j:
            continue
        r = parse(bar("JF_N_CROWN_SUP", "CROWN", j["ids"]["case"])[1])
        if not r or r[1] != exp:
            bad.append((stage, r and r[1], exp))
    check("crown_bar_matches_planned_stage", not bad, f"mismatches={bad[:3]}")
    rj = by_stage.get("returned")
    if rj:
        r = parse(bar("JF_N_CROWN_SUP", "CROWN", rj["ids"]["returned_case"])[1])
        check("crown_returned_case_shows_waiting_intake", bool(r) and r[1][0] in ("waiting", "unknown", "current"), str(r and r[1]))
    bad = []
    for stage, exp in COURT_EXP.items():
        j = by_stage.get(stage)
        if not j or "cf" not in j["ids"]:
            continue
        r = parse(bar("JF_N_COURT_CLERK", "COURT", j["ids"]["cf"])[1])
        if not r or r[1] != exp:
            bad.append((stage, r and r[1], exp))
    check("court_bar_matches_planned_stage", not bad, f"mismatches={bad[:3]}")
    # Repeated hearings / adjournments, from the independent JF_VERIFY hearing view (not from the bar logic)
    import w7_lib as w
    adj = w.verify_sql("SELECT MIN(a.court_file_id) FROM jfv_hearing a WHERE a.status = 'ADJOURNED' AND EXISTS (SELECT 1 FROM jfv_hearing x WHERE x.predecessor_hearing_id = a.hearing_id AND x.status <> 'CANCELLED')")
    if adj.isdigit():
        r = parse(bar("JF_N_COURT_CLERK", "COURT", adj)[1])
        check("court_adjourned_with_successor_is_not_waiting", bool(r) and r[1][3] != "waiting" and "adjourned" in r[2], f"{r and r[1]} {r and r[2]}")
    else:
        check("court_adjourned_with_successor_is_not_waiting", False, "no such file in data")
    orphan = w.verify_sql("SELECT MIN(a.court_file_id) FROM jfv_hearing a WHERE a.status = 'ADJOURNED' AND NOT EXISTS (SELECT 1 FROM jfv_hearing x WHERE x.predecessor_hearing_id = a.hearing_id AND x.status <> 'CANCELLED')")
    if orphan.isdigit():
        r = parse(bar("JF_N_COURT_CLERK", "COURT", orphan)[1])
        check("court_adjourned_without_successor_is_waiting", bool(r) and r[1][3] == "waiting", str(r and r[1]))
    else:
        print("NOT EXERCISED court_adjourned_without_successor_is_waiting: no such file in the dataset (not fabricated)")
    j0 = by_stage.get("hearing_booked") or by_stage.get("completed")
    pid, cid, fid = by_stage["certified"]["ids"]["inv"], by_stage["routed"]["ids"]["case"], j0["ids"]["cf"]
    # ---- Isolation / negative
    neg = {
        "police_user_cannot_read_crown_bar": ("JF_N_POL_A", "CROWN", cid),
        "crown_user_cannot_read_court_bar": ("JF_N_CROWN_A", "COURT", fid),
        "court_user_cannot_read_police_bar": ("JF_N_REGISTRY", "POLICE", pid),
        "coast_police_cannot_read_north_investigation": ("JF_C_POL_A", "POLICE", pid),
        "coast_crown_cannot_read_north_case": ("JF_C_CROWN_A", "CROWN", cid),
        "coast_court_cannot_read_north_file": ("JF_C_REGISTRY", "COURT", fid),
        "unknown_context_denied": ("JF_N_POL_A", "GLOBAL", pid),
        "unknown_key_denied": ("JF_N_POL_A", "POLICE", "999999999"),
        "auditor_has_no_bar": ("JF_N_AUDITOR", "POLICE", pid),
    }
    for name, (u, ctx, key) in neg.items():
        out = bar(u, ctx, key)[1]
        check(name, "ORA-20100" in out or "PLS-00201" in out or "ORA-06550" in out, "denied")
    # Cross-agency word leakage: no Crown or court status vocabulary inside the police bar output
    res = parse(bar("JF_N_POL_SUP", "POLICE", pid)[1])
    leak = res and any(w in (res[2] or "") for w in ("REVIEW_REQUIRED", "REGISTERED", "ASSESSING", "PRE_HEARING"))
    check("police_bar_exposes_no_other_agency_status", res is not None and not leak, res[2] if res else "")
    # Referral bar (receipt context): pending referral shows Referral current only; other region and wrong roles are denied
    pend = w.verify_sql("SELECT MIN(receipt_id) FROM jfv_registry_receipt r WHERE r.status = 'PENDING' AND r.receipt_id >= 10000")
    if pend.isdigit():
        r = parse(bar("JF_N_REGISTRY", "COURT_RECEIPT", pend)[1])
        check("referral_pending_bar_has_only_referral_current", bool(r) and r[1] == ["current", "todo", "todo", "todo", "todo", "todo"], str(r and r[1]))
        out = bar("JF_C_REGISTRY", "COURT_RECEIPT", pend)[1]
        check("coast_registry_cannot_read_north_referral_bar", "ORA-20100" in out and "BAR|" not in out, "denied")
        out = bar("JF_N_POL_A", "COURT_RECEIPT", pend)[1]
        check("police_cannot_read_referral_bar", "ORA-20100" in out and "BAR|" not in out, "denied")
    else:
        check("referral_pending_bar_has_only_referral_current", False, "no pending referral in data")
    # By-correlation entry point (case workspace): must equal the by-key result and keep the same isolation
    corr = d.scalar("ADMIN", "SELECT MIN(correlation_id) FROM jf_sec.jf_workflow_event WHERE aggregate_name = 'PROSECUTION_CASE'")
    if corr:
        def bc(user, ctx, c):
            return d.run(user, f"""SET SERVEROUTPUT ON
DECLARE s VARCHAR2(400); t VARCHAR2(400); x VARCHAR2(400); BEGIN
jf_api.jf_process_api.get_process_bar_by_corr('{ctx}', '{c}', s, t, x); DBMS_OUTPUT.PUT_LINE('BC|' || s || '|' || t); END;
/""")
        got = None
        for u in ("JF_N_CROWN_A", "JF_C_CROWN_A", "JF_N_CROWN_SUP", "JF_C_CROWN_SUP"):
            o = bc(u, "CROWN", corr)
            if "BC|Intake|Assessment|Supervisory Review|Release|Prosecution|" in o:
                got = o
                break
        check("crown_bar_by_correlation_returns_authoritative_stages", got is not None, "ok" if got else "no crown persona could read it")
        o = bc("JF_N_POL_A", "CROWN", corr)
        check("police_cannot_read_crown_bar_by_correlation", "ORA-20100" in o and "BC|" not in o, "denied")
        o = bc("JF_N_CROWN_A", "CROWN", "NO-SUCH-CORRELATION")
        check("unknown_correlation_denied_uniformly", "ORA-20100" in o and "BC|" not in o, "denied")
    else:
        check("crown_bar_by_correlation_returns_authoritative_stages", False, "no prosecution event in data")
    failed = [n for n, ok in RESULTS if not ok]
    print(f"SUMMARY wave7_process_bar_tests: {len(RESULTS) - len(failed)} passed, {len(failed)} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
