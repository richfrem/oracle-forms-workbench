#!/usr/bin/env python3
"""Validate an Oracle APEX component spec JSON (Template Component or Plug-in).

Usage:
    python3 validate_component_spec.py assets/specs/process-chevrons.spec.json [--json]

Key Input Dependencies:
    - Python 3.9+ standard library only.
    - Input JSON specifying name, tier, state_source, accessibility, and fallback_native.

Index:
    - VALID_TIERS: Allowed APEX component architecture tiers.
    - FORBIDDEN_JAVA_MARKERS: Strings confirming no Java VBean/applet code is claimed.
    - validate_spec: Validate structure, accessibility, and native fallback requirements.
    - main: CLI entry point.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

VALID_TIERS = {"native", "template-component", "plugin"}
FORBIDDEN_JAVA_MARKERS = (".jar", "vbean", "frmall", "java.awt")


def validate_spec(data: Any) -> List[str]:
    """Validate a parsed APEX component specification dictionary.

    Args:
        data: Parsed JSON payload.

    Returns:
        List of validation error strings (empty when valid).
    """
    errors: List[str] = []
    if not isinstance(data, dict):
        return ["Root JSON value must be an object"]
    for key in ("name", "state_source", "fallback_native"):
        val = data.get(key)
        if not isinstance(val, str) or not val.strip():
            errors.append(f"root.{key} must be a non-empty string")
    if data.get("tier") not in VALID_TIERS:
        errors.append(f"root.tier must be one of {sorted(VALID_TIERS)}")
    acc = data.get("accessibility")
    if not isinstance(acc, dict):
        errors.append("root.accessibility must be an object")
    else:
        if not isinstance(acc.get("role"), str) or not acc["role"].strip():
            errors.append("accessibility.role must be a non-empty string")
        if not isinstance(acc.get("aria_label"), str) or not acc["aria_label"].strip():
            errors.append("accessibility.aria_label must be a non-empty string")
    if data.get("interactive_navigation_only") is False and data.get("tier") != "plugin":
        errors.append("Only tier 'plugin' may handle custom mutation intent; use *_API for state changes")
    assets = data.get("static_assets", [])
    if isinstance(assets, list):
        for asset in assets:
            low = str(asset).lower()
            if any(mark in low for mark in FORBIDDEN_JAVA_MARKERS):
                errors.append(f"Forbidden Java/applet asset in APEX component: {asset}")
    return errors


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entry point for validating APEX component spec JSON files.

    Args:
        argv: Optional argument sequence for testing.

    Returns:
        0 when valid, 1 when validation fails, 2 on read error.
    """
    parser = argparse.ArgumentParser(description="Validate an Oracle APEX component spec JSON.")
    parser.add_argument("spec", type=Path, help="Path to *.spec.json file.")
    parser.add_argument("--json", action="store_true", help="Print JSON output.")
    args = parser.parse_args(argv)
    try:
        payload = json.loads(args.spec.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Error reading {args.spec}: {exc}")
        return 2
    errors = validate_spec(payload)
    if args.json:
        print(json.dumps({"spec": str(args.spec), "ok": not errors, "errors": errors}, indent=2))
    elif not errors:
        print(f"OK: {args.spec}")
    else:
        print(f"INVALID: {args.spec}")
        for err in errors:
            print(f"  - {err}")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
