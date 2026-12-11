#!/usr/bin/env python3
"""
runlib.py (library)
=====================================

Purpose:
    Shared helpers for run_step.py and audit_run.py: the hash-chained run log, file hashes, the catalogue
    fingerprint and the run files. Standard library only.

Layer: Tooling / Skill Script (building-oracle-forms-apps)

Usage Examples:
    from runlib import load_run, read_log, entry_hash
"""

import hashlib
import importlib.util
import json
import os
import subprocess
import time
from pathlib import Path
from typing import Dict, List, Optional

SKILL = Path(__file__).resolve().parent.parent
TEMPLATE = SKILL / "assets" / "run-checklist.json"
RUN_FILES = ("run.json", "checklist.json", "run-log.jsonl")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def template() -> Dict:
    return json.loads(TEMPLATE.read_text())


def template_hash(tpl: Dict) -> str:
    return sha256_text(json.dumps(tpl["steps"], sort_keys=True))


def manage_rules_path() -> Path:
    env = os.environ.get("OFW_MANAGE_RULES")
    return Path(env) if env else SKILL.parent / "testing-oracle-forms-apps" / "scripts" / "manage_rules.py"


def _manage_rules():
    path = manage_rules_path()
    spec = importlib.util.spec_from_file_location("manage_rules", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def catalogue_fingerprint(catalogue: Path) -> str:
    mod = _manage_rules()
    return mod.fingerprint(mod.load_catalogue(catalogue))


def catalogue_run_type(catalogue: Path) -> str:
    mod = _manage_rules()
    return mod.run_type(mod.load_catalogue(catalogue))


def git_sha(folder: Path) -> str:
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], cwd=folder, capture_output=True, text=True, timeout=10)
        return out.stdout.strip() if out.returncode == 0 else "none"
    except (OSError, subprocess.SubprocessError):
        return "none"


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def load_run(run_dir: Path) -> Dict:
    return json.loads((run_dir / "run.json").read_text())


def app_dir(run_dir: Path) -> Path:
    return Path(load_run(run_dir)["app_dir"])


def entry_hash(prev: str, entry: Dict) -> str:
    body = {k: v for k, v in entry.items() if k != "hash"}
    return sha256_text(prev + json.dumps(body, sort_keys=True))


def read_log(run_dir: Path) -> List[Dict]:
    log = run_dir / "run-log.jsonl"
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text().splitlines() if line.strip()]


def append_entry(run_dir: Path, entry: Dict) -> Dict:
    entries = read_log(run_dir)
    prev = entries[-1]["hash"] if entries else "genesis"
    entry = dict(entry, seq=len(entries) + 1, ts=now(), prev=prev)
    entry["hash"] = entry_hash(prev, entry)
    with (run_dir / "run-log.jsonl").open("a") as fh:
        fh.write(json.dumps(entry, sort_keys=True) + "\n")
    return entry


def evidence_record(app: Path, rel_paths: List[str]) -> Optional[List[Dict]]:
    out = []
    for rel in rel_paths:
        p = (app / rel).resolve()
        if not p.is_file() or app.resolve() not in p.parents:
            return None
        out.append({"path": rel, "sha256": sha256_file(p)})
    return out
