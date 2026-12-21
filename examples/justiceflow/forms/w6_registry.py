#!/usr/bin/env python3
"""
w6_registry.py (module)
=======================

Purpose:
    Wave 6 workspace JF_REGISTRY (screen code REGISTRY_FILE, file jf_registry_fmb.xml) for the registry
    clerk, plus the small set of layout and PL/SQL helpers that the other two court workspaces
    (w6_calendar.py, w6_hearing.py) reuse. All three modules belong to the same work package (WO-6C, agent F1).

    Two stacked sections switched by underline-style tab buttons:
      1. Referral inbox - paged list (list_referral_inbox), a detail card for the selected referral and
         three real actions: Acknowledge (acknowledge_referral), Return for clarification
         (request_clarification, note mandatory) and Register court file (register_court_file; the court
         file reference is typed, the idempotency key is generated in code, a duplicate hit is explained in
         words).
      2. Court files - paged list (list_court_files_page), the selected file's counts
         (list_court_file_charges; every count shows its own status and its own court decision, so
         recommended, approved, filed and adjudicated are never merged into one word) and a
         Request a hearing card (request_hearing).

    Registering a court file in this demonstration records a demonstration event. It is not a legal filing
    and the screen says so next to the button.

Transaction choice (whole form):
    Every action is a single step, so a successful API call is saved immediately with
    FORMS_DDL('COMMIT') inside COMMIT_NOW. There are no Save / Discard buttons. A refused call leaves
    nothing to save (the package rolled back to its own savepoint).

Security:
    Identity, role and location are never taken from the screen. Buttons are never hidden or disabled as a
    security measure: every action is attempted through the API, which refuses with the uniform ORA-20100.
    ORA-20100 shows "Restricted" in the status pill and an explanatory line.

Key Input Dependencies:
    generate_wave5_forms.py, w6_common.py, jf_common.pld (start_shell, set_status, set_dirty,
    safe_error_message, trace_line, try_item_colors), JF_API.JF_REGISTRY_API (sql/08) and
    JF_API.JF_WORKSPACE_API (WO-6A: list_referral_inbox, list_court_files_page, list_court_file_charges,
    request_hearing).

Usage Examples:
    python3 examples/justiceflow/forms/generate_wave6_forms.py --theme "$W/theme/bcds_theme_olb.xml" \
        --out "$W/scratch-f1" --only w6_registry

Index:
    build, plus shared helpers: stacked_canvas, list_item, hidden_item, poplist, tlist, textarea,
    pager_buttons, fill_block, PU_LBL, PU_TYPE_LBL, PU_SHOW_ERR, PU_COMMIT_NOW, tab_colors_unit
"""

import sys
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from w6_common import (  # noqa: E402
    C_BG, C_MUTED, C_NAVY, C_TEAL, C_WHITE, MAIN_W, MAIN_X, ET, bean_item, card_rect,
    default_menu_triggers, display_item, el, finish_shell, make_shell,
    program_unit, push_button, section_card, static_text, text_item, trigger,
)

FORM_FILE = "jf_registry_fmb.xml"

LIST_H = 20                 # height of one list row
LIST_GAP = 2                # extra space between rows (pitch = 22)
LIST_PITCH = LIST_H + LIST_GAP
HEAD_Y = 52                 # first list row below the card top (column prompts sit above it)
TAB_Y = 136                 # underline tab buttons
SECTION_Y = 174             # stacked canvases start here
SECTION_H = 460             # ... and end at 634 (status strip starts at 642)


# ---------------------------------------------------------------------------
# Shared layout helpers (also imported by w6_calendar.py and w6_hearing.py)
# ---------------------------------------------------------------------------

def stacked_canvas(name: str, visible: bool, y: int = SECTION_Y, h: int = SECTION_H) -> ET.Element:
    """A detached stacked canvas over the main area; pass it to finish_shell(stacked_canvases=[...])."""
    return el(None, "Canvas", Name=name, CanvasType="Stacked", WindowName="WIN", Width=MAIN_W, Height=h,
              ViewportXPosition=MAIN_X, ViewportYPosition=y, ViewportWidth=MAIN_W, ViewportHeight=h,
              Visible="true" if visible else "false", Bevel="None",
              VisualAttributeName="BCDS_VA_CANVAS", BackColor=C_BG)


def hidden_item(block: ET.Element, name: str, dtype: str = "Char", length: int = 60, init: Optional[str] = None,
                **extra) -> ET.Element:
    """A text item with no canvas: program state or a list column the user never sees."""
    attrs = dict(ItemType="Text Item", DataType=dtype, MaximumLength=length)
    if init is not None:
        attrs["InitializeValue"] = init
    attrs.update(extra)
    return el(block, "Item", Name=name, **attrs)


def list_item(block: ET.Element, name: str, prompt: str, x: int, y: int, w: int, canvas: str,
              length: int = 80, dtype: str = "Char") -> ET.Element:
    """One read-only column of a multi-row list block (prompt above acts as the column heading)."""
    return text_item(block, name, x, y, w, prompt, length=length, dtype=dtype, h=LIST_H, canvas=canvas,
                     UpdateAllowed="false", DistanceBetweenRecords=str(LIST_GAP))


def list_block(form: ET.Element, name: str, rows: int, cols: Sequence[Tuple], x: int, y: int, canvas: str,
               hidden: Sequence[Tuple] = (), on_select: Optional[str] = None) -> ET.Element:
    """Multi-row, non-database list block. cols: (item, prompt, x offset, width, length, dtype).

    The current record is highlighted by RecordVisualAttributeGroupName. Insert is left allowed on purpose:
    the fill code creates records with NEXT_RECORD (a blank trailing record is harmless: every action first
    checks that the selected row has an id).
    """
    blk = el(form, "Block", Name=name, DatabaseBlock="false", RecordsDisplayCount=str(rows),
             QueryAllowed="false", DeleteAllowed="false",
             RecordVisualAttributeGroupName="BCDS_VA_CURRENT_RECORD")
    for c in cols:
        item, prompt, xo, wd = c[0], c[1], c[2], c[3]
        length = c[4] if len(c) > 4 else 80
        dtype = c[5] if len(c) > 5 else "Char"
        list_item(blk, item, prompt, x + xo, y, wd, canvas, length, dtype)
    for h in hidden:
        hidden_item(blk, h[0], h[1] if len(h) > 1 else "Number", h[2] if len(h) > 2 else 40)
    if on_select:
        trigger(blk, "WHEN-NEW-RECORD-INSTANCE",
                f"BEGIN\n  IF NVL(:CTL.BUSY, 'N') <> 'Y' THEN\n    {on_select}\n  END IF;\nEND;")
    return blk


def poplist(block: ET.Element, name: str, x: int, y: int, w: int, prompt: str, values: Sequence[Tuple[str, str]],
            canvas: str = "CV", init: Optional[str] = None, style: str = "Poplist", h: int = 26,
            length: int = 40) -> ET.Element:
    """A List Item with readable labels and code values (ListItemElement Name=label, Value=code)."""
    attrs = dict(ListStyle=style)
    if init is not None:
        attrs["InitializeValue"] = init
    item = text_item(block, name, x, y, w, prompt, length=length, h=h, canvas=canvas, ItemType="List Item", **attrs)
    for i, (label, value) in enumerate(values, 1):
        el(item, "ListItemElement", Index=str(i), Name=label, Value=value)
    return item


def tlist(block: ET.Element, name: str, x: int, y: int, w: int, h: int, canvas: str) -> ET.Element:
    """An empty T-list (native list box) that PL/SQL fills with ADD_LIST_ELEMENT (no navigation needed)."""
    item = el(block, "Item", Name=name, ItemType="List Item", ListStyle="Tlist", DataType="Char",
              MaximumLength=60, CanvasName=canvas, XPosition=x, YPosition=y, Width=w, Height=h,
              VisualAttributeName="BCDS_VA_TEXT")
    # Forms refuses a list with no elements at compile time; PL/SQL clears and refills it at run time.
    el(item, "ListItemElement", Index="1", Name="-", Value="-")
    return item


def textarea(block: ET.Element, name: str, x: int, y: int, w: int, h: int, prompt: str, canvas: str,
             length: int = 500) -> ET.Element:
    """A multi-line, word-wrapped text field."""
    return text_item(block, name, x, y, w, prompt, length=length, h=h, canvas=canvas,
                     MultiLine="true", WrapStyle="Word")


def pager_buttons(ctl: ET.Element, prefix: str, proc: str, page_item: str, info_item: str, x_right: int, y: int,
                  canvas: str, info_w: int = 230, with_refresh: bool = True) -> None:
    """Previous / Next (/ Refresh) small buttons right-aligned to x_right plus a 'Page n of m' display."""
    bw, gap = 80, 8
    x_ref = x_right - bw
    x_nxt = (x_ref - gap - bw) if with_refresh else x_ref
    x_prv = x_nxt - gap - bw
    push_button(ctl, f"BTN_{prefix}_PREV", "Previous", x_prv, y, w=bw, h=24, canvas=canvas, role="SECONDARY",
                code=f"{proc}(GREATEST(NVL(TO_NUMBER(:CTL.{page_item}), 1) - 1, 1));")
    push_button(ctl, f"BTN_{prefix}_NEXT", "Next", x_nxt, y, w=bw, h=24, canvas=canvas, role="SECONDARY",
                code=f"{proc}(NVL(TO_NUMBER(:CTL.{page_item}), 1) + 1);")
    if with_refresh:
        push_button(ctl, f"BTN_{prefix}_REFRESH", "Refresh", x_ref, y, w=bw, h=24, canvas=canvas,
                    role="SECONDARY", code=f"{proc}(NVL(TO_NUMBER(:CTL.{page_item}), 1));")
    display_item(ctl, info_item, x_prv - 10 - info_w, y + 1, info_w, h=22, canvas=canvas, length=80,
                 ForegroundColor=C_MUTED, BackColor=C_WHITE, Justification="Right")


def tab_button(ctl: ET.Element, name: str, label: str, x: int, w: int, code: str) -> None:
    push_button(ctl, name, label, x, TAB_Y, w=w, h=30, role="SECONDARY", code=code)


def fill_block(proc: str, block: str, call: str, cols: Sequence[Tuple[str, str]], decls: Sequence[str] = (),
               cond: Optional[str] = None, paged: bool = True, page_size: int = 5, page_item: str = "PAGE_NO",
               info_item: str = "PAGE_INFO", after: str = "", empty_msg: str = "Nothing to show.", row_extra: str = "") -> str:
    """PL/SQL program unit: call one list procedure, fill a non-database block, report plainly.

    call : the API call text (may use v_pg, v_total, v_cnt which are declared here).
    cols : (block item, PL/SQL expression using the loop index i).
    cond : optional PL/SQL boolean over i (rows that fail it are skipped; for local-day filtering).
    after: PL/SQL run after the rows are in the block and CTL.BUSY is reset (detail refresh, bean refresh).
    Navigation built-ins are used here only: this unit is called from buttons, never from a navigational
    trigger. Any error shows Restricted (ORA-20100) or the plain message via SHOW_ERR.
    """
    d = "".join(f"          {x};\n" for x in decls)
    sig = f"PROCEDURE {proc}(p_page IN NUMBER) IS" if paged else f"PROCEDURE {proc} IS"
    pg = ("          v_pg    NUMBER := GREATEST(NVL(p_page, 1), 1);\n" if paged
          else "          v_pg    NUMBER := 1;\n")
    pager = ""
    retry = ""
    if paged:
        retry = f"""          IF v_cnt = 0 AND v_pg > 1 THEN
            v_pg := 1;
            {call}
          END IF;
          :CTL.{page_item} := v_pg;
          :CTL.{info_item} := 'Page ' || TO_CHAR(v_pg) || ' of '
            || TO_CHAR(GREATEST(CEIL(v_total / {page_size}), 1));
"""
    assigns = "\n".join(f"              :{block}.{it} := {ex};" for it, ex in cols)
    empty_block = (f"          IF v_n = 0 THEN\n            jf_common.set_status('{empty_msg}');\n          END IF;\n"
                   if empty_msg else "")
    open_if = f"            IF {cond} THEN\n" if cond else "            IF TRUE THEN\n"
    return f"""
        {sig}
{pg}          v_total NUMBER := 0;
          v_cnt   NUMBER := 0;
          v_n     NUMBER := 0;
{d}        BEGIN
          {call}
{retry}          :CTL.BUSY := 'Y';
          GO_BLOCK('{block}');
          CLEAR_BLOCK(NO_VALIDATE);
          FOR i IN 1 .. v_cnt LOOP
{open_if}              v_n := v_n + 1;
              IF v_n > 1 THEN
                NEXT_RECORD;
              END IF;
{assigns}
{row_extra}            END IF;
          END LOOP;
          IF v_n > 0 THEN
            FIRST_RECORD;
          END IF;
          :CTL.BUSY := 'N';
          :CTL.STATUS_PILL := NULL;
          {after}
{empty_block}        EXCEPTION
          WHEN OTHERS THEN
            :CTL.BUSY := 'N';
            show_err(SQLCODE, SQLERRM);
        END {proc};
"""


# Readable words for codes: PRE_HEARING -> Pre hearing. Idempotent on text that is already readable.
PU_LBL = """
        FUNCTION lbl(p_code IN VARCHAR2) RETURN VARCHAR2 IS
        BEGIN
          IF p_code IS NULL THEN
            RETURN NULL;
          END IF;
          RETURN INITCAP(REPLACE(p_code, '_', ' '));
        END lbl;
        """

# Hearing type code to the words the court uses (codes from the HEARING_TYPE lookup in sql/05).
PU_TYPE_LBL = """
        FUNCTION type_lbl(p_code IN VARCHAR2) RETURN VARCHAR2 IS
        BEGIN
          IF p_code = 'FIRST_APP' THEN
            RETURN 'First Appearance';
          ELSIF p_code = 'ARRAIGN' THEN
            RETURN 'Arraignment';
          ELSIF p_code = 'TRIAL' THEN
            RETURN 'Trial Sitting';
          END IF;
          RETURN lbl(p_code);
        END type_lbl;
        """

# One place that turns an error into the status pill and a plain sentence.
PU_SHOW_ERR = """
        PROCEDURE show_err(p_code IN NUMBER, p_msg IN VARCHAR2) IS
        BEGIN
          IF p_code = -20100 THEN
            :CTL.STATUS_PILL := 'Restricted';
            jf_common.set_status('You do not have access to this workspace or record.');
          ELSIF INSTR(NVL(p_msg, ' '), 'JF-TXN-002') > 0 THEN
            :CTL.STATUS_PILL := 'Needs attention';
            jf_common.set_status('Another user changed this record, refresh and try again.');
          ELSE
            :CTL.STATUS_PILL := 'Needs attention';
            jf_common.set_status(jf_common.safe_error_message(p_msg));
          END IF;
        END show_err;
        """

# Single-step workflow: save right after a successful API call (FORMS_DDL only, never a bare commit).
PU_COMMIT_NOW = """
        PROCEDURE commit_now(p_ok_msg IN VARCHAR2) IS
        BEGIN
          FORMS_DDL('COMMIT');
          IF FORM_SUCCESS THEN
            jf_common.set_dirty('N');
            :CTL.STATUS_PILL := 'Saved';
            jf_common.set_status(p_ok_msg);
          ELSE
            jf_common.set_dirty('Y');
            :CTL.STATUS_PILL := 'Not saved';
            jf_common.set_status('The change could not be saved. Press Refresh and check the record before trying again.');
          END IF;
        END commit_now;
        """


def tab_colors_unit(buttons: Sequence[str]) -> str:
    """TAB_COLORS(p_sec): the selected underline tab gets a white face and teal text, the others the page face."""
    lines = []
    for n, b in enumerate(buttons, 1):
        lines.append(
            f"          IF p_sec = {n} THEN\n"
            f"            jf_common.try_item_colors('CTL.{b}', 'r255g255b255', 'r59g110b108');\n"
            f"          ELSE\n"
            f"            jf_common.try_item_colors('CTL.{b}', 'r244g247b250', 'r100g116b139');\n"
            f"          END IF;")
    return ("\n        PROCEDURE tab_colors(p_sec IN NUMBER) IS\n        BEGIN\n" + "\n".join(lines)
            + "\n        END tab_colors;\n")


PRIMARY = dict(BackColor=C_TEAL, ForegroundColor=C_WHITE)


# ---------------------------------------------------------------------------
# JF_REGISTRY
# ---------------------------------------------------------------------------

def build(theme_vas: List[ET.Element]) -> ET.Element:
    module, form, ctl = make_shell(
        "JF_REGISTRY", "JusticeFlow - Registry", "Workspaces / Registry", "Registry",
        "Referrals from Crown, court files and hearing requests", nav_index=0)
    cv = el(form, "Canvas", Name="CV", CanvasType="Content", WindowName="WIN", Width=1400, Height=680,
            ViewportWidth=1400, ViewportHeight=680, VisualAttributeName="BCDS_VA_CANVAS", BackColor=C_BG)
    cv_in = stacked_canvas("CV_INBOX", True)
    cv_fi = stacked_canvas("CV_FILES", False)

    # program state (no canvas)
    hidden_item(ctl, "BUSY", "Char", 1, "N")
    hidden_item(ctl, "PAGE_NO_I", "Number", 6, "1")
    hidden_item(ctl, "PAGE_NO_F", "Number", 6, "1")

    tab_button(ctl, "BTN_TAB_INBOX", "Referral inbox", MAIN_X, 150, "show_section(1);")
    tab_button(ctl, "BTN_TAB_FILES", "Court files", MAIN_X + 158, 130, "show_section(2);")

    # ---- Section 1: Referral inbox -------------------------------------------------------------
    card_rect(cv_in, "R_BAR_I", 0, 0, MAIN_W, 48)
    bean_item(ctl, "BAR_I", "jf.components.JfProcessBar", 12, 4, MAIN_W - 24, 40, canvas="CV_INBOX")
    section_card(cv_in, "R_INB", "Referrals waiting for the registry", 0, 56, MAIN_W, 130)
    pager_buttons(ctl, "I", "load_inbox", "PAGE_NO_I", "PAGE_INFO_I", MAIN_W - 16, 60, "CV_INBOX")
    list_block(form, "INBOX", 3, [
        ("REF_NO", "Referral number", 16, 130, 12, "Number"),
        ("VERSION_NO", "Version", 152, 70, 6, "Number"),
        ("STATUS", "Status", 228, 190, 40),
        ("RECEIVED", "Received", 424, 180, 40),
        ("CHARGES", "Charges", 610, 70, 6, "Number"),
        ("NOTE", "Note", 686, 450, 400),
    ], 0, HEAD_Y + 56, "CV_INBOX", hidden=[("RECEIPT_ID",), ("ROW_VER",)], on_select="show_inbox_detail;")

    section_card(cv_in, "R_INB_D", "Selected referral", 0, 194, 420, 266)
    display_item(ctl, "D_STATUS", 16, 194 + 44, 188, h=24, canvas="CV_INBOX", prompt="Status", length=40,
                 BackColor=C_WHITE, ForegroundColor=C_NAVY)
    display_item(ctl, "D_VERSION", 214, 194 + 44, 80, h=24, canvas="CV_INBOX", prompt="Version", length=6,
                 BackColor=C_WHITE, ForegroundColor=C_NAVY)
    display_item(ctl, "D_CHARGES", 304, 194 + 44, 80, h=24, canvas="CV_INBOX", prompt="Charges", length=6,
                 BackColor=C_WHITE, ForegroundColor=C_NAVY)
    display_item(ctl, "D_RECEIVED", 16, 194 + 96, 368, h=24, canvas="CV_INBOX", prompt="Received", length=40,
                 BackColor=C_WHITE, ForegroundColor=C_NAVY)
    display_item(ctl, "D_NOTE", 16, 194 + 148, 388, h=56, canvas="CV_INBOX", prompt="Registry note", length=400,
                 MultiLine="true", BackColor=C_WHITE, ForegroundColor=C_NAVY)
    push_button(ctl, "BTN_ACK", "Acknowledge", 420 - 16 - 170, 194 + 224, w=170, h=30, canvas="CV_INBOX",
                role="SECONDARY", code="do_ack;")

    section_card(cv_in, "R_INB_A", "Reply to this referral", 432, 194, 720, 266)
    textarea(ctl, "CLAR_NOTE", 432 + 16, 194 + 40, 688, 56,
             "Note to the referring office (required to return a referral)", "CV_INBOX")
    push_button(ctl, "BTN_CLARIFY", "Return for clarification", 432 + 720 - 16 - 220, 194 + 102, w=220, h=28,
                canvas="CV_INBOX", role="SECONDARY", code="do_clarify;")
    static_text(cv_in, "T_REG_HEAD", "Register a court file", 432 + 16, 194 + 142, size=1100)
    text_item(ctl, "COURT_REF", 432 + 16, 194 + 176, 400, "Court file reference", length=80, h=24, canvas="CV_INBOX")
    push_button(ctl, "BTN_PRIMARY", "Register court file", 432 + 720 - 16 - 190, 194 + 174, w=190, h=28,
                canvas="CV_INBOX", role="PRIMARY", **PRIMARY, code="do_register;")
    display_item(ctl, "REG_RESULT", 432 + 16, 194 + 210, 688, h=22, canvas="CV_INBOX", length=300,
                 BackColor=C_WHITE, ForegroundColor=C_NAVY)
    static_text(cv_in, "T_REG_NOTE",
                "Demonstration record only, not a legal filing.",
                432 + 16, 194 + 240, size=1000, weight="Medium", color=C_MUTED)

    # ---- Section 2: Court files ----------------------------------------------------------------
    card_rect(cv_fi, "R_BAR", 0, 0, MAIN_W, 48)
    bean_item(ctl, "BAR", "jf.components.JfProcessBar", 12, 4, MAIN_W - 24, 40, canvas="CV_FILES")
    section_card(cv_fi, "R_FIL", "Court files at your location", 0, 56, MAIN_W, 130)
    pager_buttons(ctl, "F", "load_files", "PAGE_NO_F", "PAGE_INFO_F", MAIN_W - 16, 60, "CV_FILES")
    list_block(form, "FILES", 3, [
        ("FILE_REF", "Court file", 16, 220, 80),
        ("STATUS", "Status", 242, 190, 40),
        ("RELEASE_VER", "Release version", 438, 110, 6, "Number"),
        ("CHARGES", "Counts", 554, 80, 6, "Number"),
        ("HEARINGS", "Hearings", 640, 80, 6, "Number"),
    ], 0, HEAD_Y + 56, "CV_FILES", hidden=[("FILE_ID",), ("ROW_VER",)], on_select="show_file_detail;")

    section_card(cv_fi, "R_FIL_C", "Counts on the selected file", 0, 194, 700, 266)
    tlist(ctl, "COUNTS_LIST", 16, 194 + 40, 668, 188, "CV_FILES")
    static_text(cv_fi, "T_FIL_C_NOTE",
                "Status and court decision for each count.",
                16, 194 + 240, size=1000, weight="Medium", color=C_MUTED)

    section_card(cv_fi, "R_FIL_H", "Request a hearing", 712, 194, 440, 266)
    poplist(ctl, "REQ_TYPE", 712 + 16, 194 + 44, 220, "Hearing type",
            [("First Appearance", "FIRST_APP"), ("Arraignment", "ARRAIGN"), ("Trial Sitting", "TRIAL")],
            canvas="CV_FILES", init="FIRST_APP")
    text_item(ctl, "REQ_DUR", 712 + 252, 194 + 44, 110, "Minutes", length=4, dtype="Number", h=26,
              canvas="CV_FILES", InitializeValue="30")
    textarea(ctl, "REQ_REASON", 712 + 16, 194 + 100, 408, 76, "Reason for the request (required)", "CV_FILES", 400)
    push_button(ctl, "BTN_REQ_HEARING", "Request hearing", 712 + 440 - 16 - 190, 194 + 192, w=190, h=28,
                canvas="CV_FILES", role="PRIMARY", **PRIMARY, code="do_request_hearing;")
    static_text(cv_fi, "T_FIL_H_NOTE", "A scheduler books the time.",
                712 + 16, 194 + 236, size=1000, weight="Medium", color=C_MUTED)

    # ---- PL/SQL (callee before caller) ---------------------------------------------------------
    program_unit(form, "LBL", PU_LBL)
    program_unit(form, "SHOW_ERR", PU_SHOW_ERR)
    program_unit(form, "COMMIT_NOW", PU_COMMIT_NOW)
    program_unit(form, "TAB_COLORS", tab_colors_unit(["BTN_TAB_INBOX", "BTN_TAB_FILES"]))

    program_unit(form, "SHOW_INBOX_DETAIL", """
        PROCEDURE show_inbox_detail IS
          v_s VARCHAR2(400); v_t VARCHAR2(400); v_d VARCHAR2(400);
        BEGIN
          :CTL.REG_RESULT := NULL;
          v_s := 'Referral|Registration|Scheduling|Hearings|Disposition|Closure';
          v_t := 'unknown|unknown|unknown|unknown|unknown|unknown';
          IF :INBOX.RECEIPT_ID IS NOT NULL THEN
            BEGIN
              jf_api.jf_process_api.get_process_bar('COURT_RECEIPT', :INBOX.RECEIPT_ID, v_s, v_t, v_d);
            EXCEPTION
              WHEN OTHERS THEN
                v_t := 'unknown|unknown|unknown|unknown|unknown|unknown';  -- never shown as not started
            END;
          END IF;
          SET_CUSTOM_PROPERTY('CTL.BAR_I', 1, 'STAGES', v_s);
          SET_CUSTOM_PROPERTY('CTL.BAR_I', 1, 'STATES', LOWER(v_t));
          SET_CUSTOM_PROPERTY('CTL.BAR_I', 1, 'FONT_SIZE', '12');
          jf_common.trace_line('PROCESS_BAR ctx=COURT_RECEIPT key=' || :INBOX.RECEIPT_ID || ' states=' || LOWER(v_t));
          IF :INBOX.RECEIPT_ID IS NULL THEN
            :CTL.D_STATUS   := NULL;
            :CTL.D_VERSION  := NULL;
            :CTL.D_CHARGES  := NULL;
            :CTL.D_RECEIVED := NULL;
            :CTL.D_NOTE     := NULL;
          ELSE
            :CTL.D_STATUS   := :INBOX.STATUS;
            :CTL.D_VERSION  := TO_CHAR(:INBOX.VERSION_NO);
            :CTL.D_CHARGES  := TO_CHAR(:INBOX.CHARGES);
            :CTL.D_RECEIVED := :INBOX.RECEIVED;
            :CTL.D_NOTE     := :INBOX.NOTE;
          END IF;
        END show_inbox_detail;
        """)

    program_unit(form, "LOAD_INBOX", fill_block(
        "load_inbox", "INBOX",
        "jf_api.jf_workspace_api.list_referral_inbox(v_pg, 3, v_total, v_cnt, v_rid, v_rel, v_ver, v_st, "
        "v_recv, v_chg, v_note, v_rv);",
        [("RECEIPT_ID", "v_rid(i)"), ("REF_NO", "v_rid(i)"), ("VERSION_NO", "v_ver(i)"),
         ("STATUS", "lbl(v_st(i))"), ("RECEIVED", "v_recv(i)"), ("CHARGES", "v_chg(i)"),
         ("NOTE", "v_note(i)"), ("ROW_VER", "v_rv(i)")],
        decls=["v_rid jf_api.jf_types.t_num_tab", "v_rel jf_api.jf_types.t_num_tab",
               "v_ver jf_api.jf_types.t_num_tab", "v_st jf_api.jf_types.t_vc2_tab",
               "v_recv jf_api.jf_types.t_vc2_tab", "v_chg jf_api.jf_types.t_num_tab",
               "v_note jf_api.jf_types.t_vc2_tab", "v_rv jf_api.jf_types.t_num_tab"],
        page_size=3, page_item="PAGE_NO_I", info_item="PAGE_INFO_I",
        after="show_inbox_detail;", empty_msg="No referrals waiting."))

    program_unit(form, "DO_ACK", """
        PROCEDURE do_ack IS
          v_new NUMBER;
        BEGIN
          IF :INBOX.RECEIPT_ID IS NULL THEN
            jf_common.set_status('Select a referral in the list first.');
            RETURN;
          END IF;
          jf_api.jf_registry_api.acknowledge_referral(:INBOX.RECEIPT_ID, :INBOX.ROW_VER, v_new);
          jf_common.trace_line('REGISTRY_ACK receipt=' || TO_CHAR(:INBOX.RECEIPT_ID));
          commit_now('Referral ' || TO_CHAR(:INBOX.REF_NO) || ' acknowledged.');
          load_inbox(NVL(TO_NUMBER(:CTL.PAGE_NO_I), 1));
        EXCEPTION
          WHEN OTHERS THEN
            show_err(SQLCODE, SQLERRM);
        END do_ack;
        """)

    program_unit(form, "DO_CLARIFY", """
        PROCEDURE do_clarify IS
          v_new NUMBER;
        BEGIN
          IF :INBOX.RECEIPT_ID IS NULL THEN
            jf_common.set_status('Select a referral in the list first.');
            RETURN;
          END IF;
          IF TRIM(:CTL.CLAR_NOTE) IS NULL THEN
            jf_common.set_status('Write a note for the referring office before returning the referral.');
            RETURN;
          END IF;
          jf_api.jf_registry_api.request_clarification(:INBOX.RECEIPT_ID, :INBOX.ROW_VER,
                                                       TRIM(:CTL.CLAR_NOTE), v_new);
          jf_common.trace_line('REGISTRY_CLARIFY receipt=' || TO_CHAR(:INBOX.RECEIPT_ID));
          commit_now('Referral ' || TO_CHAR(:INBOX.REF_NO) || ' returned for clarification.');
          :CTL.CLAR_NOTE := NULL;
          load_inbox(NVL(TO_NUMBER(:CTL.PAGE_NO_I), 1));
        EXCEPTION
          WHEN OTHERS THEN
            show_err(SQLCODE, SQLERRM);
        END do_clarify;
        """)

    program_unit(form, "DO_REGISTER", """
        PROCEDURE do_register IS
          v_file NUMBER;
          v_dup  VARCHAR2(1);
          v_key  VARCHAR2(120);
          v_ref  VARCHAR2(80);
          v_msg  VARCHAR2(300);
        BEGIN
          IF :INBOX.RECEIPT_ID IS NULL THEN
            jf_common.set_status('Select a referral in the list first.');
            RETURN;
          END IF;
          v_ref := TRIM(:CTL.COURT_REF);
          IF v_ref IS NULL THEN
            jf_common.set_status('Type the court file reference first.');
            RETURN;
          END IF;
          v_key := SUBSTR('REG-' || TO_CHAR(:INBOX.RECEIPT_ID) || '-' || TO_CHAR(:INBOX.VERSION_NO)
                          || '-' || UPPER(v_ref), 1, 120);
          jf_api.jf_registry_api.register_court_file(:INBOX.RECEIPT_ID, v_ref, v_key, v_file, v_dup);
          jf_common.trace_line('REGISTRY_REGISTER receipt=' || TO_CHAR(:INBOX.RECEIPT_ID) || ' dup=' || v_dup);
          IF v_dup = 'Y' THEN
            v_msg := 'This referral was already registered with the same reference. Nothing new was created.';
          ELSE
            v_msg := 'Court file ' || v_ref || ' registered. This recorded a demonstration event, not a legal filing.';
          END IF;
          commit_now(v_msg);
          :CTL.COURT_REF := NULL;
          load_inbox(NVL(TO_NUMBER(:CTL.PAGE_NO_I), 1));
          :CTL.REG_RESULT := v_msg;
        EXCEPTION
          WHEN OTHERS THEN
            show_err(SQLCODE, SQLERRM);
        END do_register;
        """)

    program_unit(form, "LOAD_COUNTS", """
        PROCEDURE load_counts(p_file_id IN NUMBER) IS
          v_cnt   NUMBER := 0;
          v_ids   jf_api.jf_types.t_num_tab;
          v_codes jf_api.jf_types.t_vc2_tab;
          v_st    jf_api.jf_types.t_vc2_tab;
          v_disp  jf_api.jf_types.t_vc2_tab;
        BEGIN
          CLEAR_LIST('CTL.COUNTS_LIST');
          IF p_file_id IS NULL THEN
            RETURN;
          END IF;
          jf_api.jf_workspace_api.list_court_file_charges(p_file_id, v_cnt, v_ids, v_codes, v_st, v_disp);
          FOR i IN 1 .. v_cnt LOOP
            ADD_LIST_ELEMENT('CTL.COUNTS_LIST', i,
              SUBSTR(v_codes(i) || '   |   Status: ' || NVL(lbl(v_st(i)), 'Not stated')
                     || '   |   Court decision: ' || NVL(lbl(v_disp(i)), 'None recorded'), 1, 200),
              TO_CHAR(v_ids(i)));
          END LOOP;
          IF v_cnt = 0 THEN
            jf_common.set_status('This court file has no counts to show.');
          END IF;
        EXCEPTION
          WHEN OTHERS THEN
            show_err(SQLCODE, SQLERRM);
        END load_counts;
        """)

    program_unit(form, "SHOW_FILE_DETAIL", """
        PROCEDURE show_file_detail IS
          v_s VARCHAR2(400); v_t VARCHAR2(400); v_d VARCHAR2(400);
        BEGIN
          load_counts(:FILES.FILE_ID);
          v_s := 'Referral|Registration|Scheduling|Hearings|Disposition|Closure';
          v_t := 'unknown|unknown|unknown|unknown|unknown|unknown';
          IF :FILES.FILE_ID IS NOT NULL THEN
            BEGIN
              jf_api.jf_process_api.get_process_bar('COURT', :FILES.FILE_ID, v_s, v_t, v_d);
            EXCEPTION
              WHEN OTHERS THEN
                v_t := 'unknown|unknown|unknown|unknown|unknown|unknown';  -- never shown as not started
            END;
          END IF;
          SET_CUSTOM_PROPERTY('CTL.BAR', 1, 'STAGES', v_s);
          SET_CUSTOM_PROPERTY('CTL.BAR', 1, 'STATES', LOWER(v_t));
          SET_CUSTOM_PROPERTY('CTL.BAR', 1, 'FONT_SIZE', '12');
          jf_common.trace_line('PROCESS_BAR ctx=COURT key=' || :FILES.FILE_ID || ' states=' || LOWER(v_t));
        END show_file_detail;
        """)

    program_unit(form, "STATUS_VA", """
        -- same colour language as the process bar: green done/final, blue in progress, amber waiting/returned, grey not started
        FUNCTION status_va(p_code IN VARCHAR2) RETURN VARCHAR2 IS
        BEGIN
          RETURN CASE p_code
            WHEN 'DISPOSITION_RECORDED' THEN 'BCDS_VA_SUCCESS'
            WHEN 'ADMIN_CLOSED'         THEN 'BCDS_VA_SUCCESS'
            WHEN 'REGISTERED'           THEN 'BCDS_VA_INFO'
            WHEN 'PRE_HEARING'          THEN 'BCDS_VA_INFO'
            WHEN 'ACTIVE'               THEN 'BCDS_VA_INFO'
            ELSE 'BCDS_VA_TEXT' END;
        END status_va;
        """)

    program_unit(form, "LOAD_FILES", fill_block(
        "load_files", "FILES",
        "jf_api.jf_workspace_api.list_court_files_page(v_pg, 3, v_total, v_cnt, v_fid, v_ref, v_st, v_tier, "
        "v_rel, v_chg, v_hr, v_rv);",
        [("FILE_ID", "v_fid(i)"), ("FILE_REF", "v_ref(i)"), ("STATUS", "lbl(v_st(i))"),
         ("RELEASE_VER", "v_rel(i)"), ("CHARGES", "v_chg(i)"), ("HEARINGS", "v_hr(i)"), ("ROW_VER", "v_rv(i)")],
        decls=["v_fid jf_api.jf_types.t_num_tab", "v_ref jf_api.jf_types.t_vc2_tab",
               "v_st jf_api.jf_types.t_vc2_tab", "v_tier jf_api.jf_types.t_vc2_tab",
               "v_rel jf_api.jf_types.t_num_tab", "v_chg jf_api.jf_types.t_num_tab",
               "v_hr jf_api.jf_types.t_num_tab", "v_rv jf_api.jf_types.t_num_tab"],
        page_size=3, page_item="PAGE_NO_F", info_item="PAGE_INFO_F",
        after="show_file_detail;", empty_msg="No court files at your location yet.",
        row_extra="              SET_ITEM_INSTANCE_PROPERTY('FILES.STATUS', v_n, VISUAL_ATTRIBUTE, status_va(v_st(i)));\n"))

    program_unit(form, "SHOW_SECTION", """
        PROCEDURE show_section(p_sec IN NUMBER) IS
        BEGIN
          GO_ITEM('CTL.BTN_TAB_INBOX');
          IF p_sec = 2 THEN
            HIDE_VIEW('CV_INBOX');
            SHOW_VIEW('CV_FILES');
            load_files(NVL(TO_NUMBER(:CTL.PAGE_NO_F), 1));
          ELSE
            HIDE_VIEW('CV_FILES');
            SHOW_VIEW('CV_INBOX');
            GO_BLOCK('INBOX');
          END IF;
          tab_colors(p_sec);
          jf_common.trace_line('REGISTRY_SECTION sec=' || TO_CHAR(p_sec));
        END show_section;
        """)

    program_unit(form, "DO_REQUEST_HEARING", """
        PROCEDURE do_request_hearing IS
          v_hid NUMBER;
        BEGIN
          IF :FILES.FILE_ID IS NULL THEN
            jf_common.set_status('Select a court file in the list first.');
            RETURN;
          END IF;
          IF TRIM(:CTL.REQ_REASON) IS NULL THEN
            jf_common.set_status('Write the reason for the hearing request first.');
            RETURN;
          END IF;
          jf_api.jf_workspace_api.request_hearing(:FILES.FILE_ID, :CTL.REQ_TYPE, :CTL.REQ_DUR,
                                                  TRIM(:CTL.REQ_REASON), v_hid);
          jf_common.trace_line('REGISTRY_REQUEST_HEARING file=' || TO_CHAR(:FILES.FILE_ID));
          commit_now('Hearing requested for court file ' || :FILES.FILE_REF || '. A scheduler can now book a time.');
          :CTL.REQ_REASON := NULL;
          load_files(NVL(TO_NUMBER(:CTL.PAGE_NO_F), 1));
        EXCEPTION
          WHEN OTHERS THEN
            show_err(SQLCODE, SQLERRM);
        END do_request_hearing;
        """)

    program_unit(form, "REFRESH_ALL", """
        PROCEDURE refresh_all IS
        BEGIN
          IF NVL(:SYSTEM.CURSOR_BLOCK, 'X') = 'FILES' THEN
            load_files(NVL(TO_NUMBER(:CTL.PAGE_NO_F), 1));
          ELSE
            load_inbox(NVL(TO_NUMBER(:CTL.PAGE_NO_I), 1));
          END IF;
        END refresh_all;
        """)

    trigger(form, "WHEN-NEW-FORM-INSTANCE", """
        BEGIN
          DEFAULT_VALUE(NVL(:PARAMETER.UI_TRACE, 'N'), 'GLOBAL.JF_UI_TRACE');
          GO_BLOCK('INBOX');
          jf_common.start_shell('Registry', 'REGISTRY_FILE');
          load_inbox(1);
          tab_colors(1);
        END;
        """)
    default_menu_triggers(form, refresh_code="refresh_all;",
                          save_code="jf_common.set_status('Each action is saved as soon as it succeeds.');")
    finish_shell(form, "JusticeFlow - Registry", theme_vas, stacked_canvases=[cv_in, cv_fi])
    return module
