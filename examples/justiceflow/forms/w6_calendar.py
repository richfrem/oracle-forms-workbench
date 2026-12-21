#!/usr/bin/env python3
"""
w6_calendar.py (module)
=======================

Purpose:
    Wave 6 workspace JF_CALENDAR (screen code SCHEDULER, file jf_calendar_fmb.xml) for the scheduler.
    Native first: everything can be done with native lists, buttons and the keyboard. The JfSchedulerCalendar
    bean is an extra picture of the same data, never the only way to act.

    On screen:
      - Room list (list_location_rooms; "All rooms" first), day navigation (previous week, previous day, Today,
        next day, next week) and the day with its time zone label (court location zone).
      - Hearings in view (list_hearing_docket, filled for the day and room; this list is the fallback and the
        keyboard path), Unscheduled hearings (list_unscheduled_hearings, paged), Open times for the selected
        room and day and the length of the selected hearing (list_open_slots, a native list).
      - Actions: Book selected time (reserve_slot), Move to selected time (reschedule_slot, reason mandatory),
        Cancel booking (cancel_booking, reason mandatory).
      - The bean shows the same bookings as lanes (one lane per room). A click or key selection on the bean only
        selects a booking: the form looks the booking id up in its own Hearings in view list and the API decides
        everything else. Unknown or malformed events are ignored and the status line says so.

Transaction choice (whole form):
    Each action is a single step, so a successful API call is saved immediately with FORMS_DDL('COMMIT')
    inside COMMIT_NOW. There are no Save / Discard buttons.

Not supported (copy to docs):
    - Recurring hearings (no recurrence rules; each hearing is booked on its own).
    - Multi-day hearings (a booking is one start and one end inside a single day; open times come from a
      30-minute grid inside one local day).
    - Moving a booking to another room (reschedule_slot keeps the booking in its room: cancel and book again).
    - More than one resource per booking (only the primary room is shown), drag and drop, and week or month grids.
    - Times in any zone other than the court location zone: the API returns local strings with the zone
      abbreviation; the form never converts them.
    - "Today" is the Forms server date (SYSDATE); near midnight it can differ from the court location date.

Security:
    Role, identity and location come from the database. Nothing is hidden or disabled for security; every
    action is attempted through the API, which refuses with the uniform ORA-20100 ("Restricted" in the pill).
    Open times are a hint: reserve_slot / reschedule_slot decide, and conflict or refusal text is shown plainly.

Key Input Dependencies:
    w6_registry.py (shared helpers), w6_common.py, jf_common.pld, JF_API.JF_SCHEDULE_API (sql/08),
    JF_API.JF_WORKSPACE_API (WO-6A), components/scheduler_calendar (jf.components.JfSchedulerCalendar).

Usage Examples:
    python3 examples/justiceflow/forms/generate_wave6_forms.py --theme "$W/theme/bcds_theme_olb.xml" \
        --out "$W/scratch-f1" --only w6_calendar

Index:
    build
"""

import sys
from pathlib import Path
from typing import List

sys.path.insert(0, str(Path(__file__).resolve().parent))
from w6_common import (  # noqa: E402
    C_BG, C_MUTED, C_NAVY, C_WHITE, MAIN_W, MAIN_X, ET,
    bean_item, card_rect, default_menu_triggers, display_item, el, finish_shell, make_shell, program_unit, push_button,
    section_card, text_item, trigger,
)
from w6_registry import (  # noqa: E402
    HEAD_Y, LIST_PITCH, PRIMARY, PU_COMMIT_NOW, PU_LBL, PU_SHOW_ERR, PU_TYPE_LBL, fill_block, hidden_item,
    list_block, pager_buttons, poplist, tlist,
)

FORM_FILE = "jf_calendar_fmb.xml"

BEAN_CLASS = "jf.components.JfSchedulerCalendar"
TOP_Y = 146           # toolbar card
MID_Y = 216           # middle row
BEAN_X = MAIN_X
BEAN_W = 700                      # the calendar is the main working surface (left, large)
RX = MAIN_X + BEAN_W + 8          # right column: hearings lists
RW = MAIN_W - BEAN_W - 8
MID_H = 318
ACT_Y = MID_Y + MID_H + 8       # actions card (534 .. 630)
ACT_H = 96
DOCKET_ROWS = 5
UNSCH_ROWS = 4
SLOT_DOC_H = HEAD_Y + DOCKET_ROWS * LIST_PITCH + 8      # 170
UNSCH_Y = MID_Y + SLOT_DOC_H + 8
UNSCH_H = MID_Y + MID_H - UNSCH_Y


def build(theme_vas: List[ET.Element]) -> ET.Element:
    module, form, ctl = make_shell(
        "JF_CALENDAR", "JusticeFlow - Calendar", "Workspaces / Calendar", "Calendar",
        "Book, move and cancel hearings", nav_index=0)
    cv = el(form, "Canvas", Name="CV", CanvasType="Content", WindowName="WIN", Width=1400, Height=680,
            ViewportWidth=1400, ViewportHeight=680, VisualAttributeName="BCDS_VA_CANVAS", BackColor=C_BG)

    # program state (no canvas)
    hidden_item(ctl, "BUSY", "Char", 1, "N")
    hidden_item(ctl, "CTX", "Char", 1, "U")
    hidden_item(ctl, "DAY", "Char", 10)
    hidden_item(ctl, "TZ_LABEL", "Char", 20, "court local time")
    hidden_item(ctl, "LANES_TXT", "Char", 400)
    hidden_item(ctl, "PAGE_NO_U", "Number", 6, "1")
    hidden_item(ctl, "SEL_DUR", "Number", 6)
    hidden_item(ctl, "SEL_BKID", "Number", 12)
    hidden_item(ctl, "BOOKINGS_TXT", "Char", 32000)
    hidden_item(ctl, "CHOSE_MIN", "Number", 6)
    hidden_item(ctl, "OPEN_INFO", "Char", 200)

    # ---- toolbar: room, day navigation, day label ----------------------------------------------
    card_rect(cv, "R_TOP", MAIN_X, TOP_Y, MAIN_W, 62)
    room = poplist(ctl, "ROOM", MAIN_X + 16, TOP_Y + 28, 210, "Room", [("All rooms", "0")], init="0", h=26)
    trigger(room, "WHEN-LIST-CHANGED", "load_docket;")
    nav = [("BTN_PREV_WEEK", "Previous week", 104, "move_day(-7);"), ("BTN_PREV_DAY", "Previous day", 96, "move_day(-1);"),
           ("BTN_TODAY", "Today", 64, "go_today;"), ("BTN_NEXT_DAY", "Next day", 80, "move_day(1);"),
           ("BTN_NEXT_WEEK", "Next week", 92, "move_day(7);")]
    x = MAIN_X + 240
    for name, label, w, code in nav:
        push_button(ctl, name, label, x, TOP_Y + 28, w=w, h=26, role="SECONDARY", code=code)
        x += w + 8
    display_item(ctl, "DAY_LABEL", x + 4, TOP_Y + 28, MAIN_X + MAIN_W - 16 - (x + 4), h=26, length=120, prompt="Day",
                 BackColor=C_WHITE, ForegroundColor=C_NAVY)

    # ---- Hearings in view ----------------------------------------------------------------------
    section_card(cv, "R_DOCKET", "Hearings in view", RX, MID_Y, RW, SLOT_DOC_H)
    list_block(form, "DOCKET", DOCKET_ROWS, [
        ("FILE_REF", "Court file", 16, 124, 80),
        ("HTYPE", "Hearing", 144, 112, 40),
        ("STATUS", "Status", 260, 84, 30),
        ("STARTS", "Starts", 348, 72, 30),
    ], RX, MID_Y + HEAD_Y, "CV",
        hidden=[("HEARING_ID",), ("BOOKING_ID",), ("BOOKING_VER",), ("HEARING_VER",),
                ("START_FULL", "Char", 40), ("END_FULL", "Char", 40), ("ROOM_NAME", "Char", 60),
                ("ENDS", "Char", 10)],
        on_select="on_docket_select('Y');")

    # ---- Unscheduled hearings ------------------------------------------------------------------
    section_card(cv, "R_UNSCH", "Unscheduled", RX, UNSCH_Y, RW, UNSCH_H)
    pager_buttons(ctl, "U", "load_unsch", "PAGE_NO_U", "PAGE_INFO_U", RX + RW - 16, UNSCH_Y + 4, "CV",
                  info_w=100, with_refresh=False)
    list_block(form, "UNSCH", UNSCH_ROWS, [
        ("FILE_REF", "Court file", 16, 150, 80),
        ("HTYPE", "Hearing", 170, 100, 40),
        ("DURATION", "Min", 274, 40, 6, "Number"),
        ("STATUS", "Status", 318, 100, 30),
    ], RX, UNSCH_Y + HEAD_Y, "CV", hidden=[("HEARING_ID",), ("HEARING_VER",)],
        on_select="on_unsch_select('Y');")

    # Open times: the calendar replaces the visible list; the list is kept as the (non-displayed) set of legal starts
    slots = el(ctl, "Item", Name="OPEN_SLOT", ItemType="List Item", ListStyle="Tlist", DataType="Char", MaximumLength=60)
    el(slots, "ListItemElement", Index="1", Name="-", Value="-")

    # ---- Calendar bean (extra picture; the lists above are the fallback) -----------------------
    section_card(cv, "R_BEAN", "Day calendar - click an open time to choose it", BEAN_X, MID_Y, BEAN_W, MID_H)
    bean_item(ctl, "CAL", BEAN_CLASS, BEAN_X + 8, MID_Y + 32, BEAN_W - 16, MID_H - 40, code="""
        DECLARE
          v_params ParamList;
          v_type   NUMBER;
          v_id     VARCHAR2(60);
          v_lane   VARCHAR2(120);
          v_val    VARCHAR2(40);
          v_min    VARCHAR2(20);
        BEGIN
          v_params := GET_PARAMETER_LIST(:SYSTEM.CUSTOM_ITEM_EVENT_PARAMETERS);
          IF :SYSTEM.CUSTOM_ITEM_EVENT = 'BOOKING_SELECTED' THEN
            GET_PARAMETER_ATTR(v_params, 'BOOKING_ID', v_type, v_id);
            pick_booking(TO_NUMBER(v_id));
          ELSIF :SYSTEM.CUSTOM_ITEM_EVENT = 'SLOT_SELECTED' THEN
            GET_PARAMETER_ATTR(v_params, 'LANE', v_type, v_lane);
            GET_PARAMETER_ATTR(v_params, 'START_MIN', v_type, v_min);
            v_val := find_room(v_lane);
            IF v_val IS NULL THEN
              jf_common.set_status('Ignored a calendar click on an unknown room.');
            ELSE
              IF v_val <> NVL(:CTL.ROOM, '0') THEN
                :CTL.ROOM := v_val;
                load_docket;
              END IF;
              pick_time(TO_NUMBER(v_min));
            END IF;
          ELSE
            jf_common.set_status('Ignored an unrecognised calendar event.');
          END IF;
        EXCEPTION
          WHEN OTHERS THEN
            jf_common.set_status('Ignored a calendar event that could not be read.');
        END;
        """)

    # ---- Actions -------------------------------------------------------------------------------
    card_rect(cv, "R_ACT", MAIN_X, ACT_Y, MAIN_W, ACT_H)
    display_item(ctl, "SEL_BK_TXT", MAIN_X + 16, ACT_Y + 24, 372, h=22, length=200, prompt="Booking selected in Hearings in view",
                 BackColor=C_WHITE, ForegroundColor=C_NAVY)
    display_item(ctl, "SEL_HR_TXT", MAIN_X + 400, ACT_Y + 24, 300, h=22, length=200, prompt="Hearing selected in Unscheduled hearings",
                 BackColor=C_WHITE, ForegroundColor=C_NAVY)
    text_item(ctl, "REASON", MAIN_X + 712, ACT_Y + 24, 424, "Reason (required to move or cancel)", length=400, h=22)
    display_item(ctl, "CHOSEN_TXT", MAIN_X + 16, ACT_Y + 66, 372, h=22, length=60, prompt="Time chosen on the calendar (court local time)",
                 BackColor=C_WHITE, ForegroundColor=C_NAVY)
    push_button(ctl, "BTN_PRIMARY", "Book selected time", MAIN_X + MAIN_W - 16 - 160 - 8 - 190 - 8 - 176, ACT_Y + 58,
                w=176, h=30, role="PRIMARY", **PRIMARY, code="do_book;")
    push_button(ctl, "BTN_MOVE", "Move to selected time", MAIN_X + MAIN_W - 16 - 160 - 8 - 190, ACT_Y + 58,
                w=190, h=30, role="SECONDARY", code="do_move;")
    push_button(ctl, "BTN_CANCEL", "Cancel booking", MAIN_X + MAIN_W - 16 - 160, ACT_Y + 58, w=160, h=30,
                role="SECONDARY", code="do_cancel;")

    # ---- PL/SQL (callee before caller) ---------------------------------------------------------
    program_unit(form, "LBL", PU_LBL)
    program_unit(form, "TYPE_LBL", PU_TYPE_LBL)
    program_unit(form, "SHOW_ERR", PU_SHOW_ERR)
    program_unit(form, "COMMIT_NOW", PU_COMMIT_NOW)

    program_unit(form, "SHORT_ROOM", """
        FUNCTION short_room(p_name IN VARCHAR2) RETURN VARCHAR2 IS
          v_pos NUMBER := INSTR(p_name, 'Room ');
        BEGIN
          IF v_pos > 1 THEN
            RETURN SUBSTR(p_name, v_pos, 14);
          END IF;
          RETURN SUBSTR(p_name, 1, 14);
        END short_room;
        """)

    program_unit(form, "ROOM_LANE", """
        FUNCTION room_lane RETURN VARCHAR2 IS
          v_n NUMBER := GET_LIST_ELEMENT_COUNT('CTL.ROOM');
        BEGIN
          FOR k IN 1 .. v_n LOOP
            IF GET_LIST_ELEMENT_VALUE('CTL.ROOM', k) = :CTL.ROOM THEN
              RETURN SUBSTR(REPLACE(REPLACE(short_room(GET_LIST_ELEMENT_LABEL('CTL.ROOM', k)), '|', ' '), '~', ' '), 1, 60);
            END IF;
          END LOOP;
          RETURN :CTL.LANES_TXT;
        END room_lane;
        """)

    program_unit(form, "LANE_OF", """
        FUNCTION lane_of(p_rooms IN VARCHAR2) RETURN NUMBER IS
          v_rest VARCHAR2(500) := p_rooms || ',';
          v_el   VARCHAR2(200);
          v_p    NUMBER;
          v_all  VARCHAR2(500) := '|' || :CTL.LANES_TXT || '|';
          v_pos  NUMBER;
          v_sub  VARCHAR2(500);
        BEGIN
          IF NVL(TO_NUMBER(:CTL.ROOM), 0) <> 0 THEN
            RETURN 0;   -- single-room view: one wide lane
          END IF;
          WHILE v_rest IS NOT NULL LOOP
            v_p := INSTR(v_rest, ',');
            v_el := short_room(TRIM(SUBSTR(v_rest, 1, v_p - 1)));
            v_rest := SUBSTR(v_rest, v_p + 1);
            IF v_el IS NOT NULL THEN
              v_pos := INSTR(v_all, '|' || REPLACE(REPLACE(v_el, '|', ' '), '~', ' ') || '|');
              IF v_pos > 0 THEN
                v_sub := SUBSTR(v_all, 1, v_pos - 1);
                RETURN NVL(LENGTH(v_sub), 0) - NVL(LENGTH(REPLACE(v_sub, '|', '')), 0);
              END IF;
            END IF;
          END LOOP;
          RETURN -1;
        END lane_of;
        """)

    program_unit(form, "FIND_ROOM", """
        FUNCTION find_room(p_name IN VARCHAR2) RETURN VARCHAR2 IS
          v_n NUMBER := GET_LIST_ELEMENT_COUNT('CTL.ROOM');
        BEGIN
          IF p_name IS NULL THEN
            RETURN NULL;
          END IF;
          FOR k IN 1 .. v_n LOOP
            IF short_room(GET_LIST_ELEMENT_LABEL('CTL.ROOM', k)) = p_name AND GET_LIST_ELEMENT_VALUE('CTL.ROOM', k) <> '0' THEN
              RETURN GET_LIST_ELEMENT_VALUE('CTL.ROOM', k);
            END IF;
          END LOOP;
          RETURN NULL;
        END find_room;
        """)

    program_unit(form, "SHOW_DAY", """
        PROCEDURE show_day IS
        BEGIN
          :CTL.DAY_LABEL := TO_CHAR(TO_DATE(:CTL.DAY, 'YYYY-MM-DD'), 'FMDay YYYY-MM-DD')
                            || ' - times in ' || :CTL.TZ_LABEL;
        END show_day;
        """)

    program_unit(form, "SET_BEAN", """
        PROCEDURE set_bean(p_bookings IN VARCHAR2) IS
          v_lanes VARCHAR2(400) := :CTL.LANES_TXT;
        BEGIN
          :CTL.BOOKINGS_TXT := p_bookings;
          :CTL.CHOSE_MIN := NULL;
          IF NVL(TO_NUMBER(:CTL.ROOM), 0) <> 0 THEN
            v_lanes := room_lane;
          END IF;
          SET_CUSTOM_PROPERTY('CTL.CAL', 1, 'TITLE', 'Hearings');
          SET_CUSTOM_PROPERTY('CTL.CAL', 1, 'DATE_RANGE', TO_CHAR(TO_DATE(:CTL.DAY, 'YYYY-MM-DD'), 'FMDy YYYY-MM-DD'));
          SET_CUSTOM_PROPERTY('CTL.CAL', 1, 'TIMEZONE', :CTL.TZ_LABEL);
          SET_CUSTOM_PROPERTY('CTL.CAL', 1, 'FONT_SIZE', '11');
          SET_CUSTOM_PROPERTY('CTL.CAL', 1, 'LANES', v_lanes);
          SET_CUSTOM_PROPERTY('CTL.CAL', 1, 'BOOKINGS', p_bookings);
          SET_CUSTOM_PROPERTY('CTL.CAL', 1, 'SELECTED_ID', TO_CHAR(:CTL.SEL_BKID));
          jf_common.trace_line('CALENDAR_BEAN lanes=' || SUBSTR(:CTL.LANES_TXT, 1, 120)
                               || ' bookings=' || SUBSTR(p_bookings, 1, 160));
        EXCEPTION
          WHEN OTHERS THEN
            jf_common.trace_line('CALENDAR_BEAN_UNAVAILABLE');
        END set_bean;
        """)

    program_unit(form, "REFRESH_MARKER", """
        PROCEDURE refresh_marker IS
          v_b VARCHAR2(32000) := :CTL.BOOKINGS_TXT;
        BEGIN
          IF :CTL.CHOSE_MIN IS NOT NULL AND NVL(TO_NUMBER(:CTL.ROOM), 0) <> 0 THEN
            IF v_b IS NOT NULL THEN
              v_b := v_b || '|';
            END IF;
            v_b := v_b || 'SEL~0~' || TO_CHAR(:CTL.CHOSE_MIN) || '~' || TO_CHAR(:CTL.CHOSE_MIN + NVL(:CTL.SEL_DUR, 30))
                   || '~proposed~Chosen time';
          END IF;
          SET_CUSTOM_PROPERTY('CTL.CAL', 1, 'BOOKINGS', v_b);
        EXCEPTION
          WHEN OTHERS THEN
            NULL;
        END refresh_marker;
        """)

    program_unit(form, "LOAD_OPEN", """
        PROCEDURE load_open IS
          v_cnt  NUMBER := 0;
          v_su   jf_api.jf_types.t_vc2_tab;
          v_sl   jf_api.jf_types.t_vc2_tab;
          v_room NUMBER := NVL(TO_NUMBER(:CTL.ROOM), 0);
        BEGIN
          CLEAR_LIST('CTL.OPEN_SLOT');
          :CTL.CHOSEN_TXT := NULL;
          :CTL.CHOSE_MIN := NULL;
          refresh_marker;
          IF v_room = 0 THEN
            :CTL.OPEN_INFO := 'Choose a room first.';
            RETURN;
          END IF;
          IF :CTL.SEL_DUR IS NULL THEN
            :CTL.OPEN_INFO := 'Select a hearing first.';
            RETURN;
          END IF;
          jf_api.jf_workspace_api.list_open_slots(v_room, TO_DATE(:CTL.DAY, 'YYYY-MM-DD'), :CTL.SEL_DUR,
                                                  v_cnt, v_su, v_sl);
          FOR i IN 1 .. v_cnt LOOP
            ADD_LIST_ELEMENT('CTL.OPEN_SLOT', i, SUBSTR(v_sl(i), 12), v_su(i));
          END LOOP;
          IF v_cnt = 0 THEN
            :CTL.OPEN_INFO := 'No open times that day.';
          ELSE
            :CTL.OPEN_INFO := TO_CHAR(v_cnt) || ' times fit ' || TO_CHAR(:CTL.SEL_DUR) || ' min.';
          END IF;
        EXCEPTION
          WHEN OTHERS THEN
            show_err(SQLCODE, SQLERRM);
        END load_open;
        """)

    program_unit(form, "ON_SLOT_PICK", """
        PROCEDURE on_slot_pick IS
          v_n NUMBER := GET_LIST_ELEMENT_COUNT('CTL.OPEN_SLOT');
        BEGIN
          :CTL.CHOSEN_TXT := NULL;
          FOR k IN 1 .. v_n LOOP
            IF GET_LIST_ELEMENT_VALUE('CTL.OPEN_SLOT', k) = :CTL.OPEN_SLOT THEN
              :CTL.CHOSEN_TXT := :CTL.DAY || ' ' || GET_LIST_ELEMENT_LABEL('CTL.OPEN_SLOT', k);
              EXIT;
            END IF;
          END LOOP;
        END on_slot_pick;
        """)

    program_unit(form, "PICK_TIME", """
        PROCEDURE pick_time(p_min IN NUMBER) IS
          v_lbl   VARCHAR2(5) := TO_CHAR(TRUNC(p_min / 60), 'FM00') || ':' || TO_CHAR(MOD(p_min, 60), 'FM00');
          v_n     NUMBER;
          v_found BOOLEAN := FALSE;
        BEGIN
          IF NOT jf_common.has_role('JFR_SCHED') THEN
            jf_common.trace_line('CALENDAR_VIEW_ONLY');
            jf_common.set_status('You can view the calendar. Booking, moving and cancelling need the Scheduler role.');
            RETURN;
          END IF;
          IF NVL(TO_NUMBER(:CTL.ROOM), 0) = 0 THEN
            jf_common.set_status('Choose a room first.');
            RETURN;
          END IF;
          IF :CTL.SEL_DUR IS NULL THEN
            jf_common.set_status('First select a hearing in Unscheduled hearings (or a booking to move), then click a time.');
            RETURN;
          END IF;
          load_open;
          v_n := GET_LIST_ELEMENT_COUNT('CTL.OPEN_SLOT');
          FOR k IN 1 .. v_n LOOP
            IF SUBSTR(GET_LIST_ELEMENT_LABEL('CTL.OPEN_SLOT', k), 1, 5) = v_lbl THEN
              :CTL.OPEN_SLOT := GET_LIST_ELEMENT_VALUE('CTL.OPEN_SLOT', k);
              on_slot_pick;
              :CTL.CHOSE_MIN := p_min;
              v_found := TRUE;
              EXIT;
            END IF;
          END LOOP;
          refresh_marker;
          IF v_found THEN
            jf_common.trace_line('CALENDAR_TIME_CHOSEN ' || :CTL.CHOSEN_TXT);
            jf_common.set_status('Time chosen: ' || :CTL.CHOSEN_TXT || '. Press Book selected time (or Move).');
          ELSE
            jf_common.trace_line('CALENDAR_TIME_NOT_OPEN ' || v_lbl);
            jf_common.set_status('That time is not open for a ' || TO_CHAR(:CTL.SEL_DUR) || ' minute hearing in this room.');
          END IF;
        EXCEPTION
          WHEN OTHERS THEN
            show_err(SQLCODE, SQLERRM);
        END pick_time;
        """)

    program_unit(form, "ON_DOCKET_SELECT", """
        PROCEDURE on_docket_select(p_user IN VARCHAR2) IS
          v_val VARCHAR2(40);
          v_dur NUMBER;
        BEGIN
          IF p_user = 'Y' THEN
            :CTL.CTX := 'D';
          END IF;
          IF :DOCKET.BOOKING_ID IS NULL THEN
            :CTL.SEL_BKID  := NULL;
            :CTL.SEL_BK_TXT := NULL;
          ELSE
            :CTL.SEL_BKID  := :DOCKET.BOOKING_ID;
            :CTL.SEL_BK_TXT := :DOCKET.FILE_REF || ' - ' || :DOCKET.HTYPE || ' - ' || :DOCKET.ROOM_NAME
                               || ' - ' || :DOCKET.STARTS;
            BEGIN
              SET_CUSTOM_PROPERTY('CTL.CAL', 1, 'SELECTED_ID', TO_CHAR(:DOCKET.BOOKING_ID));
            EXCEPTION
              WHEN OTHERS THEN
                NULL;
            END;
            IF :CTL.CTX = 'D' THEN
              v_dur := ROUND((TO_DATE(SUBSTR(:DOCKET.END_FULL, 1, 16), 'YYYY-MM-DD HH24:MI')
                              - TO_DATE(SUBSTR(:DOCKET.START_FULL, 1, 16), 'YYYY-MM-DD HH24:MI')) * 1440);
              :CTL.SEL_DUR := v_dur;
              v_val := find_room(:DOCKET.ROOM_NAME);
              IF v_val IS NOT NULL THEN
                :CTL.ROOM := v_val;
              END IF;
            END IF;
          END IF;
          IF :CTL.CTX = 'D' THEN
            load_open;
          END IF;
        EXCEPTION
          WHEN OTHERS THEN
            show_err(SQLCODE, SQLERRM);
        END on_docket_select;
        """)

    program_unit(form, "ON_UNSCH_SELECT", """
        PROCEDURE on_unsch_select(p_user IN VARCHAR2) IS
        BEGIN
          IF p_user = 'Y' THEN
            :CTL.CTX := 'U';
          END IF;
          IF :UNSCH.HEARING_ID IS NULL THEN
            :CTL.SEL_HR_TXT := NULL;
          ELSE
            :CTL.SEL_HR_TXT := :UNSCH.FILE_REF || ' - ' || :UNSCH.HTYPE || ' - ' || TO_CHAR(:UNSCH.DURATION) || ' min';
            IF :CTL.CTX = 'U' THEN
              :CTL.SEL_DUR := :UNSCH.DURATION;
            END IF;
          END IF;
          IF :CTL.CTX = 'U' THEN
            load_open;
          END IF;
        EXCEPTION
          WHEN OTHERS THEN
            show_err(SQLCODE, SQLERRM);
        END on_unsch_select;
        """)

    program_unit(form, "LOAD_ROOMS", """
        PROCEDURE load_rooms IS
          v_cnt   NUMBER := 0;
          v_ids   jf_api.jf_types.t_num_tab;
          v_codes jf_api.jf_types.t_vc2_tab;
          v_names jf_api.jf_types.t_vc2_tab;
          v_types jf_api.jf_types.t_vc2_tab;
          v_lanes VARCHAR2(400);
        BEGIN
          jf_api.jf_workspace_api.list_location_rooms(v_cnt, v_ids, v_codes, v_names, v_types);
          CLEAR_LIST('CTL.ROOM');
          ADD_LIST_ELEMENT('CTL.ROOM', 1, 'All rooms', '0');
          FOR i IN 1 .. v_cnt LOOP
            ADD_LIST_ELEMENT('CTL.ROOM', i + 1, SUBSTR(v_names(i), 1, 60), TO_CHAR(v_ids(i)));
            IF i > 1 THEN
              v_lanes := v_lanes || '|';
            END IF;
            v_lanes := v_lanes || SUBSTR(REPLACE(REPLACE(short_room(v_names(i)), '|', ' '), '~', ' '), 1, 60);
          END LOOP;
          :CTL.LANES_TXT := v_lanes;
          IF v_cnt > 0 THEN
            :CTL.ROOM := TO_CHAR(v_ids(1));   -- start in one room so the calendar is immediately usable
          ELSE
            :CTL.ROOM := '0';
          END IF;
        EXCEPTION
          WHEN OTHERS THEN
            show_err(SQLCODE, SQLERRM);
        END load_rooms;
        """)

    bean_loop = """
          FOR i IN 1 .. v_cnt LOOP
            IF LENGTH(v_sl(i)) > 17 THEN
              :CTL.TZ_LABEL := TRIM(SUBSTR(v_sl(i), 17));
              EXIT;
            END IF;
          END LOOP;
          show_day;
          on_docket_select('N');
          IF NVL(:CTL.CTX, 'U') <> 'D' THEN
            load_open;
          END IF;
          v_b := NULL;
          v_nb := 0;
          FOR i IN 1 .. v_cnt LOOP
            IF SUBSTR(v_sl(i), 1, 10) = :CTL.DAY AND v_nb < 100 THEN
              v_ln := lane_of(v_rm(i));
              IF v_ln < 0 THEN
                jf_common.trace_line('CALENDAR_LANE_MISS rooms=' || SUBSTR(v_rm(i), 1, 100));
              END IF;
              IF v_ln >= 0 THEN
                v_nb := v_nb + 1;
                IF v_nb > 1 THEN
                  v_b := v_b || '|';
                END IF;
                IF UPPER(v_st(i)) = 'ADJOURNED' THEN
                  v_cls := 'adjourned';
                ELSE
                  v_cls := 'confirmed';
                END IF;
                v_b := v_b || TO_CHAR(v_bid(i)) || '~' || TO_CHAR(v_ln)
                       || '~' || TO_CHAR(TO_NUMBER(SUBSTR(v_sl(i), 12, 2)) * 60 + TO_NUMBER(SUBSTR(v_sl(i), 15, 2)))
                       || '~' || TO_CHAR(TO_NUMBER(SUBSTR(v_el(i), 12, 2)) * 60 + TO_NUMBER(SUBSTR(v_el(i), 15, 2)))
                       || '~' || v_cls || '~'
                       || SUBSTR(REPLACE(REPLACE(v_file(i) || ' ' || type_lbl(v_type(i)), '|', ' '), '~', ' '), 1, 60);
              END IF;
            END IF;
          END LOOP;
          set_bean(v_b);"""
    program_unit(form, "LOAD_DOCKET", fill_block(
        "load_docket", "DOCKET",
        """IF NVL(TO_NUMBER(:CTL.ROOM), 0) = 0 THEN
            v_res := NULL;
          ELSE
            v_res := TO_NUMBER(:CTL.ROOM);
          END IF;
          v_d0 := TO_DATE(:CTL.DAY, 'YYYY-MM-DD') - 1;
          v_d1 := TO_DATE(:CTL.DAY, 'YYYY-MM-DD') + 2;
          jf_api.jf_workspace_api.list_hearing_docket(v_d0, v_d1, v_res, v_cnt, v_hid, v_bid, v_file, v_type,
                                                      v_st, v_rm, v_sl, v_el, v_bv, v_hv);""",
        [("HEARING_ID", "v_hid(i)"), ("BOOKING_ID", "v_bid(i)"), ("BOOKING_VER", "v_bv(i)"),
         ("HEARING_VER", "v_hv(i)"), ("FILE_REF", "v_file(i)"), ("HTYPE", "type_lbl(v_type(i))"),
         ("STATUS", "lbl(v_st(i))"), ("ROOM_NAME", "short_room(TRIM(SUBSTR(v_rm(i), 1, INSTR(v_rm(i) || ',', ',') - 1)))"), ("STARTS", "SUBSTR(v_sl(i), 12)"),
         ("ENDS", "SUBSTR(v_el(i), 12, 5)"), ("START_FULL", "v_sl(i)"), ("END_FULL", "v_el(i)")],
        decls=["v_d0 DATE", "v_d1 DATE", "v_res NUMBER", "v_hid jf_api.jf_types.t_num_tab",
               "v_bid jf_api.jf_types.t_num_tab", "v_file jf_api.jf_types.t_vc2_tab",
               "v_type jf_api.jf_types.t_vc2_tab", "v_st jf_api.jf_types.t_vc2_tab",
               "v_rm jf_api.jf_types.t_vc2_tab", "v_sl jf_api.jf_types.t_vc2_tab",
               "v_el jf_api.jf_types.t_vc2_tab", "v_bv jf_api.jf_types.t_num_tab",
               "v_hv jf_api.jf_types.t_num_tab", "v_b VARCHAR2(32000)", "v_nb NUMBER", "v_pos NUMBER",
               "v_ln NUMBER", "v_cls VARCHAR2(20)"],
        cond="SUBSTR(v_sl(i), 1, 10) = :CTL.DAY", paged=False, after=bean_loop,
        empty_msg="No hearings are booked in this room on this day."))

    program_unit(form, "LOAD_UNSCH", fill_block(
        "load_unsch", "UNSCH",
        "jf_api.jf_workspace_api.list_unscheduled_hearings(v_pg, 4, v_total, v_cnt, v_hid, v_file, v_type, "
        "v_dur, v_st, v_hv);",
        [("HEARING_ID", "v_hid(i)"), ("HEARING_VER", "v_hv(i)"), ("FILE_REF", "v_file(i)"),
         ("HTYPE", "type_lbl(v_type(i))"), ("DURATION", "v_dur(i)"), ("STATUS", "lbl(v_st(i))")],
        decls=["v_hid jf_api.jf_types.t_num_tab", "v_file jf_api.jf_types.t_vc2_tab",
               "v_type jf_api.jf_types.t_vc2_tab", "v_dur jf_api.jf_types.t_num_tab",
               "v_st jf_api.jf_types.t_vc2_tab", "v_hv jf_api.jf_types.t_num_tab"],
        page_size=4, page_item="PAGE_NO_U", info_item="PAGE_INFO_U",
        after="on_unsch_select('N');", empty_msg="No hearings waiting."))

    program_unit(form, "MOVE_DAY", """
        PROCEDURE move_day(p_days IN NUMBER) IS
        BEGIN
          :CTL.DAY := TO_CHAR(TO_DATE(:CTL.DAY, 'YYYY-MM-DD') + p_days, 'YYYY-MM-DD');
          load_docket;
        END move_day;
        """)

    program_unit(form, "GO_TODAY", """
        PROCEDURE go_today IS
        BEGIN
          :CTL.DAY := TO_CHAR(TRUNC(SYSDATE), 'YYYY-MM-DD');
          load_docket;
        END go_today;
        """)

    program_unit(form, "PICK_BOOKING", """
        PROCEDURE pick_booking(p_id IN NUMBER) IS
          v_found BOOLEAN := FALSE;
        BEGIN
          :CTL.BUSY := 'Y';
          GO_BLOCK('DOCKET');
          FIRST_RECORD;
          LOOP
            IF :DOCKET.BOOKING_ID = p_id THEN
              v_found := TRUE;
              EXIT;
            END IF;
            EXIT WHEN :SYSTEM.LAST_RECORD = 'TRUE';
            NEXT_RECORD;
          END LOOP;
          :CTL.BUSY := 'N';
          IF v_found THEN
            on_docket_select('Y');
            jf_common.trace_line('CALENDAR_BOOKING_PICKED ' || TO_CHAR(p_id));
            jf_common.set_status('Booking selected: ' || :CTL.SEL_BK_TXT);
          ELSE
            FIRST_RECORD;
            jf_common.set_status('Ignored a calendar selection that is not in Hearings in view.');
          END IF;
        EXCEPTION
          WHEN OTHERS THEN
            :CTL.BUSY := 'N';
            jf_common.set_status('Ignored a calendar selection that could not be matched.');
        END pick_booking;
        """)

    program_unit(form, "DO_BOOK", """
        PROCEDURE do_book IS
          v_room NUMBER := NVL(TO_NUMBER(:CTL.ROOM), 0);
          v_s    DATE;
          v_e    DATE;
          v_bk   NUMBER;
        BEGIN
          IF :UNSCH.HEARING_ID IS NULL THEN
            jf_common.set_status('Select a hearing in Unscheduled hearings first.');
            RETURN;
          END IF;
          IF v_room = 0 THEN
            jf_common.set_status('Choose a room first.');
            RETURN;
          END IF;
          IF :CTL.OPEN_SLOT IS NULL THEN
            jf_common.set_status('Click an open time on the calendar first.');
            RETURN;
          END IF;
          v_s := TO_DATE(REPLACE(REPLACE(SUBSTR(:CTL.OPEN_SLOT, 1, 16), 'T', ' '), 'Z', ''), 'YYYY-MM-DD HH24:MI');
          v_e := v_s + :UNSCH.DURATION / 1440;
          jf_api.jf_schedule_api.reserve_slot(:UNSCH.HEARING_ID, v_room, v_s, v_e, NULL, v_bk);
          jf_common.trace_line('CALENDAR_BOOK hearing=' || TO_CHAR(:UNSCH.HEARING_ID) || ' room=' || TO_CHAR(v_room) || ' booking=' || TO_CHAR(v_bk));
          commit_now('Booked ' || :UNSCH.FILE_REF || ' at ' || :CTL.CHOSEN_TXT || '.');
          load_unsch(NVL(TO_NUMBER(:CTL.PAGE_NO_U), 1));
          load_docket;
        EXCEPTION
          WHEN OTHERS THEN
            show_err(SQLCODE, SQLERRM);
        END do_book;
        """)

    program_unit(form, "DO_MOVE", """
        PROCEDURE do_move IS
          v_s   DATE;
          v_e   DATE;
          v_new NUMBER;
          v_dur NUMBER;
        BEGIN
          IF :DOCKET.BOOKING_ID IS NULL THEN
            jf_common.set_status('Select a booking in Hearings in view first.');
            RETURN;
          END IF;
          IF :CTL.OPEN_SLOT IS NULL THEN
            jf_common.set_status('Click an open time on the calendar first.');
            RETURN;
          END IF;
          IF TRIM(:CTL.REASON) IS NULL THEN
            jf_common.set_status('Give a reason before moving a booking.');
            RETURN;
          END IF;
          IF NVL(find_room(:DOCKET.ROOM_NAME), '-') <> NVL(:CTL.ROOM, '0') THEN
            jf_common.set_status('A move keeps the booking in its room. Choose ' || :DOCKET.ROOM_NAME
                                 || ' to see its open times.');
            RETURN;
          END IF;
          v_dur := ROUND((TO_DATE(SUBSTR(:DOCKET.END_FULL, 1, 16), 'YYYY-MM-DD HH24:MI')
                          - TO_DATE(SUBSTR(:DOCKET.START_FULL, 1, 16), 'YYYY-MM-DD HH24:MI')) * 1440);
          v_s := TO_DATE(REPLACE(REPLACE(SUBSTR(:CTL.OPEN_SLOT, 1, 16), 'T', ' '), 'Z', ''), 'YYYY-MM-DD HH24:MI');
          v_e := v_s + v_dur / 1440;
          jf_api.jf_schedule_api.reschedule_slot(:DOCKET.BOOKING_ID, :DOCKET.BOOKING_VER, v_s, v_e,
                                                 TRIM(:CTL.REASON), v_new);
          jf_common.trace_line('CALENDAR_MOVE booking=' || TO_CHAR(:DOCKET.BOOKING_ID) || ' new=' || TO_CHAR(v_new));
          commit_now('Moved ' || :DOCKET.FILE_REF || ' to ' || :CTL.CHOSEN_TXT || '.');
          :CTL.REASON := NULL;
          load_docket;
        EXCEPTION
          WHEN OTHERS THEN
            show_err(SQLCODE, SQLERRM);
        END do_move;
        """)

    program_unit(form, "DO_CANCEL", """
        PROCEDURE do_cancel IS
          v_new NUMBER;
        BEGIN
          IF :DOCKET.BOOKING_ID IS NULL THEN
            jf_common.set_status('Select a booking in Hearings in view first.');
            RETURN;
          END IF;
          IF TRIM(:CTL.REASON) IS NULL THEN
            jf_common.set_status('Give a reason before cancelling a booking.');
            RETURN;
          END IF;
          jf_api.jf_schedule_api.cancel_booking(:DOCKET.BOOKING_ID, :DOCKET.BOOKING_VER, TRIM(:CTL.REASON), v_new);
          jf_common.trace_line('CALENDAR_CANCEL booking=' || TO_CHAR(:DOCKET.BOOKING_ID));
          commit_now('Booking for ' || :DOCKET.FILE_REF || ' cancelled. The hearing is unscheduled again.');
          :CTL.REASON := NULL;
          load_unsch(NVL(TO_NUMBER(:CTL.PAGE_NO_U), 1));
          load_docket;
        EXCEPTION
          WHEN OTHERS THEN
            show_err(SQLCODE, SQLERRM);
        END do_cancel;
        """)

    program_unit(form, "REFRESH_ALL", """
        PROCEDURE refresh_all IS
        BEGIN
          load_unsch(NVL(TO_NUMBER(:CTL.PAGE_NO_U), 1));
          load_docket;
        END refresh_all;
        """)

    trigger(form, "WHEN-NEW-FORM-INSTANCE", """
        BEGIN
          DEFAULT_VALUE(NVL(:PARAMETER.UI_TRACE, 'N'), 'GLOBAL.JF_UI_TRACE');
          GO_BLOCK('DOCKET');
          jf_common.start_shell('Calendar', 'SCHEDULER');
          :CTL.DAY := TO_CHAR(TRUNC(SYSDATE), 'YYYY-MM-DD');
          load_rooms;
          load_unsch(1);
          load_docket;
        END;
        """)
    default_menu_triggers(form, refresh_code="refresh_all;",
                          save_code="jf_common.set_status('Each action is saved as soon as it succeeds.');")
    finish_shell(form, "JusticeFlow - Calendar", theme_vas)
    return module
