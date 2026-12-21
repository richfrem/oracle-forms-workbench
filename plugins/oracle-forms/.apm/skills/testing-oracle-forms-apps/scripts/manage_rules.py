#!/usr/bin/env python3
"""
manage_rules.py (CLI)
=====================================

Purpose:
    Keeps an app's business rules in one catalogue (JSON) and lines them up with its tests and its code:
    add and list rules, check for gaps (a rule no test covers, a test naming an unknown rule, a rule ID in
    the SQL that the catalogue lacks, a catalogue rule the SQL never mentions), and write an HTML rules
    report (one card per rule: statement, how the database enforces it, how the screen supports it, the
    tests that prove it and their last result). Fills assets/templates/rules-report.html.

Layer: Tooling / Skill Script (testing-oracle-forms-apps)

Usage Examples:
    python3 manage_rules.py list examples/csc/rules/csc-rules.json
    python3 manage_rules.py add examples/csc/rules/csc-rules.json --title "..." --statement "..." --error ORA-20125
    python3 manage_rules.py check examples/csc/rules/csc-rules.json --results "$OFW_WORK_DIR/test-results/csc-db.json"
    python3 manage_rules.py report examples/csc/rules/csc-rules.json --results <db.json> --results <output.xml> \\
        --out "$OFW_WORK_DIR/test-report/csc-rules.html"

CLI Arguments:
    list CATALOGUE                 : One line per rule.
    add CATALOGUE                  : --title, --statement (required); --id (default: next free), --stages,
                                     --enforced-in (repeatable), --error, --ui, --source.
    check CATALOGUE                : --results PATH (repeatable), --sql DIR (repeatable; default: the
                                     catalogue's "sql" folders, relative to the repository root).
    report CATALOGUE               : as check, plus --out FILE (outside the repository) and --title.
    signoff CATALOGUE              : --by NAME (required), --note. Records the owner's sign-off of the rules as
                                     they are now (who, when, a fingerprint of the rules). Run by the owner
                                     after reviewing the report, never by an agent on the owner's behalf.
                                     Before building or changing an app or a form, the rules must be signed off;
                                     any later change to the rules shows as "changed since sign-off".
                                     --stage uat (with --results): the owner's user acceptance sign-off,
                                     after the automated tests pass and the owner has used the app
                                     themselves. Refused while any given test fails or any rule is untested.
    check CATALOGUE --require-uat  : also fail when there is no current UAT sign-off (a release gate).
    review CATALOGUE               : --id RULE (or --all with approve: the whole set), --decision approve|change|question|remove, --note, --by.
                                     Records the owner's answer for one rule in the catalogue (the agent asks
                                     one rule at a time and records each answer as it comes).
    uat CATALOGUE                  : --ac CRITERION (or --all with pass; open issues are kept), --result pass|issue|accepted|skip, --note, --by.
                                     Records the owner's UAT result for one acceptance criterion.
    gate CATALOGUE --stage build|uat : The deterministic gate the app-building process uses (exit 0 = may proceed).
                                     build: the rules are signed off and the fingerprint is current; test results
                                     are not looked at (they do not exist before the build). uat: also needs
                                     --results with database tests and form tests, all passing, every rule tested,
                                     every UAT criterion passed or accepted one at a time (a criterion recorded
                                     with uat --all is refused unless --allow-bulk), and a current UAT sign-off.
                                     --require-human: refuse a run whose records were made by a simulated
                                     requestor. Always prints the run type.
    --actor human|simulated        : on signoff, review and uat. The requestor signs off. A person's records are
                                     "human" (the default; records made before this option count as human). An
                                     agent running its own rehearsal or eval is not a person: use "simulated";
                                     the records are labelled, gate reports "simulated", and it is never an
                                     acceptance by a person.
    checklist CATALOGUE            : --out FILE (Markdown). The UAT checklist, generated from the acceptance
                                     criteria with "uat": {"check": true}: the same criteria the owner
                                     approved with the rules.

    One JSON holds it all, symmetrically: each rule has "acceptance" criteria (as, given, when, then, tests)
    and a "review" (the owner's decision); each criterion has a "uat" result; the catalogue has the rules
    "signoff" and the "uat_signoff". Rules sign-off needs every rule approved; UAT sign-off needs every
    criterion checked in UAT passed or accepted. Answers do not change the fingerprint; rule edits do.

    Results it reads: a JSON file with "results": [{"name", "rules", "passed"}] (an app's database tests,
    e.g. examples/csc/tests/db_tests.py --json); a scenario result from run_scenario.py --json-out (its
    "rules" list); a Robot Framework output.xml (tags that start with the catalogue prefix).

Output / exit codes:
    list/add/signoff: 0. check: the gaps and the sign-off state; 0 = none that matter (untested rules,
    unknown IDs, or rules changed since sign-off make it 1; never signed off is a warning).
    report: writes the HTML and prints the totals; 0 = written. 2 = bad input.
"""

import argparse
import hashlib
import html
import json
import re
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from string import Template
from typing import Dict, List, Optional

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE.parent / "assets" / "templates" / "rules-report.html"
E = html.escape


def repo_root(start: Path) -> Path:
    for folder in [start, *start.parents]:
        if (folder / ".git").exists():
            return folder
    return Path.cwd()


def load_catalogue(path: Path) -> Dict:
    cat = json.loads(path.read_text())
    if "rules" not in cat or "prefix" not in cat:
        raise SystemExit(f"FAIL  {path}: needs 'prefix' and 'rules'")
    return cat


def fingerprint(cat: Dict) -> str:
    """Stable hash of the rules (not of the sign-off itself)."""
    rules = []
    for r in cat["rules"]:
        r = {k: v for k, v in r.items() if k != "review"}
        r["acceptance"] = [{k: ({"check": v.get("check")} if k == "uat" else v) for k, v in a.items()}
                           for a in r.get("acceptance", [])]
        rules.append(r)
    return hashlib.sha256(json.dumps(rules, sort_keys=True).encode()).hexdigest()[:16]


def criteria(cat: Dict) -> List[Dict]:
    """Every acceptance criterion, with its rule id."""
    return [dict(a, rule=r["id"]) for r in cat["rules"] for a in r.get("acceptance", [])]


def now() -> str:
    return time.strftime("%Y-%m-%d %H:%M")


def signoff_state(cat: Dict) -> (str, str):
    """('signed' | 'changed' | 'none', human text)."""
    so = cat.get("signoff")
    if not so:
        return "none", "Not signed off: the owner reviews this report and signs off before building or changing the app."
    if so.get("fingerprint") != fingerprint(cat):
        return "changed", (f"Changed since sign-off by {so.get('by')} on {so.get('at')}: review the changes and "
                           "sign off again before building.")
    return "signed", f"Signed off by {so.get('by')} on {so.get('at')}" + (f": {so['note']}" if so.get("note") else "")


def uat_state(cat: Dict) -> (str, str):
    """('signed' | 'stale' | 'none', human text) for the owner's user acceptance (UAT) sign-off."""
    u = cat.get("uat_signoff")
    if not u:
        return "none", ("No UAT sign-off: after the automated tests pass, the owner uses the app and signs off "
                        "(manage_rules.py signoff --stage uat).")
    if u.get("fingerprint") != fingerprint(cat):
        return "stale", f"UAT by {u.get('by')} on {u.get('at')} predates a change to the rules: test again."
    return "signed", (f"UAT signed off by {u.get('by')} on {u.get('at')} ({u.get('tests_passed')} tests passed)"
                      + (f": {u['note']}" if u.get("note") else ""))


def run_type(cat: Dict) -> str:
    """'simulated' if any sign-off, review or UAT record was made by a simulated requestor, else 'human'."""
    recs = [cat.get("signoff"), cat.get("uat_signoff")]
    for r in cat["rules"]:
        recs.append(r.get("review"))
        recs.extend(c.get("uat") for c in r.get("acceptance", []))
    return "simulated" if any(x and x.get("actor") == "simulated" for x in recs) else "human"


def load_results(paths: List[str], prefix: str) -> List[Dict]:
    """Tests as {suite, name, rules, status}."""
    tests: List[Dict] = []
    for p in map(Path, paths):
        files = sorted(p.glob("*.json")) + sorted(p.glob("*.xml")) if p.is_dir() else [p]
        for f in files:
            if f.suffix == ".xml":
                root = ET.parse(f).getroot()
                for t in root.iter("test"):
                    tags = [tg.text or "" for tg in t.iter("tag")]
                    st = t.find("status")
                    tests.append({"suite": f"robot:{f.parent.name}", "name": t.get("name"),
                                  "rules": [x for x in tags if x.startswith(prefix)],
                                  "status": st.get("status") if st is not None else "NOT_RUN"})
                continue
            d = json.loads(f.read_text())
            if d.get("kind") == "scenario":
                tests.append({"suite": "scenario", "name": d["name"], "rules": d.get("rules", []),
                              "key": Path(d.get("file", f.name)).stem, "status": d.get("status", "NOT_RUN")})
            for r in d.get("results", []):
                tests.append({"suite": d.get("suite", f.stem), "name": r["name"], "rules": r.get("rules", []),
                              "status": "PASS" if r.get("passed") else "FAIL"})
    return tests


def sql_rule_ids(folders: List[Path], prefix: str) -> Dict[str, List[str]]:
    """Rule IDs named in the SQL (in messages or comments), and in which files. The SQL must name each rule
    where it enforces it, e.g. '-- CSC-BR-008' or '-- JF-SEC-001' next to the check."""
    found: Dict[str, List[str]] = {}
    pat = re.compile(re.escape(prefix) + r"(?:[A-Z]+-)?\d{3}")
    for folder in folders:
        for f in sorted(folder.rglob("*.sql")):
            for rid in set(pat.findall(f.read_text(errors="replace"))):
                found.setdefault(rid, []).append(f.name)
    return found


def gaps(cat: Dict, tests: List[Dict], sql: Dict[str, List[str]], sql_checked: bool) -> Dict[str, List[str]]:
    ids = [r["id"] for r in cat["rules"]]
    covered = {rid for t in tests for rid in t["rules"]}
    out = {
        "untested": [i for i in ids if i not in covered],
        "unknown_in_tests": sorted({f"{rid} ({t['name']})" for t in tests for rid in t["rules"] if rid not in ids}),
        "unknown_in_sql": sorted(i for i in sql if i not in ids),
        "not_in_sql": [i for i in ids if sql_checked and i not in sql],
    }
    return out


def cmd_list(cat: Dict, _a) -> int:
    for r in cat["rules"]:
        print(f"{r['id']}  {r['title']}  [{r.get('database', {}).get('error', '')}]")
    print(f"{len(cat['rules'])} rule(s)")
    return 0


def cmd_add(cat: Dict, a) -> int:
    ids = [r["id"] for r in cat["rules"]]
    rid = a.id
    if not rid:
        nums = [int(i[len(cat["prefix"]):]) for i in ids if i[len(cat["prefix"]):].isdigit()]
        rid = f"{cat['prefix']}{(max(nums) if nums else 0) + 1:03d}"
    if rid in ids:
        print(f"FAIL  {rid} already exists", file=sys.stderr)
        return 2
    cat["rules"].append({"id": rid, "title": a.title, "statement": a.statement, "stages": a.stages or "",
                         "database": {"enforced_in": a.enforced_in or [], "error": a.error or ""},
                         "ui": a.ui or "", "source": a.source or ""})
    Path(a.catalogue).write_text(json.dumps(cat, indent=2) + "\n")
    print(f"added {rid}: {a.title}")
    print("next: enforce it in the database (name the rule in the message), add a test tagged with it, run check")
    return 0


def cmd_add_ac(cat: Dict, a) -> int:
    rule = next((r for r in cat["rules"] if r["id"] == a.rule), None)
    if not rule:
        print(f"FAIL  no rule {a.rule}", file=sys.stderr)
        return 2
    acs = rule.setdefault("acceptance", [])
    nums = [int(x["id"].rsplit(".AC", 1)[1]) for x in acs if ".AC" in x["id"] and x["id"].rsplit(".AC", 1)[1].isdigit()]
    ac = {"id": f"{a.rule}.AC{(max(nums) if nums else 0) + 1}", "as": a.as_, "given": a.given, "when": a.when, "then": a.then,
          "tests": a.test or []}
    if not a.tests_only:
        ac["uat"] = {"check": True}
    acs.append(ac)
    Path(a.catalogue).write_text(json.dumps(cat, indent=2) + "\n")
    print(f"added {ac['id']}" + ("" if not a.tests_only else " (proven by tests only, not in the UAT checklist)"))
    return 0


def prepare(cat: Dict, a):
    root = repo_root(Path(a.catalogue).resolve().parent)
    folders = [Path(d) for d in a.sql] if a.sql else [root / d for d in cat.get("sql", [])]
    folders = [d for d in folders if d.is_dir()]
    tests = load_results(a.results or [], cat["prefix"])
    sql = sql_rule_ids(folders, cat["prefix"])
    return tests, sql, gaps(cat, tests, sql, bool(folders))


def cmd_signoff(cat: Dict, a) -> int:
    if a.stage == "uat":
        tests, _sql, g = prepare(cat, a)
        failed = [t["name"] for t in tests if t["status"] != "PASS"]
        open_ac = [c["id"] for c in criteria(cat) if c.get("uat", {}).get("check")
                   and c["uat"].get("result") not in ("pass", "accepted")]
        if open_ac:
            print(f"REFUSED  UAT sign-off needs every UAT criterion passed or accepted; open: {', '.join(open_ac)}")
            return 1
        if not tests or failed or g["untested"] or signoff_state(cat)[0] != "signed":
            print("REFUSED  UAT sign-off needs signed-off rules and passing results for every rule (--results); "
                  f"failing: {', '.join(failed) or 'none'}; untested: {', '.join(g['untested']) or 'none'}")
            return 1
        cat["uat_signoff"] = {"by": a.by, "at": time.strftime("%Y-%m-%d %H:%M"), "fingerprint": fingerprint(cat),
                              "tests_passed": len(tests), "note": a.note or "", "actor": a.actor}
        Path(a.catalogue).write_text(json.dumps(cat, indent=2) + "\n")
        print(f"UAT signed off by {a.by} ({len(tests)} tests passed)")
        return 0
    pending = [r["id"] for r in cat["rules"] if (r.get("review") or {}).get("decision") != "approve"]
    if pending:
        print(f"REFUSED  rules sign-off needs every rule approved (review); not yet: {', '.join(pending)}")
        return 1
    cat["signoff"] = {"by": a.by, "at": time.strftime("%Y-%m-%d %H:%M"), "fingerprint": fingerprint(cat),
                      "rule_count": len(cat["rules"]), "note": a.note or "", "actor": a.actor}
    Path(a.catalogue).write_text(json.dumps(cat, indent=2) + "\n")
    print(f"signed off {len(cat['rules'])} rules by {a.by} (fingerprint {cat['signoff']['fingerprint']})")
    return 0


def cmd_review(cat: Dict, a) -> int:
    if a.all:
        if a.decision != "approve":
            print("FAIL  --all only approves (the owner accepts the whole set after reading the report)", file=sys.stderr)
            return 2
        n = 0
        for r in cat["rules"]:
            if (r.get("review") or {}).get("decision") != "approve":
                r["review"] = {"decision": "approve", "note": a.note or "accepted as a set", "by": a.by or "", "at": now(),
                               "actor": a.actor, "bulk": True}
                n += 1
        Path(a.catalogue).write_text(json.dumps(cat, indent=2) + "\n")
        print(f"approved {n} remaining rules as a set ({len(cat['rules'])} approved)")
        return 0
    for r in cat["rules"]:
        if r["id"] == a.id:
            r["review"] = {"decision": a.decision, "note": a.note or "", "by": a.by or "", "at": now(), "actor": a.actor}
            Path(a.catalogue).write_text(json.dumps(cat, indent=2) + "\n")
            done = sum(1 for x in cat["rules"] if (x.get("review") or {}).get("decision"))
            print(f"{a.id}: {a.decision} ({done} of {len(cat['rules'])} rules answered)")
            return 0
    print(f"FAIL  no rule {a.id}", file=sys.stderr)
    return 2


def cmd_uat(cat: Dict, a) -> int:
    if a.all:
        if a.result != "pass":
            print("FAIL  --all only records pass (the owner accepts the whole set after UAT)", file=sys.stderr)
            return 2
        n = 0
        for c in (c for r in cat["rules"] for c in r.get("acceptance", [])):
            u = c.get("uat", {})
            if u.get("check") and u.get("result") not in ("pass", "accepted", "issue"):
                c["uat"] = dict(u, result="pass", note=a.note or "accepted as a set", by=a.by or "", at=now(),
                                actor=a.actor, bulk=True)
                n += 1
        Path(a.catalogue).write_text(json.dumps(cat, indent=2) + "\n")
        print(f"recorded pass for {n} remaining UAT criteria (open issues are kept)")
        return 0
    for r in cat["rules"]:
        for c in r.get("acceptance", []):
            if c["id"] == a.ac:
                c["uat"] = dict(c.get("uat", {}), result=a.result, note=a.note or "", by=a.by or "", at=now(),
                                actor=a.actor, bulk=False)
                Path(a.catalogue).write_text(json.dumps(cat, indent=2) + "\n")
                todo = [x for x in criteria(cat) if x.get("uat", {}).get("check")]
                done = sum(1 for x in todo if x["uat"].get("result"))
                print(f"{a.ac}: {a.result} ({done} of {len(todo)} UAT criteria answered)")
                return 0
    print(f"FAIL  no acceptance criterion {a.ac}", file=sys.stderr)
    return 2


def cmd_checklist(cat: Dict, a) -> int:
    rows = [c for c in criteria(cat) if c.get("uat", {}).get("check")]
    lines = [f"# {cat.get('title', 'App')}: UAT checklist", "",
             "Generated by `manage_rules.py checklist` from the acceptance criteria in the rules catalogue: the same",
             "criteria approved with the rules. Do not edit by hand; change the catalogue and regenerate.", "",
             "| Criterion | As | Given | When | Then | Result |", "|---|---|---|---|---|---|"]
    for c in rows:
        u = c["uat"]
        lines.append(f"| {c['id']} | {c['as']} | {c['given']} | {c['when']} | {c['then']} | "
                     f"{u.get('result') or ''}{(': ' + u['note']) if u.get('note') else ''} |")
    tests_only = [c["id"] for c in criteria(cat) if not c.get("uat", {}).get("check")]
    lines += ["", f"Proven by automated tests only (not checked by hand): {', '.join(tests_only) or 'none'}.", ""]
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines))
    print(f"wrote {out}: {len(rows)} criteria to check, {len(tests_only)} proven by tests only")
    return 0


def cmd_check(cat: Dict, a) -> int:
    tests, sql, g = prepare(cat, a)
    state, text = signoff_state(cat)
    print(f"{len(cat['rules'])} rules, {len(tests)} tests read, {len(sql)} rule IDs found in SQL")
    print(f"{ {'signed': 'PASS', 'changed': 'FAIL', 'none': 'WARN'}[state] }  sign-off: {text}")
    labels = {"untested": "FAIL  rules no test covers", "unknown_in_tests": "FAIL  tests naming an unknown rule",
              "unknown_in_sql": "WARN  rule IDs in SQL missing from the catalogue",
              "not_in_sql": "INFO  rules the SQL never names (enforced by grants or constraints?)"}
    for key, label in labels.items():
        level = label.split("  ", 1)[0] if g[key] else "PASS"
        print(f"{level}  {label.split('  ', 1)[1]}: " + (", ".join(g[key]) or "none"))
    names = {t["name"] for t in tests} | {t.get("key") for t in tests}
    no_ac = [r["id"] for r in cat["rules"] if not r.get("acceptance")]
    bad = [f"{c['id']}:{n}" for c in criteria(cat) for n in c.get("tests", []) if tests and n not in names]
    answered = sum(1 for r in cat["rules"] if (r.get("review") or {}).get("decision") == "approve")
    print(f"{'WARN' if no_ac else 'PASS'}  rules without acceptance criteria: {', '.join(no_ac) or 'none'}")
    if bad:
        print(f"WARN  criteria naming a test not in the results: {', '.join(bad)}")
    print(f"INFO  rules approved in review: {answered} of {len(cat['rules'])}")
    u_state, u_text = uat_state(cat)
    print(f"{ {'signed': 'PASS', 'stale': 'WARN', 'none': 'INFO'}[u_state] }  UAT: {u_text}")
    if a.require_uat and u_state != "signed":
        print("FAIL  --require-uat: no current UAT sign-off")
        return 1
    if not tests:
        print("WARN  no results given (--results): every rule counts as untested")
    return 1 if g["untested"] or g["unknown_in_tests"] or state == "changed" else 0


def cmd_gate(cat: Dict, a) -> int:
    """Pass/fail gate for the app-building process. build: signed and current only. uat: the full acceptance."""
    problems: List[str] = []
    state, text = signoff_state(cat)
    print(f"{len(cat['rules'])} rules, stage {a.stage}")
    print(f"{'PASS' if state == 'signed' else 'FAIL'}  rules sign-off: {text}")
    print(f"INFO  current rules fingerprint: {fingerprint(cat)}")
    if state != "signed":
        problems.append("rules are not signed off or changed since sign-off")
    if a.stage == "uat":
        tests, _sql, g = prepare(cat, a)
        form = [t for t in tests if t["suite"] == "scenario" or t["suite"].startswith("robot:")]
        database = [t for t in tests if t not in form]
        failed = [t["name"] for t in tests if t["status"] != "PASS"]
        for label, found in (("database tests", database), ("form tests", form)):
            if not found:
                problems.append(f"no {label} in --results")
        if failed:
            problems.append(f"failing tests: {', '.join(failed)}")
        if g["untested"]:
            problems.append(f"rules no test covers: {', '.join(g['untested'])}")
        if g["unknown_in_tests"]:
            problems.append(f"tests naming an unknown rule: {', '.join(g['unknown_in_tests'])}")
        uat = [c for c in criteria(cat) if c.get("uat", {}).get("check")]
        open_ac = [c["id"] for c in uat if c["uat"].get("result") not in ("pass", "accepted")]
        if open_ac:
            problems.append(f"UAT criteria not passed or accepted: {', '.join(open_ac)}")
        bulk = [c["id"] for c in uat if c["uat"].get("bulk")]
        if bulk and not a.allow_bulk:
            problems.append(f"UAT criteria accepted in bulk (uat --all), not one at a time: {', '.join(bulk)}")
        u_state, u_text = uat_state(cat)
        if u_state != "signed":
            problems.append(f"no current UAT sign-off ({u_state})")
        print(f"{len(database)} database tests, {len(form)} form tests, {len(uat)} UAT criteria to check")
    rtype = run_type(cat)
    if a.require_human and rtype != "human":
        problems.append("the run was made by a simulated requestor (--require-human)")
    for p in problems:
        print(f"FAIL  {p}")
    note = "" if rtype == "human" else " (SIMULATED: a rehearsal, not an acceptance by a person)"
    print(f"{'GATE FAIL' if problems else 'GATE PASS'}  run type: {rtype}{note}")
    return 1 if problems else 0


def cmd_report(cat: Dict, a) -> int:
    tests, sql, g = prepare(cat, a)
    by_rule: Dict[str, List[Dict]] = {}
    for t in tests:
        for rid in t["rules"]:
            by_rule.setdefault(rid, []).append(t)
    proven = failing = 0
    cards = []
    for r in cat["rules"]:
        ts = by_rule.get(r["id"], [])
        if not ts:
            state = "UNTESTED"
        elif all(t["status"] == "PASS" for t in ts):
            state, proven = "PASS", proven + 1
        else:
            state, failing = "FAIL", failing + 1
        db = r.get("database", {})
        rows = "".join(f"<li><span class='tag {E(t['status'])}'>{E(t['status'])}</span> {E(t['suite'])}: "
                       f"<code>{E(t['name'])}</code></li>" for t in ts) or "<li class='gap'>No test proves this rule yet.</li>"
        where = ", ".join(sql.get(r["id"], [])) or "not named in the SQL"
        by_name = {t["name"]: t for t in tests}
        by_name.update({t["key"]: t for t in tests if t.get("key")})
        acs = []
        for c in r.get("acceptance", []):
            res = [by_name[n] for n in c.get("tests", []) if n in by_name]
            ok = "PASS" if res and all(t["status"] == "PASS" for t in res) else ("FAIL" if res else "UNTESTED")
            u = c.get("uat", {})
            uat = (f"UAT: {E(u.get('result') or 'not yet')}" + (f" ({E(u['note'])})" if u.get("note") else "")
                   if u.get("check") else "tests only")
            acs.append(f"<li><span class='tag {ok}'>{ok}</span> <b>{E(c['id'].split('.')[-1])}</b> As {E(c['as'])}, "
                       f"given {E(c['given'])}, when {E(c['when'])}, then {E(c['then'])}. "
                       f"<span class='muted'>{uat}</span></li>")
        rv = r.get("review") or {}
        review = (f"Owner review: <b>{E(rv['decision'])}</b>" + (f": {E(rv['note'])}" if rv.get("note") else "")
                  if rv.get("decision") else "Owner review: not yet")
        text = " ".join([r["id"], r["title"], r["statement"], r.get("ui", ""),
                         " ".join(c["as"] + " " + c["given"] + " " + c["when"] + " " + c["then"]
                                  for c in r.get("acceptance", [])), " ".join(db.get("enforced_in", [])),
                         db.get("error", "")] + [t["name"] for t in ts]).lower()
        cards.append(f"""<section class="rule {state}" id="{E(r['id'])}" data-state="{state}"
 data-stages="{E(r.get('stages', '').lower())}" data-text="{E(text)}">
<h3><span class="tag {state}">{state}</span> {E(r['id'])} &middot; {E(r['title'])}</h3>
<p class="statement">{E(r['statement'])}</p>
<p class="muted">{review}</p>
<h4>Acceptance criteria</h4><ul class="ac">{''.join(acs) or "<li class='gap'>No acceptance criteria yet.</li>"}</ul>
<div class="grid">
<div><h4>Database</h4><ul>{''.join(f'<li>{E(x)}</li>' for x in db.get('enforced_in', []))}</ul>
<p class="muted">Error: <code>{E(db.get('error', ''))}</code> &middot; named in: {E(where)}</p></div>
<div><h4>Screen</h4><p>{E(r.get('ui', ''))}</p><p class="muted">Stages: {E(r.get('stages', ''))}</p></div>
<div><h4>Tests</h4><ul>{rows}</ul></div>
</div></section>""")
    total = len(cat["rules"])
    summary = "".join(f"<div class='card {c}'><b>{n}</b>{label}</div>" for n, label, c in [
        (total, "rules", ""), (proven, "proven by passing tests", "pass"), (failing, "with a failing test", "fail"),
        (len(g["untested"]), "without a test", "fail" if g["untested"] else "pass")])
    stages = sorted({s.strip() for r in cat["rules"] for s in r.get("stages", "").split(",") if s.strip()})
    stage_options = "".join(f'<option value="{E(s.lower())}">{E(s)}</option>' for s in stages)
    so_state, so_text = signoff_state(cat)
    notes = "".join(f"<li>{E(k.replace('_', ' '))}: {E(', '.join(v))}</li>" for k, v in g.items() if v)
    page = Template(TEMPLATE.read_text()).substitute(
        title=E(a.title or cat.get("title", "Business rules")), generated=time.strftime("%Y-%m-%d %H:%M"),
        cards=summary, rules="\n".join(cards), gaps=notes or "<li>None.</li>", test_count=len(tests),
        stage_options=stage_options, signoff_state=so_state, signoff_text=E(so_text), total=total,
        uat_state=uat_state(cat)[0], uat_text=E(uat_state(cat)[1]))
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page)
    print(f"wrote {out}: {total} rules, {proven} proven, {failing} failing, {len(g['untested'])} untested; "
          f"sign-off: {so_state}")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Business rules catalogue: add, list, check against tests, report.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("list", "add", "add-ac", "check", "report", "signoff", "review", "uat", "checklist", "gate"):
        p = sub.add_parser(name)
        p.add_argument("catalogue")
        if name == "add":
            p.add_argument("--id"); p.add_argument("--title", required=True); p.add_argument("--statement", required=True)
            p.add_argument("--stages"); p.add_argument("--enforced-in", action="append"); p.add_argument("--error")
            p.add_argument("--ui"); p.add_argument("--source")
        if name == "add-ac":
            p.add_argument("--rule", required=True); p.add_argument("--as", dest="as_", required=True)
            p.add_argument("--given", required=True); p.add_argument("--when", required=True); p.add_argument("--then", required=True)
            p.add_argument("--test", action="append", help="name of a test that proves it (repeat for several)")
            p.add_argument("--tests-only", action="store_true", help="proven by tests; not a UAT checklist item")
        if name in ("check", "report", "signoff", "gate"):
            p.add_argument("--results", action="append"); p.add_argument("--sql", action="append")
        if name in ("signoff", "review", "uat"):
            p.add_argument("--actor", choices=["human", "simulated"], default="human")
        if name == "gate":
            p.add_argument("--stage", choices=["build", "uat"], required=True)
            p.add_argument("--require-human", action="store_true"); p.add_argument("--allow-bulk", action="store_true")
        if name == "check":
            p.add_argument("--require-uat", action="store_true")
        if name == "signoff":
            p.add_argument("--by", required=True); p.add_argument("--note")
            p.add_argument("--stage", choices=["rules", "uat"], default="rules")
        if name == "report":
            p.add_argument("--out", required=True); p.add_argument("--title")
        if name == "checklist":
            p.add_argument("--out", required=True)
        if name == "review":
            g = p.add_mutually_exclusive_group(required=True)
            g.add_argument("--id"); g.add_argument("--all", action="store_true")
            p.add_argument("--note"); p.add_argument("--by")
            p.add_argument("--decision", required=True, choices=["approve", "change", "question", "remove"])
        if name == "uat":
            g = p.add_mutually_exclusive_group(required=True)
            g.add_argument("--ac"); g.add_argument("--all", action="store_true")
            p.add_argument("--note"); p.add_argument("--by")
            p.add_argument("--result", required=True, choices=["pass", "issue", "accepted", "skip"])
    a = ap.parse_args(argv)
    path = Path(a.catalogue)
    if not path.is_file():
        print(f"FAIL  {path} not found", file=sys.stderr)
        return 2
    cat = load_catalogue(path)
    return {"list": cmd_list, "add": cmd_add, "add-ac": cmd_add_ac, "check": cmd_check, "report": cmd_report,
            "signoff": cmd_signoff, "review": cmd_review, "uat": cmd_uat, "checklist": cmd_checklist,
            "gate": cmd_gate}[a.cmd](cat, a)


if __name__ == "__main__":
    sys.exit(main())
