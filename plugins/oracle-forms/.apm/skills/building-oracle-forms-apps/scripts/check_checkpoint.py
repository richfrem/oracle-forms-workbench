#!/usr/bin/env python3
"""
check_checkpoint.py (CLI)
=====================================

Purpose:
    Validates a build checkpoint JSON for contradictory claims about the CURRENT state, such as free text that
    still says "nothing pushed" or "ui rerun pending" after the work was merged and verified.

Checkpoint convention:
    {
      "events":  [ {"at": "2026-01-02T10:00Z", "kind": "merge", "text": "merged PR 12"} ],   # append-only history
      "current": {                                                                        # the one current view
        "branch": "main", "commit": "abc1234", "merged": true, "pushed": true, "note": "",
        "status": "free text", "remote": "free text",
        "regression": {"db": {"result": "pass", "commit": "abc1234"}, "ui": {"result": "pass", "commit": "abc1234"}},
        "open_decisions": []
      }
    }
    History belongs in events (never edited, only appended). Everything that says what is true NOW belongs in
    current and is rewritten each time. Old text such as "pending" is fine in events, not in current.

Checks:
    - current is an object, events is a list, open_decisions is a list;
    - current.merged true with current.pushed false needs a non-empty current.note;
    - status / remote (in current, or top level) holding stale phrases (nothing pushed, not merged, pending,
      skipped, not done, to do, rerun) while current says merged, or every regression result is pass;
    - a regression commit that differs from current.commit (when current.commit is given);
    - legacy files with neither events nor current: informational message, exit 0 (exit 1 with --strict).
    A file with only one of events/current is flagged as a malformed new-format file.

Layer: Tooling / Skill Script (building-oracle-forms-apps)

Usage Examples:
    python3 check_checkpoint.py checkpoint.json
    python3 check_checkpoint.py checkpoint.json --json --strict

CLI Arguments:
    file       The checkpoint JSON file.
    --strict   Legacy-format files fail instead of giving an informational message.
    --json     Print the report as JSON.

Output / exit codes:
    0 = consistent (or legacy, not strict). 1 = contradictions found. 2 = unreadable input.
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional

STALE = re.compile(r"nothing\s+(?:is\s+)?(?:pushed|merged)|not\s+(?:yet\s+)?(?:pushed|merged|done|verified)|"
                   r"\bpending\b|\bskipped\b|\bto\s*do\b|\bTODO\b|\bre-?run\b|\bnot\s+run\b", re.I)
PASS = {"pass", "passed", "ok", "green"}


def check(doc) -> Dict:
    fails: List[str] = []
    infos: List[str] = []
    if not isinstance(doc, dict):
        return {"ok": False, "failures": ["top level must be a JSON object"], "info": [], "legacy": False}
    has_e, has_c = "events" in doc, "current" in doc
    if not has_e and not has_c:
        infos.append("legacy format (no events/current): current-state checks not applied")
        return {"ok": True, "failures": [], "info": infos, "legacy": True}
    if not has_c:
        fails.append("'current' is missing (new-format file needs events and current)")
    if not has_e:
        fails.append("'events' is missing (new-format file needs events and current)")
    if has_e and not isinstance(doc["events"], list):
        fails.append("'events' must be a list")
    elif has_e:
        for i, e in enumerate(doc["events"]):
            if not isinstance(e, dict) or not all(k in e for k in ("at", "kind", "text")):
                fails.append(f"events[{i}] needs at, kind and text")
    cur = doc.get("current")
    if has_c and not isinstance(cur, dict):
        fails.append("'current' must be an object")
        cur = None
    if cur:
        merged, pushed = cur.get("merged") is True, cur.get("pushed") is True
        if merged and cur.get("pushed") is False and not str(cur.get("note", "")).strip():
            fails.append("current.merged is true while current.pushed is false: add a current.note explaining why")
        if not isinstance(cur.get("open_decisions", []), list):
            fails.append("current.open_decisions must be a list")
        reg = cur.get("regression") if isinstance(cur.get("regression"), dict) else {}
        results = [v.get("result") for v in reg.values() if isinstance(v, dict)]
        all_pass = bool(results) and all(str(r).lower() in PASS for r in results)
        for name, v in reg.items():
            if isinstance(v, dict) and cur.get("commit") and v.get("commit") \
                    and v["commit"] != cur["commit"]:
                fails.append(f"regression.{name}.commit {v['commit']} differs from current.commit "
                             f"{cur['commit']} (stale result)")
        if merged or all_pass:
            for scope, d in (("current", cur), ("top level", doc)):
                for field in ("status", "remote"):
                    val = d.get(field)
                    if isinstance(val, str):
                        m = STALE.search(val)
                        if m:
                            why = "merged" if merged else "regression passed"
                            fails.append(f"stale text in {scope} {field}: {m.group(0)!r} but current says {why}")
    return {"ok": not fails, "failures": fails, "info": infos, "legacy": False}


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Check a checkpoint JSON for contradictory current-state claims.")
    ap.add_argument("file")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        doc = json.loads(Path(a.file).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"cannot read {a.file}: {e}", file=sys.stderr)
        return 2
    rep = check(doc)
    if rep["legacy"] and a.strict:
        rep["ok"] = False
        rep["failures"].append("legacy format not allowed with --strict")
    if a.json:
        print(json.dumps(rep, indent=2))
    else:
        for i in rep["info"]:
            print(f"INFO  {i}")
        for f in rep["failures"]:
            print(f"FAIL  {f}")
        print("PASS  checkpoint consistent" if rep["ok"] else "FAIL  checkpoint contradicts itself")
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
