#!/usr/bin/env python3
"""
w6_access_admin.py (library)
============================

Purpose:
    JF_ACCESS_ADMIN (screen code ACCESS_ADMIN, jf_access_admin_fmb.xml): the Wave 6 access administration
    workspace for the access administrator. Three underline-tab sections (stacked canvases):
      - Role requests: paged list, request a role change (person and role from poplists, scope and reason
        mandatory), approve the selected request with a reason.
      - Case access: paged list, grant case access (person, case reference, scope class, tier, validity
        days, reason), revoke the selected grant.
      - Memberships: paged list, revoke the selected membership.
    Access metadata only: the screen never shows or fetches case content. The person poplists are filled
    from list_principals at start; the role poplist is the application's role list with readable names.
    Who may do what is never decided here: every action is sent to the API and its refusal is shown.

Save model (deferred, chosen for this form): every successful action leaves an unsaved change; the user
    presses Save (FORMS_DDL('COMMIT')) or Discard (FORMS_DDL('ROLLBACK')); the status line says so after
    each action and GLOBAL.JF_DIRTY guards navigation.

Calls:
    JF_WORKSPACE_API.list_principals(o_count, o_principal_ids, o_names, o_usernames)
    JF_WORKSPACE_API.list_access_requests_page(p_page, p_page_size, o_total, o_count, o_request_ids,
        o_principals, o_roles, o_scopes, o_statuses, o_requested_by, o_row_versions)
    JF_WORKSPACE_API.list_case_grants_page(p_page, p_page_size, o_total, o_count, o_grant_ids, o_principals,
        o_scope_classes, o_tiers, o_valid_until, o_state)
    JF_WORKSPACE_API.list_memberships_page(p_page, p_page_size, o_total, o_count, o_membership_ids,
        o_principals, o_roles, o_regions, o_locations, o_active)
    JF_ACCESS_ADMIN_API.request_role_change(p_principal_id, p_role_code, p_target_scope, p_reason_text,
        o_request_id)
    JF_ACCESS_ADMIN_API.approve_role_change(p_request_id, p_expected_ver, p_reason_text, o_new_version)
    JF_ACCESS_ADMIN_API.grant_case_access(p_principal_id, p_correlation_id, p_scope_class, p_tier,
        p_valid_days, p_reason_text, o_grant_id)
    JF_ACCESS_ADMIN_API.revoke_case_access(p_grant_id)
    JF_ACCESS_ADMIN_API.revoke_membership(p_membership_id)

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

FORM_FILE = "jf_access_admin_fmb.xml"

TAB_Y = 146
SEC_Y = 176
SEC_H = 412                       # leaves the bottom row (y 592) for Discard / Save
GAP = 4

# Role codes and readable names exactly as seeded in the application role table.
ROLES = [
    ("Police Officer", "JFR_POLICE"), ("Police Supervisor", "JFR_POLICE_SUP"),
    ("Crown Intake Clerk", "JFR_INTAKE"), ("Crown Counsel", "JFR_COUNSEL"),
    ("Crown Supervisor", "JFR_CROWN_SUP"), ("Court Registry Clerk", "JFR_REGISTRY"),
    ("Court Scheduler", "JFR_SCHED"), ("Court Clerk", "JFR_COURT_CLERK"),
    ("Records Officer", "JFR_RECORDS"), ("Records Release Approver", "JFR_RECORDS_APPROVER"),
    ("Scoped Auditor", "JFR_AUDIT"), ("Access Administrator", "JFR_ACCESS_ADMIN"),
]
# Accepted values of the grant constraints (jf_case_access_grant).
SCOPES = [("Case team", "CASE_TEAM"), ("Sealed, need to know", "SEALED_NEED_TO_KNOW"),
          ("Routed review", "ROUTED_REVIEW"), ("Cross-region review", "CROSS_REGION_REVIEW")]
TIERS = [("Privileged (P3)", "P3"), ("Sealed (P4)", "P4")]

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


ROLE_NAME_UNIT = """
FUNCTION role_name(p_code IN VARCHAR2) RETURN VARCHAR2 IS
BEGIN
  RETURN CASE UPPER(NVL(p_code, ''))
           WHEN 'JFR_POLICE' THEN 'Police Officer'
           WHEN 'JFR_POLICE_SUP' THEN 'Police Supervisor'
           WHEN 'JFR_INTAKE' THEN 'Crown Intake Clerk'
           WHEN 'JFR_COUNSEL' THEN 'Crown Counsel'
           WHEN 'JFR_CROWN_SUP' THEN 'Crown Supervisor'
           WHEN 'JFR_REGISTRY' THEN 'Court Registry Clerk'
           WHEN 'JFR_SCHED' THEN 'Court Scheduler'
           WHEN 'JFR_COURT_CLERK' THEN 'Court Clerk'
           WHEN 'JFR_RECORDS' THEN 'Records Officer'
           WHEN 'JFR_RECORDS_APPROVER' THEN 'Records Release Approver'
           WHEN 'JFR_AUDIT' THEN 'Scoped Auditor'
           WHEN 'JFR_ACCESS_ADMIN' THEN 'Access Administrator'
           ELSE nice(REPLACE(UPPER(p_code), 'JFR_', ''))
         END;
END role_name;
"""

SCOPE_UNIT = """
FUNCTION scope_word(p_code IN VARCHAR2) RETURN VARCHAR2 IS
BEGIN
  RETURN CASE UPPER(NVL(p_code, ''))
           WHEN 'CASE_TEAM' THEN 'Case team'
           WHEN 'SEALED_NEED_TO_KNOW' THEN 'Sealed, need to know'
           WHEN 'ROUTED_REVIEW' THEN 'Routed review'
           WHEN 'CROSS_REGION_REVIEW' THEN 'Cross-region review'
           ELSE jf_common.plain_word(p_code)
         END;
END scope_word;
"""

TIER_UNIT = """
FUNCTION tier_word(p_tier IN VARCHAR2) RETURN VARCHAR2 IS
BEGIN
  RETURN CASE UPPER(NVL(p_tier, ''))
           WHEN 'P3' THEN 'Privileged'
           WHEN 'P4' THEN 'Sealed'
           ELSE nice(p_tier)
         END;
END tier_word;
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




def poplist(blk: ET.Element, name: str, x: int, y: int, w: int, prompt: str, values, canvas: str) -> ET.Element:
    """Poplist showing readable text; the code is the value. Needs at least one static element."""
    item = text_item(blk, name, x, y, w, prompt, length=60, canvas=canvas, ItemType="List Item",
                     ListStyle="Poplist")
    for i, (label, value) in enumerate(values, 1):
        el(item, "ListItemElement", Index=i, Name=label, Value=value)
    return item


def build(theme_vas: List[ET.Element]) -> ET.Element:
    module, form, ctl = make_shell(
        "JF_ACCESS_ADMIN", "JusticeFlow - Access admin", "Workspaces / Access admin", "Access administration",
        "Role requests, case access and memberships.", nav_index=0)
    ensure_canvas(form)

    hid(ctl, "SEC", "Char", 1)
    push_button(ctl, "BTN_TAB_ROLES", "Role requests", MAIN_X, TAB_Y, w=150, h=30, role="SECONDARY",
                code="show_section(1);")
    push_button(ctl, "BTN_TAB_GRANTS", "Case access", MAIN_X + 158, TAB_Y, w=130, h=30, role="SECONDARY",
                code="show_section(2);")
    push_button(ctl, "BTN_TAB_MEMS", "Memberships", MAIN_X + 296, TAB_Y, w=140, h=30, role="SECONDARY",
                code="show_section(3);")
    cv1 = stacked(form, "CV_ROLES", True, 150, 0)
    cv2 = stacked(form, "CV_GRANTS", False, 130, 158)
    cv3 = stacked(form, "CV_MEMS", False, 140, 296)
    people_stub = [("(choose a person)", "0")]

    # ================= Role requests =========================================================
    list_block(
        form, cv1, "CV_ROLES", "REQS", "Role requests", 0, 10, 776, 5,
        [("Q_PERSON", "Person", 0, 170, "Char", 120), ("Q_ROLE", "Role", 178, 170, "Char", 80),
         ("Q_SCOPE", "Scope", 356, 150, "Char", 120), ("Q_STATUS", "Status", 514, 100, "Char", 30),
         ("Q_BY", "Requested by", 622, 120, "Char", 120)],
        hidden=[("REQ_ID", "Number", 12), ("REQ_VER", "Number", 12)])
    pager(ctl, "load_reqs", 0, 236, "CV_ROLES", "QP")
    card(cv1, "R_RQNEW", "Request a role change", 792, 10, 360, 396)
    poplist(ctl, "RQ_PERSON", 808, 60, 328, "Person", people_stub, "CV_ROLES")
    poplist(ctl, "RQ_ROLE", 808, 114, 328, "Role", ROLES, "CV_ROLES")
    text_item(ctl, "RQ_SCOPE", 808, 168, 328, "Scope, for example a region or unit (required)", length=120,
              canvas="CV_ROLES")
    text_item(ctl, "RQ_REASON", 808, 222, 328, "Reason (required)", length=400, canvas="CV_ROLES")
    push_button(ctl, "BTN_RQ_GO", "Request role change", 936, 278, w=200, h=30, canvas="CV_ROLES", role="SECONDARY",
                code="request_role;")
    card(cv1, "R_RQAPP", "Approve the selected request", 0, 272, 776, 134)
    note(cv1, "N_RQ1", "Another administrator must approve; not your own request or one about you.", 16, 298)
    note(cv1, "N_RQ2", "  ", 16, 314)
    text_item(ctl, "AP_REASON", 16, 352, 440, "Reason for approving (required)", length=400, canvas="CV_ROLES")
    push_button(ctl, "BTN_RQ_APP", "Approve with reason", 604, 350, w=156, h=30, canvas="CV_ROLES", role="PRIMARY",
                BackColor=C_TEAL, ForegroundColor=C_WHITE, code="approve_request;")

    # ================= Case access ===========================================================
    list_block(
        form, cv2, "CV_GRANTS", "GRANTS", "Case access grants", 0, 10, 776, 5,
        [("G_PERSON", "Person", 0, 200, "Char", 120), ("G_SCOPE", "Scope", 208, 170, "Char", 60),
         ("G_TIER", "Level", 386, 100, "Char", 30), ("G_UNTIL", "Valid until", 494, 150, "Char", 40),
         ("G_STATE", "State", 652, 90, "Char", 20)],
        hidden=[("GRANT_ID", "Number", 12)])
    pager(ctl, "load_grants", 0, 236, "CV_GRANTS", "GP")
    card(cv2, "R_GRNEW", "Grant case access", 792, 10, 360, 396)
    poplist(ctl, "GR_PERSON", 808, 60, 328, "Person", people_stub, "CV_GRANTS")
    text_item(ctl, "GR_CORR", 808, 114, 328, "Case reference", length=60, canvas="CV_GRANTS")
    poplist(ctl, "GR_SCOPE", 808, 168, 156, "Scope", SCOPES, "CV_GRANTS")
    poplist(ctl, "GR_TIER", 980, 168, 156, "Level", TIERS, "CV_GRANTS")
    text_item(ctl, "GR_DAYS", 808, 222, 100, "Valid for (days)", length=4, dtype="Number", canvas="CV_GRANTS",
              InitializeValue="7")
    text_item(ctl, "GR_REASON", 808, 276, 328, "Reason (required)", length=400, canvas="CV_GRANTS")
    push_button(ctl, "BTN_GR_GO", "Grant access", 986, 330, w=150, h=30, canvas="CV_GRANTS", role="SECONDARY",
                code="grant_access;")
    card(cv2, "R_GRREV", "Revoke the selected grant", 0, 272, 776, 134)
    note(cv2, "N_GR1", "Revoking takes effect at once. Grants expire on their own.", 16, 298)
    note(cv2, "N_GR2", "  ", 16, 314)
    push_button(ctl, "BTN_GR_REV", "Revoke selected grant", 580, 350, w=180, h=30, canvas="CV_GRANTS", role="DANGER",
                code="revoke_grant;")

    # ================= Memberships ===========================================================
    list_block(
        form, cv3, "CV_MEMS", "MEMS", "Role memberships", 0, 10, MAIN_W, 5,
        [("M_PERSON", "Person", 0, 240, "Char", 120), ("M_ROLE", "Role", 248, 230, "Char", 80),
         ("M_REGION", "Region", 486, 150, "Char", 60), ("M_LOC", "Court location", 644, 230, "Char", 60),
         ("M_ACTIVE", "Active", 882, 90, "Char", 10)],
        hidden=[("MEM_ID", "Number", 12)])
    pager(ctl, "load_mems", 0, 236, "CV_MEMS", "MP")
    card(cv3, "R_MEMREV", "Revoke the selected membership", 0, 272, MAIN_W, 134)
    note(cv3, "N_MEM1", "Revoking ends the person's use of the role from now on.", 16, 298)
    push_button(ctl, "BTN_MEM_REV", "Revoke membership", 944, 350, w=192, h=30, canvas="CV_MEMS", role="DANGER",
                code="revoke_member;")

    add_save_discard(form, ctl)

    # ================= PL/SQL ================================================================
    program_unit(form, "NICE", NICE_UNITS)
    program_unit(form, "PLAIN_ERR", PLAIN_ERR_UNIT)
    program_unit(form, "ROLE_NAME", ROLE_NAME_UNIT)
    program_unit(form, "SCOPE_WORD", SCOPE_UNIT)
    program_unit(form, "TIER_WORD", TIER_UNIT)

    program_unit(form, "SHOW_SECTION", """
        PROCEDURE show_section(p_sec IN NUMBER) IS
          v_sec NUMBER := NVL(p_sec, 1);
        BEGIN
          GO_ITEM('CTL.BTN_TAB_ROLES');
          HIDE_VIEW('CV_ROLES');
          HIDE_VIEW('CV_GRANTS');
          HIDE_VIEW('CV_MEMS');
          :CTL.SEC := TO_CHAR(v_sec);
          IF v_sec = 2 THEN
            SHOW_VIEW('CV_GRANTS');
            load_grants(NVL(TO_NUMBER(:CTL.GP_NO), 1));
          ELSIF v_sec = 3 THEN
            SHOW_VIEW('CV_MEMS');
            load_mems(NVL(TO_NUMBER(:CTL.MP_NO), 1));
          ELSE
            SHOW_VIEW('CV_ROLES');
            load_reqs(NVL(TO_NUMBER(:CTL.QP_NO), 1));
          END IF;
        END show_section;
        """)

    program_unit(form, "LOAD_PEOPLE", """
        PROCEDURE load_people IS
          v_cnt NUMBER := 0;
          v_ids jf_api.jf_types.t_num_tab;
          v_nm  jf_api.jf_types.t_vc2_tab;
          v_un  jf_api.jf_types.t_vc2_tab;
        BEGIN
          jf_api.jf_workspace_api.list_principals(v_cnt, v_ids, v_nm, v_un);
          CLEAR_LIST('CTL.RQ_PERSON');
          CLEAR_LIST('CTL.GR_PERSON');
          FOR i IN 1 .. v_cnt LOOP
            ADD_LIST_ELEMENT('CTL.RQ_PERSON', i, v_nm(i), TO_CHAR(v_ids(i)));
            ADD_LIST_ELEMENT('CTL.GR_PERSON', i, v_nm(i), TO_CHAR(v_ids(i)));
          END LOOP;
        EXCEPTION
          WHEN OTHERS THEN
            NULL;
        END load_people;
        """)

    def loader(proc: str, fill: str, block: str, key: str, empty: str) -> str:
        return f"""
        PROCEDURE {proc}(p_page IN NUMBER) IS
        BEGIN
          :CTL.STATUS_PILL := 'Ready';
          {fill}(p_page);
          IF :CTL.STATUS_PILL = 'Restricted' THEN
            jf_common.set_status(plain_err(NAME_IN('CTL.STATUS_MSG'), 'Y'));
          ELSIF NVL(:{block}.{key}, 0) = 0 THEN
            jf_common.set_status('{empty}');
          END IF;
        END {proc};
        """

    # role requests
    q_decls = ["v_ids jf_api.jf_types.t_num_tab", "v_pr jf_api.jf_types.t_vc2_tab", "v_ro jf_api.jf_types.t_vc2_tab",
               "v_sc jf_api.jf_types.t_vc2_tab", "v_st jf_api.jf_types.t_vc2_tab", "v_by jf_api.jf_types.t_vc2_tab",
               "v_rv jf_api.jf_types.t_num_tab"]
    q_call = """jf_api.jf_workspace_api.list_access_requests_page(v_pg, 5, v_total, v_cnt, v_ids, v_pr, v_ro, v_sc, v_st,
            v_by, v_rv);
          FOR k IN 1 .. v_cnt LOOP
            v_ro(k) := role_name(v_ro(k));
            v_st(k) := nice(v_st(k));
          END LOOP;"""
    program_unit(form, "FILL_REQS", fill_unit(
        "fill_reqs", "REQS", q_decls, q_call,
        [("REQ_ID", "v_ids"), ("Q_PERSON", "v_pr"), ("Q_ROLE", "v_ro"), ("Q_SCOPE", "v_sc"), ("Q_STATUS", "v_st"),
         ("Q_BY", "v_by"), ("REQ_VER", "v_rv")],
        page_item="QP_NO", info_item="QP_INFO", after=":CTL.STATUS_PILL := TO_CHAR(v_total) || ' requests';"))
    program_unit(form, "LOAD_REQS", loader("load_reqs", "fill_reqs", "REQS", "REQ_ID", "No role requests to show."))

    # case grants
    g_decls = ["v_ids jf_api.jf_types.t_num_tab", "v_pr jf_api.jf_types.t_vc2_tab", "v_sc jf_api.jf_types.t_vc2_tab",
               "v_ti jf_api.jf_types.t_vc2_tab", "v_un jf_api.jf_types.t_vc2_tab", "v_stt jf_api.jf_types.t_vc2_tab"]
    g_call = """jf_api.jf_workspace_api.list_case_grants_page(v_pg, 5, v_total, v_cnt, v_ids, v_pr, v_sc, v_ti, v_un, v_stt);
          FOR k IN 1 .. v_cnt LOOP
            v_sc(k)  := scope_word(v_sc(k));
            v_ti(k)  := tier_word(v_ti(k));
            v_stt(k) := nice(v_stt(k));
          END LOOP;"""
    program_unit(form, "FILL_GRANTS", fill_unit(
        "fill_grants", "GRANTS", g_decls, g_call,
        [("GRANT_ID", "v_ids"), ("G_PERSON", "v_pr"), ("G_SCOPE", "v_sc"), ("G_TIER", "v_ti"), ("G_UNTIL", "v_un"),
         ("G_STATE", "v_stt")],
        page_item="GP_NO", info_item="GP_INFO", after=":CTL.STATUS_PILL := TO_CHAR(v_total) || ' grants';"))
    program_unit(form, "LOAD_GRANTS", loader("load_grants", "fill_grants", "GRANTS", "GRANT_ID",
                                             "No case access grants to show."))

    # memberships
    m_decls = ["v_ids jf_api.jf_types.t_num_tab", "v_pr jf_api.jf_types.t_vc2_tab", "v_ro jf_api.jf_types.t_vc2_tab",
               "v_re jf_api.jf_types.t_vc2_tab", "v_lo jf_api.jf_types.t_vc2_tab", "v_ac jf_api.jf_types.t_vc2_tab"]
    m_call = """jf_api.jf_workspace_api.list_memberships_page(v_pg, 5, v_total, v_cnt, v_ids, v_pr, v_ro, v_re, v_lo, v_ac);
          FOR k IN 1 .. v_cnt LOOP
            v_ro(k) := role_name(v_ro(k));
            v_re(k) := scope_word(v_re(k));
            v_ac(k) := CASE UPPER(NVL(v_ac(k), 'N')) WHEN 'Y' THEN 'Yes' WHEN 'N' THEN 'No' ELSE nice(v_ac(k)) END;
          END LOOP;"""
    program_unit(form, "FILL_MEMS", fill_unit(
        "fill_mems", "MEMS", m_decls, m_call,
        [("MEM_ID", "v_ids"), ("M_PERSON", "v_pr"), ("M_ROLE", "v_ro"), ("M_REGION", "v_re"), ("M_LOC", "v_lo"),
         ("M_ACTIVE", "v_ac")],
        page_item="MP_NO", info_item="MP_INFO", after=":CTL.STATUS_PILL := TO_CHAR(v_total) || ' memberships';"))
    program_unit(form, "LOAD_MEMS", loader("load_mems", "fill_mems", "MEMS", "MEM_ID", "No memberships to show."))

    # actions
    program_unit(form, "REQUEST_ROLE", """
        PROCEDURE request_role IS
          v_id NUMBER;
        BEGIN
          IF :CTL.RQ_PERSON IS NULL OR :CTL.RQ_PERSON = '0' THEN
            jf_common.set_status('Choose the person.');
            RETURN;
          END IF;
          IF :CTL.RQ_ROLE IS NULL THEN
            jf_common.set_status('Choose the role.');
            RETURN;
          END IF;
          IF TRIM(:CTL.RQ_SCOPE) IS NULL THEN
            jf_common.set_status('Enter the scope of the role.');
            RETURN;
          END IF;
          IF TRIM(:CTL.RQ_REASON) IS NULL THEN
            jf_common.set_status('Give the reason for the request.');
            RETURN;
          END IF;
          jf_api.jf_access_admin_api.request_role_change(TO_NUMBER(:CTL.RQ_PERSON), :CTL.RQ_ROLE,
            TRIM(:CTL.RQ_SCOPE), TRIM(:CTL.RQ_REASON), v_id);
          jf_common.set_dirty('Y');
          jf_common.trace_line('REQUEST_ROLE request=' || TO_CHAR(v_id));
          :CTL.RQ_SCOPE := NULL;
          :CTL.RQ_REASON := NULL;
          load_reqs(1);
          jf_common.set_status('Role change requested. Not saved until you press Save.');
        EXCEPTION
          WHEN OTHERS THEN
            jf_common.set_status(plain_err(SQLERRM));
        END request_role;
        """)
    program_unit(form, "APPROVE_REQUEST", """
        PROCEDURE approve_request IS
          v_new NUMBER;
        BEGIN
          IF :REQS.REQ_ID IS NULL THEN
            jf_common.set_status('Select a request first.');
            RETURN;
          END IF;
          IF TRIM(:CTL.AP_REASON) IS NULL THEN
            jf_common.set_status('Give the reason for approving.');
            RETURN;
          END IF;
          jf_api.jf_access_admin_api.approve_role_change(:REQS.REQ_ID, :REQS.REQ_VER, TRIM(:CTL.AP_REASON), v_new);
          jf_common.set_dirty('Y');
          jf_common.trace_line('APPROVE_REQUEST request=' || TO_CHAR(:REQS.REQ_ID));
          :CTL.AP_REASON := NULL;
          load_reqs(NVL(TO_NUMBER(:CTL.QP_NO), 1));
          jf_common.set_status('Request approved. Not saved until you press Save.');
        EXCEPTION
          WHEN OTHERS THEN
            jf_common.set_status(plain_err(SQLERRM));
        END approve_request;
        """)
    program_unit(form, "GRANT_ACCESS", """
        PROCEDURE grant_access IS
          v_id NUMBER;
        BEGIN
          IF :CTL.GR_PERSON IS NULL OR :CTL.GR_PERSON = '0' THEN
            jf_common.set_status('Choose the person.');
            RETURN;
          END IF;
          IF TRIM(:CTL.GR_CORR) IS NULL THEN
            jf_common.set_status('Enter the case reference.');
            RETURN;
          END IF;
          IF :CTL.GR_SCOPE IS NULL OR :CTL.GR_TIER IS NULL THEN
            jf_common.set_status('Choose the scope and the level.');
            RETURN;
          END IF;
          IF NVL(:CTL.GR_DAYS, 0) < 1 THEN
            jf_common.set_status('Enter how many days the access is valid (at least 1).');
            RETURN;
          END IF;
          IF TRIM(:CTL.GR_REASON) IS NULL THEN
            jf_common.set_status('Give the reason for the grant.');
            RETURN;
          END IF;
          jf_api.jf_access_admin_api.grant_case_access(TO_NUMBER(:CTL.GR_PERSON), TRIM(:CTL.GR_CORR),
            :CTL.GR_SCOPE, :CTL.GR_TIER, :CTL.GR_DAYS, TRIM(:CTL.GR_REASON), v_id);
          jf_common.set_dirty('Y');
          jf_common.trace_line('GRANT_ACCESS grant=' || TO_CHAR(v_id));
          :CTL.GR_CORR := NULL;
          :CTL.GR_REASON := NULL;
          load_grants(1);
          jf_common.set_status('Access granted. Not saved until you press Save.');
        EXCEPTION
          WHEN OTHERS THEN
            jf_common.set_status(plain_err(SQLERRM));
        END grant_access;
        """)
    program_unit(form, "REVOKE_GRANT", """
        PROCEDURE revoke_grant IS
        BEGIN
          IF :GRANTS.GRANT_ID IS NULL THEN
            jf_common.set_status('Select a grant first.');
            RETURN;
          END IF;
          jf_api.jf_access_admin_api.revoke_case_access(:GRANTS.GRANT_ID);
          jf_common.set_dirty('Y');
          jf_common.trace_line('REVOKE_GRANT grant=' || TO_CHAR(:GRANTS.GRANT_ID));
          load_grants(NVL(TO_NUMBER(:CTL.GP_NO), 1));
          jf_common.set_status('Grant revoked. Not saved until you press Save.');
        EXCEPTION
          WHEN OTHERS THEN
            jf_common.set_status(plain_err(SQLERRM));
        END revoke_grant;
        """)
    program_unit(form, "REVOKE_MEMBER", """
        PROCEDURE revoke_member IS
        BEGIN
          IF :MEMS.MEM_ID IS NULL THEN
            jf_common.set_status('Select a membership first.');
            RETURN;
          END IF;
          jf_api.jf_access_admin_api.revoke_membership(:MEMS.MEM_ID);
          jf_common.set_dirty('Y');
          jf_common.trace_line('REVOKE_MEMBERSHIP membership=' || TO_CHAR(:MEMS.MEM_ID));
          load_mems(NVL(TO_NUMBER(:CTL.MP_NO), 1));
          jf_common.set_status('Membership revoked. Not saved until you press Save.');
        EXCEPTION
          WHEN OTHERS THEN
            jf_common.set_status(plain_err(SQLERRM));
        END revoke_member;
        """)
    program_unit(form, "REFRESH_ALL", """
        PROCEDURE refresh_all IS
        BEGIN
          show_section(NVL(TO_NUMBER(:CTL.SEC), 1));
        END refresh_all;
        """)

    trigger(form, "WHEN-NEW-FORM-INSTANCE", """
        BEGIN
          DEFAULT_VALUE(NVL(:PARAMETER.UI_TRACE, 'N'), 'GLOBAL.JF_UI_TRACE');
          GO_BLOCK('REQS');
          jf_common.start_shell('Access admin', 'ACCESS_ADMIN');
          load_people;
          show_section(1);
        END;
        """)
    for t in form.findall("{http://xmlns.oracle.com/Forms}Trigger"):
        if t.get("Name") == "APP_REFRESH":
            t.set("TriggerText", "refresh_all;")
    finish_shell(form, "JusticeFlow - Access admin", theme_vas)
    return module
