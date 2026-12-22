#!/usr/bin/env python3
"""Unit tests for setting-up-oracle-apex-testbed scripts (no live Podman required).

Usage:
    python3 -m unittest discover -s tests -v  # run from skill root

Key Input Dependencies:
    - Python 3.9+ standard library (`unittest`, `sys`, `pathlib`).
    - Scripts in `../scripts/`.

Index:
    - TestApexPreflight: Port validation and read-only report tests.
    - TestSetupApex: Isolation validation and dry-run approval gate tests.
    - TestStopApex: Ownership prefix filtering tests.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import apex_health_check  # noqa: E402
import apex_preflight  # noqa: E402
import setup_apex  # noqa: E402
import stop_apex_testbed  # noqa: E402


class TestApexPreflight(unittest.TestCase):
    """Verify port parsing and collision protection against Forms 14c ports."""

    def test_parse_isolated_ports(self) -> None:
        self.assertEqual(apex_preflight.parse_ports("1522, 8181"), [1522, 8181])

    def test_reject_forms_reserved_port(self) -> None:
        for reserved in ("1521", "7001", "7070"):
            with self.assertRaises(ValueError):
                apex_preflight.parse_ports(reserved)

    def test_reject_out_of_range_port(self) -> None:
        with self.assertRaises(ValueError):
            apex_preflight.parse_ports("70000")


class TestSetupApex(unittest.TestCase):
    """Verify isolation invariants and approval gates for setup_apex.py."""

    def test_build_plan_default_topology(self) -> None:
        plan = setup_apex.build_plan("db-free-ords-apex")
        self.assertEqual(plan["mode"], "dry-run")
        self.assertFalse(plan["verified_live"])
        self.assertEqual(plan["bind_host"], "127.0.0.1")
        self.assertEqual(plan["ports"], {"db": 1522, "ords": 8181})

    def test_reject_forms_network_reuse(self) -> None:
        with self.assertRaises(ValueError):
            setup_apex.build_plan("db-free-ords-apex", network="forms-test-net")

    def test_reject_privileged_workspace(self) -> None:
        with self.assertRaises(ValueError):
            setup_apex.build_plan("adb-free", workspace="SYS")

    def test_apply_requires_approve(self) -> None:
        rc = setup_apex.main(["--topology", "db-free-ords-apex", "--apply"])
        self.assertEqual(rc, 2)


class TestStopApex(unittest.TestCase):
    """Verify stop_apex_testbed.py only targets apex-* containers."""

    def test_filter_owned_containers_excludes_forms(self) -> None:
        names = ["oracle-forms-14c", "oracle23ai-lite", "apex-db", "apex-ords", "apex-db"]
        self.assertEqual(stop_apex_testbed.filter_owned_containers(names), ["apex-db", "apex-ords"])

    def test_execute_requires_approve(self) -> None:
        self.assertEqual(stop_apex_testbed.main(["--execute"]), 2)

    def test_health_format_has_no_secrets(self) -> None:
        sample = {
            "owned_prefix": "apex-",
            "podman_available": False,
            "containers": [],
            "ports": {
                "db": {"host": "127.0.0.1", "port": 1522, "reachable": False},
                "ords": {"host": "127.0.0.1", "port": 8181, "reachable": False},
            },
            "sqlcl": {"installed": False, "path": None},
            "ready": False,
        }
        text = apex_health_check.format_health(sample)
        self.assertIn("NOT READY", text)
        self.assertNotIn("PASSWORD", text.upper())


if __name__ == "__main__":
    unittest.main()
