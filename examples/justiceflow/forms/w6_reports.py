#!/usr/bin/env python3
"""
w6_reports.py (library)
=======================

Purpose:
    JF_REPORTS (screen code REPORTS, jf_reports_fmb.xml): the Wave 6 report workspace. The report
    catalogue (list_report_catalogue) with a Run button that creates a report job (jf_report_api.create_job,
    report code from the selected row, default time-to-live of 900 seconds) and then shows its status, and
    'My report jobs' (list_my_report_jobs) with Refresh and 'Check output' (get_output_meta: status, row
    count and a short hash).

Honesty: report output files are produced by the report service in Wave 7. Until then a job shows its real
    state and nothing more; there is deliberately no download button.

Save model (single-step, chosen for this form): creating a job is committed at once through DO_SAVE
    (FORMS_DDL('COMMIT')), because the report service can only see committed jobs. No Save / Discard pair.

Calls:
    JF_WORKSPACE_API.list_report_catalogue(o_count, o_codes, o_titles, o_scopes)
    JF_WORKSPACE_API.list_my_report_jobs(p_page, p_page_size, o_total, o_count, o_job_ids, o_codes, o_statuses,
        o_created_at, o_expires_at, o_row_counts)
    JF_REPORT_API.create_job(p_report_code, p_ttl_seconds, o_job_id)
    JF_REPORT_API.get_output_meta(p_job_id, o_status, o_row_count, o_output_hash)

Index:
    FORM_FILE, build
"""

import sys
from pathlib import Path
from typing import List

sys.path.insert(0, str(Path(__file__).resolve().parent))
from w6_common import (  # noqa: E402
    C_BG, C_MUTED, C_TEAL, C_WHITE, ET, MAIN_W, MAIN_X, ROW_H,
    card_rect, default_menu_triggers, display_item, el, ensure_canvas, fill_unit, finish_shell,
    make_shell, program_unit, push_button, static_text, text_item, trigger,
)

FORM_FILE = "jf_reports_fmb.xml"
GAP = 4

NICE_UNITS = """
FUNCTION nice(p_code IN VARCHAR2) RETURN VARCHAR2 IS
BEGIN
  RETURN INITCAP(REPLACE(NVL(p_code, ''), '_', ' '));
END nice;
"""

PLAIN_ERR_UNIT = """
FUNCTION plain_err(p_err IN VARCHAR2, p_load IN VARCHAR2 DEFAULT 'N') RETURN VARCHAR2 IS
  v VARCHAR2(400) := jf_common.safe_error_message(p_err);
BEGIN
  IF INSTR(v, 'ORA-20100') > 0 OR INSTR(v, 'JF-ACCESS-DENIED') > 0 THEN
    IF p_load = 'Y' THEN
      RETURN 'You do not have access to this workspace.';
    END IF;
    RETURN 'That is not available to you, or it does not exist.';
  ELSIF INSTR(v, 'ORA-20135') > 0 OR INSTR(v, 'JF-TXN-002') > 0 THEN
    RETURN 'Another user changed this record, refresh and try again.';
  END IF;
  IF SUBSTR(v, 1, 4) = 'ORA-' AND INSTR(v, ': ') > 0 THEN
    v := SUBSTR(v, INSTR(v, ': ') + 2);
  END IF;
  RETURN v;
END plain_err;
"""




def hid(blk: ET.Element, name: str, dtype: str = "Char", length: int = 80) -> ET.Element:
    """Item with no canvas: carries an id or version the user never sees."""
    return el(blk, "Item", Name=name, ItemType="Text Item", DataType=dtype, MaximumLength=length)


def card(cv: ET.Element, name: str, title: str, x: int, y: int, w: int, h: int) -> None:
    card_rect(cv, name, x, y, w, h)
    static_text(cv, name + "_T", title, x + 16, y + 10, size=1100)


def list_block(form: ET.Element, cv: ET.Element, block: str, title: str, x: int, y: int, w: int, rows: int,
               cols, hidden=(), height: int = 0) -> ET.Element:
    """Card plus a read-only multi-row non-database block; columns are (item, prompt, xoff, width, dtype, len)."""
    card(cv, "R_" + block, title, x, y, w, height or (56 + rows * (ROW_H + GAP) + 12))
    blk = el(form, "Block", Name=block, DatabaseBlock="false", RecordsDisplayCount=str(rows),
             QueryAllowed="false", DeleteAllowed="false", RecordVisualAttributeGroupName="BCDS_VA_CURRENT_RECORD")
    for item, prompt, xo, wd, dt, ln in cols:
        text_item(blk, item, x + 16 + xo, y + 52, wd, prompt, length=ln, dtype=dt, UpdateAllowed="false",
                  DistanceBetweenRecords=str(GAP))
    for name, dt, ln in hidden:
        hid(blk, name, dt, ln)
    return blk


def build(theme_vas: List[ET.Element]) -> ET.Element:
    module, form, ctl = make_shell(
        "JF_REPORTS", "JusticeFlow - Reports", "Workspaces / Reports", "Reports",
        "Request a report and check its status.",
        nav_index=0)
    cv = ensure_canvas(form)

    # ---- catalogue
    cat = list_block(
        form, cv, "CAT", "Available reports", MAIN_X, 146, MAIN_W, 6,
        [("C_TITLE", "Report", 0, 420, "Char", 120), ("C_SCOPE", "Covers", 428, 260, "Char", 80)],
        hidden=[("CODE", "Char", 50)])
    push_button(ctl, "BTN_RUN", "Run report", MAIN_X + MAIN_W - 16 - 150, 152, w=150, h=30, role="PRIMARY",
                BackColor=C_TEAL, ForegroundColor=C_WHITE, code="run_report;")

    # ---- my jobs
    jobs = list_block(
        form, cv, "JOBS", "My report jobs", MAIN_X, 402, MAIN_W, 5,
        [("J_TITLE", "Report", 0, 300, "Char", 120), ("J_STATUS", "Status", 308, 110, "Char", 30),
         ("J_CREATED", "Requested", 426, 160, "Char", 40), ("J_EXPIRES", "Expires", 594, 160, "Char", 40),
         ("J_ROWS", "Rows", 762, 80, "Number", 10)],
        hidden=[("JOB_ID", "Number", 12), ("J_CODE", "Char", 50)], height=232)
    display_item(ctl, "PAGE_NO", MAIN_X + 216 + 330, 410, 40, h=22, length=6, dtype="Number", InitializeValue="1",
                 ForegroundColor=C_MUTED, BackColor=C_BG, Justification="Right")
    display_item(ctl, "PAGE_INFO", MAIN_X + 216 + 378, 410, 240, h=22, length=60, ForegroundColor=C_MUTED,
                 BackColor=C_BG)
    push_button(ctl, "BTN_PREV", "Previous", MAIN_X + 216, 406, w=100, h=28, role="SECONDARY",
                code="load_jobs(GREATEST(NVL(TO_NUMBER(:CTL.PAGE_NO),1) - 1, 1));")
    push_button(ctl, "BTN_NEXT", "Next", MAIN_X + 324, 406, w=100, h=28, role="SECONDARY",
                code="load_jobs(NVL(TO_NUMBER(:CTL.PAGE_NO),1) + 1);")
    push_button(ctl, "BTN_REFRESH", "Refresh", MAIN_X + 432, 406, w=100, h=28, role="SECONDARY",
                code="load_jobs(NVL(TO_NUMBER(:CTL.PAGE_NO),1));")
    push_button(ctl, "BTN_CHECK", "Check output", MAIN_X + MAIN_W - 16 - 170, 406, w=170, h=30, role="SECONDARY",
                code="check_output;")
    display_item(ctl, "JOB_INFO", MAIN_X + 16, 608, MAIN_W - 32, h=22, length=300, BackColor=C_WHITE)

    # ================= PL/SQL ================================================================
    program_unit(form, "NICE", NICE_UNITS)
    program_unit(form, "PLAIN_ERR", PLAIN_ERR_UNIT)
    program_unit(form, "REPORT_TITLE", """
        FUNCTION report_title(p_code IN VARCHAR2, p_title IN VARCHAR2) RETURN VARCHAR2 IS
        BEGIN
          IF p_title IS NULL OR UPPER(p_title) = UPPER(p_code) THEN
            RETURN nice(p_code);
          END IF;
          RETURN p_title;
        END report_title;
        """)
    program_unit(form, "DO_SAVE", """
        PROCEDURE do_save IS
        BEGIN
          FORMS_DDL('COMMIT');
          IF FORM_SUCCESS THEN
            jf_common.set_dirty('N');
          ELSE
            jf_common.set_status('The report request could not be saved.');
          END IF;
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(plain_err(SQLERRM)); END do_save;
        """)

    c_decls = ["v_cd jf_api.jf_types.t_vc2_tab", "v_ti jf_api.jf_types.t_vc2_tab", "v_sc jf_api.jf_types.t_vc2_tab"]
    c_call = """jf_api.jf_workspace_api.list_report_catalogue(v_cnt, v_cd, v_ti, v_sc);
          v_total := v_cnt;
          FOR k IN 1 .. v_cnt LOOP
            v_ti(k) := report_title(v_cd(k), v_ti(k));
            IF UPPER(SUBSTR(v_sc(k), 1, 6)) = 'SCOPE=' THEN
              v_sc(k) := 'Region ' || INITCAP(SUBSTR(v_sc(k), 7));
            END IF;
          END LOOP;"""
    program_unit(form, "FILL_CAT", fill_unit(
        "fill_cat", "CAT", c_decls, c_call,
        [("CODE", "v_cd"), ("C_TITLE", "v_ti"), ("C_SCOPE", "v_sc")], paged=False))
    program_unit(form, "LOAD_CAT", """
        PROCEDURE load_cat IS
        BEGIN
          :CTL.STATUS_PILL := 'Ready';
          fill_cat;
          IF :CTL.STATUS_PILL = 'Restricted' THEN
            jf_common.set_status(plain_err(NAME_IN('CTL.STATUS_MSG'), 'Y'));
          ELSIF :CAT.CODE IS NULL THEN
            jf_common.set_status('No reports are available to you.');
          END IF;
        END load_cat;
        """)

    j_decls = ["v_ids jf_api.jf_types.t_num_tab", "v_cd jf_api.jf_types.t_vc2_tab", "v_st jf_api.jf_types.t_vc2_tab",
               "v_cr jf_api.jf_types.t_vc2_tab", "v_ex jf_api.jf_types.t_vc2_tab", "v_rc jf_api.jf_types.t_num_tab",
               "v_ti jf_api.jf_types.t_vc2_tab"]
    j_call = """jf_api.jf_workspace_api.list_my_report_jobs(v_pg, 5, v_total, v_cnt, v_ids, v_cd, v_st, v_cr, v_ex, v_rc);
          FOR k IN 1 .. v_cnt LOOP
            v_ti(k) := nice(v_cd(k));
            v_st(k) := nice(v_st(k));
          END LOOP;"""
    program_unit(form, "FILL_JOBS", fill_unit(
        "fill_jobs", "JOBS", j_decls, j_call,
        [("JOB_ID", "v_ids"), ("J_CODE", "v_cd"), ("J_TITLE", "v_ti"), ("J_STATUS", "v_st"), ("J_CREATED", "v_cr"),
         ("J_EXPIRES", "v_ex"), ("J_ROWS", "v_rc")],
        after=":CTL.JOB_INFO := NULL;"))
    program_unit(form, "LOAD_JOBS", """
        PROCEDURE load_jobs(p_page IN NUMBER) IS
        BEGIN
          fill_jobs(p_page);
          IF :CTL.STATUS_PILL = 'Restricted' THEN
            jf_common.set_status(plain_err(NAME_IN('CTL.STATUS_MSG'), 'Y'));
          ELSIF :JOBS.JOB_ID IS NULL THEN
            :CTL.JOB_INFO := 'No report jobs yet. Choose a report above and press Run report.';
          END IF;
        END load_jobs;
        """)

    program_unit(form, "SHOW_META", """
        PROCEDURE show_meta(p_job IN NUMBER, p_title IN VARCHAR2) IS
          v_status VARCHAR2(40);
          v_rows   NUMBER;
          v_hash   VARCHAR2(100);
        BEGIN
          jf_api.jf_report_api.get_output_meta(p_job, v_status, v_rows, v_hash);
          :CTL.JOB_INFO := p_title || ': status ' || nice(v_status) || ', rows ' || TO_CHAR(NVL(v_rows, 0)) ||
                           CASE WHEN v_hash IS NULL THEN ', no output yet'
                                ELSE ', output fingerprint ' || SUBSTR(v_hash, 1, 12) END ||
                           '. The report service produces the output file in Wave 7.';
        END show_meta;
        """)
    program_unit(form, "RUN_REPORT", """
        PROCEDURE run_report IS
          v_job   NUMBER;
          v_title VARCHAR2(120) := :CAT.C_TITLE;
        BEGIN
          IF :CAT.CODE IS NULL THEN
            jf_common.set_status('Select a report first.');
            RETURN;
          END IF;
          jf_api.jf_report_api.create_job(:CAT.CODE, 900, v_job);
          do_save;
          jf_common.trace_line('RUN_REPORT job=' || TO_CHAR(v_job) || ' code=' || :CAT.CODE);
          load_jobs(1);
          BEGIN
            show_meta(v_job, v_title);
          EXCEPTION
            WHEN OTHERS THEN
              :CTL.JOB_INFO := v_title || ': requested; its status could not be read yet.';
          END;
          jf_common.set_status('Report requested and saved.');
        EXCEPTION
          WHEN OTHERS THEN
            jf_common.set_status(plain_err(SQLERRM));
        END run_report;
        """)
    program_unit(form, "CHECK_OUTPUT", """
        PROCEDURE check_output IS
        BEGIN
          IF :JOBS.JOB_ID IS NULL THEN
            jf_common.set_status('Select a report job first.');
            RETURN;
          END IF;
          show_meta(:JOBS.JOB_ID, :JOBS.J_TITLE);
          jf_common.trace_line('CHECK_OUTPUT job=' || TO_CHAR(:JOBS.JOB_ID));
          jf_common.set_status('Job checked.');
        EXCEPTION
          WHEN OTHERS THEN
            jf_common.set_status(plain_err(SQLERRM));
        END check_output;
        """)
    program_unit(form, "REFRESH_ALL", """
        PROCEDURE refresh_all IS
        BEGIN
          load_cat;
          load_jobs(NVL(TO_NUMBER(:CTL.PAGE_NO), 1));
        END refresh_all;
        """)
    trigger(form, "WHEN-NEW-FORM-INSTANCE", """
        BEGIN
          DEFAULT_VALUE(NVL(:PARAMETER.UI_TRACE, 'N'), 'GLOBAL.JF_UI_TRACE');
          GO_BLOCK('CAT');
          jf_common.start_shell('Reports', 'REPORTS');
          load_cat;
          IF :CTL.STATUS_PILL <> 'Restricted' THEN
            load_jobs(1);
          END IF;
          GO_BLOCK('CAT');
        END;
        """)
    default_menu_triggers(form, refresh_code="refresh_all;")
    finish_shell(form, "JusticeFlow - Reports", theme_vas)
    return module
