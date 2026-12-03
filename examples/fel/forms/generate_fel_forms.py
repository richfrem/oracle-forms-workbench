#!/usr/bin/env python3
"""
generate_fel_forms.py (CLI)
===========================

Purpose:
    Write the Forms XML for the FEL example app: FEL_SEARCH and FEL_REQUEST (forms) and FEL_MENU (menu).
    Layouts are in pixels on a 1400 x 680 canvas (a 1400 x 900 FSAL frame). The BC Gov design-system visual attributes are copied
    from the generated theme object library XML (bc-gov-design-system skill, oracle-forms mode) into each
    form, so items can name them; FEL_COMMON then applies the exact colours at run time.

Usage:
    python3 generate_fel_forms.py --theme <theme-dir>/bcds_theme_olb.xml --out <src-dir>

Output:
    fel_search_fmb.xml, fel_request_fmb.xml, fel_menu_mmb.xml in --out. Exit 0 on success.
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
BAR_H = 36        # process bar (Java bean) height on the request form


def q(tag: str) -> str:
    """Qualified tag name."""
    return f"{{{NS}}}{tag}"


def el(parent: Optional[ET.Element], tag: str, **attrs) -> ET.Element:
    """Create an element with string attributes (None values are skipped)."""
    clean = {k: str(v) for k, v in attrs.items() if v is not None}
    return ET.SubElement(parent, q(tag), clean) if parent is not None else ET.Element(q(tag), clean)


def plsql(text: str) -> str:
    """Strip the common indentation of a triple-quoted PL/SQL block."""
    lines = text.strip("\n").splitlines()
    pad = min((len(l) - len(l.lstrip()) for l in lines if l.strip()), default=0)
    return "\n".join(l[pad:] for l in lines)


def trigger(parent: ET.Element, name: str, code: str) -> None:
    """Add a trigger."""
    el(parent, "Trigger", Name=name, TriggerText=plsql(code))


# ---------------------------------------------------------------- items

def display(block: ET.Element, name: str, x: int, y: int, w: int, h: int = ROW, va: str = "DISPLAY",
            prompt: Optional[str] = None, length: int = 200, **extra) -> ET.Element:
    """A display item, optionally with a prompt on top."""
    attrs = dict(ItemType="Display Item", DataType=extra.pop("DataType", "Char"), MaximumLength=length,
                 CanvasName="CV", XPosition=x, YPosition=y, Width=w, Height=h,
                 VisualAttributeName=f"BCDS_VA_{va}")
    attrs.update(prompt_attrs(prompt))
    attrs.update(extra)
    return el(block, "Item", Name=name, **attrs)


def text(block: ET.Element, name: str, x: int, y: int, w: int, prompt: Optional[str], length: int = 40,
         dtype: str = "Char", h: int = ROW, **extra) -> ET.Element:
    """An enterable text item with its prompt on top."""
    attrs = dict(ItemType="Text Item", DataType=dtype, MaximumLength=length, CanvasName="CV",
                 XPosition=x, YPosition=y, Width=w, Height=h, VisualAttributeName="BCDS_VA_TEXT")
    if dtype == "Date":
        attrs.update(FormatMask="YYYY-MM-DD", MaximumLength=10)
    attrs.update(prompt_attrs(prompt))
    attrs.update(extra)
    return el(block, "Item", Name=name, **attrs)


def hidden(block: ET.Element, name: str, dtype: str = "Number", length: int = 10, **extra) -> ET.Element:
    """An item with no canvas (holds a value only)."""
    return el(block, "Item", Name=name, ItemType="Text Item", DataType=dtype, MaximumLength=length,
              Visible="false", **extra)


def button(block: ET.Element, name: str, label: str, x: int, y: int, w: int = 140, role: str = "PRIMARY",
           code: Optional[str] = None) -> ET.Element:
    """A push button in a design-system role (PRIMARY, SECONDARY, DANGER)."""
    item = el(block, "Item", Name=name, ItemType="Push Button", Label=label, CanvasName="CV",
              XPosition=x, YPosition=y, Width=w, Height=34, VisualAttributeName=f"BCDS_VA_BUTTON_{role}",
              MouseNavigate="true")
    if code:
        trigger(item, "WHEN-BUTTON-PRESSED", code)
    return item


def prompt_attrs(prompt: Optional[str]) -> Dict[str, str]:
    """Prompt above the item, in the design-system label style."""
    if not prompt:
        return {}
    return dict(Prompt=prompt, PromptAttachmentEdge="Top", PromptAttachmentOffset="4", PromptAlign="Start",
                PromptVisualAttributeName="BCDS_VA_PROMPT")


# ---------------------------------------------------------------- module scaffolding

def form_module(name: str, title: str, theme_vas: List[ET.Element]) -> (ET.Element, ET.Element):
    """Module + FormModule with coordinates, libraries, window, canvas and theme visual attributes."""
    module = el(None, "Module", version=VERSION)
    form = el(module, "FormModule", Name=name, Title=title, ConsoleWindow="WIN", MenuModule="FEL_MENU")
    el(form, "Coordinate", CharacterCellWidth="8", RealUnit="Pixel", DefaultFontScaling="true",
       CharacterCellHeight="16", CoordinateSystem="Real")
    el(form, "AttachedLibrary", Name="BCDS_THEME", LibraryLocation="bcds_theme", LibrarySource="File")
    el(form, "AttachedLibrary", Name="FEL_COMMON", LibraryLocation="fel_common", LibrarySource="File")
    return module, form


def finish_form(form: ET.Element, title: str, theme_vas: List[ET.Element]) -> None:
    """Canvas, window, theme visual attributes and the shared form-level triggers."""
    el(form, "Canvas", Name="CV", CanvasType="Content", WindowName="WIN", Width=W, Height=H,
       ViewportWidth=W, ViewportHeight=H, VisualAttributeName="BCDS_VA_CANVAS", BackColor="gray4")
    el(form, "Window", Name="WIN", Title=title, Width=W, Height=H, PrimaryCanvas="CV", BackColor="gray4")
    for va in theme_vas:
        form.append(va)
    trigger(form, "ON-ERROR", "fel_common.handle_error;")
    trigger(form, "ON-MESSAGE", "fel_common.handle_message;")
    trigger(form, "WHEN-NEW-ITEM-INSTANCE", "fel_common.focus_in;")
    trigger(form, "POST-TEXT-ITEM", "fel_common.focus_out;")
    trigger(form, "WHEN-WINDOW-RESIZED", "fel_common.fit_to_window;")


def header_block(form: ET.Element, title_width: int = 900) -> None:
    """HDR: application header (Java bean, BC Design System style), page title, status line and footer."""
    hdr = el(form, "Block", Name="HDR", DatabaseBlock="false", RecordsDisplayCount="1")
    flat = dict(Bevel="None")
    # Java bean fel.components.AppHeader (examples/fel/components/app_header): white band, title, who and
    # where, gold border. fel_common.start_form sets its text; fit_to_window stretches it.
    el(hdr, "Item", Name="APP_HEADER", ItemType="Bean Area", ImplementationClass="fel.components.AppHeader",
       CanvasName="CV", XPosition="0", YPosition="0", Width=str(W), Height="56", KeyboardNavigable="false")
    display(hdr, "TITLE", 24, 64, title_width, 38, va="TITLE", **flat)
    display(hdr, "MSG", 24, 598, W - 48, 32, va="CANVAS", **flat)
    display(hdr, "FOOTER", 0, H - 40, W, 40, va="FOOTER", **flat)


def program_unit(form: ET.Element, name: str, code: str) -> None:
    """A form-level procedure."""
    el(form, "ProgramUnit", Name=name, ProgramUnitType="Procedure", ProgramUnitText=plsql(code))


# ---------------------------------------------------------------- FEL_SEARCH

def search_form(theme_vas: List[ET.Element]) -> ET.Element:
    """Search and list requests; open one or start a new one."""
    module, form = form_module("FEL_SEARCH", "Field equipment loans", theme_vas)
    form.set("FirstNavigationBlockName", "CTL")

    ctl = el(form, "Block", Name="CTL", DatabaseBlock="false", RecordsDisplayCount="1")
    status = text(ctl, "F_STATUS", 24, 130, 200, "Status", length=12, ItemType="List Item", ListStyle="Poplist",
                  InitializeValue="ALL")
    for i, (label, value) in enumerate([("All statuses", "ALL"), ("Draft", "DRAFT"), ("Submitted", "SUBMITTED"),
                                        ("Approved", "APPROVED"), ("Rejected", "REJECTED")], 1):
        el(status, "ListItemElement", Index=i, Name=label, Value=value)
    text(ctl, "F_FROM", 240, 130, 170, "Starts on or after", dtype="Date", Hint="Date as YYYY-MM-DD")
    text(ctl, "F_TO", 426, 130, 170, "Starts on or before", dtype="Date", Hint="Date as YYYY-MM-DD")
    button(ctl, "BTN_SEARCH", "Search", 612, 127, 120, code="run_search;")
    button(ctl, "BTN_CLEAR", "Clear", 744, 127, 120, role="SECONDARY", code="""
        COPY('ALL', 'CTL.F_STATUS');
        COPY(NULL, 'CTL.F_FROM');
        COPY(NULL, 'CTL.F_TO');
        run_search;""")
    button(ctl, "BTN_OPEN", "Open", 1080, 127, 140, role="SECONDARY", code="open_request(:RESULTS.REQUEST_ID);")
    button(ctl, "BTN_NEW", "New request", 1232, 127, 144, code="open_request(NULL, TRUE);")
    display(ctl, "HELP", 24, 556, 1100, 28, va="TEXT_SECONDARY", Bevel="None",
            InitializeValue="Select a row and choose Open, or double-click it. Supervisors see their office's submitted requests here.")

    # Results: a query-only block on the summary view; VPD limits rows to the user's office.
    res = el(form, "Block", Name="RESULTS", DatabaseBlock="true", QueryDataSourceType="Table",
             QueryDataSourceName="FEL_OWNER.FEL_REQUEST_SUMMARY_V", DMLDataName="FEL_OWNER.FEL_REQUEST_SUMMARY_V",
             InsertAllowed="false", UpdateAllowed="false", DeleteAllowed="false", RecordsDisplayCount="12",
             RecordVisualAttributeGroupName="BCDS_VA_CURRENT_RECORD", ShowScrollbar="true",
             ScrollbarCanvasName="CV", ScrollbarXPosition="1360", ScrollbarYPosition="206",
             ScrollbarLength=str(12 * ROW), ScrollbarWidth="16",
             WhereClause="(:CTL.F_STATUS = 'ALL' OR status = :CTL.F_STATUS)"
                         " AND (:CTL.F_FROM IS NULL OR start_date >= :CTL.F_FROM)"
                         " AND (:CTL.F_TO IS NULL OR start_date <= :CTL.F_TO)",
             OrderByClause="start_date DESC, request_id DESC")
    cols = [("REQUEST_ID", "Request", 90, "Number", 10), ("OFFICE_NAME", "Office", 170, "Char", 80),
            ("STATUS", "Status", 120, "Char", 12), ("START_DATE", "Start", 120, "Date", 10),
            ("END_DATE", "End", 120, "Date", 10), ("LOAN_DAYS", "Days", 60, "Number", 4),
            ("LINE_COUNT", "Lines", 60, "Number", 4), ("TOTAL_UNITS", "Units", 60, "Number", 6),
            ("CREATED_BY", "Requested by", 150, "Char", 128), ("PURPOSE", "Purpose", 386, "Char", 200)]
    x = 24
    for name, label, width, dtype, length in cols:
        extra = dict(FormatMask="YYYY-MM-DD") if dtype == "Date" else {}
        if dtype == "Number":
            extra["Justification"] = "End"
        text(res, name, x, 206, width, label, length=length, dtype=dtype, ItemType="Text Item",
             VisualAttributeName="BCDS_VA_TEXT", DistanceBetweenRecords="0", **extra)
        x += width
    trigger(res, "POST-QUERY", """
        -- Status as a coloured tag: an item-instance visual attribute per row (palette colours).
        SET_ITEM_INSTANCE_PROPERTY('RESULTS.STATUS', TO_NUMBER(:SYSTEM.TRIGGER_RECORD), VISUAL_ATTRIBUTE,
                                   'BCDS_VA_' || fel_common.status_role(:RESULTS.STATUS));""")
    trigger(res, "WHEN-MOUSE-DOUBLECLICK", "open_request(:RESULTS.REQUEST_ID);")
    trigger(res, "KEY-ENTER", "open_request(:RESULTS.REQUEST_ID);")

    header_block(form)

    program_unit(form, "RUN_SEARCH", """
        PROCEDURE run_search IS
        BEGIN
          fel_common.clear_status;
          GO_BLOCK('RESULTS');
          EXECUTE_QUERY;
          IF :RESULTS.REQUEST_ID IS NOT NULL THEN
            fel_common.show_info(GET_BLOCK_PROPERTY('RESULTS', QUERY_HITS) || ' request(s) found.');
          END IF;
        END;""")
    program_unit(form, "SET_ROLE_UI", """
        PROCEDURE set_role_ui IS
          v_clerk BOOLEAN := fel_common.g_level = 'CLERK';
          v_sup   BOOLEAN := fel_common.g_level = 'SUPERVISOR';
        BEGIN
          -- Presentation only: FEL_API refuses anything the role may not do.
          fel_common.enable_button('CTL.BTN_NEW', v_clerk);
          fel_common.set_menu_item('REQUESTS_MENU.NEW_REQUEST', v_clerk);
          fel_common.set_menu_item('REVIEW_MENU.TO_DECIDE', v_sup);
          fel_common.set_menu_item('REQUESTS_MENU.SAVE_WORK', FALSE);
        END;""")
    program_unit(form, "OPEN_REQUEST", """
        PROCEDURE open_request(p_request_id IN NUMBER, p_new IN BOOLEAN DEFAULT FALSE) IS
        BEGIN
          IF p_request_id IS NULL AND NOT p_new THEN
            fel_common.show_warning('Select a request first.');
            RETURN;
          END IF;
          COPY(TO_CHAR(p_request_id), 'GLOBAL.FEL_REQUEST_ID');
          CALL_FORM('fel_request', HIDE, DO_REPLACE);
          -- Back from the request form: refresh the list, menu state and colours.
          set_role_ui;
          run_search;
        END;""")
    el(form, "ModuleParameter", Name="UI_TRACE", ParameterDataType="Char", ParameterInitializeValue="N",
       Comment="Test mode: Y writes a UI trace (launch_fsal.py --param UI_TRACE=Y)")
    trigger(form, "WHEN-NEW-FORM-INSTANCE", """
        DEFAULT_VALUE(NULL, 'GLOBAL.FEL_REQUEST_ID');
        COPY(NVL(:PARAMETER.UI_TRACE, 'N'), 'GLOBAL.FEL_UI_TRACE');
        fel_common.start_form('Loan requests');
        set_role_ui;
        IF fel_common.g_level IS NOT NULL THEN
          run_search;
        END IF;
        GO_ITEM('CTL.F_STATUS');""")
    finish_form(form, "Field equipment loans", theme_vas)
    return module


# ---------------------------------------------------------------- FEL_REQUEST

def request_form(theme_vas: List[ET.Element]) -> ET.Element:
    """One request: header, lines, and the save/submit/decide actions."""
    module, form = form_module("FEL_REQUEST", "Loan request", theme_vas)
    form.set("FirstNavigationBlockName", "REQ")

    # Header row. Forms reads it directly (VPD filters it) but writes only through FEL_API.
    req = el(form, "Block", Name="REQ", DatabaseBlock="true", QueryDataSourceType="Table",
             QueryDataSourceName="FEL_OWNER.FEL_REQUEST", DMLDataName="FEL_OWNER.FEL_REQUEST",
             RecordsDisplayCount="1", WhereClause="request_id = TO_NUMBER(:GLOBAL.FEL_REQUEST_ID)",
             DeleteAllowed="false")
    display(req, "REQUEST_ID", 24, 130, 120, prompt="Request", DataType="Number", length=10)
    display(req, "STATUS", 160, 130, 160, prompt="Status", length=12)
    display(req, "CREATED_BY", 336, 130, 220, prompt="Requested by", length=128)
    display(req, "DECIDED_BY", 760, 130, 220, prompt="Decided by", length=128)
    hidden(req, "VERSION_NO")
    hidden(req, "OFFICE_ID")
    text(req, "PURPOSE", 24, 192, 720, "Purpose", length=200, Required="true",
         Hint="Why the equipment is needed (up to 200 characters)")
    text(req, "START_DATE", 24, 254, 170, "Start date", dtype="Date", Required="true",
         Hint="Date as YYYY-MM-DD; loans last at most 14 days")
    text(req, "END_DATE", 210, 254, 170, "End date", dtype="Date", Required="true",
         Hint="Date as YYYY-MM-DD; loans last at most 14 days")
    display(req, "LOAN_DAYS", 396, 254, 100, prompt="Days", DataType="Number", length=4, DatabaseItem="false")
    text(req, "DECISION_NOTE", 760, 192, 496, "Decision note", length=400, h=92, MultiLine="true",
         InsertAllowed="false", UpdateAllowed="false", KeyboardNavigable="false",
         VisualAttributeName="BCDS_VA_DISPLAY")
    days = """
        IF :REQ.START_DATE IS NOT NULL AND :REQ.END_DATE IS NOT NULL AND :REQ.END_DATE >= :REQ.START_DATE THEN
          :REQ.LOAN_DAYS := :REQ.END_DATE - :REQ.START_DATE + 1;
        ELSE
          :REQ.LOAN_DAYS := NULL;
        END IF;"""
    trigger(req.find(f"{q('Item')}[@Name='END_DATE']"), "WHEN-VALIDATE-ITEM", days)
    trigger(req.find(f"{q('Item')}[@Name='START_DATE']"), "WHEN-VALIDATE-ITEM", days)
    trigger(req, "POST-QUERY", days + """
        fel_common.set_title('Loan request ' || :REQ.REQUEST_ID);""")
    trigger(req, "ON-LOCK", "NULL;  -- FEL_API locks the row itself (SELECT ... FOR UPDATE) and checks VERSION_NO")
    trigger(req, "ON-INSERT", """
        BEGIN
          :REQ.REQUEST_ID := fel_owner.fel_api.create_request(:REQ.PURPOSE, :REQ.START_DATE, :REQ.END_DATE);
        EXCEPTION
          WHEN OTHERS THEN
            fel_common.show_api_error(SQLERRM);
            RAISE FORM_TRIGGER_FAILURE;
        END;""")
    trigger(req, "ON-UPDATE", """
        BEGIN
          fel_owner.fel_api.save_draft(:REQ.REQUEST_ID, :REQ.VERSION_NO, :REQ.PURPOSE, :REQ.START_DATE, :REQ.END_DATE);
        EXCEPTION
          WHEN OTHERS THEN
            fel_common.show_api_error(SQLERRM);
            RAISE FORM_TRIGGER_FAILURE;
        END;""")
    trigger(req, "ON-DELETE", """
        fel_common.show_error('Requests cannot be deleted.');
        RAISE FORM_TRIGGER_FAILURE;""")

    # Lines: queried by hand after the header (no Relation), written through FEL_API.
    lines = el(form, "Block", Name="LINES", DatabaseBlock="true", QueryDataSourceType="Table",
               QueryDataSourceName="FEL_OWNER.FEL_REQUEST_LINE", DMLDataName="FEL_OWNER.FEL_REQUEST_LINE",
               RecordsDisplayCount="5", WhereClause="request_id = :REQ.REQUEST_ID",
               OrderByClause="request_line_id", RecordVisualAttributeGroupName="BCDS_VA_CURRENT_RECORD",
               ShowScrollbar="true", ScrollbarCanvasName="CV", ScrollbarXPosition="744",
               ScrollbarYPosition="320", ScrollbarLength=str(5 * ROW), ScrollbarWidth="16")
    hidden(lines, "REQUEST_LINE_ID")
    hidden(lines, "REQUEST_ID")
    eq = text(lines, "EQUIPMENT_ID", 24, 320, 130, "Equipment no.", length=10, dtype="Number", Required="true",
              LovName="LOV_EQUIPMENT", UpdateAllowed="false", Justification="End",
              Hint="Choose equipment from the list (press List of Values or the Choose equipment button)")
    display(lines, "EQUIPMENT_NAME", 154, 320, 320, prompt="Equipment", length=80, DatabaseItem="false",
            VisualAttributeName="BCDS_VA_TEXT")
    display(lines, "MAX_QTY", 474, 320, 130, prompt="Most allowed", DataType="Number", length=3,
            DatabaseItem="false", VisualAttributeName="BCDS_VA_TEXT", Justification="End")
    text(lines, "QUANTITY", 604, 320, 140, "Quantity", length=3, dtype="Number", Required="true",
         Justification="End")
    lookup = """
        BEGIN
          SELECT equipment_name, max_request_qty INTO :LINES.EQUIPMENT_NAME, :LINES.MAX_QTY
            FROM fel_owner.fel_active_equipment_v WHERE equipment_id = :LINES.EQUIPMENT_ID;
        EXCEPTION
          WHEN NO_DATA_FOUND THEN
            :LINES.EQUIPMENT_NAME := '(no longer available)';
            :LINES.MAX_QTY := NULL;
        END;"""
    trigger(eq, "WHEN-VALIDATE-ITEM", lookup + """
        IF :LINES.MAX_QTY IS NULL THEN
          fel_common.show_error('Choose active equipment from the list.');
          RAISE FORM_TRIGGER_FAILURE;
        END IF;""")
    trigger(lines, "POST-QUERY", lookup)
    trigger(lines, "ON-LOCK", "NULL;")
    put = """
        BEGIN
          fel_owner.fel_api.put_line(:REQ.REQUEST_ID, :LINES.EQUIPMENT_ID, :LINES.QUANTITY);
        EXCEPTION
          WHEN OTHERS THEN
            fel_common.show_api_error(SQLERRM);
            RAISE FORM_TRIGGER_FAILURE;
        END;"""
    trigger(lines, "ON-INSERT", put)
    trigger(lines, "ON-UPDATE", put)
    trigger(lines, "ON-DELETE", """
        BEGIN
          fel_owner.fel_api.remove_line(:REQ.REQUEST_ID, :LINES.EQUIPMENT_ID);
        EXCEPTION
          WHEN OTHERS THEN
            fel_common.show_api_error(SQLERRM);
            RAISE FORM_TRIGGER_FAILURE;
        END;""")

    # Actions.
    ctl = el(form, "Block", Name="CTL", DatabaseBlock="false", RecordsDisplayCount="1")
    button(ctl, "BTN_LOV", "Choose equipment", 776, 317, 180, role="SECONDARY", code="""
        GO_ITEM('LINES.EQUIPMENT_ID');
        IF :SYSTEM.RECORD_STATUS NOT IN ('NEW', 'INSERT') THEN
          CREATE_RECORD;
        END IF;
        LIST_VALUES;""")
    button(ctl, "BTN_REMOVE", "Remove line", 776, 361, 180, role="SECONDARY", code="""
        GO_BLOCK('LINES');
        DELETE_RECORD;
        fel_common.show_info('Line removed. Choose Save draft to keep the change.');""")
    text(ctl, "NOTE", 24, 514, 720, "Decision note (required when rejecting)", length=400,
         Hint="Reason for the decision")
    button(ctl, "BTN_SAVE", "Save draft", 24, 554, 150, code="save_request;")
    button(ctl, "BTN_SUBMIT", "Submit for approval", 186, 554, 200, code="submit_request;")
    button(ctl, "BTN_APPROVE", "Approve", 776, 554, 140, code="decide('APPROVED');")
    button(ctl, "BTN_REJECT", "Reject", 928, 554, 140, role="DANGER", code="decide('REJECTED');")
    button(ctl, "BTN_BACK", "Back to list", 1236, 554, 140, role="SECONDARY", code="EXIT_FORM;")
    # Process bar: a Java bean (examples/fel/components/process_bar, building-forms-java-components skill).
    # Display only: FEL_API enforces every transition. Needs the formsweb.cfg section that lists its jar.
    bar = el(ctl, "Item", Name="PROCESS_BAR", ItemType="Bean Area", ImplementationClass="fel.components.ProcessBar",
             CanvasName="CV", XPosition="0", YPosition="56", Width=str(W), Height=str(BAR_H),
             KeyboardNavigable="false", Hint="Where this request is: Draft, Submitted, then the decision")
    trigger(bar, "WHEN-CUSTOM-ITEM-EVENT", """
        DECLARE
          v_params ParamList := GET_PARAMETER_LIST(:SYSTEM.CUSTOM_ITEM_EVENT_PARAMETERS);
          v_type   NUMBER;
          v_stage  VARCHAR2(10);
        BEGIN
          IF :SYSTEM.CUSTOM_ITEM_EVENT = 'STAGE_CLICKED' THEN
            GET_PARAMETER_ATTR(v_params, 'STAGE', v_type, v_stage);
            IF v_stage = '1' THEN
              fel_common.show_info('Draft: the clerk adds the purpose, dates and equipment, saves, then submits.');
            ELSIF v_stage = '2' THEN
              fel_common.show_info('Submitted: a supervisor of the office approves or rejects it (not their own).');
            ELSE
              fel_common.show_info('Decision: approved, or rejected with a reason. The request is then read only.');
            END IF;
          END IF;
        END;""")

    header_block(form)

    program_unit(form, "LOAD_REQUEST", """
        PROCEDURE load_request IS
        BEGIN
          IF NAME_IN('GLOBAL.FEL_REQUEST_ID') IS NULL THEN
            fel_common.set_title('New loan request');
            GO_BLOCK('LINES');
            CLEAR_BLOCK(NO_VALIDATE);
            GO_BLOCK('REQ');
            CLEAR_BLOCK(NO_VALIDATE);
          ELSE
            GO_BLOCK('REQ');
            EXECUTE_QUERY;
            IF :REQ.REQUEST_ID IS NULL THEN
              fel_common.show_error('That request does not exist or you cannot see it.');
            ELSE
              GO_BLOCK('LINES');
              EXECUTE_QUERY;
              GO_BLOCK('REQ');
            END IF;
          END IF;
          :CTL.NOTE := NULL;
          set_mode;
        END;""")
    program_unit(form, "SET_MODE", """
        PROCEDURE set_mode IS
          v_level  VARCHAR2(12) := fel_common.g_level;
          v_status VARCHAR2(12) := NVL(:REQ.STATUS, 'NEW');
          v_draft  BOOLEAN := v_level = 'CLERK' AND v_status IN ('NEW', 'DRAFT')
                              AND NVL(:REQ.CREATED_BY, USER) = USER;
          v_decide BOOLEAN := v_level = 'SUPERVISOR' AND v_status = 'SUBMITTED';
          v_prop   NUMBER;
        BEGIN
          -- Presentation only: FEL_API enforces every rule (owner, status, version, four eyes).
          GO_ITEM('CTL.BTN_BACK');
          IF v_draft THEN v_prop := PROPERTY_TRUE; ELSE v_prop := PROPERTY_FALSE; END IF;
          SET_BLOCK_PROPERTY('REQ', UPDATE_ALLOWED, v_prop);
          SET_BLOCK_PROPERTY('REQ', INSERT_ALLOWED, v_prop);
          SET_BLOCK_PROPERTY('LINES', UPDATE_ALLOWED, v_prop);
          SET_BLOCK_PROPERTY('LINES', INSERT_ALLOWED, v_prop);
          SET_BLOCK_PROPERTY('LINES', DELETE_ALLOWED, v_prop);
          fel_common.enable_button('CTL.BTN_LOV', v_draft, 'BUTTON_SECONDARY');
          fel_common.enable_button('CTL.BTN_REMOVE', v_draft AND v_status = 'DRAFT', 'BUTTON_SECONDARY');
          fel_common.enable_button('CTL.BTN_SAVE', v_draft);
          fel_common.enable_button('CTL.BTN_SUBMIT', v_draft);
          fel_common.enable_button('CTL.BTN_APPROVE', v_decide);
          fel_common.enable_button('CTL.BTN_REJECT', v_decide, 'BUTTON_DANGER');
          IF v_decide THEN
            SET_ITEM_PROPERTY('CTL.NOTE', ENABLED, PROPERTY_TRUE);
            SET_ITEM_PROPERTY('CTL.NOTE', NAVIGABLE, PROPERTY_TRUE);
            bcds_theme.apply_item('CTL.NOTE', 'TEXT');
          ELSE
            SET_ITEM_PROPERTY('CTL.NOTE', ENABLED, PROPERTY_FALSE);
            bcds_theme.apply_item('CTL.NOTE', 'DISABLED');
          END IF;
          fel_common.set_menu_item('REQUESTS_MENU.NEW_REQUEST', FALSE);
          fel_common.set_menu_item('REQUESTS_MENU.SEARCH', FALSE);
          fel_common.set_menu_item('REVIEW_MENU.TO_DECIDE', FALSE);
          fel_common.set_menu_item('REQUESTS_MENU.SAVE_WORK', v_draft);
          IF :REQ.STATUS IS NOT NULL THEN
            bcds_theme.apply_item('REQ.STATUS', fel_common.status_role(:REQ.STATUS));
          END IF;
          show_stages;
          IF v_draft THEN
            GO_ITEM('REQ.PURPOSE');
          ELSIF v_decide THEN
            GO_ITEM('CTL.NOTE');
          END IF;
        END;""")
    program_unit(form, "SHOW_STAGES", """
        PROCEDURE show_stages IS
          v_status VARCHAR2(12) := NVL(:REQ.STATUS, 'NEW');
          v_stages VARCHAR2(100) := 'Draft|Submitted|Decision';
          v_states VARCHAR2(100);
        BEGIN
          IF v_status IN ('NEW', 'DRAFT') THEN
            v_states := 'current|todo|todo';
          ELSIF v_status = 'SUBMITTED' THEN
            v_states := 'done|current|todo';
          ELSIF v_status = 'APPROVED' THEN
            v_stages := 'Draft|Submitted|Approved';
            v_states := 'done|done|success';
          ELSE
            v_stages := 'Draft|Submitted|Rejected';
            v_states := 'done|done|danger';
          END IF;
          SET_CUSTOM_PROPERTY('CTL.PROCESS_BAR', 1, 'STAGES', v_stages);
          SET_CUSTOM_PROPERTY('CTL.PROCESS_BAR', 1, 'STATES', v_states);
          fel_common.trace('STAGES ' || v_stages || ' = ' || v_states);
        END;""")
    program_unit(form, "SAVE_REQUEST", """
        PROCEDURE save_request IS
        BEGIN
          fel_common.clear_status;
          COMMIT_FORM;
          IF NOT FORM_SUCCESS OR :SYSTEM.FORM_STATUS <> 'QUERY' THEN
            RAISE FORM_TRIGGER_FAILURE;
          END IF;
          COPY(TO_CHAR(:REQ.REQUEST_ID), 'GLOBAL.FEL_REQUEST_ID');
          load_request;  -- re-read: FEL_API changed VERSION_NO
          fel_common.show_success('Draft saved.');
        END;""")
    program_unit(form, "SUBMIT_REQUEST", """
        PROCEDURE submit_request IS
        BEGIN
          IF :SYSTEM.FORM_STATUS = 'CHANGED' OR :REQ.REQUEST_ID IS NULL THEN
            save_request;
          END IF;
          fel_common.clear_status;
          BEGIN
            fel_owner.fel_api.submit_request(:REQ.REQUEST_ID, :REQ.VERSION_NO);
          EXCEPTION
            WHEN OTHERS THEN
              fel_common.show_api_error(SQLERRM);
              RAISE FORM_TRIGGER_FAILURE;
          END;
          fel_common.commit_db;
          load_request;
          fel_common.show_success('Request ' || :REQ.REQUEST_ID || ' was submitted for approval.');
        END;""")
    program_unit(form, "DECIDE", """
        PROCEDURE decide(p_decision IN VARCHAR2) IS
        BEGIN
          fel_common.clear_status;
          BEGIN
            fel_owner.fel_api.decide_request(:REQ.REQUEST_ID, :REQ.VERSION_NO, p_decision, :CTL.NOTE);
          EXCEPTION
            WHEN OTHERS THEN
              fel_common.show_api_error(SQLERRM);
              RAISE FORM_TRIGGER_FAILURE;
          END;
          fel_common.commit_db;
          load_request;
          fel_common.show_success('Request ' || :REQ.REQUEST_ID || ' was ' || LOWER(p_decision) || '.');
        END;""")
    trigger(form, "WHEN-NEW-FORM-INSTANCE", """
        DEFAULT_VALUE(NULL, 'GLOBAL.FEL_REQUEST_ID');
        DEFAULT_VALUE('N', 'GLOBAL.FEL_UI_TRACE');
        fel_common.start_form('Loan request');
        fel_common.theme_block('REQ');
        load_request;""")
    trigger(form, "KEY-COMMIT", "save_request;")

    # Equipment list of values (active equipment only).
    rg = el(form, "RecordGroup", Name="RG_EQUIPMENT", RecordGroupType="Query",
            RecordGroupQuery="SELECT equipment_id, equipment_name, max_request_qty "
                             "FROM fel_owner.fel_active_equipment_v ORDER BY equipment_name")
    el(rg, "RecordGroupColumn", Name="EQUIPMENT_ID", ColumnDataType="Number")
    el(rg, "RecordGroupColumn", Name="EQUIPMENT_NAME", ColumnDataType="Character", MaximumLength="80")
    el(rg, "RecordGroupColumn", Name="MAX_REQUEST_QTY", ColumnDataType="Number")
    lov = el(form, "LOV", Name="LOV_EQUIPMENT", RecordGroupName="RG_EQUIPMENT", Title="Choose equipment",
             XPosition="200", YPosition="200", Width="520", Height="300", AutoRefresh="true",
             VisualAttributeName="BCDS_VA_TEXT")
    el(lov, "LOVColumnMapping", Name="EQUIPMENT_ID", ReturnItem="LINES.EQUIPMENT_ID", Title="No.", DisplayWidth="60")
    el(lov, "LOVColumnMapping", Name="EQUIPMENT_NAME", ReturnItem="LINES.EQUIPMENT_NAME", Title="Equipment",
       DisplayWidth="320")
    el(lov, "LOVColumnMapping", Name="MAX_REQUEST_QTY", ReturnItem="LINES.MAX_QTY", Title="Most allowed",
       DisplayWidth="100")

    make_room_for_process_bar(form)
    finish_form(form, "Loan request", theme_vas)
    return module


def make_room_for_process_bar(form: ET.Element) -> None:
    """The process bar is a full-width strip under the header band (like a Dynamics 365 business process
    bar). Move the page down by its height; the lines show 5 rows instead of 6, so only the rows below the
    lines move by the difference and the buttons still fit above the status line."""
    below_lines = BAR_H - ROW
    for item in form.iter(q("Item")):
        y = item.get("YPosition")
        if y is None or item.get("Name") in ("PROCESS_BAR", "APP_HEADER", "MSG", "FOOTER"):
            continue
        y = int(y)
        item.set("YPosition", str(y + (BAR_H if y < 500 else below_lines)))
    for block in form.iter(q("Block")):
        if block.get("ScrollbarYPosition"):
            block.set("ScrollbarYPosition", str(int(block.get("ScrollbarYPosition")) + BAR_H))


# ---------------------------------------------------------------- FEL_MENU

def menu_module() -> ET.Element:
    """Requests, Review and Help menus. Items are enabled per role by the forms (presentation only)."""
    module = el(None, "Module", version=VERSION)
    mm = el(module, "MenuModule", Name="FEL_MENU", MainMenu="MAIN_MENU")

    def item(menu: ET.Element, name: str, label: str, code: Optional[str] = None, sub: Optional[str] = None):
        if sub:
            el(menu, "MenuItem", Name=name, Label=label, MenuItemType="Plain", CommandType="Menu", SubMenuName=sub)
        elif code is None:
            el(menu, "MenuItem", Name=name, MenuItemType="Separator")
        else:
            el(menu, "MenuItem", Name=name, Label=label, MenuItemType="Plain", CommandType="PL/SQL",
               MenuItemCode=plsql(code))

    main = el(mm, "Menu", Name="MAIN_MENU")
    item(main, "REQUESTS", "&Requests", sub="REQUESTS_MENU")
    item(main, "REVIEW", "Re&view", sub="REVIEW_MENU")
    item(main, "HELP", "&Help", sub="HELP_MENU")

    # Menu code runs in the current form: it reaches form objects by name (GO_ITEM, COPY, EXECUTE_TRIGGER).
    req = el(mm, "Menu", Name="REQUESTS_MENU")
    item(req, "NEW_REQUEST", "&New request", """
        BEGIN
          GO_ITEM('CTL.BTN_NEW');
          EXECUTE_TRIGGER('WHEN-BUTTON-PRESSED');
        END;""")
    item(req, "SEARCH", "&Search requests", """
        BEGIN
          GO_ITEM('CTL.BTN_SEARCH');
          EXECUTE_TRIGGER('WHEN-BUTTON-PRESSED');
        END;""")
    item(req, "SEP1", "")
    item(req, "SAVE_WORK", "Sa&ve", "BEGIN\n  DO_KEY('COMMIT_FORM');\nEND;")
    item(req, "SEP2", "")
    item(req, "EXIT_APP", "E&xit", "BEGIN\n  DO_KEY('EXIT_FORM');\nEND;")

    rev = el(mm, "Menu", Name="REVIEW_MENU")
    item(rev, "TO_DECIDE", "Requests to &decide", """
        BEGIN
          COPY('SUBMITTED', 'CTL.F_STATUS');
          GO_ITEM('CTL.BTN_SEARCH');
          EXECUTE_TRIGGER('WHEN-BUTTON-PRESSED');
        END;""")

    hlp = el(mm, "Menu", Name="HELP_MENU")
    item(hlp, "KEYS", "&Keyboard", "BEGIN\n  SHOW_KEYS;\nEND;")
    item(hlp, "ABOUT", "&About", """
        BEGIN
          COPY('Field equipment loans: an Oracle Forms 14c example in the B.C. Government design system.', 'HDR.MSG');
        END;""")
    return module


def fix_separators(module: ET.Element) -> None:
    """Separators carry no label or code."""
    for mi in module.iter(q("MenuItem")):
        if mi.get("Name", "").startswith("SEP"):
            for key in ("Label", "CommandType", "MenuItemCode"):
                mi.attrib.pop(key, None)
            mi.set("MenuItemType", "Separator")


def write(module: ET.Element, path: Path) -> None:
    """Pretty-print with an XML declaration."""
    ET.indent(module, space="  ")
    path.write_text('<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(module, encoding="unicode") + "\n",
                    encoding="utf-8")
    print(f"OK    {path}")


def theme_visual_attributes(theme: Path) -> List[ET.Element]:
    """Copy the VisualAttribute elements of the generated theme object library."""
    root = ET.parse(theme).getroot()
    vas = list(root.iter(q("VisualAttribute")))
    if not vas:
        raise SystemExit(f"FAIL  no VisualAttribute in {theme}")
    return vas


def main(argv: Optional[List[str]] = None) -> int:
    """Write the three modules."""
    ap = argparse.ArgumentParser(description="Generate the FEL Forms XML.")
    ap.add_argument("--theme", required=True, help="bcds_theme_olb.xml from generate_oracle_forms_theme.py")
    ap.add_argument("--out", required=True, help="Folder for the XML (outside the repository)")
    args = ap.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    vas = theme_visual_attributes(Path(args.theme))
    write(search_form([copy.deepcopy(v) for v in vas]), out / "fel_search_fmb.xml")
    write(request_form([copy.deepcopy(v) for v in vas]), out / "fel_request_fmb.xml")
    menu = menu_module()
    fix_separators(menu)
    write(menu, out / "fel_menu_mmb.xml")
    return 0


if __name__ == "__main__":
    sys.exit(main())
