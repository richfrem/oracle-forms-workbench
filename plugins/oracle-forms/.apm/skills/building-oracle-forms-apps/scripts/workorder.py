#!/usr/bin/env python3
"""
workorder.py (CLI)
=====================================

Purpose:
    Deterministic checks for bounded, resumable agent work (JusticeFlow Waves 5-6 lessons: 24-42 minute
    subagent tasks, quota stops that lost context, no single place for owner decisions, wall-clock time that
    included quota pauses). It validates small work orders, detects two work orders owning the same file,
    computes active time from a run ledger (quota pauses excluded), validates a decision register, and prints
    the next steps from a checkpoint so any model can continue. It does not run agents.

Layer: Tooling / Skill Script (building-oracle-forms-apps)

Usage Examples:
    python3 workorder.py validate docs/work-orders/WO-7A.json
    python3 workorder.py conflicts docs/work-orders/
    python3 workorder.py active-time docs/RUN_LEDGER.jsonl
    python3 workorder.py decisions docs/decision-register.json
    python3 workorder.py resume checkpoints/wave-6.json

Work order JSON (required keys): id, title, budget_minutes, owns (files this order may write), reads (the
    focused inputs, a short list), depends_on, acceptance (each item checkable), verify (argv list the
    orchestrator runs), progress_file, model_tier (cheap|standard|strong).
    Budget: <= 10 passes, 11-15 warns, > 15 fails unless "split_plan" names smaller orders.
    A work order must not list a build/deploy/regression command: those stay with the orchestrator.

Ledger lines: JSON objects with "kind" and a timestamp whose first characters are ISO local time
    (YYYY-MM-DDTHH:MM[:SS]). Kinds: active_start|resume open an active span; quota_pause|wave_close|
    last_observed_write close it. Anything else is ignored. A span with no close is reported OPEN.

Output / exit codes:
    0 = OK, 1 = findings, 2 = bad input.
"""
import json
import re
import sys
from datetime import datetime
from pathlib import Path

OPEN_KINDS = {"active_start", "resume"}
CLOSE_KINDS = {"quota_pause", "wave_close", "last_observed_write"}
REQUIRED = ["id", "title", "budget_minutes", "owns", "reads", "depends_on", "acceptance", "verify",
            "progress_file", "model_tier"]
FORBIDDEN_VERIFY = re.compile(r"\b(frmcmp|frmcmp_batch|install\.sh|deploy_component|00_uninstall)\b")
ISO = re.compile(r"^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?)")


def load(p):
    try:
        return json.loads(Path(p).read_text())
    except (OSError, ValueError) as e:
        print(f"ERROR cannot read {p}: {e}")
        sys.exit(2)


def check_wo(wo: dict) -> list:
    out = []
    for k in REQUIRED:
        if k not in wo:
            out.append(f"missing key {k}")
    if out:
        return out
    b = wo["budget_minutes"]
    if not isinstance(b, (int, float)) or b <= 0:
        out.append("budget_minutes must be a positive number")
    elif b > 15 and not wo.get("split_plan"):
        out.append(f"budget {b} min > 15 with no split_plan (split into orders of about 10 minutes)")
    elif b > 10:
        print(f"WARN  {wo['id']}: budget {b} min > 10")
    if not wo["owns"]:
        out.append("owns is empty (name the files this order may write)")
    if len(wo["reads"]) > 12:
        out.append("reads has more than 12 entries: give focused inputs, not the repository")
    if not wo["acceptance"]:
        out.append("acceptance is empty")
    if wo["model_tier"] not in ("cheap", "standard", "strong"):
        out.append("model_tier must be cheap|standard|strong")
    if not isinstance(wo["verify"], list) or not all(isinstance(x, str) for x in wo["verify"]):
        out.append("verify must be an argv list of strings (no shell string)")
    elif FORBIDDEN_VERIFY.search(" ".join(wo["verify"])):
        out.append("verify runs compile/deploy/install: those belong to the orchestrator")
    for o in wo["owns"]:
        if o.startswith("/") or ".." in Path(o).parts or any(c in o for c in "*?"):
            out.append(f"owns entry '{o}' must be a relative, wildcard-free path inside the project")
    return out


def cmd_validate(paths):
    bad = 0
    for p in paths:
        for f in check_wo(load(p)):
            print(f"FAIL  {Path(p).name}: {f}")
            bad += 1
    print("WORK ORDERS OK" if not bad else f"WORK ORDERS: {bad} finding(s)")
    return 1 if bad else 0


def cmd_conflicts(folder):
    wos = [load(p) for p in sorted(Path(folder).glob("*.json"))]
    wos = [w for w in wos if isinstance(w, dict) and "owns" in w and "id" in w]
    deps = {w["id"]: set(w.get("depends_on", [])) for w in wos}

    def ordered(a, b):
        seen, stack = set(), [a]
        while stack:
            n = stack.pop()
            for d in deps.get(n, ()):
                if d == b:
                    return True
                if d not in seen:
                    seen.add(d)
                    stack.append(d)
        return False

    bad = 0
    for i, a in enumerate(wos):
        for b in wos[i + 1:]:
            both = set(a["owns"]) & set(b["owns"])
            if both and not (ordered(a["id"], b["id"]) or ordered(b["id"], a["id"])):
                print(f"FAIL  {a['id']} and {b['id']} both own {sorted(both)} with no dependency order")
                bad += 1
    print("NO OWNERSHIP CONFLICTS" if not bad else f"OWNERSHIP: {bad} conflict(s)")
    return 1 if bad else 0


def parse_ts(s):
    m = ISO.match(str(s))
    if not m:
        return None
    t = m.group(1)
    return datetime.fromisoformat(t if len(t) > 16 else t + ":00")


def active_minutes(events):
    spans, start, total, openspan = [], None, 0.0, False
    for e in events:
        k, t = e.get("kind"), parse_ts(e.get("timestamp", ""))
        if t is None:
            continue
        if k in OPEN_KINDS:
            start = t
        elif k in CLOSE_KINDS and start is not None:
            m = (t - start).total_seconds() / 60
            if m >= 0:
                spans.append((start.isoformat(), t.isoformat(), round(m, 1)))
                total += m
            start = None
    openspan = start is not None
    return round(total, 1), spans, openspan


def cmd_active(path):
    events = []
    for n, line in enumerate(Path(path).read_text().splitlines(), 1):
        if line.strip():
            try:
                events.append(json.loads(line))
            except ValueError:
                print(f"ERROR line {n} is not JSON")
                return 2
    total, spans, openspan = active_minutes(events)
    for s in spans:
        print(f"span {s[0]} -> {s[1]}  {s[2]} min")
    print(f"ACTIVE MINUTES {total} (quota pauses excluded)" + ("; LAST SPAN STILL OPEN (add a close event)" if openspan else ""))
    return 0


def cmd_decisions(path):
    reg = load(path)
    items = reg.get("decisions") if isinstance(reg, dict) else None
    if not isinstance(items, list):
        print("ERROR register needs a top-level 'decisions' list")
        return 2
    bad, ids = 0, set()
    for d in items:
        for k in ("id", "status", "statement", "recorded"):
            if k not in d:
                print(f"FAIL  decision {d.get('id', '?')}: missing {k}")
                bad += 1
        if d.get("id") in ids:
            print(f"FAIL  duplicate decision id {d.get('id')}")
            bad += 1
        ids.add(d.get("id"))
        if d.get("status") not in ("APPROVED", "REJECTED", "PENDING", "SUPERSEDED"):
            print(f"FAIL  {d.get('id')}: status must be APPROVED|REJECTED|PENDING|SUPERSEDED")
            bad += 1
        if d.get("status") == "SUPERSEDED" and d.get("superseded_by") not in ids | {x.get("id") for x in items}:
            print(f"FAIL  {d.get('id')}: SUPERSEDED needs an existing superseded_by")
            bad += 1
    pend = [d["id"] for d in items if d.get("status") == "PENDING"]
    print(f"DECISIONS {len(items)}; PENDING: {', '.join(pend) if pend else 'none'}")
    return 1 if bad else 0


def cmd_resume(path):
    cp = load(path)
    print(f"checkpoint {cp.get('checkpoint_id')} status={cp.get('status')} wave={cp.get('wave')}")
    howto = (cp.get("resume") or {}).get("howto")
    if howto:
        print(f"continue file: {howto}")
    for key in ("next_actions", "pending_owner_decisions", "open_partial"):
        v = cp.get(key) or []
        print(f"{key} ({len(v)}):")
        for x in v:
            print("  -", x if isinstance(x, str) else json.dumps(x)[:160])
    return 0


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    c, rest = argv[0], argv[1:]
    if c == "validate":
        return cmd_validate(rest)
    if c == "conflicts":
        return cmd_conflicts(rest[0])
    if c == "active-time":
        return cmd_active(rest[0])
    if c == "decisions":
        return cmd_decisions(rest[0])
    if c == "resume":
        return cmd_resume(rest[0])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
