#!/usr/bin/env python3
"""
check_test_artifacts.py (CLI)
=====================================

Purpose:
    Validates the hybrid-testing artifacts (assets/templates/*.json) once they are filled in, and lints the
    Mermaid diagrams in references/diagrams. Checks required fields per schema, an independent expectation
    source, an API/UI label on execution records, the seven adjudication classes, that a regression record only
    claims "passed" after "failed before fix", and that no value looks like a secret. Does NOT judge test quality.

Layer: Tooling / Skill Script (testing-oracle-forms-apps)

Usage Examples:
    python3 check_test_artifacts.py artifact docs/tests/defect-001.json
    python3 check_test_artifacts.py artifact --template assets/templates/business-persona.json   # structure only
    python3 check_test_artifacts.py diagrams references/diagrams

Output / exit codes:
    0 = valid, 1 = findings, 2 = bad input. A filled artifact must not keep template placeholders.
"""
import json
import re
import sys
from pathlib import Path

CLASSES = {"confirmed defect", "suspected defect", "usability issue", "missing requirement",
           "existing intended behavior", "false positive", "unresolved uncertainty"}
REQ = {
    "business-persona/1": ["id", "role", "responsibilities", "db_account", "credential_source", "business_context", "permitted_actions", "business_objectives", "completion_conditions", "restrictions"],
    "synthetic-scenario/1": ["id", "title", "source_requirements", "actor_roles", "preconditions", "actions", "expected_outcome_refs"],
    "business-acceptance-contract/1": ["id", "title", "source_requirements", "actor_roles", "preconditions", "actions", "expected_state_changes", "expected_denials", "observable_evidence"],
    "expected-outcome/1": ["id", "scenario_id", "expected_source", "source_refs"],
    "simulation-execution-record/1": ["run_id", "scenario_id", "persona_id", "mode", "steps", "evidence"],
    "defect-report/1": ["id", "found_by", "summary", "reproduction_steps", "evidence", "expected_behaviour", "actual_behaviour", "source_rule"],
    "independent-verification-result/1": ["finding_id", "verified_by", "classification", "rationale"],
    "regression-conversion-record/1": ["defect_id", "expected_behaviour", "failing_test"],
    "coverage-evidence-manifest/1": ["app", "profile", "phases", "counts", "metrics"],
}
SECRET = re.compile(r"(password|passwd|secret|token)\s*[:=]\s*['\"]?[^\s'\"]{6,}", re.I)
BAD_SRC = {"implementation", "code", "current-behaviour", "current-behavior", "observed"}


def check_artifact(d, template=False):
    out = []
    sch = d.get("schema")
    if sch not in REQ:
        return [f"unknown or missing schema '{sch}'"]
    if not template:
        for k in REQ[sch]:
            v = d.get(k)
            if v in (None, "", [], {}):
                out.append(f"{k} is empty")
    text = json.dumps(d)
    if SECRET.search(text):
        out.append("a value looks like a credential")
    if template:
        return out
    if sch == "expected-outcome/1" and (d.get("expected_source", "").lower() in BAD_SRC or "|" in d.get("expected_source", "")):
        out.append("expected_source must be one independent source (rules, acceptance, owner, approved-characterization)")
    if sch == "simulation-execution-record/1" and d.get("mode") not in ("api-driven", "ui-driven"):
        out.append("mode must be api-driven or ui-driven")
    if sch == "independent-verification-result/1" and d.get("classification") not in CLASSES:
        out.append(f"classification must be one of {sorted(CLASSES)}")
    if sch == "defect-report/1" and d.get("found_by") and d.get("found_by") == d.get("verified_by"):
        out.append("finder and verifier must differ")
    if sch == "regression-conversion-record/1":
        if d.get("passed_after_fix") and not d.get("failed_before_fix"):
            out.append("passed_after_fix without failed_before_fix: the regression was never shown to fail")
        if d.get("passed_after_fix") and not d.get("baseline_passed"):
            out.append("baseline suites must pass before the loop is closed")
    return out


def check_diagram(path):
    t = Path(path).read_text()
    out = []
    first = next((l for l in t.splitlines() if l.strip() and not l.strip().startswith("%%")), "")
    if not re.match(r"\s*(flowchart|graph|sequenceDiagram|stateDiagram)", first):
        out.append("first statement is not a Mermaid diagram type")
    for a, b in (("[", "]"), ("(", ")"), ("{", "}")):
        if t.count(a) != t.count(b):
            out.append(f"unbalanced {a}{b}")
    if t.count('"') % 2:
        out.append("odd number of double quotes")
    for cls in re.findall(r":::(\w+)", t):
        if f"classDef {cls}" not in t:
            out.append(f"class {cls} used but not defined")
    return out


def main(a):
    if len(a) >= 2 and a[0] == "artifact":
        tpl = "--template" in a
        p = [x for x in a[1:] if x != "--template"][0]
        try:
            d = json.loads(Path(p).read_text())
        except (OSError, ValueError) as e:
            print(f"ERROR {e}")
            return 2
        f = check_artifact(d, tpl)
        for x in f:
            print("FAIL  " + x)
        print("ARTIFACT OK" if not f else f"ARTIFACT: {len(f)} finding(s)")
        return 1 if f else 0
    if len(a) == 2 and a[0] == "diagrams":
        files = sorted(Path(a[1]).glob("*.mmd"))
        if not files:
            print("ERROR no .mmd files")
            return 2
        bad = 0
        for f in files:
            for x in check_diagram(f):
                print(f"FAIL  {f.name}: {x}")
                bad += 1
        print(f"DIAGRAMS OK ({len(files)} files; syntax checked structurally, not rendered)" if not bad else f"DIAGRAMS: {bad} finding(s)")
        return 1 if bad else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
