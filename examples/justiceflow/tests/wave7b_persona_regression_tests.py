#!/usr/bin/env python3
"""
wave7b_persona_regression_tests.py (CLI)
========================================

Purpose:
    Deterministic regression tests for defects that the Wave 7B LLM persona simulations found AND that an independent
    reproduction confirmed (see docs/PERSONA_SIMULATION_W7B.md). Each test was written and seen to fail before the fix.

    PSIM-1  A police process bar must never show the stage of the report's CURRENT status as "unknown": the report row itself
            is the record of that stage. (Persona: police officer, investigation 2, SUBMITTED report with no event history.)
    PSIM-2  reserve_slot must refuse a booking outside every OPEN availability window (JF-SCH-002 "availability enforced");
            before the fix it accepted times that list_open_slots never offers. (Persona: scheduler, room 2.)

Usage:
    python3 wave7b_persona_regression_tests.py
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import w7_lib as w  # noqa: E402

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, ok))
    print(("PASS " if ok else "FAIL ") + name + (" :: " + detail if detail else ""))


def police_rows():
    """(investigation_id, report_status) for every investigation the police persona can list."""
    rows, pg = [], 1
    while pg < 80:
        vals, errs, out = w.act("JF_N_POL_A", f"""SET SERVEROUTPUT ON
DECLARE v_t NUMBER; v_c NUMBER; v_i jf_api.jf_types.t_num_tab; v_r jf_api.jf_types.t_vc2_tab; v_ti jf_api.jf_types.t_vc2_tab; v_s jf_api.jf_types.t_vc2_tab;
 v_ti2 jf_api.jf_types.t_vc2_tab; v_iv jf_api.jf_types.t_num_tab; v_rid jf_api.jf_types.t_num_tab; v_rs jf_api.jf_types.t_vc2_tab; v_rv jf_api.jf_types.t_num_tab;
BEGIN jf_api.jf_casework_api.list_my_investigations_page({pg}, 50, v_t, v_c, v_i, v_r, v_ti, v_s, v_ti2, v_iv, v_rid, v_rs, v_rv);
 FOR k IN 1 .. v_c LOOP DBMS_OUTPUT.PUT_LINE('OUT:row=' || v_i(k) || ',' || v_rs(k)); END LOOP; END;""", commit=False)
        got = re.findall(r"OUT:row=(\d+),([A-Z_]*)", out)
        if not got:
            break
        rows += [(int(a), b) for a, b in got]
        pg += 1
    return rows


def bar(inv):
    out = w.act("JF_N_POL_A", f"""SET SERVEROUTPUT ON
DECLARE s VARCHAR2(400); t VARCHAR2(400); x VARCHAR2(400); BEGIN
jf_api.jf_process_api.get_process_bar('POLICE', {inv}, s, t, x); DBMS_OUTPUT.PUT_LINE('OUT:st=' || t); END;""", commit=False)[2]
    m = re.search(r"OUT:st=(\S+)", out)
    return m.group(1).split("|") if m else None


def main() -> int:
    rows = police_rows()
    check("psim1_setup_found_investigations", len(rows) > 20, str(len(rows)))
    stage_of = {"DRAFT": 1, "UNIT_REVIEW": 2, "SUBMITTED": 3, "ACKNOWLEDGED": 4}
    bad = []
    seen = {k: 0 for k in stage_of}
    for inv, rs in rows:
        if rs in stage_of:
            st = bar(inv)
            seen[rs] += 1
            if st is None or st[stage_of[rs]] == "unknown":
                bad.append((inv, rs, st))
    check("psim1_police_bar_current_status_stage_never_unknown", not bad and all(seen.values()),
          f"checked {seen}; unknown at current stage: {bad[:3]}")
    # PSIM-2: no OPEN window exists for room 2 on this date in any dataset; list_open_slots offers nothing
    day = "2027-06-30"
    offered = w.act("JF_N_SCHED_A", f"""SET SERVEROUTPUT ON
DECLARE v_c NUMBER; v_su jf_api.jf_types.t_vc2_tab; v_sl jf_api.jf_types.t_vc2_tab; BEGIN
jf_api.jf_workspace_api.list_open_slots(1, TO_DATE('{day}', 'YYYY-MM-DD'), 30, v_c, v_su, v_sl); DBMS_OUTPUT.PUT_LINE('OUT:n=' || v_c); END;""", commit=False)[0]
    check("psim2_setup_no_slots_offered_outside_availability", offered.get("n") == "0", str(offered))
    vals, errs, out = w.act("JF_N_SCHED_A", f"""SET SERVEROUTPUT ON
DECLARE v_h NUMBER; v_t NUMBER; v_c NUMBER; v_ids jf_api.jf_types.t_num_tab; v_f jf_api.jf_types.t_vc2_tab; v_ty jf_api.jf_types.t_vc2_tab;
 v_d jf_api.jf_types.t_num_tab; v_s jf_api.jf_types.t_vc2_tab; v_v jf_api.jf_types.t_num_tab; v_b NUMBER;
BEGIN
 jf_api.jf_workspace_api.list_unscheduled_hearings(1, 5, v_t, v_c, v_ids, v_f, v_ty, v_d, v_s, v_v);
 SAVEPOINT sp_probe;
 jf_api.jf_schedule_api.reserve_slot(v_ids(2), 1, TIMESTAMP '{day} 17:00:00', TIMESTAMP '{day} 17:30:00', NULL, v_b);
 DBMS_OUTPUT.PUT_LINE('OUT:booked=' || v_b);
 ROLLBACK TO sp_probe;
END;""", commit=False)
    check("psim2_reserve_slot_refuses_time_outside_availability", "booked" not in vals and bool(errs),
          f"booked={vals.get('booked')} errors={errs}")
    failed = [n for n, ok in RESULTS if not ok]
    print(f"SUMMARY wave7b_persona_regression_tests: {len(RESULTS) - len(failed)} passed, {len(failed)} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
