#!/usr/bin/env python3
"""
w6_common.py (library)
======================

Purpose:
    Shared layout helpers for the Wave 6 JusticeFlow forms so every workspace has the same shell, list
    panel, pager, detail card and save/discard behaviour. Builds on the Wave 5 helpers in
    generate_wave5_forms.py (make_shell, card_rect, text_item, display_item, push_button, bean_item,
    program_unit, trigger, finish_shell). Forms blocks stay non-database; every list is filled from a
    package OUT-array procedure, never from a table.

Key Input Dependencies:
    generate_wave5_forms.py (same folder). Pure ASCII output only (WE8ISO8859P1).

Usage Examples:
    from w6_common import *
    module, form, ctl = make_shell("JF_X", "JusticeFlow - X", "Area / X", "Heading", "Subtitle", nav_index=0)
    cv = ensure_canvas(form)
    blk = list_panel(form, cv, "LST", "Heading of the list", MAIN_X, 146, 760, rows=9,
                     cols=[("ID", "No.", 0, 60, "Number", 12), ("NAME", "Name", 68, 300, "Char", 80)])
    program_unit(form, "LOAD_LIST", fill_unit("load_list", "LST", [...], "api.call(...)", [...]))

Index:
    list_panel, pager, fill_unit, add_save_discard, section_card, field_row, W6_MAIN_Y
"""

import sys
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate_wave5_forms import (  # noqa: E402,F401
    C_BG, C_BORDER, C_MUTED, C_NAVY, C_PILL_BG, C_PILL_FG, C_TEAL, C_WHITE,
    MAIN_W, MAIN_X, ROW_H, WIN_H, WIN_W, ET,
    bean_item, card_rect, default_menu_triggers, display_item, ensure_canvas, el,
    finish_shell, make_shell, plsql, program_unit, push_button, static_text, text_item,
    theme_visual_attributes, trigger,
)

W6_MAIN_Y = 146          # first usable y under the heading block
Col = Tuple[str, str, int, int, str, int]   # (item, prompt, x offset, width, datatype, max length)


def section_card(cv: ET.Element, name: str, title: str, x: int, y: int, w: int, h: int) -> None:
    """White rounded card with a small bold heading (11 pt) - the standard container."""
    card_rect(cv, name, x, y, w, h)
    static_text(cv, name + "_T", title, x + 16, y + 10, size=1100)


def list_panel(form: ET.Element, cv: ET.Element, block: str, title: str, x: int, y: int, w: int,
               rows: int, cols: Sequence[Col], height: Optional[int] = None, gap: int = 4) -> ET.Element:
    """A card holding a multi-row, read-only, non-database list block with a highlighted current row.

    cols entries are (item, prompt, x offset inside the card, width, datatype, max length).
    Row pitch is ROW_H + gap. Returns the block element.
    """
    h = height or (56 + rows * (ROW_H + gap) + 12)
    section_card(cv, "R_" + block, title, x, y, w, h)
    blk = el(form, "Block", Name=block, DatabaseBlock="false", RecordsDisplayCount=str(rows),
             QueryAllowed="false", DeleteAllowed="false", InsertAllowed="false",
             RecordVisualAttributeGroupName="BCDS_VA_CURRENT_RECORD")
    for item, prompt, xo, wd, dt, ln in cols:
        text_item(blk, item, x + 16 + xo, y + 52, wd, prompt, length=ln, dtype=dt,
                  UpdateAllowed="false", DistanceBetweenRecords=str(gap))
    return blk


def pager(form: ET.Element, ctl: ET.Element, load_proc: str, x: int, y: int,
          page_item: str = "PAGE_NO", info_item: str = "PAGE_INFO") -> None:
    """Prev / Next / Refresh buttons plus the page number and 'Page n of total' display items on CTL."""
    display_item(ctl, page_item, x + 330, y + 4, 40, h=22, length=6, dtype="Number", InitializeValue="1",
                 ForegroundColor=C_MUTED, BackColor=C_BG, Justification="Right")
    display_item(ctl, info_item, x + 378, y + 4, 240, h=22, length=60,
                 ForegroundColor=C_MUTED, BackColor=C_BG)
    push_button(ctl, "BTN_PREV", "Previous", x, y, w=100, h=28, role="SECONDARY",
                code=f"{load_proc}(GREATEST(NVL(TO_NUMBER(:CTL.{page_item}),1) - 1, 1));")
    push_button(ctl, "BTN_NEXT", "Next", x + 108, y, w=100, h=28, role="SECONDARY",
                code=f"{load_proc}(NVL(TO_NUMBER(:CTL.{page_item}),1) + 1);")
    push_button(ctl, "BTN_REFRESH", "Refresh", x + 216, y, w=100, h=28, role="SECONDARY",
                code=f"{load_proc}(NVL(TO_NUMBER(:CTL.{page_item}),1));")


def fill_unit(proc: str, block: str, decls: Sequence[str], call: str,
              cols: Sequence[Tuple[str, str]], page_item: str = "PAGE_NO", info_item: str = "PAGE_INFO",
              paged: bool = True, after: str = "") -> str:
    """PL/SQL program unit that calls one list procedure and fills a non-database block.

    decls: extra declarations, for example "v_ids jf_api.jf_types.t_num_tab".
    call : the procedure call text; may use v_pg (page), v_total, v_cnt (these are declared here).
    cols : (block item, OUT array variable name) pairs; the arrays are 1-based.
    after: extra PL/SQL run after the rows are loaded (detail refresh, status text).
    A page past the end falls back to page 1 once. Errors become a safe status message and
    the pill shows Restricted: the database stays the authority.
    """
    d = "\n".join(f"          {x};" for x in decls)
    assigns = "\n".join(f"              :{block}.{it} := {arr}(i);" for it, arr in cols)
    pg_head = (f"        PROCEDURE {proc}(p_page IN NUMBER) IS\n          v_pg NUMBER := GREATEST(NVL(p_page, 1), 1);"
               if paged else f"        PROCEDURE {proc} IS\n          v_pg NUMBER := 1;")
    pager_out = (f"\n          :CTL.{page_item} := TO_CHAR(v_pg);"
                 f"\n          :CTL.{info_item} := 'Page ' || TO_CHAR(v_pg) || '';"
                 if paged else "")
    retry = (f"\n          IF v_cnt = 0 AND v_pg > 1 THEN\n            v_pg := 1;\n            {call}\n          END IF;"
             if paged else "")
    return f"""
{pg_head}
          v_total NUMBER := 0;
          v_cnt   NUMBER := 0;
{d}
        BEGIN
          {call}{retry}{pager_out}
          GO_BLOCK('{block}');
          CLEAR_BLOCK(NO_VALIDATE);
          IF v_cnt > 0 THEN
            FOR i IN 1 .. v_cnt LOOP
              IF i > 1 THEN
                NEXT_RECORD;
              END IF;
{assigns}
            END LOOP;
            FIRST_RECORD;
          END IF;
          {after}
        EXCEPTION
          WHEN OTHERS THEN
            :CTL.STATUS_PILL := 'Restricted';
            jf_common.set_status(jf_common.safe_error_message(SQLERRM));
        END {proc};
"""


def add_save_discard(form: ET.Element, ctl: ET.Element, x_discard: int = 1018, x_save: int = 1198,
                     y: int = 592, focus_block: Optional[str] = None) -> None:
    """Standard Discard / Save buttons and the DO_SAVE / DO_DISCARD program units (FORMS_DDL commit/rollback).

    Only for forms that make uncommitted changes through the APIs. Read-only forms must not add them.
    """
    push_button(ctl, "BTN_DISCARD", "Discard changes", x_discard, y, w=168, role="SECONDARY", code="do_discard;")
    push_button(ctl, "BTN_PRIMARY", "Save", x_save, y, w=178, role="PRIMARY",
                BackColor=C_TEAL, ForegroundColor=C_WHITE, code="do_save;")
    program_unit(form, "DO_SAVE", """
        PROCEDURE do_save IS
        BEGIN
          FORMS_DDL('COMMIT');
          IF FORM_SUCCESS THEN
            jf_common.set_dirty('N');
            :CTL.STATUS_PILL := 'Saved';
            jf_common.set_status('Changes saved.');
          ELSE
            jf_common.set_status('Save failed.');
          END IF;
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END do_save;
        """)
    program_unit(form, "DO_DISCARD", """
        PROCEDURE do_discard IS
        BEGIN
          FORMS_DDL('ROLLBACK');
          jf_common.set_dirty('N');
          :CTL.STATUS_PILL := 'Discarded';
          jf_common.set_status('Unsaved changes discarded.');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END do_discard;
        """)
    default_menu_triggers(form, save_code="do_save;", discard_code="do_discard;")


def field_row(block: ET.Element, specs: Sequence[Tuple], x: int, y: int, readonly: bool = True) -> None:
    """A horizontal row of labelled single-line fields: specs are (item, prompt, width, datatype, length).

    readonly rows use display items (visually distinct, not editable); otherwise text items.
    """
    cx = x
    for item, prompt, wd, dt, ln in specs:
        if readonly:
            display_item(block, item, cx, y, wd, prompt=prompt, length=ln, dtype=dt,
                         BackColor=C_WHITE, ForegroundColor=C_NAVY)
        else:
            text_item(block, item, cx, y, wd, prompt, length=ln, dtype=dt)
        cx += wd + 14
