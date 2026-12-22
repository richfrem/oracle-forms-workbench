#!/usr/bin/env python3
"""Safely stop only owned ``apex-*`` Podman containers without removing volumes.

Usage:
    python3 stop_apex_testbed.py [--dry-run] [--json]
    python3 stop_apex_testbed.py --execute --approve

Key Input Dependencies:
    - Python 3.9+ standard library only.
    - Optional CLI tool: podman (never touches non-``apex-*`` containers).

Index:
    - OWNED_PREFIX: Container name prefix eligible to stop (``apex-``).
    - filter_owned_containers: Filter container names strictly to ``apex-*``.
    - discover_running_apex: Query Podman for running ``apex-*`` containers.
    - stop_containers: Stop validated ``apex-*`` containers (or preview on dry-run).
    - main: CLI entry point.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from typing import Any, Dict, List, Optional, Sequence

OWNED_PREFIX = "apex-"


def filter_owned_containers(names: Sequence[str]) -> List[str]:
    """Return only container names that strictly match the ``apex-*`` prefix.

    Args:
        names: Candidate container names.

    Returns:
        Sorted list of owned container names.
    """
    return sorted({name.strip() for name in names if name.strip().startswith(OWNED_PREFIX)})


def discover_running_apex() -> List[str]:
    """Query Podman for currently running ``apex-*`` containers.

    Returns:
        Sorted list of running ``apex-*`` container names (empty if Podman unavailable).
    """
    podman = shutil.which("podman")
    if not podman:
        return []
    try:
        proc = subprocess.run(
            [podman, "ps", "--format", "{{.Names}}"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if proc.returncode != 0:
        return []
    return filter_owned_containers(proc.stdout.splitlines())


def stop_containers(names: Sequence[str], execute: bool = False) -> Dict[str, Any]:
    """Stop validated ``apex-*`` containers or return a dry-run preview.

    Args:
        names: Container names to stop (re-filtered to ``apex-*``).
        execute: When True, invoke ``podman stop`` on each owned container.

    Returns:
        Summary dictionary with mode, targeted containers, and stopped list.
    """
    targets = filter_owned_containers(names)
    if not execute:
        return {"mode": "dry-run", "targets": targets, "stopped": [], "errors": []}
    podman = shutil.which("podman")
    if not podman:
        return {"mode": "execute", "targets": targets, "stopped": [], "errors": ["podman not found on PATH"]}
    stopped: List[str] = []
    errors: List[str] = []
    for name in targets:
        proc = subprocess.run([podman, "stop", name], capture_output=True, text=True, timeout=60, check=False)
        if proc.returncode == 0:
            stopped.append(name)
        else:
            errors.append(f"{name}: {(proc.stderr or proc.stdout).strip()[:200]}")
    return {"mode": "execute", "targets": targets, "stopped": stopped, "errors": errors}


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entry point for stopping only ``apex-*`` Podman containers.

    Args:
        argv: Optional argument sequence for testing.

    Returns:
        0 on success / dry-run, 1 if stop errors occurred, 2 if unapproved execute.
    """
    parser = argparse.ArgumentParser(description="Stop only owned apex-* Podman containers (dry-run by default).")
    parser.add_argument("--dry-run", action="store_true", help="Preview containers that would be stopped (default).")
    parser.add_argument("--execute", action="store_true", help="Actually run podman stop on apex-* containers.")
    parser.add_argument("--approve", action="store_true", help="Explicit owner approval gate for --execute.")
    parser.add_argument("--json", action="store_true", help="Print JSON output.")
    args = parser.parse_args(argv)
    if args.execute and not args.approve:
        print("Refusing --execute without explicit --approve owner confirmation.")
        return 2
    targets = discover_running_apex()
    result = stop_containers(targets, execute=bool(args.execute))
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"Mode: {result['mode']} | Targeted apex-* containers: {result['targets'] or ['none']}")
        if result["errors"]:
            for err in result["errors"]:
                print(f"Error: {err}")
    return 1 if result["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
