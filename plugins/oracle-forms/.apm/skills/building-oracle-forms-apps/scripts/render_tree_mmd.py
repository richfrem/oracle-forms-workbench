#!/usr/bin/env python3
"""
render_tree_mmd.py (CLI)
=====================================

Purpose:
    Generates the Mermaid diagram of the interview tree from assets/interview-tree.json, so the owner can see the
    tree without a second copy to maintain. Output is deterministic (no timestamps, fixed order).
    --check fails when the committed diagram differs from what the tree would produce (a hand edit or a stale file).

Layer: Tooling / Skill Script (building-oracle-forms-apps)

Usage Examples:
    python3 render_tree_mmd.py --out assets/interview-tree.mmd
    python3 render_tree_mmd.py --out assets/interview-tree.mmd --check

CLI Arguments:
    --tree FILE  The tree (default assets/interview-tree.json).
    --out FILE   The diagram file to write (or, with --check, to compare).
    --check      Do not write; exit 1 if the file differs.

Output / exit codes:
    0 = written or identical. 1 = differs (--check). 2 = bad input.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import interview_state  # noqa: E402


def label(text: str, limit: int = 60) -> str:
    text = text.replace('"', "'").replace("\n", " ")
    return text if len(text) <= limit else text[: limit - 3].rstrip() + "..."


def render(tree: dict) -> str:
    lines = ["flowchart TD", f"    %% generated from interview-tree.json (version {tree['version']}); do not edit by hand"]
    for n in tree["nodes"]:
        shape = f'(["{n["id"]}: {label(n["text"])}"])' if n["kind"] == "end" else f'["{n["id"]}: {label(n["text"])}"]'
        lines.append(f"    {n['id']}{shape}")
    for n in tree["nodes"]:
        nxt = n.get("next")
        if isinstance(nxt, str):
            lines.append(f"    {n['id']} --> {nxt}")
        elif isinstance(nxt, dict):
            for key in ("by_answer", "by_case"):
                for opt in sorted(nxt.get(key, {})):
                    lines.append(f"    {n['id']} -->|{opt}| {nxt[key][opt]}")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Render the interview tree as Mermaid.")
    ap.add_argument("--tree"); ap.add_argument("--out", required=True); ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    tree = interview_state.load_tree(a.tree)
    problems = interview_state.validate_tree(tree)
    if problems:
        print("FAIL  tree invalid: " + "; ".join(problems), file=sys.stderr)
        return 2
    text, out = render(tree), Path(a.out)
    if a.check:
        if not out.exists() or out.read_text() != text:
            print(f"FAIL  {out} differs from the tree: regenerate it with render_tree_mmd.py --out {out}")
            return 1
        print(f"OK  {out} matches the tree")
        return 0
    out.write_text(text)
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
