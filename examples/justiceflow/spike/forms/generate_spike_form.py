#!/usr/bin/env python3
"""
generate_spike_form.py (CLI)
============================

Purpose:
    Generate the JusticeFlow Wave 2 spike Form XML (`jf_spike_fmb.xml`).
    - Pixel layout on a 1400 x 680 canvas (1400 x 900 FSAL frame).
    - Theme visual attributes copied from `bcds_theme_olb.xml` (applying-bc-design-system).
    - ZERO database blocks: every block has DatabaseBlock="false" and calls JF_API.* PL/SQL packages only.
    - Integrates both custom Java beans: `jf.components.JfProcessBar` and `jf.components.JfActivityTimeline`.

Usage:
    python3 generate_spike_form.py --theme <theme-dir>/bcds_theme_olb.xml --out <src-dir>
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

W, H = 1400, 680
ROW = 28


def q(tag: str) -> str:
    return f"{{{NS}}}{tag}"


def el(parent: Optional[ET.Element], tag: str, **attrs) -> ET.Element:
    clean = {k: str(v) for k, v in attrs.items() if v is not None}
    return ET.SubElement(parent, q(tag), clean) if parent is not None else ET.Element(q(tag), clean)


def plsql(text: str) -> str:
    lines = text.strip("\n").splitlines()
    pad = min((len(line) - len(line.lstrip()) for line in lines if line.strip()), default=0)
    return "\n".join(line[pad:] for line in lines)


def trigger(parent: ET.Element, name: str, code: str) -> None:
    el(parent, "Trigger", Name=name, TriggerText=plsql(code))


def prompt_attrs(prompt: Optional[str]) -> Dict[str, str]:
    if not prompt:
        return {}
    return dict(
        Prompt=prompt,
        PromptAttachmentEdge="Top",
        PromptAttachmentOffset="4",
        PromptAlign="Start",
        PromptVisualAttributeName="BCDS_VA_PROMPT",
    )


def display_item(
    block: ET.Element,
    name: str,
    x: int,
    y: int,
    w: int,
    h: int = ROW,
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
        CanvasName="CV",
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
    h: int = ROW,
    **extra,
) -> ET.Element:
    attrs = dict(
        ItemType="Text Item",
        DataType=dtype,
        MaximumLength=length,
        CanvasName="CV",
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
    w: int = 160,
    role: str = "PRIMARY",
    code: Optional[str] = None,
) -> ET.Element:
    item = el(
        block,
        "Item",
        Name=name,
        ItemType="Push Button",
        Label=label,
        CanvasName="CV",
        XPosition=x,
        YPosition=y,
        Width=w,
        Height=34,
        VisualAttributeName=f"BCDS_VA_BUTTON_{role}",
        MouseNavigate="true",
    )
    if code:
        trigger(item, "WHEN-BUTTON-PRESSED", code)
    return item


def program_unit(form: ET.Element, name: str, code: str) -> None:
    body = plsql(code)
    kind = "Function" if body.upper().startswith("FUNCTION") else "Procedure"
    el(form, "ProgramUnit", Name=name, ProgramUnitType=kind, ProgramUnitText=body)


def theme_visual_attributes(theme: Path) -> List[ET.Element]:
    root = ET.parse(theme).getroot()
    vas = list(root.iter(q("VisualAttribute")))
    if not vas:
        raise SystemExit(f"FAIL  no VisualAttribute in {theme}")
    return vas


def build_spike_form(theme_vas: List[ET.Element]) -> ET.Element:
    module = el(None, "Module", version=VERSION)
    form = el(module, "FormModule", Name="JF_SPIKE", Title="JusticeFlow - Wave 2 Spike", ConsoleWindow="WIN")
    el(
        form,
        "Coordinate",
        CharacterCellWidth="8",
        RealUnit="Pixel",
        DefaultFontScaling="true",
        CharacterCellHeight="16",
        CoordinateSystem="Real",
    )
    el(form, "AttachedLibrary", Name="JF_SPIKE_COMMON", LibraryLocation="jf_spike_common", LibrarySource="File")
    el(
        form,
        "ModuleParameter",
        Name="UI_TRACE",
        ParameterDataType="Char",
        ParameterInitializeValue="N",
        Comment="Test trace mode: Y writes UI trace log (launch with --param otherparams=UI_TRACE=Y)",
    )

    # ------------------------------------------------------------------ CTL block (non-database)
    ctl = el(form, "Block", Name="CTL", DatabaseBlock="false", RecordsDisplayCount="1")
    display_item(ctl, "HEADER_TITLE", 0, 0, 1080, h=52, va="TITLE", length=120)
    display_item(ctl, "CALLER_ID", 1080, 0, 320, h=52, va="TITLE", length=80)

    # Process Bar Bean Area (720 x 40)
    bar = el(
        ctl,
        "Item",
        Name="BAR",
        ItemType="Bean Area",
        ImplementationClass="jf.components.JfProcessBar",
        CanvasName="CV",
        XPosition="24",
        YPosition="68",
        Width="720",
        Height="40",
        KeyboardNavigable="false",
    )
    trigger(
        bar,
        "WHEN-CUSTOM-ITEM-EVENT",
        """
        DECLARE
          v_params ParamList := GET_PARAMETER_LIST(:SYSTEM.CUSTOM_ITEM_EVENT_PARAMETERS);
          v_type   NUMBER;
          v_stage  VARCHAR2(200);
          v_label  VARCHAR2(200);
          v_msg    VARCHAR2(400);
        BEGIN
          IF :SYSTEM.CUSTOM_ITEM_EVENT = 'STAGE_CLICKED' THEN
            GET_PARAMETER_ATTR(v_params, 'STAGE', v_type, v_stage);
            GET_PARAMETER_ATTR(v_params, 'STAGE_LABEL', v_type, v_label);
            IF :DETAIL.CASE_ID IS NULL THEN
              :CTL.STATUS_MSG := 'No active case selected.';
              RETURN;
            END IF;
            BEGIN
              jf_api.jf_spike_api.handle_ui_action(:DETAIL.CASE_ID, 'OPEN_STAGE', NULL, v_msg);
              :CTL.STATUS_MSG := 'Stage ' || NVL(v_stage, '?') || ' (' || NVL(v_label, '') || '): ' || v_msg;
              jf_spike_common.trace_line('STAGE_CLICKED stage=' || v_stage || ' msg=' || v_msg);
            EXCEPTION
              WHEN OTHERS THEN
                :CTL.STATUS_MSG := jf_spike_common.safe_error_message(SQLERRM);
                jf_spike_common.trace_line('STAGE_CLICKED_ERR ' || :CTL.STATUS_MSG);
            END;
          END IF;
        END;
        """,
    )

    # Action buttons row
    push_button(ctl, "BTN_REFRESH", "Refresh", 770, 71, w=130, role="PRIMARY", code="load_list;")
    push_button(
        ctl,
        "BTN_OPEN",
        "Open Selected",
        912,
        71,
        w=150,
        role="PRIMARY",
        code="""
        BEGIN
          IF :RESULTS.CASE_ID IS NOT NULL THEN
            load_detail(:RESULTS.CASE_ID);
          ELSE
            clear_detail;
            :CTL.STATUS_MSG := 'No case selected.';
          END IF;
        END;
        """,
    )
    push_button(
        ctl,
        "BTN_FORGED",
        "Test Forged Action",
        1074,
        71,
        w=180,
        role="SECONDARY",
        code="""
        DECLARE
          v_msg VARCHAR2(400);
        BEGIN
          jf_api.jf_spike_api.handle_ui_action(NVL(:DETAIL.CASE_ID, 0), 'FORGED_CMD', NULL, v_msg);
          :CTL.STATUS_MSG := 'UNEXPECTED ALLOW: ' || v_msg;
          jf_spike_common.trace_line('FORGED_CMD_UNEXPECTED ' || v_msg);
        EXCEPTION
          WHEN OTHERS THEN
            :CTL.STATUS_MSG := jf_spike_common.safe_error_message(SQLERRM);
            jf_spike_common.trace_line('FORGED_CMD_DENIED ' || :CTL.STATUS_MSG);
        END;
        """,
    )

    # Activity Timeline Bean Area (520 x 260) on right side
    tl = el(
        ctl,
        "Item",
        Name="TIMELINE",
        ItemType="Bean Area",
        ImplementationClass="jf.components.JfActivityTimeline",
        CanvasName="CV",
        XPosition="856",
        YPosition="316",
        Width="520",
        Height="260",
        KeyboardNavigable="false",
    )
    trigger(
        tl,
        "WHEN-CUSTOM-ITEM-EVENT",
        """
        DECLARE
          v_params ParamList := GET_PARAMETER_LIST(:SYSTEM.CUSTOM_ITEM_EVENT_PARAMETERS);
          v_type   NUMBER;
          v_evt_id VARCHAR2(128);
          v_action VARCHAR2(128);
          v_num_id NUMBER := NULL;
          v_msg    VARCHAR2(400);
        BEGIN
          IF :SYSTEM.CUSTOM_ITEM_EVENT = 'TIMELINE_SELECTED' THEN
            GET_PARAMETER_ATTR(v_params, 'EVENT_ID', v_type, v_evt_id);
            GET_PARAMETER_ATTR(v_params, 'ACTION_CODE', v_type, v_action);
            IF :DETAIL.CASE_ID IS NULL THEN
              :CTL.STATUS_MSG := 'No active case selected.';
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
              jf_api.jf_spike_api.handle_ui_action(:DETAIL.CASE_ID, 'SELECT_EVENT', v_num_id, v_msg);
              :CTL.STATUS_MSG := 'Event ' || NVL(v_evt_id, '-') || ': ' || v_msg;
              jf_spike_common.trace_line('TIMELINE_SELECTED evt=' || v_evt_id || ' msg=' || v_msg);
            EXCEPTION
              WHEN OTHERS THEN
                :CTL.STATUS_MSG := jf_spike_common.safe_error_message(SQLERRM);
                jf_spike_common.trace_line('TIMELINE_SELECTED_ERR ' || :CTL.STATUS_MSG);
            END;
          END IF;
        END;
        """,
    )

    # Status message bar at bottom
    display_item(ctl, "STATUS_MSG", 24, 608, 1352, h=38, va="CANVAS", prompt="Status", length=400)

    # ------------------------------------------------------------------ RESULTS block (non-database, 6 rows)
    res = el(
        form,
        "Block",
        Name="RESULTS",
        DatabaseBlock="false",
        RecordsDisplayCount="6",
        QueryAllowed="false",
        DeleteAllowed="false",
    )
    text_item(res, "CASE_ID", 24, 140, 100, "Case ID", length=12, dtype="Number",
              UpdateAllowed="false", DistanceBetweenRecords="2")
    text_item(res, "CASE_REF", 132, 140, 160, "Case Ref", length=40,
              UpdateAllowed="false", DistanceBetweenRecords="2")
    text_item(res, "REGION_CODE", 300, 140, 110, "Region", length=20,
              UpdateAllowed="false", DistanceBetweenRecords="2")
    text_item(res, "STATUS_CODE", 418, 140, 130, "Status", length=30,
              UpdateAllowed="false", DistanceBetweenRecords="2")
    text_item(res, "VERSION_NO", 556, 140, 80, "Ver", length=10, dtype="Number",
              UpdateAllowed="false", DistanceBetweenRecords="2")
    text_item(res, "TITLE", 644, 140, 732, "Title", length=200,
              UpdateAllowed="false", DistanceBetweenRecords="2")
    trigger(
        res,
        "WHEN-MOUSE-DOUBLECLICK",
        """
        BEGIN
          IF :RESULTS.CASE_ID IS NOT NULL THEN
            load_detail(:RESULTS.CASE_ID);
          END IF;
        END;
        """,
    )

    # ------------------------------------------------------------------ DETAIL block (non-database, single row)
    det = el(form, "Block", Name="DETAIL", DatabaseBlock="false", RecordsDisplayCount="1")
    text_item(det, "CASE_ID", 24, 340, 90, "Case ID", length=12, dtype="Number", UpdateAllowed="false")
    display_item(det, "CASE_REF", 126, 340, 180, prompt="Case Ref", length=40)
    display_item(det, "REGION_CODE", 318, 340, 120, prompt="Region", length=20)
    display_item(det, "STATUS_CODE", 450, 340, 150, prompt="Status", length=30)
    display_item(det, "VERSION_NO", 612, 340, 90, prompt="Version", length=10, dtype="Number")
    text_item(det, "NEW_TITLE", 24, 412, 780, "Case Title (Editable)", length=200)
    push_button(det, "BTN_SAVE", "Save (Commit)", 24, 468, w=170, role="PRIMARY", code="save_detail;")
    push_button(det, "BTN_DISCARD", "Discard (Rollback)", 210, 468, w=190, role="SECONDARY", code="discard_detail;")

    # ------------------------------------------------------------------ Canvas & Window
    el(
        form,
        "Canvas",
        Name="CV",
        CanvasType="Content",
        WindowName="WIN",
        Width=W,
        Height=H,
        ViewportWidth=W,
        ViewportHeight=H,
        VisualAttributeName="BCDS_VA_CANVAS",
        BackColor="gray4",
    )
    el(form, "Window", Name="WIN", Title="JusticeFlow - Wave 2 Spike", Width=W, Height=H,
       PrimaryCanvas="CV", BackColor="gray4")

    for va in theme_vas:
        form.append(va)

    # ------------------------------------------------------------------ Program Units
    program_unit(
        form,
        "CLEAR_DETAIL",
        """
        PROCEDURE clear_detail IS
        BEGIN
          :DETAIL.CASE_ID := NULL;
          :DETAIL.CASE_REF := NULL;
          :DETAIL.REGION_CODE := NULL;
          :DETAIL.STATUS_CODE := NULL;
          :DETAIL.VERSION_NO := NULL;
          :DETAIL.NEW_TITLE := NULL;
          SET_CUSTOM_PROPERTY('CTL.BAR', 1, 'STAGES', 'Intake|Review|Decision');
          SET_CUSTOM_PROPERTY('CTL.BAR', 1, 'STATES', 'unknown|unknown|unknown');
          SET_CUSTOM_PROPERTY('CTL.BAR', 1, 'SELECTED', '0');
          SET_CUSTOM_PROPERTY('CTL.TIMELINE', 1, 'TITLE', 'Authorized Activity');
          SET_CUSTOM_PROPERTY('CTL.TIMELINE', 1, 'ITEMS', '');
        END clear_detail;
        """,
    )

    program_unit(
        form,
        "LOAD_DETAIL",
        """
        PROCEDURE load_detail(p_case_id IN NUMBER) IS
          v_ref    VARCHAR2(40);
          v_title  VARCHAR2(200);
          v_region VARCHAR2(20);
          v_status VARCHAR2(30);
          v_ver    NUMBER;
          v_stages VARCHAR2(400);
          v_states VARCHAR2(400);
          v_tl     VARCHAR2(32000);
        BEGIN
          jf_api.jf_spike_api.get_case_detail(
            p_case_id,
            v_ref,
            v_title,
            v_region,
            v_status,
            v_ver,
            v_stages,
            v_states,
            v_tl
          );
          :DETAIL.CASE_ID := p_case_id;
          :DETAIL.CASE_REF := v_ref;
          :DETAIL.REGION_CODE := v_region;
          :DETAIL.STATUS_CODE := v_status;
          :DETAIL.VERSION_NO := v_ver;
          :DETAIL.NEW_TITLE := v_title;

          SET_CUSTOM_PROPERTY('CTL.BAR', 1, 'STAGES', NVL(v_stages, 'Intake|Review|Decision'));
          SET_CUSTOM_PROPERTY('CTL.BAR', 1, 'STATES', NVL(v_states, 'unknown|unknown|unknown'));
          SET_CUSTOM_PROPERTY('CTL.BAR', 1, 'SELECTED', '2');
          SET_CUSTOM_PROPERTY('CTL.TIMELINE', 1, 'TITLE', 'Authorized Activity - ' || NVL(v_ref, ''));
          SET_CUSTOM_PROPERTY('CTL.TIMELINE', 1, 'ITEMS', NVL(v_tl, ''));
          :CTL.STATUS_MSG := 'Loaded ' || v_ref || ' (v' || TO_CHAR(v_ver) || ').';
          jf_spike_common.trace_line('LOAD_DETAIL ok case=' || TO_CHAR(p_case_id) || ' ref=' || v_ref || ' ver=' || TO_CHAR(v_ver));
        EXCEPTION
          WHEN OTHERS THEN
            clear_detail;
            :CTL.STATUS_MSG := jf_spike_common.safe_error_message(SQLERRM);
            jf_spike_common.trace_line('LOAD_DETAIL err ' || :CTL.STATUS_MSG);
        END load_detail;
        """,
    )

    program_unit(
        form,
        "LOAD_LIST",
        """
        PROCEDURE load_list IS
          v_total    NUMBER := 0;
          v_count    NUMBER := 0;
          v_ids      jf_api.jf_types.t_num_tab;
          v_refs     jf_api.jf_types.t_vc2_tab;
          v_titles   jf_api.jf_types.t_vc2_tab;
          v_regions  jf_api.jf_types.t_vc2_tab;
          v_statuses jf_api.jf_types.t_vc2_tab;
          v_versions jf_api.jf_types.t_num_tab;
          v_first_id NUMBER := NULL;
        BEGIN
          jf_api.jf_spike_api.list_cases_page(
            1, 20, v_total, v_count,
            v_ids, v_refs, v_titles, v_regions, v_statuses, v_versions
          );
          GO_BLOCK('RESULTS');
          CLEAR_BLOCK(NO_VALIDATE);
          IF v_count > 0 THEN
            FOR i IN 1 .. v_count LOOP
              IF i > 1 THEN
                NEXT_RECORD;
              END IF;
              :RESULTS.CASE_ID := v_ids(i);
              :RESULTS.CASE_REF := v_refs(i);
              :RESULTS.TITLE := v_titles(i);
              :RESULTS.REGION_CODE := v_regions(i);
              :RESULTS.STATUS_CODE := v_statuses(i);
              :RESULTS.VERSION_NO := v_versions(i);
              IF i = 1 THEN
                v_first_id := v_ids(i);
              END IF;
            END LOOP;
            FIRST_RECORD;
            load_detail(v_first_id);
          ELSE
            clear_detail;
            :CTL.STATUS_MSG := 'No authorized cases found for ' || USER || '.';
          END IF;
          jf_spike_common.trace_line('LOAD_LIST count=' || TO_CHAR(v_count) || ' total=' || TO_CHAR(v_total));
        EXCEPTION
          WHEN OTHERS THEN
            clear_detail;
            :CTL.STATUS_MSG := jf_spike_common.safe_error_message(SQLERRM);
            jf_spike_common.trace_line('LOAD_LIST err ' || :CTL.STATUS_MSG);
        END load_list;
        """,
    )

    program_unit(
        form,
        "SAVE_DETAIL",
        """
        PROCEDURE save_detail IS
          v_case_id NUMBER := :DETAIL.CASE_ID;
          v_new_ver NUMBER;
          v_corr_id VARCHAR2(128);
        BEGIN
          IF v_case_id IS NULL THEN
            :CTL.STATUS_MSG := 'No active case to save.';
            RETURN;
          END IF;
          jf_api.jf_spike_api.update_case_title(
            v_case_id,
            :DETAIL.VERSION_NO,
            :DETAIL.NEW_TITLE,
            v_new_ver,
            v_corr_id
          );
          FORMS_DDL('COMMIT');
          IF NOT FORM_SUCCESS THEN
            :CTL.STATUS_MSG := 'Commit failed.';
            jf_spike_common.trace_line('COMMIT_FAIL');
            RETURN;
          END IF;
          load_list;
          load_detail(v_case_id);
          :CTL.STATUS_MSG := 'Saved v' || TO_CHAR(v_new_ver) || ' (corr ' || NVL(v_corr_id, '-') || ').';
          jf_spike_common.trace_line('COMMIT_OK case=' || TO_CHAR(v_case_id) || ' ver=' || TO_CHAR(v_new_ver));
        EXCEPTION
          WHEN OTHERS THEN
            FORMS_DDL('ROLLBACK');
            :CTL.STATUS_MSG := jf_spike_common.safe_error_message(SQLERRM);
            jf_spike_common.trace_line('SAVE_ERR ' || :CTL.STATUS_MSG);
        END save_detail;
        """,
    )

    program_unit(
        form,
        "DISCARD_DETAIL",
        """
        PROCEDURE discard_detail IS
          v_case_id NUMBER := :DETAIL.CASE_ID;
        BEGIN
          FORMS_DDL('ROLLBACK');
          IF v_case_id IS NOT NULL THEN
            load_detail(v_case_id);
          END IF;
          :CTL.STATUS_MSG := 'Changes discarded (rolled back).';
          jf_spike_common.trace_line('ROLLBACK_OK');
        EXCEPTION
          WHEN OTHERS THEN
            :CTL.STATUS_MSG := jf_spike_common.safe_error_message(SQLERRM);
            jf_spike_common.trace_line('ROLLBACK_ERR ' || :CTL.STATUS_MSG);
        END discard_detail;
        """,
    )

    # ------------------------------------------------------------------ Form-level triggers
    trigger(
        form,
        "WHEN-NEW-FORM-INSTANCE",
        """
        BEGIN
          jf_spike_common.set_trace(:PARAMETER.UI_TRACE);
          :CTL.HEADER_TITLE := 'JusticeFlow — Wave 2 Spike';
          :CTL.CALLER_ID := 'Caller: ' || USER;
          jf_spike_common.apply_palette;
          SET_CUSTOM_PROPERTY('CTL.BAR', 1, 'STAGES', 'Intake|Review|Decision');
          SET_CUSTOM_PROPERTY('CTL.BAR', 1, 'STATES', 'unknown|unknown|unknown');
          SET_CUSTOM_PROPERTY('CTL.BAR', 1, 'FONT_SIZE', '13');
          SET_CUSTOM_PROPERTY('CTL.TIMELINE', 1, 'TITLE', 'Authorized Activity');
          SET_CUSTOM_PROPERTY('CTL.TIMELINE', 1, 'FONT_SIZE', '12');
          jf_spike_common.trace_line('FORM_START user=' || USER);
          load_list;
        END;
        """,
    )
    trigger(form, "ON-ERROR", "jf_spike_common.handle_error;")
    trigger(form, "ON-MESSAGE", "jf_spike_common.handle_message;")

    return module


def write_xml(module: ET.Element, path: Path) -> None:
    ET.indent(module, space="  ")
    path.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(module, encoding="unicode") + "\n",
        encoding="utf-8",
    )
    print(f"OK    {path}")


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Generate the JusticeFlow Wave 2 spike Form XML.")
    ap.add_argument("--theme", required=True, help="bcds_theme_olb.xml from generate_oracle_forms_theme.py")
    ap.add_argument("--out", required=True, help="Output directory for jf_spike_fmb.xml (outside the repository)")
    args = ap.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    vas = theme_visual_attributes(Path(args.theme))
    write_xml(build_spike_form([copy.deepcopy(v) for v in vas]), out / "jf_spike_fmb.xml")
    return 0


if __name__ == "__main__":
    sys.exit(main())
