#!/usr/bin/env python3
"""Unit tests for testing-oracle-apex-apps parity report checker.

Usage:
    python3 -m unittest discover -s tests -v  # run from skill root

Key Input Dependencies:
    - Python 3.9+ standard library (`unittest`, `sys`, `pathlib`).
    - `../scripts/check_parity_report.py`.

Index:
    - TestCheckParityReport: Security-gate and schema validation tests.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import check_parity_report as checker  # noqa: E402
import check_source_vs_apex_gaps as code_gaps  # noqa: E402


class TestSourceVsApexGaps(unittest.TestCase):
    """Verify deterministic code-level gap detection catches missing components."""

    def test_catches_process_bar_and_detail_page(self) -> None:
        forms = {
            "components": ["app_header", "process_bar"],
            "reports": ["sample.xml"],
            "sql_files": ["07_vpd.sql", "08_audit.sql"],
            "has_vpd": True,
            "has_audit": True,
            "form_files": ["generate.py"],
            "ui_scenarios": [],
        }
        apex = {
            "pages": ["p00001-home.apx"],
            "non_login_page_count": 1,
            "apx_text_lower": ".t-header-branding { }",
            "sql_text_lower": "create table t (id number);",
        }
        items = {g["item"] for g in code_gaps.compute_gaps(forms, apex)}
        self.assertIn("process_bar", items)
        self.assertIn("sample.xml", items)
        self.assertIn("DBMS_RLS VPD", items)
        self.assertIn("Audit logging", items)
        self.assertIn("detail/edit page", items)
        self.assertNotIn("app_header", items)


class TestCheckParityReport(unittest.TestCase):
    """Verify parity report validation and security gate enforcement."""

    def test_pass_when_security_matched_and_ux_gap(self) -> None:
        report = {
            "app_name": "fel104",
            "checks": [
                {"id": "SEC-01", "category": "security", "status": "matched"},
                {"id": "UX-01", "category": "ux", "status": "gap"},
            ],
        }
        res = checker.validate_parity_report(report)
        self.assertTrue(res["ok"])
        self.assertEqual(res["security_blockers"], [])

    def test_block_when_security_gap_or_unverified(self) -> None:
        for bad in ("gap", "fail", "unverified"):
            report = {
                "app_name": "fel104",
                "checks": [{"id": "SEC-01", "category": "security", "status": bad}],
            }
            res = checker.validate_parity_report(report)
            self.assertFalse(res["ok"])
            self.assertEqual(len(res["security_blockers"]), 1)

    def test_reject_invalid_category(self) -> None:
        report = {
            "app_name": "fel104",
            "checks": [{"id": "X-1", "category": "unknown", "status": "matched"}],
        }
        res = checker.validate_parity_report(report)
        self.assertFalse(res["ok"])
        self.assertTrue(any("category" in e for e in res["errors"]))

    def test_acceptance_blocks_missing_security_and_accepted_without_proof(self) -> None:
        # Astra P0: no security checks present
        no_sec = {"app_name": "fel", "checks": [{"id": "UX-1", "category": "ux", "status": "matched"}]}
        self.assertFalse(checker.validate_parity_report(no_sec, mode="acceptance")["ok"])
        # Astra P0: security marked 'accepted' instead of 'matched'
        acc_sec = {"app_name": "fel", "checks": [{"id": "SEC-1", "category": "security", "status": "accepted"}]}
        self.assertFalse(checker.validate_parity_report(acc_sec, mode="acceptance")["ok"])
        # Astra P0: functional gap blocks acceptance
        func_gap = {
            "app_name": "fel",
            "checks": [
                {"id": "SEC-1", "category": "security", "status": "matched"},
                {"id": "FUNC-1", "category": "functional", "status": "gap"},
            ],
        }
        self.assertFalse(checker.validate_parity_report(func_gap, mode="acceptance")["ok"])

    def test_commented_dbms_rls_still_flagged_as_gap(self) -> None:
        # Astra P0: commented DBMS_RLS must NOT pass as real VPD
        sql_active = code_gaps.strip_sql_comments("-- NOTE: DBMS_RLS.ADD_POLICY required later\nCREATE TABLE t(id NUMBER);")
        forms = {"components": [], "reports": [], "sql_files": ["07_vpd.sql"], "has_vpd": True, "has_audit": False, "form_files": [], "ui_scenarios": []}
        apex = {"pages": ["p00001.apx", "p00002.apx"], "non_login_page_count": 2, "apx_text": "page 2 ( )", "sql_active": sql_active}
        items = {g["item"] for g in code_gaps.compute_gaps(forms, apex)}
        self.assertIn("DBMS_RLS VPD", items)


if __name__ == "__main__":
    unittest.main()
