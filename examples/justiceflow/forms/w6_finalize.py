#!/usr/bin/env python3
"""
w6_finalize.py (library)
========================

Purpose:
    One shared post-processing pass applied to every generated JusticeFlow form (Wave 5 and Wave 6) at
    write time, so a recurring layout defect is fixed once here and not separately in each form module.
    The modules keep drawing in the 1400 x 680 design grid; this pass turns the design into the shipped form.

What it fixes (each item was a defect seen in the Wave 6 headless screenshots or the owner review):
    1. Colours.  Item, canvas and window colours written as rNgNbN in the XML render black (push buttons,
       pager boxes, stacked canvas gaps). They are removed from the XML and applied at run time through
       STYLE_UI (jf_common.try_item_colors / paint_canvas), the route the Wave 5 shell already used.
    2. Headings.  jf_common.set_heading writes breadcrumb, title and subtitle at run time so they can never
       come out blank, then STYLE_UI colours them.
    3. Width.  The 1400 px design is fitted to a 1272 px window (rail unchanged) so nothing is clipped at
       1280 x 800. Push buttons keep their width, other items scale.
    4. Buttons.  Width is raised to fit the label; buttons that then overlap are packed leftwards.
    5. Tables.  Read-only list blocks get flat borderless cells, a header band, row rules, and date columns
       wide enough for 'YYYY-MM-DD HH24:MI ZZZ'.
    6. Pager.  The raw page number box is hidden; only the 'Page n of m' text and buttons remain.
    7. Empty state.  Every list gets an EMPTY_<BLOCK> text on its card title line, set when the list is
       loaded with no rows.
    8. Actions.  REFRESH_ACTIONS enables or disables action buttons from the server-supplied roles
       (jf_common.has_role) and from whether a row is selected. The database still refuses anything not
       allowed; this only keeps the screen honest.

Usage Examples:
    from w6_finalize import finalize
    finalize(module)            # called by generate_wave5_forms.write_xml

Index:
    finalize, fit_width, WIN_W_SHIPPED, ACTION_RULES
"""

import math
import re
from typing import Dict, List, Optional, Tuple

WIN_W_SHIPPED = 1272
DESIGN_W = 1400
RAIL_X = 224

NS = "http://xmlns.oracle.com/Forms"


def _q(tag: str) -> str:
    return f"{{{NS}}}{tag}"


K = (WIN_W_SHIPPED - RAIL_X) / (DESIGN_W - RAIL_X)


def fx(v: float) -> int:
    """Design x to shipped x: the rail area is unchanged, the main area is scaled."""
    return int(round(v if v <= RAIL_X else RAIL_X + (v - RAIL_X) * K))


# Roles the server session reports (jf_common.g_roles) that may use each action button.
ACTION_RULES: Dict[str, Dict[str, str]] = {
    "JF_POLICE_REPORT": {
        "BTN_SAVE_DRAFT": ("JFR_POLICE,JFR_POLICE_SUP", "INV.INV_ID"),
        "BTN_UNIT_REV": ("JFR_POLICE,JFR_POLICE_SUP", "CTL.REPORT_ID"),
        "BTN_CERTIFY": ("JFR_POLICE,JFR_POLICE_SUP", "CTL.REPORT_ID"),
        "BTN_RETURN": ("JFR_POLICE,JFR_POLICE_SUP", "CTL.REPORT_ID"),
        "BTN_ADD_ALG": ("JFR_POLICE,JFR_POLICE_SUP", "CTL.VER_ID"),
        "BTN_RESPOND": ("JFR_POLICE,JFR_POLICE_SUP", "IRQ.Q_ID"),
        "BTN_START": ("JFR_POLICE,JFR_POLICE_SUP", None),
    },
    "JF_INTAKE": {
        "BTN_TRIAGE": ("JFR_INTAKE,JFR_CROWN_SUP", "CTL.CASE_ID"),
        "BTN_RETURN": ("JFR_INTAKE,JFR_CROWN_SUP", "CTL.CASE_ID"),
        "BTN_PRIMARY": ("JFR_INTAKE,JFR_CROWN_SUP", "CTL.CASE_ID"),
    },
    "JF_ASSESSMENT": {
        "BTN_START": ("JFR_COUNSEL,JFR_CROWN_SUP", "CTL.CASE_ID"),
        "BTN_SAVE": ("JFR_COUNSEL,JFR_CROWN_SUP", "CTL.CASE_ID"),
        "BTN_SUBMIT": ("JFR_COUNSEL,JFR_CROWN_SUP", "CTL.CASE_ID"),
        "BTN_FINAL": ("JFR_COUNSEL,JFR_CROWN_SUP", "CTL.CASE_ID"),
        "BTN_DECIDE": ("JFR_COUNSEL,JFR_CROWN_SUP", "CTL.CASE_ID"),
        "BTN_CLOSE_REQ": ("JFR_COUNSEL,JFR_CROWN_SUP", "CTL.CASE_ID"),
        "BTN_PROS": ("JFR_COUNSEL,JFR_CROWN_SUP", "CTL.CASE_ID"),
        "BTN_PROS_WORK": ("JFR_COUNSEL,JFR_CROWN_SUP", "CTL.CASE_ID"),
        "BTN_REASSESS": ("JFR_COUNSEL,JFR_CROWN_SUP", "CTL.CASE_ID"),
        "BTN_CLOSE_PROS": ("JFR_COUNSEL,JFR_CROWN_SUP", "CTL.CASE_ID"),
        "BTN_ALT": ("JFR_COUNSEL,JFR_CROWN_SUP", "CTL.CASE_ID"),
    },
    "JF_REVIEW": {
        "BTN_PRIMARY": ("JFR_CROWN_SUP", "CTL.CASE_ID"),
        "BTN_RETURN": ("JFR_CROWN_SUP", "CTL.CASE_ID"),
        "BTN_REOPEN": ("JFR_CROWN_SUP", "CTL.CASE_ID"),
        "BTN_REASSIGN": ("JFR_CROWN_SUP", "CTL.CASE_ID"),
        "BTN_RELEASE": ("JFR_CROWN_SUP", "CTL.RELEASE_ID"),
    },
    "JF_REGISTRY": {
        "BTN_ACK": ("JFR_REGISTRY", "INBOX.RECEIPT_ID"),
        "BTN_CLARIFY": ("JFR_REGISTRY", "INBOX.RECEIPT_ID"),
        "BTN_PRIMARY": ("JFR_REGISTRY", "INBOX.RECEIPT_ID"),
        "BTN_REQ_HEARING": ("JFR_REGISTRY,JFR_SCHED,JFR_COURT_CLERK", "FILES.FILE_ID"),
    },
    "JF_CALENDAR": {
        "BTN_PRIMARY": ("JFR_SCHED", None),
        "BTN_MOVE": ("JFR_SCHED", None),
        "BTN_CANCEL": ("JFR_SCHED", None),
    },
    "JF_HEARING": {
        "BTN_PRIMARY": ("JFR_COURT_CLERK", None),
        "BTN_ADJOURN": ("JFR_COURT_CLERK", None),
        "BTN_DISP": ("JFR_COURT_CLERK", None),
        "BTN_CLOSE": ("JFR_COURT_CLERK", None),
    },
    "JF_DOCUMENTS": {
        "BTN_ADD_GO": ("JFR_POLICE,JFR_POLICE_SUP,JFR_COUNSEL,JFR_CROWN_SUP", None),
    },
    "JF_RECORDS": {
        "BTN_PLACE": ("JFR_RECORDS,JFR_RECORDS_APPROVER", None),
        "BTN_REQ_REL": ("JFR_RECORDS,JFR_RECORDS_APPROVER", None),
        "BTN_START_REV": ("JFR_RECORDS,JFR_RECORDS_APPROVER", None),
        "BTN_APP_REL": ("JFR_RECORDS_APPROVER", None),
        "BTN_REJ_REL": ("JFR_RECORDS_APPROVER", None),
        "BTN_APP_RET": ("JFR_RECORDS_APPROVER", None),
    },
    "JF_ACCESS_ADMIN": {
        "BTN_RQ_GO": ("JFR_ACCESS_ADMIN", None),
        "BTN_RQ_APP": ("JFR_ACCESS_ADMIN", None),
        "BTN_GR_GO": ("JFR_ACCESS_ADMIN", None),
        "BTN_GR_REV": ("JFR_ACCESS_ADMIN", None),
        "BTN_MEM_REV": ("JFR_ACCESS_ADMIN", None),
    },
}

DATE_PROMPT = re.compile(r"^(when|uploaded|placed|received|requested|expires|submitted|due|created|decided)( at| on)?$", re.I)
DATE_MIN_W = 172
RULE_CLR = "gray8"          # named colour: rNgNbN fills render black in this runtime
BAND_CLR = "gray4"


def _pct255(token: str) -> Optional[str]:
    """'r96g97b98' (percent) to the run-time 'r245g247b250' (0-255) form; None for named colours."""
    m = re.fullmatch(r"r(\d+)g(\d+)b(\d+)", token or "")
    if not m:
        return None
    return "r%dg%db%d" % tuple(int(round(int(x) * 2.55)) for x in m.groups())


def _texts_to_items(form, canvases, blocks) -> dict:
    """Graphics Text does not render on this runtime; each one becomes a CTL display item (text set at run time)."""
    ctl = next((b for b in blocks if b.get("Name") == "CTL"), None)
    made: dict = {}
    if ctl is None:
        return made
    for cv in canvases.values():
        rects = [g for g in cv.findall(_q("Graphics")) if g.get("GraphicsType") == "Rectangle"
                 and g.get("ForegroundColor") == "white" and int(g.get("Width", "0")) > 60]
        for g in list(cv.findall(_q("Graphics"))):
            if g.get("GraphicsType") != "Text":
                continue
            txt = g.get("GraphicsText", "")
            if not txt.strip():
                cv.remove(g)
                continue
            x, y = int(g.get("XPosition", "0")), int(g.get("YPosition", "0"))
            size = int(g.get("GraphicsFontSize", "1000"))
            bold = g.get("GraphicsFontWeight", "") == "Bold"
            w = int((8.4 if bold else 6.8) * len(txt) * max(size, 900) / 1000.0) + 16
            h = 18 if size < 1400 else 28
            y = y - 3 if size < 1400 else y
            on_card = any(int(r.get("XPosition")) <= x <= int(r.get("XPosition")) + int(r.get("Width"))
                          and int(r.get("YPosition")) <= y <= int(r.get("YPosition")) + int(r.get("Height"))
                          for r in rects)
            name = "G_" + g.get("Name", "T")
            fg = _pct255(g.get("GraphicsFontColor", "")) or "r23g39b54"
            ET_el(ctl, "Item", Name=name, ItemType="Display Item", DataType="Char", MaximumLength=str(max(len(txt), 1)),
                  CanvasName=cv.get("Name"), XPosition=str(x), YPosition=str(y), Width=str(w), Height=str(h),
                  VisualAttributeName="BCDS_VA_DISPLAY", Bevel="None", FontName="BC Sans", FontSize=str(size),
                  FontWeight="Bold" if bold else "Medium", InitializeValue=txt,
                  BackColor="r100g100b100" if on_card else "r96g97b98", ForegroundColor=g.get("GraphicsFontColor", "r9g15b21"))
            cv.remove(g)
            made[name] = txt
    return made


def _gray(token: str) -> str:
    """rNgNbN (percent) to the nearest named gray: XML rNgNbN colours render black on this runtime."""
    m = re.fullmatch(r"r(\d+)g(\d+)b(\d+)", token or "")
    if not m:
        return token
    avg = sum(int(x) for x in m.groups()) / 3.0
    d = int(round((100 - avg) / 4.0)) * 4
    return "white" if d <= 0 else "gray%d" % min(d, 96)


def _btn_min_w(label: str) -> int:
    return int(math.ceil(7.7 * len(label or "") + 24))


def _canvas_origin(canvases: Dict[str, object], name: Optional[str]) -> int:
    cv = canvases.get(name or "CV")
    if cv is not None and cv.get("CanvasType") == "Stacked":
        return _ORIG_VX.get(id(cv), int(cv.get("ViewportXPosition", "0")))
    return 0


def finalize(module) -> None:
    form = module.find(_q("FormModule"))
    if form is None:
        return
    fname = form.get("Name", "")
    canvases = {c.get("Name"): c for c in form.findall(_q("Canvas"))}
    blocks = form.findall(_q("Block"))
    texts = _texts_to_items(form, canvases, blocks)
    items: List[Tuple[object, object]] = [(b, i) for b in blocks for i in b.findall(_q("Item"))]
    by_name = {f"{b.get('Name')}.{i.get('Name')}": i for b, i in items}

    style: List[Tuple[str, Optional[str], Optional[str]]] = []
    for cv0 in canvases.values():
        for g in cv0.findall(_q("Graphics")):
            for a in ("ForegroundColor", "BackColor", "EdgeForegroundColor", "EdgeBackColor", "GraphicsFontColor"):
                if a in g.attrib:
                    g.set(a, _gray(g.get(a)))
    # ---- 1. colours -> run time ---------------------------------------------------------------
    for b, i in items:
        bg, fg = _pct255(i.get("BackColor", "")), _pct255(i.get("ForegroundColor", ""))
        for a in ("BackColor", "ForegroundColor"):
            if a in i.attrib and _pct255(i.get(a, "")) is not None:
                del i.attrib[a]
        if (bg or fg) and i.get("ItemType") != "Bean Area":
            style.append((f"{b.get('Name')}.{i.get('Name')}", bg, fg))
    for cv in canvases.values():
        if _pct255(cv.get("BackColor", "")) is not None:
            del cv.attrib["BackColor"]
    for w in form.findall(_q("Window")):
        if _pct255(w.get("BackColor", "")) is not None:
            del w.attrib["BackColor"]

    # ---- 2. buttons wide enough for their labels (design grid) ---------------------------------
    for b, i in items:
        if i.get("ItemType") == "Push Button":
            i.set("Width", str(max(int(i.get("Width", "0")), _btn_min_w(i.get("Label", "")))))

    # ---- 3. flat tables: date columns, borderless cells, header band, row rules ----------------
    list_blocks = [b for b in blocks if b.get("DatabaseBlock") == "false"
                   and int(b.get("RecordsDisplayCount", "1")) > 1]
    table_info = {}
    for b in list_blocks:
        cols = [i for i in b.findall(_q("Item")) if i.get("CanvasName") and i.get("ItemType") != "Bean Area"]
        if not cols:
            continue
        _fit_columns(cols)
        for i in cols:
            i.set("Bevel", "None")
            i.set("VisualAttributeName", "BCDS_VA_TEXT")
        table_info[b.get("Name")] = cols

    # ---- 4. fit width (design 1400 -> 1272) ----------------------------------------------------
    for cv in canvases.values():
        if cv.get("CanvasType") == "Stacked":
            vx, w = int(cv.get("ViewportXPosition", "0")), int(cv.get("Width", "0"))
            nx, nr = fx(vx), fx(vx + w)
            cv.set("ViewportXPosition", str(nx))
            cv.set("Width", str(nr - nx))
            cv.set("ViewportWidth", str(nr - nx))
        else:
            cv.set("Width", str(WIN_W_SHIPPED))
            cv.set("ViewportWidth", str(WIN_W_SHIPPED))
        for g in cv.findall(_q("Graphics")):
            _scale(g, None, canvases, cv)
    for b, i in items:
        if not i.get("CanvasName") or "XPosition" not in i.attrib:
            continue
        ox = _canvas_origin(canvases, i.get("CanvasName"))
        x, w = int(i.get("XPosition")), int(i.get("Width", "0"))
        if i.get("ItemType") == "Push Button":
            if ox + x + w >= 1360:      # flush-right buttons stay flush right
                nx = fx(ox + x + w) - w - fx(ox)
            else:
                nx = fx(ox + x) - fx(ox)
            i.set("XPosition", str(nx))
        elif i.get("Name", "").startswith("G_"):      # converted static text keeps its width
            i.set("XPosition", str(fx(ox + x) - fx(ox)))
        else:
            ax, ar = fx(ox + x), fx(ox + x + w)
            i.set("XPosition", str(ax - fx(ox)))
            i.set("Width", str(max(ar - ax, 1)))
    for w in form.findall(_q("Window")):
        w.set("Width", str(WIN_W_SHIPPED))
    _pack_buttons(items, canvases)
    _clear_items(items, canvases)

    # ---- 5. header band and row rules (after scaling) -------------------------------------------
    for bname, cols in table_info.items():
        _decorate_table(form, canvases, blocks, bname, cols)

    # ---- 6. pager: hide the raw page number ------------------------------------------------------
    for b, i in items:
        n = i.get("Name", "")
        if (i.get("ItemType") == "Display Item" and i.get("DataType") == "Number"
                and re.search(r"(PAGE_NO(_[A-Z])?|^[A-Z]{1,3}_NO)$", n)):
            i.set("ItemType", "Text Item")
            for a in ("CanvasName", "XPosition", "YPosition", "Width", "Height", "VisualAttributeName",
                      "Bevel", "Justification"):
                i.attrib.pop(a, None)
        if i.get("ItemType") == "Display Item" and re.search(r"PAGE_INFO|_INFO$", n):
            i.set("Justification", "Right")

    # ---- 7. empty states ---------------------------------------------------------------------------
    ctl = next((b for b in blocks if b.get("Name") == "CTL"), None)
    empties = {}
    overlay = set()
    for bname, cols in table_info.items():
        cv_name = cols[0].get("CanvasName")
        cv = canvases.get(cv_name)
        card = _card_of(cv, cols, canvases)
        if ctl is None or card is None:
            continue
        cx, cy, cw = int(card.get("XPosition")), int(card.get("YPosition")), int(card.get("Width"))
        name = f"EMPTY_{bname}"
        if any(i.get("Name") == name for i in ctl.findall(_q("Item"))):
            continue
        # free stretch on the card's title line: right of the title text, clear of buttons and pager text
        title = next((g for g in cv.findall(_q("Graphics")) if g.get("GraphicsType") == "Text"
                      and abs(int(g.get("XPosition", "0")) - (cx + 16)) < 4
                      and cy <= int(g.get("YPosition", "0")) <= cy + 20), None)
        tx = cx + 16 + (int(8.4 * len(title.get("GraphicsText", ""))) + 24 if title is not None else 200)
        busy = []
        for _b, _i in items:
            if _i.get("CanvasName") == cv_name and "YPosition" in _i.attrib and _i is not cols[0]:
                iy, ih = int(_i.get("YPosition")), int(_i.get("Height", "0"))
                ix, iw = int(_i.get("XPosition")), int(_i.get("Width", "0"))
                if iy < cy + 28 and iy + ih > cy + 2 and ix + iw > tx and ix < cx + cw:
                    busy.append((ix, ix + iw))
        busy.sort()
        free_from, best = tx, None
        for a, z in busy + [(cx + cw - 8, cx + cw)]:
            if a - free_from >= 150:
                best = (free_from, a - free_from)
            free_from = max(free_from, z + 8)
        if best is None:
            # no free title line: the empty text replaces the 'Page n' text of the pager (no item of its own)
            ET_el(ctl, "Item", Name=name, ItemType="Text Item", DataType="Char", MaximumLength="120")
            overlay.add(name)
        else:
            ex, ew = best
            ew = min(ew - 4, 320)
            ex = ex + (best[1] - 4 - ew)
            ET_el(ctl, "Item", Name=name, ItemType="Display Item", DataType="Char", MaximumLength="120",
                  CanvasName=cv_name, XPosition=str(ex), YPosition=str(cy + 8), Width=str(ew),
                  Height="18", VisualAttributeName="BCDS_VA_DISPLAY", Bevel="None", Justification="Right")
        empties[bname] = name
        style.append((f"CTL.{name}", "r255g255b255", "r100g116b139"))
    for pu in form.findall(_q("ProgramUnit")):
        txt = pu.get("ProgramUnitText", "")
        for bname, ename in empties.items():
            txt = _wire_empty(txt, bname, ename, ename in overlay)
        pu.set("ProgramUnitText", txt)

    # ---- 8. run-time style, heading, actions ----------------------------------------------------------
    head = {n: (by_name.get(f"CTL.{n}").get("InitializeValue", "") if by_name.get(f"CTL.{n}") is not None else "")
            for n in ("BREADCRUMB", "SCREEN_TITLE", "SUBTITLE")}
    canvas_names = [n for n, c in canvases.items() if n != "CV"]
    lines = []
    on_canvas = {f"{b.get('Name')}.{i.get('Name')}" for b in blocks for i in b.findall(_q("Item"))
                 if i.get("CanvasName")}
    for nm, bg, fg in style:
        if nm not in on_canvas:      # a property cannot be set on an item that is not displayed (FRM-41014)
            continue
        lines.append("          jf_common.try_item_colors('%s', %s, %s);" % (
            nm, "'%s'" % bg if bg else "NULL", "'%s'" % fg if fg else "NULL"))
    for gname, gtxt in texts.items():
        lines.append("          COPY('%s', 'CTL.%s');" % (gtxt.replace("'", "''"), gname))
    for n in canvas_names:
        lines.append("          jf_common.paint_canvas('%s');" % n)
    _add_pu(form, "STYLE_UI", "PROCEDURE style_ui IS\nBEGIN\n" + "\n".join(lines) + "\nEND style_ui;")

    rules = ACTION_RULES.get(fname, {})
    rlines = []
    for btn, (roles, sel) in rules.items():
        if f"CTL.{btn}" not in by_name:
            continue
        cond = f"jf_common.has_role('{roles}')"
        if sel:
            cond += f" AND :{sel} IS NOT NULL"
        rlines.append(f"          jf_common.enable_item('CTL.{btn}', {cond});")
    _add_pu(form, "REFRESH_ACTIONS",
            "PROCEDURE refresh_actions IS\nBEGIN\n" + ("\n".join(rlines) if rlines else "          NULL;")
            + "\nEXCEPTION WHEN OTHERS THEN NULL;\nEND refresh_actions;")
    if rlines:
        for b in blocks:
            if b.get("Name") in table_info:
                _append_trigger(b, "WHEN-NEW-RECORD-INSTANCE", "refresh_actions;")

    def sq(s: str) -> str:
        return s.replace("'", "''")
    tail = ("jf_common.set_heading('%s', '%s', '%s');\n  style_ui;\n  refresh_actions;\n  jf_common.set_dirty('N');" %
            (sq(head["BREADCRUMB"]), sq(head["SCREEN_TITLE"]), sq(head["SUBTITLE"])))
    for t in form.findall(_q("Trigger")):
        if t.get("Name") == "WHEN-NEW-FORM-INSTANCE":
            txt = t.get("TriggerText", "")
            k = txt.rstrip().rfind("END;")
            if k > 0 and "set_heading" not in txt:
                t.set("TriggerText", txt[:k] + tail + "\n" + txt[k:])
    mark_dirty_triggers(form, blocks)


# ---------------------------------------------------------------------------------------------------
def ET_el(parent, tag, **attrs):
    import xml.etree.ElementTree as ET
    return ET.SubElement(parent, _q(tag), attrs)


def _add_pu(form, name: str, text: str) -> None:
    import xml.etree.ElementTree as ET
    # program units precede triggers that call them; keep them ahead of Window and theme VAs
    el = ET.Element(_q("ProgramUnit"), {"Name": name, "ProgramUnitType": "Procedure", "ProgramUnitText": text})
    form.append(el)


def _append_trigger(block, name: str, call: str) -> None:
    for t in block.findall(_q("Trigger")):
        if t.get("Name") == name:
            txt = t.get("TriggerText", "")
            k = txt.rstrip().rfind("END;")
            if k > 0:
                t.set("TriggerText", txt[:k] + "  " + call + "\n" + txt[k:])
            return
    ET_el(block, "Trigger", Name=name, TriggerText="BEGIN\n  " + call + "\nEND;")


_DIRTY_TRIGGER = {"Text Item": "WHEN-VALIDATE-ITEM", "List Item": "WHEN-LIST-CHANGED",
                  "Check Box": "WHEN-CHECKBOX-CHANGED"}
_NOT_ENTRY = re.compile(r"FILTER|SEARCH|FLT|PAGE|PAGER|QUERY|SORT|FIND|^ROOM$|^DAY$|^RANGE_", re.I)


def mark_dirty_triggers(form, blocks) -> None:
    """Typed edits mark the form dirty (jf_common.mark_dirty -> GLOBAL.JF_DIRTY='Y') so navigation and Sign Out warn.

    Only editable data-entry items: they carry a visible prompt (state, id and pager items do not), are not in a
    multi-row list block, are not disabled, hidden or non-updateable, and are not filter/search/pager items.
    """
    for b in blocks:
        if b.get("DatabaseBlock") == "false" and int(b.get("RecordsDisplayCount", "1")) > 1:
            continue
        for i in b.findall(_q("Item")):
            trg = _DIRTY_TRIGGER.get(i.get("ItemType", ""))
            if not trg or (not i.get("Prompt") and i.get("MultiLine", "").lower() != "true") or _NOT_ENTRY.search(i.get("Name", "")):
                continue
            if any(i.get(a, "").lower() == "false" for a in ("Enabled", "Visible", "InsertAllowed", "UpdateAllowed")):
                continue
            _append_trigger(i, trg, "jf_common.mark_dirty;")


def prompt_min_w(prompt: str) -> int:
    """Narrowest column that shows its header prompt unclipped on the design grid (about 7 px per character after the 1272 fit)."""
    return int(math.ceil(7.7 * len(prompt or "") + 8)) if prompt else 0


def _fit_columns(cols) -> None:
    """Widen date columns to a fixed minimum and re-pack the row inside its original extent."""
    rows: Dict[int, List] = {}
    for i in cols:
        rows.setdefault(int(i.get("YPosition", "0")), []).append(i)
    for y, row in rows.items():
        row.sort(key=lambda i: int(i.get("XPosition")))
        left = int(row[0].get("XPosition"))
        right = max(int(i.get("XPosition")) + int(i.get("Width")) for i in row)
        gaps = [int(row[k + 1].get("XPosition")) - int(row[k].get("XPosition")) - int(row[k].get("Width"))
                for k in range(len(row) - 1)]
        widths = [int(i.get("Width")) for i in row]
        mins = [DATE_MIN_W if DATE_PROMPT.search(i.get("Prompt", "")) and i.get("ItemType") != "List Item"
                else prompt_min_w(i.get("Prompt", "")) for i in row]
        if not any(m > w for m, w in zip(mins, widths)):
            continue
        widths = [max(w, m) for w, m in zip(widths, mins)]
        over = left + sum(widths) + sum(gaps) - right
        while over > 0:
            idx = max(range(len(row)), key=lambda k: widths[k] - max(mins[k], 60), default=None)
            if idx is None or widths[idx] <= max(mins[idx], 60):
                break
            take = min(over, widths[idx] - max(mins[idx], 60))
            widths[idx] -= take
            over -= take
        x = left
        for k, i in enumerate(row):
            i.set("XPosition", str(x))
            i.set("Width", str(widths[k]))
            x += widths[k] + (gaps[k] if k < len(gaps) else 0)


def _scale(g, _unused, canvases, cv) -> None:
    ox = int(cv.get("ViewportXPosition", "0")) if cv.get("CanvasType") == "Stacked" else 0
    # stacked canvas viewport already moved; use the ORIGINAL origin for the mapping
    ox_old = _ORIG_VX.get(id(cv), ox)
    x = int(g.get("XPosition", "0"))
    if g.get("GraphicsType") == "Rectangle":
        w = int(g.get("Width", "0"))
        ax, ar = fx(ox_old + x), fx(ox_old + x + w)
        g.set("XPosition", str(ax - fx(ox_old)))
        g.set("Width", str(max(ar - ax, 1)))
    else:
        g.set("XPosition", str(fx(ox_old + x) - fx(ox_old)))


_ORIG_VX: Dict[int, int] = {}


def _pack_buttons(items, canvases) -> None:
    """Buttons on one row: push right to clear overlaps, then pull the row back inside the window."""
    rows: Dict[Tuple[str, int], List] = {}
    for b, i in items:
        if i.get("ItemType") == "Push Button" and i.get("CanvasName") and "YPosition" in i.attrib:
            rows.setdefault((i.get("CanvasName"), int(i.get("YPosition"))), []).append(i)
    for (cvn, _y), row in rows.items():
        cv = canvases.get(cvn)
        ox = int(cv.get("ViewportXPosition", "0")) if cv is not None and cv.get("CanvasType") == "Stacked" else 0
        limit = WIN_W_SHIPPED - 24 - ox
        row.sort(key=lambda i: int(i.get("XPosition")))
        for k in range(1, len(row)):
            prev, cur = row[k - 1], row[k]
            need = int(prev.get("XPosition")) + int(prev.get("Width")) + 8
            if int(cur.get("XPosition")) < need:
                cur.set("XPosition", str(need))
        for k in range(len(row) - 1, -1, -1):
            cur = row[k]
            right_cap = limit if k == len(row) - 1 else int(row[k + 1].get("XPosition")) - 8
            if int(cur.get("XPosition")) + int(cur.get("Width")) > right_cap:
                cur.set("XPosition", str(max(right_cap - int(cur.get("Width")), 0)))


def _clear_items(items, canvases) -> None:
    """A text or display item that a button now overlaps is moved right of it and narrowed to keep its edge."""
    btns = [i for b, i in items if i.get("ItemType") == "Push Button" and i.get("CanvasName")
            and "YPosition" in i.attrib]
    for b, i in items:
        if i.get("ItemType") in ("Push Button", "Bean Area") or not i.get("CanvasName") or "YPosition" not in i.attrib:
            continue
        for bt in btns:
            if bt.get("CanvasName") != i.get("CanvasName"):
                continue
            iy, ih = int(i.get("YPosition")), int(i.get("Height", "0"))
            by_, bh = int(bt.get("YPosition")), int(bt.get("Height", "0"))
            ix, iw = int(i.get("XPosition")), int(i.get("Width", "0"))
            bx, bw = int(bt.get("XPosition")), int(bt.get("Width", "0"))
            if iy < by_ + bh and by_ < iy + ih and ix < bx + bw and bx < ix + iw:
                if ix >= bx - 4:
                    right = ix + iw
                    nx = bx + bw + 8
                    if right - nx >= 60:
                        i.set("XPosition", str(nx))
                        i.set("Width", str(right - nx))
                elif bx - 8 - ix >= 60:
                    i.set("Width", str(bx - 8 - ix))


def _card_of(cv, cols, canvases):
    """Smallest Rectangle on the block's canvas that contains the first column item."""
    if cv is None:
        return None
    x, y = int(cols[0].get("XPosition")), int(cols[0].get("YPosition"))
    best = None
    for g in cv.findall(_q("Graphics")):
        if g.get("GraphicsType") != "Rectangle":
            continue
        gx, gy, gw, gh = (int(g.get(a, "0")) for a in ("XPosition", "YPosition", "Width", "Height"))
        if gw > 60 and gh > 60 and gx <= x <= gx + gw and gy <= y <= gy + gh:
            if best is None or gw * gh < int(best.get("Width")) * int(best.get("Height")):
                best = g
    return best


def _decorate_table(form, canvases, blocks, bname, cols) -> None:
    import xml.etree.ElementTree as ET
    blk = next(b for b in blocks if b.get("Name") == bname)
    rows = int(blk.get("RecordsDisplayCount", "1"))
    cv = canvases.get(cols[0].get("CanvasName"))
    if cv is None:
        return
    y0 = min(int(i.get("YPosition")) for i in cols)
    h = int(cols[0].get("Height", "26"))
    gap = int(cols[0].get("DistanceBetweenRecords", "0"))
    x0 = min(int(i.get("XPosition")) for i in cols) - 6
    x1 = max(int(i.get("XPosition")) + int(i.get("Width")) for i in cols) + 6
    items_h = [("band", x0, y0 - 24, x1 - x0, 22, BAND_CLR)]
    for k in range(rows):
        items_h.append((f"rule{k}", x0, y0 + k * (h + gap) + h + gap // 2, x1 - x0, 1, RULE_CLR))
    for tag, x, y, w, hh, clr in items_h:
        ET.SubElement(cv, _q("Graphics"), {
            "Name": f"T_{bname}_{tag}", "GraphicsType": "Rectangle", "XPosition": str(x), "YPosition": str(y),
            "Width": str(w), "Height": str(hh), "FillPattern": "solid", "ForegroundColor": clr, "BackColor": clr,
            "EdgePattern": "solid", "EdgeForegroundColor": clr, "EdgeBackColor": clr, "InternalLineWidth": "1"})


def _wire_empty(txt: str, bname: str, ename: str, overlay: bool = False) -> str:
    """In a loader of block BNAME: show the empty text after the clear, remove it when the first row arrives."""
    m = re.search(r"GO_BLOCK\('%s'\);\s*CLEAR_BLOCK\(NO_VALIDATE\);" % re.escape(bname), txt)
    if not m or "FIRST_RECORD;" not in txt[m.end():]:
        return txt
    msg = "No records to show."
    mm = re.search(r"IF v_(?:n|cnt) = 0 THEN\s*jf_common\.set_status\('((?:[^']|'')*)'\)", txt)
    if mm:
        msg = mm.group(1)
    head, rest = txt[:m.end()], txt[m.end():]
    if overlay:
        mi = re.search(r":CTL\.(\w*INFO\w*) :=", txt)
        if not mi:
            return txt
        return head + ("\n          IF NVL(v_total, 0) = 0 THEN\n            :CTL.%s := '%s';\n          END IF;"
                       % (mi.group(1), msg)) + rest
    rest = rest.replace("FIRST_RECORD;", ":CTL.%s := NULL;\n            FIRST_RECORD;" % ename, 1)
    return head + "\n          :CTL.%s := '%s';" % (ename, msg) + rest


def _prepare_orig(module) -> None:
    form = module.find(_q("FormModule"))
    if form is None:
        return
    for c in form.findall(_q("Canvas")):
        _ORIG_VX[id(c)] = int(c.get("ViewportXPosition", "0")) if c.get("CanvasType") == "Stacked" else 0


_orig_finalize = finalize


def finalize(module) -> None:  # noqa: F811 - wrapper records the design origins before they are moved
    _prepare_orig(module)
    _orig_finalize(module)
