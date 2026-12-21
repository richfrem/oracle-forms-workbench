#!/usr/bin/env python3
"""
persona_cli.py (CLI)
====================

Purpose:
    The ONLY door an LLM persona agent uses to act in JusticeFlow during Wave 7B Phase C simulations. It runs one
    whitelisted, authorised API call as one named account and prints plain text. The account credential is read inside
    this process (from the git-ignored environment) and is never printed. Every call is appended to an action log, which is
    the raw material for the simulation execution record. Mode: API-driven (it says nothing about the screen).

Usage:
    python3 persona_cli.py scheduler rooms
    python3 persona_cli.py scheduler unscheduled [PAGE]
    python3 persona_cli.py scheduler slots ROOM_ID YYYY-MM-DD DURATION_MIN
    python3 persona_cli.py scheduler docket ROOM_ID YYYY-MM-DD
    python3 persona_cli.py scheduler book HEARING_ID ROOM_ID "YYYY-MM-DD HH:MM"
    python3 persona_cli.py scheduler move BOOKING_ID ROOM_ID "YYYY-MM-DD HH:MM" "reason"
    python3 persona_cli.py scheduler cancel BOOKING_ID ROOM_ID "reason"
    python3 persona_cli.py police investigations [PAGE]
    python3 persona_cli.py police overview REPORT_ID
    python3 persona_cli.py police bar INVESTIGATION_ID
"""
import json
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import w7_lib as w  # noqa: E402

ACCOUNTS = {"scheduler": "JF_N_SCHED_A", "police": "JF_N_POL_A", "crown": "JF_N_INTAKE", "court": "JF_N_REGISTRY"}
WORK = Path(os.environ.get("OFW_WORK_DIR") or w.base.SETTINGS.get("OFW_WORK_DIR", ".")) / "justiceflow" / "test-results" / "wave7b-personas"
TS = "'YYYY-MM-DD HH24:MI'"


def esc(v: str) -> str:
    return v.replace("'", "''")


def sql(persona, body, commit=False):
    vals, errs, out = w.act(ACCOUNTS[persona], "SET SERVEROUTPUT ON\n" + body, commit=commit)
    lines = [m for m in re.findall(r"OUT:([^\r\n]*)", out)]
    return lines, errs, out


DECL = """DECLARE
 v_c NUMBER; v_t NUMBER; v_ids jf_api.jf_types.t_num_tab; v_codes jf_api.jf_types.t_vc2_tab; v_names jf_api.jf_types.t_vc2_tab; v_types jf_api.jf_types.t_vc2_tab;
 v_h jf_api.jf_types.t_num_tab; v_b jf_api.jf_types.t_num_tab; v_f jf_api.jf_types.t_vc2_tab; v_ty jf_api.jf_types.t_vc2_tab; v_d jf_api.jf_types.t_num_tab;
 v_st jf_api.jf_types.t_vc2_tab; v_rm jf_api.jf_types.t_vc2_tab; v_sl jf_api.jf_types.t_vc2_tab; v_el jf_api.jf_types.t_vc2_tab; v_su jf_api.jf_types.t_vc2_tab;
 v_bv jf_api.jf_types.t_num_tab; v_hv jf_api.jf_types.t_num_tab; v_ver NUMBER; v_new NUMBER; v_dur NUMBER; v_s TIMESTAMP;
"""


def scheduler(op, a):
    if op == "rooms":
        return sql("scheduler", DECL + """BEGIN jf_api.jf_workspace_api.list_location_rooms(v_c, v_ids, v_codes, v_names, v_types);
 FOR i IN 1 .. v_c LOOP DBMS_OUTPUT.PUT_LINE('OUT:room_id=' || v_ids(i) || ' name=' || v_names(i) || ' type=' || v_types(i)); END LOOP; END;""")
    if op == "unscheduled":
        pg = int(a[0]) if a else 1
        return sql("scheduler", DECL + f"""BEGIN jf_api.jf_workspace_api.list_unscheduled_hearings({pg}, 10, v_t, v_c, v_h, v_f, v_ty, v_d, v_st, v_hv);
 DBMS_OUTPUT.PUT_LINE('OUT:total_unscheduled=' || v_t || ' page={pg}');
 FOR i IN 1 .. v_c LOOP DBMS_OUTPUT.PUT_LINE('OUT:hearing_id=' || v_h(i) || ' file=' || v_f(i) || ' type=' || v_ty(i) || ' minutes=' || v_d(i) || ' status=' || v_st(i)); END LOOP; END;""")
    if op == "slots":
        room, day, dur = a[0], a[1], a[2]
        return sql("scheduler", DECL + f"""BEGIN jf_api.jf_workspace_api.list_open_slots({int(room)}, TO_DATE('{esc(day)}', 'YYYY-MM-DD'), {int(dur)}, v_c, v_su, v_sl);
 DBMS_OUTPUT.PUT_LINE('OUT:open_slots=' || v_c);
 FOR i IN 1 .. v_c LOOP DBMS_OUTPUT.PUT_LINE('OUT:start=' || v_su(i) || ' local=' || v_sl(i)); END LOOP; END;""")
    if op == "docket":
        room, day = a[0], a[1]
        return sql("scheduler", DECL + f"""BEGIN jf_api.jf_workspace_api.list_hearing_docket(TO_DATE('{esc(day)}', 'YYYY-MM-DD') - 1, TO_DATE('{esc(day)}', 'YYYY-MM-DD') + 2, {int(room)}, v_c, v_h, v_b, v_f, v_ty, v_st, v_rm, v_sl, v_el, v_bv, v_hv);
 FOR i IN 1 .. v_c LOOP DBMS_OUTPUT.PUT_LINE('OUT:booking_id=' || v_b(i) || ' hearing_id=' || v_h(i) || ' file=' || v_f(i) || ' type=' || v_ty(i) || ' status=' || v_st(i) || ' local_start=' || v_sl(i) || ' local_end=' || v_el(i)); END LOOP; END;""")
    if op == "book":
        hid, room, start = a[0], a[1], a[2]
        return sql("scheduler", DECL + f"""BEGIN
 jf_api.jf_workspace_api.list_unscheduled_hearings(1, 1, v_t, v_c, v_h, v_f, v_ty, v_d, v_st, v_hv);
 FOR pg IN 1 .. 60 LOOP
   jf_api.jf_workspace_api.list_unscheduled_hearings(pg, 50, v_t, v_c, v_h, v_f, v_ty, v_d, v_st, v_hv);
   FOR i IN 1 .. v_c LOOP IF v_h(i) = {int(hid)} THEN v_dur := v_d(i); END IF; END LOOP;
   EXIT WHEN v_c = 0 OR v_dur IS NOT NULL;
 END LOOP;
 IF v_dur IS NULL THEN DBMS_OUTPUT.PUT_LINE('OUT:result=hearing {int(hid)} is not in the unscheduled list'); RETURN; END IF;
 v_s := TO_TIMESTAMP('{esc(start)}', 'YYYY-MM-DD HH24:MI');
 jf_api.jf_schedule_api.reserve_slot({int(hid)}, {int(room)}, v_s, v_s + NUMTODSINTERVAL(v_dur, 'MINUTE'), NULL, v_new);
 DBMS_OUTPUT.PUT_LINE('OUT:result=booked booking_id=' || v_new || ' minutes=' || v_dur);
END;""", commit=True)
    if op in ("move", "cancel"):
        bid, room = a[0], a[1]
        find = f"""jf_api.jf_workspace_api.list_hearing_docket(TRUNC(SYSDATE) - 3, TRUNC(SYSDATE) + 30, {int(room)}, v_c, v_h, v_b, v_f, v_ty, v_st, v_rm, v_sl, v_el, v_bv, v_hv);
 FOR i IN 1 .. v_c LOOP IF v_b(i) = {int(bid)} THEN v_ver := v_bv(i);
   v_dur := ROUND((TO_DATE(SUBSTR(v_el(i), 1, 16), 'YYYY-MM-DD HH24:MI') - TO_DATE(SUBSTR(v_sl(i), 1, 16), 'YYYY-MM-DD HH24:MI')) * 1440); END IF; END LOOP;
 IF v_ver IS NULL THEN DBMS_OUTPUT.PUT_LINE('OUT:result=booking {int(bid)} not found in the next 30 days of this room'); RETURN; END IF;"""
        if op == "move":
            start, reason = a[2], a[3]
            body = f"""BEGIN {find}
 v_s := TO_TIMESTAMP('{esc(start)}', 'YYYY-MM-DD HH24:MI');
 jf_api.jf_schedule_api.reschedule_slot({int(bid)}, v_ver, v_s, v_s + NUMTODSINTERVAL(v_dur, 'MINUTE'), '{esc(reason)}', v_new);
 DBMS_OUTPUT.PUT_LINE('OUT:result=moved new_booking_id=' || v_new);
END;"""
        else:
            reason = a[2]
            body = f"""BEGIN {find}
 jf_api.jf_schedule_api.cancel_booking({int(bid)}, v_ver, '{esc(reason)}', v_new);
 DBMS_OUTPUT.PUT_LINE('OUT:result=cancelled');
END;"""
        return sql("scheduler", DECL + body, commit=True)
    raise SystemExit(f"unknown scheduler op {op}")


def police(op, a):
    if op == "investigations":
        pg = int(a[0]) if a else 1
        return sql("police", DECL + f"""BEGIN jf_api.jf_casework_api.list_my_investigations_page({pg}, 5, v_t, v_c, v_ids, v_codes, v_names, v_types,
   v_f, v_hv, v_h, v_ty, v_bv);
 DBMS_OUTPUT.PUT_LINE('OUT:total=' || v_t || ' page={pg}');
 FOR i IN 1 .. v_c LOOP DBMS_OUTPUT.PUT_LINE('OUT:investigation_id=' || v_ids(i) || ' ref=' || v_codes(i) || ' title=' || v_names(i) || ' status=' || v_types(i) || ' report_id=' || v_h(i) || ' report_status=' || v_ty(i)); END LOOP; END;""")
    if op == "overview":
        return sql("police", f"""DECLARE v_ag VARCHAR2(200); v_s VARCHAR2(60); v_rv NUMBER; v_inv NUMBER; v_corr VARCHAR2(100); v_vid NUMBER; v_vno NUMBER; v_nar VARCHAR2(4000); v_ac NUMBER; v_sub VARCHAR2(100);
BEGIN jf_api.jf_casework_api.get_rcc_overview({int(a[0])}, v_ag, v_s, v_rv, v_inv, v_corr, v_vid, v_vno, v_nar, v_ac, v_sub);
 DBMS_OUTPUT.PUT_LINE('OUT:agency_ref=' || v_ag || ' status=' || v_s || ' version=' || v_vno || ' allegations=' || v_ac || ' submitted=' || v_sub); END;""")
    if op == "bar":
        return sql("police", f"""DECLARE s VARCHAR2(400); t VARCHAR2(400); x VARCHAR2(400); BEGIN
jf_api.jf_process_api.get_process_bar('POLICE', {int(a[0])}, s, t, x); DBMS_OUTPUT.PUT_LINE('OUT:stages=' || s); DBMS_OUTPUT.PUT_LINE('OUT:states=' || t); DBMS_OUTPUT.PUT_LINE('OUT:detail=' || x); END;""")
    raise SystemExit(f"unknown police op {op}")


def _bar(persona, ctx, key):
    return sql(persona, f"""DECLARE s VARCHAR2(400); t VARCHAR2(400); x VARCHAR2(400); BEGIN
jf_api.jf_process_api.get_process_bar('{ctx}', {int(key)}, s, t, x); DBMS_OUTPUT.PUT_LINE('OUT:stages=' || s); DBMS_OUTPUT.PUT_LINE('OUT:states=' || t); DBMS_OUTPUT.PUT_LINE('OUT:detail=' || x); END;""")


def crown(op, a):
    if op == "intake":
        pg = int(a[0]) if a else 1
        return sql("crown", f"""DECLARE v_t NUMBER; v_c NUMBER; ids jf_api.jf_types.t_num_tab; co jf_api.jf_types.t_vc2_tab; st jf_api.jf_types.t_vc2_tab; ti jf_api.jf_types.t_vc2_tab;
 rv jf_api.jf_types.t_num_tab; ra jf_api.jf_types.t_vc2_tab; ac jf_api.jf_types.t_num_tab;
BEGIN jf_api.jf_casework_api.list_intake_page({pg}, 5, v_t, v_c, ids, co, st, ti, rv, ra, ac);
 DBMS_OUTPUT.PUT_LINE('OUT:total=' || v_t || ' page={pg}');
 FOR i IN 1 .. v_c LOOP DBMS_OUTPUT.PUT_LINE('OUT:case_id=' || ids(i) || ' corr=' || co(i) || ' status=' || st(i) || ' tier=' || ti(i) || ' allegations=' || ac(i)); END LOOP; END;""")
    if op == "bar":
        return _bar("crown", "CROWN", a[0])
    raise SystemExit(f"unknown crown op {op}")


def court(op, a):
    if op == "files":
        pg = int(a[0]) if a else 1
        return sql("court", f"""DECLARE v_t NUMBER; v_c NUMBER; f jf_api.jf_types.t_num_tab; r jf_api.jf_types.t_vc2_tab; s jf_api.jf_types.t_vc2_tab; t jf_api.jf_types.t_vc2_tab;
 k jf_api.jf_types.t_num_tab; l jf_api.jf_types.t_num_tab; m jf_api.jf_types.t_num_tab; n jf_api.jf_types.t_num_tab;
BEGIN jf_api.jf_workspace_api.list_court_files_page({pg}, 5, v_t, v_c, f, r, s, t, k, l, m, n);
 DBMS_OUTPUT.PUT_LINE('OUT:total=' || v_t || ' page={pg}');
 FOR i IN 1 .. v_c LOOP DBMS_OUTPUT.PUT_LINE('OUT:court_file_id=' || f(i) || ' ref=' || r(i) || ' status=' || s(i) || ' charges=' || l(i) || ' hearings=' || m(i)); END LOOP; END;""")
    if op == "bar":
        return _bar("court", "COURT", a[0])
    raise SystemExit(f"unknown court op {op}")


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ACCOUNTS:
        print(__doc__)
        return 2
    persona, op, args = sys.argv[1], sys.argv[2], sys.argv[3:]
    t0 = time.time()
    lines, errs, out = {"scheduler": scheduler, "police": police, "crown": crown, "court": court}[persona](op, args)
    for ln in lines:
        print(ln)
    if errs:
        msg = re.search(r"(ORA-\d+[^\r\n]*)", out)
        print("ERROR " + (msg.group(1)[:200] if msg else ",".join(errs)))
    WORK.mkdir(parents=True, exist_ok=True)
    with open(WORK / f"{persona}-actions.jsonl", "a") as f:
        f.write(json.dumps({"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "persona": persona, "op": op, "args": args,
                            "errors": errs, "output": lines[:60], "seconds": round(time.time() - t0, 1)}) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
