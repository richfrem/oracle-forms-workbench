#!/usr/bin/env python3
"""
w6_documents.py (library)
=========================

Purpose:
    JF_DOCUMENTS (screen code DOCUMENTS, jf_documents_fmb.xml): the Wave 6 document workspace for the
    police and Crown roles. Two sections switched by tab buttons (stacked canvases):
      - Documents: paged list (list_documents_page), versions of the selected document
        (list_document_versions), a safe-metadata card, 'Check content' (download_document into a
        local BLOB, byte count and hash comparison, never shown or written) and 'Release this version'.
      - Add a document: case reference, category, file name and pasted text (create_document).

Save model (single-step, chosen for this form): every successful mutation, and the audited
    'Check content' retrieval, is committed at once through DO_SAVE (FORMS_DDL('COMMIT')). There is no
    Save / Discard pair on this screen. A refusal from the API is shown as a plain sentence and nothing
    is committed.

Calls (JF_API.JF_WORKSPACE_API unless noted):
    list_documents_page(p_page, p_page_size, o_total, o_count, o_doc_ids, o_corr_ids, o_categories,
        o_tiers, o_active_vers, o_names, o_sizes, o_uploaded_at, o_row_versions)
    list_document_versions(p_document_id, o_count, o_ver_nos, o_names, o_mimes, o_sizes, o_sha_short,
        o_uploaded_by, o_uploaded_at)
    create_document(p_correlation_id, p_category, p_file_name, p_mime_type, p_text_content,
        o_document_id, o_doc_ver_id)
    JF_DOCUMENT_API.download_document(p_document_id, o_content_blob, o_mime_type, o_sanitized_name)
    JF_DOCUMENT_API.get_document_meta(p_document_id, o_category, o_tier, o_active_ver, o_sanitized_name,
        o_sha256)
    JF_DOCUMENT_API.release_document_version(p_doc_ver_id, p_recipient_ctx, p_release_class,
        o_doc_release_id)

Gap WS-GAP-1 closed by WO-6E (sql/16): list_document_versions returns o_doc_ver_ids (t_num_tab) right after
    o_ver_nos, so VERSION_IDS_AVAILABLE is True and 'Release this version' passes the selected version id.

Index:
    FORM_FILE, VERSION_IDS_AVAILABLE, build
"""

import sys
from pathlib import Path
from typing import List

sys.path.insert(0, str(Path(__file__).resolve().parent))
from w6_common import (  # noqa: E402
    C_BG, C_BORDER, C_MUTED, C_NAVY, C_TEAL, C_WHITE, ET, MAIN_W, MAIN_X, ROW_H,
    card_rect, default_menu_triggers, display_item, el, ensure_canvas, fill_unit, finish_shell,
    make_shell, program_unit, push_button, static_text, text_item, trigger,
)

FORM_FILE = "jf_documents_fmb.xml"
VERSION_IDS_AVAILABLE = True       # list_document_versions returns o_doc_ver_ids right after o_ver_nos (WO-6E, sql/16)

TAB_Y = 146
SEC_Y = 176                        # stacked canvas top; the tab underline lives on its first 3 px
SEC_H = 458
GAP = 4

NICE_UNITS = """
FUNCTION nice(p_code IN VARCHAR2) RETURN VARCHAR2 IS
BEGIN
  RETURN INITCAP(REPLACE(NVL(p_code, ''), '_', ' '));
END nice;
"""

TIER_UNIT = """
FUNCTION tier_word(p_tier IN VARCHAR2) RETURN VARCHAR2 IS
BEGIN
  RETURN CASE UPPER(NVL(p_tier, ''))
           WHEN 'P1' THEN 'Released notice'
           WHEN 'P2' THEN 'Working'
           WHEN 'P3' THEN 'Privileged'
           WHEN 'P4' THEN 'Sealed'
           ELSE nice(p_tier)
         END;
END tier_word;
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
    """Item with no canvas: carries an id, version or state the user never sees."""
    return el(blk, "Item", Name=name, ItemType="Text Item", DataType=dtype, MaximumLength=length)


def poplist(blk: ET.Element, name: str, x: int, y: int, w: int, prompt: str, values, canvas: str) -> ET.Element:
    """Poplist showing readable text; the code is the value."""
    item = text_item(blk, name, x, y, w, prompt, length=40, canvas=canvas, ItemType="List Item",
                     ListStyle="Poplist")
    for i, (label, value) in enumerate(values, 1):
        el(item, "ListItemElement", Index=i, Name=label, Value=value)
    return item


def stacked(form: ET.Element, name: str, visible: bool, tab_w: int, tab_x: int) -> ET.Element:
    """A section canvas below the tab strip with the underline of its own tab drawn on top."""
    cv = el(form, "Canvas", Name=name, CanvasType="Stacked", WindowName="WIN", Width=MAIN_W, Height=SEC_H,
            ViewportXPosition=MAIN_X, ViewportYPosition=SEC_Y, ViewportWidth=MAIN_W, ViewportHeight=SEC_H,
            Visible="true" if visible else "false", Bevel="None", VisualAttributeName="BCDS_VA_CANVAS",
            BackColor=C_BG)
    card_rect(cv, "UL_ALL", 0, 2, MAIN_W, 1, fill=C_BORDER, border=C_BORDER, radius=0)
    card_rect(cv, "UL_TAB", tab_x, 0, tab_w, 3, fill=C_TEAL, border=C_TEAL, radius=0)
    return cv


def card(cv: ET.Element, name: str, title: str, x: int, y: int, w: int, h: int) -> None:
    card_rect(cv, name, x, y, w, h)
    static_text(cv, name + "_T", title, x + 16, y + 10, size=1100)


def list_block(form: ET.Element, cv: ET.Element, cvname: str, block: str, title: str, x: int, y: int, w: int,
               rows: int, cols, hidden=()) -> ET.Element:
    """Card plus a read-only multi-row non-database block; columns are (item, prompt, xoff, width, dtype, len)."""
    card(cv, "R_" + block, title, x, y, w, 56 + rows * (ROW_H + GAP) + 12)
    blk = el(form, "Block", Name=block, DatabaseBlock="false", RecordsDisplayCount=str(rows),
             QueryAllowed="false", DeleteAllowed="false", RecordVisualAttributeGroupName="BCDS_VA_CURRENT_RECORD")
    for item, prompt, xo, wd, dt, ln in cols:
        text_item(blk, item, x + 16 + xo, y + 52, wd, prompt, length=ln, dtype=dt, canvas=cvname,
                  UpdateAllowed="false", DistanceBetweenRecords=str(GAP))
    for name, dt, ln in hidden:
        hid(blk, name, dt, ln)
    return blk


def pager(ctl: ET.Element, load_proc: str, x: int, y: int, cvname: str) -> None:
    """Previous / Next / Refresh plus 'Page n' text, on a given canvas."""
    display_item(ctl, "PAGE_NO", x + 330, y + 4, 40, h=22, canvas=cvname, length=6, dtype="Number",
                 InitializeValue="1", ForegroundColor=C_MUTED, BackColor=C_BG, Justification="Right")
    display_item(ctl, "PAGE_INFO", x + 378, y + 4, 240, h=22, canvas=cvname, length=60,
                 ForegroundColor=C_MUTED, BackColor=C_BG)
    push_button(ctl, "BTN_PREV", "Previous", x, y, w=100, h=28, canvas=cvname, role="SECONDARY",
                code=f"{load_proc}(GREATEST(NVL(TO_NUMBER(:CTL.PAGE_NO),1) - 1, 1));")
    push_button(ctl, "BTN_NEXT", "Next", x + 108, y, w=100, h=28, canvas=cvname, role="SECONDARY",
                code=f"{load_proc}(NVL(TO_NUMBER(:CTL.PAGE_NO),1) + 1);")
    push_button(ctl, "BTN_REFRESH", "Refresh", x + 216, y, w=100, h=28, canvas=cvname, role="SECONDARY",
                code=f"{load_proc}(NVL(TO_NUMBER(:CTL.PAGE_NO),1));")


def build(theme_vas: List[ET.Element]) -> ET.Element:
    module, form, ctl = make_shell(
        "JF_DOCUMENTS", "JusticeFlow - Documents", "Workspaces / Documents", "Documents",
        "Documents you may see, and release of their versions.",
        nav_index=0)
    ensure_canvas(form)

    # ---- tab strip (underline drawn on the section canvases)
    push_button(ctl, "BTN_TAB_DOCS", "Documents", MAIN_X, TAB_Y, w=150, h=30, role="SECONDARY",
                code="show_section(1);")
    push_button(ctl, "BTN_TAB_ADD", "Add a document", MAIN_X + 158, TAB_Y, w=170, h=30, role="SECONDARY",
                code="show_section(2);")
    hid(ctl, "BUSY", "Char", 1)
    hid(ctl, "D_STORED_HASH", "Char", 64)

    cv1 = stacked(form, "CV_DOCS", True, 150, 0)
    cv2 = stacked(form, "CV_ADD", False, 170, 158)

    # ================= Section 1: documents ==================================================
    docs = list_block(
        form, cv1, "CV_DOCS", "DOCS", "Documents you can see", 0, 10, 760, 5,
        [("CATEGORY", "Category", 0, 140, "Char", 60), ("TIER", "Sensitivity", 148, 90, "Char", 30),
         ("VER", "Ver", 246, 44, "Number", 6), ("FILE_NAME", "File name", 298, 190, "Char", 180),
         ("SIZE_KB", "Size (KB)", 496, 70, "Char", 20), ("UPLOADED", "Uploaded", 574, 130, "Char", 40)],
        hidden=[("DOC_ID", "Number", 12), ("CORR", "Char", 60), ("ROW_VER", "Number", 12)])
    trigger(docs, "WHEN-NEW-RECORD-INSTANCE", "show_doc_detail;\nschedule_versions;")
    pager(ctl, "load_docs", 0, 236, "CV_DOCS")

    vers = list_block(
        form, cv1, "CV_DOCS", "VERS", "Versions of the selected document", 0, 272, 760, 3,
        [("V_NO", "Ver", 0, 40, "Number", 6), ("V_NAME", "File name", 48, 150, "Char", 180),
         ("V_TYPE", "Type", 206, 90, "Char", 80), ("V_KB", "Size (KB)", 304, 60, "Char", 20),
         ("V_HASH", "Hash (short)", 372, 120, "Char", 20), ("V_BY", "Uploaded by", 500, 90, "Char", 120),
         ("V_WHEN", "When", 598, 120, "Char", 40)],
        hidden=[("DOC_VER_ID", "Number", 12)])

    # detail card (safe metadata only)
    card(cv1, "R_DET", "Selected document", 776, 10, 376, 218)
    display_item(ctl, "D_CASE", 792, 60, 164, canvas="CV_DOCS", prompt="Case reference", length=60, BackColor=C_WHITE)
    display_item(ctl, "D_CAT", 970, 60, 164, canvas="CV_DOCS", prompt="Category", length=60, BackColor=C_WHITE)
    display_item(ctl, "D_TIER", 792, 114, 164, canvas="CV_DOCS", prompt="Sensitivity", length=30, BackColor=C_WHITE)
    display_item(ctl, "D_VER", 970, 114, 164, canvas="CV_DOCS", prompt="Active version", length=10, BackColor=C_WHITE)
    display_item(ctl, "D_FILE", 792, 168, 224, canvas="CV_DOCS", prompt="File name", length=180, BackColor=C_WHITE)
    display_item(ctl, "D_SIZE", 1030, 168, 104, canvas="CV_DOCS", prompt="Size (KB)", length=20, BackColor=C_WHITE)

    # actions card
    card(cv1, "R_ACT", "Actions on the selected document", 776, 236, 376, 194)
    push_button(ctl, "BTN_CHECK", "Check content", 792, 276, w=130, h=30, canvas="CV_DOCS", role="SECONDARY",
                code="check_content;")
    display_item(ctl, "D_BYTES", 936, 278, 90, canvas="CV_DOCS", prompt="Bytes read", length=20, BackColor=C_WHITE)
    display_item(ctl, "D_HASHCHK", 1034, 278, 100, canvas="CV_DOCS", prompt="Hash", length=20, BackColor=C_WHITE)
    poplist(ctl, "REL_TO", 792, 340, 164, "Release to",
            [("Police", "POLICE"), ("Crown", "CROWN"), ("Court registry", "COURT_REGISTRY"),
             ("Court administration", "COURT_ADMIN"), ("Records", "RECORDS")], "CV_DOCS")
    poplist(ctl, "REL_CLASS", 970, 340, 164, "Release as", [("Released subset", "RELEASED_SUBSET")], "CV_DOCS")
    push_button(ctl, "BTN_RELEASE", "Release this version", 944, 384, w=190, h=30, canvas="CV_DOCS", role="PRIMARY",
                BackColor=C_TEAL, ForegroundColor=C_WHITE, code="release_version;")

    # ================= Section 2: add a document =============================================
    card(cv2, "R_ADD", "Add a document", 0, 10, MAIN_W, 300)
    text_item(ctl, "A_CORR", 16, 62, 300, "Case reference", length=60, canvas="CV_ADD")
    poplist(ctl, "A_CAT", 332, 62, 260, "Category", [("Evidence summary", "EVIDENCE_SUMMARY")], "CV_ADD")
    text_item(ctl, "A_FILE", 608, 62, 300, "File name", length=120, canvas="CV_ADD")
    text_item(ctl, "A_TEXT", 16, 130, 1120, "Content (plain text, pasted)", length=4000, h=110, canvas="CV_ADD",
              MultiLine="true")
    static_text(cv2, "T_ADD_HINT", "Stored as the first version of the document.",
                16 + 0, 262, size=950, weight="Medium", color=C_MUTED)
    push_button(ctl, "BTN_ADD_CLEAR", "Clear", 876, 270, w=120, h=30, canvas="CV_ADD", role="SECONDARY",
                code="clear_add;")
    push_button(ctl, "BTN_ADD_GO", "Add document", 1006, 270, w=130, h=30, canvas="CV_ADD", role="PRIMARY",
                BackColor=C_TEAL, ForegroundColor=C_WHITE, code="add_document;")

    # ================= PL/SQL ================================================================
    program_unit(form, "NICE", NICE_UNITS)
    program_unit(form, "TIER_WORD", TIER_UNIT)
    program_unit(form, "PLAIN_ERR", PLAIN_ERR_UNIT)

    program_unit(form, "DO_SAVE", """
        PROCEDURE do_save IS
        BEGIN
          FORMS_DDL('COMMIT');
          IF FORM_SUCCESS THEN
            jf_common.set_dirty('N');
          ELSE
            jf_common.set_status('The change could not be saved.');
          END IF;
        EXCEPTION WHEN OTHERS THEN jf_common.set_status(plain_err(SQLERRM)); END do_save;
        """)

    program_unit(form, "SHOW_SECTION", """
        PROCEDURE show_section(p_sec IN NUMBER) IS
        BEGIN
          GO_ITEM('CTL.BTN_TAB_DOCS');
          IF NVL(p_sec, 1) = 2 THEN
            HIDE_VIEW('CV_DOCS');
            SHOW_VIEW('CV_ADD');
            GO_ITEM('CTL.A_CORR');
          ELSE
            HIDE_VIEW('CV_ADD');
            SHOW_VIEW('CV_DOCS');
            GO_BLOCK('DOCS');
          END IF;
        END show_section;
        """)

    program_unit(form, "SHOW_DOC_DETAIL", """
        PROCEDURE show_doc_detail IS
        BEGIN
          :CTL.D_CASE := :DOCS.CORR;
          :CTL.D_CAT  := :DOCS.CATEGORY;
          :CTL.D_TIER := :DOCS.TIER;
          :CTL.D_VER  := TO_CHAR(:DOCS.VER);
          :CTL.D_FILE := :DOCS.FILE_NAME;
          :CTL.D_SIZE := :DOCS.SIZE_KB;
          :CTL.D_BYTES   := NULL;
          :CTL.D_HASHCHK := NULL;
        END show_doc_detail;
        """)

    program_unit(form, "SCHEDULE_VERSIONS", """
        PROCEDURE schedule_versions IS
          v_tm TIMER;
        BEGIN
          IF NVL(:CTL.BUSY, 'N') <> 'Y' THEN
            IF NOT ID_NULL(FIND_TIMER('T_VERS')) THEN
              DELETE_TIMER('T_VERS');
            END IF;
            v_tm := CREATE_TIMER('T_VERS', 250, NO_REPEAT);
          END IF;
        END schedule_versions;
        """)

    # documents list
    docs_decls = [
        "v_ids jf_api.jf_types.t_num_tab", "v_corrs jf_api.jf_types.t_vc2_tab", "v_cats jf_api.jf_types.t_vc2_tab",
        "v_tiers jf_api.jf_types.t_vc2_tab", "v_avers jf_api.jf_types.t_num_tab", "v_names jf_api.jf_types.t_vc2_tab",
        "v_sizes jf_api.jf_types.t_num_tab", "v_up jf_api.jf_types.t_vc2_tab", "v_rv jf_api.jf_types.t_num_tab",
        "v_kb jf_api.jf_types.t_vc2_tab"]
    docs_call = """jf_api.jf_workspace_api.list_documents_page(v_pg, 5, v_total, v_cnt, v_ids, v_corrs, v_cats, v_tiers,
            v_avers, v_names, v_sizes, v_up, v_rv);
          FOR k IN 1 .. v_cnt LOOP
            v_cats(k)  := nice(v_cats(k));
            v_tiers(k) := tier_word(v_tiers(k));
            v_kb(k)    := TO_CHAR(ROUND(NVL(v_sizes(k), 0) / 1024, 1));
          END LOOP;"""
    program_unit(form, "FILL_DOCS", fill_unit(
        "fill_docs", "DOCS", docs_decls, docs_call,
        [("DOC_ID", "v_ids"), ("CORR", "v_corrs"), ("CATEGORY", "v_cats"), ("TIER", "v_tiers"), ("VER", "v_avers"),
         ("FILE_NAME", "v_names"), ("SIZE_KB", "v_kb"), ("UPLOADED", "v_up"), ("ROW_VER", "v_rv")],
        after=":CTL.STATUS_PILL := TO_CHAR(v_total) || ' documents';\n          show_doc_detail;"))
    program_unit(form, "LOAD_DOCS", """
        PROCEDURE load_docs(p_page IN NUMBER) IS
        BEGIN
          :CTL.STATUS_PILL := 'Ready';
          fill_docs(p_page);
          IF :CTL.STATUS_PILL = 'Restricted' THEN
            jf_common.set_status(plain_err(NAME_IN('CTL.STATUS_MSG'), 'Y'));
          ELSE
            jf_common.set_status(NULL);
            load_versions;
          END IF;
        END load_docs;
        """)

    # versions list
    vers_decls = [
        "v_vn jf_api.jf_types.t_num_tab", "v_nm jf_api.jf_types.t_vc2_tab", "v_mi jf_api.jf_types.t_vc2_tab",
        "v_sz jf_api.jf_types.t_num_tab", "v_sha jf_api.jf_types.t_vc2_tab", "v_by jf_api.jf_types.t_vc2_tab",
        "v_wh jf_api.jf_types.t_vc2_tab", "v_kb jf_api.jf_types.t_vc2_tab", "v_vid jf_api.jf_types.t_num_tab"]
    vers_call = f""":CTL.D_STORED_HASH := NULL;
          jf_api.jf_workspace_api.list_document_versions(:DOCS.DOC_ID, v_cnt, v_vn, v_vid, v_nm, v_mi, v_sz, v_sha, v_by,
            v_wh);
          FOR k IN 1 .. v_cnt LOOP
            v_kb(k) := TO_CHAR(ROUND(NVL(v_sz(k), 0) / 1024, 1));
            IF v_vn(k) = :DOCS.VER THEN
              :CTL.D_STORED_HASH := v_sha(k);
            END IF;
          END LOOP;"""
    vcols = [("V_NO", "v_vn"), ("V_NAME", "v_nm"), ("V_TYPE", "v_mi"), ("V_KB", "v_kb"), ("V_HASH", "v_sha"),
             ("V_BY", "v_by"), ("V_WHEN", "v_wh")]
    if VERSION_IDS_AVAILABLE:
        vcols.append(("DOC_VER_ID", "v_vid"))
    program_unit(form, "FILL_VERS", fill_unit("fill_vers", "VERS", vers_decls, vers_call, vcols, paged=False))
    program_unit(form, "LOAD_VERSIONS", """
        PROCEDURE load_versions IS
          v_cur VARCHAR2(80) := NAME_IN('SYSTEM.CURSOR_ITEM');
        BEGIN
          :CTL.BUSY := 'Y';
          IF :DOCS.DOC_ID IS NULL THEN
            GO_BLOCK('VERS');
            CLEAR_BLOCK(NO_VALIDATE);
          ELSE
            fill_vers;
          END IF;
          IF v_cur IS NOT NULL THEN
            GO_ITEM(v_cur);
          ELSE
            GO_BLOCK('DOCS');
          END IF;
          :CTL.BUSY := 'N';
        EXCEPTION
          WHEN OTHERS THEN
            :CTL.BUSY := 'N';
            jf_common.set_status(plain_err(SQLERRM));
        END load_versions;
        """)

    program_unit(form, "CHECK_CONTENT", """
        PROCEDURE check_content IS
          v_blob  BLOB;
          v_mime  VARCHAR2(80);
          v_name  VARCHAR2(180);
          v_cat   VARCHAR2(60);
          v_tier  VARCHAR2(10);
          v_av    NUMBER;
          v_nm    VARCHAR2(180);
          v_sha   VARCHAR2(64);
          v_bytes NUMBER;
        BEGIN
          IF :DOCS.DOC_ID IS NULL THEN
            jf_common.set_status('Select a document first.');
            RETURN;
          END IF;
          jf_api.jf_document_api.download_document(:DOCS.DOC_ID, v_blob, v_mime, v_name);
          v_bytes := DBMS_LOB.GETLENGTH(v_blob);
          jf_api.jf_document_api.get_document_meta(:DOCS.DOC_ID, v_cat, v_tier, v_av, v_nm, v_sha);
          IF v_blob IS NOT NULL THEN
            BEGIN
              DBMS_LOB.FREETEMPORARY(v_blob);
            EXCEPTION WHEN OTHERS THEN NULL;
            END;
          END IF;
          :CTL.D_BYTES := TO_CHAR(NVL(v_bytes, 0));
          IF :CTL.D_STORED_HASH IS NULL THEN
            :CTL.D_HASHCHK := 'Not known';
          ELSIF LOWER(SUBSTR(v_sha, 1, LENGTH(:CTL.D_STORED_HASH))) = LOWER(:CTL.D_STORED_HASH) THEN
            :CTL.D_HASHCHK := 'Matches';
          ELSE
            :CTL.D_HASHCHK := 'Does not match';
          END IF;
          do_save;
          jf_common.trace_line('CHECK_CONTENT doc=' || TO_CHAR(:DOCS.DOC_ID) || ' bytes=' || TO_CHAR(NVL(v_bytes, 0)));
          jf_common.set_status('Content checked (not shown or saved). The retrieval has been recorded in the audit log.');
        EXCEPTION
          WHEN OTHERS THEN
            jf_common.set_status(plain_err(SQLERRM));
        END check_content;
        """)

    program_unit(form, "RELEASE_VERSION", """
        PROCEDURE release_version IS
          v_rel NUMBER;
        BEGIN
          IF :DOCS.DOC_ID IS NULL THEN
            jf_common.set_status('Select a document first.');
            RETURN;
          END IF;
          IF :CTL.REL_TO IS NULL OR :CTL.REL_CLASS IS NULL THEN
            jf_common.set_status('Choose who the version is released to and how it is released.');
            RETURN;
          END IF;
          IF :VERS.DOC_VER_ID IS NULL THEN
            jf_common.set_status('This screen cannot identify the version to release yet: the document list does not supply it.');
            RETURN;
          END IF;
          jf_api.jf_document_api.release_document_version(:VERS.DOC_VER_ID, :CTL.REL_TO, :CTL.REL_CLASS, v_rel);
          do_save;
          jf_common.trace_line('RELEASE_VERSION doc=' || TO_CHAR(:DOCS.DOC_ID) || ' to=' || :CTL.REL_TO);
          jf_common.set_status('Version ' || TO_CHAR(:VERS.V_NO) || ' released. Release needs authorised review; the release has been recorded.');
        EXCEPTION
          WHEN OTHERS THEN
            jf_common.set_status(plain_err(SQLERRM));
        END release_version;
        """)

    program_unit(form, "CLEAR_ADD", """
        PROCEDURE clear_add IS
        BEGIN
          :CTL.A_CORR := NULL;
          :CTL.A_FILE := NULL;
          :CTL.A_TEXT := NULL;
          GO_ITEM('CTL.A_CORR');
        END clear_add;
        """)

    program_unit(form, "ADD_DOCUMENT", """
        PROCEDURE add_document IS
          v_doc NUMBER;
          v_ver NUMBER;
        BEGIN
          IF TRIM(:CTL.A_CORR) IS NULL THEN
            jf_common.set_status('Enter the case reference.');
            RETURN;
          END IF;
          IF :CTL.A_CAT IS NULL THEN
            jf_common.set_status('Choose a category.');
            RETURN;
          END IF;
          IF TRIM(:CTL.A_FILE) IS NULL THEN
            jf_common.set_status('Enter a file name.');
            RETURN;
          END IF;
          IF TRIM(:CTL.A_TEXT) IS NULL THEN
            jf_common.set_status('Paste the document text.');
            RETURN;
          END IF;
          jf_api.jf_workspace_api.create_document(TRIM(:CTL.A_CORR), :CTL.A_CAT, TRIM(:CTL.A_FILE),
            'text/plain', :CTL.A_TEXT, v_doc, v_ver);
          do_save;
          jf_common.trace_line('ADD_DOCUMENT doc=' || TO_CHAR(v_doc));
          clear_add;
          show_section(1);
          load_docs(1);
          jf_common.set_status('Document added and saved.');
        EXCEPTION
          WHEN OTHERS THEN
            jf_common.set_status(plain_err(SQLERRM));
        END add_document;
        """)

    program_unit(form, "REFRESH_ALL", """
        PROCEDURE refresh_all IS
        BEGIN
          load_docs(NVL(TO_NUMBER(:CTL.PAGE_NO), 1));
        END refresh_all;
        """)

    trigger(form, "WHEN-TIMER-EXPIRED", """
        BEGIN
          IF GET_APPLICATION_PROPERTY(TIMER_NAME) = 'T_VERS' THEN
            load_versions;
          END IF;
        END;
        """)
    trigger(form, "WHEN-NEW-FORM-INSTANCE", """
        BEGIN
          DEFAULT_VALUE(NVL(:PARAMETER.UI_TRACE, 'N'), 'GLOBAL.JF_UI_TRACE');
          GO_BLOCK('DOCS');
          jf_common.start_shell('Documents', 'DOCUMENTS');
          GO_BLOCK('DOCS');
          load_docs(1);
        END;
        """)
    default_menu_triggers(form, refresh_code="refresh_all;")
    finish_shell(form, "JusticeFlow - Documents", theme_vas, stacked_canvases=None)
    return module
