#!/usr/bin/env python3
"""
check_skill_map.py (CLI)
=====================================

Purpose:
    Keeps references/skill-map.md honest. Fails when a skill named in the map does not exist in the plugin, when a
    skill in the plugin is neither mapped nor listed under "Not used", or when the same script (same bytes) exists
    in two skills (a copied how-to). Skills from other repositories are looked up in the global skills folder and
    only warned about when absent (the preflight enforces them).

Layer: Tooling / Skill Script (building-oracle-forms-apps)

Usage Examples:
    python3 check_skill_map.py
    python3 check_skill_map.py --skills-dir plugins/oracle-forms/.apm/skills

CLI Arguments:
    --skills-dir DIR   The plugin's skills folder (default: the folder holding this skill).
    --global-dir DIR   Where globally installed skills live (default ~/.claude/skills).

Output / exit codes:
    0 = map consistent. 1 = problems. 2 = bad input.
"""

import argparse
import hashlib
import re
import sys
from pathlib import Path
from typing import Dict, List

SKILL = Path(__file__).resolve().parent.parent
NAME = re.compile(r"`([a-z0-9]+(?:-[a-z0-9]+)+)`")


def section_names(text: str, heading: str) -> List[str]:
    m = re.search(rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    names: List[str] = []
    for line in (m.group(1).splitlines() if m else []):
        if line.startswith("|") and not line.startswith("|---"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            for cell in cells[:2] if heading != "Used by this process" else cells[1:2]:
                names += NAME.findall(cell)
    return names


def duplicate_scripts(skills_dir: Path) -> List[str]:
    seen: Dict[str, Path] = {}
    dups: List[str] = []
    for f in sorted(skills_dir.glob("*/scripts/*.py")):
        if f.name == "__init__.py" or f.stat().st_size < 200:
            continue
        digest = hashlib.sha256(f.read_bytes()).hexdigest()
        if digest in seen and seen[digest].parent.parent != f.parent.parent:
            dups.append(f"{seen[digest].parent.parent.name}/{seen[digest].name} == {f.parent.parent.name}/{f.name}")
        seen.setdefault(digest, f)
    return dups


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Check the skill map against the skills folder.")
    ap.add_argument("--skills-dir", default=str(SKILL.parent)); ap.add_argument("--global-dir", default=str(Path.home() / ".claude" / "skills"))
    ap.add_argument("--map", default=str(SKILL / "references" / "skill-map.md"))
    a = ap.parse_args(argv)
    skills_dir, global_dir, map_file = Path(a.skills_dir), Path(a.global_dir), Path(a.map)
    if not skills_dir.is_dir() or not map_file.is_file():
        print("FAIL  skills folder or map not found", file=sys.stderr)
        return 2
    text = map_file.read_text()
    local = {p.name for p in skills_dir.iterdir() if (p / "SKILL.md").is_file()}
    used = section_names(text, "Used by this process")
    other = section_names(text, "From other repositories")
    unused = section_names(text, "Not used by this process")
    problems: List[str] = []
    problems += [f"mapped skill '{n}' is not in {skills_dir}" for n in used + unused if n not in local]
    me = SKILL.name
    problems += [f"skill '{n}' is neither mapped nor listed under 'Not used'" for n in sorted(local)
                 if n != me and n not in used and n not in unused]
    problems += [f"copied script: {d}" for d in duplicate_scripts(skills_dir)]
    for n in other:
        if not (global_dir / n / "SKILL.md").is_file():
            print(f"WARN  {n} is not installed in {global_dir} (the preflight will refuse to start without it)")
    for p in problems:
        print(f"FAIL  {p}")
    print(f"MAP OK ({len(used)} used, {len(unused)} not used, {len(other)} external)" if not problems
          else f"MAP INVALID ({len(problems)} problem(s))")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
