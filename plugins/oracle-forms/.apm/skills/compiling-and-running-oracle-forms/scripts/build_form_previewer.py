#!/usr/bin/env python3
"""
build_form_previewer.py (CLI)
=====================================

Purpose:
    Generate a form previewer for one application: a small picker form whose List of Values holds every compiled form, and a
    copy of the application's menu with one extra menu that opens it. The user picks a form and it opens as the signed-in user.
    Design and guardrails: docs/plans/12-ROLE-IMPERSONATION-AND-FORM-LAUNCHER-SPEC.md.

Layer: Tooling / Skill Script (compiling-and-running-oracle-forms)

Usage Examples:
    python3 build_form_previewer.py --compiled-dir <forms_apps>/<app> --xml-dir <source> --menu-xml <stage>/<menu>_mmb.xml \\
        --out-dir <OFW_WORK_DIR>/build-preview/stage --allow-connect DEVDB
    python3 build_form_previewer.py ... --titles titles.json --exclude 'logon*' --call 'dialog*' \\
        --open-routine GoForm.Do --call-routine CallForm.Do

Supported Object Types:
    - Form (.fmb as XML) and menu (.mmb as XML) sources; convert them with XML2Forms, compile with frmcmp_batch.

CLI Arguments:
    --compiled-dir    Folder with the compiled .fmx files: only these are listed.
    --xml-dir         Folder with <form>_fmb.xml exports (title, menu, class). Optional per form.
    --menu-xml        Menu module XML to copy. Nothing in it is changed; one menu is added.
    --out-dir         External output folder. Refused inside the repository.
    --allow-connect   Connect string the previewer runs on (repeatable). Anything else is refused.
    --titles          JSON: {"MODULE": "title"} or a list of {"OBJECT_ID", "OBJECT_TITLE"}.
    --exclude/--call  Name patterns to leave out / to open with CALL_FORM by default (repeatable).
    --open-routine    Application routine used instead of OPEN_FORM, called (form, ACTIVATE, SESSION|NO_SESSION).
    --call-routine    Application routine used instead of CALL_FORM, called (form, NO_HIDE, NO_REPLACE, [NO_]QUERY_ONLY).
    --diagnostics     JSON with read-only one-column queries and globals for the user diagnosis page.
    --menu-label      Label of the added menu (default: Test).

Input Files:
    - <form>.fmx, <form>_fmb.xml, <menu>_mmb.xml, optional titles JSON

Output:
    - <out-dir>/ofw_form_previewer_fmb.xml, <out-dir>/<menu>_mmb.xml, <out-dir>/form_catalog.csv

Key Functions:
    - plain, globals_read, params_read, load_diagnostics, literal, diagnosis_unit, mode_help_unit, build_catalog, load_titles, matches, attr, connect_list, picker_xml, menu_code, add_menu, inside_repo, parse_cli_args, main

Script Dependencies:
    - Python 3.8+ standard library

Consumed by:
    - Developers and testers; the generated files are compiled by compile_form.py
"""

import argparse
import csv
import fnmatch
import html
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Tuple
from xml.sax.saxutils import escape

PICKER = "ofw_form_previewer"
MENU_NAME = "OFW_TEST_MENU"
NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,29}$")
# (value, label, when to use it) of the open modes, in list order.
MODES = [
    ("AUTO", "Usual way for this form", "Best first choice. Opens the form the way the application normally does: as a dialog if its code only "
     "ever calls it, otherwise in a new session."),
    ("SESSION", "Open in a new session", "Its own database session. Saving or undoing here does not touch the form you came from. The form must "
     "switch on its own roles; most do."),
    ("NO_SESSION", "Open in the same session", "Shares your transaction. Saving here also saves pending changes in the form you came from. Use it "
     "when the form must see unsaved work."),
    ("CALL", "Call as a dialog", "Opens on top and must be closed before you can go back. Use it for pop-ups and forms that expect another form "
     "to have called them."),
    ("CALL_QUERY", "Call, query only", "A dialog whose blocks cannot insert, update or delete. Safest for looking around. Code inside the form "
     "can still write."),
]
# Used when no diagnostics file is given: works on any Oracle database.
DIAGNOSTICS = {
    "sections": [
        {"title": "Session", "sql": "select 'User ' || user || '   database ' || sys_context('USERENV','DB_NAME') line from dual"},
        {"title": "Roles switched on in this session", "sql": "select role line from session_roles order by role"},
        {"title": "Roles granted but not switched on",
         "sql": "select granted_role line from user_role_privs where granted_role not in (select role from session_roles) order by 1"},
    ],
    "globals": [],
}


def matches(name: str, patterns: List[str]) -> bool:
    """True when the name matches one of the shell-style patterns (case-insensitive)."""
    return any(fnmatch.fnmatch(name.lower(), p.lower()) for p in patterns)


def load_titles(path: str) -> Dict[str, str]:
    """Titles by upper-case module name from a JSON map or an inventory list."""
    if not path:
        return {}
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        return {k.upper(): str(v) for k, v in data.items() if isinstance(v, str)}
    return {str(d.get("OBJECT_ID", "")).upper(): str(d.get("OBJECT_TITLE") or "") for d in data}


def plain(text: str) -> str:
    """One line of ASCII: a module character set without the character would show "?" instead."""
    for ch, sub in (("\x91", "'"), ("\x92", "'"), ("\u2018", "'"), ("\u2019", "'"), ("\x96", "-"), ("\u2013", "-")):
        text = text.replace(ch, sub)
    return re.sub(r"\s+", " ", text.encode("ascii", "ignore").decode()).strip()


def globals_read(xml: str) -> str:
    """Comma-separated :GLOBAL names the form's code uses (they must exist, or Forms raises FRM-40815); "-" for none."""
    code = html.unescape(html.unescape(xml))
    names = sorted({m.upper() for m in re.findall(r":global\.([A-Za-z][\w$#]{0,55})", code, re.I)})
    while len(",".join(names)) > 1990:
        names.pop()
    return ",".join(names) or "-"


def params_read(xml: str) -> str:
    """Module parameters the form declares and its code reads; "-" for none."""
    used = {m.upper() for m in re.findall(r":parameter\.([A-Za-z][\w$#]*)", html.unescape(html.unescape(xml)), re.I)}
    names = [n for n in re.findall(r'<ModuleParameter\b[^>]*\bName="([^"]+)"', xml) if n.upper() in used]
    return ", ".join(sorted(set(names)))[:400] or "-"


def load_diagnostics(path: str) -> dict:
    """Diagnosis sections (one-column read-only queries) and the globals to show. Refuses anything that could hold a secret."""
    data = json.loads(Path(path).read_text(encoding="utf-8")) if path else DIAGNOSTICS
    for sec in data.get("sections", []):
        sql = sec["sql"].strip()
        if not re.match(r"(?is)^select\b", sql) or ";" in sql or re.search(r"(?i)\b(passw|for\s+update)", sql):
            raise ValueError(f"not a plain query: {sec['title']}")
        if len(sql) > 1900:
            raise ValueError(f"query too long: {sec['title']}")
    for g in data.get("globals", []):
        if not re.match(r"^[A-Z][A-Z0-9_]{0,55}$", g) or re.search(r"KEY|PASS|PWD|SECRET|TOKEN", g):
            raise ValueError(f"global not allowed: {g}")
    return data


def literal(text: str) -> str:
    """PL/SQL string literal."""
    return "'" + text.replace("'", "''") + "'"


def diagnosis_unit(diag: dict) -> str:
    """Procedure that fills the diagnosis text."""
    calls = "\n".join(f"  section({literal(s['title'])}, {literal(s['sql'])});" for s in diag.get("sections", []))
    shown = "\n".join(f"  global_value('{g}');" for g in diag.get("globals", []))
    head = "  add('== Application context (globals) ==');\n" if shown else ""
    return f"""PROCEDURE SHOW_DIAGNOSIS IS
  txt VARCHAR2(32000);
  PROCEDURE add(p IN VARCHAR2) IS
  BEGIN
    IF NVL(LENGTH(txt), 0) + NVL(LENGTH(p), 0) < 31900 THEN
      txt := txt || p || CHR(10);
    END IF;
  END;
  PROCEDURE section(p_title IN VARCHAR2, p_sql IN VARCHAR2) IS
    g RECORDGROUP;
    n NUMBER;
  BEGIN
    add('== ' || p_title || ' ==');
    g := FIND_GROUP('RG_DIAG');
    IF NOT ID_NULL(g) THEN
      DELETE_GROUP(g);
    END IF;
    g := CREATE_GROUP_FROM_QUERY('RG_DIAG', p_sql);
    IF ID_NULL(g) THEN
      add('  (not available to this user)');
    ELSE
      n := POPULATE_GROUP(g);
      IF n = 0 THEN
        FOR k IN 1 .. GET_GROUP_ROW_COUNT(g) LOOP
          add('  ' || GET_GROUP_CHAR_CELL('RG_DIAG.LINE', k));
        END LOOP;
      ELSIF n = 1403 THEN
        add('  (none)');
      ELSE
        add('  (not available to this user: ORA-' || TO_CHAR(ABS(n)) || ')');
      END IF;
    END IF;
    add(NULL);
  END;
  PROCEDURE global_value(p IN VARCHAR2) IS
  BEGIN
    DEFAULT_VALUE('', 'GLOBAL.' || p);
    add('  ' || RPAD(p, 36) || NVL(NAME_IN('GLOBAL.' || p), '-'));
  END;
BEGIN
  :SYSTEM.MESSAGE_LEVEL := '25';
{calls}
{head}{shown}
  :SYSTEM.MESSAGE_LEVEL := '0';
  :DIAG.TXT := txt;
  GO_ITEM('DIAG.BTN_BACK');
END;"""


def mode_help_unit() -> str:
    """Procedure that explains the chosen open mode."""
    cases = "\n  ELSIF ".join(f":CTL.OPEN_MODE = '{v}' THEN\n    :CTL.MODE_HELP := {literal(h)};" for v, _, h in MODES)
    return f"PROCEDURE SHOW_MODE_HELP IS\nBEGIN\n  IF {cases}\n  END IF;\nEND;"


def build_catalog(compiled: Path, xml_dir: Path, titles: Dict[str, str], exclude: List[str], call: List[str]) -> List[Tuple[str, ...]]:
    """(module, title, mode, globals, parameters) of every compiled form that is not excluded, sorted by module."""
    rows = {}
    exports = {p.name.lower(): p for p in xml_dir.glob("*_fmb.xml")} if xml_dir else {}
    for fmx in compiled.iterdir():
        module = fmx.stem.lower()
        if fmx.suffix.lower() != ".fmx" or fmx.is_symlink() or not NAME_RE.match(module) or matches(module, exclude + [PICKER]):
            continue
        title = titles.get(module.upper(), "")
        export = exports.get(f"{module}_fmb.xml")
        head, used, params = "", "-", "-"
        if export:
            text = export.read_text(encoding="utf-8", errors="replace")
            used = globals_read(text)
            params = params_read(text)
            m = re.search(r"<FormModule\b[^>]*>", text)
            head = m.group(0) if m else ""
        if not title:
            m = re.search(r'\bTitle="([^"]*)"', head)
            title = m.group(1) if m else ""
        cls = re.search(r'\bParentName="([^"]*)"', head)
        is_call = matches(module, call) or (cls and "CALL" in cls.group(1).upper())
        rows[module] = (module, plain(title), "CALL" if is_call else "SESSION", used, params)
    return [rows[k] for k in sorted(rows)]


def attr(text: str) -> str:
    """Text as an XML attribute value."""
    return escape(text, {'"': "&quot;", "\n": "&#10;"})


def connect_list(allowed: List[str]) -> str:
    """Allowed connect strings as a PL/SQL IN list."""
    for a in allowed:
        if not re.match(r"^[A-Za-z0-9_.]+$", a):
            raise ValueError(f"not a plain connect string: {a}")
    return ", ".join(f"'{a.upper()}'" for a in allowed)


def picker_xml(rows: List[Tuple[str, ...]], allowed: List[str], diag: dict) -> str:
    """The picker form: one field with a List of Values, a mode list, Open and Cancel."""
    shown = [f"{m.upper()} - {t.upper()}"[:120] if t else m.upper() for m, t, *_ in rows]

    def column(name: str, values: List[str], length: int) -> str:
        cells = "".join(f'<RecordGroupColumnRow Index="{i}" Value="{attr(v)}"/>\n        ' for i, v in enumerate(values, 1))
        return (f'<RecordGroupColumn Name="{name}" ColumnDataType="Character" MaximumLength="{length}" '
                f'ColumnValuesCount="{len(values)}">\n        {cells.rstrip()}\n      </RecordGroupColumn>')

    startup = attr(
        f"BEGIN\n  IF UPPER(NVL(GET_APPLICATION_PROPERTY(CONNECT_STRING), '?')) NOT IN ({connect_list(allowed)}) THEN\n"
        "    MESSAGE('The form previewer does not run on this database.');\n    MESSAGE(' ');\n    EXIT_FORM(NO_VALIDATE);\n"
        "  ELSE\n    DEFAULT_VALUE('', 'GLOBAL.OFW_PV_START');\n    SHOW_MODE_HELP;\n"
        "    IF NAME_IN('GLOBAL.OFW_PV_START') = 'DIAG' THEN\n      SHOW_DIAGNOSIS;\n    END IF;\n  END IF;\nEND;")
    pick = attr("""DECLARE
  r NUMBER := 0;
  i NUMBER;
  names VARCHAR2(2000);
  g VARCHAR2(64);
BEGIN
  IF :CTL.PICK IS NULL THEN
    MESSAGE('Choose a form first. Type part of its name and press Tab.');
    GO_ITEM('CTL.PICK');
    RAISE FORM_TRIGGER_FAILURE;
  END IF;
  FOR k IN 1 .. GET_GROUP_ROW_COUNT('RG_FORMS') LOOP
    IF GET_GROUP_CHAR_CELL('RG_FORMS.DISPLAY', k) = :CTL.PICK THEN
      r := k;
      EXIT;
    END IF;
  END LOOP;
  IF r = 0 THEN
    MESSAGE('That form is not in the list. Use List... to choose one.');
    GO_ITEM('CTL.PICK');
    RAISE FORM_TRIGGER_FAILURE;
  END IF;
  names := GET_GROUP_CHAR_CELL('RG_FORMS.GLOBALS', r) || ',';
  LOOP
    i := INSTR(names, ',');
    EXIT WHEN NVL(i, 0) = 0;
    g := SUBSTR(names, 1, i - 1);
    names := SUBSTR(names, i + 1);
    IF g IS NOT NULL AND g <> '-' THEN
      DEFAULT_VALUE('', 'GLOBAL.' || g);
    END IF;
  END LOOP;
  COPY(GET_GROUP_CHAR_CELL('RG_FORMS.MODULE', r), 'GLOBAL.OFW_PV_FORM');
  IF :CTL.OPEN_MODE = 'AUTO' THEN
    COPY(GET_GROUP_CHAR_CELL('RG_FORMS.OPEN_MODE', r), 'GLOBAL.OFW_PV_MODE');
  ELSE
    COPY(:CTL.OPEN_MODE, 'GLOBAL.OFW_PV_MODE');
  END IF;
  EXIT_FORM(NO_VALIDATE);
END;""")
    cancel = attr("BEGIN\n  COPY('', 'GLOBAL.OFW_PV_FORM');\n  EXIT_FORM(NO_VALIDATE);\nEND;")
    info = attr("""BEGIN
  :CTL.FORM_INFO := NULL;
  FOR k IN 1 .. GET_GROUP_ROW_COUNT('RG_FORMS') LOOP
    IF GET_GROUP_CHAR_CELL('RG_FORMS.DISPLAY', k) = :CTL.PICK THEN
      IF GET_GROUP_CHAR_CELL('RG_FORMS.OPEN_MODE', k) = 'CALL' THEN
        :CTL.FORM_INFO := 'Usual way: dialog.';
      ELSE
        :CTL.FORM_INFO := 'Usual way: new session.';
      END IF;
      IF GET_GROUP_CHAR_CELL('RG_FORMS.PARAMS', k) <> '-' THEN
        :CTL.FORM_INFO := :CTL.FORM_INFO || ' May open empty or complain: it reads the parameters ' || GET_GROUP_CHAR_CELL('RG_FORMS.PARAMS', k) || '.';
      ELSE
        :CTL.FORM_INFO := :CTL.FORM_INFO || ' Reads no parameters.';
      END IF;
      EXIT;
    END IF;
  END LOOP;
END;""")
    back = attr("BEGIN\n  IF NAME_IN('GLOBAL.OFW_PV_START') = 'DIAG' THEN\n    COPY('', 'GLOBAL.OFW_PV_FORM');\n    EXIT_FORM(NO_VALIDATE);\n"
                "  ELSE\n    GO_ITEM('CTL.PICK');\n  END IF;\nEND;")
    listv = attr("BEGIN\n  GO_ITEM('CTL.PICK');\n  LIST_VALUES;\nEND;")
    modes = "\n        ".join(f'<ListItemElement Index="{i}" Name="{attr(lbl)}" Value="{v}"/>' for i, (v, lbl, _) in enumerate(MODES, 1))
    look = 'FontName="Arial" FontSize="900" FontStyle="Plain" FontWeight="Medium" ForegroundColor="r0g0b0"'
    prompt = 'PromptFontName="Arial" PromptFontSize="900" PromptFontWeight="Bold" PromptForegroundColor="r0g0b0" PromptAttachmentOffset="6"'
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<Module version="141020000" xmlns="http://xmlns.oracle.com/Forms">
  <FormModule Name="{PICKER.upper()}" Title="Preview a Form" ConsoleWindow="WIN_PICK" MenuModule="" FirstNavigationBlockName="CTL">
    <Coordinate CharacterCellWidth="8" CharacterCellHeight="16" CoordinateSystem="Real" RealUnit="Pixel" DefaultFontScaling="false"/>
    <Block Name="CTL" DatabaseBlock="false" RecordsDisplayCount="1">
      <Item Name="PICK" ItemType="Text Item" DataType="Char" MaximumLength="120" CanvasName="CV_PICK" Prompt="Form" Hint="Type part of the form name and press Tab, or F9 for the list" AutoHint="true" CaseRestriction="Upper" LovName="LOV_FORMS" ValidateFromList="true" XPosition="90" YPosition="24" Width="440" Height="26" DatabaseItem="false" BackColor="r100g100b100" {look} {prompt}>
        <Trigger Name="WHEN-VALIDATE-ITEM" TriggerText="{info}"/>
      </Item>
      <Item Name="BTN_LIST" ItemType="Push Button" CanvasName="CV_PICK" Label="List..." XPosition="538" YPosition="24" Width="72" Height="26" KeyboardNavigable="false" MouseNavigate="false" DatabaseItem="false" {look}>
        <Trigger Name="WHEN-BUTTON-PRESSED" TriggerText="{listv}"/>
      </Item>
      <Item Name="OPEN_MODE" ItemType="List Item" ListStyle="Poplist" DataType="Char" MaximumLength="20" InitializeValue="AUTO" Required="true" CanvasName="CV_PICK" Prompt="Open" XPosition="90" YPosition="62" Width="260" Height="28" DatabaseItem="false" BackColor="r100g100b100" {look} {prompt}>
        {modes}
        <Trigger Name="WHEN-LIST-CHANGED" TriggerText="SHOW_MODE_HELP;"/>
      </Item>
      <Item Name="MODE_HELP" ItemType="Text Item" DataType="Char" MaximumLength="400" MultiLine="true" WrapStyle="Word" CanvasName="CV_PICK" XPosition="90" YPosition="98" Width="640" Height="62" KeyboardNavigable="false" InsertAllowed="false" UpdateAllowed="false" DatabaseItem="false" Bevel="None" BackColor="r75g75b75" {look}/>
      <Item Name="FORM_INFO" ItemType="Text Item" DataType="Char" MaximumLength="600" MultiLine="true" WrapStyle="Word" CanvasName="CV_PICK" XPosition="90" YPosition="168" Width="640" Height="82" KeyboardNavigable="false" InsertAllowed="false" UpdateAllowed="false" DatabaseItem="false" Bevel="None" BackColor="r75g75b75" {look}/>
      <Item Name="BTN_OPEN" ItemType="Push Button" CanvasName="CV_PICK" Label="Open" DefaultButton="true" XPosition="90" YPosition="330" Width="100" Height="28" DatabaseItem="false" {look}>
        <Trigger Name="WHEN-BUTTON-PRESSED" TriggerText="{pick}"/>
      </Item>
      <Item Name="BTN_CANCEL" ItemType="Push Button" CanvasName="CV_PICK" Label="Cancel" MouseNavigate="false" XPosition="204" YPosition="330" Width="100" Height="28" DatabaseItem="false" {look}>
        <Trigger Name="WHEN-BUTTON-PRESSED" TriggerText="{cancel}"/>
      </Item>
      <Item Name="BTN_WHO" ItemType="Push Button" CanvasName="CV_PICK" Label="User Diagnosis..." MouseNavigate="false" XPosition="590" YPosition="330" Width="140" Height="28" DatabaseItem="false" {look}>
        <Trigger Name="WHEN-BUTTON-PRESSED" TriggerText="SHOW_DIAGNOSIS;"/>
      </Item>
      <Item Name="NOTE1" ItemType="Display Item" DataType="Char" MaximumLength="120" InitializeValue="Shows what your roles allow, not what you can reach." CanvasName="CV_PICK" XPosition="90" YPosition="262" Width="640" Height="22" DatabaseItem="false" Bevel="None" BackColor="r75g75b75" FontName="Arial" FontSize="900" FontStyle="Plain" FontWeight="Bold" ForegroundColor="r75g0b0"/>
      <Item Name="NOTE2" ItemType="Display Item" DataType="Char" MaximumLength="120" InitializeValue="Saves change real data." CanvasName="CV_PICK" XPosition="90" YPosition="288" Width="640" Height="22" DatabaseItem="false" Bevel="None" BackColor="r75g75b75" FontName="Arial" FontSize="900" FontStyle="Plain" FontWeight="Bold" ForegroundColor="r75g0b0"/>
    </Block>
    <Block Name="DIAG" DatabaseBlock="false" RecordsDisplayCount="1">
      <Item Name="TXT" ItemType="Text Item" DataType="Char" MaximumLength="32000" MultiLine="true" WrapStyle="None" ShowVerticalScrollbar="true" CanvasName="CV_DIAG" XPosition="16" YPosition="16" Width="728" Height="340" InsertAllowed="false" UpdateAllowed="false" DatabaseItem="false" BackColor="r100g100b100" ForegroundColor="r0g0b0" FontName="Courier New" FontSize="900" FontStyle="Plain" FontWeight="Medium"/>
      <Item Name="BTN_BACK" ItemType="Push Button" CanvasName="CV_DIAG" Label="Close" DefaultButton="true" XPosition="16" YPosition="366" Width="100" Height="28" DatabaseItem="false" {look}>
        <Trigger Name="WHEN-BUTTON-PRESSED" TriggerText="{back}"/>
      </Item>
      <Item Name="BTN_REFRESH" ItemType="Push Button" CanvasName="CV_DIAG" Label="Refresh" XPosition="130" YPosition="366" Width="100" Height="28" DatabaseItem="false" {look}>
        <Trigger Name="WHEN-BUTTON-PRESSED" TriggerText="SHOW_DIAGNOSIS;"/>
      </Item>
    </Block>
    <Canvas Name="CV_DIAG" CanvasType="Content" WindowName="WIN_PICK" Width="760" Height="406" ViewportWidth="760" ViewportHeight="406" BackColor="r75g75b75"/>
    <Canvas Name="CV_PICK" CanvasType="Content" WindowName="WIN_PICK" Width="760" Height="406" ViewportWidth="760" ViewportHeight="406" BackColor="r75g75b75"/>
    <LOV Name="LOV_FORMS" RecordGroupName="RG_FORMS" Title="Forms (type to narrow, or use % in Find)" XPosition="40" YPosition="40" Width="520" Height="380" AutoRefresh="false" AutoDisplay="false" AutoSelect="true">
      <LOVColumnMapping Name="DISPLAY" Title="Form" ReturnItem="CTL.PICK" DisplayWidth="480"/>
      <LOVColumnMapping Name="MODULE" DisplayWidth="0"/>
      <LOVColumnMapping Name="OPEN_MODE" DisplayWidth="0"/>
      <LOVColumnMapping Name="GLOBALS" DisplayWidth="0"/>
      <LOVColumnMapping Name="PARAMS" DisplayWidth="0"/>
    </LOV>
    <ProgramUnit Name="SHOW_MODE_HELP" ProgramUnitType="Procedure" ProgramUnitText="{attr(mode_help_unit())}"/>
    <ProgramUnit Name="SHOW_DIAGNOSIS" ProgramUnitType="Procedure" ProgramUnitText="{attr(diagnosis_unit(diag))}"/>
    <RecordGroup Name="RG_FORMS" RecordGroupType="Static">
      {column("DISPLAY", shown, 120)}
      {column("MODULE", [r[0] for r in rows], 30)}
      {column("OPEN_MODE", [r[2] for r in rows], 20)}
      {column("GLOBALS", [r[3] for r in rows], 2000)}
      {column("PARAMS", [r[4] for r in rows], 400)}
    </RecordGroup>
    <Trigger Name="WHEN-NEW-FORM-INSTANCE" TriggerText="{startup}"/>
    <Trigger Name="WHEN-WINDOW-CLOSED" TriggerText="{cancel}"/>
    <Trigger Name="KEY-EXIT" TriggerText="{cancel}"/>
    <Window Name="WIN_PICK" Title="Preview a Form" PrimaryCanvas="CV_PICK" WindowStyle="Dialog" Modal="true" XPosition="80" YPosition="60" Width="760" Height="406" MinimizeAllowed="false" MaximizeAllowed="false" ResizeAllowed="false"/>
  </FormModule>
</Module>
'''


def menu_code(allowed: List[str], open_routine: str, call_routine: str, start: str = "") -> str:
    """PL/SQL of the menu item: run the picker, then open its choice from the current form."""
    open_call = "{0}(f, ACTIVATE, {1});"
    call_call = "{0}(f, NO_HIDE, NO_REPLACE, {1});"
    return f"""DECLARE
  f VARCHAR2(64);
  m VARCHAR2(20);
BEGIN
  IF UPPER(NVL(GET_APPLICATION_PROPERTY(CONNECT_STRING), '?')) NOT IN ({connect_list(allowed)}) THEN
    MESSAGE('The form previewer does not run on this database.');
    RAISE FORM_TRIGGER_FAILURE;
  END IF;
  COPY('', 'GLOBAL.OFW_PV_FORM');
  COPY('SESSION', 'GLOBAL.OFW_PV_MODE');
  COPY('{start}', 'GLOBAL.OFW_PV_START');
  CALL_FORM('{PICKER}', NO_HIDE, NO_REPLACE, NO_QUERY_ONLY);
  IF NOT FORM_SUCCESS THEN
    MESSAGE('The form previewer could not open. Close any dialog form and try again.');
    RAISE FORM_TRIGGER_FAILURE;
  END IF;
  f := NAME_IN('GLOBAL.OFW_PV_FORM');
  m := NAME_IN('GLOBAL.OFW_PV_MODE');
  IF f IS NOT NULL THEN
    IF m = 'CALL' THEN
      {call_call.format(call_routine, "NO_QUERY_ONLY")}
    ELSIF m = 'CALL_QUERY' THEN
      {call_call.format(call_routine, "QUERY_ONLY")}
    ELSIF m = 'NO_SESSION' THEN
      {open_call.format(open_routine, "NO_SESSION")}
    ELSE
      {open_call.format(open_routine, "SESSION")}
    END IF;
    IF FORM_SUCCESS AND m IN ('SESSION', 'NO_SESSION') THEN
      SET_WINDOW_PROPERTY(FORMS_MDI_WINDOW, TITLE, GET_APPLICATION_PROPERTY(USERNAME) || '@'
        || GET_APPLICATION_PROPERTY(CONNECT_STRING) || ' [' || UPPER(f) || ']');
    END IF;
  END IF;
END;"""


def add_menu(xml: str, label: str, items: List[Tuple[str, str, str]]) -> str:
    """The menu XML with one top-level menu added after the last item of its main menu."""
    main = re.search(r'<MenuModule\b[^>]*\bMainMenu="([^"]+)"', xml)
    if not main:
        raise ValueError("the menu module names no MainMenu")
    if MENU_NAME in xml:
        raise ValueError(f"the menu already has {MENU_NAME}")
    start = re.search(rf'<Menu Name="{re.escape(main.group(1))}"[^>]*>', xml)
    if not start:
        raise ValueError(f"menu {main.group(1)} not found")
    end = xml.index("</Menu>", start.end())
    # Forms2XML escapes line ends in PL/SQL attributes twice; keep to the file's own style.
    def body(code: str) -> str:
        return escape(code, {'"': "&quot;"}).replace("&lt;", "&amp;lt;").replace("&gt;", "&amp;gt;").replace("\n", "&amp;#10;")

    item = f'<MenuItem Name="{MENU_NAME}" Label="{attr(label)}" SubMenuName="{MENU_NAME}" CommandType="Menu"/>'
    inner = "".join(f'\n         <MenuItem Name="{n}" Label="{attr(lbl)}" CommandType="PL/SQL" MenuItemCode="{body(c)}"/>' for n, lbl, c in items)
    menu = f'<Menu Name="{MENU_NAME}">{inner}\n      </Menu>'
    return f"{xml[:end]}   {item}\n      </Menu>\n      {menu}{xml[end + len('</Menu>'):]}"


def inside_repo(path: Path) -> bool:
    """True when the path lies in the repository this script belongs to."""
    return any((p / "Cargo.toml").is_file() and (p / "crates").is_dir() for p in [path, *path.parents])


def parse_cli_args(argv: List[str]) -> argparse.Namespace:
    """Command-line arguments."""
    p = argparse.ArgumentParser(description="Generate a form previewer (picker form and menu copy)")
    p.add_argument("--compiled-dir", required=True)
    p.add_argument("--xml-dir", default="")
    p.add_argument("--menu-xml", required=True)
    p.add_argument("--out-dir", required=True)
    p.add_argument("--allow-connect", action="append", required=True)
    p.add_argument("--titles", default="")
    p.add_argument("--exclude", action="append", default=[])
    p.add_argument("--call", action="append", default=[])
    p.add_argument("--open-routine", default="OPEN_FORM")
    p.add_argument("--call-routine", default="CALL_FORM")
    p.add_argument("--diagnostics", default="")
    p.add_argument("--menu-label", default="Test")
    return p.parse_args(argv)


def main(argv: List[str]) -> int:
    """Writes the picker form, the menu copy and the catalog."""
    args = parse_cli_args(argv)
    out = Path(args.out_dir).expanduser().resolve()
    if inside_repo(out):
        print(f"Error: {out} is inside the repository; choose an external folder.", file=sys.stderr)
        return 1
    menu_path = Path(args.menu_xml).expanduser().resolve()
    if menu_path.parent == out:
        print("Error: the output folder holds the menu source; it would be overwritten.", file=sys.stderr)
        return 1
    for routine in (args.open_routine, args.call_routine):
        if not re.match(r"^[A-Za-z][\w$#]*(\.[A-Za-z][\w$#]*)?$", routine):
            print(f"Error: not a routine name: {routine}", file=sys.stderr)
            return 1
    xml_dir = Path(args.xml_dir).expanduser() if args.xml_dir else None
    rows = build_catalog(Path(args.compiled_dir).expanduser(), xml_dir, load_titles(args.titles), args.exclude, args.call)
    if not rows:
        print("Error: no compiled forms found.", file=sys.stderr)
        return 1
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{PICKER}_fmb.xml").write_text(picker_xml(rows, args.allow_connect, load_diagnostics(args.diagnostics)), encoding="utf-8")
    run = (args.allow_connect, args.open_routine, args.call_routine)
    items = [("OFW_PREVIEW", "Preview a Form...", menu_code(*run)), ("OFW_DIAGNOSIS", "User Diagnosis...", menu_code(*run, start="DIAG"))]
    (out / menu_path.name).write_text(add_menu(menu_path.read_text(encoding="utf-8"), args.menu_label, items), encoding="utf-8")
    with open(out / "form_catalog.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["module", "title", "mode", "globals", "parameters"])
        w.writerows(rows)
    untitled = sum(1 for r in rows if not r[1])
    print(f"{len(rows)} forms listed ({untitled} without a title, {sum(1 for r in rows if r[2] == 'CALL')} opened as calls). Wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
