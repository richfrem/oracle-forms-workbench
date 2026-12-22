#!/usr/bin/env python3
"""Redacted read-only health check for isolated Oracle APEX Podman resources.

Usage:
    python3 apex_health_check.py [--status] [--db-port 1522] [--ords-port 8181] [--json]

Key Input Dependencies:
    - Python 3.9+ standard library only.
    - Optional CLI tools queried read-only: podman, sql (SQLcl).
    - Never reads or prints passwords, tokens, or `.env` contents.

Index:
    - OWNED_PREFIX: Container name prefix owned by this skill (``apex-``).
    - list_apex_containers: Query Podman for running/stopped ``apex-*`` containers.
    - tcp_reachable: Check whether a loopback TCP port accepts connections.
    - check_sqlcl: Check whether SQLcl is available on PATH.
    - collect_health: Aggregate container, port, and SQLcl status (redacted).
    - format_health: Format health results as concise human-readable text.
    - main: CLI entry point.
"""

from __future__ import annotations

import argparse
import json
import shutil
import socket
import subprocess
from typing import Any, Dict, List, Optional, Sequence

OWNED_PREFIX = "apex-"


def list_apex_containers() -> Dict[str, Any]:
    """List only Podman containers whose names start with ``apex-``.

    Returns:
        Dictionary with podman_available flag and list of ``{name, status}`` entries.
    """
    podman = shutil.which("podman")
    if not podman:
        return {"podman_available": False, "containers": []}
    try:
        proc = subprocess.run(
            [podman, "ps", "-a", "--format", "{{.Names}}\t{{.Status}}"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return {"podman_available": False, "containers": []}
    if proc.returncode != 0:
        return {"podman_available": False, "containers": []}
    containers: List[Dict[str, str]] = []
    for line in proc.stdout.splitlines():
        if "\t" not in line:
            continue
        name, status = line.split("\t", 1)
        if name.startswith(OWNED_PREFIX):
            containers.append({"name": name, "status": status.strip()})
    return {"podman_available": True, "containers": containers}


def tcp_reachable(port: int, host: str = "127.0.0.1", timeout: float = 1.0) -> bool:
    """Return True if a loopback TCP port accepts a connection.

    Args:
        port: TCP port to probe.
        host: Loopback interface address.
        timeout: Socket connect timeout in seconds.

    Returns:
        True when reachable, False otherwise.
    """
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def check_sqlcl() -> Dict[str, Any]:
    """Report whether SQLcl (`sql`) is installed on PATH without printing env vars.

    Returns:
        Dictionary with installed flag and path.
    """
    path = shutil.which("sql")
    return {"installed": bool(path), "path": path}


def collect_health(db_port: int, ords_port: int) -> Dict[str, Any]:
    """Collect redacted health status for isolated APEX testbed resources.

    Args:
        db_port: Isolated loopback database port.
        ords_port: Isolated loopback ORDS/APEX HTTP port.

    Returns:
        Structured health dictionary without credentials.
    """
    container_info = list_apex_containers()
    db_up = tcp_reachable(db_port)
    ords_up = tcp_reachable(ords_port)
    sqlcl = check_sqlcl()
    return {
        "owned_prefix": OWNED_PREFIX,
        "podman_available": container_info["podman_available"],
        "containers": container_info["containers"],
        "ports": {
            "db": {"host": "127.0.0.1", "port": db_port, "reachable": db_up},
            "ords": {"host": "127.0.0.1", "port": ords_port, "reachable": ords_up},
        },
        "sqlcl": sqlcl,
        "ready": bool(container_info["containers"]) and db_up and ords_up,
    }


def format_health(health: Dict[str, Any]) -> str:
    """Render redacted health check output as concise text.

    Args:
        health: Dictionary returned by ``collect_health``.

    Returns:
        Multi-line summary string.
    """
    lines = [
        f"Podman available: {health['podman_available']}",
        f"Owned containers ({health['owned_prefix']}*): {len(health['containers'])}",
    ]
    for item in health["containers"]:
        lines.append(f"  - {item['name']}: {item['status']}")
    lines.append(f"DB   127.0.0.1:{health['ports']['db']['port']}: {'UP' if health['ports']['db']['reachable'] else 'DOWN'}")
    lines.append(f"ORDS 127.0.0.1:{health['ports']['ords']['port']}: {'UP' if health['ports']['ords']['reachable'] else 'DOWN'}")
    lines.append(f"SQLcl on PATH: {health['sqlcl']['installed']}")
    lines.append(f"Testbed status: {'READY' if health['ready'] else 'NOT READY'}")
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entry point for redacted APEX testbed health checks.

    Args:
        argv: Optional argument sequence for testing.

    Returns:
        0 if ready (or when ``--status`` is passed), 1 if not ready.
    """
    parser = argparse.ArgumentParser(description="Redacted health check for isolated Oracle APEX testbed.")
    parser.add_argument("--status", action="store_true", help="Always exit 0 for status inspection.")
    parser.add_argument("--db-port", type=int, default=1522)
    parser.add_argument("--ords-port", type=int, default=8181)
    parser.add_argument("--json", action="store_true", help="Print JSON output.")
    args = parser.parse_args(argv)
    health = collect_health(db_port=args.db_port, ords_port=args.ords_port)
    print(json.dumps(health, indent=2) if args.json else format_health(health))
    if args.status or health["ready"]:
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
