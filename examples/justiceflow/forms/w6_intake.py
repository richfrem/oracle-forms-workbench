#!/usr/bin/env python3
"""
w6_intake.py (library)
======================

Purpose:
    JF_INTAKE (jf_intake_fmb.xml), Wave 6 master-detail rework of the Crown intake screen. Intake staff pick
    a referral from the list, read its summary and allegations, then begin triage, return it to police for
    correction (with a reason) or accept it and route it to a counsel chosen from a list. No typed case
    numbers, version numbers or idempotency keys.

Calls:
    JF_CASEWORK_API.list_intake_page, get_case_overview, list_case_allegations, list_counsel_choices;
    JF_CROWN_API.begin_triage, return_for_correction, accept_and_route.

Index:
    FORM_FILE, build
"""

import sys
from pathlib import Path
from typing import List

sys.path.insert(0, str(Path(__file__).resolve().parent))
from w6_common import (  # noqa: E402
    C_NAVY, C_WHITE, ET, MAIN_W, MAIN_X, default_menu_triggers, display_item, ensure_canvas, finish_shell, make_shell,
    program_unit, push_button, section_card, text_item, trigger,
)
from w6_cw import (  # noqa: E402
    HEAD_Y, PRIMARY, action_unit, common_units, fill_block, fill_poplist_unit, guard, hidden_item, list_block,
    pager_buttons, poplist, textarea, tlist,
)

FORM_FILE = "jf_intake_fmb.xml"
NUM = "jf_api.jf_types.t_num_tab"
VC2 = "jf_api.jf_types.t_vc2_tab"
Y0 = 146          # first card top
Y1 = Y0 + 194     # lower cards top
X = MAIN_X


def disp(ctl, name, x, y, w, prompt, length=40):
    display_item(ctl, name, x, y, w, h=24, canvas="CV", prompt=prompt, length=length,
                 BackColor=C_WHITE, ForegroundColor=C_NAVY)


def build(theme_vas: List[ET.Element]) -> ET.Element:
    module, form, ctl = make_shell(
        "JF_INTAKE", "JusticeFlow - Intake", "Workspaces / Intake", "Crown intake and triage",
        "Triage referrals from police and route them to counsel", nav_index=5)
    cv = ensure_canvas(form)

    hidden_item(ctl, "BUSY", "Char", 1, "N")
    hidden_item(ctl, "PAGE_NO_I", "Number", 6, "1")
    for n in ("CASE_ID", "ROW_VER"):
        hidden_item(ctl, n, "Number", 12)

    section_card(cv, "R_INT", "Referrals waiting for triage", X, Y0, MAIN_W, 186)
    pager_buttons(ctl, "I", "load_intake", "PAGE_NO_I", "PAGE_INFO_I", X + MAIN_W - 16, Y0 + 4, "CV")
    list_block(form, "INT", 5, [
        ("CORR", "Case reference", 16, 220, 80),
        ("STATUS", "Status", 244, 200, 40),
        ("TIER", "Access level", 452, 140, 30),
        ("RECEIVED", "Received", 600, 190, 40),
        ("ALLEGS", "Allegations", 798, 100, 6, "Number"),
    ], X, Y0 + HEAD_Y, "CV", hidden=[("CASE_ID_L",), ("ROW_VER_L",)], on_select="show_int_detail;")

    section_card(cv, "R_SEL", "Selected referral", X, Y1, 600, 290)
    disp(ctl, "D_ASTATUS", X + 16, Y1 + 44, 160, "Assessment")
    disp(ctl, "D_PSTATUS", X + 186, Y1 + 44, 160, "Prosecution")
    disp(ctl, "D_AGENCY", X + 356, Y1 + 44, 228, "Agency reference", 60)
    disp(ctl, "D_REPVER", X + 16, Y1 + 96, 90, "Report version", 6)
    disp(ctl, "D_ALLEGS", X + 116, Y1 + 96, 90, "Allegations", 6)
    disp(ctl, "D_ASSIGNEE", X + 216, Y1 + 96, 368, "Assigned counsel", 80)
    tlist(ctl, "ALG_LIST", X + 16, Y1 + 148, 568, 84, "CV")
    push_button(ctl, "BTN_TRIAGE", "Begin triage", X + 16, Y1 + 248, w=150, h=28, canvas="CV",
                role="SECONDARY", code="do_triage;")

    section_card(cv, "R_DEC", "Decide", X + 612, Y1, 540, 290)
    textarea(ctl, "REASON_TEXT", X + 628, Y1 + 44, 508, 76, "Reason (required to return a referral)", "CV", 300)
    poplist(ctl, "COUNSEL", X + 628, Y1 + 150, 320, "Route to counsel", [("Choose a counsel", "0")],
            canvas="CV", init="0")
    push_button(ctl, "BTN_RETURN", "Return for correction", X + 628, Y1 + 248, w=200, h=28, canvas="CV",
                role="SECONDARY", code="do_return;")
    push_button(ctl, "BTN_PRIMARY", "Accept and route", X + 612 + 540 - 16 - 180, Y1 + 248, w=180, h=28,
                canvas="CV", role="PRIMARY", **PRIMARY, code="do_route;")

    common_units(form, [])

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
              SUBSTR(v_pn(i) || '   |   ' || v_cd(i) || '   |   ' || NVL(v_tx(i), ''), 1, 200), TO_CHAR(v_ids(i)));
          END LOOP;
          IF v_cnt = 0 THEN
            ADD_LIST_ELEMENT('CTL.ALG_LIST', 1, 'No allegations on this referral.', '0');
          END IF;
        EXCEPTION
          WHEN OTHERS THEN
            show_err(SQLCODE, SQLERRM);
        END load_alleg;
        """)

    program_unit(form, "SHOW_INT_DETAIL", """
        PROCEDURE show_int_detail IS
          v_corr VARCHAR2(80); v_ast VARCHAR2(40); v_pst VARCHAR2(40); v_tier VARCHAR2(10); v_rv NUMBER;
          v_ag VARCHAR2(80); v_rvn NUMBER; v_ac NUMBER; v_dc NUMBER; v_rc NUMBER; v_as VARCHAR2(120);
          v_avid NUMBER; v_avno NUMBER; v_rel VARCHAR2(40);
        BEGIN
          :CTL.CASE_ID := NULL; :CTL.ROW_VER := NULL; :CTL.REASON_TEXT := NULL;
          :CTL.D_ASTATUS := NULL; :CTL.D_PSTATUS := NULL; :CTL.D_AGENCY := NULL; :CTL.D_REPVER := NULL;
          :CTL.D_ALLEGS := NULL; :CTL.D_ASSIGNEE := NULL;
          IF :INT.CASE_ID_L IS NOT NULL THEN
            jf_api.jf_casework_api.get_case_overview(:INT.CASE_ID_L, v_corr, v_ast, v_pst, v_tier, v_rv, v_ag, v_rvn,
                                                    v_ac, v_dc, v_rc, v_as, v_avid, v_avno, v_rel);
            :CTL.CASE_ID := :INT.CASE_ID_L;
            :CTL.ROW_VER := v_rv;
            :CTL.D_ASTATUS := lbl(v_ast); :CTL.D_PSTATUS := lbl(v_pst); :CTL.D_AGENCY := v_ag;
            :CTL.D_REPVER := TO_CHAR(v_rvn); :CTL.D_ALLEGS := TO_CHAR(v_ac);
            :CTL.D_ASSIGNEE := NVL(v_as, 'Not assigned yet');
          END IF;
          load_alleg(:CTL.CASE_ID);
        EXCEPTION
          WHEN OTHERS THEN
            show_err(SQLCODE, SQLERRM);
        END show_int_detail;
        """)

    program_unit(form, "LOAD_INTAKE", fill_block(
        "load_intake", "INT",
        "jf_api.jf_casework_api.list_intake_page(v_pg, 5, v_total, v_cnt, v_id, v_corr, v_st, v_tr, v_rv, v_rc, v_ac);",
        [("CASE_ID_L", "v_id(i)"), ("ROW_VER_L", "v_rv(i)"), ("CORR", "v_corr(i)"), ("STATUS", "lbl(v_st(i))"),
         ("TIER", "tier_word(v_tr(i))"), ("RECEIVED", "v_rc(i)"), ("ALLEGS", "v_ac(i)")],
        decls=[f"v_id {NUM}", f"v_corr {VC2}", f"v_st {VC2}", f"v_tr {VC2}", f"v_rv {NUM}", f"v_rc {VC2}",
               f"v_ac {NUM}"],
        page_size=5, page_item="PAGE_NO_I", info_item="PAGE_INFO_I", after="show_int_detail;", empty_msg=""))

    program_unit(form, "LOAD_COUNSEL", fill_poplist_unit(
        "load_counsel", "COUNSEL", "jf_api.jf_casework_api.list_counsel_choices(v_cnt, v_id, v_nm);",
        [f"v_id {NUM}", f"v_nm {VC2}"], "v_nm(i)", "Choose a counsel", "TO_CHAR(v_id(i))"))

    reload = "load_intake(NVL(TO_NUMBER(:CTL.PAGE_NO_I), 1));"
    sel = guard(":CTL.CASE_ID IS NULL", "Select a referral in the list first.")
    program_unit(form, "DO_TRIAGE", action_unit(
        "do_triage", [sel], ["v_nv NUMBER"],
        "jf_api.jf_crown_api.begin_triage(:CTL.CASE_ID, :CTL.ROW_VER, v_nv);",
        "'Triage started.'", reload, "INTAKE_TRIAGE"))
    program_unit(form, "DO_RETURN", action_unit(
        "do_return", [sel, guard("TRIM(:CTL.REASON_TEXT) IS NULL", "Write the reason for returning the referral first.")],
        ["v_ev NUMBER", "v_nv NUMBER"],
        "jf_api.jf_crown_api.return_for_correction(:CTL.CASE_ID, :CTL.ROW_VER, TRIM(:CTL.REASON_TEXT), "
        "new_key('RET', :CTL.CASE_ID), v_ev, v_nv);",
        "'Referral returned to police for correction.'", reload, "INTAKE_RETURN"))
    program_unit(form, "DO_ROUTE", action_unit(
        "do_route", [sel, guard("NVL(:CTL.COUNSEL, '0') = '0'", "Choose a counsel first.")],
        ["v_aid NUMBER", "v_nv NUMBER"],
        "jf_api.jf_crown_api.accept_and_route(:CTL.CASE_ID, :CTL.ROW_VER, TO_NUMBER(:CTL.COUNSEL), "
        "TRIM(:CTL.REASON_TEXT), v_aid, v_nv);",
        "'Referral accepted and routed to counsel.'", reload, "INTAKE_ROUTE"))

    trigger(form, "WHEN-NEW-FORM-INSTANCE", """
        BEGIN
          DEFAULT_VALUE(NVL(:PARAMETER.UI_TRACE, 'N'), 'GLOBAL.JF_UI_TRACE');
          GO_BLOCK('INT');
          jf_common.start_shell('Intake', 'CROWN_INTAKE');
          load_counsel;
          load_intake(1);
        END;
        """)
    default_menu_triggers(form, refresh_code="load_intake(NVL(TO_NUMBER(:CTL.PAGE_NO_I), 1));",
                          save_code="jf_common.set_status('Each action is saved as soon as it succeeds.');")
    finish_shell(form, "JusticeFlow - Intake", theme_vas)
    return module
