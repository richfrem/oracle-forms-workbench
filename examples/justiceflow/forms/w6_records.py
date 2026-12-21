#!/usr/bin/env python3
"""
w6_records.py (library)
=======================

Purpose:
    JF_RECORDS (screen code RECORDS_HOLDS, jf_records_fmb.xml): the Wave 6 records workspace with two
    underline-tab sections (stacked canvases):
      - Holds: paged list, place a hold (case reference and mandatory reason), request / approve / reject
        the release of the selected hold with a note.
      - Retention reviews: paged list, start a review for a case reference, approve the selected dry run.
    The screen says in text who may do what; the API is asked every time and its refusal is shown.
    Holds, and dry-run retention reviews (nothing is deleted).

Save model (deferred, chosen for this form): each successful action leaves an unsaved change; the user
    presses Save (FORMS_DDL('COMMIT')) or Discard (FORMS_DDL('ROLLBACK')). The status line says so after
    every action and GLOBAL.JF_DIRTY guards navigation.

Calls:
    JF_WORKSPACE_API.list_holds_page(p_page, p_page_size, o_total, o_count, o_hold_ids, o_entity_refs,
        o_reasons, o_statuses, o_created_at, o_row_versions)
    JF_WORKSPACE_API.list_retention_reviews_page(p_page, p_page_size, o_total, o_count, o_review_ids,
        o_corr_ids, o_statuses, o_eligible_dates, o_dry_run, o_row_versions)
    JF_RECORDS_API.place_hold(p_correlation_id, p_entity_ref, p_hold_reason, o_hold_id)
    JF_RECORDS_API.request_hold_release(p_hold_id, p_expected_ver, p_reason_text, o_new_version)
    JF_RECORDS_API.approve_hold_release(p_hold_id, p_expected_ver, p_decision_note, o_new_version)
    JF_RECORDS_API.reject_hold_release(p_hold_id, p_expected_ver, p_decision_note, o_new_version)
    JF_RECORDS_API.initiate_retention_review(p_correlation_id, o_review_id)
    JF_RECORDS_API.approve_retention_dry_run(p_review_id, p_expected_ver, o_new_version)

Index:
    FORM_FILE, build
"""

import sys
from pathlib import Path
from typing import List

sys.path.insert(0, str(Path(__file__).resolve().parent))
from w6_common import (  # noqa: E402
    C_BG, C_BORDER, C_MUTED, C_TEAL, C_WHITE, ET, MAIN_W, MAIN_X, ROW_H,
    add_save_discard, card_rect, default_menu_triggers, display_item, el, ensure_canvas, fill_unit,
    finish_shell, make_shell, program_unit, push_button, static_text, text_item, trigger,
)

FORM_FILE = "jf_records_fmb.xml"

TAB_Y = 146
SEC_Y = 176
SEC_H = 412                       # leaves the bottom row (y 592) for Discard / Save
GAP = 4

NICE_UNITS = """
FUNCTION nice(p_code IN VARCHAR2) RETURN VARCHAR2 IS
BEGIN
  RETURN INITCAP(REPLACE(NVL(p_code, ''), '_', ' '));
END nice;
"""

PLAIN_ERR_UNIT = """
FUNCTION plain_err(p_err IN VARCHAR2, p_load IN VARCHAR2 DEFAULT 'N') RETURN VARCHAR2 IS
  v VARCHAR2(400) := jf_common.safe_error_message(p_err);
BEGIN
  IF INSTR(v, 'ORA-20100') > 0 OR INSTR(v, 'JF-ACCESS-DENIED') > 0 THEN
    IF p_load = 'Y' THEN
      RETURN 'You do not have access to this workspace.';
    END IF;
    RETURN 'That is not available to you, or it does not exist.';
  ELSIF INSTR(v, 'ORA-20135') > 0 OR INSTR(v, 'JF-TXN-002') > 0 THEN
    RETURN 'Another user changed this record, refresh and try again.';
  END IF;
  IF SUBSTR(v, 1, 4) = 'ORA-' AND INSTR(v, ': ') > 0 THEN
    v := SUBSTR(v, INSTR(v, ': ') + 2);
  END IF;
  RETURN v;
END plain_err;
"""

HOLD_STATUS_UNIT = """
FUNCTION hold_word(p_status IN VARCHAR2) RETURN VARCHAR2 IS
BEGIN
  RETURN CASE UPPER(NVL(p_status, ''))
           WHEN 'HOLD_ACTIVE' THEN 'Active'
           WHEN 'HOLD_RELEASE_PENDING' THEN 'Release requested'
           WHEN 'HOLD_RELEASED' THEN 'Released'
           ELSE nice(p_status)
         END;
END hold_word;
"""

REVIEW_STATUS_UNIT = """
FUNCTION review_word(p_status IN VARCHAR2) RETURN VARCHAR2 IS
BEGIN
  RETURN CASE UPPER(NVL(p_status, ''))
           WHEN 'NOT_ELIGIBLE' THEN 'Not eligible'
           WHEN 'ELIGIBILITY_REVIEW' THEN 'In review'
           WHEN 'DRY_RUN_APPROVED' THEN 'Dry run approved'
           ELSE nice(p_status)
         END;
END review_word;
"""


def hid(blk: ET.Element, name: str, dtype: str = "Char", length: int = 80) -> ET.Element:
    """Item with no canvas: carries an id or version the user never sees."""
    return el(blk, "Item", Name=name, ItemType="Text Item", DataType=dtype, MaximumLength=length)


def stacked(form: ET.Element, name: str, visible: bool, tab_w: int, tab_x: int) -> ET.Element:
    """Section canvas below the tab strip, with the underline of its own tab drawn on top."""
    cv = el(form, "Canvas", Name=name, CanvasType="Stacked", WindowName="WIN", Width=MAIN_W, Height=SEC_H,
            ViewportXPosition=MAIN_X, ViewportYPosition=SEC_Y, ViewportWidth=MAIN_W, ViewportHeight=SEC_H,
            Visible="true" if visible else "false", Bevel="None", VisualAttributeName="BCDS_VA_CANVAS",
            BackColor=C_BG)
    card_rect(cv, "UL_ALL", 0, 2, MAIN_W, 1, fill=C_BORDER, border=C_BORDER, radius=0)
    card_rect(cv, "UL_TAB", tab_x, 0, tab_w, 3, fill=C_TEAL, border=C_TEAL, radius=0)
    return cv


def card(cv: ET.Element, name: str, title: str, x: int, y: int, w: int, h: int) -> None:
    card_rect(cv, name, x, y, w, h)
    static_text(cv, name + "_T", title, x + 16, y + 10, size=1100)


def note(cv: ET.Element, name: str, text: str, x: int, y: int) -> None:
    static_text(cv, name, text, x, y, size=950, weight="Medium", color=C_MUTED)


def list_block(form: ET.Element, cv: ET.Element, cvname: str, block: str, title: str, x: int, y: int, w: int,
               rows: int, cols, hidden=()) -> ET.Element:
    """Card plus a read-only multi-row non-database block; columns are (item, prompt, xoff, width, dtype, len)."""
    card(cv, "R_" + block, title, x, y, w, 56 + rows * (ROW_H + GAP) + 12)
    blk = el(form, "Block", Name=block, DatabaseBlock="false", RecordsDisplayCount=str(rows),
             QueryAllowed="false", DeleteAllowed="false", RecordVisualAttributeGroupName="BCDS_VA_CURRENT_RECORD")
    for item, prompt, xo, wd, dt, ln in cols:
        text_item(blk, item, x + 16 + xo, y + 52, wd, prompt, length=ln, dtype=dt, canvas=cvname,
                  UpdateAllowed="false", DistanceBetweenRecords=str(GAP))
    for name, dt, ln in hidden:
        hid(blk, name, dt, ln)
    return blk


def pager(ctl: ET.Element, load_proc: str, x: int, y: int, cvname: str, pre: str) -> None:
    """Previous / Next / Refresh plus 'Page n' text, on a given canvas; items are prefixed per section."""
    display_item(ctl, pre + "_NO", x + 330, y + 4, 40, h=22, canvas=cvname, length=6, dtype="Number",
                 InitializeValue="1", ForegroundColor=C_MUTED, BackColor=C_BG, Justification="Right")
    display_item(ctl, pre + "_INFO", x + 378, y + 4, 240, h=22, canvas=cvname, length=60,
                 ForegroundColor=C_MUTED, BackColor=C_BG)
    push_button(ctl, pre + "_PREV", "Previous", x, y, w=100, h=28, canvas=cvname, role="SECONDARY",
                code=f"{load_proc}(GREATEST(NVL(TO_NUMBER(:CTL.{pre}_NO),1) - 1, 1));")
    push_button(ctl, pre + "_NEXT", "Next", x + 108, y, w=100, h=28, canvas=cvname, role="SECONDARY",
                code=f"{load_proc}(NVL(TO_NUMBER(:CTL.{pre}_NO),1) + 1);")
    push_button(ctl, pre + "_REFR", "Refresh", x + 216, y, w=100, h=28, canvas=cvname, role="SECONDARY",
                code=f"{load_proc}(NVL(TO_NUMBER(:CTL.{pre}_NO),1));")


def release_action(name: str, api: str, verb: str, done: str) -> str:
    """Program unit text: one of request / approve / reject for the selected hold."""
    return f"""
        PROCEDURE {name} IS
          v_new NUMBER;
        BEGIN
          IF :HOLDS.HOLD_ID IS NULL THEN
            jf_common.set_status('Select a hold first.');
            RETURN;
          END IF;
          IF TRIM(:CTL.H_NOTE) IS NULL THEN
            jf_common.set_status('Write the reason or decision note first.');
            RETURN;
          END IF;
          jf_api.jf_records_api.{api}(:HOLDS.HOLD_ID, :HOLDS.ROW_VER, TRIM(:CTL.H_NOTE), v_new);
          jf_common.set_dirty('Y');
          jf_common.trace_line('{verb} hold=' || TO_CHAR(:HOLDS.HOLD_ID));
          :CTL.H_NOTE := NULL;
          load_holds(NVL(TO_NUMBER(:CTL.HP_NO), 1));
          jf_common.set_status('{done} Not saved until you press Save.');
        EXCEPTION
          WHEN OTHERS THEN
            jf_common.set_status(plain_err(SQLERRM));
        END {name};
        """


def build(theme_vas: List[ET.Element]) -> ET.Element:
    module, form, ctl = make_shell(
        "JF_RECORDS", "JusticeFlow - Records", "Workspaces / Records", "Records and holds",
        "Holds, and dry-run retention reviews (nothing is deleted).",
        nav_index=0)
    ensure_canvas(form)

    hid(ctl, "SEC", "Char", 1)
    push_button(ctl, "BTN_TAB_HOLDS", "Holds", MAIN_X, TAB_Y, w=130, h=30, role="SECONDARY", code="show_section(1);")
    push_button(ctl, "BTN_TAB_RET", "Retention reviews", MAIN_X + 138, TAB_Y, w=170, h=30, role="SECONDARY",
                code="show_section(2);")

    cv1 = stacked(form, "CV_HOLDS", True, 130, 0)
    cv2 = stacked(form, "CV_RET", False, 170, 138)

    # ================= Holds =================================================================
    holds = list_block(
        form, cv1, "CV_HOLDS", "HOLDS", "Holds", 0, 10, 776, 5,
        [("REF", "Case or record", 0, 180, "Char", 120), ("REASON", "Reason", 188, 280, "Char", 400),
         ("STATUS", "Status", 476, 120, "Char", 40), ("PLACED", "Placed", 604, 130, "Char", 40)],
        hidden=[("HOLD_ID", "Number", 12), ("ROW_VER", "Number", 12)])
    pager(ctl, "load_holds", 0, 236, "CV_HOLDS", "HP")

    card(cv1, "R_PLACE", "Place a hold", 792, 10, 360, 218)
    text_item(ctl, "H_CORR", 808, 60, 328, "Case reference", length=60, canvas="CV_HOLDS")
    text_item(ctl, "H_REASON", 808, 114, 328, "Reason (required)", length=400, canvas="CV_HOLDS")
    push_button(ctl, "BTN_PLACE", "Place hold", 996, 164, w=140, h=30, canvas="CV_HOLDS", role="PRIMARY",
                BackColor=C_TEAL, ForegroundColor=C_WHITE, code="place_hold;")

    card(cv1, "R_REL", "Release of the selected hold", 0, 272, MAIN_W, 134)
    note(cv1, "N_REL1", "A different approver approves or rejects a release request.", 16, 298)
    note(cv1, "N_REL2", "  ", 16, 314)
    text_item(ctl, "H_NOTE", 16, 352, 560, "Reason or decision note (required)", length=400, canvas="CV_HOLDS")
    push_button(ctl, "BTN_REQ_REL", "Request release", 592, 350, w=140, h=30, canvas="CV_HOLDS", role="SECONDARY",
                code="request_release;")
    push_button(ctl, "BTN_APP_REL", "Approve release", 740, 350, w=140, h=30, canvas="CV_HOLDS", role="PRIMARY",
                BackColor=C_TEAL, ForegroundColor=C_WHITE, code="approve_release;")
    push_button(ctl, "BTN_REJ_REL", "Reject release", 888, 350, w=140, h=30, canvas="CV_HOLDS", role="SECONDARY",
                code="reject_release;")

    # ================= Retention reviews =====================================================
    rets = list_block(
        form, cv2, "CV_RET", "RETS", "Retention reviews (dry run)", 0, 10, 776, 5,
        [("R_CASE", "Case reference", 0, 200, "Char", 60), ("R_STATUS", "Status", 208, 170, "Char", 40),
         ("R_ELIG", "Eligible from", 386, 140, "Char", 40), ("R_RUN", "Type", 534, 120, "Char", 20)],
        hidden=[("REVIEW_ID", "Number", 12), ("R_ROW_VER", "Number", 12)])
    pager(ctl, "load_rets", 0, 236, "CV_RET", "RP")

    card(cv2, "R_START", "Start a review", 792, 10, 360, 218)
    text_item(ctl, "R_NEW_CORR", 808, 60, 328, "Case reference", length=60, canvas="CV_RET")
    push_button(ctl, "BTN_START_REV", "Start review", 996, 164, w=140, h=30, canvas="CV_RET", role="SECONDARY",
                code="start_review;")

    card(cv2, "R_APPR", "Approve the selected dry run", 0, 272, MAIN_W, 134)
    note(cv2, "N_RET1", "Dry run: nothing is deleted. An active hold blocks approval.", 16, 298)
    note(cv2, "N_RET2", "The person who started a review cannot approve it.", 16, 314)
    push_button(ctl, "BTN_APP_RET", "Approve dry run", 996, 350, w=140, h=30, canvas="CV_RET", role="PRIMARY",
                BackColor=C_TEAL, ForegroundColor=C_WHITE, code="approve_dry_run;")

    add_save_discard(form, ctl)

    # ================= PL/SQL ================================================================
    program_unit(form, "NICE", NICE_UNITS)
    program_unit(form, "PLAIN_ERR", PLAIN_ERR_UNIT)
    program_unit(form, "HOLD_WORD", HOLD_STATUS_UNIT)
    program_unit(form, "REVIEW_WORD", REVIEW_STATUS_UNIT)

    program_unit(form, "SHOW_SECTION", """
        PROCEDURE show_section(p_sec IN NUMBER) IS
        BEGIN
          GO_ITEM('CTL.BTN_TAB_HOLDS');
          IF NVL(p_sec, 1) = 2 THEN
            :CTL.SEC := '2';
            HIDE_VIEW('CV_HOLDS');
            SHOW_VIEW('CV_RET');
            load_rets(NVL(TO_NUMBER(:CTL.RP_NO), 1));
          ELSE
            :CTL.SEC := '1';
            HIDE_VIEW('CV_RET');
            SHOW_VIEW('CV_HOLDS');
            load_holds(NVL(TO_NUMBER(:CTL.HP_NO), 1));
          END IF;
        END show_section;
        """)

    # holds list
    h_decls = ["v_ids jf_api.jf_types.t_num_tab", "v_refs jf_api.jf_types.t_vc2_tab",
               "v_rea jf_api.jf_types.t_vc2_tab", "v_st jf_api.jf_types.t_vc2_tab",
               "v_cr jf_api.jf_types.t_vc2_tab", "v_rv jf_api.jf_types.t_num_tab"]
    h_call = """jf_api.jf_workspace_api.list_holds_page(v_pg, 5, v_total, v_cnt, v_ids, v_refs, v_rea, v_st, v_cr, v_rv);
          FOR k IN 1 .. v_cnt LOOP
            v_st(k) := hold_word(v_st(k));
            v_refs(k) := jf_common.plain_word(v_refs(k));
          END LOOP;"""
    program_unit(form, "FILL_HOLDS", fill_unit(
        "fill_holds", "HOLDS", h_decls, h_call,
        [("HOLD_ID", "v_ids"), ("REF", "v_refs"), ("REASON", "v_rea"), ("STATUS", "v_st"), ("PLACED", "v_cr"),
         ("ROW_VER", "v_rv")],
        page_item="HP_NO", info_item="HP_INFO",
        after=":CTL.STATUS_PILL := TO_CHAR(v_total) || ' holds';"))
    program_unit(form, "LOAD_HOLDS", """
        PROCEDURE load_holds(p_page IN NUMBER) IS
        BEGIN
          :CTL.STATUS_PILL := 'Ready';
          fill_holds(p_page);
          IF :CTL.STATUS_PILL = 'Restricted' THEN
            jf_common.set_status(plain_err(NAME_IN('CTL.STATUS_MSG'), 'Y'));
          ELSIF NVL(:HOLDS.HOLD_ID, 0) = 0 THEN
            jf_common.set_status('No holds to show.');
          END IF;
        END load_holds;
        """)

    # retention list
    r_decls = ["v_ids jf_api.jf_types.t_num_tab", "v_corr jf_api.jf_types.t_vc2_tab",
               "v_st jf_api.jf_types.t_vc2_tab", "v_el jf_api.jf_types.t_vc2_tab",
               "v_dr jf_api.jf_types.t_vc2_tab", "v_rv jf_api.jf_types.t_num_tab"]
    r_call = """jf_api.jf_workspace_api.list_retention_reviews_page(v_pg, 5, v_total, v_cnt, v_ids, v_corr, v_st, v_el,
            v_dr, v_rv);
          FOR k IN 1 .. v_cnt LOOP
            v_st(k) := review_word(v_st(k));
            v_dr(k) := CASE UPPER(NVL(v_dr(k), 'Y')) WHEN 'Y' THEN 'Dry run' ELSE nice(v_dr(k)) END;
          END LOOP;"""
    program_unit(form, "FILL_RETS", fill_unit(
        "fill_rets", "RETS", r_decls, r_call,
        [("REVIEW_ID", "v_ids"), ("R_CASE", "v_corr"), ("R_STATUS", "v_st"), ("R_ELIG", "v_el"), ("R_RUN", "v_dr"),
         ("R_ROW_VER", "v_rv")],
        page_item="RP_NO", info_item="RP_INFO",
        after=":CTL.STATUS_PILL := TO_CHAR(v_total) || ' reviews';"))
    program_unit(form, "LOAD_RETS", """
        PROCEDURE load_rets(p_page IN NUMBER) IS
        BEGIN
          :CTL.STATUS_PILL := 'Ready';
          fill_rets(p_page);
          IF :CTL.STATUS_PILL = 'Restricted' THEN
            jf_common.set_status(plain_err(NAME_IN('CTL.STATUS_MSG'), 'Y'));
          ELSIF NVL(:RETS.REVIEW_ID, 0) = 0 THEN
            jf_common.set_status('No retention reviews to show.');
          END IF;
        END load_rets;
        """)

    # actions
    program_unit(form, "PLACE_HOLD", """
        PROCEDURE place_hold IS
          v_id NUMBER;
        BEGIN
          IF TRIM(:CTL.H_CORR) IS NULL THEN
            jf_common.set_status('Enter the case reference.');
            RETURN;
          END IF;
          IF TRIM(:CTL.H_REASON) IS NULL THEN
            jf_common.set_status('Give the reason for the hold.');
            RETURN;
          END IF;
          jf_api.jf_records_api.place_hold(TRIM(:CTL.H_CORR), 'CASE:' || TRIM(:CTL.H_CORR), TRIM(:CTL.H_REASON), v_id);
          jf_common.set_dirty('Y');
          jf_common.trace_line('PLACE_HOLD hold=' || TO_CHAR(v_id));
          :CTL.H_CORR := NULL;
          :CTL.H_REASON := NULL;
          load_holds(1);
          jf_common.set_status('Hold placed. Not saved until you press Save.');
        EXCEPTION
          WHEN OTHERS THEN
            jf_common.set_status(plain_err(SQLERRM));
        END place_hold;
        """)
    program_unit(form, "REQUEST_RELEASE", release_action(
        "request_release", "request_hold_release", "REQUEST_HOLD_RELEASE", "Release requested."))
    program_unit(form, "APPROVE_RELEASE", release_action(
        "approve_release", "approve_hold_release", "APPROVE_HOLD_RELEASE", "Release approved."))
    program_unit(form, "REJECT_RELEASE", release_action(
        "reject_release", "reject_hold_release", "REJECT_HOLD_RELEASE", "Release rejected."))
    program_unit(form, "START_REVIEW", """
        PROCEDURE start_review IS
          v_id NUMBER;
        BEGIN
          IF TRIM(:CTL.R_NEW_CORR) IS NULL THEN
            jf_common.set_status('Enter the case reference.');
            RETURN;
          END IF;
          jf_api.jf_records_api.initiate_retention_review(TRIM(:CTL.R_NEW_CORR), v_id);
          jf_common.set_dirty('Y');
          jf_common.trace_line('START_REVIEW review=' || TO_CHAR(v_id));
          :CTL.R_NEW_CORR := NULL;
          load_rets(1);
          jf_common.set_status('Review started (dry run). Not saved until you press Save.');
        EXCEPTION
          WHEN OTHERS THEN
            jf_common.set_status(plain_err(SQLERRM));
        END start_review;
        """)
    program_unit(form, "APPROVE_DRY_RUN", """
        PROCEDURE approve_dry_run IS
          v_new NUMBER;
        BEGIN
          IF :RETS.REVIEW_ID IS NULL THEN
            jf_common.set_status('Select a review first.');
            RETURN;
          END IF;
          jf_api.jf_records_api.approve_retention_dry_run(:RETS.REVIEW_ID, :RETS.R_ROW_VER, v_new);
          jf_common.set_dirty('Y');
          jf_common.trace_line('APPROVE_DRY_RUN review=' || TO_CHAR(:RETS.REVIEW_ID));
          load_rets(NVL(TO_NUMBER(:CTL.RP_NO), 1));
          jf_common.set_status('Dry run approved; nothing was deleted. Not saved until you press Save.');
        EXCEPTION
          WHEN OTHERS THEN
            jf_common.set_status(plain_err(SQLERRM));
        END approve_dry_run;
        """)
    program_unit(form, "REFRESH_ALL", """
        PROCEDURE refresh_all IS
        BEGIN
          IF NVL(:CTL.SEC, '1') = '2' THEN
            load_rets(NVL(TO_NUMBER(:CTL.RP_NO), 1));
          ELSE
            load_holds(NVL(TO_NUMBER(:CTL.HP_NO), 1));
          END IF;
        END refresh_all;
        """)

    trigger(form, "WHEN-NEW-FORM-INSTANCE", """
        BEGIN
          DEFAULT_VALUE(NVL(:PARAMETER.UI_TRACE, 'N'), 'GLOBAL.JF_UI_TRACE');
          GO_BLOCK('HOLDS');
          jf_common.start_shell('Records', 'RECORDS_HOLDS');
          GO_BLOCK('HOLDS');
          :CTL.SEC := '1';
          load_holds(1);
        END;
        """)
    # add_save_discard() already installed APP_REFRESH / APP_SAVE / APP_DISCARD; replace the refresh one
    for t in form.findall("{http://xmlns.oracle.com/Forms}Trigger"):
        if t.get("Name") == "APP_REFRESH":
            t.set("TriggerText", "refresh_all;")
    finish_shell(form, "JusticeFlow - Records", theme_vas)
    return module
