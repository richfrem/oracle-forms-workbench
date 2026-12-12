#!/usr/bin/env python3
"""
interview_state.py (CLI)
=====================================

Purpose:
    Drives the interview from the decision tree (assets/interview-tree.json). `next` returns the next few
    unanswered questions (a few at a time) and notes when they were asked; `answer` validates and saves an
    answer, copies it to its place in app.json, and adds the time between asking and answering to the owner's
    time; `status` shows progress; `validate` checks the tree itself. Answers live in <app-dir>/app.json under
    "interview", so an interview can stop and resume. The tree fixes the questions and their order; the agent
    adapts around it (follow-ups, free text) and never skips a required question.

Layer: Tooling / Skill Script (building-oracle-forms-apps)

Usage Examples:
    python3 interview_state.py validate
    python3 interview_state.py next --app-dir examples/demo --count 3
    python3 interview_state.py answer --app-dir examples/demo --node entry --value new_app
    python3 interview_state.py answer --app-dir examples/demo --node n_users --value "Clerk: enters requests" --value "Manager: approves"
    python3 interview_state.py status --app-dir examples/demo

CLI Arguments:
    next      : --app-dir, --count N (default 3), --tree FILE.
    answer    : --app-dir, --node ID, --value TEXT (repeatable for list answers), --extracted (drafted from a
                requirements document, to be confirmed: listed in the saved interview), --tree FILE.
    status    : --app-dir, --tree FILE.
    validate  : --tree FILE.

Output / exit codes:
    JSON on stdout for next and status. 0 = ok. 1 = invalid answer or tree. 2 = bad input.
"""

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

TREE = Path(__file__).resolve().parent.parent / "assets" / "interview-tree.json"
TYPES = ("choice", "yesno", "text", "list")


def load_tree(path: Optional[str] = None) -> Dict:
    return json.loads(Path(path or TREE).read_text())


def by_id(tree: Dict) -> Dict[str, Dict]:
    return {n["id"]: n for n in tree["nodes"]}


def successor(node: Dict, answers: Dict) -> Optional[str]:
    """The next node id, or None when it depends on an answer not given yet."""
    nxt = node.get("next")
    if isinstance(nxt, str):
        return nxt
    if "by_case" in nxt:
        case = answers.get("entry")
        return nxt["by_case"].get(case) if case else None
    if node["id"] in answers:
        return nxt["by_answer"].get(answers[node["id"]])
    return None


def validate_tree(tree: Dict) -> List[str]:
    nodes = by_id(tree)
    problems: List[str] = []
    if len(nodes) != len(tree["nodes"]):
        problems.append("duplicate node ids")
    if tree["start"] not in nodes:
        return problems + [f"start node {tree['start']} missing"]
    for n in tree["nodes"]:
        if n["kind"] == "end":
            continue
        ans = n.get("answer", {})
        if ans.get("type") not in TYPES:
            problems.append(f"{n['id']}: answer type must be one of {TYPES}")
        if ans.get("type") == "choice" and not ans.get("options"):
            problems.append(f"{n['id']}: a choice needs options")
        targets = [n["next"]] if isinstance(n.get("next"), str) else \
            list((n.get("next") or {}).get("by_answer", {}).values()) + list((n.get("next") or {}).get("by_case", {}).values())
        if not targets:
            problems.append(f"{n['id']}: no next")
        problems += [f"{n['id']}: next {t} does not exist" for t in targets if t not in nodes]
        nxt = n.get("next")
        if isinstance(nxt, dict) and "by_answer" in nxt:
            opts = ans.get("options") or (["yes", "no"] if ans.get("type") == "yesno" else None)
            if opts is None or sorted(nxt["by_answer"]) != sorted(opts):
                problems.append(f"{n['id']}: by_answer keys must equal the options")
        if not n.get("sets"):
            problems.append(f"{n['id']}: needs 'sets' (the app.json path it fills)")
    seen: set = set()
    stack = [tree["start"]]
    while stack:
        cur = stack.pop()
        if cur in seen or cur not in nodes:
            continue
        seen.add(cur)
        nxt = nodes[cur].get("next")
        if isinstance(nxt, str):
            stack.append(nxt)
        elif isinstance(nxt, dict):
            stack += list(nxt.get("by_answer", {}).values()) + list(nxt.get("by_case", {}).values())
    problems += [f"{i}: unreachable from the start" for i in nodes if i not in seen]
    state = {i: 0 for i in nodes}

    def dfs(i: str) -> bool:
        state[i] = 1
        nxt = nodes[i].get("next")
        outs = [nxt] if isinstance(nxt, str) else (list(nxt.get("by_answer", {}).values()) + list(nxt.get("by_case", {}).values()) if nxt else [])
        for o in outs:
            if o in nodes and (state[o] == 1 or (state[o] == 0 and dfs(o))):
                return True
        state[i] = 2
        return False

    if dfs(tree["start"]):
        problems.append("the tree has a cycle")
    if not any(n["kind"] == "end" for n in tree["nodes"]):
        problems.append("no end node")
    return problems


def load_app(app_dir: Path) -> Dict:
    f = app_dir / "app.json"
    app = json.loads(f.read_text()) if f.exists() else {}
    iv = app.setdefault("interview", {})
    iv.setdefault("answers", {}); iv.setdefault("asked", {}); iv.setdefault("log", []); iv.setdefault("owner_seconds", 0)
    return app


def save_app(app_dir: Path, app: Dict) -> None:
    app_dir.mkdir(parents=True, exist_ok=True)
    (app_dir / "app.json").write_text(json.dumps(app, indent=2, sort_keys=True) + "\n")


def set_path(app: Dict, dotted: str, value) -> None:
    cur = app
    parts = dotted.split(".")
    for p in parts[:-1]:
        cur = cur.setdefault(p, {})
    cur[parts[-1]] = value


def walk(tree: Dict, answers: Dict, limit: int) -> Tuple[List[Dict], bool]:
    nodes = by_id(tree)
    cur, out = tree["start"], []
    while cur:
        node = nodes[cur]
        if node["kind"] == "end":
            return out, True
        if cur in answers:
            cur = successor(node, answers)
            continue
        out.append(node)
        nxt = successor(node, answers)
        if nxt is None or len(out) >= limit:
            return out, False
        cur = nxt
    return out, False


def cmd_next(a) -> int:
    tree, app_dir = load_tree(a.tree), Path(a.app_dir)
    app = load_app(app_dir)
    pending, done = walk(tree, app["interview"]["answers"], a.count)
    stamp = time.time()
    for n in pending:
        app["interview"]["asked"].setdefault(n["id"], stamp)
    save_app(app_dir, app)
    print(json.dumps({"done": done, "questions": [
        {"id": n["id"], "text": n["text"], "help": n.get("help", ""), "type": n["answer"]["type"],
         "options": n["answer"].get("options") or (["yes", "no"] if n["answer"]["type"] == "yesno" else [])}
        for n in pending]}, indent=1))
    return 0


def cmd_answer(a) -> int:
    tree, app_dir = load_tree(a.tree), Path(a.app_dir)
    nodes = by_id(tree)
    node = nodes.get(a.node)
    app = load_app(app_dir)
    if not node or node["kind"] == "end":
        print(f"FAIL  no question {a.node}", file=sys.stderr)
        return 2
    pending, _ = walk(tree, app["interview"]["answers"], 99)
    if a.node not in {n["id"] for n in pending} and a.node not in app["interview"]["answers"]:
        print(f"FAIL  {a.node} is not on the current path yet", file=sys.stderr)
        return 1
    values = [v.strip() for v in (a.value or []) if v.strip()]
    kind = node["answer"]["type"]
    if not values:
        print("FAIL  an answer is required (the interview never skips a question)", file=sys.stderr)
        return 1
    if kind in ("choice", "yesno"):
        options = node["answer"].get("options") or ["yes", "no"]
        if len(values) != 1 or values[0] not in options:
            print(f"FAIL  {a.node}: answer must be one of {options}", file=sys.stderr)
            return 1
        value = values[0]
    elif kind == "list":
        value = [line for v in values for line in v.splitlines() if line.strip()]
    else:
        value = " ".join(values)
    iv = app["interview"]
    asked = iv["asked"].pop(a.node, None)
    gap = max(0, int(time.time() - asked)) if asked else 0
    iv["owner_seconds"] += gap
    iv["answers"][a.node] = value
    ext = iv.setdefault("extracted", [])           # answers drafted from a requirements document, not given by the requestor
    if getattr(a, "extracted", False) and a.node not in ext:
        ext.append(a.node)
    if not getattr(a, "extracted", False) and a.node in ext:
        ext.remove(a.node)
    iv["log"].append({"node": a.node, "at": time.strftime("%Y-%m-%dT%H:%M:%S"), "owner_seconds": gap})
    set_path(app, node["sets"], value)
    save_app(app_dir, app)
    print(f"saved {a.node} -> {node['sets']}")
    return 0


def cmd_status(a) -> int:
    tree = load_tree(a.tree)
    app = load_app(Path(a.app_dir))
    pending, done = walk(tree, app["interview"]["answers"], 1)
    print(json.dumps({"case": app["interview"]["answers"].get("entry"), "answered": len(app["interview"]["answers"]),
                      "done": done, "next": pending[0]["id"] if pending else None,
                      "owner_seconds": app["interview"]["owner_seconds"]}, indent=1))
    return 0


def cmd_validate(a) -> int:
    problems = validate_tree(load_tree(a.tree))
    for p in problems:
        print(f"FAIL  {p}")
    print("TREE OK" if not problems else f"TREE INVALID ({len(problems)} problem(s))")
    return 1 if problems else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Interview state driven by the decision tree.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("next", "answer", "status", "validate"):
        p = sub.add_parser(name)
        p.add_argument("--tree")
        if name != "validate":
            p.add_argument("--app-dir", required=True)
        if name == "next":
            p.add_argument("--count", type=int, default=3)
        if name == "answer":
            p.add_argument("--node", required=True); p.add_argument("--value", action="append")
            p.add_argument("--extracted", action="store_true")
    a = ap.parse_args(argv)
    return {"next": cmd_next, "answer": cmd_answer, "status": cmd_status, "validate": cmd_validate}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
