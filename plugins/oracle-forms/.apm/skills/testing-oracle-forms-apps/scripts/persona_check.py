#!/usr/bin/env python3
"""
persona_check.py (CLI)
=====================================

Purpose:
    Validates a business-persona and scenario definition file so simulated staff stay honest: persona
    accounts are separate from verification and administration accounts, every scenario belongs to an
    allowed persona, every expectation comes from an independent source (rules, acceptance criteria, an
    owner interview) and never from the implementation under test, and at least one early vertical-slice
    scenario spans database, API and (where practical) the form. It checks the definition, not the app.

Layer: Tooling / Skill Script (testing-oracle-forms-apps)

Usage Examples:
    python3 persona_check.py docs/personas.json
    python3 persona_check.py docs/personas.json --require-ui-slice

File shape:
    {"reserved_accounts": {"verify": ["APP_VERIFY"], "admin": ["APP_ADMIN"], "build": ["APP_BUILD"]},
     "personas": [{"id": "P1", "role": "Intake clerk", "db_account": "APP_T_CLERK1",
                   "allowed_scenarios": ["SC-01"], "forbidden_actions": ["approve"]}],
     "scenarios": [{"id": "SC-01", "persona": "P1", "slice": true, "layers": ["db", "api", "fsal"],
                    "steps": ["..."], "expected_source": "rules|acceptance|owner",
                    "expected": [{"assert": "...", "refs": ["APP-001"]}]}]}

Output / exit codes:
    0 = definition OK, 1 = findings, 2 = bad input.
"""
import json
import sys
from pathlib import Path

BAD_SOURCES = {"implementation", "code", "current-behaviour", "current_behavior", "observed"}
LAYERS = {"db", "api", "fsal"}


def check(d, require_ui):
    out = []
    reserved = {a.upper() for v in (d.get("reserved_accounts") or {}).values() for a in v}
    if not reserved:
        out.append("reserved_accounts is empty: name the verify/admin/build accounts persona accounts must not use")
    pids, accounts = {}, set()
    for p in d.get("personas", []):
        pid = p.get("id")
        if not pid or not p.get("role") or not p.get("db_account"):
            out.append(f"persona {pid}: id, role and db_account are required")
            continue
        acct = p["db_account"].upper()
        if acct in reserved:
            out.append(f"persona {pid}: account {acct} is a reserved verification/admin/build account")
        if acct in accounts:
            out.append(f"persona {pid}: account {acct} shared with another persona")
        accounts.add(acct)
        pids[pid] = p
    slices = []
    for s in d.get("scenarios", []):
        sid = s.get("id")
        p = pids.get(s.get("persona"))
        if p is None:
            out.append(f"scenario {sid}: unknown persona {s.get('persona')}")
        elif sid not in p.get("allowed_scenarios", []):
            out.append(f"scenario {sid}: not in persona {p['id']} allowed_scenarios")
        if not s.get("steps"):
            out.append(f"scenario {sid}: no steps")
        src = str(s.get("expected_source", "")).lower()
        if not src or src in BAD_SOURCES:
            out.append(f"scenario {sid}: expected_source must name an independent source (rules, acceptance, owner), got '{src}'")
        ex = s.get("expected") or []
        if not ex:
            out.append(f"scenario {sid}: no expected outcomes")
        for e in ex:
            if not e.get("assert") or not e.get("refs"):
                out.append(f"scenario {sid}: each expectation needs 'assert' and 'refs' (rule or criterion ids)")
        if not set(s.get("layers", [])) <= LAYERS or not s.get("layers"):
            out.append(f"scenario {sid}: layers must be a non-empty subset of {sorted(LAYERS)}")
        if s.get("slice"):
            slices.append(s)
    if not slices:
        out.append("no scenario marked slice:true (an early vertical slice is required)")
    elif not any({"db", "api"} <= set(s.get("layers", [])) for s in slices):
        out.append("no vertical slice spans db and api")
    elif require_ui and not any("fsal" in s.get("layers", []) for s in slices):
        out.append("--require-ui-slice: no slice includes fsal")
    return out


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    try:
        d = json.loads(Path(argv[0]).read_text())
    except (OSError, ValueError) as e:
        print(f"ERROR {e}")
        return 2
    f = check(d, "--require-ui-slice" in argv)
    for x in f:
        print("FAIL  " + x)
    print("PERSONA DEFINITION OK" if not f else f"PERSONA DEFINITION: {len(f)} finding(s)")
    return 1 if f else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
