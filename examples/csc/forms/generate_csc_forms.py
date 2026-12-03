#!/usr/bin/env python3
"""
generate_csc_forms.py (CLI)
===========================

Purpose:
    Write the Forms XML for the CSC example app (Civic Service Cases): CSC_SEARCH and CSC_CASE (forms) and
    CSC_MENU (menu). CSC_CASE has no tabs: the six chevrons of the process bar (a Java bean) are the
    navigation. Each chevron shows its stage's section, a stacked canvas over one shared area (variant 1 of
    docs/plans/20); a click never changes the case's status. Notes and history sit in a side panel.
    Layouts are in pixels on a 1400 x 680 canvas (a 1400 x 900 FSAL frame). The BC Gov design-system visual
    attributes are copied from the generated theme object library (bc-gov-design-system skill, oracle-forms
    mode); CSC_COMMON applies the exact colours at run time.

Usage:
    python3 generate_csc_forms.py --theme <theme-dir>/bcds_theme_olb.xml --out <src-dir>

Output:
    csc_search_fmb.xml, csc_case_fmb.xml, csc_menu_mmb.xml in --out. Exit 0 on success.
"""

import argparse
import copy
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Optional

NS = "http://xmlns.oracle.com/Forms"
VERSION = "141020000"
ET.register_namespace("", NS)

W, H = 1400, 680  # canvas size in pixels: what a 1400 x 900 FSAL frame shows below its menu and title bars
ROW = 28          # row height
BAR_Y, BAR_H = 56, 36            # process bar (Java bean) under the header bean
SEC_X, SEC_Y = 24, 236           # section area: where every stacked canvas appears
SEC_W, SEC_H = 920, 352
SIDE_X = 968                     # side panel (notes and history) on the content canvas

# Stage number (process-bar chevron, 1-based), status, label and stacked canvas.
STAGES = [(1, "DRAFT", "Capture", "SC_CAPTURE"), (2, "TRIAGE", "Triage", "SC_TRIAGE"),
          (3, "ASSIGNED", "Assigned", "SC_ASSIGNED"), (4, "IN_PROGRESS", "Resolve", "SC_RESOLVE"),
          (5, "REVIEW", "Review", "SC_REVIEW"), (6, "CLOSED", "Closed", "SC_CLOSED")]


def q(tag: str) -> str:
    return f"{{{NS}}}{tag}"


def el(parent: Optional[ET.Element], tag: str, **attrs) -> ET.Element:
    clean = {k: str(v) for k, v in attrs.items() if v is not None}
    return ET.SubElement(parent, q(tag), clean) if parent is not None else ET.Element(q(tag), clean)


def plsql(text: str) -> str:
    lines = text.strip("\n").splitlines()
    pad = min((len(l) - len(l.lstrip()) for l in lines if l.strip()), default=0)
    return "\n".join(l[pad:] for l in lines)


def trigger(parent: ET.Element, name: str, code: str) -> None:
    el(parent, "Trigger", Name=name, TriggerText=plsql(code))


def prompt_attrs(prompt: Optional[str]) -> Dict[str, str]:
    if not prompt:
        return {}
    return dict(Prompt=prompt, PromptAttachmentEdge="Top", PromptAttachmentOffset="4", PromptAlign="Start",
                PromptVisualAttributeName="BCDS_VA_PROMPT")


def display(block: ET.Element, name: str, x: int, y: int, w: int, h: int = ROW, va: str = "DISPLAY",
            prompt: Optional[str] = None, length: int = 200, canvas: str = "CV", **extra) -> ET.Element:
    attrs = dict(ItemType="Display Item", DataType=extra.pop("DataType", "Char"), MaximumLength=length,
                 CanvasName=canvas, XPosition=x, YPosition=y, Width=w, Height=h, VisualAttributeName=f"BCDS_VA_{va}",
                 Bevel="None")
    attrs.update(prompt_attrs(prompt))
    attrs.update(extra)
    return el(block, "Item", Name=name, **attrs)


def text(block: ET.Element, name: str, x: int, y: int, w: int, prompt: Optional[str], length: int = 40,
         dtype: str = "Char", h: int = ROW, canvas: str = "CV", **extra) -> ET.Element:
    attrs = dict(ItemType="Text Item", DataType=dtype, MaximumLength=length, CanvasName=canvas,
                 XPosition=x, YPosition=y, Width=w, Height=h, VisualAttributeName="BCDS_VA_TEXT")
    if h > ROW:
        attrs.update(MultiLine="true", WrapStyle="Word")
    attrs.update(prompt_attrs(prompt))
    attrs.update(extra)
    return el(block, "Item", Name=name, **attrs)


def poplist(block: ET.Element, name: str, x: int, y: int, w: int, prompt: str, values, canvas: str = "CV",
            **extra) -> ET.Element:
    item = text(block, name, x, y, w, prompt, length=12, canvas=canvas, ItemType="List Item", ListStyle="Poplist",
                **extra)
    for i, (label, value) in enumerate(values, 1):
        el(item, "ListItemElement", Index=i, Name=label, Value=value)
    return item


def hidden(block: ET.Element, name: str, dtype: str = "Number", length: int = 10, **extra) -> ET.Element:
    return el(block, "Item", Name=name, ItemType="Text Item", DataType=dtype, MaximumLength=length,
              Visible="false", **extra)


def button(block: ET.Element, name: str, label: str, x: int, y: int, w: int = 160, role: str = "PRIMARY",
           code: Optional[str] = None, canvas: str = "CV") -> ET.Element:
    item = el(block, "Item", Name=name, ItemType="Push Button", Label=label, CanvasName=canvas,
              XPosition=x, YPosition=y, Width=w, Height=34, VisualAttributeName=f"BCDS_VA_BUTTON_{role}",
              MouseNavigate="true")
    if code:
        trigger(item, "WHEN-BUTTON-PRESSED", code)
    return item


def form_module(name: str, title: str) -> (ET.Element, ET.Element):
    module = el(None, "Module", version=VERSION)
    form = el(module, "FormModule", Name=name, Title=title, ConsoleWindow="WIN", MenuModule="CSC_MENU")
    el(form, "Coordinate", CharacterCellWidth="8", RealUnit="Pixel", DefaultFontScaling="true",
       CharacterCellHeight="16", CoordinateSystem="Real")
    el(form, "AttachedLibrary", Name="BCDS_THEME", LibraryLocation="bcds_theme", LibrarySource="File")
    el(form, "AttachedLibrary", Name="CSC_COMMON", LibraryLocation="csc_common", LibrarySource="File")
    el(form, "ModuleParameter", Name="UI_TRACE", ParameterDataType="Char", ParameterInitializeValue="N",
       Comment="Test mode: Y writes a UI trace (launch_fsal.py --param otherparams=UI_TRACE=Y)")
    return module, form


def finish_form(form: ET.Element, title: str, theme_vas: List[ET.Element], stacked: bool = False) -> None:
    """Content canvas, the section canvases (case form), window, theme and the shared form-level triggers."""
    el(form, "Canvas", Name="CV", CanvasType="Content", WindowName="WIN", Width=W, Height=H,
       ViewportWidth=W, ViewportHeight=H, VisualAttributeName="BCDS_VA_CANVAS", BackColor="gray4")
    if stacked:
        # One stacked canvas per stage, all over the same area; csc_case.show_section shows one at a time.
        for n, _status, _label, cv in STAGES:
            el(form, "Canvas", Name=cv, CanvasType="Stacked", WindowName="WIN", Width=SEC_W, Height=SEC_H,
               ViewportXPosition=SEC_X, ViewportYPosition=SEC_Y, ViewportWidth=SEC_W, ViewportHeight=SEC_H,
               Visible="true" if n == 1 else "false", Bevel="None", VisualAttributeName="BCDS_VA_CANVAS",
               BackColor="gray4")
    el(form, "Window", Name="WIN", Title=title, Width=W, Height=H, PrimaryCanvas="CV", BackColor="gray4")
    for va in theme_vas:
        form.append(va)
    trigger(form, "ON-ERROR", "csc_common.handle_error;")
    trigger(form, "ON-MESSAGE", "csc_common.handle_message;")
    trigger(form, "WHEN-NEW-ITEM-INSTANCE", "csc_common.focus_in;")
    trigger(form, "POST-TEXT-ITEM", "csc_common.focus_out;")
    trigger(form, "WHEN-WINDOW-RESIZED", "csc_common.fit_to_window;")


def header_block(form: ET.Element, title_y: int = 64) -> None:
    """HDR: header bean (csc.components.AppHeader), page title, status line and footer."""
    hdr = el(form, "Block", Name="HDR", DatabaseBlock="false", RecordsDisplayCount="1")
    el(hdr, "Item", Name="APP_HEADER", ItemType="Bean Area", ImplementationClass="csc.components.AppHeader",
       CanvasName="CV", XPosition="0", YPosition="0", Width=str(W), Height="56", KeyboardNavigable="false")
    display(hdr, "TITLE", 24, title_y, 920, 34 if title_y > 64 else 38, va="TITLE")
    display(hdr, "MSG", 24, 598, W - 48, 32, va="CANVAS")
    display(hdr, "FOOTER", 0, H - 40, W, 40, va="FOOTER")


def program_unit(form: ET.Element, name: str, code: str) -> None:
    kind = "Function" if plsql(code).startswith("FUNCTION") else "Procedure"
    el(form, "ProgramUnit", Name=name, ProgramUnitType=kind, ProgramUnitText=plsql(code))


def record_group(form: ET.Element, name: str, query: str, cols) -> None:
    rg = el(form, "RecordGroup", Name=name, RecordGroupType="Query", RecordGroupQuery=query)
    for col, dtype, length in cols:
        el(rg, "RecordGroupColumn", Name=col, ColumnDataType=dtype, MaximumLength=length)


def lov(form: ET.Element, name: str, group: str, title: str, mappings) -> None:
    node = el(form, "LOV", Name=name, RecordGroupName=group, Title=title, XPosition="300", YPosition="200",
              Width="480", Height="280", AutoRefresh="true", VisualAttributeName="BCDS_VA_TEXT")
    for col, item, label, width in mappings:
        el(node, "LOVColumnMapping", Name=col, ReturnItem=item, Title=label, DisplayWidth=str(width))


# ---------------------------------------------------------------- CSC_SEARCH

def search_form(theme_vas: List[ET.Element]) -> ET.Element:
    """Search the office's cases; open one or start a new one."""
    module, form = form_module("CSC_SEARCH", "Civic Service Cases")
    form.set("FirstNavigationBlockName", "CTL")

    ctl = el(form, "Block", Name="CTL", DatabaseBlock="false", RecordsDisplayCount="1")
    poplist(ctl, "F_SCOPE", 24, 130, 220, "Show", [("All cases", "ALL"), ("Waiting for me", "MINE")],
            InitializeValue="ALL")
    poplist(ctl, "F_STATUS", 260, 130, 180, "Status", [("All statuses", "ALL")] + [
        (label if status != "IN_PROGRESS" else "Resolve", status) for _n, status, label, _c in STAGES],
        InitializeValue="ALL")
    text(ctl, "F_TEXT", 456, 130, 260, "Title contains", length=60)
    button(ctl, "BTN_SEARCH", "Search", 732, 127, 120, code="run_search;")
    button(ctl, "BTN_CLEAR", "Clear", 864, 127, 120, role="SECONDARY", code="""
        COPY('ALL', 'CTL.F_SCOPE');
        COPY('ALL', 'CTL.F_STATUS');
        COPY(NULL, 'CTL.F_TEXT');
        run_search;""")
    button(ctl, "BTN_OPEN", "Open", 1072, 127, 140, role="SECONDARY", code="open_case(:RESULTS.CASE_ID);")
    button(ctl, "BTN_NEW", "New case", 1224, 127, 152, code="open_case(NULL, TRUE);")
    display(ctl, "HELP", 24, 556, 1100, 28, va="TEXT_SECONDARY",
            InitializeValue="Select a row and choose Open, or double-click it. "
                            "'Waiting for me' lists the cases where the next step is yours.")

    # The view reads through VPD (CSC-BR-001); 'Waiting for me' asks CSC_API.ACTIONS, the same function
    # the case screen uses, for the step that moves each case on.
    res = el(form, "Block", Name="RESULTS", DatabaseBlock="true", QueryDataSourceType="Table",
             QueryDataSourceName="CSC_OWNER.CSC_CASE_V", DMLDataName="CSC_OWNER.CSC_CASE_V",
             InsertAllowed="false", UpdateAllowed="false", DeleteAllowed="false", RecordsDisplayCount="12",
             RecordVisualAttributeGroupName="BCDS_VA_CURRENT_RECORD", ShowScrollbar="true",
             ScrollbarCanvasName="CV", ScrollbarXPosition="1360", ScrollbarYPosition="206",
             ScrollbarLength=str(12 * ROW), ScrollbarWidth="16",
             WhereClause="(:CTL.F_STATUS = 'ALL' OR status = :CTL.F_STATUS)"
                         " AND (:CTL.F_TEXT IS NULL OR UPPER(title) LIKE '%' || UPPER(:CTL.F_TEXT) || '%')"
                         " AND (:CTL.F_SCOPE = 'ALL' OR REGEXP_LIKE(csc_owner.csc_api.actions(case_id),"
                         " 'SUBMIT_CASE|ASSIGN_CASE|START_WORK|SUBMIT_RESOLUTION|CLOSE_CASE'))",
             OrderByClause="updated_at DESC, case_id DESC")
    cols = [("CASE_ID", "Case", 80, "Number", 10), ("STATUS", "Status", 130, "Char", 12),
            ("PRIORITY", "Priority", 90, "Char", 6), ("TITLE", "Title", 400, "Char", 100),
            ("CATEGORY_LABEL", "Category", 230, "Char", 60), ("ASSIGNEE_NAME", "Assigned to", 190, "Char", 80),
            ("NOTE_COUNT", "Notes", 70, "Number", 4), ("UPDATED_AT", "Last change", 146, "Date", 20)]
    x = 24
    for name, label, width, dtype, length in cols:
        extra = dict(FormatMask="YYYY-MM-DD HH24:MI") if dtype == "Date" else {}
        if dtype == "Number":
            extra["Justification"] = "End"
        text(res, name, x, 206, width, label, length=length, dtype=dtype, DistanceBetweenRecords="0", **extra)
        x += width
    trigger(res, "POST-QUERY", """
        SET_ITEM_INSTANCE_PROPERTY('RESULTS.STATUS', TO_NUMBER(:SYSTEM.TRIGGER_RECORD), VISUAL_ATTRIBUTE,
                                   'BCDS_VA_' || csc_common.status_role(:RESULTS.STATUS));""")
    trigger(res, "WHEN-MOUSE-DOUBLECLICK", "open_case(:RESULTS.CASE_ID);")
    trigger(res, "KEY-ENTER", "open_case(:RESULTS.CASE_ID);")

    header_block(form)

    program_unit(form, "RUN_SEARCH", """
        PROCEDURE run_search IS
        BEGIN
          csc_common.clear_status;
          GO_BLOCK('RESULTS');
          EXECUTE_QUERY;
          IF :RESULTS.CASE_ID IS NOT NULL THEN
            csc_common.show_info(GET_BLOCK_PROPERTY('RESULTS', QUERY_HITS) || ' case(s) found.');
          END IF;
        END;""")
    program_unit(form, "SET_ROLE_UI", """
        PROCEDURE set_role_ui IS
          v_intake BOOLEAN := csc_common.has_role('INTAKE');
        BEGIN
          -- Presentation only: CSC_API refuses anything the role may not do (CSC-BR-002).
          csc_common.enable_button('CTL.BTN_NEW', v_intake);
          csc_common.set_menu_item('CASES_MENU.NEW_CASE', v_intake);
          csc_common.set_menu_item('CASES_MENU.SAVE_WORK', FALSE);
          csc_common.set_menu_item('GOTO_MENU.CAPTURE', FALSE);
          csc_common.set_menu_item('GOTO_MENU.TRIAGE', FALSE);
          csc_common.set_menu_item('GOTO_MENU.ASSIGNED', FALSE);
          csc_common.set_menu_item('GOTO_MENU.RESOLVE', FALSE);
          csc_common.set_menu_item('GOTO_MENU.REVIEW', FALSE);
          csc_common.set_menu_item('GOTO_MENU.CLOSED', FALSE);
        END;""")
    program_unit(form, "OPEN_CASE", """
        PROCEDURE open_case(p_case_id IN NUMBER, p_new IN BOOLEAN DEFAULT FALSE) IS
        BEGIN
          IF p_case_id IS NULL AND NOT p_new THEN
            csc_common.show_warning('Select a case first.');
            RETURN;
          END IF;
          COPY(TO_CHAR(p_case_id), 'GLOBAL.CSC_CASE_ID');
          CALL_FORM('csc_case', HIDE, DO_REPLACE);
          set_role_ui;
          run_search;
        END;""")
    trigger(form, "WHEN-NEW-FORM-INSTANCE", """
        DEFAULT_VALUE(NULL, 'GLOBAL.CSC_CASE_ID');
        DEFAULT_VALUE(NULL, 'GLOBAL.CSC_GOTO');
        COPY(NVL(:PARAMETER.UI_TRACE, 'N'), 'GLOBAL.CSC_UI_TRACE');
        csc_common.start_form('Cases');
        set_role_ui;
        IF csc_common.g_roles IS NOT NULL THEN
          run_search;
        END IF;
        GO_ITEM('CTL.F_SCOPE');""")
    trigger(form, "GO_SECTION", "csc_common.show_info('Open a case to move between its stages.');")
    finish_form(form, "Civic Service Cases", theme_vas)
    return module


# ---------------------------------------------------------------- CSC_CASE

def case_form(theme_vas: List[ET.Element]) -> ET.Element:
    """One case, one stage section at a time; the chevrons navigate, CSC_API changes the status."""
    module, form = form_module("CSC_CASE", "Case")
    form.set("FirstNavigationBlockName", "CTL")

    # The case: read from the view (VPD), never written by Forms; every change is a CSC_API call.
    case = el(form, "Block", Name="CASE", DatabaseBlock="true", QueryDataSourceType="Table",
              QueryDataSourceName="CSC_OWNER.CSC_CASE_V", DMLDataName="CSC_OWNER.CSC_CASE_V",
              RecordsDisplayCount="1", WhereClause="case_id = TO_NUMBER(:GLOBAL.CSC_CASE_ID)",
              DeleteAllowed="false")
    for name, dtype, length in [("CASE_ID", "Number", 10), ("VERSION_NO", "Number", 10), ("STATUS", "Char", 12),
                                ("CREATED_BY", "Char", 128), ("RESOLUTION_SUBMITTED_BY", "Char", 128),
                                ("OFFICE_NAME", "Char", 80), ("ASSIGNEE_NAME", "Char", 80),
                                ("CATEGORY_LABEL", "Char", 60), ("CLOSED_BY", "Char", 128)]:
        hidden(case, name, dtype=dtype, length=length)
    hidden(case, "CLOSED_AT", dtype="Date", length=20)

    # 1 Capture
    cv = "SC_CAPTURE"
    text(case, "TITLE", 0, 24, 600, "Title", length=100, canvas=cv, Hint="A short name for the problem")
    text(case, "LOCATION", 616, 24, 300, "Location", length=100, canvas=cv, Hint="Room, floor or desk")
    text(case, "DESCRIPTION", 0, 88, 916, "Description", length=1000, h=120, canvas=cv,
         Hint="What is wrong, since when, and who is affected")
    # 2 Triage
    cv = "SC_TRIAGE"
    text(case, "CATEGORY_CODE", 0, 24, 220, "Category", length=12, canvas=cv, LovName="LOV_CATEGORY",
         Hint="Choose from the list (List of Values); only active categories (CSC-BR-006)")
    poplist(case, "PRIORITY", 236, 24, 180, "Priority", [("Choose...", ""), ("Low", "LOW"), ("Medium", "MEDIUM"),
                                                          ("High", "HIGH")], canvas=cv)
    text(case, "ASSIGNEE", 432, 24, 260, "Assign to officer", length=128, canvas=cv, LovName="LOV_OFFICER",
         Hint="An active officer in your office (CSC-BR-009)")
    text(case, "PRIORITY_REASON", 0, 88, 916, "Why high priority (required for High, CSC-BR-008)", length=400,
         h=84, canvas=cv)
    trigger(case.find(f"{q('Item')}[@Name='PRIORITY']"), "WHEN-LIST-CHANGED", """
        IF :CASE.PRIORITY = 'HIGH' THEN
          csc_common.show_info('CSC-BR-008: High priority needs an explanation. Say why it needs urgent attention.');
          GO_ITEM('CASE.PRIORITY_REASON');
        END IF;""")
    # 4 Resolve
    cv = "SC_RESOLVE"
    display(case, "RETURN_REASON", 0, 24, 916, 34, va="WARNING", length=400, canvas=cv,
            prompt="Returned by the reviewer")
    text(case, "WORK_SUMMARY", 0, 90, 916, "What you did", length=1000, h=70, canvas=cv)
    poplist(case, "RESOLUTION_CODE", 0, 186, 220, "Resolution", [("Choose...", ""), ("Fixed", "FIXED"),
            ("Workaround", "WORKAROUND"), ("No fault", "NO_FAULT"), ("Referred", "REFERRED")], canvas=cv)
    text(case, "RESOLUTION_TEXT", 236, 186, 680, "Outcome for the person who reported it", length=1000, h=70,
         canvas=cv)
    # 6 Closed
    cv = "SC_CLOSED"
    display(case, "REVIEW_COMMENT", 0, 150, 916, 60, length=400, canvas=cv, prompt="Review comment")
    for item in case.iter(q("Item")):
        if item.get("CanvasName", "").startswith("SC_") and item.get("ItemType") != "Display Item":
            item.set("DatabaseItem", "true")
    trigger(case, "ON-LOCK", "NULL;  -- CSC_API locks the row itself (SELECT ... FOR UPDATE) and checks VERSION_NO")
    for t in ("ON-INSERT", "ON-UPDATE"):
        trigger(case, t, """
            csc_common.show_warning('Use the Save button of the section you are in.');
            RAISE FORM_TRIGGER_FAILURE;""")
    trigger(case, "ON-DELETE", """
        csc_common.show_error('Cases cannot be deleted.');
        RAISE FORM_TRIGGER_FAILURE;""")
    trigger(case, "POST-QUERY", """
        csc_common.set_title('Case ' || :CASE.CASE_ID || ': ' || :CASE.TITLE);""")

    # Side panel: notes and history, append only (CSC-BR-020), on the content canvas next to every section.
    notes = el(form, "Block", Name="NOTES", DatabaseBlock="true", QueryDataSourceType="Table",
               QueryDataSourceName="CSC_OWNER.CSC_NOTE", DMLDataName="CSC_OWNER.CSC_NOTE", InsertAllowed="false",
               UpdateAllowed="false", DeleteAllowed="false", RecordsDisplayCount="4",
               WhereClause="case_id = TO_NUMBER(:GLOBAL.CSC_CASE_ID)", OrderByClause="note_id DESC",
               RecordVisualAttributeGroupName="BCDS_VA_CURRENT_RECORD")
    hidden(notes, "AUTHOR", dtype="Char", length=128)
    display(notes, "N_WHO", SIDE_X, 236, 120, prompt="Notes", length=60, va="TEXT", DatabaseItem="false",
            DistanceBetweenRecords="0")
    text(notes, "NOTE_TEXT", SIDE_X + 120, 236, 288, None, length=1000, DistanceBetweenRecords="0", Bevel="None")
    events = el(form, "Block", Name="EVENTS", DatabaseBlock="true", QueryDataSourceType="Table",
                QueryDataSourceName="CSC_OWNER.CSC_CASE_EVENT", DMLDataName="CSC_OWNER.CSC_CASE_EVENT",
                InsertAllowed="false", UpdateAllowed="false", DeleteAllowed="false", RecordsDisplayCount="5",
                WhereClause="case_id = TO_NUMBER(:GLOBAL.CSC_CASE_ID)", OrderByClause="event_id DESC",
                RecordVisualAttributeGroupName="BCDS_VA_CURRENT_RECORD")
    hidden(events, "EVENT_TYPE", dtype="Char", length=20)
    hidden(events, "ACTOR", dtype="Char", length=128)
    display(events, "E_WHAT", SIDE_X, 436, 190, prompt="History", length=40, va="TEXT", DatabaseItem="false",
            DistanceBetweenRecords="0")
    display(events, "E_WHO", SIDE_X + 190, 436, 110, length=60, va="TEXT", DatabaseItem="false",
            DistanceBetweenRecords="0")
    text(events, "OCCURRED_AT", SIDE_X + 300, 436, 108, None, dtype="Date", length=20,
         FormatMask="MM-DD HH24:MI", DistanceBetweenRecords="0", Bevel="None")

    # Readable labels: 'RESOLUTION_SUBMITTED' -> 'Resolution submitted', 'CSC_OFFICER_A' -> 'Officer A'.
    trigger(notes, "POST-QUERY", "csc_common.short_name(:NOTES.AUTHOR, :NOTES.N_WHO);")
    trigger(events, "POST-QUERY", """
        :EVENTS.E_WHAT := INITCAP(REPLACE(:EVENTS.EVENT_TYPE, '_', ' '));
        csc_common.short_name(:EVENTS.ACTOR, :EVENTS.E_WHO);""")

    # Control block: summary strip, section heading, actions per section, side-panel note entry, the bar.
    ctl = el(form, "Block", Name="CTL", DatabaseBlock="false", RecordsDisplayCount="1")
    display(ctl, "S_STATUS", 24, 156, 150, prompt="Status", length=20)
    display(ctl, "S_PRIORITY", 190, 156, 110, prompt="Priority", length=10)
    display(ctl, "S_ASSIGNEE", 316, 156, 200, prompt="Assigned to", length=80)
    display(ctl, "S_OFFICE", 532, 156, 200, prompt="Office", length=80)
    display(ctl, "NEXT_STEP", 748, 156, 628, prompt="Next step", length=200, va="INFO")
    display(ctl, "SECTION_TITLE", 24, 196, 920, 30, va="PROMPT", length=200)
    display(ctl, "CAPTURE_CHECK", 0, 226, 916, 30, va="TEXT_SECONDARY", length=200, canvas="SC_CAPTURE")
    button(ctl, "BTN_SAVE_CAPTURE", "Save draft", 0, 276, 160, canvas="SC_CAPTURE", code="save_capture;")
    button(ctl, "BTN_SUBMIT", "Submit for triage", 172, 276, 200, canvas="SC_CAPTURE", code="submit_case;")
    button(ctl, "BTN_ASSIGN", "Assign case", 0, 196, 160, canvas="SC_TRIAGE", code="assign_case;")
    display(ctl, "ASSIGNED_INFO", 0, 24, 916, 60, length=400, canvas="SC_ASSIGNED", prompt="Assignment",
            MultiLine="true")
    button(ctl, "BTN_START", "Start work", 0, 110, 160, canvas="SC_ASSIGNED", code="""
        do_action('START_WORK', 'Work started on case ');""")
    text(ctl, "NEW_ASSIGNEE", 0, 196, 260, "Reassign to (coordinator, before work starts: CSC-BR-010)",
         length=128, canvas="SC_ASSIGNED", LovName="LOV_NEW_OFFICER")
    button(ctl, "BTN_REASSIGN", "Reassign", 276, 193, 140, role="SECONDARY", canvas="SC_ASSIGNED", code="""
        do_action('REASSIGN_CASE', 'Case reassigned: ');""")
    button(ctl, "BTN_SAVE_RES", "Save resolution", 0, 290, 180, canvas="SC_RESOLVE", code="""
        do_action('SAVE_RESOLUTION', 'Resolution saved for case ');""")
    button(ctl, "BTN_SUBMIT_RES", "Submit for review", 192, 290, 200, canvas="SC_RESOLVE", code="""
        do_action('SUBMIT_RESOLUTION', 'Sent for review: case ');""")
    display(ctl, "REVIEW_INFO", 0, 24, 916, 110, length=1000, canvas="SC_REVIEW", prompt="Resolution to review",
            MultiLine="true")
    text(ctl, "REVIEW_TEXT", 0, 170, 916, "Comment (closing, CSC-BR-017) or reason (returning, CSC-BR-015)",
         length=400, h=60, canvas="SC_REVIEW")
    button(ctl, "BTN_CLOSE", "Close case", 0, 256, 160, canvas="SC_REVIEW", code="""
        do_action('CLOSE_CASE', 'Closed: case ');""")
    button(ctl, "BTN_RETURN", "Return to officer", 172, 256, 200, role="DANGER", canvas="SC_REVIEW", code="""
        do_action('RETURN_CASE', 'Returned to the officer: case ');""")
    display(ctl, "OUTCOME", 0, 24, 916, 100, length=1000, canvas="SC_CLOSED", prompt="Outcome", MultiLine="true")
    text(ctl, "NEW_NOTE", SIDE_X, 366, 290, None, length=1000, Hint="Add a note (appears in the history)")
    button(ctl, "BTN_NOTE", "Add note", SIDE_X + 298, 363, 110, role="SECONDARY", code="""
        do_action('ADD_NOTE', 'Note added to case ');""")
    button(ctl, "BTN_BACK", "Back to list", 1236, 194, 140, role="SECONDARY", code="""
        IF :SYSTEM.FORM_STATUS = 'CHANGED' AND NVL(:CTL.BACK_WARNED, 'N') = 'N' THEN
          :CTL.BACK_WARNED := 'Y';
          csc_common.show_warning('You have unsaved changes. Choose Back to list again to discard them.');
        ELSE
          EXIT_FORM(NO_VALIDATE);
        END IF;""")
    hidden(ctl, "BACK_WARNED", dtype="Char", length=1)
    hidden(ctl, "ACTIONS", dtype="Char", length=400)
    hidden(ctl, "STAGE_NOW", dtype="Number", length=2)
    hidden(ctl, "SECTION", dtype="Number", length=2)
    # The process bar is the navigation (csc.components.ProcessBar, building-forms-java-components).
    bar = el(ctl, "Item", Name="PROCESS_BAR", ItemType="Bean Area", ImplementationClass="csc.components.ProcessBar",
             CanvasName="CV", XPosition="0", YPosition=str(BAR_Y), Width=str(W), Height=str(BAR_H),
             KeyboardNavigable="false",
             Hint="Click a stage to see its section. Clicking never changes the case; the buttons do.")
    trigger(bar, "WHEN-CUSTOM-ITEM-EVENT", """
        DECLARE
          v_params ParamList := GET_PARAMETER_LIST(:SYSTEM.CUSTOM_ITEM_EVENT_PARAMETERS);
          v_type   NUMBER;
          v_stage  VARCHAR2(10);
        BEGIN
          IF :SYSTEM.CUSTOM_ITEM_EVENT = 'STAGE_CLICKED' THEN
            GET_PARAMETER_ATTR(v_params, 'STAGE', v_type, v_stage);
            show_section(TO_NUMBER(v_stage), 'BAR');
          END IF;
        END;""")

    header_block(form, title_y=96)

    program_unit(form, "LOAD_CASE", """
        PROCEDURE load_case IS
        BEGIN
          -- Clear without asking: every change was already made (or refused) by CSC_API.
          -- A read-only state leaves no CASE item navigable, and GO_BLOCK then fails (FRM-40106) and the
          -- clear and query hit the wrong block. Make one item navigable; refresh sets editability again.
          SET_ITEM_PROPERTY('CASE.TITLE', NAVIGABLE, PROPERTY_TRUE);
          GO_BLOCK('CASE');
          CLEAR_BLOCK(NO_VALIDATE);
          GO_BLOCK('NOTES');
          CLEAR_BLOCK(NO_VALIDATE);
          GO_BLOCK('EVENTS');
          CLEAR_BLOCK(NO_VALIDATE);
          :CTL.BACK_WARNED := 'N';
          IF NAME_IN('GLOBAL.CSC_CASE_ID') IS NULL THEN
            csc_common.set_title('New case');
            :CTL.ACTIONS := CASE WHEN csc_common.has_role('INTAKE') THEN 'SAVE_CAPTURE,SUBMIT_CASE' END;
          ELSE
            GO_BLOCK('CASE');
            EXECUTE_QUERY;
            IF :CASE.CASE_ID IS NULL THEN
              csc_common.show_error('CSC-BR-001: That case does not exist in your office.');
              :CTL.ACTIONS := NULL;
            ELSE
              SELECT csc_owner.csc_api.actions(:CASE.CASE_ID) INTO :CTL.ACTIONS FROM dual;
              GO_BLOCK('NOTES');
              EXECUTE_QUERY;
              GO_BLOCK('EVENTS');
              EXECUTE_QUERY;
            END IF;
          END IF;
          csc_common.trace('CSC|CASE_LOADED|id=' || NVL(TO_CHAR(:CASE.CASE_ID), 'new') || '|status='
                           || NVL(:CASE.STATUS, 'NEW') || '|version=' || :CASE.VERSION_NO || '|actions=' || :CTL.ACTIONS);
          refresh;
        END;""")
    program_unit(form, "CAN", """
        FUNCTION can(p_action IN VARCHAR2) RETURN BOOLEAN IS
        BEGIN
          RETURN INSTR(',' || :CTL.ACTIONS || ',', ',' || p_action || ',') > 0;
        END;""")
    program_unit(form, "REFRESH", """
        PROCEDURE refresh IS
          v_status VARCHAR2(12) := NVL(:CASE.STATUS, 'DRAFT');
          v_stage  NUMBER;
          v_states VARCHAR2(200);
          v_turn   BOOLEAN;
        BEGIN
          -- Presentation only: what may be edited and pressed follows CSC_API.ACTIONS; CSC_API checks again.
          v_stage := CASE v_status WHEN 'DRAFT' THEN 1 WHEN 'TRIAGE' THEN 2 WHEN 'ASSIGNED' THEN 3
                                   WHEN 'IN_PROGRESS' THEN 4 WHEN 'REVIEW' THEN 5 ELSE 6 END;
          :CTL.STAGE_NOW := v_stage;
          FOR i IN 1 .. 6 LOOP
            v_states := v_states || CASE WHEN i > 1 THEN '|' END
              || CASE WHEN i < v_stage THEN 'done' WHEN i > v_stage THEN 'todo'
                      WHEN v_status = 'CLOSED' THEN 'success' ELSE 'current' END;
          END LOOP;
          SET_CUSTOM_PROPERTY('CTL.PROCESS_BAR', 1, 'STAGES', 'Capture|Triage|Assigned|Resolve|Review|Closed');
          SET_CUSTOM_PROPERTY('CTL.PROCESS_BAR', 1, 'STATES', v_states);

          -- Summary strip and the next step: just enough to know where the case is and whose turn it is.
          :CTL.S_STATUS := INITCAP(REPLACE(NVL(:CASE.STATUS, 'NEW'), '_', ' '));
          :CTL.S_PRIORITY := NVL(INITCAP(:CASE.PRIORITY), '-');
          :CTL.S_ASSIGNEE := NVL(:CASE.ASSIGNEE_NAME, 'Nobody yet');
          :CTL.S_OFFICE := NVL(:CASE.OFFICE_NAME, csc_common.g_office);
          bcds_theme.apply_item('CTL.S_STATUS', csc_common.status_role(NVL(:CASE.STATUS, 'DRAFT')));
          v_turn := can('SAVE_CAPTURE') OR can('ASSIGN_CASE') OR can('START_WORK') OR can('SAVE_RESOLUTION')
                    OR can('CLOSE_CASE');
          :CTL.NEXT_STEP := CASE WHEN v_turn THEN 'Your turn: ' END || CASE v_status
            WHEN 'DRAFT' THEN 'the creator completes title, description and location, then submits it for triage.'
            WHEN 'TRIAGE' THEN 'a coordinator sets the category and priority and assigns an officer.'
            WHEN 'ASSIGNED' THEN NVL(:CASE.ASSIGNEE_NAME, 'the officer') || ' starts work (a coordinator can still reassign).'
            WHEN 'IN_PROGRESS' THEN NVL(:CASE.ASSIGNEE_NAME, 'the officer') || ' records the resolution and submits it for review.'
            WHEN 'REVIEW' THEN 'a supervisor other than ' || CASE WHEN :CASE.RESOLUTION_SUBMITTED_BY = :CASE.ASSIGNEE
                                 THEN :CASE.ASSIGNEE_NAME ELSE NVL(:CASE.RESOLUTION_SUBMITTED_BY, 'the officer') END
                               || ' closes the case or returns it.'
            ELSE 'nothing: the case is closed and read only.' END;
          bcds_theme.apply_item('CTL.NEXT_STEP', CASE WHEN v_turn THEN 'SUCCESS' ELSE 'INFO' END);

          -- Editable fields and buttons per section.
          csc_common.set_editable('CASE.TITLE', can('SAVE_CAPTURE'));
          csc_common.set_editable('CASE.LOCATION', can('SAVE_CAPTURE'));
          csc_common.set_editable('CASE.DESCRIPTION', can('SAVE_CAPTURE'));
          csc_common.enable_button('CTL.BTN_SAVE_CAPTURE', can('SAVE_CAPTURE'));
          csc_common.enable_button('CTL.BTN_SUBMIT', can('SUBMIT_CASE'));
          csc_common.set_editable('CASE.CATEGORY_CODE', can('ASSIGN_CASE'));
          csc_common.set_editable('CASE.PRIORITY', can('ASSIGN_CASE'));
          csc_common.set_editable('CASE.PRIORITY_REASON', can('ASSIGN_CASE'));
          csc_common.set_editable('CASE.ASSIGNEE', can('ASSIGN_CASE'));
          csc_common.enable_button('CTL.BTN_ASSIGN', can('ASSIGN_CASE'));
          csc_common.enable_button('CTL.BTN_START', can('START_WORK'));
          csc_common.set_editable('CTL.NEW_ASSIGNEE', can('REASSIGN_CASE'));
          csc_common.enable_button('CTL.BTN_REASSIGN', can('REASSIGN_CASE'), 'BUTTON_SECONDARY');
          csc_common.set_editable('CASE.WORK_SUMMARY', can('SAVE_RESOLUTION'));
          csc_common.set_editable('CASE.RESOLUTION_CODE', can('SAVE_RESOLUTION'));
          csc_common.set_editable('CASE.RESOLUTION_TEXT', can('SAVE_RESOLUTION'));
          csc_common.enable_button('CTL.BTN_SAVE_RES', can('SAVE_RESOLUTION'));
          csc_common.enable_button('CTL.BTN_SUBMIT_RES', can('SUBMIT_RESOLUTION'));
          csc_common.set_editable('CTL.REVIEW_TEXT', can('CLOSE_CASE'));
          csc_common.enable_button('CTL.BTN_CLOSE', can('CLOSE_CASE'));
          csc_common.enable_button('CTL.BTN_RETURN', can('RETURN_CASE'), 'BUTTON_DANGER');
          csc_common.set_editable('CTL.NEW_NOTE', can('ADD_NOTE') AND :CASE.CASE_ID IS NOT NULL);
          csc_common.enable_button('CTL.BTN_NOTE', can('ADD_NOTE') AND :CASE.CASE_ID IS NOT NULL, 'BUTTON_SECONDARY');

          -- Read-only summaries for the later stages.
          :CTL.ASSIGNED_INFO := CASE WHEN :CASE.ASSIGNEE IS NOT NULL THEN
            'Assigned to ' || :CASE.ASSIGNEE_NAME || '. Category: ' || :CASE.CATEGORY_LABEL || '. Priority: '
            || INITCAP(:CASE.PRIORITY) || CASE WHEN :CASE.PRIORITY_REASON IS NOT NULL THEN ' (' || :CASE.PRIORITY_REASON || ')' END
            || '.' END;
          :CTL.REVIEW_INFO := CASE WHEN :CASE.RESOLUTION_CODE IS NOT NULL THEN
            INITCAP(REPLACE(:CASE.RESOLUTION_CODE, '_', ' ')) || ' by ' || NVL(:CASE.ASSIGNEE_NAME, :CASE.ASSIGNEE)
            || '. Work: ' || :CASE.WORK_SUMMARY || ' Outcome: ' || :CASE.RESOLUTION_TEXT END;
          :CTL.OUTCOME := CASE WHEN :CASE.CLOSED_BY IS NOT NULL THEN
            'Closed by ' || :CASE.CLOSED_BY || ' on ' || TO_CHAR(:CASE.CLOSED_AT, 'YYYY-MM-DD HH24:MI') || '. '
            || :CTL.REVIEW_INFO END;
          -- The return reason appears only on a returned case (CSC-BR-016).
          IF :CASE.RETURN_REASON IS NULL THEN
            SET_ITEM_PROPERTY('CASE.RETURN_REASON', VISIBLE, PROPERTY_FALSE);
          ELSE
            SET_ITEM_PROPERTY('CASE.RETURN_REASON', VISIBLE, PROPERTY_TRUE);
          END IF;
          check_capture;
          csc_common.set_menu_item('CASES_MENU.NEW_CASE', FALSE);
          csc_common.set_menu_item('CASES_MENU.SEARCH', FALSE);
          csc_common.set_menu_item('CASES_MENU.SAVE_WORK', can('SAVE_CAPTURE') OR can('SAVE_RESOLUTION'));
          show_section(v_stage, 'DEFAULT');
        END;""")
    program_unit(form, "CHECK_CAPTURE", """
        PROCEDURE check_capture IS
          v_missing VARCHAR2(100);
        BEGIN
          -- The rule shown before it is enforced: CSC-BR-004 (CSC_API.SUBMIT_CASE checks it again).
          v_missing := LTRIM(CASE WHEN :CASE.TITLE IS NULL THEN ', title' END
                          || CASE WHEN :CASE.DESCRIPTION IS NULL THEN ', description' END
                          || CASE WHEN :CASE.LOCATION IS NULL THEN ', location' END, ', ');
          IF NVL(:CASE.STATUS, 'DRAFT') <> 'DRAFT' THEN
            :CTL.CAPTURE_CHECK := 'Submitted: the capture is locked (CSC-BR-005).';
          ELSIF v_missing IS NULL THEN
            :CTL.CAPTURE_CHECK := 'Ready to submit.';
          ELSE
            :CTL.CAPTURE_CHECK := 'Still needed before submitting: ' || v_missing || ' (CSC-BR-004).';
          END IF;
        END;""")
    program_unit(form, "SHOW_SECTION", """
        PROCEDURE show_section(p_stage IN NUMBER, p_source IN VARCHAR2) IS
          TYPE t_names IS TABLE OF VARCHAR2(30) INDEX BY PLS_INTEGER;
          v_cv    t_names;
          v_label t_names;
          v_edit  BOOLEAN;
          v_first VARCHAR2(60);
        BEGIN
          v_cv(1) := 'SC_CAPTURE';  v_label(1) := 'Capture';
          v_cv(2) := 'SC_TRIAGE';   v_label(2) := 'Triage';
          v_cv(3) := 'SC_ASSIGNED'; v_label(3) := 'Assigned';
          v_cv(4) := 'SC_RESOLVE';  v_label(4) := 'Resolve';
          v_cv(5) := 'SC_REVIEW';   v_label(5) := 'Review';
          v_cv(6) := 'SC_CLOSED';   v_label(6) := 'Closed';
          IF p_stage IS NULL OR p_stage NOT BETWEEN 1 AND 6 THEN
            RETURN;
          END IF;
          -- Later stages have nothing to show yet: say so and stay (the click never changes the case).
          IF p_stage > NVL(:CTL.STAGE_NOW, 1) THEN
            csc_common.show_info(v_label(p_stage) || ' comes later: it opens when the case gets there.');
            csc_common.trace('CSC|NAV_REQUEST|section=' || UPPER(v_label(p_stage)) || '|allowed=N|source=' || p_source);
            RETURN;
          END IF;
          -- A stacked canvas cannot be hidden while it holds the cursor: park it on the content canvas first.
          GO_ITEM('CTL.BTN_BACK');
          FOR i IN 1 .. 6 LOOP
            IF i <> p_stage THEN
              HIDE_VIEW(v_cv(i));
            END IF;
          END LOOP;
          SHOW_VIEW(v_cv(p_stage));
          :CTL.SECTION := p_stage;
          SET_CUSTOM_PROPERTY('CTL.PROCESS_BAR', 1, 'SELECTED', TO_CHAR(p_stage));
          v_edit := CASE p_stage WHEN 1 THEN can('SAVE_CAPTURE') WHEN 2 THEN can('ASSIGN_CASE')
                                 WHEN 3 THEN can('START_WORK') OR can('REASSIGN_CASE')
                                 WHEN 4 THEN can('SAVE_RESOLUTION') WHEN 5 THEN can('CLOSE_CASE') ELSE FALSE END;
          :CTL.SECTION_TITLE := v_label(p_stage) || CASE
            WHEN v_edit THEN ': your step'
            WHEN p_stage < :CTL.STAGE_NOW THEN ': done (read only)'
            ELSE ': read only' END;
          bcds_theme.apply_item('CTL.SECTION_TITLE', 'PROMPT');
          csc_common.trace('CSC|SECTION_SHOWN|section=' || UPPER(v_label(p_stage)) || '|mode='
                           || CASE WHEN v_edit THEN 'EDIT' ELSE 'READ' END || '|source=' || p_source);
          v_first := CASE WHEN v_edit THEN CASE p_stage WHEN 1 THEN 'CASE.TITLE' WHEN 2 THEN 'CASE.CATEGORY_CODE'
                                                   WHEN 3 THEN 'CTL.BTN_START' WHEN 4 THEN 'CASE.WORK_SUMMARY'
                                                   WHEN 5 THEN 'CTL.REVIEW_TEXT' END END;
          IF p_stage = 3 AND NOT can('START_WORK') AND can('REASSIGN_CASE') THEN
            v_first := 'CTL.NEW_ASSIGNEE';
          END IF;
          IF v_first IS NOT NULL THEN
            GO_ITEM(v_first);
          END IF;
        END;""")
    program_unit(form, "SAVE_CAPTURE", """
        PROCEDURE save_capture IS
          v_id NUMBER;
        BEGIN
          csc_common.clear_status;
          BEGIN
            IF :CASE.CASE_ID IS NULL THEN
              v_id := csc_owner.csc_api.create_case(:CASE.TITLE, :CASE.DESCRIPTION, :CASE.LOCATION);
            ELSE
              v_id := :CASE.CASE_ID;
              csc_owner.csc_api.save_capture(v_id, :CASE.VERSION_NO, :CASE.TITLE, :CASE.DESCRIPTION, :CASE.LOCATION);
            END IF;
          EXCEPTION
            WHEN OTHERS THEN
              csc_common.show_api_error(SQLERRM);
              RAISE FORM_TRIGGER_FAILURE;
          END;
          csc_common.commit_db;
          csc_common.trace('CSC|ACTION_COMMITTED|action=SAVE_CAPTURE|id=' || v_id);
          COPY(TO_CHAR(v_id), 'GLOBAL.CSC_CASE_ID');
          load_case;
          csc_common.show_success('Draft saved as case ' || v_id || '.');
        END;""")
    program_unit(form, "SUBMIT_CASE", """
        PROCEDURE submit_case IS
        BEGIN
          IF :SYSTEM.FORM_STATUS = 'CHANGED' OR :CASE.CASE_ID IS NULL THEN
            save_capture;
          END IF;
          do_action('SUBMIT_CASE', 'Submitted for triage: case ');
        END;""")
    program_unit(form, "ASSIGN_CASE", """
        PROCEDURE assign_case IS
        BEGIN
          do_action('ASSIGN_CASE', 'Assigned: case ');
        END;""")
    program_unit(form, "DO_ACTION", """
        PROCEDURE do_action(p_action IN VARCHAR2, p_done IN VARCHAR2) IS
          v_id  NUMBER := :CASE.CASE_ID;
          v_ver NUMBER := :CASE.VERSION_NO;
          v_from VARCHAR2(12) := :CASE.STATUS;
        BEGIN
          -- One CSC_API call per button. The database checks the rules; a refusal shows its rule ID.
          csc_common.clear_status;
          BEGIN
            IF p_action = 'SUBMIT_CASE' THEN
              csc_owner.csc_api.submit_case(v_id, v_ver);
            ELSIF p_action = 'ASSIGN_CASE' THEN
              csc_owner.csc_api.assign_case(v_id, v_ver, :CASE.CATEGORY_CODE, :CASE.PRIORITY, :CASE.PRIORITY_REASON,
                                            :CASE.ASSIGNEE);
            ELSIF p_action = 'REASSIGN_CASE' THEN
              csc_owner.csc_api.reassign_case(v_id, v_ver, :CTL.NEW_ASSIGNEE);
            ELSIF p_action = 'START_WORK' THEN
              csc_owner.csc_api.start_work(v_id, v_ver);
            ELSIF p_action = 'SAVE_RESOLUTION' THEN
              csc_owner.csc_api.save_resolution(v_id, v_ver, :CASE.WORK_SUMMARY, :CASE.RESOLUTION_CODE,
                                                :CASE.RESOLUTION_TEXT);
            ELSIF p_action = 'SUBMIT_RESOLUTION' THEN
              IF :SYSTEM.FORM_STATUS = 'CHANGED' THEN
                csc_owner.csc_api.save_resolution(v_id, v_ver, :CASE.WORK_SUMMARY, :CASE.RESOLUTION_CODE,
                                                  :CASE.RESOLUTION_TEXT);
                v_ver := v_ver + 1;
              END IF;
              csc_owner.csc_api.submit_resolution(v_id, v_ver);
            ELSIF p_action = 'CLOSE_CASE' THEN
              csc_owner.csc_api.close_case(v_id, v_ver, :CTL.REVIEW_TEXT);
            ELSIF p_action = 'RETURN_CASE' THEN
              csc_owner.csc_api.return_case(v_id, v_ver, :CTL.REVIEW_TEXT);
            ELSIF p_action = 'ADD_NOTE' THEN
              csc_owner.csc_api.add_note(v_id, :CTL.NEW_NOTE);
            END IF;
          EXCEPTION
            WHEN OTHERS THEN
              -- Not ROLLBACK: in a trigger Forms turns it into CLEAR_FORM, which wiped the case on screen
              -- (the next button then failed with CSC-BR-001 for an empty case number).
              FORMS_DDL('ROLLBACK');
              csc_common.show_api_error(SQLERRM);
              RAISE FORM_TRIGGER_FAILURE;
          END;
          csc_common.commit_db;
          csc_common.trace('CSC|ACTION_COMMITTED|action=' || p_action || '|from=' || v_from || '|id=' || v_id);
          :CTL.NEW_NOTE := NULL;
          :CTL.NEW_ASSIGNEE := NULL;
          :CTL.REVIEW_TEXT := NULL;
          load_case;
          csc_common.show_success(p_done || v_id || '.');
        END;""")
    # Direct launch on one case (screenshots, tests): launch_fsal.py csc_case.fmx --param "otherparams=CASE_ID=1004 UI_TRACE=Y"
    el(form, "ModuleParameter", Name="CASE_ID", ParameterDataType="Char", ParameterInitializeValue="",
       Comment="Open this case when the form is launched directly")
    trigger(form, "WHEN-NEW-FORM-INSTANCE", """
        DEFAULT_VALUE(NULL, 'GLOBAL.CSC_CASE_ID');
        DEFAULT_VALUE(NULL, 'GLOBAL.CSC_GOTO');
        DEFAULT_VALUE(NVL(:PARAMETER.UI_TRACE, 'N'), 'GLOBAL.CSC_UI_TRACE');
        IF :PARAMETER.CASE_ID IS NOT NULL THEN
          COPY(:PARAMETER.CASE_ID, 'GLOBAL.CSC_CASE_ID');
        END IF;
        csc_common.start_form('Case');
        csc_common.theme_block('CASE');
        load_case;""")
    # Menu and keyboard alternative to the bean: Go to > <stage> sets GLOBAL.CSC_GOTO and runs this trigger.
    trigger(form, "GO_SECTION", "show_section(TO_NUMBER(NAME_IN('GLOBAL.CSC_GOTO')), 'MENU');")
    trigger(form, "KEY-COMMIT", """
        IF can('SAVE_CAPTURE') THEN
          save_capture;
        ELSIF can('SAVE_RESOLUTION') THEN
          do_action('SAVE_RESOLUTION', 'Resolution saved for case ');
        ELSE
          csc_common.show_info('Nothing to save here: use the buttons of your step.');
        END IF;""")
    for f in ("TITLE", "DESCRIPTION", "LOCATION"):
        trigger(case.find(f"{q('Item')}[@Name='{f}']"), "WHEN-VALIDATE-ITEM", "check_capture;")

    record_group(form, "RG_CATEGORY", "SELECT category_code, label FROM csc_owner.csc_active_category_v ORDER BY label",
                 [("CATEGORY_CODE", "Character", "12"), ("LABEL", "Character", "60")])
    record_group(form, "RG_OFFICER", "SELECT db_username, display_name FROM csc_owner.csc_officer_v ORDER BY display_name",
                 [("DB_USERNAME", "Character", "128"), ("DISPLAY_NAME", "Character", "80")])
    lov(form, "LOV_CATEGORY", "RG_CATEGORY", "Choose a category",
        [("CATEGORY_CODE", "CASE.CATEGORY_CODE", "Code", 110), ("LABEL", None, "Category", 300)])
    lov(form, "LOV_OFFICER", "RG_OFFICER", "Assign to an officer",
        [("DB_USERNAME", "CASE.ASSIGNEE", "Account", 160), ("DISPLAY_NAME", None, "Officer", 240)])
    lov(form, "LOV_NEW_OFFICER", "RG_OFFICER", "Reassign to an officer",
        [("DB_USERNAME", "CTL.NEW_ASSIGNEE", "Account", 160), ("DISPLAY_NAME", None, "Officer", 240)])

    finish_form(form, "Case", theme_vas, stacked=True)
    return module


# ---------------------------------------------------------------- CSC_MENU

def menu_module() -> ET.Element:
    """Cases, Go to (keyboard alternative to the chevrons) and Help."""
    module = el(None, "Module", version=VERSION)
    mm = el(module, "MenuModule", Name="CSC_MENU", MainMenu="MAIN_MENU")

    def item(menu: ET.Element, name: str, label: str, code: Optional[str] = None, sub: Optional[str] = None):
        if sub:
            el(menu, "MenuItem", Name=name, Label=label, MenuItemType="Plain", CommandType="Menu", SubMenuName=sub)
        elif code is None:
            el(menu, "MenuItem", Name=name, MenuItemType="Separator")
        else:
            el(menu, "MenuItem", Name=name, Label=label, MenuItemType="Plain", CommandType="PL/SQL",
               MenuItemCode=plsql(code))

    main = el(mm, "Menu", Name="MAIN_MENU")
    item(main, "CASES", "&Cases", sub="CASES_MENU")
    item(main, "GOTO", "&Go to", sub="GOTO_MENU")
    item(main, "HELP", "&Help", sub="HELP_MENU")

    cases = el(mm, "Menu", Name="CASES_MENU")
    item(cases, "NEW_CASE", "&New case", """
        BEGIN
          GO_ITEM('CTL.BTN_NEW');
          EXECUTE_TRIGGER('WHEN-BUTTON-PRESSED');
        END;""")
    item(cases, "SEARCH", "&Search cases", """
        BEGIN
          GO_ITEM('CTL.BTN_SEARCH');
          EXECUTE_TRIGGER('WHEN-BUTTON-PRESSED');
        END;""")
    item(cases, "SEP1", "")
    item(cases, "SAVE_WORK", "Sa&ve", "BEGIN\n  DO_KEY('COMMIT_FORM');\nEND;")
    item(cases, "SEP2", "")
    item(cases, "EXIT_APP", "E&xit", "BEGIN\n  DO_KEY('EXIT_FORM');\nEND;")

    goto = el(mm, "Menu", Name="GOTO_MENU")
    for n, _status, label, _cv in STAGES:
        item(goto, label.upper(), f"&{n} {label}", f"""
            BEGIN
              COPY('{n}', 'GLOBAL.CSC_GOTO');
              EXECUTE_TRIGGER('GO_SECTION');
            END;""")

    hlp = el(mm, "Menu", Name="HELP_MENU")
    item(hlp, "KEYS", "&Keyboard", "BEGIN\n  SHOW_KEYS;\nEND;")
    item(hlp, "ABOUT", "&About", """
        BEGIN
          COPY('Civic Service Cases: an Oracle Forms 14c example where the stage bar replaces tabs.', 'HDR.MSG');
        END;""")
    return module


def fix_separators(module: ET.Element) -> None:
    for mi in module.iter(q("MenuItem")):
        if mi.get("Name", "").startswith("SEP"):
            for key in ("Label", "CommandType", "MenuItemCode"):
                mi.attrib.pop(key, None)
            mi.set("MenuItemType", "Separator")


def drop_none_return_items(module: ET.Element) -> None:
    """LOV display-only columns carry no ReturnItem."""
    for m in module.iter(q("LOVColumnMapping")):
        if m.get("ReturnItem") in (None, "None"):
            m.attrib.pop("ReturnItem", None)


def write(module: ET.Element, path: Path) -> None:
    ET.indent(module, space="  ")
    path.write_text('<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(module, encoding="unicode") + "\n",
                    encoding="utf-8")
    print(f"OK    {path}")


def theme_visual_attributes(theme: Path) -> List[ET.Element]:
    root = ET.parse(theme).getroot()
    vas = list(root.iter(q("VisualAttribute")))
    if not vas:
        raise SystemExit(f"FAIL  no VisualAttribute in {theme}")
    return vas


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Generate the CSC Forms XML.")
    ap.add_argument("--theme", required=True, help="bcds_theme_olb.xml from generate_oracle_forms_theme.py")
    ap.add_argument("--out", required=True, help="Folder for the XML (outside the repository)")
    args = ap.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    vas = theme_visual_attributes(Path(args.theme))
    write(search_form([copy.deepcopy(v) for v in vas]), out / "csc_search_fmb.xml")
    case = case_form([copy.deepcopy(v) for v in vas])
    drop_none_return_items(case)
    write(case, out / "csc_case_fmb.xml")
    menu = menu_module()
    fix_separators(menu)
    write(menu, out / "csc_menu_mmb.xml")
    return 0


if __name__ == "__main__":
    sys.exit(main())
