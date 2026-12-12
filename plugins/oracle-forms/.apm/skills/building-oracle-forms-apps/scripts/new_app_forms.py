#!/usr/bin/env python3
"""
new_app_forms.py (CLI)
=====================================

Purpose:
    Writes the Forms XML for a generated app from its model.json (written by new_app.py): <code>_search
    (filter, results list over the item view, Open and New) and <code>_item (header bean, process bar bean,
    the item's fields, one button per lifecycle step that calls the API, and a create panel). The screens are
    presentation only: buttons follow the caller's roles and the item's status, but the API package refuses
    anything not allowed, and its message is shown on the status line. No theme library and no menu: a
    skeleton the agent restyles with the bc-gov-design-system skill.

Layer: Tooling / Skill Script (building-oracle-forms-apps)

Usage Examples:
    python3 new_app_forms.py "$APP/model.json" --out "$OFW_WORK_DIR/demo/src"

CLI Arguments:
    model_json  model.json from new_app.py.
    --out       Folder for the XML (outside the repository).

Output / exit codes:
    <code>_search_fmb.xml and <code>_item_fmb.xml in --out. 0 = written, 2 = bad input.
"""

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Optional

NS = "http://xmlns.oracle.com/Forms"
VERSION = "141020000"
ET.register_namespace("", NS)
W, H, ROW = 1200, 640, 28


def q(tag: str) -> str:
    return f"{{{NS}}}{tag}"


def el(parent: Optional[ET.Element], tag: str, **attrs) -> ET.Element:
    clean = {k: str(v) for k, v in attrs.items() if v is not None}
    return ET.SubElement(parent, q(tag), clean) if parent is not None else ET.Element(q(tag), clean)


def plsql(text: str) -> str:
    lines = text.strip("\n").splitlines()
    pad = min((len(l) - len(l.lstrip()) for l in lines if l.strip()), default=0)
    return "\n".join(l[pad:] for l in lines)


def trigger(parent, name, code):
    el(parent, "Trigger", Name=name, TriggerText=plsql(code))


def unit(form, name, code):
    el(form, "ProgramUnit", Name=name, ProgramUnitType="Procedure", ProgramUnitText=plsql(code))


def label(text: str) -> str:
    return text.replace("_", " ").capitalize()


def item(block, name, x, y, w, prompt=None, dtype="Char", length=100, kind="Text Item", **extra):
    a = dict(ItemType=kind, DataType=dtype, MaximumLength=length, CanvasName="CV", XPosition=x, YPosition=y,
             Width=w, Height=ROW)
    if prompt:
        a.update(Prompt=prompt, PromptAttachmentEdge="Top", PromptAttachmentOffset="4", PromptAlign="Start")
    a.update(extra)
    return el(block, "Item", Name=name, **a)


def button(block, name, text, x, y, w, code):
    b = el(block, "Item", Name=name, ItemType="Push Button", Label=text, CanvasName="CV", XPosition=x,
           YPosition=y, Width=w, Height=34, MouseNavigate="true")
    trigger(b, "WHEN-BUTTON-PRESSED", code)
    return b


def form_shell(name: str, title: str):
    module = el(None, "Module", version=VERSION)
    form = el(module, "FormModule", Name=name, Title=title, ConsoleWindow="WIN")
    el(form, "Coordinate", CharacterCellWidth="8", RealUnit="Pixel", DefaultFontScaling="true",
       CharacterCellHeight="16", CoordinateSystem="Real")
    el(form, "ModuleParameter", Name="UI_TRACE", ParameterDataType="Char", ParameterInitializeValue="N",
       Comment="Test mode: Y writes a UI trace (launch_fsal.py --param otherparams=UI_TRACE=Y)")
    return module, form


def finish(form, title: str) -> None:
    el(form, "Canvas", Name="CV", CanvasType="Content", WindowName="WIN", Width=W, Height=H, ViewportWidth=W,
       ViewportHeight=H)
    el(form, "Window", Name="WIN", Title=title, Width=W, Height=H, PrimaryCanvas="CV")


def header(form, m: Dict, bar: bool) -> None:
    """HDR block: header bean, status line. HDR is first so the bean exists when the form starts."""
    hdr = el(form, "Block", Name="HDR", DatabaseBlock="false", RecordsDisplayCount="1")
    el(hdr, "Item", Name="APP_HEADER", ItemType="Bean Area", ImplementationClass=f"{m['code']}.components.AppHeader",
       CanvasName="CV", XPosition="0", YPosition="0", Width=str(W), Height="56", KeyboardNavigable="false")
    item(hdr, "MSG", 24, H - 56, W - 48, kind="Display Item", Bevel="None", length=300, Height=ROW + 4)


def common(m: Dict) -> List[str]:
    """say shows a message on the status line; with the UI_TRACE parameter it also writes a trace line a test can follow."""
    C = m["code"].upper()
    path = f"/oracle_home_14c/ofw-work/{m['code']}/ui-trace.log"
    trace = f"""
PROCEDURE trace(p_text IN VARCHAR2) IS
  f TEXT_IO.FILE_TYPE;
BEGIN
  IF NAME_IN('GLOBAL.{C}_TRACE') = 'Y' THEN
    f := TEXT_IO.FOPEN('{path}', 'a');
    TEXT_IO.PUT_LINE(f, TO_CHAR(SYSDATE, 'HH24:MI:SS') || ' ' || USER || ' ' || NAME_IN('SYSTEM.CURRENT_FORM') || ' | ' || p_text);
    TEXT_IO.FCLOSE(f);
  END IF;
EXCEPTION WHEN OTHERS THEN
  NULL;
END;"""
    say = """
PROCEDURE say(p_text IN VARCHAR2) IS
  v_msg VARCHAR2(600) := p_text;
BEGIN
  -- Show "RULE-ID: text": first line only, without the ORA-20nnn prefix and the ORA-06512 stack (the trace keeps it all).
  IF INSTR(v_msg, CHR(10)) > 0 THEN
    v_msg := SUBSTR(v_msg, 1, INSTR(v_msg, CHR(10)) - 1);
  END IF;
  IF SUBSTR(v_msg, 1, 6) = 'ORA-20' AND SUBSTR(v_msg, 10, 2) = ': ' THEN
    v_msg := SUBSTR(v_msg, 12);
  END IF;
  COPY(SUBSTR(v_msg, 1, 300), 'HDR.MSG');
  trace(CASE WHEN p_text LIKE 'ORA-%' THEN 'DANGER: ' ELSE '' END || p_text);
END;"""
    return [trace, say]


def has_role_unit(m: Dict) -> str:
    return f"""
FUNCTION has_role(p_role IN VARCHAR2) RETURN BOOLEAN IS
  v_n NUMBER;
BEGIN
  SELECT COUNT(*) INTO v_n FROM {m['owner']}.{m['code']}_my_roles_v WHERE role_code = p_role;
  RETURN v_n > 0;
END;"""


def start_unit(m: Dict, title: str) -> str:
    return f"""
PROCEDURE start_form IS
  v_roles VARCHAR2(200);
BEGIN
  SET_WINDOW_PROPERTY(FORMS_MDI_WINDOW, WINDOW_STATE, MAXIMIZE);
  FOR r IN (SELECT role_code FROM {m['owner']}.{m['code']}_my_roles_v ORDER BY 1) LOOP
    v_roles := v_roles || CASE WHEN v_roles IS NOT NULL THEN ', ' END || INITCAP(r.role_code);
  END LOOP;
  SET_CUSTOM_PROPERTY('HDR.APP_HEADER', 1, 'TITLE', '{m['title'].replace("'", "''")}');
  SET_CUSTOM_PROPERTY('HDR.APP_HEADER', 1, 'USER_TEXT', USER || '  |  ' || NVL(v_roles, 'No access'));
  trace('START {title.replace("'", "''")}');
  IF v_roles IS NULL THEN
    say('Your account is not set up for this application. Ask your administrator to add it.');
  END IF;
END;"""


def search_form(m: Dict):
    c, G = m["code"], "GLOBAL." + m["code"].upper() + "_ID"
    module, form = form_shell(f"{c.upper()}_SEARCH", m["title"])
    form.set("FirstNavigationBlockName", "CTL")
    ctl = el(form, "Block", Name="CTL", DatabaseBlock="false", RecordsDisplayCount="1")
    pl = item(ctl, "F_STATUS", 24, 90, 200, "Status", length=20, kind="List Item", ListStyle="Poplist",
              InitializeValue="ALL")
    for i, (lab, val) in enumerate([("All statuses", "ALL")] + [(label(s), s) for s in m["statuses"]], 1):
        el(pl, "ListItemElement", Index=i, Name=lab, Value=val)
    button(ctl, "BTN_SEARCH", "Search", 250, 87, 120, "run_search;")
    button(ctl, "BTN_OPEN", "Open", 390, 87, 120, "open_item(:RESULTS." + m["id_col"].upper() + ");")
    mk = m["create"]
    button(ctl, "BTN_NEW", "New", 530, 87, 120, "open_item(0);")
    res = el(form, "Block", Name="RESULTS", DatabaseBlock="true", QueryDataSourceType="Table",
             QueryDataSourceName=f"{m['owner'].upper()}.{c.upper()}_ITEM_V", InsertAllowed="false",
             UpdateAllowed="false", DeleteAllowed="false", RecordsDisplayCount="12", ShowScrollbar="true",
             ScrollbarCanvasName="CV", ScrollbarXPosition=str(W - 40), ScrollbarYPosition="170",
             ScrollbarLength=str(12 * ROW), ScrollbarWidth="16", OrderByClause=f"{m['id_col']} DESC")
    x = 24
    shown = [(m["id_col"], "Id", 80, "Number", 10)]
    shown += [(f["name"], label(f["name"]), 200, {"number": "Number", "date": "Date"}.get(f["type"], "Char"),
               min(f["len"], 100)) for f in m["fields"][:4]]
    shown += [("status", "Status", 140, "Char", 20)]
    for name, lab, width, dtype, length in shown:
        item(res, name.upper(), x, 150, width, lab, dtype=dtype, length=length, DistanceBetweenRecords="0")
        x += width
    trigger(res, "WHEN-MOUSE-DOUBLECLICK", "open_item(:RESULTS." + m["id_col"].upper() + ");")
    header(form, m, False)
    for code in common(m):
        unit(form, "TRACE" if "PROCEDURE trace" in code else "SAY", code)
    unit(form, "START_FORM", start_unit(m, m["title"]))
    unit(form, "RUN_SEARCH", f"""
        PROCEDURE run_search IS
        BEGIN
          GO_BLOCK('RESULTS');
          IF NAME_IN('CTL.F_STATUS') = 'ALL' THEN
            SET_BLOCK_PROPERTY('RESULTS', DEFAULT_WHERE, '');
          ELSE
            SET_BLOCK_PROPERTY('RESULTS', DEFAULT_WHERE, 'status = ''' || NAME_IN('CTL.F_STATUS') || '''');
          END IF;
          EXECUTE_QUERY;
          say(GET_BLOCK_PROPERTY('RESULTS', QUERY_HITS) || ' item(s) found.');
        END;""")
    unit(form, "OPEN_ITEM", f"""
        PROCEDURE open_item(p_id IN NUMBER) IS
        BEGIN
          IF p_id IS NULL THEN
            say('Select a row first.');
            RETURN;
          END IF;
          COPY(TO_CHAR(p_id), '{G}');
          CALL_FORM('{c}_item', HIDE, DO_REPLACE);
          run_search;
        END;""")
    trigger(form, "WHEN-NEW-FORM-INSTANCE", f"""
        DEFAULT_VALUE('0', '{G}');
        DEFAULT_VALUE(NVL(:PARAMETER.UI_TRACE, 'N'), 'GLOBAL.{c.upper()}_TRACE');
        start_form;
        run_search;
        GO_ITEM('CTL.F_STATUS');""")
    finish(form, m["title"])
    return module


def item_form(m: Dict):
    c, o = m["code"], m["owner"]
    G, idc = "GLOBAL." + c.upper() + "_ID", m["id_col"]
    module, form = form_shell(f"{c.upper()}_ITEM", m["title"])
    form.set("FirstNavigationBlockName", "ITM")
    ctl = el(form, "Block", Name="CTL", DatabaseBlock="false", RecordsDisplayCount="1")
    el(ctl, "Item", Name="PROCESS_BAR", ItemType="Bean Area", ImplementationClass=f"{c}.components.ProcessBar",
       CanvasName="CV", XPosition="0", YPosition="60", Width=str(W), Height="40", KeyboardNavigable="false")
    # Create panel: the fields the caller supplies, then Create.
    y = 450   # below the (empty) item fields: Forms cannot enter a block whose items are all hidden
    n = 0
    for f in m["fields"]:
        dt = {"number": "Number", "date": "Date"}.get(f["type"], "Char")
        item(ctl, "N_" + f["name"].upper(), 24 + (n % 3) * 380, y + (n // 3) * 56, 340, label(f["name"]) + (" *" if f["required"] else ""),
             dtype=dt, length=min(f["len"], 200))
        n += 1
    rows = (n + 2) // 3
    ctl_y = y + rows * 56
    ctl_items = ["CTL.N_" + f["name"].upper() for f in m["fields"]] + ["CTL.BTN_CREATE"]
    ct = m["create"]
    cargs = ", ".join(f":CTL.N_{f['name'].upper()}" for f in m["fields"])
    button(ctl, "BTN_CREATE", ct["action"], 24, ctl_y, 160, f"""
        DECLARE
          v_id NUMBER;
        BEGIN
          v_id := {o}.{c}_api.create_item({cargs});
          FORMS_DDL('COMMIT');
          trace('{ct['action']}: item ' || v_id || ' saved');
          COPY(TO_CHAR(v_id), '{G}');
          load_item;
          say('{ct['action']} done: item ' || v_id);
        EXCEPTION WHEN OTHERS THEN
          say(SQLERRM);
        END;""")
    button(ctl, "BTN_BACK", "Back to list", W - 184, H - 112, 160, "EXIT_FORM(NO_VALIDATE);")
    itm = el(form, "Block", Name="ITM", DatabaseBlock="true", QueryDataSourceType="Table",
             QueryDataSourceName=f"{o.upper()}.{c.upper()}_ITEM_V", InsertAllowed="false", UpdateAllowed="false",
             DeleteAllowed="false", RecordsDisplayCount="1", WhereClause=f"{idc} = TO_NUMBER(:{G})")
    shown = m.get("columns") or m["fields"]
    cols = [(idc, "Id", "Number", 10)] + [(f["name"], label(f["name"]),
            {"number": "Number", "date": "Date"}.get(f["type"], "Char"), min(f["len"], 200)) for f in shown]
    cols += [("status", "Status", "Char", 20), ("version_no", "Version", "Number", 10)]
    for i, (name, lab, dt, ln) in enumerate(cols):
        # Read-only but navigable (a block whose items are all Display Items cannot be entered: GO_BLOCK fails).
        extra = {"FormatMask": "YYYY-MM-DD"} if dt == "Date" else {}
        item(itm, name.upper(), 24 + (i % 3) * 380, 150 + (i // 3) * 56, 340, lab, dtype=dt, length=ln,
             InsertAllowed="false", UpdateAllowed="false", **extra)
    view_items = []   # items hidden for a new item: the steps and any hand-added inputs (never the ITM block's own items)
    by = 150 + ((len(cols) + 2) // 3) * 56 + 8
    # Step inputs (transition "inputs" in app.json): one item per distinct input, below the step buttons, shown for an
    # existing item; each step button passes the inputs it declares and clears them after the step succeeds.
    step_inputs: Dict[str, Dict] = {}
    for t in m["transitions"]:
        for f in t.get("inputs", []):
            step_inputs.setdefault(f["name"], f)
    for n, f in enumerate(step_inputs.values()):
        dt = {"number": "Number", "date": "Date"}.get(f["type"], "Char")
        hint = f" ({' / '.join(f['choices'])})" if f.get("choices") else ""
        item(ctl, "N_" + f["name"].upper(), 24 + (n % 3) * 380, by + 56 + (n // 3) * 56, 340, label(f["name"]) + hint,
             dtype=dt, length=min(f["len"], 200))
        view_items.append("CTL.N_" + f["name"].upper())
    for i, t in enumerate(m["transitions"]):
        if not t["from"]:
            continue
        j = sum(1 for u in m["transitions"][:i] if u["from"])
        view_items.append("CTL.BTN_" + t["proc"].upper())
        in_args = "".join(f", :CTL.N_{f['name'].upper()}" for f in t.get("inputs", []))
        in_clear = "".join(f"\n              :CTL.N_{f['name'].upper()} := NULL;" for f in t.get("inputs", []))
        button(ctl, "BTN_" + t["proc"].upper(), t["action"], 24 + j * 176, by, 168, f"""
            BEGIN
              {o}.{c}_api.{t['proc']}(TO_NUMBER(:ITM.{idc.upper()}), :ITM.VERSION_NO{in_args});
              FORMS_DDL('COMMIT');{in_clear}
              trace('{t['action']}: saved');
              load_item;
              say('{t['action']} done.');
            EXCEPTION WHEN OTHERS THEN
              FORMS_DDL('ROLLBACK');
              say(SQLERRM);
            END;""")
    header(form, m, True)
    for code in common(m):
        unit(form, "TRACE" if "PROCEDURE trace" in code else "SAY", code)
    unit(form, "HAS_ROLE", has_role_unit(m))
    unit(form, "START_FORM", start_unit(m, m["title"]))
    sts = ", ".join(f"'{s}'" for s in m["statuses"])
    order = "|".join(label(s) for s in m["statuses"])
    steps = [t for t in m["transitions"] if t["from"]]
    enable = "\n".join(
        f"  SET_ITEM_PROPERTY('CTL.BTN_{t['proc'].upper()}', ENABLED, "
        f"CASE WHEN has_role('{t['actor']}') AND NVL(:ITM.STATUS, '-') = '{t['from']}' THEN PROPERTY_TRUE ELSE PROPERTY_FALSE END);"
        for t in steps)
    out_of = {t["from"] for t in m["transitions"] if t["from"]}
    terminal = [x for x in m["statuses"] if x not in out_of]
    final = terminal[-1] if terminal else m["statuses"][-1]
    alts = [x for x in terminal if x != final]            # side exits such as Rejected: shown in the last stage's place
    main = [x for x in m["statuses"] if x not in alts]
    n = len(main)
    pos_case = " ".join(f"WHEN '{x}' THEN {i}" for i, x in enumerate(main, 1))
    first = "|".join(label(x) for x in main[:-1])
    first = first + "|" if first else ""
    alt_code = "\n".join(f"          IF :ITM.STATUS = '{x}' THEN v_pos := {n}; v_alt := '{label(x)}'; END IF;" for x in alts)
    extra = [x if "." in x else "CTL." + x for x in m.get("extra_items", [])]
    vis = lambda names, cond: "\n".join(  # noqa: E731
        f"          SET_ITEM_PROPERTY('{x}', VISIBLE, CASE WHEN {cond} THEN PROPERTY_TRUE ELSE PROPERTY_FALSE END);" for x in names)
    unit(form, "LOAD_ITEM", f"""
        PROCEDURE load_item IS
          v_pos NUMBER := 0;
          v_alt VARCHAR2(30);
          v_states VARCHAR2(400);
          v_new BOOLEAN;
        BEGIN
          GO_BLOCK('ITM');
          CLEAR_BLOCK(NO_VALIDATE);
          v_new := TO_NUMBER(NAME_IN('{G}')) <= 0;
          IF NOT v_new THEN
            EXECUTE_QUERY;
          END IF;
          v_pos := CASE :ITM.STATUS {pos_case} ELSE 0 END;
{alt_code}
          FOR i IN 1 .. {n} LOOP
            v_states := v_states || CASE WHEN i > 1 THEN '|' END
              || CASE WHEN v_pos = 0 THEN 'todo' WHEN i < v_pos THEN 'done' WHEN i > v_pos THEN 'todo'
                      WHEN v_alt IS NOT NULL THEN 'danger' WHEN i = {n} THEN 'success' ELSE 'current' END;
          END LOOP;
          SET_CUSTOM_PROPERTY('CTL.PROCESS_BAR', 1, 'STAGES', '{first}' || NVL(v_alt, '{label(main[-1])}'));
          SET_CUSTOM_PROPERTY('CTL.PROCESS_BAR', 1, 'STATES', v_states);
          -- Leave the item block first: Forms cannot hide the item the cursor is in (FRM-41016).
          GO_ITEM('CTL.BTN_BACK');
          trace('load_item: id=' || NAME_IN('{G}') || ' status=' || NVL(:ITM.STATUS, '-'));
          -- A new item shows the create panel; an existing one shows its fields and steps.
{vis(ctl_items, "v_new")}
{vis(view_items + extra, "NOT v_new")}
          -- Presentation only: the API refuses anything the role or status does not allow.
          -- Only items that are displayed can be enabled or disabled (FRM-41033 otherwise).
          IF v_new THEN
            SET_ITEM_PROPERTY('CTL.BTN_CREATE', ENABLED,
              CASE WHEN has_role('{m['create']['actor']}') THEN PROPERTY_TRUE ELSE PROPERTY_FALSE END);
          ELSE
{enable}
          END IF;
        END;""")
    trigger(form, "WHEN-NEW-FORM-INSTANCE", f"""
        DEFAULT_VALUE('0', '{G}');
        DEFAULT_VALUE(NVL(:PARAMETER.UI_TRACE, 'N'), 'GLOBAL.{c.upper()}_TRACE');
        start_form;
        load_item;
        GO_ITEM('CTL.BTN_BACK');""")
    finish(form, m["title"])
    return module


def write(module: ET.Element, path: Path) -> None:
    ET.indent(module, space="  ")
    path.write_text('<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(module, encoding="unicode") + "\n",
                    encoding="utf-8")
    print(f"OK    {path}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("Layer:")[0])
    ap.add_argument("model_json")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    try:
        m = json.loads(Path(a.model_json).read_text())
    except (OSError, ValueError) as e:
        print(f"FAIL  cannot read {a.model_json}: {e}")
        sys.exit(2)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    write(search_form(m), out / f"{m['code']}_search_fmb.xml")
    write(item_form(m), out / f"{m['code']}_item_fmb.xml")


if __name__ == "__main__":
    main()
