#!/usr/bin/env python3
"""
generate_wave5_forms.py (CLI)
=============================

Purpose:
    Generate the JusticeFlow Wave 5 Forms XML suite (1 menu module + 7 workspace forms):
      - jf_menu_mmb.xml          (JF_MENU)
      - jf_home_fmb.xml          (JF_HOME          - Role Dashboard)
      - jf_queue_fmb.xml         (JF_QUEUE         - Work Queue)
      - jf_case_fmb.xml          (JF_CASE          - Hero Case Workspace w/ 3 stacked canvases)
      - jf_police_report_fmb.xml (JF_POLICE_REPORT - Police Investigation & RCC Drafts)
      - jf_intake_fmb.xml        (JF_INTAKE        - Crown Intake & Triage)
      - jf_assessment_fmb.xml    (JF_ASSESSMENT    - Crown Assessment & Allegations)
      - jf_review_fmb.xml        (JF_REVIEW        - Crown Supervisor Review & Release)

Invariants:
    - ZERO database blocks (DatabaseBlock="false" on every block; 100% JF_API.* calls).
    - Pure ASCII only (no em-dash, middle dot, or non-ASCII glyphs for WE8ISO8859P1).
    - NO bare COMMIT; or ROLLBACK; (always FORMS_DDL('COMMIT') / FORMS_DDL('ROLLBACK')).
    - Uses native-first controls plus deployed PJCs: JfAppHeader, JfSideNav, JfProcessBar,
      JfMetricCards, and JfActivityTimeline.

Usage:
    python3 generate_wave5_forms.py --theme <theme-dir>/bcds_theme_olb.xml --out <src-dir>
"""

import argparse
import copy
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Optional, Tuple

NS = "http://xmlns.oracle.com/Forms"
VERSION = "141020000"
ET.register_namespace("", NS)

# Design tokens (owner mockup - pure ASCII)
WIN_W, WIN_H = 1400, 680
MAIN_X, MAIN_W = 224, 1152
ROW_H = 26

# Design tokens for Forms XML (0-100 percent rRgGbB or named colors - pure ASCII).
# Runtime PL/SQL in jf_common.pld applies exact 0-255 colors via SET_ITEM_PROPERTY.
C_BG = "r96g97b98"          # #F4F7FA
C_WHITE = "white"           # #FFFFFF
C_BORDER = "r86g89b92"      # #DCE3EA
C_NAVY = "r9g15b21"         # #172736
C_MUTED = "r39g45b55"       # #64748B
C_TEAL = "r23g43b42"        # #3B6E6C
C_PILL_BG = "r99g91b87"     # #FCE8DF
C_PILL_FG = "r49g23b13"     # #7C3A21



def q(tag: str) -> str:
    return f"{{{NS}}}{tag}"


import os as _os
FONT_SCALE = float(_os.environ.get("JF_FONT_SCALE", "1.0"))  # trial knob: Forms renders points larger than Java beans on this desktop


def el(parent: Optional[ET.Element], tag: str, **attrs) -> ET.Element:
    clean = {k: str(v) for k, v in attrs.items() if v is not None}
    if FONT_SCALE != 1.0 and "FontSize" in clean:
        try:
            clean["FontSize"] = str(int(round(int(clean["FontSize"]) * FONT_SCALE / 50.0)) * 50)
        except ValueError:
            pass
    return ET.SubElement(parent, q(tag), clean) if parent is not None else ET.Element(q(tag), clean)


def plsql(text: str) -> str:
    lines = text.strip("\n").splitlines()
    pad = min((len(line) - len(line.lstrip()) for line in lines if line.strip()), default=0)
    return "\n".join(line[pad:] for line in lines)


def trigger(parent: ET.Element, name: str, code: str) -> None:
    el(parent, "Trigger", Name=name, TriggerText=plsql(code))


def program_unit(form: ET.Element, name: str, code: str) -> None:
    body = plsql(code)
    kind = "Function" if body.upper().startswith("FUNCTION") else "Procedure"
    el(form, "ProgramUnit", Name=name, ProgramUnitType=kind, ProgramUnitText=body)


def card_rect(canvas: ET.Element, name: str, x: int, y: int, w: int, h: int,
              fill: str = C_WHITE, border: str = C_BORDER, radius: int = 6) -> ET.Element:
    return el(
        canvas,
        "Graphics",
        Name=name,
        GraphicsType="Rectangle",
        XPosition=x,
        YPosition=y,
        Width=w,
        Height=h,
        FillPattern="solid",
        ForegroundColor=fill,
        BackColor=fill,
        EdgePattern="solid",
        EdgeForegroundColor=border,
        EdgeBackColor=border,
        InternalLineWidth=1,
        CornerRadiusX=radius,
        CornerRadiusY=radius,
    )


def static_text(canvas: ET.Element, name: str, text: str, x: int, y: int,
                size: int = 1200, weight: str = "Bold", color: str = C_NAVY,
                font: str = "BC Sans") -> ET.Element:
    return el(
        canvas,
        "Graphics",
        Name=name,
        GraphicsType="Text",
        GraphicsText=text,
        XPosition=x,
        YPosition=y,
        GraphicsFontName=font,
        GraphicsFontSize=size,
        GraphicsFontWeight=weight,
        GraphicsFontColor=color,
        EdgePattern="none",
        FillPattern="none",
    )


def prompt_attrs(prompt: Optional[str]) -> Dict[str, str]:
    if not prompt:
        return {}
    return dict(
        Prompt=prompt,
        PromptAttachmentEdge="Top",
        PromptAttachmentOffset="3",
        PromptAlign="Start",
        PromptVisualAttributeName="BCDS_VA_PROMPT",
    )


def display_item(
    block: ET.Element,
    name: str,
    x: int,
    y: int,
    w: int,
    h: int = ROW_H,
    canvas: str = "CV",
    va: str = "DISPLAY",
    prompt: Optional[str] = None,
    length: int = 200,
    dtype: str = "Char",
    **extra,
) -> ET.Element:
    attrs = dict(
        ItemType="Display Item",
        DataType=dtype,
        MaximumLength=length,
        CanvasName=canvas,
        XPosition=x,
        YPosition=y,
        Width=w,
        Height=h,
        VisualAttributeName=f"BCDS_VA_{va}",
        Bevel="None",
    )
    attrs.update(prompt_attrs(prompt))
    attrs.update(extra)
    return el(block, "Item", Name=name, **attrs)


def text_item(
    block: ET.Element,
    name: str,
    x: int,
    y: int,
    w: int,
    prompt: str,
    length: int = 100,
    dtype: str = "Char",
    h: int = ROW_H,
    canvas: str = "CV",
    **extra,
) -> ET.Element:
    attrs = dict(
        ItemType="Text Item",
        DataType=dtype,
        MaximumLength=length,
        CanvasName=canvas,
        XPosition=x,
        YPosition=y,
        Width=w,
        Height=h,
        VisualAttributeName="BCDS_VA_TEXT",
    )
    attrs.update(prompt_attrs(prompt))
    attrs.update(extra)
    return el(block, "Item", Name=name, **attrs)


def push_button(
    block: ET.Element,
    name: str,
    label: str,
    x: int,
    y: int,
    w: int = 150,
    h: int = 32,
    canvas: str = "CV",
    role: str = "PRIMARY",
    code: Optional[str] = None,
    **extra,
) -> ET.Element:
    attrs = dict(
        ItemType="Push Button",
        Label=label,
        CanvasName=canvas,
        XPosition=x,
        YPosition=y,
        Width=w,
        Height=h,
        VisualAttributeName=f"BCDS_VA_BUTTON_{role}",
        MouseNavigate="true",
    )
    attrs.update(extra)
    item = el(block, "Item", Name=name, **attrs)
    if code:
        trigger(item, "WHEN-BUTTON-PRESSED", code)
    return item


def bean_item(
    block: ET.Element,
    name: str,
    impl_class: str,
    x: int,
    y: int,
    w: int,
    h: int,
    canvas: str = "CV",
    code: Optional[str] = None,
) -> ET.Element:
    item = el(
        block,
        "Item",
        Name=name,
        ItemType="Bean Area",
        ImplementationClass=impl_class,
        CanvasName=canvas,
        XPosition=x,
        YPosition=y,
        Width=w,
        Height=h,
        KeyboardNavigable="true" if impl_class.endswith(".JfSideNav") else "false",  # nav rail is keyboard-operable (Up/Down/Home/End/Enter/Space); Workspaces menu is the native fallback
    )
    if code:
        trigger(item, "WHEN-CUSTOM-ITEM-EVENT", code)
    return item


def theme_visual_attributes(theme: Path) -> List[ET.Element]:
    root = ET.parse(theme).getroot()
    vas = list(root.iter(q("VisualAttribute")))
    if not vas:
        raise SystemExit(f"FAIL  no VisualAttribute in {theme}")
    if FONT_SCALE != 1.0:  # the theme's attributes carry most list, label and button sizes
        for va in vas:
            if "FontSize" in va.attrib:
                va.set("FontSize", str(int(round(int(va.get("FontSize")) * FONT_SCALE / 50.0)) * 50))
    return vas


def make_shell(
    form_name: str,
    window_title: str,
    breadcrumb: str,
    screen_heading: str,
    subtitle: str,
    nav_index: int,
    extra_params: Optional[List[Tuple[str, str]]] = None,
) -> Tuple[ET.Element, ET.Element, ET.Element]:
    """Build standard JusticeFlow FormModule shell: HDR + NAV + breadcrumb/heading/pill + status strip."""
    module = el(None, "Module", version=VERSION)
    form = el(
        module,
        "FormModule",
        Name=form_name,
        Title=window_title,
        ConsoleWindow="WIN",
        MenuModule="jf_menu",
    )
    el(
        form,
        "Coordinate",
        CharacterCellWidth="8",
        RealUnit="Pixel",
        DefaultFontScaling="true",
        CharacterCellHeight="16",
        CoordinateSystem="Real",
    )
    el(form, "AttachedLibrary", Name="JF_COMMON", LibraryLocation="jf_common", LibrarySource="File")
    el(
        form,
        "ModuleParameter",
        Name="UI_TRACE",
        ParameterDataType="Char",
        ParameterInitializeValue="N",
        Comment="Set UI_TRACE=Y via otherparams to log trace events",
    )
    for pname, pdefault in (extra_params or []):
        el(form, "ModuleParameter", Name=pname, ParameterDataType="Char", ParameterInitializeValue=pdefault)

    ctl = el(form, "Block", Name="CTL", DatabaseBlock="false", RecordsDisplayCount="1")
    bean_item(ctl, "HDR", "jf.components.JfAppHeader", 0, 0, WIN_W, 48)
    bean_item(
        ctl,
        "NAV",
        "jf.components.JfSideNav",
        0,
        48,
        200,
        632,
        code="""
        DECLARE
          v_params ParamList := GET_PARAMETER_LIST(:SYSTEM.CUSTOM_ITEM_EVENT_PARAMETERS);
          v_type   NUMBER;
          v_item   VARCHAR2(40);
          v_label  VARCHAR2(120);
        BEGIN
          IF :SYSTEM.CUSTOM_ITEM_EVENT = 'ITEM_CLICKED' THEN
            GET_PARAMETER_ATTR(v_params, 'ITEM', v_type, v_item);
            GET_PARAMETER_ATTR(v_params, 'ITEM_LABEL', v_type, v_label);
            jf_common.route_nav_label(v_label);
          END IF;
        END;
        """,
    )

    display_item(
        ctl, "BREADCRUMB", MAIN_X, 58, 760, h=18, length=160,
        FontName="BC Sans", FontSize="900", ForegroundColor=C_MUTED, BackColor=C_BG,
        InitializeValue=breadcrumb,
    )
    display_item(
        ctl, "SCREEN_TITLE", MAIN_X, 76, 760, h=30, length=120,
        FontName="BC Sans", FontSize="1800", FontWeight="Bold",
        ForegroundColor=C_NAVY, BackColor=C_BG,
        InitializeValue=screen_heading,
    )
    display_item(
        ctl, "SUBTITLE", MAIN_X, 108, 760, h=20, length=200,
        FontName="BC Sans", FontSize="1000", ForegroundColor=C_MUTED, BackColor=C_BG,
        InitializeValue=subtitle,
    )
    display_item(
        ctl, "STATUS_PILL", 1126, 76, 250, h=28, length=60,
        FontName="BC Sans", FontSize="950", FontWeight="Bold",
        ForegroundColor=C_PILL_FG, BackColor=C_PILL_BG, Justification="Center",
    )
    display_item(
        ctl, "STATUS_MSG", MAIN_X, 642, MAIN_W, h=26, length=380,
        FontName="BC Sans", FontSize="950",
        ForegroundColor=C_NAVY, BackColor=C_WHITE,
    )

    trigger(form, "ON-ERROR", "jf_common.handle_error;")
    trigger(form, "ON-MESSAGE", "jf_common.handle_message;")
    # Save / Discard / Cancel prompt used by jf_common.confirm_unsaved (navigation and Sign Out)
    el(form, "Alert", Name="JF_DIRTY_ALERT", Title="Unsaved changes", AlertStyle="Caution",
       AlertMessage="You have unsaved changes.", Button1Label="Save", Button2Label="Discard",
       Button3Label="Cancel", DefaultAlertButton="Button 1")
    return module, form, ctl


def finish_shell(form: ET.Element, window_title: str, theme_vas: List[ET.Element],
                 stacked_canvases: Optional[List[ET.Element]] = None) -> ET.Element:
    cv = form.find(q("Canvas"))
    if cv is None:
        cv = el(
            form,
            "Canvas",
            Name="CV",
            CanvasType="Content",
            WindowName="WIN",
            Width=WIN_W,
            Height=WIN_H,
            ViewportWidth=WIN_W,
            ViewportHeight=WIN_H,
            VisualAttributeName="BCDS_VA_CANVAS",
            BackColor=C_BG,
        )
    if stacked_canvases:
        for scv in stacked_canvases:
            form.append(scv)
    el(form, "Window", Name="WIN", Title=window_title, Width=WIN_W, Height=WIN_H,
       PrimaryCanvas="CV", BackColor=C_BG)
    for va in theme_vas:
        form.append(copy.deepcopy(va))
    return cv


def default_menu_triggers(form: ET.Element, refresh_code: str = "NULL;",
                          save_code: str = "jf_common.set_status('Use the workspace buttons to save.');",
                          discard_code: str = "jf_common.set_status('Nothing to discard.');") -> None:
    trigger(form, "APP_REFRESH", refresh_code)
    trigger(form, "APP_SAVE", save_code)
    trigger(form, "APP_DISCARD", discard_code)


def ensure_canvas(form: ET.Element) -> ET.Element:
    return el(
        form,
        "Canvas",
        Name="CV",
        CanvasType="Content",
        WindowName="WIN",
        Width=WIN_W,
        Height=WIN_H,
        ViewportWidth=WIN_W,
        ViewportHeight=WIN_H,
        VisualAttributeName="BCDS_VA_CANVAS",
        BackColor=C_BG,
    )


# ---------------------------------------------------------------------------
# 1. Menu Module (JF_MENU)
# ---------------------------------------------------------------------------

def build_menu() -> ET.Element:
    module = el(None, "Module", version=VERSION)
    mm = el(module, "MenuModule", Name="JF_MENU", MainMenu="MAIN_MENU")
    el(mm, "AttachedLibrary", Name="JF_COMMON", LibraryLocation="jf_common", LibrarySource="File")

    def item(menu: ET.Element, name: str, label: str, code: Optional[str] = None, sub: Optional[str] = None):
        if sub:
            el(menu, "MenuItem", Name=name, Label=label, MenuItemType="Plain", CommandType="Menu", SubMenuName=sub)
        elif code is None:
            el(menu, "MenuItem", Name=name, MenuItemType="Separator")
        else:
            el(menu, "MenuItem", Name=name, Label=label, MenuItemType="Plain", CommandType="PL/SQL",
               MenuItemCode=plsql(code))

    main = el(mm, "Menu", Name="MAIN_MENU")
    item(main, "WORKSPACES", "&Workspaces", sub="WORKSPACES_MENU")
    item(main, "ACTIONS", "&Actions", sub="ACTIONS_MENU")
    item(main, "HELP", "&Help", sub="HELP_MENU")

    ws = el(mm, "Menu", Name="WORKSPACES_MENU")
    for code, label in [
        ("DASHBOARD", "&Dashboard"),
        ("WORK_QUEUE", "Work &queue"),
        ("MY_CASES", "My &cases"),
        ("POLICE_RCC", "&Police RCC"),
        ("CROWN_INTAKE", "&Intake"),
        ("CROWN_ASSESS", "&Assessments"),
        ("CROWN_REVIEW", "&Review"),
        ("REGISTRY_FILE", "Re&gistry"),
        ("SCHEDULER", "Cal&endar"),
        ("HEARING_OUTCOME", "&Hearings"),
        ("DOCUMENTS", "Doc&uments"),
        ("RECORDS_HOLDS", "Rec&ords"),
        ("ACCESS_ADMIN", "Access a&dmin"),
        ("AUDIT_LOG", "A&udit log"),
        ("REPORTS", "Re&ports"),
    ]:
        item(ws, "WS_" + code, label, f"jf_common.route_nav_code('{code}');")
    # keyboard route into the Java navigation rail (Alt+W, N), then Up/Down/Enter
    item(ws, "WS_NAV_RAIL", "&Navigation rail", "GO_ITEM('CTL.NAV');")

    act = el(mm, "Menu", Name="ACTIONS_MENU")
    item(act, "ACT_REFRESH", "&Refresh", "EXECUTE_TRIGGER('APP_REFRESH');")
    item(act, "ACT_SAVE", "&Save (Commit)", "EXECUTE_TRIGGER('APP_SAVE');")
    item(act, "ACT_DISCARD", "&Discard (Rollback)", "EXECUTE_TRIGGER('APP_DISCARD');")
    item(act, "SEP1", "")
    item(act, "ACT_SIGNOUT", "Sign &Out", "jf_common.sign_out;")

    hlp = el(mm, "Menu", Name="HELP_MENU")
    item(hlp, "HLP_ABOUT", "&About JusticeFlow",
         "jf_common.set_status('JusticeFlow Wave 5 - Oracle Forms 14c Workspace (Database-Enforced Security).');")
    return module


# ---------------------------------------------------------------------------
# 2. JF_HOME - Role Dashboard
# ---------------------------------------------------------------------------

def build_home_form(theme_vas: List[ET.Element]) -> ET.Element:
    module, form, ctl = make_shell(
        "JF_HOME",
        "JusticeFlow - Dashboard",
        "Home / Dashboard",
        "Role dashboard",
        "Authorized workload overview across your assigned contexts",
        nav_index=1,
    )
    cv = ensure_canvas(form)
    card_rect(cv, "R_QUEUE_CARD", MAIN_X, 246, MAIN_W, 326)
    static_text(cv, "T_QUEUE_HDR", "Work queue preview", MAIN_X + 18, 260, size=1300)

    bean_item(
        ctl,
        "KPI",
        "jf.components.JfMetricCards",
        MAIN_X,
        142,
        MAIN_W,
        88,
        code="""
        DECLARE
          v_params ParamList := GET_PARAMETER_LIST(:SYSTEM.CUSTOM_ITEM_EVENT_PARAMETERS);
          v_type   NUMBER;
          v_key    VARCHAR2(60);
        BEGIN
          IF :SYSTEM.CUSTOM_ITEM_EVENT = 'CARD_CLICKED' THEN
            GET_PARAMETER_ATTR(v_params, 'CARD_KEY', v_type, v_key);
            IF v_key IN ('QUEUE', 'WAITING') THEN
              jf_common.route_nav_label('Work queue');
            ELSIF v_key = 'ACTIVE' THEN
              jf_common.route_open_item;
            ELSIF v_key = 'REVIEW' THEN
              jf_common.route_nav_label('Review');
            END IF;
          END IF;
        END;
        """,
    )

    push_button(ctl, "BTN_REFRESH", "Refresh", MAIN_X, 588, w=130, role="SECONDARY", code="load_dashboard;")
    push_button(
        ctl, "BTN_PRIMARY", "Open Case Workspace", 1166, 588, w=210, role="PRIMARY",
        BackColor=C_TEAL, ForegroundColor=C_WHITE,
        code="""
        BEGIN
          IF :QUEUE.CORR_ID IS NOT NULL THEN
            COPY(:QUEUE.CORR_ID, 'GLOBAL.JF_CORR_ID');
          END IF;
          jf_common.route_open_item;
        END;
        """,
    )

    qblk = el(form, "Block", Name="QUEUE", DatabaseBlock="false", RecordsDisplayCount="7",
              QueryAllowed="false", DeleteAllowed="false")
    text_item(qblk, "ITEM_ID", MAIN_X + 18, 304, 90, "ID", length=12, dtype="Number",
              UpdateAllowed="false", DistanceBetweenRecords="4")
    text_item(qblk, "CORR_ID", MAIN_X + 116, 304, 190, "Reference", length=80,
              UpdateAllowed="false", DistanceBetweenRecords="4")
    text_item(qblk, "TITLE", MAIN_X + 314, 304, 480, "Title", length=200,
              UpdateAllowed="false", DistanceBetweenRecords="4")
    text_item(qblk, "STATUS", MAIN_X + 802, 304, 170, "Status", length=40,
              UpdateAllowed="false", DistanceBetweenRecords="4")
    text_item(qblk, "TIER", MAIN_X + 980, 304, 70, "Tier", length=20,
              UpdateAllowed="false", DistanceBetweenRecords="4")
    text_item(qblk, "VERSION_NO", MAIN_X + 1058, 304, 72, "Version", length=10, dtype="Number",
              UpdateAllowed="false", DistanceBetweenRecords="4")
    trigger(
        qblk,
        "WHEN-MOUSE-DOUBLECLICK",
        """
        BEGIN
          IF :QUEUE.CORR_ID IS NOT NULL THEN
            COPY(:QUEUE.CORR_ID, 'GLOBAL.JF_CORR_ID');
            jf_common.route_open_item;
          END IF;
        END;
        """,
    )

    program_unit(
        form,
        "LOAD_DASHBOARD",
        """
        PROCEDURE load_dashboard IS
          v_q       NUMBER := 0;
          v_act     NUMBER := 0;
          v_wait    NUMBER := 0;
          v_rev     NUMBER := 0;
          v_total   NUMBER := 0;
          v_cnt     NUMBER := 0;
          v_ids     jf_api.jf_types.t_num_tab;
          v_corrs   jf_api.jf_types.t_vc2_tab;
          v_titles  jf_api.jf_types.t_vc2_tab;
          v_stats   jf_api.jf_types.t_vc2_tab;
          v_tiers   jf_api.jf_types.t_vc2_tab;
          v_vers    jf_api.jf_types.t_num_tab;
        BEGIN
          BEGIN
            jf_api.jf_queue_api.get_dashboard_metrics(v_q, v_act, v_wait, v_rev);
          EXCEPTION
            WHEN OTHERS THEN
              v_q := 0; v_act := 0; v_wait := 0; v_rev := 0;
              jf_common.set_status(jf_common.safe_error_message(SQLERRM));
          END;
          SET_CUSTOM_PROPERTY(
            'CTL.KPI', 1, 'CARDS',
            TO_CHAR(NVL(v_q,0)) || '~Queue~QUEUE|' ||
            TO_CHAR(NVL(v_act,0)) || '~Active~ACTIVE|' ||
            TO_CHAR(NVL(v_wait,0)) || '~Waiting~WAITING|' ||
            TO_CHAR(NVL(v_rev,0)) || '~Review~REVIEW'
          );
          SET_CUSTOM_PROPERTY('CTL.KPI', 1, 'FONT_SIZE', '13');

          BEGIN
            jf_api.jf_queue_api.list_work_queue_page(
              1, 7, v_total, v_cnt, v_ids, v_corrs, v_titles, v_stats, v_tiers, v_vers
            );
            GO_BLOCK('QUEUE');
            CLEAR_BLOCK(NO_VALIDATE);
            IF v_cnt > 0 THEN
              FOR i IN 1 .. v_cnt LOOP
                IF i > 1 THEN
                  NEXT_RECORD;
                END IF;
                :QUEUE.ITEM_ID    := v_ids(i);
                :QUEUE.CORR_ID    := v_corrs(i);
                :QUEUE.TITLE      := v_titles(i);
                :QUEUE.STATUS     := jf_common.plain_word(v_stats(i));
                :QUEUE.TIER       := v_tiers(i);
                :QUEUE.VERSION_NO := v_vers(i);
              END LOOP;
              FIRST_RECORD;
              :CTL.STATUS_PILL := TO_CHAR(v_total) || ' authorized items';
              jf_common.set_status('Loaded ' || TO_CHAR(v_cnt) || ' of ' || TO_CHAR(v_total) || ' queue items.');
            ELSE
              :CTL.STATUS_PILL := '0 items';
              jf_common.set_status('No authorized work queue items for ' || USER || '.');
            END IF;
          EXCEPTION
            WHEN OTHERS THEN
              :CTL.STATUS_PILL := 'Restricted';
              jf_common.set_status(jf_common.safe_error_message(SQLERRM));
          END;
          jf_common.trace_line('DASHBOARD_LOAD q=' || TO_CHAR(NVL(v_q,0)) || ' cnt=' || TO_CHAR(NVL(v_cnt,0)));
        END load_dashboard;
        """,
    )

    trigger(
        form,
        "WHEN-NEW-FORM-INSTANCE",
        """
        BEGIN
          DEFAULT_VALUE(NVL(:PARAMETER.UI_TRACE, 'N'), 'GLOBAL.JF_UI_TRACE');
          jf_common.start_shell('Dashboard', 'DASHBOARD');
          load_dashboard;
        END;
        """,
    )
    default_menu_triggers(form, refresh_code="load_dashboard;")
    finish_shell(form, "JusticeFlow - Dashboard", theme_vas)
    return module


# ---------------------------------------------------------------------------
# 3. JF_QUEUE - Paged Work Queue
# ---------------------------------------------------------------------------

def build_queue_form(theme_vas: List[ET.Element]) -> ET.Element:
    module, form, ctl = make_shell(
        "JF_QUEUE",
        "JusticeFlow - Work Queue",
        "Home / Work queue",
        "Work queue",
        "Paged view of authorized tasks and referrals assigned to your scope",
        nav_index=2,
    )
    cv = ensure_canvas(form)
    card_rect(cv, "R_QMAIN", MAIN_X, 146, MAIN_W, 424)
    static_text(cv, "T_QHDR", "Authorized queue items", MAIN_X + 18, 160, size=1300)

    display_item(ctl, "PAGE_NO", 1040, 158, 90, h=24, length=10, dtype="Number", InitializeValue="1",
                 ForegroundColor=C_MUTED, BackColor=C_WHITE, Justification="Right")
    display_item(ctl, "PAGE_INFO", 1140, 158, 220, h=24, length=60,
                 ForegroundColor=C_MUTED, BackColor=C_WHITE, Justification="Right")

    qblk = el(form, "Block", Name="QUEUE", DatabaseBlock="false", RecordsDisplayCount="10",
              QueryAllowed="false", DeleteAllowed="false")
    text_item(qblk, "ITEM_ID", MAIN_X + 18, 206, 90, "ID", length=12, dtype="Number",
              UpdateAllowed="false", DistanceBetweenRecords="6")
    text_item(qblk, "CORR_ID", MAIN_X + 116, 206, 190, "Reference", length=80,
              UpdateAllowed="false", DistanceBetweenRecords="6")
    text_item(qblk, "TITLE", MAIN_X + 314, 206, 480, "Title", length=200,
              UpdateAllowed="false", DistanceBetweenRecords="6")
    text_item(qblk, "STATUS", MAIN_X + 802, 206, 170, "Status", length=40,
              UpdateAllowed="false", DistanceBetweenRecords="6")
    text_item(qblk, "TIER", MAIN_X + 980, 206, 70, "Tier", length=20,
              UpdateAllowed="false", DistanceBetweenRecords="6")
    text_item(qblk, "VERSION_NO", MAIN_X + 1058, 206, 72, "Version", length=10, dtype="Number",
              UpdateAllowed="false", DistanceBetweenRecords="6")
    trigger(
        qblk,
        "WHEN-MOUSE-DOUBLECLICK",
        """
        BEGIN
          IF :QUEUE.CORR_ID IS NOT NULL THEN
            COPY(:QUEUE.CORR_ID, 'GLOBAL.JF_CORR_ID');
            jf_common.route_open_item;
          END IF;
        END;
        """,
    )

    push_button(ctl, "BTN_PREV", "Prev Page", MAIN_X, 588, w=130, role="SECONDARY",
                code="load_page(GREATEST(NVL(TO_NUMBER(:CTL.PAGE_NO),1) - 1, 1));")
    push_button(ctl, "BTN_NEXT", "Next Page", MAIN_X + 142, 588, w=130, role="SECONDARY",
                code="load_page(NVL(TO_NUMBER(:CTL.PAGE_NO),1) + 1);")
    push_button(ctl, "BTN_REFRESH", "Refresh", MAIN_X + 284, 588, w=120, role="SECONDARY",
                code="load_page(NVL(TO_NUMBER(:CTL.PAGE_NO),1));")
    push_button(
        ctl, "BTN_PRIMARY", "Open Selected", 1186, 588, w=190, role="PRIMARY",
        BackColor=C_TEAL, ForegroundColor=C_WHITE,
        code="""
        BEGIN
          IF :QUEUE.CORR_ID IS NOT NULL THEN
            COPY(:QUEUE.CORR_ID, 'GLOBAL.JF_CORR_ID');
            jf_common.route_open_item;
          ELSE
            jf_common.set_status('Select a queue row first.');
          END IF;
        END;
        """,
    )

    program_unit(
        form,
        "LOAD_PAGE",
        """
        PROCEDURE load_page(p_page IN NUMBER) IS
          v_pg     NUMBER := GREATEST(NVL(p_page, 1), 1);
          v_total  NUMBER := 0;
          v_cnt    NUMBER := 0;
          v_ids    jf_api.jf_types.t_num_tab;
          v_corrs  jf_api.jf_types.t_vc2_tab;
          v_titles jf_api.jf_types.t_vc2_tab;
          v_stats  jf_api.jf_types.t_vc2_tab;
          v_tiers  jf_api.jf_types.t_vc2_tab;
          v_vers   jf_api.jf_types.t_num_tab;
        BEGIN
          jf_api.jf_queue_api.list_work_queue_page(
            v_pg, 10, v_total, v_cnt, v_ids, v_corrs, v_titles, v_stats, v_tiers, v_vers
          );
          IF v_cnt = 0 AND v_pg > 1 THEN
            v_pg := 1;
            jf_api.jf_queue_api.list_work_queue_page(
              v_pg, 10, v_total, v_cnt, v_ids, v_corrs, v_titles, v_stats, v_tiers, v_vers
            );
          END IF;
          :CTL.PAGE_NO := TO_CHAR(v_pg);
          GO_BLOCK('QUEUE');
          CLEAR_BLOCK(NO_VALIDATE);
          IF v_cnt > 0 THEN
            FOR i IN 1 .. v_cnt LOOP
              IF i > 1 THEN
                NEXT_RECORD;
              END IF;
              :QUEUE.ITEM_ID    := v_ids(i);
              :QUEUE.CORR_ID    := v_corrs(i);
              :QUEUE.TITLE      := v_titles(i);
              :QUEUE.STATUS     := jf_common.plain_word(v_stats(i));
              :QUEUE.TIER       := v_tiers(i);
              :QUEUE.VERSION_NO := v_vers(i);
            END LOOP;
            FIRST_RECORD;
          END IF;
          :CTL.PAGE_INFO := 'Page ' || TO_CHAR(v_pg) || ' | Total ' || TO_CHAR(v_total);
          :CTL.STATUS_PILL := TO_CHAR(v_total) || ' total';
          jf_common.set_status('Loaded page ' || TO_CHAR(v_pg) || ' (' || TO_CHAR(v_cnt) || ' rows).');
        EXCEPTION
          WHEN OTHERS THEN
            :CTL.STATUS_PILL := 'Restricted';
            jf_common.set_status(jf_common.safe_error_message(SQLERRM));
        END load_page;
        """,
    )

    trigger(
        form,
        "WHEN-NEW-FORM-INSTANCE",
        """
        BEGIN
          DEFAULT_VALUE(NVL(:PARAMETER.UI_TRACE, 'N'), 'GLOBAL.JF_UI_TRACE');
          jf_common.start_shell('Work Queue', 'WORK_QUEUE');
          load_page(1);
        END;
        """,
    )
    default_menu_triggers(form, refresh_code="load_page(NVL(TO_NUMBER(:CTL.PAGE_NO),1));")
    finish_shell(form, "JusticeFlow - Work Queue", theme_vas)
    return module


# ---------------------------------------------------------------------------
# 4. JF_CASE - Hero Case Workspace (3 stacked canvases + 5 PJCs)
# ---------------------------------------------------------------------------

def build_case_form(theme_vas: List[ET.Element]) -> ET.Element:
    module, form, ctl = make_shell(
        "JF_CASE",
        "JusticeFlow - Case Workspace",
        "My cases / Case workspace",
        "Case workspace",
        "Stage progression, authorized counts, and scoped activity history",
        nav_index=3,
        extra_params=[("CORR_ID", "")],
    )
    cv = ensure_canvas(form)

    # Hero Process Bar & Metric Cards
    bean_item(
        ctl,
        "BAR",
        "jf.components.JfProcessBar",
        MAIN_X,
        146,
        1148,
        40,
        code="""
        DECLARE
          v_params ParamList := GET_PARAMETER_LIST(:SYSTEM.CUSTOM_ITEM_EVENT_PARAMETERS);
          v_type   NUMBER;
          v_stage  VARCHAR2(60);
          v_label  VARCHAR2(120);
          v_msg    VARCHAR2(400);
        BEGIN
          IF :SYSTEM.CUSTOM_ITEM_EVENT = 'STAGE_CLICKED' THEN
            GET_PARAMETER_ATTR(v_params, 'STAGE', v_type, v_stage);
            GET_PARAMETER_ATTR(v_params, 'STAGE_LABEL', v_type, v_label);
            IF :CTL.ACTIVE_CORR IS NULL THEN
              jf_common.set_status('No active case selected.');
              RETURN;
            END IF;
            BEGIN
              jf_api.jf_queue_api.handle_ui_action(:CTL.ACTIVE_CORR, 'OPEN_STAGE', NULL, v_msg);
              jf_common.set_status('Stage ' || NVL(v_stage,'?') || ' (' || NVL(v_label,'') || '): ' || v_msg);
              jf_common.trace_line('STAGE_CLICKED corr=' || :CTL.ACTIVE_CORR || ' stage=' || v_stage);
            EXCEPTION
              WHEN OTHERS THEN
                jf_common.set_status(jf_common.safe_error_message(SQLERRM));
            END;
          END IF;
        END;
        """,
    )

    bean_item(
        ctl,
        "KPI",
        "jf.components.JfMetricCards",
        MAIN_X,
        198,
        1148,
        88,
        code="""
        DECLARE
          v_params ParamList := GET_PARAMETER_LIST(:SYSTEM.CUSTOM_ITEM_EVENT_PARAMETERS);
          v_type   NUMBER;
          v_key    VARCHAR2(60);
        BEGIN
          IF :SYSTEM.CUSTOM_ITEM_EVENT = 'CARD_CLICKED' THEN
            GET_PARAMETER_ATTR(v_params, 'CARD_KEY', v_type, v_key);
            IF v_key IN ('ALLEGATIONS', 'TASKS') THEN
              show_section(1);
            ELSIF v_key = 'DOCUMENTS' THEN
              show_section(3);
            END IF;
          END IF;
        END;
        """,
    )

    # Hidden/state display items inside CV (visible tiny or zero-focus display items)
    display_item(ctl, "ACTIVE_CORR", 980, 108, 220, h=20, length=80,
                 FontName="BC Sans", FontSize="950", ForegroundColor=C_MUTED, BackColor=C_BG,
                 Justification="Right", Visible="false")
    display_item(ctl, "CONTEXT_CODE", 1210, 108, 166, h=20, length=40,
                 FontName="BC Sans", FontSize="950", FontWeight="Bold",
                 ForegroundColor=C_TEAL, BackColor=C_BG, Justification="Right", Visible="false")

    # Section tab strip (native underline buttons switching 3 stacked canvases)
    push_button(ctl, "BTN_TAB_OVERVIEW", "Overview", MAIN_X, 298, w=140, h=30,
                role="SECONDARY", code="show_section(1);")
    push_button(ctl, "BTN_TAB_CASES", "My Cases", MAIN_X + 148, 298, w=140, h=30,
                role="SECONDARY", code="show_section(2);")
    push_button(ctl, "BTN_TAB_ACTIVITY", "Activity", MAIN_X + 296, 298, w=140, h=30,
                role="SECONDARY", code="show_section(3);")

    # Bottom actions
    push_button(ctl, "BTN_REFRESH", "Refresh", MAIN_X, 598, w=130, role="SECONDARY",
                code="refresh_case;")
    push_button(
        ctl, "BTN_PRIMARY", "Continue assessment", 1156, 598, w=220, role="PRIMARY",
        BackColor=C_TEAL, ForegroundColor=C_WHITE,
        code="""
        BEGIN
          IF :CTL.ACTIVE_CORR IS NOT NULL THEN
            COPY(:CTL.ACTIVE_CORR, 'GLOBAL.JF_CORR_ID');
          END IF;
          IF UPPER(NVL(:CTL.CONTEXT_CODE, '')) = 'POLICE' THEN
            jf_common.route_nav_label('Police RCC');
          ELSIF UPPER(NVL(:CTL.CONTEXT_CODE, '')) = 'INTAKE' THEN
            jf_common.route_nav_label('Intake');
          ELSE
            jf_common.route_nav_label('Assessments');
          END IF;
        END;
        """,
    )

    # Stacked Canvas 1: CV_OVERVIEW
    cv_ov = el(
        form, "Canvas", Name="CV_OVERVIEW", CanvasType="Stacked", WindowName="WIN",
        Width=MAIN_W, Height=252, ViewportXPosition=MAIN_X, ViewportYPosition=336,
        ViewportWidth=MAIN_W, ViewportHeight=252, Visible="true", Bevel="None",
        VisualAttributeName="BCDS_VA_CANVAS", BackColor=C_BG,
    )
    card_rect(cv_ov, "R_OV_CARD", 0, 0, MAIN_W, 250)
    static_text(cv_ov, "T_OV_HDR", "Outstanding actions", 20, 16, size=1400)
    display_item(ctl, "OV_CONTEXT", 20, 56, 520, h=26, canvas="CV_OVERVIEW",
                 prompt="Your workspace", length=80, BackColor=C_WHITE)
    display_item(ctl, "OV_ACTIONS", 20, 114, 1110, h=110, canvas="CV_OVERVIEW",
                 prompt="What you can do next", length=600,
                 MultiLine="true", BackColor=C_WHITE)

    # Stacked Canvas 2: CV_CASES
    cv_cs = el(
        form, "Canvas", Name="CV_CASES", CanvasType="Stacked", WindowName="WIN",
        Width=MAIN_W, Height=252, ViewportXPosition=MAIN_X, ViewportYPosition=336,
        ViewportWidth=MAIN_W, ViewportHeight=252, Visible="false", Bevel="None",
        VisualAttributeName="BCDS_VA_CANVAS", BackColor=C_BG,
    )
    card_rect(cv_cs, "R_CS_CARD", 0, 0, MAIN_W, 250)
    static_text(cv_cs, "T_CS_HDR", "Select an authorized case", 20, 12, size=1300)

    cblk = el(form, "Block", Name="CASES", DatabaseBlock="false", RecordsDisplayCount="6",
              QueryAllowed="false", DeleteAllowed="false")
    text_item(cblk, "CASE_ID", 20, 54, 90, "Case ID", length=12, dtype="Number",
              canvas="CV_CASES", UpdateAllowed="false", DistanceBetweenRecords="4")
    text_item(cblk, "CORR_ID", 118, 54, 210, "Reference", length=80,
              canvas="CV_CASES", UpdateAllowed="false", DistanceBetweenRecords="4")
    text_item(cblk, "ASTATUS", 336, 54, 210, "Assessment Status", length=40,
              canvas="CV_CASES", UpdateAllowed="false", DistanceBetweenRecords="4")
    text_item(cblk, "PSTATUS", 554, 54, 210, "Prosecution Status", length=40,
              canvas="CV_CASES", UpdateAllowed="false", DistanceBetweenRecords="4")
    text_item(cblk, "TIER", 772, 54, 80, "Tier", length=20,
              canvas="CV_CASES", UpdateAllowed="false", DistanceBetweenRecords="4")
    text_item(cblk, "VERSION_NO", 860, 54, 80, "Version", length=10, dtype="Number",
              canvas="CV_CASES", UpdateAllowed="false", DistanceBetweenRecords="4")
    trigger(
        cblk,
        "WHEN-MOUSE-DOUBLECLICK",
        """
        BEGIN
          IF :CASES.CORR_ID IS NOT NULL THEN
            load_workspace(:CASES.CORR_ID);
            show_section(1);
          END IF;
        END;
        """,
    )
    push_button(
        ctl, "BTN_USE_CASE", "Open Case", 968, 54, w=150, canvas="CV_CASES", role="PRIMARY",
        code="""
        BEGIN
          IF :CASES.CORR_ID IS NOT NULL THEN
            load_workspace(:CASES.CORR_ID);
            show_section(1);
          END IF;
        END;
        """,
    )

    # Stacked Canvas 3: CV_ACTIVITY
    cv_ac = el(
        form, "Canvas", Name="CV_ACTIVITY", CanvasType="Stacked", WindowName="WIN",
        Width=MAIN_W, Height=252, ViewportXPosition=MAIN_X, ViewportYPosition=336,
        ViewportWidth=MAIN_W, ViewportHeight=252, Visible="false", Bevel="None",
        VisualAttributeName="BCDS_VA_CANVAS", BackColor=C_BG,
    )
    card_rect(cv_ac, "R_AC_CARD", 0, 0, MAIN_W, 250)
    bean_item(
        ctl,
        "TIMELINE",
        "jf.components.JfActivityTimeline",
        16,
        12,
        1120,
        228,
        canvas="CV_ACTIVITY",
        code="""
        DECLARE
          v_params ParamList := GET_PARAMETER_LIST(:SYSTEM.CUSTOM_ITEM_EVENT_PARAMETERS);
          v_type   NUMBER;
          v_evt_id VARCHAR2(128);
          v_num_id NUMBER := NULL;
          v_msg    VARCHAR2(400);
        BEGIN
          IF :SYSTEM.CUSTOM_ITEM_EVENT = 'TIMELINE_SELECTED' THEN
            GET_PARAMETER_ATTR(v_params, 'EVENT_ID', v_type, v_evt_id);
            IF :CTL.ACTIVE_CORR IS NULL THEN
              jf_common.set_status('No active case selected.');
              RETURN;
            END IF;
            BEGIN
              IF v_evt_id IS NOT NULL THEN
                v_num_id := TO_NUMBER(v_evt_id);
              END IF;
            EXCEPTION
              WHEN VALUE_ERROR THEN
                v_num_id := NULL;
            END;
            BEGIN
              jf_api.jf_queue_api.handle_ui_action(:CTL.ACTIVE_CORR, 'SELECT_EVENT', v_num_id, v_msg);
              jf_common.set_status('Event ' || NVL(v_evt_id,'-') || ': ' || v_msg);
            EXCEPTION
              WHEN OTHERS THEN
                jf_common.set_status(jf_common.safe_error_message(SQLERRM));
            END;
          END IF;
        END;
        """,
    )

    program_unit(
        form,
        "SHOW_SECTION",
        """
        PROCEDURE show_section(p_sec IN NUMBER) IS
          v_sec NUMBER := NVL(p_sec, 1);
        BEGIN
          GO_ITEM('CTL.BTN_TAB_OVERVIEW');
          IF v_sec = 2 THEN
            HIDE_VIEW('CV_OVERVIEW');
            HIDE_VIEW('CV_ACTIVITY');
            SHOW_VIEW('CV_CASES');
          ELSIF v_sec = 3 THEN
            HIDE_VIEW('CV_OVERVIEW');
            HIDE_VIEW('CV_CASES');
            SHOW_VIEW('CV_ACTIVITY');
          ELSE
            HIDE_VIEW('CV_CASES');
            HIDE_VIEW('CV_ACTIVITY');
            SHOW_VIEW('CV_OVERVIEW');
          END IF;
          jf_common.trace_line('CASE_SECTION sec=' || TO_CHAR(v_sec));
        END show_section;
        """,
    )

    program_unit(
        form,
        "CLEAR_WORKSPACE",
        """
        PROCEDURE clear_workspace IS
        BEGIN
          :CTL.ACTIVE_CORR  := NULL;
          :CTL.CONTEXT_CODE := 'NONE';
          :CTL.BREADCRUMB   := 'My cases / No active case';
          :CTL.STATUS_PILL  := 'No authorized case';
          :CTL.OV_CONTEXT   := 'None';
          :CTL.OV_ACTIONS   := 'No authorized actions available.';
          SET_CUSTOM_PROPERTY('CTL.BAR', 1, 'STAGES', 'Intake|Review|Assessment|Decision|Hearing');
          SET_CUSTOM_PROPERTY('CTL.BAR', 1, 'STATES', 'unknown|unknown|unknown|unknown|unknown');
          SET_CUSTOM_PROPERTY('CTL.BAR', 1, 'SELECTED', '0');
          SET_CUSTOM_PROPERTY('CTL.BAR', 1, 'FONT_SIZE', '12');
          SET_CUSTOM_PROPERTY('CTL.KPI', 1, 'CARDS', '0~Allegations~ALLEGATIONS|0~Documents~DOCUMENTS|0~Open tasks~TASKS');
          SET_CUSTOM_PROPERTY('CTL.KPI', 1, 'FONT_SIZE', '13');
          SET_CUSTOM_PROPERTY('CTL.TIMELINE', 1, 'TITLE', 'Authorized Activity');
          SET_CUSTOM_PROPERTY('CTL.TIMELINE', 1, 'ITEMS', '');
        END clear_workspace;
        """,
    )

    program_unit(
        form,
        "LOAD_WORKSPACE",
        """
        PROCEDURE load_workspace(p_corr_id IN VARCHAR2) IS
          v_ctx      VARCHAR2(60);
          v_stages   VARCHAR2(400);
          v_states   VARCHAR2(400);
          v_kpi      VARCHAR2(400);
          v_kpi_ui   VARCHAR2(400);
          v_docs     VARCHAR2(80) := '0';
          v_stat     VARCHAR2(80) := 'UNKNOWN';
          v_p1       PLS_INTEGER;
          v_p2       PLS_INTEGER;
          v_tl       VARCHAR2(32000);
          v_allowed  VARCHAR2(600);
          v_bar_detail VARCHAR2(400);
        BEGIN
          IF TRIM(p_corr_id) IS NULL THEN
            clear_workspace;
            RETURN;
          END IF;
          jf_api.jf_queue_api.get_case_workspace(
            p_corr_id, v_ctx, v_stages, v_states, v_kpi, v_tl, v_allowed
          );
          COPY(p_corr_id, 'GLOBAL.JF_CORR_ID');
          :CTL.ACTIVE_CORR  := p_corr_id;
          :CTL.CONTEXT_CODE := NVL(v_ctx, 'RESTRICTED');
          :CTL.BREADCRUMB   := 'My cases / ' || p_corr_id;
          :CTL.STATUS_PILL  := NVL(v_ctx, 'Active');
          :CTL.OV_CONTEXT   := NVL(v_ctx, 'Unknown') || ' workspace (' || p_corr_id || ')';
          :CTL.OV_ACTIONS   := NVL(jf_common.action_labels(v_allowed), 'View only.');

          -- Convert server 'DOCS=n|STATUS=s' into crisp JfMetricCards format 'val~Label~KEY|...'
          IF v_kpi IS NOT NULL AND INSTR(v_kpi, '~') = 0 AND INSTR(v_kpi, 'DOCS=') > 0 THEN
            v_p1 := INSTR(v_kpi, 'DOCS=') + 5;
            v_p2 := INSTR(v_kpi, '|', v_p1);
            IF v_p2 > v_p1 THEN
              v_docs := SUBSTR(v_kpi, v_p1, v_p2 - v_p1);
            ELSE
              v_docs := SUBSTR(v_kpi, v_p1);
            END IF;
            v_p1 := INSTR(v_kpi, 'STATUS=');
            IF v_p1 > 0 THEN
              v_stat := SUBSTR(v_kpi, v_p1 + 7);
            END IF;
            v_kpi_ui := NVL(TRIM(v_docs), '0') || '~Documents~DOCUMENTS|'
                        || NVL(TRIM(v_stat), 'ACTIVE') || '~Workflow status~STATUS|'
                        || NVL(v_ctx, 'SCOPED') || '~Active context~CONTEXT';
          ELSE
            v_kpi_ui := NVL(v_kpi, '0~Allegations~ALLEGATIONS|0~Documents~DOCUMENTS|0~Open tasks~TASKS');
          END IF;

          -- stage list and states come from the authoritative process API (same data as the Police and Court bars)
          BEGIN
            jf_api.jf_process_api.get_process_bar_by_corr(v_ctx, p_corr_id, v_stages, v_states, v_bar_detail);
          EXCEPTION
            WHEN OTHERS THEN
              v_states := 'unknown|unknown|unknown|unknown|unknown';  -- never shown as not started
          END;
          jf_common.trace_line('PROCESS_BAR ctx=' || v_ctx || ' corr=' || p_corr_id || ' states=' || v_states);
          SET_CUSTOM_PROPERTY('CTL.BAR', 1, 'STAGES', NVL(v_stages, 'Intake|Assessment|Supervisory Review|Release|Prosecution'));
          SET_CUSTOM_PROPERTY('CTL.BAR', 1, 'STATES', LOWER(NVL(v_states, 'unknown|unknown|unknown|unknown|unknown')));
          SET_CUSTOM_PROPERTY('CTL.BAR', 1, 'SELECTED', '2');
          SET_CUSTOM_PROPERTY('CTL.BAR', 1, 'FONT_SIZE', '12');

          SET_CUSTOM_PROPERTY('CTL.KPI', 1, 'CARDS', v_kpi_ui);
          SET_CUSTOM_PROPERTY('CTL.KPI', 1, 'FONT_SIZE', '13');

          SET_CUSTOM_PROPERTY('CTL.TIMELINE', 1, 'TITLE', 'Authorized Activity - ' || p_corr_id);
          SET_CUSTOM_PROPERTY('CTL.TIMELINE', 1, 'ITEMS', NVL(v_tl, ''));
          jf_common.set_status('Loaded workspace for ' || p_corr_id || ' (' || NVL(v_ctx, '?') || ').');
          jf_common.trace_line('WORKSPACE_OK corr=' || p_corr_id || ' ctx=' || NVL(v_ctx, '?'));
        EXCEPTION
          WHEN OTHERS THEN
            clear_workspace;
            jf_common.set_status(jf_common.safe_error_message(SQLERRM));
            jf_common.trace_line('WORKSPACE_ERR corr=' || p_corr_id);
        END load_workspace;
        """,
    )

    program_unit(
        form,
        "LOAD_MY_CASES",
        """
        PROCEDURE load_my_cases(o_first_corr OUT VARCHAR2) IS
          v_total   NUMBER := 0;
          v_cnt     NUMBER := 0;
          v_ids     jf_api.jf_types.t_num_tab;
          v_corrs   jf_api.jf_types.t_vc2_tab;
          v_astats  jf_api.jf_types.t_vc2_tab;
          v_pstats  jf_api.jf_types.t_vc2_tab;
          v_tiers   jf_api.jf_types.t_vc2_tab;
          v_vers    jf_api.jf_types.t_num_tab;
        BEGIN
          o_first_corr := NULL;
          jf_api.jf_queue_api.list_my_cases_page(
            1, 20, v_total, v_cnt, v_ids, v_corrs, v_astats, v_pstats, v_tiers, v_vers
          );
          GO_BLOCK('CASES');
          CLEAR_BLOCK(NO_VALIDATE);
          IF v_cnt > 0 THEN
            FOR i IN 1 .. v_cnt LOOP
              IF i > 1 THEN
                NEXT_RECORD;
              END IF;
              :CASES.CASE_ID    := v_ids(i);
              :CASES.CORR_ID    := v_corrs(i);
              :CASES.ASTATUS    := jf_common.plain_word(v_astats(i));
              :CASES.PSTATUS    := jf_common.plain_word(v_pstats(i));
              :CASES.TIER       := v_tiers(i);
              :CASES.VERSION_NO := v_vers(i);
              IF i = 1 THEN
                o_first_corr := v_corrs(i);
              END IF;
            END LOOP;
            FIRST_RECORD;
          END IF;
        EXCEPTION
          WHEN OTHERS THEN
            o_first_corr := NULL;
            jf_common.set_status(jf_common.safe_error_message(SQLERRM));
        END load_my_cases;
        """,
    )

    program_unit(
        form,
        "REFRESH_CASE",
        """
        PROCEDURE refresh_case IS
          v_first VARCHAR2(80);
          v_pick  VARCHAR2(80);
        BEGIN
          v_pick := NVL(:CTL.ACTIVE_CORR, NAME_IN('GLOBAL.JF_CORR_ID'));
          load_my_cases(v_first);
          IF v_pick IS NULL THEN
            v_pick := v_first;
          END IF;
          IF v_pick IS NOT NULL THEN
            load_workspace(v_pick);
          ELSE
            clear_workspace;
            jf_common.set_status('No authorized cases found for ' || USER || '.');
          END IF;
          show_section(1);
        END refresh_case;
        """,
    )

    trigger(
        form,
        "WHEN-NEW-FORM-INSTANCE",
        """
        DECLARE
          v_first VARCHAR2(80);
          v_pick  VARCHAR2(80);
        BEGIN
          DEFAULT_VALUE(NVL(:PARAMETER.UI_TRACE, 'N'), 'GLOBAL.JF_UI_TRACE');
          DEFAULT_VALUE('', 'GLOBAL.JF_CORR_ID');
          IF :PARAMETER.CORR_ID IS NOT NULL THEN
            COPY(:PARAMETER.CORR_ID, 'GLOBAL.JF_CORR_ID');
          END IF;
          jf_common.start_shell('Case Workspace', 'MY_CASES');
          load_my_cases(v_first);
          v_pick := NVL(NAME_IN('GLOBAL.JF_CORR_ID'), v_first);
          IF v_pick IS NOT NULL THEN
            load_workspace(v_pick);
          ELSE
            clear_workspace;
            jf_common.set_status('No authorized cases found for ' || USER || '.');
          END IF;
          show_section(1);
        END;
        """,
    )
    default_menu_triggers(form, refresh_code="refresh_case;")
    finish_shell(form, "JusticeFlow - Case Workspace", theme_vas, stacked_canvases=[cv_ov, cv_cs, cv_ac])
    return module


# ---------------------------------------------------------------------------
# 5. JF_POLICE_REPORT - Police Investigation & RCC Drafts
# ---------------------------------------------------------------------------

def build_police_form(theme_vas: List[ET.Element]) -> ET.Element:
    module, form, ctl = make_shell(
        "JF_POLICE_REPORT",
        "JusticeFlow - Police RCC",
        "Workspaces / Police RCC",
        "Police investigation and RCC",
        "Investigations, RCC drafts, allegations, unit review, certification, and receipts",
        nav_index=4,
    )
    cv = ensure_canvas(form)
    card_rect(cv, "R_POL_INV", MAIN_X, 146, 566, 224)
    static_text(cv, "T_POL_INV", "Investigation and RCC draft", MAIN_X + 16, 158, size=1250)
    card_rect(cv, "R_POL_REV", MAIN_X + 586, 146, 566, 224)
    static_text(cv, "T_POL_REV", "Review, certification and receipts", MAIN_X + 602, 158, size=1250)
    card_rect(cv, "R_POL_ALG", MAIN_X, 386, MAIN_W, 190)
    static_text(cv, "T_POL_ALG", "Allegation and info request response", MAIN_X + 16, 398, size=1250)

    p = el(form, "Block", Name="POL", DatabaseBlock="false", RecordsDisplayCount="1")
    text_item(p, "EXT_REF", MAIN_X + 16, 200, 170, "External Ref", length=60)
    text_item(p, "TITLE_SUM", MAIN_X + 196, 200, 260, "Title Summary", length=200)
    text_item(p, "SENS", MAIN_X + 466, 200, 80, "Tier", length=10, InitializeValue="P2")
    text_item(p, "INV_ID", MAIN_X + 16, 250, 95, "Inv ID", length=12, dtype="Number")
    text_item(p, "CORR_ID", MAIN_X + 120, 250, 190, "Reference", length=80)
    text_item(p, "AGENCY_REF", MAIN_X + 320, 250, 120, "Agency Ref", length=60)
    text_item(p, "EXPECTED_VER", MAIN_X + 450, 250, 96, "Exp Ver", length=10, dtype="Number", InitializeValue="1")
    text_item(p, "NARRATIVE", MAIN_X + 16, 300, 530, "RCC Narrative", length=400, h=50, MultiLine="true")

    text_item(p, "REPORT_ID", MAIN_X + 602, 200, 110, "Report ID", length=12, dtype="Number")
    text_item(p, "REPORT_VER_ID", MAIN_X + 722, 200, 120, "Report Ver ID", length=12, dtype="Number")
    text_item(p, "IDEMP_KEY", MAIN_X + 852, 200, 280, "Idempotency Key", length=100)
    text_item(p, "REASON_TEXT", MAIN_X + 602, 250, 530, "Return / Revision Reason", length=300)
    display_item(p, "RECEIPT_INFO", MAIN_X + 602, 304, 530, h=46, prompt="Released Receipts",
                 length=300, MultiLine="true", BackColor=C_WHITE)

    text_item(p, "PARTY_ID", MAIN_X + 16, 442, 110, "Party ID", length=12, dtype="Number")
    text_item(p, "ALLEG_CODE", MAIN_X + 136, 442, 160, "Allegation Code", length=40)
    text_item(p, "ALLEG_DESC", MAIN_X + 306, 442, 360, "Allegation Description", length=300)
    text_item(p, "INFO_REQ_ID", MAIN_X + 686, 442, 110, "Info Req ID", length=12, dtype="Number")
    text_item(p, "INFO_RESP", MAIN_X + 806, 442, 326, "Info Response", length=300)

    push_button(
        p, "BTN_START_INV", "Start Investigation", MAIN_X + 16, 492, w=156, role="PRIMARY",
        code="""
        DECLARE
          v_id NUMBER; v_corr VARCHAR2(80);
        BEGIN
          jf_api.jf_police_api.start_investigation(:POL.EXT_REF, :POL.TITLE_SUM, NVL(:POL.SENS,'P2'), v_id, v_corr);
          :POL.INV_ID := v_id; :POL.CORR_ID := v_corr; :POL.EXPECTED_VER := 1;
          jf_common.set_dirty('Y');
          jf_common.set_status('Investigation started: ID=' || TO_CHAR(v_id) || ' corr=' || v_corr || ' (uncommitted).');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END;
        """,
    )
    push_button(
        p, "BTN_CREATE_DRAFT", "Create RCC Draft", MAIN_X + 180, 492, w=146, role="PRIMARY",
        code="""
        DECLARE
          v_rid NUMBER; v_rvid NUMBER;
        BEGIN
          jf_api.jf_police_api.create_rcc_draft(:POL.INV_ID, :POL.AGENCY_REF, :POL.NARRATIVE, v_rid, v_rvid);
          :POL.REPORT_ID := v_rid; :POL.REPORT_VER_ID := v_rvid;
          jf_common.set_dirty('Y');
          jf_common.set_status('RCC draft created: report=' || TO_CHAR(v_rid) || ' ver_id=' || TO_CHAR(v_rvid) || ' (uncommitted).');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END;
        """,
    )
    push_button(
        p, "BTN_REVISE", "Revise Draft", MAIN_X + 334, 492, w=116, role="SECONDARY",
        code="""
        DECLARE v_nv NUMBER;
        BEGIN
          jf_api.jf_police_api.revise_rcc_draft(:POL.REPORT_ID, :POL.EXPECTED_VER, :POL.NARRATIVE, v_nv);
          :POL.EXPECTED_VER := v_nv; jf_common.set_dirty('Y');
          jf_common.set_status('Draft revised to v' || TO_CHAR(v_nv) || ' (uncommitted).');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END;
        """,
    )
    push_button(
        p, "BTN_ADD_ALG", "Add Allegation", MAIN_X + 458, 492, w=126, role="SECONDARY",
        code="""
        DECLARE v_aid NUMBER;
        BEGIN
          jf_api.jf_police_api.add_report_allegation(:POL.REPORT_VER_ID, :POL.PARTY_ID, :POL.ALLEG_CODE, :POL.ALLEG_DESC, v_aid);
          jf_common.set_dirty('Y');
          jf_common.set_status('Allegation added: ID=' || TO_CHAR(v_aid) || ' (uncommitted).');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END;
        """,
    )
    push_button(
        p, "BTN_UNIT_REV", "Submit Review", MAIN_X + 592, 492, w=146, role="SECONDARY",
        code="""
        DECLARE v_nv NUMBER;
        BEGIN
          jf_api.jf_police_api.submit_unit_review(:POL.REPORT_ID, :POL.EXPECTED_VER, v_nv);
          :POL.EXPECTED_VER := v_nv; jf_common.set_dirty('Y');
          jf_common.set_status('Submitted for unit review v' || TO_CHAR(v_nv) || ' (uncommitted).');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END;
        """,
    )
    push_button(
        p, "BTN_CERTIFY", "Certify and Submit", MAIN_X + 746, 492, w=148, role="PRIMARY",
        code="""
        DECLARE v_ev NUMBER; v_nv NUMBER;
        BEGIN
          jf_api.jf_police_api.certify_submit(:POL.REPORT_ID, :POL.EXPECTED_VER, :POL.IDEMP_KEY, v_ev, v_nv);
          :POL.EXPECTED_VER := v_nv; jf_common.set_dirty('Y');
          jf_common.set_status('Certified and submitted: event=' || TO_CHAR(v_ev) || ' v' || TO_CHAR(v_nv) || '.');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END;
        """,
    )
    push_button(
        p, "BTN_RETURN", "Return Draft", MAIN_X + 900, 492, w=112, role="SECONDARY",
        code="""
        DECLARE v_nv NUMBER;
        BEGIN
          jf_api.jf_police_api.return_draft(:POL.REPORT_ID, :POL.EXPECTED_VER, :POL.REASON_TEXT, v_nv);
          :POL.EXPECTED_VER := v_nv; jf_common.set_dirty('Y');
          jf_common.set_status('Draft returned v' || TO_CHAR(v_nv) || ' (uncommitted).');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END;
        """,
    )
    push_button(
        p, "BTN_RESPOND", "Respond Info", MAIN_X + 1020, 492, w=112, role="SECONDARY",
        code="""
        DECLARE v_rid NUMBER; v_ev NUMBER;
        BEGIN
          jf_api.jf_police_api.respond_info_request(:POL.INFO_REQ_ID, :POL.INFO_RESP, NULL, :POL.IDEMP_KEY, v_rid, v_ev);
          jf_common.set_dirty('Y');
          jf_common.set_status('Info response recorded: resp=' || TO_CHAR(v_rid) || ' evt=' || TO_CHAR(v_ev) || '.');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END;
        """,
    )

    push_button(
        p, "BTN_RECEIPTS", "Check Receipts", MAIN_X, 592, w=146, role="SECONDARY",
        code="""
        DECLARE v_cnt NUMBER; v_last VARCHAR2(400);
        BEGIN
          jf_api.jf_police_api.get_released_receipts(:POL.CORR_ID, v_cnt, v_last);
          :POL.RECEIPT_INFO := 'Count: ' || TO_CHAR(NVL(v_cnt,0)) || ' | Latest: ' || NVL(v_last, 'None');
          jf_common.set_status('Receipts checked for ' || :POL.CORR_ID || '.');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END;
        """,
    )
    push_button(p, "BTN_DISCARD", "Discard (Rollback)", 1018, 592, w=168, role="SECONDARY",
                code="do_discard;")
    push_button(ctl, "BTN_PRIMARY", "Save (Commit)", 1198, 592, w=178, role="PRIMARY",
                BackColor=C_TEAL, ForegroundColor=C_WHITE, code="do_save;")

    program_unit(form, "DO_SAVE", """
        PROCEDURE do_save IS
        BEGIN
          FORMS_DDL('COMMIT');
          IF FORM_SUCCESS THEN
            jf_common.set_dirty('N');
            :CTL.STATUS_PILL := 'Saved';
            jf_common.set_status('Changes committed to database.');
          ELSE
            jf_common.set_status('Commit failed.');
          END IF;
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END do_save;
        """)
    program_unit(form, "DO_DISCARD", """
        PROCEDURE do_discard IS
        BEGIN
          FORMS_DDL('ROLLBACK');
          jf_common.set_dirty('N');
          :CTL.STATUS_PILL := 'Rolled back';
          jf_common.set_status('Uncommitted changes discarded.');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END do_discard;
        """)

    trigger(form, "WHEN-NEW-FORM-INSTANCE", """
        BEGIN
          DEFAULT_VALUE(NVL(:PARAMETER.UI_TRACE, 'N'), 'GLOBAL.JF_UI_TRACE');
          DEFAULT_VALUE('', 'GLOBAL.JF_CORR_ID');
          GO_BLOCK('POL');
          jf_common.start_shell('Police RCC', 'POLICE_RCC');
          :POL.CORR_ID := NAME_IN('GLOBAL.JF_CORR_ID');
          :CTL.STATUS_PILL := 'Police workspace';
        END;
        """)
    default_menu_triggers(form, save_code="do_save;", discard_code="do_discard;")
    finish_shell(form, "JusticeFlow - Police RCC", theme_vas)
    return module


# ---------------------------------------------------------------------------
# 6. JF_INTAKE - Crown Intake & Triage
# ---------------------------------------------------------------------------

def build_intake_form(theme_vas: List[ET.Element]) -> ET.Element:
    module, form, ctl = make_shell(
        "JF_INTAKE",
        "JusticeFlow - Intake",
        "Workspaces / Intake",
        "Crown intake and triage",
        "Begin triage, return referrals for correction, or accept and route to counsel",
        nav_index=5,
    )
    cv = ensure_canvas(form)
    card_rect(cv, "R_INT_MAIN", MAIN_X, 146, MAIN_W, 380)
    static_text(cv, "T_INT_HDR", "Referral triage actions", MAIN_X + 20, 162, size=1300)

    b = el(form, "Block", Name="INT", DatabaseBlock="false", RecordsDisplayCount="1")
    text_item(b, "CASE_ID", MAIN_X + 20, 212, 130, "Case ID", length=12, dtype="Number")
    text_item(b, "EXPECTED_VER", MAIN_X + 166, 212, 110, "Expected Ver", length=10, dtype="Number", InitializeValue="1")
    text_item(b, "TARGET_COUNSEL", MAIN_X + 292, 212, 180, "Target Counsel PID", length=12, dtype="Number")
    text_item(b, "IDEMP_KEY", MAIN_X + 488, 212, 280, "Idempotency Key (optional)", length=100)
    text_item(b, "REASON_TEXT", MAIN_X + 20, 276, 1100, "Triage / Return / Routing Reason", length=400, h=64, MultiLine="true")
    display_item(b, "LAST_RESULT", MAIN_X + 20, 366, 1100, h=50, prompt="Latest Server Result",
                 length=300, MultiLine="true", BackColor=C_WHITE)

    push_button(
        b, "BTN_TRIAGE", "Begin Triage", MAIN_X + 20, 446, w=160, role="PRIMARY",
        code="""
        DECLARE v_nv NUMBER;
        BEGIN
          jf_api.jf_crown_api.begin_triage(:INT.CASE_ID, :INT.EXPECTED_VER, v_nv);
          :INT.EXPECTED_VER := v_nv; jf_common.set_dirty('Y');
          :INT.LAST_RESULT := 'Triage started. New version: ' || TO_CHAR(v_nv);
          jf_common.set_status(:INT.LAST_RESULT || ' (uncommitted).');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END;
        """,
    )
    push_button(
        b, "BTN_RETURN", "Return for Correction", MAIN_X + 194, 446, w=200, role="SECONDARY",
        code="""
        DECLARE v_ev NUMBER; v_nv NUMBER;
        BEGIN
          jf_api.jf_crown_api.return_for_correction(:INT.CASE_ID, :INT.EXPECTED_VER, :INT.REASON_TEXT, :INT.IDEMP_KEY, v_ev, v_nv);
          :INT.EXPECTED_VER := v_nv; jf_common.set_dirty('Y');
          :INT.LAST_RESULT := 'Returned. Event=' || TO_CHAR(v_ev) || ' v' || TO_CHAR(v_nv);
          jf_common.set_status(:INT.LAST_RESULT || ' (uncommitted).');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END;
        """,
    )
    push_button(
        b, "BTN_ROUTE", "Accept and Route", MAIN_X + 408, 446, w=180, role="PRIMARY",
        code="""
        DECLARE v_aid NUMBER; v_nv NUMBER;
        BEGIN
          jf_api.jf_crown_api.accept_and_route(:INT.CASE_ID, :INT.EXPECTED_VER, :INT.TARGET_COUNSEL, :INT.REASON_TEXT, v_aid, v_nv);
          :INT.EXPECTED_VER := v_nv; jf_common.set_dirty('Y');
          :INT.LAST_RESULT := 'Accepted & routed. Assignment=' || TO_CHAR(v_aid) || ' v' || TO_CHAR(v_nv);
          jf_common.set_status(:INT.LAST_RESULT || ' (uncommitted).');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END;
        """,
    )

    push_button(b, "BTN_DISCARD", "Discard (Rollback)", 1018, 592, w=168, role="SECONDARY", code="do_discard;")
    push_button(ctl, "BTN_PRIMARY", "Save (Commit)", 1198, 592, w=178, role="PRIMARY",
                BackColor=C_TEAL, ForegroundColor=C_WHITE, code="do_save;")

    program_unit(form, "DO_SAVE", """
        PROCEDURE do_save IS
        BEGIN
          FORMS_DDL('COMMIT');
          IF FORM_SUCCESS THEN
            jf_common.set_dirty('N');
            :CTL.STATUS_PILL := 'Saved';
            jf_common.set_status('Intake changes committed.');
          ELSE
            jf_common.set_status('Commit failed.');
          END IF;
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END do_save;
        """)
    program_unit(form, "DO_DISCARD", """
        PROCEDURE do_discard IS
        BEGIN
          FORMS_DDL('ROLLBACK');
          jf_common.set_dirty('N');
          :CTL.STATUS_PILL := 'Rolled back';
          jf_common.set_status('Uncommitted changes discarded.');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END do_discard;
        """)

    trigger(form, "WHEN-NEW-FORM-INSTANCE", """
        BEGIN
          DEFAULT_VALUE(NVL(:PARAMETER.UI_TRACE, 'N'), 'GLOBAL.JF_UI_TRACE');
          GO_BLOCK('INT');
          jf_common.start_shell('Intake', 'CROWN_INTAKE');
          :CTL.STATUS_PILL := 'Intake workspace';
        END;
        """)
    default_menu_triggers(form, save_code="do_save;", discard_code="do_discard;")
    finish_shell(form, "JusticeFlow - Intake", theme_vas)
    return module


# ---------------------------------------------------------------------------
# 7. JF_ASSESSMENT - Crown Assessment & Allegations
# ---------------------------------------------------------------------------

def build_assessment_form(theme_vas: List[ET.Element]) -> ET.Element:
    module, form, ctl = make_shell(
        "JF_ASSESSMENT",
        "JusticeFlow - Assessment",
        "Workspaces / Assessments",
        "Charge assessment",
        "Protected Crown assessment versions, allegation decisions, info requests, and prosecution",
        nav_index=6,
    )
    cv = ensure_canvas(form)
    card_rect(cv, "R_AS_TOP", MAIN_X, 146, MAIN_W, 198)
    static_text(cv, "T_AS_TOP", "Assessment version and restricted notes", MAIN_X + 18, 158, size=1250)
    card_rect(cv, "R_AS_BOT", MAIN_X, 360, MAIN_W, 212)
    static_text(cv, "T_AS_BOT", "Allegation decision, info request and workflow", MAIN_X + 18, 372, size=1250)

    a = el(form, "Block", Name="ASS", DatabaseBlock="false", RecordsDisplayCount="1")
    text_item(a, "CASE_ID", MAIN_X + 18, 198, 100, "Case ID", length=12, dtype="Number")
    text_item(a, "EXPECTED_VER", MAIN_X + 128, 198, 90, "Exp Ver", length=10, dtype="Number", InitializeValue="1")
    text_item(a, "AVER_ID", MAIN_X + 228, 198, 100, "Aver ID", length=12, dtype="Number")
    display_item(a, "CORR_ID", MAIN_X + 338, 198, 190, prompt="Reference", length=80, BackColor=C_WHITE)
    display_item(a, "ASTATUS", MAIN_X + 538, 198, 180, prompt="Assessment Status", length=40, BackColor=C_WHITE)
    display_item(a, "PSTATUS", MAIN_X + 728, 198, 180, prompt="Prosecution Status", length=40, BackColor=C_WHITE)
    display_item(a, "TIER", MAIN_X + 918, 198, 70, prompt="Tier", length=10, BackColor=C_WHITE)
    push_button(a, "BTN_LOAD", "Load View", MAIN_X + 1002, 196, w=130, h=30, role="SECONDARY",
                code="load_assessment;")
    text_item(a, "NOTES", MAIN_X + 18, 250, 1114, "Restricted Assessment Notes (P3/P4 enforced by DB)",
              length=400, h=70, MultiLine="true")

    text_item(a, "ALLEG_ID", MAIN_X + 18, 412, 96, "Alleg ID", length=12, dtype="Number")
    text_item(a, "DEC_CODE", MAIN_X + 122, 412, 140, "Decision Code", length=40)
    text_item(a, "REASON_CODE", MAIN_X + 270, 412, 130, "Reason Code", length=40)
    text_item(a, "REASON_TEXT", MAIN_X + 408, 412, 290, "Reason / Prompt Text", length=300)
    text_item(a, "REV_REQ", MAIN_X + 706, 412, 70, "Rev Req", length=1, InitializeValue="N")
    text_item(a, "RPT_VER_ID", MAIN_X + 784, 412, 100, "Rpt Ver ID", length=12, dtype="Number")
    text_item(a, "INFO_REQ_ID", MAIN_X + 892, 412, 100, "Info Req ID", length=12, dtype="Number")
    text_item(a, "TASK_ID", MAIN_X + 1000, 412, 132, "Alt Task ID", length=12, dtype="Number")

    push_button(
        a, "BTN_SAVE_VER", "Save Version", MAIN_X + 18, 466, w=130, role="PRIMARY",
        code="""
        DECLARE v_av NUMBER; v_nv NUMBER;
        BEGIN
          jf_api.jf_crown_api.save_assessment_version(:ASS.CASE_ID, :ASS.EXPECTED_VER, :ASS.NOTES, v_av, v_nv);
          :ASS.AVER_ID := v_av; :ASS.EXPECTED_VER := v_nv; jf_common.set_dirty('Y');
          jf_common.set_status('Assessment version saved: aver=' || TO_CHAR(v_av) || ' v' || TO_CHAR(v_nv) || ' (uncommitted).');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END;
        """,
    )
    push_button(
        a, "BTN_PROPOSE", "Propose Decision", MAIN_X + 156, 466, w=150, role="PRIMARY",
        code="""
        DECLARE v_did NUMBER;
        BEGIN
          jf_api.jf_crown_api.propose_allegation_decision(
            :ASS.ALLEG_ID, :ASS.AVER_ID, :ASS.DEC_CODE, :ASS.REASON_CODE, :ASS.REASON_TEXT, NVL(:ASS.REV_REQ,'N'), v_did
          );
          jf_common.set_dirty('Y');
          jf_common.set_status('Proposed allegation decision: ID=' || TO_CHAR(v_did) || ' (uncommitted).');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END;
        """,
    )
    push_button(
        a, "BTN_REQ_INFO", "Request Info", MAIN_X + 314, 466, w=122, role="SECONDARY",
        code="""
        DECLARE v_rid NUMBER;
        BEGIN
          jf_api.jf_crown_api.request_information(:ASS.CASE_ID, :ASS.RPT_VER_ID, :ASS.REASON_TEXT, NULL, v_rid);
          :ASS.INFO_REQ_ID := v_rid; jf_common.set_dirty('Y');
          jf_common.set_status('Info requested: ID=' || TO_CHAR(v_rid) || ' (uncommitted).');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END;
        """,
    )
    push_button(
        a, "BTN_CLOSE_INFO", "Close Info Req", MAIN_X + 444, 466, w=130, role="SECONDARY",
        code="""
        DECLARE v_st VARCHAR2(40);
        BEGIN
          jf_api.jf_crown_api.review_and_close_info_request(:ASS.INFO_REQ_ID, v_st);
          jf_common.set_dirty('Y');
          jf_common.set_status('Info request status: ' || NVL(v_st,'?') || ' (uncommitted).');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END;
        """,
    )
    push_button(
        a, "BTN_SUB_REV", "Submit Review", MAIN_X + 582, 466, w=130, role="SECONDARY",
        code="""
        DECLARE v_nv NUMBER;
        BEGIN
          jf_api.jf_crown_api.submit_for_review(:ASS.CASE_ID, :ASS.EXPECTED_VER, v_nv);
          :ASS.EXPECTED_VER := v_nv; jf_common.set_dirty('Y');
          jf_common.set_status('Submitted for supervisor review v' || TO_CHAR(v_nv) || ' (uncommitted).');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END;
        """,
    )
    push_button(
        a, "BTN_FINAL", "Finalize (No Rev)", MAIN_X + 720, 466, w=146, role="SECONDARY",
        code="""
        DECLARE v_nv NUMBER;
        BEGIN
          jf_api.jf_crown_api.finalize_if_no_review_required(:ASS.CASE_ID, :ASS.EXPECTED_VER, v_nv);
          :ASS.EXPECTED_VER := v_nv; jf_common.set_dirty('Y');
          jf_common.set_status('Finalized v' || TO_CHAR(v_nv) || ' (uncommitted).');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END;
        """,
    )
    push_button(
        a, "BTN_ALT_TASK", "Alt Task", MAIN_X + 874, 466, w=100, role="SECONDARY",
        code="""
        DECLARE v_tid NUMBER;
        BEGIN
          jf_api.jf_crown_api.record_alternative_task(:ASS.CASE_ID, :ASS.REASON_TEXT, v_tid);
          :ASS.TASK_ID := v_tid; jf_common.set_dirty('Y');
          jf_common.set_status('Alternative task created: ID=' || TO_CHAR(v_tid) || ' (uncommitted).');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END;
        """,
    )
    push_button(
        a, "BTN_PROSEC", "Begin Prosecution", MAIN_X + 982, 466, w=150, role="SECONDARY",
        code="""
        DECLARE v_nv NUMBER;
        BEGIN
          jf_api.jf_crown_api.begin_prosecution(:ASS.CASE_ID, :ASS.EXPECTED_VER, v_nv);
          :ASS.EXPECTED_VER := v_nv; jf_common.set_dirty('Y');
          jf_common.set_status('Prosecution started v' || TO_CHAR(v_nv) || ' (uncommitted).');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END;
        """,
    )

    push_button(
        a, "BTN_START_AS", "Start Assessment", MAIN_X + 18, 514, w=150, role="SECONDARY",
        code="""
        DECLARE v_nv NUMBER;
        BEGIN
          jf_api.jf_crown_api.start_assessment(:ASS.CASE_ID, :ASS.EXPECTED_VER, v_nv);
          :ASS.EXPECTED_VER := v_nv; jf_common.set_dirty('Y');
          jf_common.set_status('Assessment started v' || TO_CHAR(v_nv) || ' (uncommitted).');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END;
        """,
    )
    push_button(
        a, "BTN_PROS_WORK", "Start Pros. Work", MAIN_X + 176, 514, w=150, role="SECONDARY",
        code="""
        DECLARE v_nv NUMBER;
        BEGIN
          jf_api.jf_crown_api.start_prosecution_work(:ASS.CASE_ID, :ASS.EXPECTED_VER, v_nv);
          :ASS.EXPECTED_VER := v_nv; jf_common.set_dirty('Y');
          jf_common.set_status('Prosecution work started v' || TO_CHAR(v_nv) || ' (uncommitted).');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END;
        """,
    )
    push_button(
        a, "BTN_REASSESS", "Reassess", MAIN_X + 334, 514, w=116, role="SECONDARY",
        code="""
        DECLARE v_av NUMBER; v_nv NUMBER;
        BEGIN
          jf_api.jf_crown_api.initiate_reassessment(:ASS.CASE_ID, :ASS.EXPECTED_VER, :ASS.REASON_TEXT, v_av, v_nv);
          :ASS.AVER_ID := v_av; :ASS.EXPECTED_VER := v_nv; jf_common.set_dirty('Y');
          jf_common.set_status('Reassessment initiated: aver=' || TO_CHAR(v_av) || ' v' || TO_CHAR(v_nv) || '.');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END;
        """,
    )
    push_button(
        a, "BTN_CLOSE_PROS", "Close Prosecution", MAIN_X + 458, 514, w=150, role="SECONDARY",
        code="""
        DECLARE v_nv NUMBER;
        BEGIN
          jf_api.jf_crown_api.close_prosecution(:ASS.CASE_ID, :ASS.EXPECTED_VER, :ASS.REASON_TEXT, v_nv);
          :ASS.EXPECTED_VER := v_nv; jf_common.set_dirty('Y');
          jf_common.set_status('Prosecution closed v' || TO_CHAR(v_nv) || ' (uncommitted).');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END;
        """,
    )

    push_button(a, "BTN_DISCARD", "Discard (Rollback)", 1018, 592, w=168, role="SECONDARY", code="do_discard;")
    push_button(ctl, "BTN_PRIMARY", "Save (Commit)", 1198, 592, w=178, role="PRIMARY",
                BackColor=C_TEAL, ForegroundColor=C_WHITE, code="do_save;")

    program_unit(form, "LOAD_ASSESSMENT", """
        PROCEDURE load_assessment IS
          v_corr VARCHAR2(80); v_ast VARCHAR2(40); v_pst VARCHAR2(40);
          v_tier VARCHAR2(20); v_notes VARCHAR2(400); v_ver NUMBER;
        BEGIN
          jf_api.jf_crown_api.get_assessment_view(:ASS.CASE_ID, v_corr, v_ast, v_pst, v_tier, v_notes, v_ver);
          :ASS.CORR_ID := v_corr; :ASS.ASTATUS := v_ast; :ASS.PSTATUS := v_pst;
          :ASS.TIER := v_tier; :ASS.NOTES := v_notes; :ASS.EXPECTED_VER := v_ver;
          :CTL.STATUS_PILL := NVL(v_ast, 'Loaded');
          jf_common.set_status('Loaded assessment view for ' || NVL(v_corr, '?') || ' v' || TO_CHAR(NVL(v_ver,0)));
        EXCEPTION
          WHEN OTHERS THEN
            :ASS.NOTES := NULL; :ASS.ASTATUS := NULL; :ASS.PSTATUS := NULL;
            :CTL.STATUS_PILL := 'Access denied';
            jf_common.set_status(jf_common.safe_error_message(SQLERRM));
        END load_assessment;
        """)
    program_unit(form, "DO_SAVE", """
        PROCEDURE do_save IS
        BEGIN
          FORMS_DDL('COMMIT');
          IF FORM_SUCCESS THEN
            jf_common.set_dirty('N');
            :CTL.STATUS_PILL := 'Saved';
            jf_common.set_status('Assessment changes committed.');
          ELSE
            jf_common.set_status('Commit failed.');
          END IF;
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END do_save;
        """)
    program_unit(form, "DO_DISCARD", """
        PROCEDURE do_discard IS
        BEGIN
          FORMS_DDL('ROLLBACK');
          jf_common.set_dirty('N');
          :CTL.STATUS_PILL := 'Rolled back';
          jf_common.set_status('Uncommitted changes discarded.');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END do_discard;
        """)

    trigger(form, "WHEN-NEW-FORM-INSTANCE", """
        BEGIN
          DEFAULT_VALUE(NVL(:PARAMETER.UI_TRACE, 'N'), 'GLOBAL.JF_UI_TRACE');
          GO_BLOCK('ASS');
          jf_common.start_shell('Assessment', 'CROWN_ASSESS');
          :CTL.STATUS_PILL := 'P3/P4 scoped';
        END;
        """)
    default_menu_triggers(form, refresh_code="load_assessment;", save_code="do_save;", discard_code="do_discard;")
    finish_shell(form, "JusticeFlow - Assessment", theme_vas)
    return module


# ---------------------------------------------------------------------------
# 8. JF_REVIEW - Crown Supervisor Review & Release
# ---------------------------------------------------------------------------

def build_review_form(theme_vas: List[ET.Element]) -> ET.Element:
    module, form, ctl = make_shell(
        "JF_REVIEW",
        "JusticeFlow - Review",
        "Workspaces / Review",
        "Supervisor review and release",
        "Approve or return exact assessment versions, approve snapshots, release instruments, reassign",
        nav_index=7,
    )
    cv = ensure_canvas(form)
    card_rect(cv, "R_REV_TOP", MAIN_X, 146, MAIN_W, 206)
    static_text(cv, "T_REV_TOP", "Assessment version review and exact snapshot approval", MAIN_X + 18, 158, size=1250)
    card_rect(cv, "R_REV_BOT", MAIN_X, 368, MAIN_W, 204)
    static_text(cv, "T_REV_BOT", "Instrument release, reassignment and reopen approval", MAIN_X + 18, 380, size=1250)

    r = el(form, "Block", Name="REV", DatabaseBlock="false", RecordsDisplayCount="1")
    text_item(r, "CASE_ID", MAIN_X + 18, 198, 100, "Case ID", length=12, dtype="Number")
    text_item(r, "AVER_ID", MAIN_X + 128, 198, 100, "Aver ID", length=12, dtype="Number")
    text_item(r, "SREV_ID", MAIN_X + 238, 198, 100, "Srev ID", length=12, dtype="Number")
    text_item(r, "RELEASE_ID", MAIN_X + 348, 198, 100, "Release ID", length=12, dtype="Number")
    display_item(r, "SNAPSHOT_HASH", MAIN_X + 458, 198, 674, prompt="Snapshot Hash (SHA-256)",
                 length=128, BackColor=C_WHITE, Bevel="Lowered")
    text_item(r, "REVIEW_COMMENT", MAIN_X + 18, 250, 760, "Review / Return Comment", length=300)
    push_button(
        r, "BTN_APPROVE", "Approve Version", MAIN_X + 790, 248, w=164, role="PRIMARY",
        code="""
        DECLARE v_sr NUMBER;
        BEGIN
          jf_api.jf_review_api.approve_decision_version(:REV.AVER_ID, :REV.REVIEW_COMMENT, v_sr);
          :REV.SREV_ID := v_sr; jf_common.set_dirty('Y');
          jf_common.set_status('Approved version: srev_id=' || TO_CHAR(v_sr) || ' (uncommitted).');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END;
        """,
    )
    push_button(
        r, "BTN_RETURN", "Return Revision", MAIN_X + 964, 248, w=168, role="SECONDARY",
        code="""
        DECLARE v_sr NUMBER;
        BEGIN
          jf_api.jf_review_api.return_for_revision(:REV.AVER_ID, :REV.REVIEW_COMMENT, v_sr);
          :REV.SREV_ID := v_sr; jf_common.set_dirty('Y');
          jf_common.set_status('Returned for revision: srev_id=' || TO_CHAR(v_sr) || ' (uncommitted).');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END;
        """,
    )
    push_button(
        r, "BTN_SNAPSHOT", "Approve Exact Snapshot", MAIN_X + 18, 298, w=210, role="PRIMARY",
        code="""
        DECLARE v_rid NUMBER; v_hash VARCHAR2(128);
        BEGIN
          jf_api.jf_review_api.approve_exact_snapshot(:REV.CASE_ID, :REV.AVER_ID, :REV.SREV_ID, v_rid, v_hash);
          :REV.RELEASE_ID := v_rid; :REV.SNAPSHOT_HASH := v_hash; jf_common.set_dirty('Y');
          jf_common.set_status('Exact snapshot approved: release_id=' || TO_CHAR(v_rid) || ' (uncommitted).');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END;
        """,
    )

    text_item(r, "INSTRUMENT_REF", MAIN_X + 18, 422, 220, "Instrument Ref", length=80)
    text_item(r, "IDEMP_KEY", MAIN_X + 248, 422, 240, "Idempotency Key", length=100)
    text_item(r, "OLD_COUNSEL", MAIN_X + 498, 422, 120, "Old Counsel PID", length=12, dtype="Number")
    text_item(r, "NEW_COUNSEL", MAIN_X + 628, 422, 120, "New Counsel PID", length=12, dtype="Number")
    text_item(r, "EXPECTED_VER", MAIN_X + 758, 422, 100, "Expected Ver", length=10, dtype="Number", InitializeValue="1")
    text_item(r, "REASON_TEXT", MAIN_X + 18, 472, 1114, "Reassign / Reopen Reason", length=300)

    push_button(
        r, "BTN_RELEASE", "Confirm Release", MAIN_X + 18, 520, w=200, role="PRIMARY",
        code="""
        DECLARE v_ev NUMBER;
        BEGIN
          jf_api.jf_review_api.confirm_instrument_and_release(:REV.RELEASE_ID, :REV.INSTRUMENT_REF, :REV.IDEMP_KEY, v_ev);
          jf_common.set_dirty('Y');
          jf_common.set_status('Instrument confirmed and released: event=' || TO_CHAR(v_ev) || ' (uncommitted).');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END;
        """,
    )
    push_button(
        r, "BTN_REASSIGN", "Reassign Case", MAIN_X + 260, 520, w=150, role="SECONDARY",
        code="""
        BEGIN
          jf_api.jf_review_api.reassign_case(:REV.CASE_ID, :REV.OLD_COUNSEL, :REV.NEW_COUNSEL, :REV.REASON_TEXT);
          jf_common.set_dirty('Y');
          jf_common.set_status('Case reassigned (uncommitted).');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END;
        """,
    )
    push_button(
        r, "BTN_REOPEN", "Approve Reopen", MAIN_X + 422, 520, w=156, role="SECONDARY",
        code="""
        DECLARE v_nv NUMBER;
        BEGIN
          jf_api.jf_review_api.approve_reopen(:REV.CASE_ID, :REV.EXPECTED_VER, :REV.REASON_TEXT, v_nv);
          :REV.EXPECTED_VER := v_nv; jf_common.set_dirty('Y');
          jf_common.set_status('Reopen approved v' || TO_CHAR(v_nv) || ' (uncommitted).');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END;
        """,
    )

    push_button(r, "BTN_DISCARD", "Discard (Rollback)", 1018, 592, w=168, role="SECONDARY", code="do_discard;")
    push_button(ctl, "BTN_PRIMARY", "Save (Commit)", 1198, 592, w=178, role="PRIMARY",
                BackColor=C_TEAL, ForegroundColor=C_WHITE, code="do_save;")

    program_unit(form, "DO_SAVE", """
        PROCEDURE do_save IS
        BEGIN
          FORMS_DDL('COMMIT');
          IF FORM_SUCCESS THEN
            jf_common.set_dirty('N');
            :CTL.STATUS_PILL := 'Saved';
            jf_common.set_status('Review changes committed.');
          ELSE
            jf_common.set_status('Commit failed.');
          END IF;
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END do_save;
        """)
    program_unit(form, "DO_DISCARD", """
        PROCEDURE do_discard IS
        BEGIN
          FORMS_DDL('ROLLBACK');
          jf_common.set_dirty('N');
          :CTL.STATUS_PILL := 'Rolled back';
          jf_common.set_status('Uncommitted changes discarded.');
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(jf_common.safe_error_message(SQLERRM)); END do_discard;
        """)

    trigger(form, "WHEN-NEW-FORM-INSTANCE", """
        BEGIN
          DEFAULT_VALUE(NVL(:PARAMETER.UI_TRACE, 'N'), 'GLOBAL.JF_UI_TRACE');
          GO_BLOCK('REV');
          jf_common.start_shell('Review', 'CROWN_REVIEW');
          :CTL.STATUS_PILL := 'Supervisor review';
        END;
        """)
    default_menu_triggers(form, save_code="do_save;", discard_code="do_discard;")
    finish_shell(form, "JusticeFlow - Review", theme_vas)
    return module


def write_xml(module: ET.Element, path: Path) -> None:
    # One shared pass fixes recurring layout defects for every form (colours, headings, width, tables).
    from w6_finalize import finalize
    finalize(module)
    ET.indent(module, space="  ")
    data = '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(module, encoding="unicode") + "\n"
    # Guarantee pure ASCII output for WE8ISO8859P1 Forms rendering
    data.encode("ascii")
    path.write_text(data, encoding="ascii")
    print(f"OK    {path}")


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Generate the JusticeFlow Wave 5 Forms XML suite.")
    ap.add_argument("--theme", required=True, help="bcds_theme_olb.xml")
    ap.add_argument("--out", required=True, help="Output directory (outside repository)")
    args = ap.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    vas = theme_visual_attributes(Path(args.theme))

    write_xml(build_menu(), out / "jf_menu_mmb.xml")
    write_xml(build_home_form(vas), out / "jf_home_fmb.xml")
    write_xml(build_queue_form(vas), out / "jf_queue_fmb.xml")
    write_xml(build_case_form(vas), out / "jf_case_fmb.xml")
    write_xml(build_police_form(vas), out / "jf_police_report_fmb.xml")
    write_xml(build_intake_form(vas), out / "jf_intake_fmb.xml")
    write_xml(build_assessment_form(vas), out / "jf_assessment_fmb.xml")
    write_xml(build_review_form(vas), out / "jf_review_fmb.xml")
    return 0


if __name__ == "__main__":
    sys.exit(main())
