#!/usr/bin/env python3
"""Validate a Forms-vs-APEX parity report JSON and enforce acceptance gates.

Usage:
    python3 check_parity_report.py path/to/parity-report.json [--mode draft|acceptance] [--json]

Key Input Dependencies:
    - Python 3.9+ standard library only.
    - Input JSON with `app_name` and non-empty `checks` list.

Index:
    - VALID_CATEGORIES: Allowed parity check categories.
    - VALID_STATUSES: Allowed parity check statuses.
    - validate_parity_report: Validate structure and enforce draft/acceptance gates.
    - main: CLI entry point.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

VALID_CATEGORIES = {"security", "functional", "filtering", "ux"}
VALID_STATUSES = {"matched", "gap", "fail", "unverified", "accepted"}


def validate_parity_report(
    data: Any,
    mode: str = "draft",
    base_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Validate a parsed Forms-vs-APEX parity report dictionary.

    In ``draft`` mode, security checks marked ``gap``, ``fail``, or ``unverified``
    block the report while functional/ux gaps are allowed.
    In ``acceptance`` mode, the report ALSO requires at least one ``security``
    check, every ``security`` check to be ``matched`` (never ``accepted`` without
    execution proof), zero ``gap``/``fail``/``unverified`` functional checks, and
    existing evidence files when ``evidence`` paths are declared.

    Args:
        data: Parsed JSON payload.
        mode: Validation mode (``"draft"`` or ``"acceptance"``).
        base_dir: Optional root directory used to resolve relative ``evidence`` paths.

    Returns:
        Summary dictionary with mode, errors, security_blockers, functional_blockers,
        counts, and ok flag.
    """
    errors: List[str] = []
    sec_blockers: List[str] = []
    func_blockers: List[str] = []
    counts: Dict[str, int] = {status: 0 for status in sorted(VALID_STATUSES)}

    if mode not in {"draft", "acceptance"}:
        return {
            "ok": False, "mode": mode,
            "errors": [f"Unknown mode '{mode}' (expected 'draft' or 'acceptance')"],
            "security_blockers": [], "functional_blockers": [], "counts": counts,
        }
    if not isinstance(data, dict):
        return {
            "ok": False, "mode": mode,
            "errors": ["Root JSON value must be an object"],
            "security_blockers": [], "functional_blockers": [], "counts": counts,
        }
    if not isinstance(data.get("app_name"), str) or not data["app_name"].strip():
        errors.append("root.app_name must be a non-empty string")
    checks = data.get("checks")
    if not isinstance(checks, list) or not checks:
        return {
            "ok": False, "mode": mode,
            "errors": errors + ["root.checks must be a non-empty list"],
            "security_blockers": [], "functional_blockers": [], "counts": counts,
        }

    security_count = 0
    for idx, entry in enumerate(checks):
        prefix = f"checks[{idx}]"
        if not isinstance(entry, dict):
            errors.append(f"{prefix} must be an object")
            continue
        cid = entry.get("id")
        cat = entry.get("category")
        status = entry.get("status")
        if not isinstance(cid, str) or not cid.strip():
            errors.append(f"{prefix}.id must be a non-empty string")
        if cat not in VALID_CATEGORIES:
            errors.append(f"{prefix}.category must be one of {sorted(VALID_CATEGORIES)}")
        if status not in VALID_STATUSES:
            errors.append(f"{prefix}.status must be one of {sorted(VALID_STATUSES)}")
            continue
        counts[status] += 1
        label = cid or prefix
        if cat == "security":
            security_count += 1
            if mode == "acceptance" and status != "matched":
                sec_blockers.append(f"{label}: acceptance requires security status 'matched' (got '{status}')")
            elif mode == "draft" and status in {"gap", "fail", "unverified"}:
                sec_blockers.append(f"{label}: security check is '{status}'")
        if mode == "acceptance" and cat == "functional" and status in {"gap", "fail", "unverified"}:
            func_blockers.append(f"{label}: functional check is '{status}'")
        ev = entry.get("evidence")
        if mode == "acceptance" and ev is not None:
            if not isinstance(ev, str) or not ev.strip():
                errors.append(f"{prefix}.evidence must be a non-empty path string")
            elif base_dir is not None and not (base_dir / ev).exists():
                errors.append(f"{prefix}.evidence path does not exist: {ev}")

    if mode == "acceptance" and security_count == 0:
        sec_blockers.append("No security checks present; acceptance requires executed security verification.")

    ok = not errors and not sec_blockers and not func_blockers
    return {
        "ok": ok,
        "mode": mode,
        "errors": errors,
        "security_blockers": sec_blockers,
        "functional_blockers": func_blockers,
        "counts": counts,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entry point for validating Forms-vs-APEX parity reports.

    Args:
        argv: Optional argument sequence for testing.

    Returns:
        0 when valid for the chosen mode, 1 on errors/blockers, 2 on read error.
    """
    parser = argparse.ArgumentParser(description="Validate a Forms-vs-APEX parity report JSON.")
    parser.add_argument("report", type=Path, help="Path to parity-report.json.")
    parser.add_argument("--mode", choices=("draft", "acceptance"), default="draft",
                        help="draft (default) allows functional gaps; acceptance enforces full security & functional gates.")
    parser.add_argument("--json", action="store_true", help="Print JSON output.")
    args = parser.parse_args(argv)
    try:
        payload = json.loads(args.report.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Error reading {args.report}: {exc}")
        return 2
    result = validate_parity_report(payload, mode=args.mode, base_dir=args.report.resolve().parent)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        status = "PASS" if result["ok"] else "BLOCKED"
        print(f"Parity report ({result['mode']}): {status} | counts={result['counts']}")
        for err in result["errors"]:
            print(f"  Error: {err}")
        for blk in result["security_blockers"]:
            print(f"  Security blocker: {blk}")
        for blk in result["functional_blockers"]:
            print(f"  Functional blocker: {blk}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
