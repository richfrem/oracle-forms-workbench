#!/usr/bin/env python3
"""
w6_hearing.py (module)
======================

Purpose:
    Wave 6 workspace JF_HEARING (screen code HEARING_OUTCOME, file jf_hearing_fmb.xml) for the court clerk.
    The clerk records what the court decided and decides nothing: the form never proposes an outcome or
    shows any proposed term as operative.

    On screen:
      - Hearings list for a date range (default today for 14 days, previous / next fortnight buttons):
        booked hearings from list_hearing_docket plus hearings still waiting for a time
        (list_unscheduled_hearings), so a hearing created by an adjournment appears at once.
      - Selected hearing card (get_hearing_detail) and, in tabs next to it:
          History                      list_hearing_history
          Outcome                      record_hearing_outcome ("Record the outcome the court declared")
          Adjourn                      adjourn_hearing ("Adjourn and create the next hearing"; the new
                                       hearing is selected in the list afterwards)
          Count decision               list_court_file_charges + record_charge_disposition
          Close file                   close_court_file (the refusal text is shown if prerequisites are not met)

Transaction choice (whole form):
    Each action is a single step, so a successful API call is saved immediately with FORMS_DDL('COMMIT')
    inside COMMIT_NOW. There are no Save / Discard buttons.

Reference values (form side, readable labels over codes):
    Hearing types come from the HEARING_TYPE lookup in sql/05 (FIRST_APP, ARRAIGN, TRIAL).
    Outcome codes (HEARD, WITHDRAWN, NOT_PROCEEDED) and count decisions (CONVICTED, ACQUITTED, STAYED,
    WITHDRAWN, DISMISSED) are a form-side convention: neither the package nor sql/03 constrains these
    codes (any non-blank code is stored upper-cased), so the lists live here until the owner signs off a
    reference table. Used in tests: HEARD, ADJOURNED (ADJOURNED is left to the Adjourn action).

Limits:
    - A fortnight is today plus 13 days (14 days, both ends shown).
    - Docket windows are computed in UTC with one day of slack and filtered on the local date strings
      the API returns, so no time zone arithmetic happens in the form.
    - get_hearing_detail does not return the court file id or its version, so the form finds the file
      through list_court_files_page (first 500 files at the clerk's location, matched on the reference).

Security:
    Role, identity and location come from the database. Nothing is hidden or disabled for security; every
    action is attempted through the API, which refuses with the uniform ORA-20100 ("Restricted").

Key Input Dependencies:
    w6_registry.py (shared helpers), w6_common.py, jf_common.pld, JF_API.JF_HEARING_API (sql/08),
    JF_API.JF_WORKSPACE_API (WO-6A).

Usage Examples:
    python3 examples/justiceflow/forms/generate_wave6_forms.py --theme "$W/theme/bcds_theme_olb.xml" \
        --out "$W/scratch-f1" --only w6_hearing

Index:
    build
"""

import sys
from pathlib import Path
from typing import List

sys.path.insert(0, str(Path(__file__).resolve().parent))
from w6_common import (  # noqa: E402
    C_BG, C_MUTED, C_NAVY, C_WHITE, MAIN_W, MAIN_X, ET,
    card_rect, default_menu_triggers, display_item, el, finish_shell, make_shell, program_unit, push_button,
    section_card, static_text, text_item,
)
from w6_registry import (  # noqa: E402
    HEAD_Y, LIST_PITCH, PRIMARY, PU_COMMIT_NOW, PU_LBL, PU_SHOW_ERR, PU_TYPE_LBL, hidden_item, list_block,
    poplist, tab_colors_unit, textarea, tlist, trigger,
)

FORM_FILE = "jf_hearing_fmb.xml"

LIST_ROWS = 5
LIST_Y = 198
LIST_H = HEAD_Y + LIST_ROWS * LIST_PITCH + 8      # 162
LOW_Y = LIST_Y + LIST_H + 8                       # 368
LOW_H = 636 - LOW_Y                               # 268
DET_W = 372
SEC_X = MAIN_X + DET_W + 8                        # tabs and sections on the right
SEC_W = MAIN_X + MAIN_W - SEC_X                   # 772
TAB_H = 28
SEC_Y = LOW_Y + TAB_H + 6
SEC_H = 636 - SEC_Y

OUTCOMES = [("Heard", "HEARD"), ("Withdrawn", "WITHDRAWN"), ("Did not proceed", "NOT_PROCEEDED")]
DECISIONS = [("Convicted", "CONVICTED"), ("Acquitted", "ACQUITTED"), ("Stayed", "STAYED"),
             ("Withdrawn", "WITHDRAWN"), ("Dismissed", "DISMISSED")]
TABS = [("BTN_TAB_HIST", "History", 100, "CV_H_HIST"), ("BTN_TAB_OUT", "Outcome", 100, "CV_H_OUT"),
        ("BTN_TAB_ADJ", "Adjourn", 100, "CV_H_ADJ"), ("BTN_TAB_CNT", "Count decision", 140, "CV_H_CNT"),
        ("BTN_TAB_CLOSE", "Close file", 110, "CV_H_CLOSE")]


def _section(name: str, visible: bool) -> ET.Element:
    return el(None, "Canvas", Name=name, CanvasType="Stacked", WindowName="WIN", Width=SEC_W, Height=SEC_H,
              ViewportXPosition=SEC_X, ViewportYPosition=SEC_Y, ViewportWidth=SEC_W, ViewportHeight=SEC_H,
              Visible="true" if visible else "false", Bevel="None", VisualAttributeName="BCDS_VA_CANVAS",
              BackColor=C_BG)


def _note(cv: ET.Element, name: str, text: str, y: int = 30) -> None:
    static_text(cv, name, text, 16, y, size=1000, weight="Medium", color=C_MUTED)


def build(theme_vas: List[ET.Element]) -> ET.Element:
    module, form, ctl = make_shell(
        "JF_HEARING", "JusticeFlow - Hearings", "Workspaces / Hearings", "Hearings",
        "Record hearing outcomes and court decisions.", nav_index=0)
    cv = el(form, "Canvas", Name="CV", CanvasType="Content", WindowName="WIN", Width=1400, Height=680,
            ViewportWidth=1400, ViewportHeight=680, VisualAttributeName="BCDS_VA_CANVAS", BackColor=C_BG)
    secs = {t[3]: _section(t[3], t[3] == "CV_H_HIST") for t in TABS}

    # program state (no canvas)
    hidden_item(ctl, "BUSY", "Char", 1, "N")
    hidden_item(ctl, "RANGE_FROM", "Char", 10)
    hidden_item(ctl, "FILE_ID", "Number", 12)
    hidden_item(ctl, "FILE_VER", "Number", 12)
    hidden_item(ctl, "FILE_REF_C", "Char", 80)

    # ---- toolbar -------------------------------------------------------------------------------
    card_rect(cv, "R_TOP", MAIN_X, 146, MAIN_W, 44)
    display_item(ctl, "RANGE_LABEL", MAIN_X + 16, 156, 620, h=24, length=160, BackColor=C_WHITE, ForegroundColor=C_NAVY)
    push_button(ctl, "BTN_PREV_FN", "Previous fortnight", MAIN_X + MAIN_W - 16 - 130 - 8 - 130 - 8 - 90, 155, w=130,
                h=26, role="SECONDARY", code="move_range(-14);")
    push_button(ctl, "BTN_NEXT_FN", "Next fortnight", MAIN_X + MAIN_W - 16 - 130 - 8 - 90, 155, w=130, h=26,
                role="SECONDARY", code="move_range(14);")
    push_button(ctl, "BTN_REFRESH", "Refresh", MAIN_X + MAIN_W - 16 - 90, 155, w=90, h=26, role="SECONDARY",
                code="load_list(:HRG.HEARING_ID);")

    # ---- hearings list -------------------------------------------------------------------------
    section_card(cv, "R_LIST", "Hearings (booked, and waiting for a time)", MAIN_X, LIST_Y, MAIN_W, LIST_H)
    list_block(form, "HRG", LIST_ROWS, [
        ("FILE_REF", "Court file", 16, 150, 80),
        ("HTYPE", "Hearing", 172, 140, 40),
        ("STATUS", "Status", 318, 120, 30),
        ("ROOM_NAME", "Room", 444, 140, 60),
        ("STARTS", "Starts", 590, 190, 40),
        ("ENDS", "Ends", 786, 80, 10),
    ], MAIN_X, LIST_Y + HEAD_Y, "CV", hidden=[("HEARING_ID",), ("BOOKING_ID",)], on_select="show_hearing;")

    # ---- selected hearing ----------------------------------------------------------------------
    section_card(cv, "R_DET", "Selected hearing", MAIN_X, LOW_Y, DET_W, LOW_H)
    for name, prompt, x, y, w in [("D_FILE", "Court file", 16, 44, 164), ("D_TYPE", "Hearing", 192, 44, 164),
                                  ("D_STATUS", "Status", 16, 96, 164), ("D_DUR", "Length", 192, 96, 164),
                                  ("D_TIME", "When", 16, 148, 340), ("D_ROOM", "Room", 16, 200, 164),
                                  ("D_OUTCOME", "Outcome recorded", 192, 200, 164)]:
        display_item(ctl, name, MAIN_X + x, LOW_Y + y, w, h=24, prompt=prompt, length=120,
                     BackColor=C_WHITE, ForegroundColor=C_NAVY)

    # ---- tabs and sections ---------------------------------------------------------------------
    x = SEC_X
    for i, (bname, label, w, _) in enumerate(TABS, 1):
        push_button(ctl, bname, label, x, LOW_Y, w=w, h=TAB_H, role="SECONDARY", code=f"show_section({i});")
        x += w + 8

    h = secs["CV_H_HIST"]
    section_card(h, "R_HIST", "What has happened to this hearing", 0, 0, SEC_W, SEC_H)
    tlist(ctl, "HIST_LIST", 16, 40, SEC_W - 32, SEC_H - 56, "CV_H_HIST")

    o = secs["CV_H_OUT"]
    section_card(o, "R_OUT", "Record the outcome the court declared", 0, 0, SEC_W, SEC_H)
    _note(o, "T_OUT_N", "Recording an outcome completes the hearing.")
    poplist(ctl, "OUT_CODE", 16, 72, 240, "Outcome declared by the court", OUTCOMES, canvas="CV_H_OUT")
    text_item(ctl, "OUT_SOURCE", 272, 72, 300, "Source reference (required)", length=80, canvas="CV_H_OUT")
    textarea(ctl, "OUT_REASON", 16, 128, SEC_W - 32, 56, "Reason or note (required)", "CV_H_OUT", 400)
    push_button(ctl, "BTN_PRIMARY", "Record the outcome the court declared", SEC_W - 16 - 300, SEC_H - 44, w=300,
                h=30, canvas="CV_H_OUT", role="PRIMARY", **PRIMARY, code="do_outcome;")

    a = secs["CV_H_ADJ"]
    section_card(a, "R_ADJ", "Adjourn and create the next hearing", 0, 0, SEC_W, SEC_H)
    _note(a, "T_ADJ_N", "A new hearing is created and waits for a time.")
    text_item(ctl, "ADJ_DUR", 16, 72, 200, "Length of the next hearing (minutes)", length=4, dtype="Number",
              canvas="CV_H_ADJ", InitializeValue="30")
    textarea(ctl, "ADJ_REASON", 16, 128, SEC_W - 32, 56, "Reason given in court (optional)", "CV_H_ADJ", 400)
    push_button(ctl, "BTN_ADJOURN", "Adjourn and create the next hearing", SEC_W - 16 - 300, SEC_H - 44, w=300,
                h=30, canvas="CV_H_ADJ", role="PRIMARY", **PRIMARY, code="do_adjourn;")

    c = secs["CV_H_CNT"]
    section_card(c, "R_CNT", "Record a decision on a count", 0, 0, SEC_W, SEC_H)
    _note(c, "T_CNT_N", "Select a count; each is decided on its own.")
    tlist(ctl, "CHG_LIST", 16, 56, 430, SEC_H - 72, "CV_H_CNT")
    poplist(ctl, "DISP_CODE", 466, 72, 290, "Decision declared by the court", DECISIONS, canvas="CV_H_CNT")
    text_item(ctl, "DISP_SOURCE", 466, 128, 290, "Source reference (required)", length=80, canvas="CV_H_CNT")
    push_button(ctl, "BTN_DISP", "Record a decision on a count", SEC_W - 16 - 290, SEC_H - 44, w=290, h=30,
                canvas="CV_H_CNT", role="PRIMARY", **PRIMARY, code="do_disposition;")

    k = secs["CV_H_CLOSE"]
    section_card(k, "R_CLOSE", "Close court file", 0, 0, SEC_W, SEC_H)
    _note(k, "T_CLOSE_N", "A file closes when every count is decided and no hearing is open.")
    display_item(ctl, "D_CLOSE_FILE", 16, 72, 300, h=24, canvas="CV_H_CLOSE", prompt="Court file", length=80,
                 BackColor=C_WHITE, ForegroundColor=C_NAVY)
    display_item(ctl, "D_CLOSE_STATUS", 332, 72, 240, h=24, canvas="CV_H_CLOSE", prompt="File status", length=60,
                 BackColor=C_WHITE, ForegroundColor=C_NAVY)
    textarea(ctl, "CLOSE_REASON", 16, 128, SEC_W - 32, 56, "Reason for closing (required)", "CV_H_CLOSE", 400)
    push_button(ctl, "BTN_CLOSE", "Close court file", SEC_W - 16 - 200, SEC_H - 44, w=200, h=30,
                canvas="CV_H_CLOSE", role="PRIMARY", **PRIMARY, code="do_close;")

    # ---- PL/SQL (callee before caller) ---------------------------------------------------------
    program_unit(form, "LBL", PU_LBL)
    program_unit(form, "TYPE_LBL", PU_TYPE_LBL)
    program_unit(form, "OUT_LBL", """
        FUNCTION out_lbl(p_code IN VARCHAR2) RETURN VARCHAR2 IS
        BEGIN
          IF p_code = 'NOT_PROCEEDED' THEN
            RETURN 'Did not proceed';
          END IF;
          RETURN lbl(p_code);
        END out_lbl;
        """)
    program_unit(form, "SHOW_ERR", PU_SHOW_ERR)
    program_unit(form, "COMMIT_NOW", PU_COMMIT_NOW)
    program_unit(form, "TAB_COLORS", tab_colors_unit([t[0] for t in TABS]))

    program_unit(form, "LOAD_HISTORY", """
        PROCEDURE load_history(p_hid IN NUMBER) IS
          v_cnt  NUMBER := 0;
          v_when jf_api.jf_types.t_vc2_tab;
          v_act  jf_api.jf_types.t_vc2_tab;
          v_who  jf_api.jf_types.t_vc2_tab;
          v_det  jf_api.jf_types.t_vc2_tab;
        BEGIN
          CLEAR_LIST('CTL.HIST_LIST');
          IF p_hid IS NULL THEN
            RETURN;
          END IF;
          jf_api.jf_workspace_api.list_hearing_history(p_hid, v_cnt, v_when, v_act, v_who, v_det);
          FOR i IN 1 .. v_cnt LOOP
            ADD_LIST_ELEMENT('CTL.HIST_LIST', i,
              SUBSTR(v_when(i) || '   |   ' || lbl(v_act(i)) || '   |   ' || v_who(i)
                     || CASE WHEN v_det(i) IS NULL THEN '' ELSE '   |   ' || v_det(i) END, 1, 240),
              TO_CHAR(i));
          END LOOP;
        EXCEPTION
          WHEN OTHERS THEN
            show_err(SQLCODE, SQLERRM);
        END load_history;
        """)

    program_unit(form, "LOAD_CHARGES", """
        PROCEDURE load_charges(p_file_id IN NUMBER) IS
          v_cnt   NUMBER := 0;
          v_ids   jf_api.jf_types.t_num_tab;
          v_codes jf_api.jf_types.t_vc2_tab;
          v_st    jf_api.jf_types.t_vc2_tab;
          v_disp  jf_api.jf_types.t_vc2_tab;
        BEGIN
          CLEAR_LIST('CTL.CHG_LIST');
          IF p_file_id IS NULL THEN
            RETURN;
          END IF;
          jf_api.jf_workspace_api.list_court_file_charges(p_file_id, v_cnt, v_ids, v_codes, v_st, v_disp);
          FOR i IN 1 .. v_cnt LOOP
            ADD_LIST_ELEMENT('CTL.CHG_LIST', i,
              SUBSTR(v_codes(i) || '  |  Status: ' || NVL(lbl(v_st(i)), 'Not stated')
                     || '  |  Court decision: ' || NVL(lbl(v_disp(i)), 'None recorded'), 1, 200),
              TO_CHAR(v_ids(i)));
          END LOOP;
        EXCEPTION
          WHEN OTHERS THEN
            show_err(SQLCODE, SQLERRM);
        END load_charges;
        """)

    program_unit(form, "FIND_FILE", """
        PROCEDURE find_file(p_ref IN VARCHAR2) IS
          v_pg    NUMBER := 1;
          v_total NUMBER := 0;
          v_cnt   NUMBER := 0;
          v_done  BOOLEAN := FALSE;
          v_ids   jf_api.jf_types.t_num_tab;
          v_refs  jf_api.jf_types.t_vc2_tab;
          v_st    jf_api.jf_types.t_vc2_tab;
          v_tier  jf_api.jf_types.t_vc2_tab;
          v_rel   jf_api.jf_types.t_num_tab;
          v_chg   jf_api.jf_types.t_num_tab;
          v_hr    jf_api.jf_types.t_num_tab;
          v_rv    jf_api.jf_types.t_num_tab;
        BEGIN
          IF :CTL.FILE_ID IS NOT NULL AND :CTL.FILE_REF_C = p_ref THEN
            RETURN;
          END IF;
          :CTL.FILE_ID := NULL;
          :CTL.FILE_VER := NULL;
          :CTL.FILE_REF_C := NULL;
          :CTL.D_CLOSE_FILE := p_ref;
          :CTL.D_CLOSE_STATUS := NULL;
          WHILE NOT v_done AND v_pg <= 5 LOOP
            jf_api.jf_workspace_api.list_court_files_page(v_pg, 100, v_total, v_cnt, v_ids, v_refs, v_st, v_tier,
                                                          v_rel, v_chg, v_hr, v_rv);
            FOR i IN 1 .. v_cnt LOOP
              IF v_refs(i) = p_ref THEN
                :CTL.FILE_ID := v_ids(i);
                :CTL.FILE_VER := v_rv(i);
                :CTL.FILE_REF_C := p_ref;
                :CTL.D_CLOSE_STATUS := lbl(v_st(i));
                v_done := TRUE;
                EXIT;
              END IF;
            END LOOP;
            EXIT WHEN v_cnt = 0 OR v_pg * 100 >= v_total;
            v_pg := v_pg + 1;
          END LOOP;
        EXCEPTION
          WHEN OTHERS THEN
            show_err(SQLCODE, SQLERRM);
        END find_file;
        """)

    program_unit(form, "SHOW_HEARING", """
        PROCEDURE show_hearing IS
          v_file VARCHAR2(80);
          v_type VARCHAR2(40);
          v_st   VARCHAR2(40);
          v_dur  NUMBER;
          v_pred NUMBER;
          v_ver  NUMBER;
          v_bk   NUMBER;
          v_bkv  NUMBER;
          v_s    VARCHAR2(60);
          v_e    VARCHAR2(60);
          v_room VARCHAR2(80);
          v_out  VARCHAR2(40);
          v_chg  NUMBER;
          v_cfid NUMBER;
        BEGIN
          :CTL.D_FILE := NULL;
          :CTL.D_TYPE := NULL;
          :CTL.D_STATUS := NULL;
          :CTL.D_DUR := NULL;
          :CTL.D_TIME := NULL;
          :CTL.D_ROOM := NULL;
          :CTL.D_OUTCOME := NULL;
          CLEAR_LIST('CTL.HIST_LIST');
          CLEAR_LIST('CTL.CHG_LIST');
          IF :HRG.HEARING_ID IS NULL THEN
            RETURN;
          END IF;
          jf_api.jf_workspace_api.get_hearing_detail(:HRG.HEARING_ID, v_file, v_type, v_st, v_dur, v_pred, v_ver,
                                                     v_bk, v_bkv, v_s, v_e, v_room, v_out, v_chg, v_cfid);
          :CTL.D_FILE := v_file;
          :CTL.D_TYPE := type_lbl(v_type);
          :CTL.D_STATUS := lbl(v_st);
          :CTL.D_DUR := TO_CHAR(v_dur) || ' minutes';
          IF v_s IS NULL THEN
            :CTL.D_TIME := 'Not scheduled yet';
          ELSE
            :CTL.D_TIME := v_s || ' to ' || SUBSTR(v_e, 12);
          END IF;
          :CTL.D_ROOM := NVL(v_room, 'None');
          :CTL.D_OUTCOME := NVL(out_lbl(v_out), 'None recorded');
          load_history(:HRG.HEARING_ID);
          find_file(v_file);
          load_charges(:CTL.FILE_ID);
        EXCEPTION
          WHEN OTHERS THEN
            show_err(SQLCODE, SQLERRM);
        END show_hearing;
        """)

    program_unit(form, "SHOW_RANGE", """
        PROCEDURE show_range IS
        BEGIN
          :CTL.RANGE_LABEL := 'From ' || :CTL.RANGE_FROM || ' to '
            || TO_CHAR(TO_DATE(:CTL.RANGE_FROM, 'YYYY-MM-DD') + 13, 'YYYY-MM-DD');
        END show_range;
        """)

    program_unit(form, "LOAD_LIST", """
        PROCEDURE load_list(p_select IN NUMBER) IS
          v_from  VARCHAR2(10) := NVL(:CTL.RANGE_FROM, TO_CHAR(TRUNC(SYSDATE), 'YYYY-MM-DD'));
          v_to    VARCHAR2(10);
          v_d0    DATE;
          v_d1    DATE;
          v_cnt   NUMBER := 0;
          v_ucnt  NUMBER := 0;
          v_total NUMBER := 0;
          v_n     NUMBER := 0;
          v_pos   NUMBER := 1;
          v_hid   jf_api.jf_types.t_num_tab;
          v_bid   jf_api.jf_types.t_num_tab;
          v_file  jf_api.jf_types.t_vc2_tab;
          v_type  jf_api.jf_types.t_vc2_tab;
          v_st    jf_api.jf_types.t_vc2_tab;
          v_rm    jf_api.jf_types.t_vc2_tab;
          v_sl    jf_api.jf_types.t_vc2_tab;
          v_el    jf_api.jf_types.t_vc2_tab;
          v_bv    jf_api.jf_types.t_num_tab;
          v_hv    jf_api.jf_types.t_num_tab;
          u_hid   jf_api.jf_types.t_num_tab;
          u_file  jf_api.jf_types.t_vc2_tab;
          u_type  jf_api.jf_types.t_vc2_tab;
          u_dur   jf_api.jf_types.t_num_tab;
          u_st    jf_api.jf_types.t_vc2_tab;
          u_hv    jf_api.jf_types.t_num_tab;
        BEGIN
          :CTL.RANGE_FROM := v_from;
          v_to := TO_CHAR(TO_DATE(v_from, 'YYYY-MM-DD') + 13, 'YYYY-MM-DD');
          show_range;
          v_d0 := TO_DATE(v_from, 'YYYY-MM-DD') - 1;
          v_d1 := TO_DATE(v_to, 'YYYY-MM-DD') + 2;
          jf_api.jf_workspace_api.list_hearing_docket(v_d0, v_d1, NULL, v_cnt, v_hid, v_bid, v_file, v_type,
                                                      v_st, v_rm, v_sl, v_el, v_bv, v_hv);
          jf_api.jf_workspace_api.list_unscheduled_hearings(1, 100, v_total, v_ucnt, u_hid, u_file, u_type,
                                                            u_dur, u_st, u_hv);
          :CTL.BUSY := 'Y';
          GO_BLOCK('HRG');
          CLEAR_BLOCK(NO_VALIDATE);
          FOR i IN 1 .. v_cnt LOOP
            IF SUBSTR(v_sl(i), 1, 10) >= v_from AND SUBSTR(v_sl(i), 1, 10) <= v_to THEN
              v_n := v_n + 1;
              IF v_n > 1 THEN
                NEXT_RECORD;
              END IF;
              :HRG.HEARING_ID := v_hid(i);
              :HRG.BOOKING_ID := v_bid(i);
              :HRG.FILE_REF   := v_file(i);
              :HRG.HTYPE      := type_lbl(v_type(i));
              :HRG.STATUS     := lbl(v_st(i));
              :HRG.ROOM_NAME  := v_rm(i);
              :HRG.STARTS     := v_sl(i);
              :HRG.ENDS       := SUBSTR(v_el(i), 12, 5);
              IF p_select IS NOT NULL AND v_hid(i) = p_select THEN
                v_pos := v_n;
              END IF;
            END IF;
          END LOOP;
          FOR i IN 1 .. v_ucnt LOOP
            v_n := v_n + 1;
            IF v_n > 1 THEN
              NEXT_RECORD;
            END IF;
            :HRG.HEARING_ID := u_hid(i);
            :HRG.BOOKING_ID := NULL;
            :HRG.FILE_REF   := u_file(i);
            :HRG.HTYPE      := type_lbl(u_type(i));
            :HRG.STATUS     := lbl(u_st(i));
            :HRG.ROOM_NAME  := NULL;
            :HRG.STARTS     := 'Not scheduled yet';
            :HRG.ENDS       := NULL;
            IF p_select IS NOT NULL AND u_hid(i) = p_select THEN
              v_pos := v_n;
            END IF;
          END LOOP;
          IF v_n > 0 THEN
            FIRST_RECORD;
            FOR k IN 2 .. v_pos LOOP
              NEXT_RECORD;
            END LOOP;
          END IF;
          :CTL.BUSY := 'N';
          :CTL.STATUS_PILL := 'Ready';
          IF v_n = 0 THEN
            jf_common.set_status('No hearings in this period and none waiting for a time.');
          END IF;
          show_hearing;
        EXCEPTION
          WHEN OTHERS THEN
            :CTL.BUSY := 'N';
            show_err(SQLCODE, SQLERRM);
        END load_list;
        """)

    program_unit(form, "MOVE_RANGE", """
        PROCEDURE move_range(p_days IN NUMBER) IS
        BEGIN
          :CTL.RANGE_FROM := TO_CHAR(TO_DATE(NVL(:CTL.RANGE_FROM, TO_CHAR(TRUNC(SYSDATE), 'YYYY-MM-DD')),
                                             'YYYY-MM-DD') + p_days, 'YYYY-MM-DD');
          load_list(NULL);
        END move_range;
        """)

    program_unit(form, "SHOW_SECTION", """
        PROCEDURE show_section(p_sec IN NUMBER) IS
        BEGIN
          GO_ITEM('CTL.BTN_TAB_HIST');
          HIDE_VIEW('CV_H_HIST');
          HIDE_VIEW('CV_H_OUT');
          HIDE_VIEW('CV_H_ADJ');
          HIDE_VIEW('CV_H_CNT');
          HIDE_VIEW('CV_H_CLOSE');
          IF p_sec = 2 THEN
            SHOW_VIEW('CV_H_OUT');
            GO_ITEM('CTL.OUT_CODE');
          ELSIF p_sec = 3 THEN
            SHOW_VIEW('CV_H_ADJ');
            GO_ITEM('CTL.ADJ_DUR');
          ELSIF p_sec = 4 THEN
            SHOW_VIEW('CV_H_CNT');
            GO_ITEM('CTL.CHG_LIST');
          ELSIF p_sec = 5 THEN
            SHOW_VIEW('CV_H_CLOSE');
            GO_ITEM('CTL.CLOSE_REASON');
          ELSE
            SHOW_VIEW('CV_H_HIST');
            GO_ITEM('CTL.HIST_LIST');
          END IF;
          tab_colors(p_sec);
          jf_common.trace_line('HEARING_SECTION sec=' || TO_CHAR(p_sec));
        END show_section;
        """)

    program_unit(form, "DO_OUTCOME", """
        PROCEDURE do_outcome IS
          v_oid NUMBER;
        BEGIN
          IF :HRG.HEARING_ID IS NULL THEN
            jf_common.set_status('Select a hearing in the list first.');
            RETURN;
          END IF;
          IF :CTL.OUT_CODE IS NULL THEN
            jf_common.set_status('Choose the outcome the court declared.');
            RETURN;
          END IF;
          IF TRIM(:CTL.OUT_SOURCE) IS NULL THEN
            jf_common.set_status('Enter the source reference for the outcome.');
            RETURN;
          END IF;
          IF TRIM(:CTL.OUT_REASON) IS NULL THEN
            jf_common.set_status('Enter the reason or note for the outcome.');
            RETURN;
          END IF;
          jf_api.jf_hearing_api.record_hearing_outcome(:HRG.HEARING_ID, :CTL.OUT_CODE, TRIM(:CTL.OUT_SOURCE),
                                                       TRIM(:CTL.OUT_REASON), v_oid);
          jf_common.trace_line('HEARING_OUTCOME hearing=' || TO_CHAR(:HRG.HEARING_ID) || ' code=' || :CTL.OUT_CODE);
          commit_now('Outcome recorded for ' || :HRG.FILE_REF || '. The hearing is completed.');
          :CTL.OUT_SOURCE := NULL;
          :CTL.OUT_REASON := NULL;
          :CTL.FILE_REF_C := NULL;
          load_list(:HRG.HEARING_ID);
        EXCEPTION
          WHEN OTHERS THEN
            show_err(SQLCODE, SQLERRM);
        END do_outcome;
        """)

    program_unit(form, "DO_ADJOURN", """
        PROCEDURE do_adjourn IS
          v_new  NUMBER;
          v_file VARCHAR2(80);
        BEGIN
          IF :HRG.HEARING_ID IS NULL THEN
            jf_common.set_status('Select a hearing in the list first.');
            RETURN;
          END IF;
          v_file := :HRG.FILE_REF;
          jf_api.jf_hearing_api.adjourn_hearing(:HRG.HEARING_ID,
                                                NVL(TRIM(:CTL.ADJ_REASON), 'Adjourned in court'),
                                                NVL(:CTL.ADJ_DUR, 30), v_new);
          jf_common.trace_line('HEARING_ADJOURN hearing=' || TO_CHAR(:HRG.HEARING_ID));
          commit_now('Hearing adjourned.');
          :CTL.ADJ_REASON := NULL;
          :CTL.FILE_REF_C := NULL;
          load_list(v_new);
          jf_common.set_status('Hearing adjourned. The next hearing for ' || v_file
                               || ' is selected in the list and waits for a time.');
        EXCEPTION
          WHEN OTHERS THEN
            show_err(SQLCODE, SQLERRM);
        END do_adjourn;
        """)

    program_unit(form, "DO_DISPOSITION", """
        PROCEDURE do_disposition IS
          v_did NUMBER;
          v_eid NUMBER;
        BEGIN
          IF :HRG.HEARING_ID IS NULL THEN
            jf_common.set_status('Select a hearing in the list first.');
            RETURN;
          END IF;
          IF :CTL.CHG_LIST IS NULL THEN
            jf_common.set_status('Select a count in the list first.');
            RETURN;
          END IF;
          IF :CTL.DISP_CODE IS NULL THEN
            jf_common.set_status('Choose the decision the court declared.');
            RETURN;
          END IF;
          IF TRIM(:CTL.DISP_SOURCE) IS NULL THEN
            jf_common.set_status('Enter the source reference for the decision.');
            RETURN;
          END IF;
          jf_api.jf_hearing_api.record_charge_disposition(TO_NUMBER(:CTL.CHG_LIST), :CTL.DISP_CODE,
                                                          TRIM(:CTL.DISP_SOURCE), v_did, v_eid);
          jf_common.trace_line('HEARING_DISPOSITION charge=' || :CTL.CHG_LIST || ' code=' || :CTL.DISP_CODE);
          commit_now('Decision recorded on the count.');
          :CTL.DISP_SOURCE := NULL;
          :CTL.FILE_REF_C := NULL;
          show_hearing;
        EXCEPTION
          WHEN OTHERS THEN
            show_err(SQLCODE, SQLERRM);
        END do_disposition;
        """)

    program_unit(form, "DO_CLOSE", """
        PROCEDURE do_close IS
          v_new NUMBER;
        BEGIN
          IF :HRG.HEARING_ID IS NULL THEN
            jf_common.set_status('Select a hearing in the list first.');
            RETURN;
          END IF;
          IF :CTL.FILE_ID IS NULL THEN
            jf_common.set_status('The court file of this hearing could not be found in your list of files.');
            RETURN;
          END IF;
          IF TRIM(:CTL.CLOSE_REASON) IS NULL THEN
            jf_common.set_status('Enter the reason for closing the court file.');
            RETURN;
          END IF;
          jf_api.jf_hearing_api.close_court_file(:CTL.FILE_ID, :CTL.FILE_VER, TRIM(:CTL.CLOSE_REASON), v_new);
          jf_common.trace_line('HEARING_CLOSE_FILE file=' || TO_CHAR(:CTL.FILE_ID));
          commit_now('Court file ' || :CTL.D_CLOSE_FILE || ' closed.');
          :CTL.CLOSE_REASON := NULL;
          :CTL.FILE_REF_C := NULL;
          load_list(:HRG.HEARING_ID);
        EXCEPTION
          WHEN OTHERS THEN
            show_err(SQLCODE, SQLERRM);
        END do_close;
        """)

    program_unit(form, "REFRESH_ALL", """
        PROCEDURE refresh_all IS
        BEGIN
          :CTL.FILE_REF_C := NULL;
          load_list(:HRG.HEARING_ID);
        END refresh_all;
        """)

    trigger(form, "WHEN-NEW-FORM-INSTANCE", """
        BEGIN
          DEFAULT_VALUE(NVL(:PARAMETER.UI_TRACE, 'N'), 'GLOBAL.JF_UI_TRACE');
          GO_BLOCK('HRG');
          jf_common.start_shell('Hearings', 'HEARING_OUTCOME');
          :CTL.RANGE_FROM := TO_CHAR(TRUNC(SYSDATE), 'YYYY-MM-DD');
          load_list(NULL);
          tab_colors(1);
        END;
        """)
    default_menu_triggers(form, refresh_code="refresh_all;",
                          save_code="jf_common.set_status('Each action is saved as soon as it succeeds.');")
    finish_shell(form, "JusticeFlow - Hearings", theme_vas, stacked_canvases=list(secs.values()))
    return module
