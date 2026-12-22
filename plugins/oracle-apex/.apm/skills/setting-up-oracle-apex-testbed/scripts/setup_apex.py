#!/usr/bin/env python3
"""Dry-run-first planner for provisioning an isolated Oracle APEX Podman testbed.

Usage:
    python3 setup_apex.py --topology db-free-ords-apex [--db-port 1522] [--ords-port 8181] [--json]
    python3 setup_apex.py --topology adb-free --apply --approve

Key Input Dependencies:
    - Python 3.9+ standard library only.
    - Never reads or prints `.env` secrets; references only an explicit env-file path.
    - Does not execute container mutations until live Wave A1 manifests are verified.

Index:
    - TOPOLOGIES: Supported isolated topology definitions and minimum resource hints.
    - RESERVED_FORMS_PORTS: Ports reserved by the existing Forms 14c stack.
    - validate_isolation: Validate container prefix, network name, and isolated ports.
    - build_plan: Produce a deterministic provisioning plan dictionary.
    - format_plan: Render a provisioning plan as human-readable text.
    - main: CLI entry point.
"""

from __future__ import annotations

import argparse
import json
from typing import Any, Dict, List, Optional, Sequence

RESERVED_FORMS_PORTS = {1521, 7001, 7070, 9001}
RESERVED_FORMS_NETWORKS = {"oracle-reference-stack_oracle-net", "forms-test-net"}

TOPOLOGIES: Dict[str, Dict[str, Any]] = {
    "db-free-ords-apex": {
        "description": "Isolated Oracle Database Free + ORDS + APEX (ORDS installed before APEX).",
        "containers": ["apex-db", "apex-ords"],
        "volumes": ["apex-db-data", "apex-ords-config"],
        "min_versions": {"database": ">=23.26.0", "ords": ">=26.1.1", "apex": ">=26.1", "sqlcl": ">=26.1"},
        "resource_floor": {"cpus": 2, "memory_gib": 6, "disk_gib": 20},
    },
    "adb-free": {
        "description": "Integrated Oracle Autonomous AI Database Free (APEX + ORDS bundled).",
        "containers": ["apex-adb-free"],
        "volumes": ["apex-adb-data"],
        "min_versions": {"adb_free": "26ai-multi-arch", "sqlcl": ">=26.1"},
        "resource_floor": {"cpus": 4, "memory_gib": 8, "disk_gib": 20},
    },
}


def validate_isolation(network: str, db_port: int, ords_port: int, workspace: str) -> List[str]:
    """Validate that proposed APEX testbed identifiers do not collide with Forms.

    Args:
        network: Dedicated Podman network name.
        db_port: Loopback database port.
        ords_port: Loopback ORDS/APEX HTTP port.
        workspace: Restricted APEX workspace name.

    Returns:
        List of validation error strings (empty when valid).
    """
    errors: List[str] = []
    if not network.startswith("apex-") or network in RESERVED_FORMS_NETWORKS:
        errors.append(f"Network '{network}' must start with 'apex-' and must not reuse a Forms network.")
    for label, port in (("db_port", db_port), ("ords_port", ords_port)):
        if not 1 <= port <= 65535:
            errors.append(f"{label} out of range (1-65535): {port}")
        elif port in RESERVED_FORMS_PORTS:
            errors.append(f"{label} {port} collides with reserved Forms 14c port.")
    if db_port == ords_port:
        errors.append("db_port and ords_port must be distinct.")
    if workspace.upper() in {"INTERNAL", "SYS", "SYSTEM"}:
        errors.append(f"Workspace '{workspace}' is reserved; use a restricted app workspace.")
    return errors


def build_plan(
    topology: str,
    network: str = "apex-testbed-net",
    db_port: int = 1522,
    ords_port: int = 8181,
    workspace: str = "APEX_DEV",
    env_file: str = ".env.apex",
    skills_ref: str = "PIN_COMMIT_SHA_ON_ADOPTION",
) -> Dict[str, Any]:
    """Build a deterministic, secret-free provisioning plan for the chosen topology.

    Args:
        topology: Key from ``TOPOLOGIES``.
        network: Dedicated Podman network name.
        db_port: Loopback DB port.
        ords_port: Loopback ORDS/APEX port.
        workspace: Restricted APEX workspace name.
        env_file: Path to dedicated git-ignored env file (never read here).
        skills_ref: Pinned commit SHA or release tag for ``oracle/skills``.

    Returns:
        Structured plan dictionary.

    Raises:
        ValueError: If topology is unknown or isolation validation fails.
    """
    if topology not in TOPOLOGIES:
        raise ValueError(f"Unknown topology '{topology}'. Expected one of: {', '.join(sorted(TOPOLOGIES))}")
    errors = validate_isolation(network, db_port, ords_port, workspace)
    if errors:
        raise ValueError("; ".join(errors))
    spec = TOPOLOGIES[topology]
    return {
        "mode": "dry-run",
        "verified_live": False,
        "topology": topology,
        "description": spec["description"],
        "network": network,
        "bind_host": "127.0.0.1",
        "ports": {"db": db_port, "ords": ords_port},
        "containers": spec["containers"],
        "volumes": spec["volumes"],
        "workspace": workspace.upper(),
        "env_file_ref": env_file,
        "min_versions": spec["min_versions"],
        "resource_floor": spec["resource_floor"],
        "upstream_oracle_skills_ref": skills_ref,
        "steps": [
            f"Create isolated Podman network '{network}' (if absent).",
            f"Create persistent volumes: {', '.join(spec['volumes'])}.",
            f"Start containers ({', '.join(spec['containers'])}) bound to 127.0.0.1 only.",
            f"Provision restricted workspace '{workspace.upper()}' with dedicated parsing schema.",
            "Run apex_health_check.py --status and record exact resolved versions.",
        ],
    }


def format_plan(plan: Dict[str, Any]) -> str:
    """Format a provisioning plan dictionary as concise human-readable text.

    Args:
        plan: Dictionary returned by ``build_plan``.

    Returns:
        Multi-line plan summary.
    """
    lines = [
        f"APEX Testbed Plan ({plan['mode']}, live verified: {plan['verified_live']})",
        f"Topology:   {plan['topology']} — {plan['description']}",
        f"Network:    {plan['network']}",
        f"Endpoints:  DB {plan['bind_host']}:{plan['ports']['db']}, ORDS/APEX {plan['bind_host']}:{plan['ports']['ords']}",
        f"Containers: {', '.join(plan['containers'])}",
        f"Volumes:    {', '.join(plan['volumes'])}",
        f"Workspace:  {plan['workspace']} (env ref: {plan['env_file_ref']})",
        f"oracle/skills ref: {plan['upstream_oracle_skills_ref']}",
        "Steps:",
    ]
    for idx, step in enumerate(plan["steps"], start=1):
        lines.append(f"  {idx}. {step}")
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entry point for dry-run planning of an isolated APEX testbed.

    Args:
        argv: Optional argument sequence for testing.

    Returns:
        0 on valid dry-run plan, 2 on validation error or unverified --apply.
    """
    parser = argparse.ArgumentParser(description="Dry-run planner for isolated Oracle APEX Podman testbed.")
    parser.add_argument("--topology", choices=sorted(TOPOLOGIES), default="db-free-ords-apex")
    parser.add_argument("--network", default="apex-testbed-net")
    parser.add_argument("--db-port", type=int, default=1522)
    parser.add_argument("--ords-port", type=int, default=8181)
    parser.add_argument("--workspace", default="APEX_DEV")
    parser.add_argument("--env-file", default=".env.apex")
    parser.add_argument("--skills-ref", default="PIN_COMMIT_SHA_ON_ADOPTION")
    parser.add_argument("--apply", action="store_true", help="Reserved for Wave A1 after live manifest verification.")
    parser.add_argument("--approve", action="store_true", help="Explicit owner approval gate for --apply.")
    parser.add_argument("--json", action="store_true", help="Print JSON plan.")
    args = parser.parse_args(argv)
    try:
        plan = build_plan(
            topology=args.topology,
            network=args.network,
            db_port=args.db_port,
            ords_port=args.ords_port,
            workspace=args.workspace,
            env_file=args.env_file,
            skills_ref=args.skills_ref,
        )
    except ValueError as exc:
        print(f"Error: {exc}")
        return 2
    if args.apply:
        if not args.approve:
            print("Refusing --apply without explicit --approve owner confirmation.")
            return 2
        print("Live --apply is not yet verified/enabled (Wave A1 pending). Review the dry-run plan first.")
        return 2
    print(json.dumps(plan, indent=2) if args.json else format_plan(plan))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
