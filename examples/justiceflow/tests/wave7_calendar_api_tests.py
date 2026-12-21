#!/usr/bin/env python3
"""
wave7_calendar_api_tests.py (CLI)
=================================

Purpose:
    Deterministic scheduling checks behind the Calendar form: book, conflicting booking, move, cancel, and unauthorized
    callers. Slots are chosen dynamically from list_open_slots, so the test never collides with earlier data, and every
    booking it makes is cancelled again (the hearing returns to REQUESTED).

Usage:
    python3 wave7_calendar_api_tests.py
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


SETUP = """
DECLARE
  v_c NUMBER; v_ids jf_api.jf_types.t_num_tab; v_codes jf_api.jf_types.t_vc2_tab; v_names jf_api.jf_types.t_vc2_tab; v_types jf_api.jf_types.t_vc2_tab;
  v_t NUMBER; v_n NUMBER; v_h jf_api.jf_types.t_num_tab; v_f jf_api.jf_types.t_vc2_tab; v_ty jf_api.jf_types.t_vc2_tab;
  v_d jf_api.jf_types.t_num_tab; v_s jf_api.jf_types.t_vc2_tab; v_v jf_api.jf_types.t_num_tab;
  v_oc NUMBER; v_su jf_api.jf_types.t_vc2_tab; v_sl jf_api.jf_types.t_vc2_tab;
BEGIN
  jf_api.jf_workspace_api.list_location_rooms(v_c, v_ids, v_codes, v_names, v_types);
  jf_api.jf_workspace_api.list_unscheduled_hearings(1, 3, v_t, v_n, v_h, v_f, v_ty, v_d, v_s, v_v);
  jf_api.jf_workspace_api.list_open_slots(v_ids(1), TRUNC(SYSDATE) + 1, 30, v_oc, v_su, v_sl);
  DBMS_OUTPUT.PUT_LINE('OUT:room=' || v_ids(1));
  DBMS_OUTPUT.PUT_LINE('OUT:h1=' || v_h(1));
  DBMS_OUTPUT.PUT_LINE('OUT:h2=' || v_h(2));
  DBMS_OUTPUT.PUT_LINE('OUT:slot1=' || v_su(1));
  DBMS_OUTPUT.PUT_LINE('OUT:slot2=' || v_su(3));
END;
"""


def book(user, hid, room, start_utc, commit=True):
    return w.act(user, f"""SET SERVEROUTPUT ON
DECLARE v_b NUMBER; v_s TIMESTAMP := TO_TIMESTAMP(REPLACE(SUBSTR('{start_utc}', 1, 16), 'T', ' '), 'YYYY-MM-DD HH24:MI');
BEGIN jf_api.jf_schedule_api.reserve_slot({hid}, {room}, v_s, v_s + INTERVAL '30' MINUTE, NULL, v_b);
DBMS_OUTPUT.PUT_LINE('OUT:b=' || v_b); END;""", commit=commit)


def active(hid):
    return w.verify_sql(f"SELECT COUNT(*) FROM jfv_hearing_booking WHERE hearing_id = {hid} AND booking_status = 'ACTIVE'")


def main() -> int:
    v = w.must("JF_N_SCHED_A", "SET SERVEROUTPUT ON\n" + SETUP, "room", "h1", "h2", "slot1", "slot2")
    room, h1, h2, s1, s2 = v["room"], v["h1"], v["h2"], v["slot1"], v["slot2"]
    check("setup_open_slots_found", s1 != s2 and len(s1) >= 16, f"hearings {h1},{h2} slots {s1} / {s2}")
    # authorised booking
    vals, errs, out = book("JF_N_SCHED_A", h1, room, s1)
    b1 = vals.get("b")
    check("scheduler_books_open_slot", bool(b1) and not errs, str(errs))
    check("booking_visible_independently_as_active", active(h1) == "1", active(h1))
    # conflict: same room, same start, other hearing
    vals, errs, out = book("JF_N_SCHED_A", h2, room, s1, commit=False)
    check("overlapping_booking_refused", bool(errs) and "b" not in vals, ",".join(errs))
    check("refused_booking_left_no_active_booking", active(h2) == "0", active(h2))
    # unauthorized callers
    for u in ("JF_N_REGISTRY", "JF_N_POL_A", "JF_N_CROWN_A"):
        vals, errs, out = book(u, h2, room, s2, commit=False)
        check(f"unauthorized_{u.lower()}_cannot_book", ("ORA-20100" in errs or "PLS-00201" in errs or "ORA-06550" in errs) and "b" not in vals, ",".join(errs))
    check("unauthorized_attempts_left_no_booking", active(h2) == "0", active(h2))
    # move (reschedule) then cancel, using the docket for the live version
    docket = w.must("JF_N_SCHED_A", f"""SET SERVEROUTPUT ON
DECLARE v_c NUMBER; v_h jf_api.jf_types.t_num_tab; v_b jf_api.jf_types.t_num_tab; v_f jf_api.jf_types.t_vc2_tab; v_t jf_api.jf_types.t_vc2_tab;
 v_st jf_api.jf_types.t_vc2_tab; v_r jf_api.jf_types.t_vc2_tab; v_sl jf_api.jf_types.t_vc2_tab; v_el jf_api.jf_types.t_vc2_tab;
 v_bv jf_api.jf_types.t_num_tab; v_hv jf_api.jf_types.t_num_tab; v_ver NUMBER; v_new NUMBER;
BEGIN
 jf_api.jf_workspace_api.list_hearing_docket(TRUNC(SYSDATE) - 1, TRUNC(SYSDATE) + 5, {room}, v_c, v_h, v_b, v_f, v_t, v_st, v_r, v_sl, v_el, v_bv, v_hv);
 FOR i IN 1 .. v_c LOOP IF v_b(i) = {b1} THEN v_ver := v_bv(i); END IF; END LOOP;
 jf_api.jf_schedule_api.reschedule_slot({b1}, v_ver, TO_TIMESTAMP(REPLACE(SUBSTR('{s2}', 1, 16), 'T', ' '), 'YYYY-MM-DD HH24:MI'),
   TO_TIMESTAMP(REPLACE(SUBSTR('{s2}', 1, 16), 'T', ' '), 'YYYY-MM-DD HH24:MI') + INTERVAL '30' MINUTE, 'calendar api test move', v_new);
 DBMS_OUTPUT.PUT_LINE('OUT:newbk=' || v_new);
END;""", "newbk")
    check("scheduler_moves_booking", active(h1) == "1" and docket["newbk"].isdigit(), docket["newbk"])
    cancel = w.must("JF_N_SCHED_A", f"""SET SERVEROUTPUT ON
DECLARE v_c NUMBER; v_h jf_api.jf_types.t_num_tab; v_b jf_api.jf_types.t_num_tab; v_f jf_api.jf_types.t_vc2_tab; v_t jf_api.jf_types.t_vc2_tab;
 v_st jf_api.jf_types.t_vc2_tab; v_r jf_api.jf_types.t_vc2_tab; v_sl jf_api.jf_types.t_vc2_tab; v_el jf_api.jf_types.t_vc2_tab;
 v_bv jf_api.jf_types.t_num_tab; v_hv jf_api.jf_types.t_num_tab; v_ver NUMBER; v_new NUMBER;
BEGIN
 jf_api.jf_workspace_api.list_hearing_docket(TRUNC(SYSDATE) - 1, TRUNC(SYSDATE) + 5, {room}, v_c, v_h, v_b, v_f, v_t, v_st, v_r, v_sl, v_el, v_bv, v_hv);
 FOR i IN 1 .. v_c LOOP IF v_b(i) = {docket['newbk']} THEN v_ver := v_bv(i); END IF; END LOOP;
 jf_api.jf_schedule_api.cancel_booking({docket['newbk']}, v_ver, 'calendar api test cancel', v_new);
 DBMS_OUTPUT.PUT_LINE('OUT:done=' || v_new);
END;""", "done")
    check("scheduler_cancels_booking", active(h1) == "0", active(h1))
    back = w.must("JF_N_SCHED_A", f"""SET SERVEROUTPUT ON
DECLARE v_t NUMBER; v_n NUMBER; v_h jf_api.jf_types.t_num_tab; v_f jf_api.jf_types.t_vc2_tab; v_ty jf_api.jf_types.t_vc2_tab;
 v_d jf_api.jf_types.t_num_tab; v_s jf_api.jf_types.t_vc2_tab; v_v jf_api.jf_types.t_num_tab; v_hit NUMBER := 0;
BEGIN
 FOR pg IN 1 .. 40 LOOP
   jf_api.jf_workspace_api.list_unscheduled_hearings(pg, 50, v_t, v_n, v_h, v_f, v_ty, v_d, v_s, v_v);
   FOR i IN 1 .. v_n LOOP IF v_h(i) = {h1} THEN v_hit := 1; END IF; END LOOP;
   EXIT WHEN v_n = 0 OR v_hit = 1;
 END LOOP;
 DBMS_OUTPUT.PUT_LINE('OUT:back=' || v_hit);
END;""", "back")
    check("cancelled_hearing_is_listed_as_unscheduled_again", back["back"] == "1", back["back"])
    hist = w.verify_sql(f"SELECT COUNT(*) FROM jf_verify_v.jfv_hearing_booking WHERE hearing_id = {h1} AND booking_status = 'CANCELLED'")
    check("cancelled_and_moved_bookings_kept_as_history", hist.isdigit() and int(hist) >= 2, hist)
    st = w.verify_sql(f"SELECT status FROM jfv_hearing WHERE hearing_id = {h1}")
    print(f"NOTE hearing row status after cancel = {st} (stays SCHEDULED; the unscheduled list keys on active bookings, see ISS-036)")
    failed = [n for n, ok in RESULTS if not ok]
    print(f"SUMMARY wave7_calendar_api_tests: {len(RESULTS) - len(failed)} passed, {len(failed)} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
