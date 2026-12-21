#!/usr/bin/env python3
"""
w6_assessment.py (library)
==========================

Purpose:
    JF_ASSESSMENT (jf_assessment_fmb.xml), Wave 6 master-detail rework of the Crown charge assessment screen.
    Counsel picks one of their cases, reads its status and allegations, keeps assessment notes, proposes a
    decision for a selected allegation from real lists (decision, reason, review needed), follows information
    requests and moves the case on. No typed ids or version numbers.

Tabs:
    1 My cases : case list; assessment card; allegations and decision card
    2 Information requests : requests of the selected case; review and close
    3 Case outcome : begin prosecution, reassess, close prosecution, alternative measures

Not offered (database gap): asking police for information needs the report version id, which
    JF_CASEWORK_API does not return, so "Request information" is not on this screen.

Calls:
    JF_QUEUE_API.list_my_cases_page; JF_CASEWORK_API.get_case_overview, list_case_allegations,
    list_case_info_requests, list_reason_codes; JF_CROWN_API.get_assessment_view, start_assessment,
    save_assessment_version, propose_allegation_decision, review_and_close_info_request, submit_for_review,
    finalize_if_no_review_required, begin_prosecution, start_prosecution_work, initiate_reassessment,
    close_prosecution, record_alternative_task.

Index:
    FORM_FILE, build
"""

import sys
from pathlib import Path
from typing import List

sys.path.insert(0, str(Path(__file__).resolve().parent))
from w6_common import (  # noqa: E402
    C_BG, C_MUTED, C_NAVY, C_WHITE, ET, MAIN_W, MAIN_X, default_menu_triggers, display_item, el,
    finish_shell, make_shell, program_unit, push_button, section_card, static_text, text_item, trigger,
)
from w6_cw import (  # noqa: E402
    HEAD_Y, PRIMARY, action_unit, common_units, fill_block, fill_poplist_unit, guard, hidden_item, list_block,
    pager_buttons, poplist, section_unit, stacked_canvas, tab_button, textarea, tlist,
)

FORM_FILE = "jf_assessment_fmb.xml"
NUM = "jf_api.jf_types.t_num_tab"
VC2 = "jf_api.jf_types.t_vc2_tab"
TABS = ["BTN_TAB_CASES", "BTN_TAB_REQ", "BTN_TAB_OUT"]


def disp(ctl, name, x, y, w, prompt, canvas, length=40):
    display_item(ctl, name, x, y, w, h=24, canvas=canvas, prompt=prompt, length=length,
                 BackColor=C_WHITE, ForegroundColor=C_NAVY)


def build(theme_vas: List[ET.Element]) -> ET.Element:
    module, form, ctl = make_shell(
        "JF_ASSESSMENT", "JusticeFlow - Assessment", "Workspaces / Assessments", "Charge assessment",
        "Assess your cases and decide each allegation", nav_index=6)
    cv = el(form, "Canvas", Name="CV", CanvasType="Content", WindowName="WIN", Width=1400, Height=680,
            ViewportWidth=1400, ViewportHeight=680, VisualAttributeName="BCDS_VA_CANVAS", BackColor=C_BG)
    c1 = stacked_canvas("CV_A1", True)
    c2 = stacked_canvas("CV_A2", False)
    c3 = stacked_canvas("CV_A3", False)

    hidden_item(ctl, "BUSY", "Char", 1, "N")
    hidden_item(ctl, "PAGE_NO_C", "Number", 6, "1")
    for n in ("CASE_ID", "ROW_VER", "AVER_ID"):
        hidden_item(ctl, n, "Number", 12)

    tab_button(ctl, "BTN_TAB_CASES", "My cases", MAIN_X, 130, "show_section(1);")
    tab_button(ctl, "BTN_TAB_REQ", "Information requests", MAIN_X + 138, 190, "show_section(2);")
    tab_button(ctl, "BTN_TAB_OUT", "Case outcome", MAIN_X + 336, 150, "show_section(3);")

    # ---- Section 1 -------------------------------------------------------------------------------
    section_card(c1, "R_CAS", "Cases assigned to you", 0, 0, MAIN_W, 186)
    pager_buttons(ctl, "C", "load_cases", "PAGE_NO_C", "PAGE_INFO_C", MAIN_W - 16, 4, "CV_A1")
    list_block(form, "CASES", 5, [
        ("CORR", "Case reference", 16, 230, 80),
        ("ASTATUS", "Assessment", 254, 210, 40),
        ("PSTATUS", "Prosecution", 472, 210, 40),
        ("TIER", "Access level", 690, 140, 30),
        ("VERSION", "Version", 838, 80, 6, "Number"),
    ], 0, HEAD_Y, "CV_A1", hidden=[("CASE_ID_L",)], on_select="show_case_detail;")

    section_card(c1, "R_ASM", "Assessment", 0, 194, 520, 266)
    disp(ctl, "D_ASTATUS", 16, 194 + 44, 150, "Assessment", "CV_A1")
    disp(ctl, "D_PSTATUS", 176, 194 + 44, 150, "Prosecution", "CV_A1")
    disp(ctl, "D_ALLEGS", 336, 194 + 44, 80, "Allegations", "CV_A1", 6)
    disp(ctl, "D_DECIDED", 426, 194 + 44, 78, "Decided", "CV_A1", 6)
    textarea(ctl, "NOTES", 16, 194 + 96, 488, 76, "Assessment notes", "CV_A1", 400)
    push_button(ctl, "BTN_START", "Start assessment", 16, 194 + 190, w=150, h=28, canvas="CV_A1",
                role="SECONDARY", code="do_start;")
    push_button(ctl, "BTN_SAVE", "Save notes", 174, 194 + 190, w=110, h=28, canvas="CV_A1",
                role="PRIMARY", **PRIMARY, code="do_save_notes;")
    push_button(ctl, "BTN_SUBMIT", "Submit for review", 16, 194 + 228, w=160, h=28, canvas="CV_A1",
                role="SECONDARY", code="do_submit;")
    push_button(ctl, "BTN_FINAL", "Finalize without review", 184, 194 + 228, w=200, h=28, canvas="CV_A1",
                role="SECONDARY", code="do_finalize;")

    section_card(c1, "R_DEC", "Decide an allegation", 532, 194, 620, 266)
    tlist(ctl, "ALG_LIST", 532 + 16, 194 + 40, 588, 84, "CV_A1")
    poplist(ctl, "DEC_STATUS", 532 + 16, 194 + 150, 190, "Decision",
            [("Approve charge", "PROPOSED_APPROVE"), ("Decline charge", "PROPOSED_DECLINE"),
             ("Alternative measures", "PROPOSED_ALTERNATIVE"), ("Defer decision", "DEFERRED")],
            canvas="CV_A1", init="PROPOSED_APPROVE")
    poplist(ctl, "REASON_CODE", 532 + 216, 194 + 150, 230, "Reason", [("Choose a reason", "0")], canvas="CV_A1",
            init="0")
    poplist(ctl, "REV_REQ", 532 + 456, 194 + 150, 148, "Supervisor review", [("Not needed", "N"), ("Needed", "Y")],
            canvas="CV_A1", init="N")
    text_item(ctl, "DEC_NOTE", 532 + 16, 194 + 196, 440, "Note on the decision", length=300, h=24, canvas="CV_A1")
    push_button(ctl, "BTN_DECIDE", "Propose decision", 532 + 620 - 16 - 160, 194 + 226, w=160, h=28,
                canvas="CV_A1", role="PRIMARY", **PRIMARY, code="do_decide;")

    # ---- Section 2: information requests ------------------------------------------------------------
    section_card(c2, "R_IRQ", "Information requests on the selected case", 0, 0, MAIN_W, 300)
    tlist(ctl, "IRQ_LIST", 16, 40, 1120, 190, "CV_A2")
    push_button(ctl, "BTN_CLOSE_REQ", "Review and close request", 1152 - 16 - 240, 250, w=240, h=28,
                canvas="CV_A2", role="PRIMARY", **PRIMARY, code="do_close_req;")
    static_text(c2, "T_IRQ_NOTE", "Select a request, then close it once the answer has been reviewed.", 16, 258,
                size=1000, weight="Medium", color=C_MUTED)

    # ---- Section 3: outcome ---------------------------------------------------------------------------
    section_card(c3, "R_OUT", "Move the case on", 0, 0, 760, 250)
    text_item(ctl, "REASON_TEXT", 16, 44, 728, "Reason or title (needed to reassess, close or record alternative measures)",
              length=300, h=24, canvas="CV_A3")
    push_button(ctl, "BTN_PROS", "Begin prosecution", 16, 100, w=170, h=28, canvas="CV_A3", role="PRIMARY",
                **PRIMARY, code="do_prosecution;")
    push_button(ctl, "BTN_PROS_WORK", "Start prosecution work", 194, 100, w=200, h=28, canvas="CV_A3",
                role="SECONDARY", code="do_pros_work;")
    push_button(ctl, "BTN_REASSESS", "Reassess", 402, 100, w=110, h=28, canvas="CV_A3", role="SECONDARY",
                code="do_reassess;")
    push_button(ctl, "BTN_CLOSE_PROS", "Close prosecution", 520, 100, w=170, h=28, canvas="CV_A3",
                role="SECONDARY", code="do_close_pros;")
    push_button(ctl, "BTN_ALT", "Record alternative measures", 16, 148, w=250, h=28, canvas="CV_A3",
                role="SECONDARY", code="do_alt;")

    # ---- PL/SQL ---------------------------------------------------------------------------------
    common_units(form, TABS)

    program_unit(form, "LOAD_ALLEG", f"""
        PROCEDURE load_alleg(p_case IN NUMBER) IS
          v_cnt NUMBER := 0;
          v_ids {NUM}; v_sq {NUM}; v_pn {VC2}; v_cd {VC2}; v_tx {VC2};
          v_di {NUM}; v_ds {VC2}; v_rc {VC2}; v_rt {VC2}; v_rr {VC2}; v_dv {NUM};
        BEGIN
          CLEAR_LIST('CTL.ALG_LIST');
          IF p_case IS NULL THEN
            RETURN;
          END IF;
          jf_api.jf_casework_api.list_case_allegations(p_case, v_cnt, v_ids, v_sq, v_pn, v_cd, v_tx, v_di, v_ds,
                                                       v_rc, v_rt, v_rr, v_dv);
          FOR i IN 1 .. v_cnt LOOP
            ADD_LIST_ELEMENT('CTL.ALG_LIST', i,
              SUBSTR(v_pn(i) || '   |   ' || v_cd(i) || '   |   ' || lbl(NVL(v_ds(i), 'PENDING')), 1, 200),
              TO_CHAR(v_ids(i)));
          END LOOP;
          IF v_cnt = 0 THEN
            ADD_LIST_ELEMENT('CTL.ALG_LIST', 1, 'No allegations on this case.', '0');
          END IF;
        EXCEPTION
          WHEN OTHERS THEN
            show_err(SQLCODE, SQLERRM);
        END load_alleg;
        """)

    program_unit(form, "LOAD_REQS", f"""
        PROCEDURE load_reqs(p_case IN NUMBER) IS
          v_cnt NUMBER := 0;
          v_id {NUM}; v_pr {VC2}; v_st {VC2}; v_du {VC2}; v_rs {VC2}; v_ra {VC2};
        BEGIN
          CLEAR_LIST('CTL.IRQ_LIST');
          IF p_case IS NULL THEN
            RETURN;
          END IF;
          jf_api.jf_casework_api.list_case_info_requests(p_case, v_cnt, v_id, v_pr, v_st, v_du, v_rs, v_ra);
          FOR i IN 1 .. v_cnt LOOP
            ADD_LIST_ELEMENT('CTL.IRQ_LIST', i,
              SUBSTR(lbl(v_st(i)) || '   |   ' || v_pr(i) || '   |   Answer: ' || NVL(v_rs(i), 'None yet'), 1, 200),
              TO_CHAR(v_id(i)));
          END LOOP;
          IF v_cnt = 0 THEN
            ADD_LIST_ELEMENT('CTL.IRQ_LIST', 1, 'No information requests on this case.', '0');
          END IF;
        EXCEPTION
          WHEN OTHERS THEN
            show_err(SQLCODE, SQLERRM);
        END load_reqs;
        """)

    program_unit(form, "SHOW_CASE_DETAIL", """
        PROCEDURE show_case_detail IS
          v_corr VARCHAR2(80); v_ast VARCHAR2(40); v_pst VARCHAR2(40); v_tier VARCHAR2(10); v_rv NUMBER;
          v_ag VARCHAR2(80); v_rvn NUMBER; v_ac NUMBER; v_dc NUMBER; v_rc NUMBER; v_as VARCHAR2(120);
          v_avid NUMBER; v_avno NUMBER; v_rel VARCHAR2(40);
          v_c2 VARCHAR2(80); v_a2 VARCHAR2(40); v_p2 VARCHAR2(40); v_t2 VARCHAR2(10); v_nt VARCHAR2(400);
          v_v2 NUMBER;
        BEGIN
          :CTL.CASE_ID := NULL; :CTL.ROW_VER := NULL; :CTL.AVER_ID := NULL; :CTL.NOTES := NULL;
          :CTL.D_ASTATUS := NULL; :CTL.D_PSTATUS := NULL; :CTL.D_ALLEGS := NULL; :CTL.D_DECIDED := NULL;
          IF :CASES.CASE_ID_L IS NOT NULL THEN
            jf_api.jf_casework_api.get_case_overview(:CASES.CASE_ID_L, v_corr, v_ast, v_pst, v_tier, v_rv, v_ag, v_rvn,
                                                    v_ac, v_dc, v_rc, v_as, v_avid, v_avno, v_rel);
            :CTL.CASE_ID := :CASES.CASE_ID_L;
            :CTL.ROW_VER := v_rv;
            :CTL.AVER_ID := v_avid;
            :CTL.D_ASTATUS := lbl(v_ast); :CTL.D_PSTATUS := lbl(v_pst);
            :CTL.D_ALLEGS := TO_CHAR(v_ac); :CTL.D_DECIDED := TO_CHAR(v_dc);
            BEGIN
              jf_api.jf_crown_api.get_assessment_view(:CASES.CASE_ID_L, v_c2, v_a2, v_p2, v_t2, v_nt, v_v2);
              :CTL.NOTES := v_nt;
            EXCEPTION
              WHEN OTHERS THEN
                :CTL.NOTES := NULL;
            END;
          END IF;
          load_alleg(:CTL.CASE_ID);
          load_reqs(:CTL.CASE_ID);
        EXCEPTION
          WHEN OTHERS THEN
            show_err(SQLCODE, SQLERRM);
        END show_case_detail;
        """)

    program_unit(form, "LOAD_CASES", fill_block(
        "load_cases", "CASES",
        "jf_api.jf_queue_api.list_my_cases_page(v_pg, 5, v_total, v_cnt, v_id, v_corr, v_as, v_ps, v_tr, v_ver);",
        [("CASE_ID_L", "v_id(i)"), ("CORR", "v_corr(i)"), ("ASTATUS", "lbl(v_as(i))"), ("PSTATUS", "lbl(v_ps(i))"),
         ("TIER", "tier_word(v_tr(i))"), ("VERSION", "v_ver(i)")],
        decls=[f"v_id {NUM}", f"v_corr {VC2}", f"v_as {VC2}", f"v_ps {VC2}", f"v_tr {VC2}", f"v_ver {NUM}"],
        page_size=5, page_item="PAGE_NO_C", info_item="PAGE_INFO_C", after="show_case_detail;", empty_msg=""))

    program_unit(form, "LOAD_REASONS", fill_poplist_unit(
        "load_reasons", "REASON_CODE", "jf_api.jf_casework_api.list_reason_codes(v_cnt, v_cd, v_lb);",
        [f"v_cd {VC2}", f"v_lb {VC2}"], "v_lb(i)", "Choose a reason", "v_cd(i)"))

    reload = "load_cases(NVL(TO_NUMBER(:CTL.PAGE_NO_C), 1));"
    sel = guard(":CTL.CASE_ID IS NULL", "Select a case in the list first.")
    reason = guard("TRIM(:CTL.REASON_TEXT) IS NULL", "Write the reason first (Case outcome tab).")

    program_unit(form, "DO_START", action_unit(
        "do_start", [sel], ["v_nv NUMBER"],
        "jf_api.jf_crown_api.start_assessment(:CTL.CASE_ID, :CTL.ROW_VER, v_nv);",
        "'Assessment started.'", reload, "ASSESS_START"))
    program_unit(form, "DO_SAVE_NOTES", action_unit(
        "do_save_notes", [sel], ["v_av NUMBER", "v_nv NUMBER"],
        "jf_api.jf_crown_api.save_assessment_version(:CTL.CASE_ID, :CTL.ROW_VER, TRIM(:CTL.NOTES), v_av, v_nv);",
        "'Assessment notes saved as a new version.'", reload, "ASSESS_SAVE"))
    program_unit(form, "DO_SUBMIT", action_unit(
        "do_submit", [sel], ["v_nv NUMBER"],
        "jf_api.jf_crown_api.submit_for_review(:CTL.CASE_ID, :CTL.ROW_VER, v_nv);",
        "'Assessment sent to the supervisor for review.'", reload, "ASSESS_SUBMIT"))
    program_unit(form, "DO_FINALIZE", action_unit(
        "do_finalize", [sel], ["v_nv NUMBER"],
        "jf_api.jf_crown_api.finalize_if_no_review_required(:CTL.CASE_ID, :CTL.ROW_VER, v_nv);",
        "'Assessment finalized.'", reload, "ASSESS_FINALIZE"))
    program_unit(form, "DO_DECIDE", action_unit(
        "do_decide",
        [sel, guard("NVL(:CTL.ALG_LIST, '0') = '0'", "Select an allegation in the list first."),
         guard(":CTL.AVER_ID IS NULL", "Start the assessment first."),
         guard("NVL(:CTL.REASON_CODE, '0') = '0'", "Choose a reason first.")],
        ["v_did NUMBER"],
        "jf_api.jf_crown_api.propose_allegation_decision(TO_NUMBER(:CTL.ALG_LIST), :CTL.AVER_ID, :CTL.DEC_STATUS, "
        ":CTL.REASON_CODE, TRIM(:CTL.DEC_NOTE), NVL(:CTL.REV_REQ, 'N'), v_did);",
        "'Decision proposed.'", ":CTL.DEC_NOTE := NULL; show_case_detail;", "ASSESS_DECIDE"))
    program_unit(form, "DO_CLOSE_REQ", action_unit(
        "do_close_req", [sel, guard("NVL(:CTL.IRQ_LIST, '0') = '0'", "Select an information request first.")],
        ["v_st VARCHAR2(40)"],
        "jf_api.jf_crown_api.review_and_close_info_request(TO_NUMBER(:CTL.IRQ_LIST), v_st);",
        "'Information request closed.'", "load_reqs(:CTL.CASE_ID);", "ASSESS_CLOSE_REQ"))
    program_unit(form, "DO_PROSECUTION", action_unit(
        "do_prosecution", [sel], ["v_nv NUMBER"],
        "jf_api.jf_crown_api.begin_prosecution(:CTL.CASE_ID, :CTL.ROW_VER, v_nv);",
        "'Prosecution begun.'", reload, "ASSESS_BEGIN_PROS"))
    program_unit(form, "DO_PROS_WORK", action_unit(
        "do_pros_work", [sel], ["v_nv NUMBER"],
        "jf_api.jf_crown_api.start_prosecution_work(:CTL.CASE_ID, :CTL.ROW_VER, v_nv);",
        "'Prosecution work started.'", reload, "ASSESS_PROS_WORK"))
    program_unit(form, "DO_REASSESS", action_unit(
        "do_reassess", [sel, reason], ["v_av NUMBER", "v_nv NUMBER"],
        "jf_api.jf_crown_api.initiate_reassessment(:CTL.CASE_ID, :CTL.ROW_VER, TRIM(:CTL.REASON_TEXT), v_av, v_nv);",
        "'Reassessment started.'", ":CTL.REASON_TEXT := NULL; " + reload, "ASSESS_REASSESS"))
    program_unit(form, "DO_CLOSE_PROS", action_unit(
        "do_close_pros", [sel, reason], ["v_nv NUMBER"],
        "jf_api.jf_crown_api.close_prosecution(:CTL.CASE_ID, :CTL.ROW_VER, TRIM(:CTL.REASON_TEXT), v_nv);",
        "'Prosecution closed.'", ":CTL.REASON_TEXT := NULL; " + reload, "ASSESS_CLOSE_PROS"))
    program_unit(form, "DO_ALT", action_unit(
        "do_alt", [sel, reason], ["v_tid NUMBER"],
        "jf_api.jf_crown_api.record_alternative_task(:CTL.CASE_ID, TRIM(:CTL.REASON_TEXT), v_tid);",
        "'Alternative measures recorded.'", ":CTL.REASON_TEXT := NULL;", "ASSESS_ALT"))

    program_unit(form, "SHOW_SECTION", section_unit(
        TABS, ["CV_A1", "CV_A2", "CV_A3"],
        ["load_cases(NVL(TO_NUMBER(:CTL.PAGE_NO_C), 1)); GO_BLOCK('CASES');",
         "GO_ITEM('CTL.BTN_TAB_REQ'); load_reqs(:CTL.CASE_ID);", "GO_ITEM('CTL.REASON_TEXT');"], "ASSESS_SECTION"))

    trigger(form, "WHEN-NEW-FORM-INSTANCE", """
        BEGIN
          DEFAULT_VALUE(NVL(:PARAMETER.UI_TRACE, 'N'), 'GLOBAL.JF_UI_TRACE');
          GO_BLOCK('CASES');
          jf_common.start_shell('Assessment', 'CROWN_ASSESS');
          load_reasons;
          load_cases(1);
          tab_colors(1);
        END;
        """)
    default_menu_triggers(form, refresh_code="load_cases(NVL(TO_NUMBER(:CTL.PAGE_NO_C), 1));",
                          save_code="jf_common.set_status('Each action is saved as soon as it succeeds.');")
    finish_shell(form, "JusticeFlow - Assessment", theme_vas, stacked_canvases=[c1, c2, c3])
    return module
