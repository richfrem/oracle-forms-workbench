#!/usr/bin/env python3
"""
tnsnames_lib.py (library)
=====================================

Purpose:
    Shared helpers for check_tns.py and add_tns_alias.py: read settings from .env, find the Forms
    domain's tnsnames.ora, parse it into alias entries (balanced parentheses, not regex guessing),
    and render an entry from a template in ../assets/. Standard library only. Never prints passwords.

Layer: Tooling / Skill Script (connecting-to-oracle-databases)

Key Input Dependencies:
    - .env at the repository root (optional): OFW_ORACLE_HOME, OFW_FORMS_CONTAINER, DB_USER, DB_PASSWORD
    - <OFW_ORACLE_HOME>/user_projects/domains/base_domain/config/fmwconfig/tnsnames.ora (default file)
    - ../assets/tnsnames-*.entry templates (string.Template placeholders)

Key Functions:
    - find_repo_root(start: Path) -> Optional[Path]
    - load_settings() -> Dict[str, str]
    - default_tnsnames_path(settings: Dict[str, str]) -> Optional[Path]
    - forms_container(settings: Dict[str, str]) -> str
    - parse_tnsnames(text: str) -> Tuple[List[TnsEntry], List[str]]
    - is_ip_address(host: str) -> bool
    - render_entry(template: str, values: Dict[str, str]) -> str
    - remove_entry(text: str, alias: str) -> str

Consumed by:
    - scripts/check_tns.py, scripts/add_tns_alias.py
"""

import ipaddress
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from string import Template
from typing import Dict, List, Optional, Tuple

SCRIPTS = Path(__file__).resolve().parent
ASSETS = SCRIPTS.parent / "assets"
DOMAIN_TNS = Path("user_projects/domains/base_domain/config/fmwconfig/tnsnames.ora")
ALIAS_RE = re.compile(r"^([A-Za-z][A-Za-z0-9_.\-]*)\s*=", re.MULTILINE)


@dataclass
class TnsEntry:
    """One alias in a tnsnames.ora file, with the fields the checks need."""

    alias: str
    line: int
    start: int
    end: int
    body: str
    hosts: List[str] = field(default_factory=list)
    ports: List[str] = field(default_factory=list)
    service_name: str = ""
    sid: str = ""


# Walk up from a folder to the checkout root (the folder holding .git or start_testbed.py).
def find_repo_root(start: Path) -> Optional[Path]:
    """Return the repository root above start, or None outside a checkout."""
    for folder in [start, *start.parents]:
        if (folder / ".git").exists() or (folder / "start_testbed.py").is_file():
            return folder
    return None


# Read KEY=VALUE lines from .env without executing it (values may hold shell characters).
def _read_dotenv(path: Path) -> Dict[str, str]:
    """Parse a .env file; quotes around a value are removed. Missing file gives {}."""
    values: Dict[str, str] = {}
    if not path.is_file():
        return values
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.removeprefix("export ").strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        values[key] = value
    return values


# Settings come from .env first, then the shell environment overrides them.
def load_settings() -> Dict[str, str]:
    """Merge the repository .env (if found) with os.environ; the environment wins."""
    root = find_repo_root(Path.cwd()) or find_repo_root(SCRIPTS)
    settings = _read_dotenv(root / ".env") if root else {}
    settings.update({k: v for k, v in os.environ.items() if k.startswith(("OFW_", "DB_", "TNS_"))})
    return settings


# The domain tnsnames.ora under the host Oracle Home, which the Forms container mounts.
def default_tnsnames_path(settings: Dict[str, str]) -> Optional[Path]:
    """Return <OFW_ORACLE_HOME>/.../fmwconfig/tnsnames.ora, or None when OFW_ORACLE_HOME is unset."""
    home = settings.get("OFW_ORACLE_HOME", "")
    return Path(home).expanduser() / DOMAIN_TNS if home else None


# Container name: OFW_FORMS_CONTAINER, else the historical default.
def forms_container(settings: Dict[str, str]) -> str:
    """Return the Forms server container name."""
    return settings.get("OFW_FORMS_CONTAINER") or "forms-server-14c"


# Find the closing parenthesis that balances the first "(" at or after pos.
def _balanced_end(text: str, pos: int) -> Tuple[int, bool]:
    """Return (index after the balancing ')', balanced?) scanning from pos; comments are skipped."""
    depth, i, seen_open = 0, pos, False
    while i < len(text):
        ch = text[i]
        if ch == "#":
            nl = text.find("\n", i)
            i = len(text) if nl < 0 else nl
            continue
        if ch == "(":
            depth, seen_open = depth + 1, True
        elif ch == ")":
            depth -= 1
            if depth == 0 and seen_open:
                return i + 1, True
            if depth < 0:
                return i + 1, False
        elif seen_open is False and ALIAS_RE.match(text, i) and i > pos and text[i - 1] == "\n":
            return i, False
        i += 1
    return len(text), depth == 0 and seen_open


# Parse every alias; problems (unbalanced, empty) are returned as messages, not raised.
def parse_tnsnames(text: str) -> Tuple[List[TnsEntry], List[str]]:
    """Return (entries, problems) for a tnsnames.ora text."""
    entries: List[TnsEntry] = []
    problems: List[str] = []
    for match in ALIAS_RE.finditer(text):
        line_start = text.rfind("\n", 0, match.start()) + 1
        if text[line_start:match.start()].strip():
            continue
        if any(e.start < match.start() < e.end for e in entries):
            continue
        end, balanced = _balanced_end(text, match.end())
        line = text.count("\n", 0, match.start()) + 1
        body = text[match.end():end]
        entry = TnsEntry(alias=match.group(1), line=line, start=match.start(), end=end, body=body)
        if not balanced:
            problems.append(f"{entry.alias} (line {line}): parentheses do not balance")
        flat = re.sub(r"\s+", "", body)
        entry.hosts = re.findall(r"\(HOST=([^)]+)\)", flat, re.IGNORECASE)
        entry.ports = re.findall(r"\(PORT=([^)]+)\)", flat, re.IGNORECASE)
        svc = re.search(r"\(SERVICE_NAME=([^)]+)\)", flat, re.IGNORECASE)
        sid = re.search(r"\(SID=([^)]+)\)", flat, re.IGNORECASE)
        entry.service_name = svc.group(1) if svc else ""
        entry.sid = sid.group(1) if sid else ""
        entries.append(entry)
    return entries, problems


# True for a literal IPv4/IPv6 address (container addresses change between starts).
def is_ip_address(host: str) -> bool:
    """Return True when host is a numeric IP address rather than a name."""
    try:
        ipaddress.ip_address(host.strip("[]"))
        return True
    except ValueError:
        return False


# Fill a template's $placeholders; a missing value raises KeyError naming it.
def render_entry(template: str, values: Dict[str, str]) -> str:
    """Return the template with placeholders substituted, ending in one newline."""
    return Template(template).substitute(values).rstrip() + "\n"


# Remove one alias block (and the blank lines straight after it) from the text.
def remove_entry(text: str, alias: str) -> str:
    """Return text without the named alias; unchanged when the alias is absent."""
    entries, _ = parse_tnsnames(text)
    for entry in entries:
        if entry.alias.upper() == alias.upper():
            tail = text[entry.end:]
            return text[:entry.start] + tail.lstrip("\n")
    return text
