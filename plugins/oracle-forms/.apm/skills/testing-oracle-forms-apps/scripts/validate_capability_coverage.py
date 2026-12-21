#!/usr/bin/env python3
"""Validate a capability coverage manifest and derive capability statuses.

A capability is something a role can do or see; it claims `surfaces`
(data, api, form, component, report, integration). Tests link to capabilities
many-to-many with a `layer` (L0-L6) and an evidence `strength`
(smoke, asserts, independent). Status is DERIVED, never typed:
NOT_STARTED, PARTIAL, IMPLEMENTED, VERIFIED, BLOCKED, OWNER_ACCEPTED.

Usage:
  validate_capability_coverage.py MANIFEST.json [--json] [--changed PATH ...]
Exit 0 = no errors, 1 = errors (unresolved refs, unsupported claims, ...).
--changed lists capabilities whose artifacts match the paths and the tests
linked to them (change-aware selection); it does not weaken validation.
Stdlib only. Link `mode` (api, ui, persona_api, persona_ui, owner): API-driven persona evidence never proves a screen surface (V13).
Requirement approval is reported separately from implementation
status: `REQUIREMENT_APPROVED` (legacy value `OWNER_ACCEPTED` is accepted).
"""
import argparse, json, sys

NEED = {  # minimum layer rank that can prove a surface
    "data": 1, "api": 1, "component": 2, "form": 3, "report": 3, "integration": 4}
STRONG = {"asserts", "independent"}
ORDER = ["NOT_STARTED", "PARTIAL", "IMPLEMENTED", "VERIFIED", "OWNER_ACCEPTED"]
LEGACY_APPROVAL = {"OWNER_ACCEPTED": "REQUIREMENT_APPROVED"}


def rank(layer):
    return int(str(layer).lstrip("L") or 0)


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def validate(m):
    errs, warns = [], []
    caps = {c["id"]: c for c in m.get("capabilities", [])}
    tests = {t["id"]: t for t in m.get("tests", [])}
    for kind, items in (("capability", m.get("capabilities", [])), ("test", m.get("tests", []))):
        seen = set()
        for it in items:
            if it["id"] in seen:
                errs.append(f"V02 duplicate {kind} id {it['id']}")
            seen.add(it["id"])
    links = m.get("links", [])
    for l in links:
        if l.get("capability") not in caps:
            errs.append(f"V01 link references unknown capability {l.get('capability')}")
        if l.get("test") not in tests:
            errs.append(f"V01 link references unknown test {l.get('test')} (phantom test)")
    linked_t = {l.get("test") for l in links}
    linked_c = {l.get("capability") for l in links}
    for t in tests:
        if t not in linked_t:
            warns.append(f"V03 orphan test {t}")
    commit = m.get("commit")
    ev = {}
    for e in m.get("evidence", []):
        ev.setdefault(e["test"], []).append(e)
        if e["test"] not in tests:
            errs.append(f"V01 evidence references unknown test {e['test']}")
    open_def = {}
    for d in m.get("defects", []):
        if d.get("status") == "open":
            for c in d.get("capabilities", []):
                open_def.setdefault(c, []).append(d["id"])
    out = {}
    for cid, c in caps.items():
        gaps, covered = [], set()
        for s in c.get("surfaces", []):
            ok = False
            for l in links:
                if l.get("capability") != cid or l.get("test") not in tests:
                    continue
                if l.get("surface", s) != s:
                    continue
                if rank(l.get("layer", "L0")) < NEED[s]:
                    continue
                if l.get("mode") == "persona_api" and s in ("form", "component", "report"):
                    w = f"V13 {cid}: API-driven persona evidence ({l['test']}) cannot prove screen surface {s}"
                    if w not in warns:
                        warns.append(w)
                    continue
                if l.get("strength") not in STRONG:
                    errs_or = f"V05 {cid}: surface {s} supported only by smoke evidence via {l['test']}"
                    if errs_or not in warns:
                        warns.append(errs_or)
                    continue
                passing = [e for e in ev.get(l["test"], []) if e.get("result") == "pass"]
                fresh = [e for e in passing if not commit or e.get("commit") == commit]
                if passing and not fresh:
                    warns.append(f"V06 {cid}: evidence for {l['test']} is stale (commit differs)")
                    continue
                if fresh:
                    ok = True
                    break
            if ok:
                covered.add(s)
            else:
                gaps.append(s)
        has_any = bool(c.get("artifacts")) or cid in linked_c
        if c.get("blockers"):
            status = "BLOCKED"
        elif not has_any:
            status = "NOT_STARTED"
        elif not gaps:
            status = "VERIFIED"
        elif covered:
            status = "PARTIAL"
        else:
            status = "IMPLEMENTED" if c.get("artifacts") else "PARTIAL"
        if status == "VERIFIED" and cid in open_def:
            errs.append(f"V10 {cid}: VERIFIED with open defects {open_def[cid]}")
            status = "IMPLEMENTED"
        oa = c.get("owner_acceptance")
        if oa:
            if status != "VERIFIED" or not all(oa.get(k) for k in ("by", "at", "seen")):
                errs.append(f"V07 {cid}: owner acceptance without VERIFIED status or by/at/seen")
            else:
                status = "OWNER_ACCEPTED"
        decl = c.get("declared_status")
        if decl in ORDER and status in ORDER and ORDER.index(decl) > ORDER.index(status):
            errs.append(f"V07 {cid}: declared {decl} but evidence supports {status}; missing surfaces {gaps}")
        appr = c.get("requirement_approval", "UNKNOWN")
        out[cid] = {"status": status, "requirement_approval": LEGACY_APPROVAL.get(appr, appr),
                    "missing_surfaces": gaps, "defects": open_def.get(cid, [])}
        if gaps and status != "BLOCKED":
            warns.append(f"V04 {cid}: no asserting evidence at the needed layer for surfaces {gaps}")
    for cid in caps:
        if cid not in linked_c:
            warns.append(f"V03 orphan capability {cid} has no test link")
    return errs, warns, out


def select(m, changed):
    caps = [c["id"] for c in m.get("capabilities", [])
            if any(a and (p.startswith(a.rstrip("*")) or a.rstrip("*").startswith(p))
                   for a in c.get("artifacts", []) for p in changed)]
    ts = sorted({l["test"] for l in m.get("links", []) if l.get("capability") in caps})
    return caps, ts


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("manifest")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--changed", nargs="*")
    a = ap.parse_args(argv)
    m = load(a.manifest)
    errs, warns, out = validate(m)
    res = {"errors": errs, "warnings": warns, "capabilities": out}
    if a.changed is not None:
        caps, ts = select(m, a.changed)
        res["selection"] = {"capabilities": caps, "tests": ts,
                            "note": "shared helpers or components not in artifacts need a full run"}
    if a.json:
        print(json.dumps(res, indent=1))
    else:
        print("| capability | status | requirement | missing surfaces |\n|---|---|---|---|")
        for k, v in out.items():
            print(f"| {k} | {v['status']} | {v['requirement_approval']} | {', '.join(v['missing_surfaces']) or '-'} |")
        for w in warns:
            print("WARN", w)
        for e in errs:
            print("ERROR", e)
        if a.changed is not None:
            print("SELECT", json.dumps(res["selection"]))
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
