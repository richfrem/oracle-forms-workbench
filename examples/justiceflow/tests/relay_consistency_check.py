#!/usr/bin/env python3
"""
relay_consistency_check.py (CLI, read-only)
===========================================

Purpose:
    Cross-context CONSISTENCY check for one business case (not a generative relay simulation). Given the
    correlation id of a case that wave7_slice.py already carried police -> Crown -> court, it reads the case's
    process bar through each context's own named account (get_process_bar_by_corr) and compares the result with
    expectations taken from the SLICE PLAN (what each stage did), not from the code under test. It also checks
    that no context shows another context's stage vocabulary and that an unrelated account is denied.

Usage Examples:
    python3 examples/justiceflow/tests/relay_consistency_check.py JF-632BC7017931

Output / exit codes:
    One line per check. 0 = all pass, 1 = a check failed, 2 = usage.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import persona_cli as p  # noqa: E402

# Expectations derived from the slice plan (docs: wave7_slice.py stages), independent of sql/22:
# police submitted and the report was acknowledged; Crown assessed, approved and released; court registered a
# file from the release, a hearing was requested, booked and a supplied outcome recorded.
EXPECT = {
    "police": {"ctx": "POLICE", "last_state": "success", "must_not_show": ["Release", "Prosecution", "Hearings", "Referral"]},
    "crown": {"ctx": "CROWN", "state_at": {"Intake": "done", "Assessment": "done", "Release": "done"},
              "must_not_show": ["Hearings", "Scheduling", "Acknowledged"]},
    "court": {"ctx": "COURT", "state_at": {"Referral": "done", "Registration": "done", "Scheduling": "done"},
              "must_not_show": ["Assessment", "Acknowledged", "Supervisory"]},
}


def bar(persona, ctx, corr):
    lines, errs, out = p.sql(persona, f"""DECLARE s VARCHAR2(400); t VARCHAR2(400); x VARCHAR2(400); BEGIN
jf_api.jf_process_api.get_process_bar_by_corr('{ctx}', '{corr}', s, t, x);
DBMS_OUTPUT.PUT_LINE('OUT:stages=' || s); DBMS_OUTPUT.PUT_LINE('OUT:states=' || t); DBMS_OUTPUT.PUT_LINE('OUT:detail=' || x); END;""")
    d = {k: v for k, v in (ln.split("=", 1) for ln in lines if "=" in ln)}
    return d, errs, out


def main():
    if len(sys.argv) != 2 or not re.fullmatch(r"JF-[0-9A-F]{6,16}", sys.argv[1]):
        print(__doc__)
        return 2
    corr, ok = sys.argv[1], True
    for persona, e in EXPECT.items():
        d, errs, out = bar(persona, e["ctx"], corr)
        if errs or "stages" not in d:
            print(f"FAIL {persona}: no bar for {corr} {errs}")
            ok = False
            continue
        stages, states = d["stages"].split("|"), d["states"].split("|")
        m = dict(zip(stages, states))
        bad = []
        if "last_state" in e and states[-1] != e["last_state"]:
            bad.append(f"last stage {stages[-1]}={states[-1]} expected {e['last_state']}")
        for s, want in e.get("state_at", {}).items():
            if m.get(s) != want:
                bad.append(f"{s}={m.get(s)} expected {want}")
        leak = [w for w in e["must_not_show"] if w in d["stages"] or w in d.get("detail", "")]
        if leak:
            bad.append(f"foreign vocabulary {leak}")
        print(("PASS " if not bad else "FAIL ") + f"{persona}: {dict(m)} {bad or ''}")
        ok = ok and not bad
    # uniform denial for the wrong context account: police asking for the court view of the same case
    d, errs, out = bar("police", "COURT", corr)
    denied = "ORA-20100" in out and "stages" not in d
    print(("PASS " if denied else "FAIL ") + "police cannot read the court view of the same case (uniform denial)")
    return 0 if ok and denied else 1


if __name__ == "__main__":
    sys.exit(main())
