#!/usr/bin/env python3
"""Read-only host, tool, and port preflight checks for the isolated APEX testbed.

Usage:
    python3 apex_preflight.py [--ports 1522,8181] [--min-disk-gb 20] [--json]

Key Input Dependencies:
    - Python 3.9+ standard library only (no external packages or env files).
    - Optional CLI tools probed read-only via PATH: podman, sql (SQLcl).

Index:
    - RESERVED_FORMS_PORTS: Ports reserved by the existing Forms 14c stack.
    - check_tool: Probe whether a CLI tool is installed and read its version line.
    - check_port_available: Test whether a loopback TCP port is currently unbound.
    - check_disk_gb: Return free disk space (GiB) for the given directory.
    - parse_ports: Parse a comma-separated port list into validated integers.
    - run_preflight: Collect all read-only host, tool, and port checks.
    - format_report: Render preflight results as human-readable text.
    - main: CLI entry point.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import socket
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

RESERVED_FORMS_PORTS = {1521, 7001, 7070, 9001}


def check_tool(name: str, version_args: Sequence[str] = ("--version",)) -> Dict[str, Any]:
    """Probe whether a CLI tool exists on PATH and capture its first version line.

    Args:
        name: Executable name to search on PATH.
        version_args: Arguments passed to read the version string.

    Returns:
        Dictionary with installed flag, path, and truncated version output.
    """
    path = shutil.which(name)
    if not path:
        return {"name": name, "installed": False, "path": None, "version": None}
    try:
        proc = subprocess.run(
            [path, *version_args],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        raw = (proc.stdout or proc.stderr).strip().splitlines()
        version = raw[0][:120] if raw else None
    except (OSError, subprocess.SubprocessError):
        version = None
    return {"name": name, "installed": True, "path": path, "version": version}


def check_port_available(port: int, host: str = "127.0.0.1") -> bool:
    """Return True if a TCP loopback port can be bound without conflict.

    Args:
        port: TCP port number to probe.
        host: Loopback interface address.

    Returns:
        True when the port is free to bind, False otherwise.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((host, port))
            return True
        except OSError:
            return False


def check_disk_gb(target_path: Path) -> float:
    """Return free disk space in GiB for the filesystem containing target_path.

    Args:
        target_path: Existing directory to inspect.

    Returns:
        Free disk space rounded to one decimal place in GiB.
    """
    usage = shutil.disk_usage(str(target_path))
    return round(usage.free / (1024 ** 3), 1)


def parse_ports(raw: str) -> List[int]:
    """Parse a comma-separated string of TCP ports into validated integers.

    Args:
        raw: Comma-separated port string (for example ``"1522,8181"``).

    Returns:
        List of integer ports in range 1..65535.

    Raises:
        ValueError: If any token is not a valid port or collides with Forms ports.
    """
    ports: List[int] = []
    for token in raw.split(","):
        cleaned = token.strip()
        if not cleaned:
            continue
        port = int(cleaned)
        if not 1 <= port <= 65535:
            raise ValueError(f"Port out of range (1-65535): {port}")
        if port in RESERVED_FORMS_PORTS:
            raise ValueError(
                f"Port {port} is reserved by the existing Forms 14c stack; pick an isolated port."
            )
        ports.append(port)
    if not ports:
        raise ValueError("At least one isolated port is required.")
    return ports


def run_preflight(ports: Sequence[int], min_disk_gb: float, disk_path: Path) -> Dict[str, Any]:
    """Run all read-only preflight checks for an isolated APEX testbed.

    Args:
        ports: Candidate isolated loopback ports.
        min_disk_gb: Minimum recommended free disk space in GiB.
        disk_path: Path whose filesystem is checked for free space.

    Returns:
        Structured report with host info, tool checks, port checks, and ok flag.
    """
    free_gb = check_disk_gb(disk_path)
    podman = check_tool("podman")
    sqlcl = check_tool("sql", ("-version",))
    port_results = [
        {"port": p, "available": check_port_available(p), "isolated_from_forms": p not in RESERVED_FORMS_PORTS}
        for p in ports
    ]
    blockers: List[str] = []
    if not podman["installed"]:
        blockers.append("podman not found on PATH")
    if free_gb < min_disk_gb:
        blockers.append(f"free disk {free_gb} GiB is below recommended {min_disk_gb} GiB")
    for item in port_results:
        if not item["available"]:
            blockers.append(f"loopback port {item['port']} is already in use")
    return {
        "host": {
            "os": platform.system(),
            "release": platform.release(),
            "arch": platform.machine(),
            "cpu_count": os.cpu_count(),
            "free_disk_gb": free_gb,
        },
        "tools": {"podman": podman, "sqlcl": sqlcl},
        "ports": port_results,
        "warnings": [] if sqlcl["installed"] else ["sql (SQLcl >=26.1) not found on PATH"],
        "blockers": blockers,
        "ok": len(blockers) == 0,
    }


def format_report(report: Dict[str, Any]) -> str:
    """Render a preflight result dictionary as concise human-readable text.

    Args:
        report: Dictionary returned by ``run_preflight``.

    Returns:
        Multi-line summary string.
    """
    host = report["host"]
    lines = [
        f"Host: {host['os']} ({host['arch']}), CPUs: {host['cpu_count']}, Free disk: {host['free_disk_gb']} GiB",
        f"Podman: {'OK' if report['tools']['podman']['installed'] else 'MISSING'} "
        f"({report['tools']['podman'].get('version') or 'not found'})",
        f"SQLcl:  {'OK' if report['tools']['sqlcl']['installed'] else 'MISSING'} "
        f"({report['tools']['sqlcl'].get('version') or 'not found'})",
    ]
    for port_info in report["ports"]:
        state = "FREE" if port_info["available"] else "IN USE"
        lines.append(f"Port 127.0.0.1:{port_info['port']}: {state}")
    for warn in report["warnings"]:
        lines.append(f"Warning: {warn}")
    for blocker in report["blockers"]:
        lines.append(f"Blocker: {blocker}")
    lines.append(f"Preflight status: {'READY' if report['ok'] else 'BLOCKED'}")
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Parse arguments, run read-only preflight checks, and print the report.

    Args:
        argv: Optional argument sequence for testing.

    Returns:
        0 when preflight has no blockers, 1 when blockers are found, 2 on bad args.
    """
    parser = argparse.ArgumentParser(description="Read-only preflight for isolated Oracle APEX Podman testbed.")
    parser.add_argument("--ports", default="1522,8181", help="Comma-separated isolated loopback ports.")
    parser.add_argument("--min-disk-gb", type=float, default=20.0, help="Minimum free disk space in GiB.")
    parser.add_argument("--json", action="store_true", help="Print JSON output.")
    args = parser.parse_args(argv)
    try:
        ports = parse_ports(args.ports)
    except ValueError as exc:
        print(f"Error: {exc}")
        return 2
    report = run_preflight(ports=ports, min_disk_gb=args.min_disk_gb, disk_path=Path.cwd())
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(format_report(report))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
