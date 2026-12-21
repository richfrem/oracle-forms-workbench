#!/usr/bin/env python3
"""
w6_review.py (library)
======================

Purpose:
    JF_REVIEW (jf_review_fmb.xml), Wave 6 master-detail rework of the supervisor review and release screen.
    The supervisor picks an assessment waiting for review, reads the case, then approves it and prepares the
    release in one step, returns it for revision, confirms the release with the instrument reference,
    reassigns the case to a counsel chosen from a list, or approves a reopening. No typed ids.

Release hand-over: approving a version and preparing its exact release snapshot are two API calls made in
    one action; the release id they return is kept in a hidden item until "Confirm release" completes (the
    case may leave the queue once approved). Database gap: JF_CASEWORK_API does not return a pending release
    id, so a release prepared in an earlier session cannot be confirmed from here.

Calls:
    JF_CASEWORK_API.list_review_queue, get_case_overview, list_case_allegations, list_counsel_choices;
    JF_REVIEW_API.approve_decision_version, approve_exact_snapshot, return_for_revision,
    confirm_instrument_and_release, reassign_case, approve_reopen.

Index:
    FORM_FILE, build
"""

import sys
from pathlib import Path
from typing import List

sys.path.insert(0, str(Path(__file__).resolve().parent))
from w6_common import (  # noqa: E402
    C_NAVY, C_WHITE, ET, MAIN_W, MAIN_X, default_menu_triggers, display_item, ensure_canvas, finish_shell,
    make_shell, program_unit, push_button, section_card, text_item, trigger,
)
from w6_cw import (  # noqa: E402
    HEAD_Y, PRIMARY, action_unit, common_units, fill_block, fill_poplist_unit, guard, hidden_item, list_block,
    pager_buttons, poplist, textarea, tlist,
)

FORM_FILE = "jf_review_fmb.xml"
NUM = "jf_api.jf_types.t_num_tab"
VC2 = "jf_api.jf_types.t_vc2_tab"
Y0 = 146
Y1 = Y0 + 194
X = MAIN_X


def disp(ctl, name, x, y, w, prompt, length=40):
    display_item(ctl, name, x, y, w, h=24, canvas="CV", prompt=prompt, length=length,
                 BackColor=C_WHITE, ForegroundColor=C_NAVY)


def build(theme_vas: List[ET.Element]) -> ET.Element:
    module, form, ctl = make_shell(
        "JF_REVIEW", "JusticeFlow - Review", "Workspaces / Review", "Supervisor review and release",
        "Approve or return assessments, release instruments and reassign cases", nav_index=7)
    cv = ensure_canvas(form)

    hidden_item(ctl, "BUSY", "Char", 1, "N")
    hidden_item(ctl, "PAGE_NO_R", "Number", 6, "1")
    for n in ("CASE_ID", "AVER_ID", "ROW_VER", "RELEASE_ID"):
        hidden_item(ctl, n, "Number", 12)
    hidden_item(ctl, "REL_CASE", "Char", 80)

    section_card(cv, "R_REV", "Assessments waiting for your review", X, Y0, MAIN_W, 186)
    pager_buttons(ctl, "R", "load_queue", "PAGE_NO_R", "PAGE_INFO_R", X + MAIN_W - 16, Y0 + 4, "CV")
    list_block(form, "REV", 5, [
        ("CORR", "Case reference", 16, 230, 80),
        ("BY", "Submitted by", 254, 280, 120),
        ("AT", "Submitted", 542, 200, 40),
    ], X, Y0 + HEAD_Y, "CV", hidden=[("AVER_ID_L",), ("CASE_ID_L",)], on_select="show_rev_detail;")

    section_card(cv, "R_SEL", "Selected case", X, Y1, 540, 290)
    disp(ctl, "D_CORR", X + 16, Y1 + 44, 168, "Case reference", 80)
    disp(ctl, "D_ASTATUS", X + 194, Y1 + 44, 158, "Assessment")
    disp(ctl, "D_PSTATUS", X + 362, Y1 + 44, 158, "Prosecution")
    disp(ctl, "D_ALLEGS", X + 16, Y1 + 96, 80, "Allegations", 6)
    disp(ctl, "D_REVREQ", X + 106, Y1 + 96, 100, "Needs review", 6)
    disp(ctl, "D_ASSIGNEE", X + 216, Y1 + 96, 304, "Assigned counsel", 80)
    tlist(ctl, "ALG_LIST", X + 16, Y1 + 148, 508, 110, "CV")

    section_card(cv, "R_ACT", "Review and release", X + 552, Y1, 600, 290)
    textarea(ctl, "COMMENT_TEXT", X + 568, Y1 + 44, 568, 56, "Comment or reason", "CV", 300)
    push_button(ctl, "BTN_PRIMARY", "Approve and prepare release", X + 568, Y1 + 114, w=240, h=28, canvas="CV",
                role="PRIMARY", **PRIMARY, code="do_approve;")
    push_button(ctl, "BTN_RETURN", "Return for revision", X + 816, Y1 + 114, w=170, h=28, canvas="CV",
                role="SECONDARY", code="do_return;")
    push_button(ctl, "BTN_REOPEN", "Approve reopen", X + 994, Y1 + 114, w=142, h=28, canvas="CV",
                role="SECONDARY", code="do_reopen;")
    poplist(ctl, "COUNSEL", X + 568, Y1 + 170, 300, "Reassign to", [("Choose a counsel", "0")], canvas="CV",
            init="0")
    push_button(ctl, "BTN_REASSIGN", "Reassign case", X + 884, Y1 + 168, w=150, h=28, canvas="CV",
                role="SECONDARY", code="do_reassign;")
    text_item(ctl, "INSTRUMENT_REF", X + 568, Y1 + 230, 210, "Instrument reference", length=80, h=24, canvas="CV")
    disp(ctl, "D_RELEASE", X + 788, Y1 + 230, 190, "Release prepared", 80)
    push_button(ctl, "BTN_RELEASE", "Confirm release", X + 986, Y1 + 228, w=150, h=28, canvas="CV",
                role="SECONDARY", code="do_release;")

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
              SUBSTR(v_pn(i) || '   |   ' || v_cd(i) || '   |   ' || lbl(NVL(v_ds(i), 'PENDING'))
                     || '   |   ' || NVL(lbl(v_rc(i)), 'No reason yet'), 1, 200), TO_CHAR(v_ids(i)));
          END LOOP;
          IF v_cnt = 0 THEN
            ADD_LIST_ELEMENT('CTL.ALG_LIST', 1, 'No allegations on this case.', '0');
          END IF;
        EXCEPTION
          WHEN OTHERS THEN
            show_err(SQLCODE, SQLERRM);
        END load_alleg;
        """)

    program_unit(form, "SHOW_REV_DETAIL", """
        PROCEDURE show_rev_detail IS
          v_corr VARCHAR2(80); v_ast VARCHAR2(40); v_pst VARCHAR2(40); v_tier VARCHAR2(10); v_rv NUMBER;
          v_ag VARCHAR2(80); v_rvn NUMBER; v_ac NUMBER; v_dc NUMBER; v_rc NUMBER; v_as VARCHAR2(120);
          v_avid NUMBER; v_avno NUMBER; v_rel VARCHAR2(40);
        BEGIN
          :CTL.CASE_ID := NULL; :CTL.AVER_ID := NULL; :CTL.ROW_VER := NULL;
          :CTL.D_CORR := NULL; :CTL.D_ASTATUS := NULL; :CTL.D_PSTATUS := NULL; :CTL.D_ALLEGS := NULL;
          :CTL.D_REVREQ := NULL; :CTL.D_ASSIGNEE := NULL;
          IF :REV.CASE_ID_L IS NOT NULL THEN
            jf_api.jf_casework_api.get_case_overview(:REV.CASE_ID_L, v_corr, v_ast, v_pst, v_tier, v_rv, v_ag, v_rvn,
                                                    v_ac, v_dc, v_rc, v_as, v_avid, v_avno, v_rel);
            :CTL.CASE_ID := :REV.CASE_ID_L;
            :CTL.AVER_ID := :REV.AVER_ID_L;
            :CTL.ROW_VER := v_rv;
            :CTL.D_CORR := v_corr; :CTL.D_ASTATUS := lbl(v_ast); :CTL.D_PSTATUS := lbl(v_pst);
            :CTL.D_ALLEGS := TO_CHAR(v_ac); :CTL.D_REVREQ := TO_CHAR(v_rc);
            :CTL.D_ASSIGNEE := NVL(v_as, 'Not assigned');
          END IF;
          load_alleg(:CTL.CASE_ID);
        EXCEPTION
          WHEN OTHERS THEN
            show_err(SQLCODE, SQLERRM);
        END show_rev_detail;
        """)

    program_unit(form, "LOAD_QUEUE", fill_block(
        "load_queue", "REV",
        "jf_api.jf_casework_api.list_review_queue(v_pg, 5, v_total, v_cnt, v_av, v_cs, v_corr, v_by, v_at, v_rv);",
        [("AVER_ID_L", "v_av(i)"), ("CASE_ID_L", "v_cs(i)"), ("CORR", "v_corr(i)"), ("BY", "v_by(i)"),
         ("AT", "v_at(i)")],
        decls=[f"v_av {NUM}", f"v_cs {NUM}", f"v_corr {VC2}", f"v_by {VC2}", f"v_at {VC2}", f"v_rv {NUM}"],
        page_size=5, page_item="PAGE_NO_R", info_item="PAGE_INFO_R", after="show_rev_detail;", empty_msg=""))

    program_unit(form, "LOAD_COUNSEL", fill_poplist_unit(
        "load_counsel", "COUNSEL", "jf_api.jf_casework_api.list_counsel_choices(v_cnt, v_id, v_nm);",
        [f"v_id {NUM}", f"v_nm {VC2}"], "v_nm(i)", "Choose a counsel", "TO_CHAR(v_id(i))"))

    reload = "load_queue(NVL(TO_NUMBER(:CTL.PAGE_NO_R), 1));"
    sel = guard(":CTL.CASE_ID IS NULL", "Select an assessment in the list first.")
    cmt = guard("TRIM(:CTL.COMMENT_TEXT) IS NULL", "Write a comment or reason first.")

    program_unit(form, "DO_APPROVE", action_unit(
        "do_approve", [sel, guard(":CTL.AVER_ID IS NULL", "This case has no assessment version to approve.")],
        ["v_sr NUMBER", "v_rid NUMBER", "v_hash VARCHAR2(200)"],
        """jf_api.jf_review_api.approve_decision_version(:CTL.AVER_ID, TRIM(:CTL.COMMENT_TEXT), v_sr);
          jf_api.jf_review_api.approve_exact_snapshot(:CTL.CASE_ID, :CTL.AVER_ID, v_sr, v_rid, v_hash);
          :CTL.RELEASE_ID := v_rid;
          :CTL.REL_CASE := :CTL.D_CORR;
          :CTL.D_RELEASE := :CTL.D_CORR;""",
        "'Assessment approved. Enter the instrument reference to confirm the release.'",
        ":CTL.COMMENT_TEXT := NULL; " + reload, "REVIEW_APPROVE"))
    program_unit(form, "DO_RETURN", action_unit(
        "do_return", [sel, guard(":CTL.AVER_ID IS NULL", "This case has no assessment version to return."), cmt],
        ["v_sr NUMBER"],
        "jf_api.jf_review_api.return_for_revision(:CTL.AVER_ID, TRIM(:CTL.COMMENT_TEXT), v_sr);",
        "'Assessment returned to counsel for revision.'", ":CTL.COMMENT_TEXT := NULL; " + reload,
        "REVIEW_RETURN"))
    program_unit(form, "DO_RELEASE", action_unit(
        "do_release",
        [guard(":CTL.RELEASE_ID IS NULL", "Approve an assessment first: no release is waiting to be confirmed."),
         guard("TRIM(:CTL.INSTRUMENT_REF) IS NULL", "Enter the instrument reference first.")],
        ["v_ev NUMBER"],
        """jf_api.jf_review_api.confirm_instrument_and_release(:CTL.RELEASE_ID, TRIM(:CTL.INSTRUMENT_REF),
                                                                new_key('REL', :CTL.RELEASE_ID), v_ev);
          :CTL.RELEASE_ID := NULL; :CTL.REL_CASE := NULL; :CTL.D_RELEASE := NULL; :CTL.INSTRUMENT_REF := NULL;""",
        "'Instrument confirmed and released.'", reload, "REVIEW_RELEASE"))
    program_unit(form, "DO_REASSIGN", action_unit(
        "do_reassign",
        [sel, guard("NVL(:CTL.COUNSEL, '0') = '0'", "Choose the counsel to reassign to first."), cmt],
        ["v_cnt NUMBER := 0", f"v_id {NUM}", f"v_nm {VC2}", "v_old NUMBER"],
        """jf_api.jf_casework_api.list_counsel_choices(v_cnt, v_id, v_nm);
          FOR i IN 1 .. v_cnt LOOP
            IF v_nm(i) = :CTL.D_ASSIGNEE THEN
              v_old := v_id(i);
            END IF;
          END LOOP;
          IF v_old IS NULL THEN
            jf_common.set_status('The current counsel could not be identified, so the case cannot be reassigned here.');
            RETURN;
          END IF;
          jf_api.jf_review_api.reassign_case(:CTL.CASE_ID, v_old, TO_NUMBER(:CTL.COUNSEL), TRIM(:CTL.COMMENT_TEXT));""",
        "'Case reassigned.'", ":CTL.COMMENT_TEXT := NULL; " + reload, "REVIEW_REASSIGN"))
    program_unit(form, "DO_REOPEN", action_unit(
        "do_reopen", [sel, cmt], ["v_nv NUMBER"],
        "jf_api.jf_review_api.approve_reopen(:CTL.CASE_ID, :CTL.ROW_VER, TRIM(:CTL.COMMENT_TEXT), v_nv);",
        "'Reopening approved.'", ":CTL.COMMENT_TEXT := NULL; " + reload, "REVIEW_REOPEN"))

    trigger(form, "WHEN-NEW-FORM-INSTANCE", """
        BEGIN
          DEFAULT_VALUE(NVL(:PARAMETER.UI_TRACE, 'N'), 'GLOBAL.JF_UI_TRACE');
          GO_BLOCK('REV');
          jf_common.start_shell('Review', 'CROWN_REVIEW');
          load_counsel;
          load_queue(1);
        END;
        """)
    default_menu_triggers(form, refresh_code="load_queue(NVL(TO_NUMBER(:CTL.PAGE_NO_R), 1));",
                          save_code="jf_common.set_status('Each action is saved as soon as it succeeds.');")
    finish_shell(form, "JusticeFlow - Review", theme_vas)
    return module
