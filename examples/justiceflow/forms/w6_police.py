#!/usr/bin/env python3
"""
w6_police.py (library)
======================

Purpose:
    JF_POLICE_REPORT (jf_police_report_fmb.xml), Wave 6 master-detail rework of the Wave 5 Police RCC screen.
    An officer picks one of their investigations from a list and works on its report (RCC): edit the
    narrative, add allegations against a person chosen from a list, send it for unit review, certify and
    submit it, or return a draft. No typed ids, no idempotency keys on screen, no action codes.

Tabs:
    1 My investigations : investigation list; report card; allegations card
    2 Information requests : Crown questions for the officer to answer; Crown progress notices
    3 New investigation : start an investigation and its first draft report

Calls (JF_API.JF_CASEWORK_API unless noted):
    list_my_investigations_page, get_rcc_overview, list_report_allegations, list_party_choices,
    list_open_info_requests, list_released_notices; JF_POLICE_API.start_investigation, create_rcc_draft,
    revise_rcc_draft, add_report_allegation, submit_unit_review, certify_submit, return_draft,
    respond_info_request.

Index:
    FORM_FILE, build
"""

import sys
from pathlib import Path
from typing import List

sys.path.insert(0, str(Path(__file__).resolve().parent))
from w6_common import (  # noqa: E402
    C_BG, C_MUTED, C_NAVY, C_WHITE, ET, MAIN_W, MAIN_X, bean_item, card_rect, default_menu_triggers, display_item, el,
    finish_shell, make_shell, program_unit, push_button, section_card, static_text, text_item, trigger,
)
from w6_cw import (  # noqa: E402
    HEAD_Y, PRIMARY, action_unit, common_units, fill_block, fill_poplist_unit, guard, hidden_item, list_block,
    pager_buttons, poplist, section_unit, stacked_canvas, tab_button, textarea, tlist,
)

FORM_FILE = "jf_police_report_fmb.xml"
NUM = "jf_api.jf_types.t_num_tab"
VC2 = "jf_api.jf_types.t_vc2_tab"
TABS = ["BTN_TAB_INV", "BTN_TAB_REQ", "BTN_TAB_NEW"]


def build(theme_vas: List[ET.Element]) -> ET.Element:
    module, form, ctl = make_shell(
        "JF_POLICE_REPORT", "JusticeFlow - Police RCC", "Workspaces / Police RCC", "Police investigations",
        "Your investigations and their reports to Crown", nav_index=4)
    cv = el(form, "Canvas", Name="CV", CanvasType="Content", WindowName="WIN", Width=1400, Height=680,
            ViewportWidth=1400, ViewportHeight=680, VisualAttributeName="BCDS_VA_CANVAS", BackColor=C_BG)
    c1 = stacked_canvas("CV_INV", True)
    c2 = stacked_canvas("CV_REQ", False)
    c3 = stacked_canvas("CV_NEW", False)

    hidden_item(ctl, "BUSY", "Char", 1, "N")
    hidden_item(ctl, "PAGE_NO_I", "Number", 6, "1")
    for n in ("REPORT_ID", "VER_ID", "ROW_VER", "CORR_ID"):
        hidden_item(ctl, n, "Number" if n != "CORR_ID" else "Char", 80)

    tab_button(ctl, "BTN_TAB_INV", "My investigations", MAIN_X, 170, "show_section(1);")
    tab_button(ctl, "BTN_TAB_REQ", "Information requests", MAIN_X + 178, 190, "show_section(2);")
    tab_button(ctl, "BTN_TAB_NEW", "New investigation", MAIN_X + 376, 170, "show_section(3);")

    # ---- Section 1: investigations, report, allegations ------------------------------------------
    card_rect(c1, "R_BAR", 0, 0, MAIN_W, 48)
    bean_item(ctl, "BAR", "jf.components.JfProcessBar", 12, 4, MAIN_W - 24, 40, canvas="CV_INV")
    section_card(c1, "R_INV", "Investigations of your unit", 0, 56, MAIN_W, 130)
    pager_buttons(ctl, "I", "load_inv", "PAGE_NO_I", "PAGE_INFO_I", MAIN_W - 16, 60, "CV_INV")
    list_block(form, "INV", 3, [
        ("INV_REF", "Reference", 16, 170, 60),
        ("TITLE", "Investigation", 194, 340, 200),
        ("STATUS", "Status", 542, 140, 40),
        ("TIER", "Access level", 690, 130, 30),
        ("RSTATUS", "Report", 828, 170, 40),
    ], 0, HEAD_Y + 56, "CV_INV", hidden=[("INV_ID",), ("RPT_ID",)], on_select="show_inv_detail;")

    section_card(c1, "R_RPT", "Report to Crown", 0, 194, 620, 266)
    text_item(ctl, "AGENCY_REF", 16, 194 + 44, 150, "Agency reference", length=60, h=24, canvas="CV_INV")
    display_item(ctl, "D_STATUS", 176, 194 + 44, 140, h=24, canvas="CV_INV", prompt="Report status", length=40,
                 BackColor=C_WHITE, ForegroundColor=C_NAVY)
    display_item(ctl, "D_VERSION", 326, 194 + 44, 70, h=24, canvas="CV_INV", prompt="Version", length=6,
                 BackColor=C_WHITE, ForegroundColor=C_NAVY)
    display_item(ctl, "D_SUBMITTED", 406, 194 + 44, 198, h=24, canvas="CV_INV", prompt="Submitted", length=40,
                 BackColor=C_WHITE, ForegroundColor=C_NAVY)
    textarea(ctl, "NARRATIVE", 16, 194 + 96, 588, 60, "Report narrative", "CV_INV", 400)
    text_item(ctl, "REASON_TEXT", 16, 194 + 182, 588, "Reason (needed to return a draft)", length=300, h=24,
              canvas="CV_INV")
    push_button(ctl, "BTN_SAVE_DRAFT", "Save draft", 16, 194 + 226, w=110, h=28, canvas="CV_INV",
                role="PRIMARY", **PRIMARY, code="do_save_draft;")
    push_button(ctl, "BTN_UNIT_REV", "Submit for review", 134, 194 + 226, w=160, h=28, canvas="CV_INV",
                role="SECONDARY", code="do_unit_review;")
    push_button(ctl, "BTN_CERTIFY", "Certify and submit", 302, 194 + 226, w=168, h=28, canvas="CV_INV",
                role="SECONDARY", code="do_certify;")
    push_button(ctl, "BTN_RETURN", "Return draft", 478, 194 + 226, w=126, h=28, canvas="CV_INV",
                role="SECONDARY", code="do_return;")

    section_card(c1, "R_ALG", "Allegations on this report", 632, 194, 520, 266)
    tlist(ctl, "ALG_LIST", 632 + 16, 194 + 40, 488, 84, "CV_INV")
    poplist(ctl, "PARTY", 632 + 16, 194 + 150, 250, "Person", [("Choose a person", "0")], canvas="CV_INV",
            init="0")
    text_item(ctl, "A_CODE", 632 + 278, 194 + 150, 110, "Charge code", length=40, h=26, canvas="CV_INV")
    text_item(ctl, "A_DESC", 632 + 16, 194 + 196, 488, "What is alleged", length=300, h=24, canvas="CV_INV")
    push_button(ctl, "BTN_ADD_ALG", "Add allegation", 632 + 520 - 16 - 150, 194 + 228, w=150, h=28,
                canvas="CV_INV", role="SECONDARY", code="do_add_alleg;")

    # ---- Section 2: information requests and notices ------------------------------------------------
    section_card(c2, "R_IRQ", "Questions from Crown waiting for your answer", 0, 0, MAIN_W, 186)
    list_block(form, "IRQ", 5, [
        ("Q_CASE", "Case reference", 16, 190, 80),
        ("Q_PROMPT", "Question", 214, 520, 300),
        ("Q_DUE", "Respond by", 742, 190, 40),
        ("Q_STATUS", "Status", 940, 140, 40),
    ], 0, HEAD_Y, "CV_REQ", hidden=[("Q_ID",)], on_select="show_irq_detail;")
    section_card(c2, "R_RESP", "Your answer", 0, 194, 700, 266)
    textarea(ctl, "RESP_TEXT", 16, 194 + 44, 668, 120, "Answer to the selected question (required)", "CV_REQ", 300)
    push_button(ctl, "BTN_RESPOND", "Send answer", 700 - 16 - 170, 194 + 190, w=170, h=28, canvas="CV_REQ",
                role="PRIMARY", **PRIMARY, code="do_respond;")
    section_card(c2, "R_NOT", "Crown notices for the selected case", 712, 194, 440, 266)
    tlist(ctl, "NOTICE_LIST", 712 + 16, 194 + 40, 408, 190, "CV_REQ")

    # ---- Section 3: new investigation --------------------------------------------------------------
    section_card(c3, "R_NEW", "Start an investigation", 0, 0, 760, 330)
    text_item(ctl, "N_EXT", 16, 44, 240, "Investigation reference", length=60, h=24, canvas="CV_NEW")
    text_item(ctl, "N_TITLE", 272, 44, 470, "Title", length=200, h=24, canvas="CV_NEW")
    poplist(ctl, "N_TIER", 16, 96, 240, "Access level", [("Working", "P2"), ("Privileged", "P3")],
            canvas="CV_NEW", init="P2")
    text_item(ctl, "N_AGENCY", 272, 96, 240, "Agency reference", length=60, h=24, canvas="CV_NEW")
    textarea(ctl, "N_NARR", 16, 148, 726, 90, "First report narrative (optional)", "CV_NEW", 400)
    push_button(ctl, "BTN_START", "Start investigation", 760 - 16 - 200, 270, w=200, h=28, canvas="CV_NEW",
                role="PRIMARY", **PRIMARY, code="do_start;")
    static_text(c3, "T_NEW_NOTE", "A draft report is created when you add a narrative.", 16, 300, size=1000,
                weight="Medium", color=C_MUTED)

    # ---- PL/SQL ---------------------------------------------------------------------------------
    common_units(form, TABS)

    program_unit(form, "LOAD_ALLEG", f"""
        PROCEDURE load_alleg(p_ver IN NUMBER) IS
          v_cnt NUMBER := 0;
          v_ids {NUM}; v_pids {NUM}; v_pn {VC2}; v_cd {VC2}; v_ds {VC2};
        BEGIN
          CLEAR_LIST('CTL.ALG_LIST');
          IF p_ver IS NULL THEN
            RETURN;
          END IF;
          jf_api.jf_casework_api.list_report_allegations(p_ver, v_cnt, v_ids, v_pids, v_pn, v_cd, v_ds);
          FOR i IN 1 .. v_cnt LOOP
            ADD_LIST_ELEMENT('CTL.ALG_LIST', i,
              SUBSTR(v_pn(i) || '   |   ' || v_cd(i) || '   |   ' || v_ds(i), 1, 200), TO_CHAR(v_ids(i)));
          END LOOP;
          IF v_cnt = 0 THEN
            ADD_LIST_ELEMENT('CTL.ALG_LIST', 1, 'No allegations on this report yet.', '0');
          END IF;
        EXCEPTION
          WHEN OTHERS THEN
            show_err(SQLCODE, SQLERRM);
        END load_alleg;
        """)

    program_unit(form, "SET_BAR", """
        PROCEDURE set_bar IS
          v_s VARCHAR2(400); v_t VARCHAR2(400); v_d VARCHAR2(400);
        BEGIN
          v_s := 'Investigation|RCC Draft|Unit Review|Submitted|Acknowledged';
          v_t := 'unknown|unknown|unknown|unknown|unknown';
          IF :INV.INV_ID IS NOT NULL THEN
            BEGIN
              jf_api.jf_process_api.get_process_bar('POLICE', :INV.INV_ID, v_s, v_t, v_d);
            EXCEPTION
              WHEN OTHERS THEN
                v_t := 'unknown|unknown|unknown|unknown|unknown';  -- not authorised or not found: never shown as not started
            END;
          END IF;
          SET_CUSTOM_PROPERTY('CTL.BAR', 1, 'STAGES', v_s);
          SET_CUSTOM_PROPERTY('CTL.BAR', 1, 'STATES', LOWER(v_t));
          SET_CUSTOM_PROPERTY('CTL.BAR', 1, 'FONT_SIZE', '12');
          jf_common.trace_line('PROCESS_BAR ctx=POLICE key=' || :INV.INV_ID || ' states=' || LOWER(v_t));
        END set_bar;
        """)

    program_unit(form, "SHOW_INV_DETAIL", f"""
        PROCEDURE show_inv_detail IS
          v_ag VARCHAR2(80); v_st VARCHAR2(40); v_rv NUMBER; v_inv NUMBER; v_corr VARCHAR2(80);
          v_vid NUMBER; v_vno NUMBER; v_nar VARCHAR2(4000); v_ac NUMBER; v_sub VARCHAR2(60);
        BEGIN
          :CTL.REPORT_ID := NULL; :CTL.VER_ID := NULL; :CTL.ROW_VER := NULL; :CTL.CORR_ID := NULL;
          :CTL.AGENCY_REF := NULL; :CTL.D_STATUS := NULL; :CTL.D_VERSION := NULL; :CTL.D_SUBMITTED := NULL;
          :CTL.NARRATIVE := NULL; :CTL.REASON_TEXT := NULL;
          IF :INV.INV_ID IS NOT NULL AND :INV.RPT_ID IS NOT NULL THEN
            jf_api.jf_casework_api.get_rcc_overview(:INV.RPT_ID, v_ag, v_st, v_rv, v_inv, v_corr, v_vid, v_vno,
                                                   v_nar, v_ac, v_sub);
            :CTL.REPORT_ID := :INV.RPT_ID;  :CTL.VER_ID := v_vid;  :CTL.ROW_VER := v_rv;
            :CTL.CORR_ID := v_corr;         :CTL.AGENCY_REF := v_ag;
            :CTL.D_STATUS := lbl(v_st);     :CTL.D_VERSION := TO_CHAR(v_vno);
            :CTL.D_SUBMITTED := NVL(v_sub, 'Not yet submitted');
            :CTL.NARRATIVE := v_nar;
          END IF;
          load_alleg(:CTL.VER_ID);
          set_bar;
        EXCEPTION
          WHEN OTHERS THEN
            show_err(SQLCODE, SQLERRM);
        END show_inv_detail;
        """)

    program_unit(form, "STATUS_VA", """
        -- same colour language as the process bar: green done/final, blue in progress, amber waiting/returned, grey not started
        FUNCTION status_va(p_code IN VARCHAR2) RETURN VARCHAR2 IS
        BEGIN
          RETURN CASE p_code
            WHEN 'ACKNOWLEDGED' THEN 'BCDS_VA_SUCCESS'
            WHEN 'DRAFT'        THEN 'BCDS_VA_INFO'
            WHEN 'UNIT_REVIEW'  THEN 'BCDS_VA_INFO'
            WHEN 'SUBMITTED'    THEN 'BCDS_VA_WARNING'
            WHEN 'RETURNED'     THEN 'BCDS_VA_WARNING'
            WHEN 'SUPERSEDED'   THEN 'BCDS_VA_DISABLED'
            ELSE 'BCDS_VA_TEXT' END;
        END status_va;
        """)

    program_unit(form, "LOAD_INV", fill_block(
        "load_inv", "INV",
        "jf_api.jf_casework_api.list_my_investigations_page(v_pg, 3, v_total, v_cnt, v_id, v_ref, v_ti, v_st, "
        "v_tr, v_iv, v_rid, v_rst, v_rv);",
        [("INV_ID", "v_id(i)"), ("INV_REF", "v_ref(i)"), ("TITLE", "v_ti(i)"), ("STATUS", "lbl(v_st(i))"),
         ("TIER", "tier_word(v_tr(i))"), ("RPT_ID", "v_rid(i)"), ("RSTATUS", "NVL(lbl(v_rst(i)), 'No report yet')")],
        decls=[f"v_id {NUM}", f"v_ref {VC2}", f"v_ti {VC2}", f"v_st {VC2}", f"v_tr {VC2}", f"v_iv {NUM}",
               f"v_rid {NUM}", f"v_rst {VC2}", f"v_rv {NUM}"],
        page_size=3, page_item="PAGE_NO_I", info_item="PAGE_INFO_I", after="show_inv_detail;", empty_msg="",
        row_extra="              SET_ITEM_INSTANCE_PROPERTY('INV.RSTATUS', v_n, VISUAL_ATTRIBUTE, status_va(v_rst(i)));\n"))

    program_unit(form, "SHOW_IRQ_DETAIL", f"""
        PROCEDURE show_irq_detail IS
          v_cnt NUMBER := 0; v_w {VC2}; v_e {VC2};
        BEGIN
          CLEAR_LIST('CTL.NOTICE_LIST');
          IF :IRQ.Q_ID IS NULL THEN
            RETURN;
          END IF;
          jf_api.jf_casework_api.list_released_notices(:IRQ.Q_CASE, v_cnt, v_w, v_e);
          FOR i IN 1 .. v_cnt LOOP
            ADD_LIST_ELEMENT('CTL.NOTICE_LIST', i, SUBSTR(v_w(i) || '   |   ' || lbl(v_e(i)), 1, 200), TO_CHAR(i));
          END LOOP;
          IF v_cnt = 0 THEN
            ADD_LIST_ELEMENT('CTL.NOTICE_LIST', 1, 'No notices from Crown yet.', '0');
          END IF;
        EXCEPTION
          WHEN OTHERS THEN
            show_err(SQLCODE, SQLERRM);
        END show_irq_detail;
        """)

    program_unit(form, "LOAD_IRQ", fill_block(
        "load_irq", "IRQ",
        "jf_api.jf_casework_api.list_open_info_requests(v_cnt, v_id, v_corr, v_pr, v_due, v_st);",
        [("Q_ID", "v_id(i)"), ("Q_CASE", "v_corr(i)"), ("Q_PROMPT", "v_pr(i)"), ("Q_DUE", "v_due(i)"),
         ("Q_STATUS", "lbl(v_st(i))")],
        decls=[f"v_id {NUM}", f"v_corr {VC2}", f"v_pr {VC2}", f"v_due {VC2}", f"v_st {VC2}"],
        paged=False, after="show_irq_detail;", empty_msg=""))

    program_unit(form, "LOAD_PARTIES", fill_poplist_unit(
        "load_parties", "PARTY", "jf_api.jf_casework_api.list_party_choices(v_cnt, v_id, v_nm, v_rf);",
        [f"v_id {NUM}", f"v_nm {VC2}", f"v_rf {VC2}"], "v_nm(i) || ' (' || v_rf(i) || ')'", "Choose a person",
        "TO_CHAR(v_id(i))"))

    program_unit(form, "DO_SAVE_DRAFT", action_unit(
        "do_save_draft",
        [guard(":INV.INV_ID IS NULL", "Select an investigation first."),
         guard("TRIM(:CTL.NARRATIVE) IS NULL", "Write the report narrative first.")],
        ["v_rid NUMBER", "v_rvid NUMBER", "v_nv NUMBER"],
        """IF :CTL.REPORT_ID IS NULL THEN
            jf_api.jf_police_api.create_rcc_draft(:INV.INV_ID, :CTL.AGENCY_REF, TRIM(:CTL.NARRATIVE), v_rid, v_rvid);
          ELSE
            jf_api.jf_police_api.revise_rcc_draft(:CTL.REPORT_ID, :CTL.ROW_VER, TRIM(:CTL.NARRATIVE), v_nv);
          END IF;""",
        "'Draft report saved.'", "load_inv(NVL(TO_NUMBER(:CTL.PAGE_NO_I), 1));", "POLICE_SAVE_DRAFT"))

    program_unit(form, "DO_UNIT_REVIEW", action_unit(
        "do_unit_review",
        [guard(":CTL.REPORT_ID IS NULL", "Select an investigation with a draft report first.")],
        ["v_nv NUMBER"],
        "jf_api.jf_police_api.submit_unit_review(:CTL.REPORT_ID, :CTL.ROW_VER, v_nv);",
        "'Report sent for unit review.'", "load_inv(NVL(TO_NUMBER(:CTL.PAGE_NO_I), 1));", "POLICE_UNIT_REVIEW"))

    program_unit(form, "DO_CERTIFY", action_unit(
        "do_certify",
        [guard(":CTL.REPORT_ID IS NULL", "Select an investigation with a report first.")],
        ["v_ev NUMBER", "v_nv NUMBER"],
        "jf_api.jf_police_api.certify_submit(:CTL.REPORT_ID, :CTL.ROW_VER, new_key('CERT', :CTL.REPORT_ID), v_ev, v_nv);",
        "'Report certified and submitted to Crown.'", "load_inv(NVL(TO_NUMBER(:CTL.PAGE_NO_I), 1));",
        "POLICE_CERTIFY"))

    program_unit(form, "DO_RETURN", action_unit(
        "do_return",
        [guard(":CTL.REPORT_ID IS NULL", "Select an investigation with a report first."),
         guard("TRIM(:CTL.REASON_TEXT) IS NULL", "Write the reason for returning the draft first.")],
        ["v_nv NUMBER"],
        "jf_api.jf_police_api.return_draft(:CTL.REPORT_ID, :CTL.ROW_VER, TRIM(:CTL.REASON_TEXT), v_nv);",
        "'Draft returned.'", "load_inv(NVL(TO_NUMBER(:CTL.PAGE_NO_I), 1));", "POLICE_RETURN"))

    program_unit(form, "DO_ADD_ALLEG", action_unit(
        "do_add_alleg",
        [guard(":CTL.VER_ID IS NULL", "Select an investigation with a draft report first."),
         guard("NVL(:CTL.PARTY, '0') = '0'", "Choose the person first."),
         guard("TRIM(:CTL.A_CODE) IS NULL OR TRIM(:CTL.A_DESC) IS NULL",
               "Enter the charge code and what is alleged first.")],
        ["v_aid NUMBER"],
        "jf_api.jf_police_api.add_report_allegation(:CTL.VER_ID, TO_NUMBER(:CTL.PARTY), TRIM(:CTL.A_CODE), "
        "TRIM(:CTL.A_DESC), v_aid);",
        "'Allegation added.'", ":CTL.A_CODE := NULL; :CTL.A_DESC := NULL; load_alleg(:CTL.VER_ID);",
        "POLICE_ADD_ALLEGATION"))

    program_unit(form, "DO_RESPOND", action_unit(
        "do_respond",
        [guard(":IRQ.Q_ID IS NULL", "Select a question first."),
         guard("TRIM(:CTL.RESP_TEXT) IS NULL", "Write your answer first.")],
        ["v_rid NUMBER", "v_ev NUMBER"],
        "jf_api.jf_police_api.respond_info_request(:IRQ.Q_ID, TRIM(:CTL.RESP_TEXT), NULL, new_key('RESP', :IRQ.Q_ID), "
        "v_rid, v_ev);",
        "'Answer sent to Crown.'", ":CTL.RESP_TEXT := NULL; load_irq;", "POLICE_RESPOND"))

    program_unit(form, "SHOW_SECTION", section_unit(
        TABS, ["CV_INV", "CV_REQ", "CV_NEW"],
        ["load_inv(NVL(TO_NUMBER(:CTL.PAGE_NO_I), 1)); GO_BLOCK('INV');",
         "load_irq;", "GO_ITEM('CTL.N_EXT');"], "POLICE_SECTION"))

    program_unit(form, "DO_START", action_unit(
        "do_start",
        [guard("TRIM(:CTL.N_EXT) IS NULL OR TRIM(:CTL.N_TITLE) IS NULL",
               "Enter the investigation reference and title first.")],
        ["v_id NUMBER", "v_corr VARCHAR2(80)", "v_rid NUMBER", "v_rvid NUMBER"],
        """jf_api.jf_police_api.start_investigation(TRIM(:CTL.N_EXT), TRIM(:CTL.N_TITLE), NVL(:CTL.N_TIER, 'P2'),
                                                   v_id, v_corr);
          IF TRIM(:CTL.N_NARR) IS NOT NULL THEN
            jf_api.jf_police_api.create_rcc_draft(v_id, :CTL.N_AGENCY, TRIM(:CTL.N_NARR), v_rid, v_rvid);
          END IF;""",
        "'Investigation started.'",
        ":CTL.N_EXT := NULL; :CTL.N_TITLE := NULL; :CTL.N_AGENCY := NULL; :CTL.N_NARR := NULL; show_section(1);",
        "POLICE_START"))

    program_unit(form, "REFRESH_ALL", """
        PROCEDURE refresh_all IS
        BEGIN
          IF NVL(:SYSTEM.CURSOR_BLOCK, 'X') = 'IRQ' THEN
            load_irq;
          ELSE
            load_inv(NVL(TO_NUMBER(:CTL.PAGE_NO_I), 1));
          END IF;
        END refresh_all;
        """)

    trigger(form, "WHEN-NEW-FORM-INSTANCE", """
        BEGIN
          DEFAULT_VALUE(NVL(:PARAMETER.UI_TRACE, 'N'), 'GLOBAL.JF_UI_TRACE');
          GO_BLOCK('INV');
          jf_common.start_shell('Police RCC', 'POLICE_RCC');
          load_parties;
          load_inv(1);
          tab_colors(1);
        END;
        """)
    default_menu_triggers(form, refresh_code="refresh_all;",
                          save_code="jf_common.set_status('Each action is saved as soon as it succeeds.');")
    finish_shell(form, "JusticeFlow - Police RCC", theme_vas, stacked_canvases=[c1, c2, c3])
    return module
