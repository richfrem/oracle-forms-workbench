#!/usr/bin/env python3
"""
w6_audit.py (library)
=====================

Purpose:
    JF_AUDIT (screen code AUDIT_LOG, jf_audit_fmb.xml): the Wave 6 audit log viewer for the scoped
    auditor. Read-only: no Save, no Discard, no writes. A paged list of business audit events (When, Who,
    What, Outcome, Rule, Detail), newest first, and a detail card for the selected event.

Filters: not offered. The API (list_audit_events_page) returns one page at a time, so a filter that
    reached beyond the current page would need more fetches than the brief allows; a filter on only the
    current page would mislead. The screen says so in its subtitle.

Calls:
    JF_WORKSPACE_API.list_audit_events_page(p_page, p_page_size, o_total, o_count, o_audit_ids, o_when,
        o_actors, o_operations, o_outcomes, o_rule_ids, o_details)

Index:
    FORM_FILE, build
"""

import sys
from pathlib import Path
from typing import List

sys.path.insert(0, str(Path(__file__).resolve().parent))
from w6_common import (  # noqa: E402
    C_BG, C_MUTED, C_WHITE, ET, MAIN_W, MAIN_X, ROW_H,
    card_rect, default_menu_triggers, display_item, el, ensure_canvas, fill_unit, finish_shell,
    make_shell, program_unit, push_button, static_text, text_item, trigger,
)

FORM_FILE = "jf_audit_fmb.xml"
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



OUTCOME_UNIT = """
FUNCTION outcome_word(p_code IN VARCHAR2) RETURN VARCHAR2 IS
BEGIN
  RETURN CASE UPPER(NVL(p_code, ''))
           WHEN 'ALLOW' THEN 'Allowed'
           WHEN 'DENY' THEN 'Refused'
           WHEN 'ERROR' THEN 'Error'
           WHEN 'INFO' THEN 'Information'
           ELSE nice(p_code)
         END;
END outcome_word;
"""


def hid(blk: ET.Element, name: str, dtype: str = "Char", length: int = 80) -> ET.Element:
    """Item with no canvas: carries an id or version the user never sees."""
    return el(blk, "Item", Name=name, ItemType="Text Item", DataType=dtype, MaximumLength=length)


def card(cv: ET.Element, name: str, title: str, x: int, y: int, w: int, h: int) -> None:
    card_rect(cv, name, x, y, w, h)
    static_text(cv, name + "_T", title, x + 16, y + 10, size=1100)


def list_block(form: ET.Element, cv: ET.Element, block: str, title: str, x: int, y: int, w: int, rows: int,
               cols) -> ET.Element:
    """Card plus a read-only multi-row non-database block; columns are (item, prompt, xoff, width, dtype, len)."""
    card(cv, "R_" + block, title, x, y, w, 56 + rows * (ROW_H + GAP) + 12)
    blk = el(form, "Block", Name=block, DatabaseBlock="false", RecordsDisplayCount=str(rows),
             QueryAllowed="false", DeleteAllowed="false", RecordVisualAttributeGroupName="BCDS_VA_CURRENT_RECORD")
    for item, prompt, xo, wd, dt, ln in cols:
        text_item(blk, item, x + 16 + xo, y + 52, wd, prompt, length=ln, dtype=dt, UpdateAllowed="false",
                  DistanceBetweenRecords=str(GAP))
    return blk


def build(theme_vas: List[ET.Element]) -> ET.Element:
    module, form, ctl = make_shell(
        "JF_AUDIT", "JusticeFlow - Audit log", "Workspaces / Audit log", "Audit log",
        "Newest events first.",
        nav_index=0)
    cv = ensure_canvas(form)

    blk = list_block(
        form, cv, "EVT", "Audit events", MAIN_X, 146, MAIN_W, 8,
        [("E_WHEN", "When", 0, 150, "Char", 40), ("E_WHO", "Who", 158, 180, "Char", 120),
         ("E_WHAT", "Event", 346, 230, "Char", 120), ("E_OUT", "Outcome", 584, 80, "Char", 20),
         ("E_RULE", "Code", 672, 110, "Char", 30), ("E_DETAIL", "Detail", 790, 320, "Char", 400)])
    trigger(blk, "WHEN-NEW-RECORD-INSTANCE", "show_detail;")

    display_item(ctl, "PAGE_NO", MAIN_X + 330, 466, 40, h=22, length=6, dtype="Number", InitializeValue="1",
                 ForegroundColor=C_MUTED, BackColor=C_BG, Justification="Right")
    display_item(ctl, "PAGE_INFO", MAIN_X + 378, 466, 240, h=22, length=60, ForegroundColor=C_MUTED, BackColor=C_BG)
    push_button(ctl, "BTN_PREV", "Previous", MAIN_X, 462, w=100, h=28, role="SECONDARY",
                code="load_events(GREATEST(NVL(TO_NUMBER(:CTL.PAGE_NO),1) - 1, 1));")
    push_button(ctl, "BTN_NEXT", "Next", MAIN_X + 108, 462, w=100, h=28, role="SECONDARY",
                code="load_events(NVL(TO_NUMBER(:CTL.PAGE_NO),1) + 1);")
    push_button(ctl, "BTN_REFRESH", "Refresh", MAIN_X + 216, 462, w=100, h=28, role="SECONDARY",
                code="load_events(NVL(TO_NUMBER(:CTL.PAGE_NO),1));")

    card(cv, "R_DET", "Selected event", MAIN_X, 498, MAIN_W, 132)
    display_item(ctl, "D_WHEN", MAIN_X + 16, 546, 180, prompt="When", length=40, BackColor=C_WHITE)
    display_item(ctl, "D_WHO", MAIN_X + 210, 546, 240, prompt="Who", length=120, BackColor=C_WHITE)
    display_item(ctl, "D_WHAT", MAIN_X + 464, 546, 400, prompt="Event", length=120, BackColor=C_WHITE)
    display_item(ctl, "D_OUT", MAIN_X + 878, 546, 120, prompt="Outcome", length=20, BackColor=C_WHITE)
    display_item(ctl, "D_RULE", MAIN_X + 1012, 546, 124, prompt="Code", length=30, BackColor=C_WHITE)
    display_item(ctl, "D_DETAIL", MAIN_X + 16, 596, 1120, prompt="Detail", length=400, BackColor=C_WHITE)

    program_unit(form, "NICE", NICE_UNITS)
    program_unit(form, "PLAIN_ERR", PLAIN_ERR_UNIT)
    program_unit(form, "OUTCOME_WORD", OUTCOME_UNIT)
    program_unit(form, "SHOW_DETAIL", """
        PROCEDURE show_detail IS
        BEGIN
          :CTL.D_WHEN   := :EVT.E_WHEN;
          :CTL.D_WHO    := :EVT.E_WHO;
          :CTL.D_WHAT   := :EVT.E_WHAT;
          :CTL.D_OUT    := :EVT.E_OUT;
          :CTL.D_RULE   := :EVT.E_RULE;
          :CTL.D_DETAIL := :EVT.E_DETAIL;
        END show_detail;
        """)
    decls = ["v_ids jf_api.jf_types.t_num_tab", "v_wh jf_api.jf_types.t_vc2_tab", "v_ac jf_api.jf_types.t_vc2_tab",
             "v_op jf_api.jf_types.t_vc2_tab", "v_ou jf_api.jf_types.t_vc2_tab", "v_ru jf_api.jf_types.t_vc2_tab",
             "v_de jf_api.jf_types.t_vc2_tab"]
    call = """jf_api.jf_workspace_api.list_audit_events_page(v_pg, 8, v_total, v_cnt, v_ids, v_wh, v_ac, v_op, v_ou,
            v_ru, v_de);
          FOR k IN 1 .. v_cnt LOOP
            v_op(k) := nice(v_op(k));
            v_ou(k) := outcome_word(v_ou(k));
            v_ac(k) := jf_common.plain_user(v_ac(k));
          END LOOP;"""
    program_unit(form, "FILL_EVENTS", fill_unit(
        "fill_events", "EVT", decls, call,
        [("E_WHEN", "v_wh"), ("E_WHO", "v_ac"), ("E_WHAT", "v_op"), ("E_OUT", "v_ou"), ("E_RULE", "v_ru"),
         ("E_DETAIL", "v_de")],
        after=":CTL.STATUS_PILL := TO_CHAR(v_total) || ' events';\n          show_detail;"))
    program_unit(form, "LOAD_EVENTS", """
        PROCEDURE load_events(p_page IN NUMBER) IS
        BEGIN
          :CTL.STATUS_PILL := 'Ready';
          fill_events(p_page);
          IF :CTL.STATUS_PILL = 'Restricted' THEN
            jf_common.set_status(plain_err(NAME_IN('CTL.STATUS_MSG'), 'Y'));
          ELSIF :EVT.E_WHEN IS NULL THEN
            jf_common.set_status('No audit events to show.');
          END IF;
          jf_common.trace_line('AUDIT_LOAD page=' || :CTL.PAGE_NO);
        END load_events;
        """)
    trigger(form, "WHEN-NEW-FORM-INSTANCE", """
        BEGIN
          DEFAULT_VALUE(NVL(:PARAMETER.UI_TRACE, 'N'), 'GLOBAL.JF_UI_TRACE');
          GO_BLOCK('EVT');
          jf_common.start_shell('Audit log', 'AUDIT_LOG');
          GO_BLOCK('EVT');
          load_events(1);
        END;
        """)
    default_menu_triggers(form, refresh_code="load_events(NVL(TO_NUMBER(:CTL.PAGE_NO), 1));",
                          save_code="jf_common.set_status('Nothing to save: this screen is read-only.');",
                          discard_code="jf_common.set_status('Nothing to discard: this screen is read-only.');")
    finish_shell(form, "JusticeFlow - Audit log", theme_vas)
    return module
