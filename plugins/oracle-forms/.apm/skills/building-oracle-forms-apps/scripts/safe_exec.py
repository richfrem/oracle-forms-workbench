#!/usr/bin/env python3
"""
safe_exec.py (CLI)
=====================================

Purpose:
    Deterministic guards for the unsafe-execution patterns that recurred in the JusticeFlow build: deleting
    with wildcards or unresolved paths, workspace paths nobody validated, pipelines that hide a failure,
    environment and credential dumps, passwords on a command line, and a missing `python` or PyYAML that
    silently disabled hooks. Subcommands:
      rm       remove one path only if it resolves inside an allowed root and is not the root
      path     check that a path resolves inside an allowed root (symlink escapes rejected)
      lint     scan shell/python/markdown prompt files and (with --command) a single command line
      hook     Claude Code PreToolUse hook: reads the tool call JSON on stdin, exits 2 to block a Bash call
      prereqs  check python3, python, PyYAML and a writable work dir; names the fix, changes nothing
    It is a static, pattern-based guard. It cannot see commands built at run time and it does not sandbox.

Layer: Tooling / Skill Script (building-oracle-forms-apps)

Usage Examples:
    python3 safe_exec.py path --root "$OFW_WORK_DIR/app" "$OFW_WORK_DIR/app/scratch.ab12"
    python3 safe_exec.py rm   --root "$OFW_WORK_DIR/app/scratch.ab12" "$OFW_WORK_DIR/app/scratch.ab12/out.txt"
    python3 safe_exec.py lint scripts/orchestrate.sh docs/work-orders/WO-7A.md
    python3 safe_exec.py lint --command 'rm -rf "$S"/*'
    python3 safe_exec.py prereqs
    # opt-in enforcement in .claude/settings.json (owner decides; this file does not edit settings):
    #   "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command",
    #     "command": "python3 /abs/path/safe_exec.py hook"}]}]}

Output / exit codes:
    0 = ok, 1 = findings or refused, 2 = bad input or (hook) block.
"""
import json
import os
import re
import shutil
import sys
from pathlib import Path

RULES = [
    ("SE-RM-WILDCARD", re.compile(r"\brm\b[^\n|;&]*\s-[a-zA-Z]*[rf][a-zA-Z]*\b[^\n|;&]*[*?]"), "rm -r/-f with a wildcard"),
    ("SE-RM-ROOT", re.compile(r"\brm\b[^\n|;&]*\s-[a-zA-Z]*[rf][a-zA-Z]*\s+(/|~|\$HOME|\"\$HOME\")(\s|/?$)"), "rm -r/-f on root or home"),
    ("SE-RM-UNSET", re.compile(r"\brm\b[^\n|;&]*\s-[a-zA-Z]*r[a-zA-Z]*\s+(?:--\s+)?\"?\$\{?[A-Za-z_]+\}?\"?/?(\s|$)"), "rm -r on a bare variable (can be empty): validate with safe_exec.py rm"),
    ("SE-ENV-DUMP", re.compile(r"(^|[;&|\s])(printenv|env|export\s+-p|set)\s*(\||>|$|;)"), "environment dump"),
    ("SE-ENV-CAT", re.compile(r"\b(cat|less|more|head|tail|grep|sed|awk)\b[^\n|;&]*\.env\b"), "reads a .env file (credentials)"),
    ("SE-ECHO-SECRET", re.compile(r"\becho\b[^\n]*\$\{?[A-Za-z_]*(PASSWORD|PASSWD|SECRET|TOKEN)[A-Za-z_]*\}?", re.I), "echoes a secret variable"),
    ("SE-ARGV-PASSWORD", re.compile(r"(--password[= ]\S+|\s-p\s*['\"]?\w{4,}|(?:^|[\s'\"])\w+/[^\s@/\"']{4,}@[\w.:/-]+)"), "credential on a command line (visible in process list)"),
    ("SE-PIPE-MASK", re.compile(r"\|\s*(tail|head|tee|cat|grep)\b"), "pipeline can mask a failure unless set -o pipefail and the exit code is checked"),
]
PIPEFAIL = re.compile(r"set\s+-[a-zA-Z]*o\s+pipefail|set\s+-[a-zA-Z]*e[a-zA-Z]*o\s+pipefail|pipefail")


def resolve_inside(path, root):
    r = Path(root).resolve(strict=True)
    p = Path(path)
    rp = p.resolve(strict=False)
    if p.is_symlink() and not str(p.resolve()).startswith(str(r) + os.sep) and p.resolve() != r:
        return None, "symlink escapes the root"
    if any(c in str(path) for c in "*?[]"):
        return None, "wildcards are not allowed"
    if rp == r:
        return None, "path is the root itself"
    if r not in rp.parents:
        return None, f"{rp} is outside {r}"
    return rp, ""


def cmd_path(a):
    root, paths = parse_root(a)
    bad = 0
    for p in paths:
        rp, why = resolve_inside(p, root)
        print(("OK    " + str(rp)) if rp else f"FAIL  {p}: {why}")
        bad += 0 if rp else 1
    return 1 if bad else 0


def parse_root(a):
    if "--root" not in a or a.index("--root") + 1 >= len(a):
        print("ERROR --root DIR is required")
        sys.exit(2)
    i = a.index("--root")
    root = a[i + 1]
    paths = a[:i] + a[i + 2:]
    if not Path(root).is_dir():
        print(f"ERROR root {root} is not a directory")
        sys.exit(2)
    home, r = Path.home().resolve(), Path(root).resolve()
    if r in (Path("/"), home) or r == home.parent:
        print("ERROR root is too broad (filesystem root or home)")
        sys.exit(2)
    return root, paths


def cmd_rm(a):
    root, paths = parse_root(a)
    if not paths:
        print("ERROR no path given")
        return 2
    bad = 0
    for p in paths:
        rp, why = resolve_inside(p, root)
        if not rp:
            print(f"REFUSED {p}: {why}")
            bad += 1
        elif not rp.exists() and not rp.is_symlink():
            print(f"SKIP    {rp}: does not exist")
        elif rp.is_dir() and not rp.is_symlink():
            shutil.rmtree(rp)
            print(f"REMOVED {rp}")
        else:
            rp.unlink()
            print(f"REMOVED {rp}")
    return 1 if bad else 0


def lint_text(text, name, is_script):
    out = []
    lines = text.splitlines()
    has_pf = bool(PIPEFAIL.search(text))
    for n, line in enumerate(lines, 1):
        s = line.strip()
        if s.startswith("#") or s.startswith("//") or "safe_exec:allow" in line:
            continue
        for rid, rx, msg in RULES:
            if rid == "SE-PIPE-MASK" and (not is_script or has_pf):
                continue
            if rx.search(line):
                out.append(f"{name}:{n}: {rid} {msg}: {s[:110]}")
    return out


def cmd_lint(a):
    if a and a[0] == "--command":
        f = lint_text(" ".join(a[1:]), "command", True)
        for x in f:
            print("FAIL  " + x)
        print("COMMAND OK" if not f else f"COMMAND: {len(f)} finding(s)")
        return 1 if f else 0
    found = 0
    for p in a:
        try:
            t = Path(p).read_text(errors="replace")
        except OSError as e:
            print(f"ERROR {p}: {e}")
            return 2
        for x in lint_text(t, Path(p).name, Path(p).suffix in (".sh", ".bash", ".zsh")):
            print("FAIL  " + x)
            found += 1
    print("SAFE-EXEC LINT OK" if not found else f"SAFE-EXEC LINT: {found} finding(s)")
    return 1 if found else 0


def cmd_hook():
    try:
        call = json.load(sys.stdin)
    except ValueError:
        return 0
    cmd = (call.get("tool_input") or {}).get("command", "") if call.get("tool_name") == "Bash" else ""
    f = lint_text(cmd, "command", False)
    block = [x for x in f if "SE-PIPE-MASK" not in x]
    if block:
        print("safe_exec blocked this command:\n" + "\n".join(block), file=sys.stderr)
        return 2
    return 0


def cmd_prereqs():
    bad = 0
    for exe in ("python3", "python"):
        p = shutil.which(exe)
        print(("OK    " if p else "MISSING ") + f"{exe}" + (f" -> {p}" if p else ""))
        if not p and exe == "python":
            print("      fix: hooks and scripts must call python3, or the owner creates a `python` shim (not done here)")
    try:
        import yaml  # noqa: F401
        print("OK    PyYAML importable")
    except ImportError:
        print("MISSING PyYAML (import yaml fails): hooks that parse YAML are inert; add pyyaml to the skill's .in file and pip-compile the lock, never pip install ad hoc")
        bad += 1
    wd = os.environ.get("OFW_WORK_DIR", "")
    if not wd or not Path(wd).is_dir() or not os.access(wd, os.W_OK):
        print("MISSING OFW_WORK_DIR (set, existing, writable)")
        bad += 1
    else:
        print("OK    OFW_WORK_DIR writable")
    return 1 if bad else 0


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    c, a = argv[0], argv[1:]
    return {"rm": cmd_rm, "path": cmd_path, "lint": cmd_lint}.get(c, lambda x: (cmd_hook() if c == "hook" else cmd_prereqs() if c == "prereqs" else (print(__doc__) or 2)))(a)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
