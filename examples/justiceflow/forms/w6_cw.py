#!/usr/bin/env python3
"""
w6_cw.py (library)
==================

Purpose:
    Shared building blocks for the four Wave 6 casework forms (Police RCC, Crown intake, Crown assessment,
    Supervisor review), each a master-detail screen over JF_CASEWORK_API: a list of records on top, the
    selected record's detail and its actions below, and a few tabs for the secondary lists.

    The master list is a multi-row block filled by a button or tab (navigation is allowed there); every
    detail list is a T-list filled with ADD_LIST_ELEMENT, so selecting a row never needs navigation.

Index:
    PU_TIER, PU_KEY, guard, action_unit, section_unit, fill_poplist_unit, PRIMARY, common_units
"""

import sys
from pathlib import Path
from typing import Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent))
from w6_registry import (  # noqa: E402,F401
    HEAD_Y, PRIMARY, PU_COMMIT_NOW, PU_LBL, PU_SHOW_ERR, fill_block, hidden_item, list_block, pager_buttons,
    poplist, stacked_canvas, tab_button, tab_colors_unit, textarea, tlist,
)
from w6_common import program_unit  # noqa: E402

# Access level words (codes come from the sensitivity tier lookup).
PU_TIER = """
        FUNCTION tier_word(p_tier IN VARCHAR2) RETURN VARCHAR2 IS
        BEGIN
          RETURN CASE UPPER(NVL(p_tier, ' '))
                   WHEN 'P1' THEN 'Released notice'
                   WHEN 'P2' THEN 'Working'
                   WHEN 'P3' THEN 'Privileged'
                   WHEN 'P4' THEN 'Sealed'
                   ELSE lbl(p_tier)
                 END;
        END tier_word;
        """

# A fresh idempotency key for one user action (the user never sees or types it).
PU_KEY = """
        FUNCTION new_key(p_prefix IN VARCHAR2, p_id IN NUMBER) RETURN VARCHAR2 IS
        BEGIN
          RETURN p_prefix || '-' || TO_CHAR(NVL(p_id, 0)) || '-' || TO_CHAR(SYSTIMESTAMP, 'YYYYMMDDHH24MISSFF3');
        END new_key;
        """


def guard(cond: str, msg: str) -> str:
    """PL/SQL: stop with a plain message when cond is true."""
    m = msg.replace("'", "''")
    return (f"          IF {cond} THEN\n            jf_common.set_status('{m}');\n            RETURN;\n          END IF;\n")


def action_unit(name: str, guards: Sequence[str], decls: Sequence[str], body: str, ok_msg: str, post: str,
                trace: str) -> str:
    """One user action: guards, the API call(s), save at once with FORMS_DDL, then reload."""
    d = "".join(f"          {x};\n" for x in decls)
    g = "".join(guards)
    return f"""
        PROCEDURE {name} IS
{d}        BEGIN
{g}          {body}
          jf_common.trace_line('{trace}');
          commit_now({ok_msg});
          {post}
        EXCEPTION
          WHEN OTHERS THEN
            show_err(SQLCODE, SQLERRM);
            BEGIN
              FORMS_DDL('ROLLBACK');
            EXCEPTION
              WHEN OTHERS THEN
                NULL;
            END;
        END {name};
"""


def section_unit(tabs: Sequence[str], canvases: Sequence[str], loaders: Sequence[str], trace: str) -> str:
    """SHOW_SECTION(p_sec): show one stacked canvas, hide the others, load its data, colour the tabs."""
    lines = []
    for n, (cv, ld) in enumerate(zip(canvases, loaders), 1):
        lines.append(f"          {'IF' if n == 1 else 'ELSIF'} p_sec = {n} THEN")
        for k, other in enumerate(canvases, 1):
            if k != n:
                lines.append(f"            HIDE_VIEW('{other}');")
        lines.append(f"            SHOW_VIEW('{cv}');")
        lines.append(f"            {ld}")
    lines.append("          END IF;")
    return f"""
        PROCEDURE show_section(p_sec IN NUMBER) IS
        BEGIN
          GO_ITEM('CTL.{tabs[0]}');
{chr(10).join(lines)}
          tab_colors(p_sec);
          jf_common.trace_line('{trace} sec=' || TO_CHAR(p_sec));
        END show_section;
        """


def fill_poplist_unit(name: str, item: str, call: str, decls: Sequence[str], elem: str, first: str,
                      value_expr: str) -> str:
    """Fill a poplist at run time: a leading prompt element then one element per API row."""
    d = "".join(f"          {x};\n" for x in decls)
    return f"""
        PROCEDURE {name} IS
          v_cnt NUMBER := 0;
{d}        BEGIN
          {call}
          CLEAR_LIST('CTL.{item}');
          ADD_LIST_ELEMENT('CTL.{item}', 1, '{first}', '0');
          FOR i IN 1 .. v_cnt LOOP
            ADD_LIST_ELEMENT('CTL.{item}', i + 1, SUBSTR({elem}, 1, 120), {value_expr});
          END LOOP;
          :CTL.{item} := '0';
        EXCEPTION
          WHEN OTHERS THEN
            show_err(SQLCODE, SQLERRM);
        END {name};
"""


def common_units(form, tab_buttons: Sequence[str]) -> None:
    """Program units every casework form needs, callee before caller."""
    program_unit(form, "LBL", PU_LBL)
    program_unit(form, "TIER_WORD", PU_TIER)
    program_unit(form, "NEW_KEY", PU_KEY)
    program_unit(form, "SHOW_ERR", PU_SHOW_ERR)
    program_unit(form, "COMMIT_NOW", PU_COMMIT_NOW)
    if tab_buttons:
        program_unit(form, "TAB_COLORS", tab_colors_unit(list(tab_buttons)))
