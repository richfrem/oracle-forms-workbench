#!/usr/bin/env python3
"""Unit tests for building-apex-components spec validator.

Usage:
    python3 -m unittest discover -s tests -v  # run from skill root

Key Input Dependencies:
    - Python 3.9+ standard library (`unittest`, `json`, `sys`, `pathlib`).
    - `../scripts/validate_component_spec.py` and `../assets/specs/process-chevrons.spec.json`.

Index:
    - TestComponentSpecValidator: Valid spec and negative guard tests.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL_DIR / "scripts"))
import validate_component_spec as validator  # noqa: E402


class TestComponentSpecValidator(unittest.TestCase):
    """Verify component spec schema, accessibility, and no-Java rules."""

    def test_example_process_chevrons_spec_passes(self) -> None:
        spec = json.loads((SKILL_DIR / "assets" / "specs" / "process-chevrons.spec.json").read_text(encoding="utf-8"))
        self.assertEqual(validator.validate_spec(spec), [])

    def test_reject_java_jar_asset(self) -> None:
        spec = {
            "name": "bad-bean",
            "tier": "template-component",
            "state_source": "T.STATUS",
            "fallback_native": "Cards",
            "accessibility": {"role": "status", "aria_label": "Bad"},
            "static_assets": ["#APP_FILES#process_bar.jar"],
        }
        errors = validator.validate_spec(spec)
        self.assertTrue(any("Java/applet" in e for e in errors))

    def test_reject_missing_accessibility(self) -> None:
        spec = {
            "name": "no-a11y",
            "tier": "template-component",
            "state_source": "T.STATUS",
            "fallback_native": "Cards",
        }
        errors = validator.validate_spec(spec)
        self.assertTrue(any("accessibility" in e for e in errors))


if __name__ == "__main__":
    unittest.main()
