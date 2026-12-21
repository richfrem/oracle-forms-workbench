#!/usr/bin/env python3
"""Build an evidence INDEX for the JusticeFlow Wave 10 retrospective.

Walks only examples/justiceflow and writes a JSON index of files that fall into
the evidence categories (path, size, sha256, category). Files are never copied,
never opened for content beyond hashing, and never printed.

Skipped by name before any file is opened: hidden files and directories
(any path component starting with "."), names starting with ".env",
names matching "*.bak*", and __pycache__ directories. Symlinks are never
followed; a symlink whose target resolves outside the root is recorded as
refused, and every other symlink is recorded as skipped.

Usage:
  python3 scripts/collect_wave10_evidence.py --dry-run
  python3 scripts/collect_wave10_evidence.py --out <index.json>
"""

from __future__ import annotations

import argparse
import datetime as _dt
import fnmatch
import hashlib
import json
import os
import sys
from pathlib import Path

SCHEMA_VERSION = 1
ROOT = Path(__file__).resolve().parent.parent  # .../examples/justiceflow

# Ordered: the first matching category is the entry's primary "category".
# Patterns are fnmatch globs on the POSIX path relative to ROOT
# (lower-cased for matching, so "*.png" also catches "*.PNG").
CATEGORIES: dict[str, dict[str, object]] = {
    "requirements": {
        "description": "Original and revised requirements (handoff pack, owner decisions)",
        "patterns": ["docs/handoff/*", "docs/decisions.md"],
    },
    "architecture_decisions": {
        "description": "Architecture decisions and design records",
        "patterns": [
            "docs/decisions.md",
            "docs/architecture.md",
            "docs/data_model.md",
            "docs/api_contracts.md",
            "docs/security_matrix.md",
            "docs/lifecycles.md",
        ],
    },
    "source_to_artifact": {
        "description": "Authored sources (sql/, forms/, components/) and generated outputs referenced in docs",
        "patterns": ["sql/*", "forms/*", "components/*", "docs/erd.mmd"],
    },
    "work_orders": {
        "description": "Work orders and progress logs",
        "patterns": ["docs/work-orders/*", "docs/progress/*"],
    },
    "verified_rules_dependency": {
        "description": "Verified business rules, scenario contracts and dependency/traceability evidence",
        "patterns": ["rules/*", "docs/traceability.md", "docs/traceability.json"],
    },
    "defect_history": {
        "description": "Defect and issue history",
        "patterns": ["docs/issue_log.md"],
    },
    "skill_changes_tests": {
        "description": "Skill backport candidates, wave summaries and test suites",
        "patterns": [
            "docs/skill_backport_candidates.md",
            "docs/wave-summaries/summary-*",
            "tests/*",
        ],
    },
    "handoffs_interventions": {
        "description": "Handoffs, quota pauses, human interventions and checkpoints",
        "patterns": [
            "docs/run_ledger.jsonl",
            "checkpoints/*",
            "docs/wave-summaries/handoff-*",
            "docs/handoff/*",
        ],
    },
    "screenshots": {
        "description": "Screenshots (any PNG under the example app)",
        "patterns": ["*.png"],
    },
    "known_limitations": {
        "description": "Known limitations and open domain gaps",
        "patterns": ["docs/f3_status.md", "docs/domain_gaps.md"],
    },
}


def _skip_name(name: str) -> bool:
    """Return True for names that must never be indexed or opened."""
    lowered = name.lower()
    return (
        name.startswith(".")
        or lowered.startswith(".env")
        or fnmatch.fnmatch(lowered, "*.bak*")
        or name == "__pycache__"
    )


def _inside_root(path: Path, root_real: Path) -> bool:
    try:
        path.resolve().relative_to(root_real)
        return True
    except ValueError:
        return False


def _classify(rel_posix: str) -> list[str]:
    lowered = rel_posix.lower()
    matched = []
    for name, spec in CATEGORIES.items():
        for pattern in spec["patterns"]:  # type: ignore[union-attr]
            if fnmatch.fnmatch(lowered, pattern):
                matched.append(name)
                break
    return matched


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def collect(root: Path) -> dict[str, object]:
    """Walk root and return the index structure (no files written)."""
    root_real = root.resolve()
    counters = {"skipped_hidden_or_env_or_bak_or_pycache": 0, "symlink_skipped": 0,
                "symlink_refused_outside_root": 0}
    entries: list[dict[str, object]] = []
    unclassified = 0

    for dirpath, dirnames, filenames in os.walk(root_real, topdown=True, followlinks=False):
        kept_dirs = []
        for dname in sorted(dirnames):
            full = Path(dirpath) / dname
            if os.path.islink(full):
                counters["symlink_skipped"] += 1
                if not _inside_root(full, root_real):
                    counters["symlink_refused_outside_root"] += 1
                continue
            if _skip_name(dname):
                counters["skipped_hidden_or_env_or_bak_or_pycache"] += 1
                continue
            kept_dirs.append(dname)
        dirnames[:] = kept_dirs

        for fname in sorted(filenames):
            full = Path(dirpath) / fname
            if os.path.islink(full):
                counters["symlink_skipped"] += 1
                if not _inside_root(full, root_real):
                    counters["symlink_refused_outside_root"] += 1
                continue
            if _skip_name(fname):
                counters["skipped_hidden_or_env_or_bak_or_pycache"] += 1
                continue
            if not _inside_root(full, root_real):
                counters["symlink_refused_outside_root"] += 1
                continue
            rel = full.relative_to(root_real).as_posix()
            cats = _classify(rel)
            if not cats:
                unclassified += 1
                continue
            entries.append({
                "path": rel,
                "size": full.stat().st_size,
                "sha256": _sha256(full),
                "category": cats[0],
                "categories": cats,
            })

    entries.sort(key=lambda e: e["path"])  # type: ignore[index]
    per_category = {name: 0 for name in CATEGORIES}
    for entry in entries:
        for cat in entry["categories"]:  # type: ignore[index]
            per_category[cat] += 1

    return {
        "schema_version": SCHEMA_VERSION,
        "root": "examples/justiceflow",
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "policy": {
            "copies_files": False,
            "reads_content": "sha256 hashing only",
            "skips": "hidden, .env*, *.bak*, __pycache__, all symlinks",
        },
        "category_descriptions": {k: v["description"] for k, v in CATEGORIES.items()},
        "counts": {
            "files_indexed": len(entries),
            "per_category": per_category,
            "unclassified_files": unclassified,
            **counters,
        },
        "entries": entries,
    }


def _parse(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--dry-run", action="store_true",
                        help="print per-category counts as JSON; write nothing")
    parser.add_argument("--out", type=Path,
                        help="path of the index JSON to write (required unless --dry-run)")
    args = parser.parse_args(argv)
    if not args.dry_run and args.out is None:
        parser.error("--out is required unless --dry-run is given")
    return args


def main(argv: list[str]) -> int:
    args = _parse(argv)
    index = collect(ROOT)

    if args.dry_run:
        summary = {k: v for k, v in index.items() if k != "entries"}
        json.dump(summary, sys.stdout, indent=2)
        sys.stdout.write("\n")
        return 0

    out: Path = args.out
    if out.is_symlink():
        print("refusing to write: --out is a symlink", file=sys.stderr)
        return 2
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as handle:
        json.dump(index, handle, indent=2)
        handle.write("\n")
    print(f"wrote {index['counts']['files_indexed']} entries to {out}")  # type: ignore[index]
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
