#!/usr/bin/env python3
"""Unit tests for modernizing-oracle-forms-to-apex validators and contract checks.

Usage:
    python3 -m unittest discover -s tests -v  # run from skill root

Key Input Dependencies:
    - Python 3.9+ standard library (`unittest`, `json`, `sys`, `pathlib`).
    - Scripts in `../scripts/` and templates in `../assets/templates/`.

Index:
    - TestMigrationArtifactValidation: Positive and negative tests for all 4 templates.
    - TestCallerContracts: Positive and negative event-echo contract detection tests.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL_DIR / "scripts"))

import check_caller_contracts  # noqa: E402
import validate_migration_artifacts as validator  # noqa: E402


class TestMigrationArtifactValidation(unittest.TestCase):
    """Validate all canonical JSON templates and reject malformed entries."""

    def test_all_templates_pass(self) -> None:
        cases = {
            "source-manifest": "source-manifest.template.json",
            "capability-matrix": "capability-matrix.template.json",
            "migration-risk-register": "migration-risk-register.template.json",
            "scenario-contract": "scenario-contract.template.json",
        }
        for kind, filename in cases.items():
            payload = json.loads((SKILL_DIR / "assets" / "templates" / filename).read_text(encoding="utf-8"))
            self.assertEqual(validator.validate_artifact(payload, kind), [], msg=f"{kind} failed")

    def test_reject_bad_sha256(self) -> None:
        payload = {"app_name": "demo", "artifacts": [{"module_name": "M1", "kind": "fmb", "source_sha256": "bad", "status": "observed"}]}
        errors = validator.validate_artifact(payload, "source-manifest")
        self.assertTrue(any("source_sha256" in err for err in errors))

    def test_reject_unknown_evidence_label(self) -> None:
        payload = {
            "app_name": "demo",
            "capabilities": [{
                "rule_id": "R1",
                "persona": "user",
                "source_evidence": "F1",
                "db_enforcement": "PKG.P",
                "target_component": "form-region",
                "evidence_label": "guessed",
                "status": "unverified",
            }],
        }
        errors = validator.validate_artifact(payload, "capability-matrix")
        self.assertTrue(any("evidence_label" in err for err in errors))

    def test_reject_missing_viewport(self) -> None:
        payload = {
            "app_name": "demo",
            "scenarios": [{"scenario_id": "S1", "rule_ids": ["R1"], "persona": "user", "expected_outcome": "allow"}],
        }
        errors = validator.validate_artifact(payload, "scenario-contract")
        self.assertTrue(any("viewport" in err for err in errors))

    def test_reject_non_positive_viewport(self) -> None:
        # Astra P0: -1 x 0 viewport must fail
        payload = {
            "app_name": "demo",
            "scenarios": [{
                "scenario_id": "S1",
                "rule_ids": ["R1"],
                "persona": "user",
                "expected_outcome": "allow",
                "viewport": {"width": -1, "height": 0},
            }],
        }
        errors = validator.validate_artifact(payload, "scenario-contract")
        self.assertTrue(any("positive" in err for err in errors))

    def test_cross_artifact_flags_uncovered_and_unknown_rules(self) -> None:
        caps = {"capabilities": [{"rule_id": "R1"}, {"rule_id": "UI-1"}]}
        scs = {"scenarios": [{"rule_ids": ["R1", "GHOST-99"]}]}
        errors = validator.validate_cross_artifact(caps, scs)
        self.assertTrue(any("GHOST-99" in e for e in errors))
        self.assertTrue(any("UI-1" in e for e in errors))

    def test_caller_contract_ignores_comment_only_echo(self) -> None:
        src = "\n".join([
            "# set_bean('CAL', 'SELECTED_ID', val)",
            "-- BOOKING_SELECTED",
        ])
        res = check_caller_contracts.analyze_caller_source(src, "BOOKING_SELECTED", "SELECTED_ID")
        self.assertFalse(res["event_found"])
        self.assertFalse(res["echo_detected"])
        self.assertFalse(res["echo_detected_in_file"])


class TestCallerContracts(unittest.TestCase):
    """Verify event-to-property echo detection on synthetic Forms snippets."""

    def test_detects_echoed_property(self) -> None:
        src = "\n".join([
            "IF event = 'BOOKING_SELECTED' THEN",
            "  set_bean('CAL', 'SELECTED_ID', val)",
            "END IF;",
        ])
        res = check_caller_contracts.analyze_caller_source(src, "BOOKING_SELECTED", "SELECTED_ID")
        self.assertTrue(res["event_found"])
        self.assertTrue(res["echo_detected"])

    def test_flags_missing_echo(self) -> None:
        src = "\n".join([
            "IF event = 'TIMELINE_SELECTED' THEN",
            "  message('clicked')",
            "END IF;",
        ])
        res = check_caller_contracts.analyze_caller_source(src, "TIMELINE_SELECTED", "SELECTED_ID")
        self.assertTrue(res["event_found"])
        self.assertFalse(res["echo_detected"])


if __name__ == "__main__":
    unittest.main()
