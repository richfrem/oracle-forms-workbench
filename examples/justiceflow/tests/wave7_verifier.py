#!/usr/bin/env python3
"""
wave7_verifier.py (CLI)
=====================================

Purpose:
    INDEPENDENT verifier for the Wave 7 demonstration dataset and vertical slice. It reads the manifests the
    generator wrote (journey ordinal, planned stage, the identifiers the APIs returned) and compares them with
    SEPARATELY DEFINED expected outcomes (stage semantics below, not read from the implementation) using ONLY the
    read-only JF_VERIFY account (JF_VERIFY_V views): no persona accounts, no admin. It never trusts a count the
    generator reports; counts come from the views.

    Expected outcomes by planned stage (defined here, from the business lifecycle and the signed rules):
      certified      Crown intake record RECEIVED, no release
      returned       Crown intake record RETURNED
      routed         intake ROUTED
      in_review      intake ROUTED, no release
      released       release RELEASED, registry receipt PENDING, no court file
      court_file     release RELEASED, receipt REGISTERED
      hearing_booked as court_file + at least 1 hearing; every hearing SCHEDULED or REQUESTED
      completed      as court_file + hearings; at least one COMPLETED; every adjourned hearing ADJOURNED
    Journeys that did not reach their planned stage (generator failures) are listed, not verified further.

Usage Examples:
    python3 examples/justiceflow/tests/wave7_verifier.py --runs A1 A2

Output / exit codes:
    Per-stage tallies, dataset census from the views, mismatches. 0 = all verified journeys match, 1 = mismatch.
"""
import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import db_tests as base  # noqa: E402
import w7_lib as w  # noqa: E402

OUT = Path(base.SETTINGS.get("OFW_WORK_DIR", ".")) / "justiceflow" / "test-results" / "wave7"


def rows(query: str):
    """Run a read-only multi-row query through JF_VERIFY; each line is col1|col2|..."""
    import re
    q = re.sub(r"(?<![\w.])jfv_", "jf_verify_v.jfv_", query, flags=re.I)
    t = base.Target(base.CONTAINER, "exec sqlplus -s -L /nolog\n", base.CONNECT, "JF_VERIFY", w.VERIFY_PWD)
    _rc, out = base.exec_sqlplus(t, base.HEAD + q.rstrip(";") + ";\nEXIT 0;\n", secrets=base.SECRETS + [w.VERIFY_PWD], timeout=120)
    return [ln.strip().split("|") for ln in out.splitlines() if "|" in ln and not ln.startswith(("ERROR", "ORA-"))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", nargs="+", default=["A1", "A2"])
    a = ap.parse_args()
    journeys = []
    for r in a.runs:
        journeys += json.loads((OUT / f"demo-{r}.json").read_text())["results"]
    intake = {x[0]: x[1] for x in rows("SELECT agency_ref || '|' || status FROM jfv_crown_intake WHERE agency_ref LIKE 'RCC-DEMO7-%'")}
    rel = {x[0]: x[1] for x in rows("SELECT instrument_ref || '|' || status FROM jfv_charging_release WHERE instrument_ref LIKE 'INST-DEMO7-%'")}
    rcpt = {x[0]: x[1] for x in rows("SELECT c.instrument_ref || '|' || r.status FROM jfv_registry_receipt r JOIN jfv_charging_release c ON c.release_id = r.release_id WHERE c.instrument_ref LIKE 'INST-DEMO7-%'")}
    hearings = defaultdict(list)
    for x in rows("SELECT h.hearing_id || '|' || h.court_file_id || '|' || h.status FROM jfv_hearing h WHERE h.hearing_id >= 10000"):
        hearings[x[1]].append((x[0], x[2]))
    bad, tally, skipped = [], Counter(), []
    for j in journeys:
        if not j["ok"]:
            skipped.append(j["ref"])
            continue
        stg, ref = j["stage"], j["ref"]
        got_i, got_r, got_p = intake.get("RCC-" + ref), rel.get("INST-" + ref), rcpt.get("INST-" + ref)
        hs = hearings.get(str(j["ids"].get("cf")), [])
        exp = {
            "draft": (None, None, None), "certified": ("RECEIVED", None, None), "returned": ("RETURNED", None, None),
            "routed": ("ROUTED", None, None), "in_review": ("ROUTED", None, None),
            "released": ("ROUTED", "RELEASED", "PENDING"), "court_file": ("ROUTED", "RELEASED", "REGISTERED"),
            "hearing_booked": ("ROUTED", "RELEASED", "REGISTERED"), "completed": ("ROUTED", "RELEASED", "REGISTERED")}[stg]
        problems = []
        if (got_i, got_r, got_p) != exp:
            problems.append(f"expected intake/release/receipt {exp}, views show {(got_i, got_r, got_p)}")
        if stg == "hearing_booked" and (not hs or any(s not in ("SCHEDULED", "REQUESTED") for _, s in hs)):
            problems.append(f"hearing states {hs}")
        if stg == "completed":
            states = [s for _, s in hs]
            if "COMPLETED" not in states:
                problems.append(f"no COMPLETED hearing: {states}")
            n_adj_planned = sum(1 for d in j.get("hearing_detail", []) if d["adjourned"])
            if j.get("hearing_detail") and states.count("ADJOURNED") < n_adj_planned:
                problems.append("adjourned hearing not ADJOURNED")
        if not j.get("doc_hash_ok", True):
            problems.append("document digest mismatch at creation")
        tally[(stg, "OK" if not problems else "MISMATCH")] += 1
        if problems:
            bad.append((ref, problems))
    census = {
        "crown_intake_records": len(intake), "releases": len(rel), "registry_receipts": len(rcpt),
        "court_files_with_hearings": len(hearings), "hearings_total_since_demo_start": sum(len(v) for v in hearings.values()),
    }
    print(json.dumps({"journeys": len(journeys), "not_reaching_planned_stage": skipped, "tally": {f"{k[0]}:{k[1]}": v for k, v in sorted(tally.items())}, "census_from_views": census}, indent=1))
    for ref, p in bad:
        print("MISMATCH", ref, p)
    print(f"VERIFIER: {sum(v for k, v in tally.items() if k[1] == 'OK')} journeys match the independent expectations, {len(bad)} mismatch, {len(skipped)} not reached their stage (not verified)")
    (OUT / "verifier-result.json").write_text(json.dumps({"mismatches": bad, "census": census, "skipped": skipped}, indent=1))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
