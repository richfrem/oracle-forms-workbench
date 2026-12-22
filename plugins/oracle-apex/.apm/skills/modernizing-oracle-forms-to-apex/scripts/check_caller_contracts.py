#!/usr/bin/env python3
"""Check whether a Forms caller/trigger file echoes a property back after an event.

Before changing an interactive component's state handling during modernization,
verify whether the caller sets the state/selection property back after receiving
the custom event.

Usage:
    python3 check_caller_contracts.py path/to/form_source.py --event BOOKING_SELECTED --echo-prop SELECTED_ID [--json]

Key Input Dependencies:
    - Python 3.9+ standard library only.
    - Read-only access to the specified Forms trigger/generator text file.

Index:
    - analyze_caller_source: Search source text for event handling and property echo lines.
    - main: CLI entry point.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence


def _is_comment_line(line: str) -> bool:
    """Return True when a line is a Python, SQL, or JS comment."""
    stripped = line.lstrip()
    return stripped.startswith("#") or stripped.startswith("--") or stripped.startswith("//")


def analyze_caller_source(text: str, event_name: str, echo_prop: str, window_lines: int = 80) -> Dict[str, Any]:
    """Scan non-comment caller source lines to check if an event handler echoes ``echo_prop``.

    Args:
        text: Full source text of the Forms trigger or form generator file.
        event_name: Custom event name to locate (for example ``BOOKING_SELECTED``).
        echo_prop: Property expected to be written back (for example ``SELECTED_ID``).
        window_lines: Number of lines after each event match to inspect for echo.

    Returns:
        Dictionary with event match line numbers, echo match line numbers, and safe flags.
    """
    lines = text.splitlines()
    event_upper = event_name.upper()
    prop_upper = echo_prop.upper()
    event_lines: List[int] = [
        idx + 1 for idx, line in enumerate(lines)
        if not _is_comment_line(line) and event_upper in line.upper()
    ]
    echo_lines: List[int] = []
    for line_no in event_lines:
        start = max(0, line_no - 1)
        end = min(len(lines), start + window_lines)
        for offset in range(start, end):
            raw = lines[offset]
            if _is_comment_line(raw):
                continue
            upper = raw.upper()
            if prop_upper in upper and ("SET_" in upper or "SET_BEAN" in upper or "CUSTOM_PROPERTY" in upper or "ECHO" in upper):
                echo_lines.append(offset + 1)
    file_echo_lines = [
        idx + 1
        for idx, line in enumerate(lines)
        if not _is_comment_line(line)
        and prop_upper in line.upper()
        and ("SET_" in line.upper() or "SET_BEAN" in line.upper() or "CUSTOM_PROPERTY" in line.upper() or "ECHO" in line.upper())
    ]
    unique_echoes = sorted(set(echo_lines))
    return {
        "event_name": event_name,
        "echo_prop": echo_prop,
        "event_lines": event_lines,
        "echo_lines": unique_echoes,
        "file_echo_lines": file_echo_lines if event_lines else [],
        "event_found": bool(event_lines),
        "echo_detected": bool(unique_echoes),
        "echo_detected_in_file": bool(file_echo_lines) and bool(event_lines),
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entry point for checking Forms event-to-property echo contracts.

    Args:
        argv: Optional argument sequence for testing.

    Returns:
        0 when event and echo are found (inline or in file), 1 when echo is missing, 2 on read error.
    """
    parser = argparse.ArgumentParser(description="Check if a Forms caller echoes a property back after an event.")
    parser.add_argument("source", type=Path, help="Path to Forms trigger or generator source file.")
    parser.add_argument("--event", required=True, help="Custom event name to check.")
    parser.add_argument("--echo-prop", required=True, help="Property name expected to be echoed back.")
    parser.add_argument("--window", type=int, default=80, help="Lines to inspect after each event hit.")
    parser.add_argument("--json", action="store_true", help="Print JSON output.")
    args = parser.parse_args(argv)
    try:
        text = args.source.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"Error reading {args.source}: {exc}")
        return 2
    result = analyze_caller_source(text, args.event, args.echo_prop, window_lines=args.window)
    result["source"] = str(args.source)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        if result["echo_detected"]:
            status = "ECHO DETECTED (inline)"
        elif result["echo_detected_in_file"]:
            status = "ECHO DETECTED (indirect/file-wide — verify call path)"
        else:
            status = "NO ECHO DETECTED"
        print(f"{status}: {args.event} -> {args.echo_prop} in {args.source}")
        print(f"  event lines:     {result['event_lines'] or ['none']}")
        print(f"  echo lines:      {result['echo_lines'] or ['none']}")
        print(f"  file echo lines: {result['file_echo_lines'] or ['none']}")
    return 0 if (result["echo_detected"] or result["echo_detected_in_file"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
