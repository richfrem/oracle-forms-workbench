#!/usr/bin/env python3
"""Compare observed process-bar states with an independently written stage decision table.

The table (assets/process-stage-decision-table.template.json) lists business rules: facts -> expected stage
states. Each rule needs a `source` (a rule id, wireframe section or owner message); a rule without one is an error,
because expected states must not come from the implementation. For every case in `cases`, every rule whose `when`
facts all match must be satisfied by `observed`. Invariants checked on every observed bar: at most one `current`
stage; no `done` after a `todo` unless that stage is `skipped`.

Usage: check_stage_decision_table.py TABLE.json   (exit 0 pass, 1 findings, 2 usage). Stdlib only.
"""
import json
import sys


def check(table):
    errs = []
    stages = table.get("stages", [])
    for r in table.get("rules", []):
        if not r.get("source"):
            errs.append(f"rule {r.get('id')}: no source (expected states must come from business rules)")
        bad = [s for s in r.get("expect", {}) if s not in stages]
        if bad:
            errs.append(f"rule {r.get('id')}: unknown stages {bad}")
    for c in table.get("cases", []):
        obs = c.get("observed", {})
        for r in table.get("rules", []):
            when = r.get("when", {})
            if all(c.get("facts", {}).get(k) == v for k, v in when.items()):
                for s, want in r.get("expect", {}).items():
                    if obs.get(s) != want:
                        errs.append(f"case '{c.get('name')}': rule {r.get('id')} expects {s}={want}, observed {obs.get(s)}")
        seq = [obs.get(s) for s in stages]
        if seq.count("current") > 1:
            errs.append(f"case '{c.get('name')}': more than one current stage {seq}")
        seen_todo = False
        for s, st in zip(stages, seq):
            if st == "todo":
                seen_todo = True
            elif st == "done" and seen_todo:
                errs.append(f"case '{c.get('name')}': {s} is done after a todo stage")
    return errs


def main(argv):
    if len(argv) != 1:
        print(__doc__)
        return 2
    errs = check(json.load(open(argv[0], encoding="utf-8")))
    for e in errs:
        print("FAIL", e)
    print("PASS" if not errs else f"{len(errs)} finding(s)")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
