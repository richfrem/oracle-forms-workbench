#!/usr/bin/env python3
"""Deterministic validator for Forms-to-APEX migration JSON contract artifacts.

Usage:
    python3 validate_migration_artifacts.py --artifact path/to/file.json --kind source-manifest [--json]

Key Input Dependencies:
    - Python 3.9+ standard library only.
    - Input JSON artifact matching one of: source-manifest, capability-matrix,
      migration-risk-register, scenario-contract.

Index:
    - VALID_EVIDENCE_LABELS: Allowed epistemic labels for migration claims.
    - VALID_KINDS: Supported artifact contract kinds.
    - validate_source_manifest: Check source-manifest structure and SHA-256 format.
    - validate_capability_matrix: Check capability-matrix entries and evidence labels.
    - validate_risk_register: Check migration-risk-register severity and labels.
    - validate_scenario_contract: Check scenario-contract rules and pinned viewport.
    - validate_artifact: Dispatch validator by kind.
    - main: CLI entry point.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

VALID_EVIDENCE_LABELS = {"observed", "inferred", "unresolved", "owner-confirmed"}
VALID_ARTIFACT_STATUSES = {"observed", "inferred", "unresolved", "owner-confirmed", "missing", "partial", "verified", "blocked", "unverified", "open", "closed"}
VALID_SEVERITIES = {"low", "medium", "high", "critical"}
SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")


def _require_nonempty_str(item: Dict[str, Any], key: str, prefix: str, errors: List[str]) -> None:
    """Append an error when a required string field is missing or blank."""
    val = item.get(key)
    if not isinstance(val, str) or not val.strip():
        errors.append(f"{prefix}.{key} must be a non-empty string")


def validate_source_manifest(data: Dict[str, Any]) -> List[str]:
    """Validate a ``source-manifest`` artifact dictionary.

    Args:
        data: Parsed JSON object.

    Returns:
        List of validation errors (empty when valid).
    """
    errors: List[str] = []
    _require_nonempty_str(data, "app_name", "root", errors)
    artifacts = data.get("artifacts")
    if not isinstance(artifacts, list) or not artifacts:
        return errors + ["root.artifacts must be a non-empty list"]
    for idx, entry in enumerate(artifacts):
        prefix = f"artifacts[{idx}]"
        if not isinstance(entry, dict):
            errors.append(f"{prefix} must be an object")
            continue
        _require_nonempty_str(entry, "module_name", prefix, errors)
        _require_nonempty_str(entry, "kind", prefix, errors)
        digest = entry.get("source_sha256")
        if not isinstance(digest, str) or not SHA256_RE.match(digest):
            errors.append(f"{prefix}.source_sha256 must be a 64-char hex SHA-256 string")
        if entry.get("status") not in VALID_ARTIFACT_STATUSES:
            errors.append(f"{prefix}.status must be one of {sorted(VALID_ARTIFACT_STATUSES)}")
    return errors


def validate_capability_matrix(data: Dict[str, Any]) -> List[str]:
    """Validate a ``capability-matrix`` artifact dictionary.

    Args:
        data: Parsed JSON object.

    Returns:
        List of validation errors (empty when valid).
    """
    errors: List[str] = []
    _require_nonempty_str(data, "app_name", "root", errors)
    caps = data.get("capabilities")
    if not isinstance(caps, list) or not caps:
        return errors + ["root.capabilities must be a non-empty list"]
    for idx, entry in enumerate(caps):
        prefix = f"capabilities[{idx}]"
        if not isinstance(entry, dict):
            errors.append(f"{prefix} must be an object")
            continue
        for key in ("rule_id", "persona", "source_evidence", "db_enforcement", "target_component"):
            _require_nonempty_str(entry, key, prefix, errors)
        if entry.get("evidence_label") not in VALID_EVIDENCE_LABELS:
            errors.append(f"{prefix}.evidence_label must be one of {sorted(VALID_EVIDENCE_LABELS)}")
        if entry.get("status") not in VALID_ARTIFACT_STATUSES:
            errors.append(f"{prefix}.status must be one of {sorted(VALID_ARTIFACT_STATUSES)}")
    return errors


def validate_risk_register(data: Dict[str, Any]) -> List[str]:
    """Validate a ``migration-risk-register`` artifact dictionary.

    Args:
        data: Parsed JSON object.

    Returns:
        List of validation errors (empty when valid).
    """
    errors: List[str] = []
    _require_nonempty_str(data, "app_name", "root", errors)
    risks = data.get("risks")
    if not isinstance(risks, list) or not risks:
        return errors + ["root.risks must be a non-empty list"]
    for idx, entry in enumerate(risks):
        prefix = f"risks[{idx}]"
        if not isinstance(entry, dict):
            errors.append(f"{prefix} must be an object")
            continue
        for key in ("risk_id", "category", "mitigation"):
            _require_nonempty_str(entry, key, prefix, errors)
        if entry.get("severity") not in VALID_SEVERITIES:
            errors.append(f"{prefix}.severity must be one of {sorted(VALID_SEVERITIES)}")
        if entry.get("evidence_label") not in VALID_EVIDENCE_LABELS:
            errors.append(f"{prefix}.evidence_label must be one of {sorted(VALID_EVIDENCE_LABELS)}")
    return errors


def validate_scenario_contract(data: Dict[str, Any]) -> List[str]:
    """Validate a ``scenario-contract`` artifact dictionary including viewport pinning.

    Args:
        data: Parsed JSON object.

    Returns:
        List of validation errors (empty when valid).
    """
    errors: List[str] = []
    _require_nonempty_str(data, "app_name", "root", errors)
    scenarios = data.get("scenarios")
    if not isinstance(scenarios, list) or not scenarios:
        return errors + ["root.scenarios must be a non-empty list"]
    for idx, entry in enumerate(scenarios):
        prefix = f"scenarios[{idx}]"
        if not isinstance(entry, dict):
            errors.append(f"{prefix} must be an object")
            continue
        _require_nonempty_str(entry, "scenario_id", prefix, errors)
        _require_nonempty_str(entry, "persona", prefix, errors)
        if entry.get("expected_outcome") not in {"allow", "deny"}:
            errors.append(f"{prefix}.expected_outcome must be 'allow' or 'deny'")
        rules = entry.get("rule_ids")
        if not isinstance(rules, list) or not rules:
            errors.append(f"{prefix}.rule_ids must be a non-empty list")
        vp = entry.get("viewport")
        if (
            not isinstance(vp, dict)
            or not isinstance(vp.get("width"), int)
            or not isinstance(vp.get("height"), int)
            or isinstance(vp.get("width"), bool)
            or isinstance(vp.get("height"), bool)
            or vp["width"] <= 0
            or vp["height"] <= 0
        ):
            errors.append(f"{prefix}.viewport must specify positive integer width and height")
    return errors


def validate_cross_artifact(capability_data: Dict[str, Any], scenario_data: Dict[str, Any]) -> List[str]:
    """Validate cross-references between capability-matrix and scenario-contract.

    Flags scenarios referencing nonexistent rule IDs and capabilities with zero
    covering scenarios.

    Args:
        capability_data: Parsed ``capability-matrix`` JSON object.
        scenario_data: Parsed ``scenario-contract`` JSON object.

    Returns:
        List of cross-artifact integrity errors.
    """
    errors: List[str] = []
    cap_ids = {
        c.get("rule_id") for c in capability_data.get("capabilities", [])
        if isinstance(c, dict) and isinstance(c.get("rule_id"), str)
    }
    referenced: set[str] = set()
    for idx, sc in enumerate(scenario_data.get("scenarios", [])):
        if not isinstance(sc, dict):
            continue
        for rid in sc.get("rule_ids", []):
            referenced.add(rid)
            if rid not in cap_ids:
                errors.append(f"scenarios[{idx}] references unknown rule_id '{rid}'")
    for cid in sorted(cap_ids - referenced):
        errors.append(f"capability '{cid}' has no covering scenario in scenario-contract")
    return errors


VALID_KINDS: Dict[str, Callable[[Dict[str, Any]], List[str]]] = {
    "source-manifest": validate_source_manifest,
    "capability-matrix": validate_capability_matrix,
    "migration-risk-register": validate_risk_register,
    "scenario-contract": validate_scenario_contract,
}


def validate_artifact(data: Any, kind: str) -> List[str]:
    """Dispatch validation for a parsed JSON artifact by kind.

    Args:
        data: Parsed JSON value.
        kind: Contract kind key from ``VALID_KINDS``.

    Returns:
        List of validation error strings.
    """
    if kind not in VALID_KINDS:
        return [f"Unknown artifact kind '{kind}'. Expected one of: {', '.join(sorted(VALID_KINDS))}"]
    if not isinstance(data, dict):
        return ["Root JSON value must be an object"]
    return VALID_KINDS[kind](data)


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entry point for validating migration JSON contract artifacts.

    Args:
        argv: Optional argument sequence for testing.

    Returns:
        0 when valid, 1 when validation fails, 2 when file cannot be read.
    """
    parser = argparse.ArgumentParser(description="Validate Forms-to-APEX migration JSON contract artifacts.")
    parser.add_argument("--artifact", required=True, type=Path, help="Path to JSON artifact file.")
    parser.add_argument("--kind", required=True, choices=sorted(VALID_KINDS), help="Artifact contract kind.")
    parser.add_argument("--json", action="store_true", help="Print JSON output.")
    args = parser.parse_args(argv)
    try:
        payload = json.loads(args.artifact.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Error reading {args.artifact}: {exc}")
        return 2
    errors = validate_artifact(payload, args.kind)
    result = {"artifact": str(args.artifact), "kind": args.kind, "ok": len(errors) == 0, "errors": errors}
    if args.json:
        print(json.dumps(result, indent=2))
    elif result["ok"]:
        print(f"OK: {args.artifact} ({args.kind})")
    else:
        print(f"INVALID: {args.artifact} ({args.kind})")
        for err in errors:
            print(f"  - {err}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
