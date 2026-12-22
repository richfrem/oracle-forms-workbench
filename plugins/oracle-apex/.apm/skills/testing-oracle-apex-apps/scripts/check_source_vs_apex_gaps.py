#!/usr/bin/env python3
"""Compare an Oracle Forms app source folder against its migrated APEX target.

Strips SQL comments before matching so planned/commented VPD or audit notes do
not produce false passes. Mechanically catches missing screens/forms, Java Bean
components, reports, DBMS_RLS.ADD_POLICY calls, and audit DDL.

Usage:
    python3 check_source_vs_apex_gaps.py --forms-dir examples/fel --apex-dir examples/fel-apex [--json]

Key Input Dependencies:
    - Python 3.9+ standard library only.
    - Read-only access to the source Forms app dir and migrated APEX app dir.

Index:
    - strip_sql_comments: Remove `--` and `/* ... */` comments before SQL inspection.
    - scan_forms_app: Inventory forms, Java components, reports, SQL VPD/audit, and scenarios.
    - scan_apex_app: Inventory APEXlang pages and comment-stripped SQL files.
    - compute_gaps: Compare Forms inventory against APEX target using structural patterns.
    - main: CLI entry point.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

_BLOCK_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
_LINE_COMMENT_RE = re.compile(r"--[^\n]*")
_DBMS_RLS_CALL_RE = re.compile(r"\bdbms_rls\.add_policy\s*\(", re.IGNORECASE)
_AUDIT_DDL_RE = re.compile(
    r"\b(create\s+audit\s+policy|create\s+or\s+replace\s+(table|trigger)|audit\s+(select|insert|update|delete|all|policy))\b[^\n;]*",
    re.IGNORECASE,
)
_PROCESS_REGION_RE = re.compile(r"\bregion\s+[\w-]*(step|wizard|chevron|process-bar|workflow)[\w-]*\s*\(", re.IGNORECASE)
_REPORT_REGION_RE = re.compile(r"\btype\s*:\s*(classicReport|interactiveReport|interactiveGrid)\b", re.IGNORECASE)
_PAGE_LINK_RE = re.compile(r"\bpage\s*:\s*2\b|\bpage\s+2\s*\(", re.IGNORECASE)


def strip_sql_comments(sql_text: str) -> str:
    """Remove block (/* ... */) and line (--) SQL comments before pattern matching.

    Args:
        sql_text: Raw SQL source text.

    Returns:
        SQL text with comments removed.
    """
    return _LINE_COMMENT_RE.sub("", _BLOCK_COMMENT_RE.sub("", sql_text))


def scan_forms_app(forms_dir: Path) -> Dict[str, Any]:
    """Scan a Forms example app folder for code-level parity items.

    Args:
        forms_dir: Path to the source Oracle Forms app directory.

    Returns:
        Dictionary listing detected Java components, reports, SQL VPD/audit,
        form generator files, and UI scenario files.
    """
    components = sorted(p.parent.name for p in forms_dir.glob("components/*/component.json"))
    reports = sorted(
        p.name for p in forms_dir.glob("reports/*")
        if p.is_file() and p.suffix.lower() in {".xml", ".rdf"}
    )
    sql_files = sorted(p.name for p in forms_dir.glob("sql/*.sql"))
    has_vpd = any("vpd" in name.lower() for name in sql_files)
    has_audit = any("audit" in name.lower() for name in sql_files)
    scenarios = sorted(p.name for p in forms_dir.glob("tests/ui_scenarios/*.json"))
    form_files = sorted(
        p.name for p in forms_dir.glob("forms/*")
        if p.is_file() and p.suffix.lower() in {".py", ".xml", ".fmb", ".pld"}
    )
    return {
        "components": components,
        "reports": reports,
        "sql_files": sql_files,
        "has_vpd": has_vpd,
        "has_audit": has_audit,
        "form_files": form_files,
        "ui_scenarios": scenarios,
    }


def scan_apex_app(apex_dir: Path) -> Dict[str, Any]:
    """Scan a migrated APEX target folder for implemented pages and active SQL.

    Args:
        apex_dir: Path to the migrated APEX app directory.

    Returns:
        Dictionary listing APEXlang pages, non-login page count, raw `.apx` text,
        and comment-stripped SQL text.
    """
    pages = sorted(p.name for p in apex_dir.glob("apexlang/*/pages/*.apx"))
    apx_texts = "\n".join(
        p.read_text(encoding="utf-8", errors="ignore") for p in apex_dir.glob("apexlang/*/pages/*.apx")
    )
    raw_sql = "\n".join(
        p.read_text(encoding="utf-8", errors="ignore") for p in apex_dir.glob("db/*.sql")
    )
    return {
        "pages": pages,
        "non_login_page_count": sum(1 for name in pages if "p00000" not in name and "p09999" not in name),
        "apx_text": apx_texts,
        "sql_active": strip_sql_comments(raw_sql),
    }


def compute_gaps(forms_info: Dict[str, Any], apex_info: Dict[str, Any]) -> List[Dict[str, str]]:
    """Compute structural code-level parity gaps between Forms and target APEX.

    Args:
        forms_info: Output of ``scan_forms_app``.
        apex_info: Output of ``scan_apex_app``.

    Returns:
        List of gap entries with ``category``, ``item``, and ``detail``.
    """
    gaps: List[Dict[str, str]] = []
    apx = apex_info.get("apx_text", apex_info.get("apx_text_lower", ""))
    sql = apex_info.get("sql_active", apex_info.get("sql_text_lower", ""))

    for comp in forms_info["components"]:
        if comp == "process_bar" and not _PROCESS_REGION_RE.search(apx):
            gaps.append({"category": "component", "item": comp, "detail": "Source Java process_bar (chevrons) has no workflow/step/chevron region definition in APEX pages."})
        elif comp == "app_header" and not re.search(r"\.t-Header-branding\b", apx, re.IGNORECASE):
            gaps.append({"category": "component", "item": comp, "detail": "Source Java app_header has no .t-Header-branding style/header in APEX pages."})
        elif comp not in {"process_bar", "app_header"} and comp.lower() not in apx.lower():
            gaps.append({"category": "component", "item": comp, "detail": f"Source Java component '{comp}' not found in APEX pages."})

    for rpt in forms_info["reports"]:
        stem = Path(rpt).stem.lower()
        if stem not in apx.lower() and not _REPORT_REGION_RE.search(apx):
            gaps.append({"category": "report", "item": rpt, "detail": f"Source report '{rpt}' has no matching report region in APEX pages."})

    if forms_info["has_vpd"] and not _DBMS_RLS_CALL_RE.search(sql):
        gaps.append({"category": "security", "item": "DBMS_RLS VPD", "detail": "Source has VPD SQL file; no executable DBMS_RLS.ADD_POLICY(...) call found in db/*.sql (comments ignored)."})

    if forms_info["has_audit"] and not _AUDIT_DDL_RE.search(sql):
        gaps.append({"category": "security", "item": "Audit logging", "detail": "Source has audit SQL file; no executable audit table/trigger/statement DDL found in db/*.sql (comments ignored)."})

    if apex_info["non_login_page_count"] < 2 or not _PAGE_LINK_RE.search(apx):
        gaps.append({
            "category": "screen",
            "item": "detail/edit page",
            "detail": f"Found {apex_info['non_login_page_count']} non-login APEX page(s); no Page 2 detail/action page or navigation link detected.",
        })

    return gaps


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entry point for code-level Forms-vs-APEX gap checking.

    Args:
        argv: Optional argument sequence for testing.

    Returns:
        0 when no code-level gaps are found, 1 when gaps are reported, 2 on bad path.
    """
    parser = argparse.ArgumentParser(description="Compare Forms source code inventory against migrated APEX target.")
    parser.add_argument("--forms-dir", required=True, type=Path, help="Source Oracle Forms app directory.")
    parser.add_argument("--apex-dir", required=True, type=Path, help="Migrated APEX app directory.")
    parser.add_argument("--json", action="store_true", help="Print JSON output.")
    args = parser.parse_args(argv)
    if not args.forms_dir.is_dir() or not args.apex_dir.is_dir():
        print("Error: both --forms-dir and --apex-dir must exist.")
        return 2
    forms_info = scan_forms_app(args.forms_dir)
    apex_info = scan_apex_app(args.apex_dir)
    gaps = compute_gaps(forms_info, apex_info)
    if args.json:
        print(json.dumps({"forms": forms_info, "apex_pages": apex_info["pages"], "gaps": gaps}, indent=2))
    else:
        print(f"Code-level gaps ({args.forms_dir} -> {args.apex_dir}): {len(gaps)}")
        print(f"  Forms components: {forms_info['components'] or ['none']}")
        print(f"  Forms reports:    {forms_info['reports'] or ['none']}")
        print(f"  APEX pages:       {apex_info['pages'] or ['none']}")
        for gap in gaps:
            print(f"  [{gap['category']}] {gap['item']}: {gap['detail']}")
    return 0 if not gaps else 1


if __name__ == "__main__":
    raise SystemExit(main())
