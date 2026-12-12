#!/usr/bin/env python3
"""
test_run_audit.py (unit tests)
=====================================

Purpose:
    Proves run_step.py and audit_run.py with a good run and with bad runs: missing log entry, edited evidence,
    broken chain, another app's log, stale evidence, deleted step, unsigned gate, missing form results,
    unlabelled unrun step, a secret in a report, bulk acceptance, a step out of order, a simulated run when a
    human is required, and a human run holding simulated records.

Layer: Tooling / Skill Test (building-oracle-forms-apps)

Usage Examples:
    python3 -m unittest discover -s plugins/oracle-forms/.apm/skills/building-oracle-forms-apps/tests -v
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
RULES = Path(__file__).resolve().parents[2] / "testing-oracle-forms-apps" / "scripts" / "manage_rules.py"
STEPS = ["preflight", "interview", "rules", "signoff", "database", "db_tests", "components", "forms",
         "form_tests", "acceptance", "architecture_review", "handover", "retrospective"]


def py(script, *args):
    p = subprocess.run([sys.executable, str(script), *map(str, args)], capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def rules(*args):
    return py(RULES, *args)


def step(run, name, evidence=True, extra=()):
    """Run one step through run_step.py; the command writes its evidence file."""
    code = "import pathlib;p=pathlib.Path('reports');p.mkdir(exist_ok=True);(p/'%s.txt').write_text('done %s')" % (name, name)
    args = ["run", "--run", run, "--step", name] + (["--evidence", f"reports/{name}.txt"] if evidence else []) + list(extra)
    return py(SCRIPTS / "run_step.py", *args, "--", sys.executable, "-c", code)


class AuditTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.app = self.root / "demo"
        (self.app / "rules").mkdir(parents=True)
        (self.app / "reports").mkdir()
        rl = []
        for n in (1, 2):
            rl.append({"id": f"T-BR-{n:03d}", "title": f"Rule {n}", "statement": f"S{n}", "stages": "A",
                       "database": {"enforced_in": ["PKG"], "error": f"ORA-2000{n}"}, "ui": "",
                       "acceptance": [{"id": f"T-BR-{n:03d}.AC1", "as": "a", "given": "g", "when": "w", "then": "t",
                                       "tests": [f"db_{n}", f"form_{n}"], "uat": {"check": True}}]})
        self.cat = self.app / "rules" / "rules.json"
        self.cat.write_text(json.dumps({"app": "t", "title": "T", "prefix": "T-BR-", "rules": rl}))
        self.results = self.write_results()
        self.run = self.app / "run"

    def tearDown(self):
        self._tmp.cleanup()

    def write_results(self, form=True):
        out = []
        db = self.app / "reports" / "db.json"
        db.write_text(json.dumps({"suite": "db", "results": [
            {"name": f"db_{n}", "rules": [f"T-BR-{n:03d}"], "passed": True} for n in (1, 2)]}))
        out.append(db)
        if form:
            for n in (1, 2):
                f = self.app / "reports" / f"form_{n}.json"
                f.write_text(json.dumps({"kind": "scenario", "name": f"form_{n}", "rules": [f"T-BR-{n:03d}"],
                                         "file": f"form_{n}.json", "status": "PASS"}))
                out.append(f)
        return out

    def init(self, run_type="human", results=None, run=None):
        args = ["init", "--app-dir", self.app, "--catalogue", self.cat, "--run-type", run_type]
        for r in (self.results if results is None else results):
            args += ["--results", r]
        if run:
            args += ["--run", run]
        code, out = py(SCRIPTS / "run_step.py", *args)
        self.assertEqual(code, 0, out)

    def sign(self, actor="human", bulk=False):
        rules("review", self.cat, "--all", "--decision", "approve", "--by", "r", "--actor", actor)
        rules("signoff", self.cat, "--by", "r", "--actor", actor)
        if bulk:
            rules("uat", self.cat, "--all", "--result", "pass", "--by", "r", "--actor", actor)
        else:
            for n in (1, 2):
                rules("uat", self.cat, "--ac", f"T-BR-{n:03d}.AC1", "--result", "pass", "--by", "r", "--actor", actor)
        res = [a for r in self.write_results() for a in ("--results", r)]
        rules("signoff", self.cat, "--stage", "uat", "--by", "r", "--actor", actor, *res)

    def run_all(self, upto=None, skip=()):
        for s in STEPS:
            if s in skip:
                continue
            self.assertEqual(step(self.run, s)[0], 0, s)
            if s == upto:
                break

    def audit(self, *extra):
        return py(SCRIPTS / "audit_run.py", "--run", self.run, *extra)

    def log_lines(self):
        return (self.run / "run-log.jsonl").read_text().splitlines()

    # --- good runs --------------------------------------------------------------------------------
    def test_good_human_run_passes_complete_and_require_human(self):
        self.sign("human"); self.init("human"); self.run_all()
        code, out = self.audit("--complete", "--require-human")
        self.assertEqual(code, 0, out)
        self.assertIn("run type: human", out)

    def test_good_simulated_run_passes_but_is_labelled_and_refused_when_human_required(self):
        self.sign("simulated"); self.init("simulated"); self.run_all()
        code, out = self.audit("--complete")
        self.assertEqual(code, 0, out)
        self.assertIn("SIMULATED", out)
        self.assertEqual(self.audit("--complete", "--require-human")[0], 1)

    def test_partial_run_passes_when_not_complete(self):
        self.sign(); self.init(); self.run_all(upto="database")
        self.assertEqual(self.audit()[0], 0)

    def test_unrun_step_labelled_not_verified_passes_unless_strict(self):
        self.sign(); self.init(); self.run_all(skip=("handover", "retrospective"))
        for s in ("handover", "retrospective"):
            self.assertEqual(py(SCRIPTS / "run_step.py", "not-verified", "--run", self.run, "--step", s,
                                "--reason", "not run in this test")[0], 0)
        code, out = self.audit("--complete")
        self.assertEqual(code, 0, out)
        self.assertIn("not verified: handover, retrospective", out)
        self.assertEqual(self.audit("--complete", "--strict")[0], 1)

    # --- bad runs ---------------------------------------------------------------------------------
    def assertFails(self, needle, *extra):
        code, out = self.audit(*extra)
        self.assertEqual(code, 1, out)
        self.assertIn(needle, out)

    def test_claimed_done_without_a_log_entry_fails(self):
        self.sign(); self.init(); self.run_all(upto="signoff")
        path = self.run / "checklist.json"
        data = json.loads(path.read_text())
        data["steps"][4]["status"] = "done"  # database, never run
        path.write_text(json.dumps(data))
        self.assertFails("log supports pending")

    def test_edited_evidence_fails(self):
        self.sign(); self.init(); self.run_all(upto="database")
        (self.app / "reports" / "database.txt").write_text("edited after the fact")
        self.assertFails("evidence changed or missing")

    def test_broken_chain_fails(self):
        self.sign(); self.init(); self.run_all(upto="database")
        lines = self.log_lines()
        e = json.loads(lines[1]); e["exit"] = 0; e["cmd"] = ["something", "else"]
        lines[1] = json.dumps(e, sort_keys=True)
        (self.run / "run-log.jsonl").write_text("\n".join(lines) + "\n")
        self.assertFails("chain broken")

    def test_another_apps_log_fails(self):
        self.sign(); self.init(); self.run_all(upto="database")
        other = self.root / "other"
        (other / "rules").mkdir(parents=True)
        (other / "reports").mkdir()
        (other / "rules" / "rules.json").write_text(self.cat.read_text())
        py(SCRIPTS / "run_step.py", "init", "--app-dir", other, "--catalogue", other / "rules" / "rules.json",
           "--run-type", "human")
        (other / "run" / "run-log.jsonl").write_text((self.run / "run-log.jsonl").read_text())
        code, out = py(SCRIPTS / "audit_run.py", "--run", other / "run")
        self.assertEqual(code, 1, out)
        self.assertIn("belongs to app", out)

    def test_rules_edited_after_a_step_makes_it_stale(self):
        self.sign(); self.init(); self.run_all(upto="database")
        data = json.loads(self.cat.read_text()); data["rules"][0]["statement"] = "changed"
        self.cat.write_text(json.dumps(data))
        self.assertFails("stale, the rules changed")

    def test_deleted_step_fails(self):
        self.sign(); self.init(); self.run_all(upto="database")
        path = self.run / "checklist.json"
        data = json.loads(path.read_text())
        data["steps"] = [s for s in data["steps"] if s["id"] != "db_tests"]
        path.write_text(json.dumps(data))
        self.assertFails("a step was deleted")

    def test_unsigned_rules_fail_the_build_gate(self):
        self.init(); self.run_all(upto="signoff")
        self.assertFails("build gate no longer passes")

    def test_missing_form_results_fail_the_uat_gate(self):
        self.sign(); self.init(results=self.write_results(form=False)); self.run_all()
        self.assertFails("uat gate no longer passes", "--complete")

    def test_pending_step_not_labelled_fails_when_complete(self):
        self.sign(); self.init(); self.run_all(skip=("retrospective",))
        self.assertFails("not run and not labelled not verified", "--complete")

    def test_secret_in_a_report_fails(self):
        self.sign(); self.init(); self.run_all(upto="database")
        (self.app / ".env").write_text("APP_DB_PASSWORD=Sup3rSecretValue\nHOST=x\n")
        (self.app / "reports" / "report.html").write_text("<p>login Sup3rSecretValue</p>")
        self.assertFails("generated secret appears in")

    def test_bulk_acceptance_fails_the_uat_gate(self):
        self.sign(bulk=True); self.init(); self.run_all()
        self.assertFails("uat gate no longer passes", "--complete")

    def test_bulk_acceptance_passes_only_with_allow_bulk(self):
        self.sign(bulk=True); self.init(); self.run_all()
        code, out = self.audit("--complete", "--allow-bulk")
        self.assertEqual(code, 0, out)
        self.assertIn("bulk acceptance allowed", out)

    def test_results_can_be_added_after_init_and_the_log_stays_intact(self):
        self.sign(); self.init(results=[])
        extra = Path(self.app) / "reports" / "late-results.json"
        extra.parent.mkdir(exist_ok=True); extra.write_text('{"suite": "x", "results": []}')
        code, out = py(SCRIPTS / "run_step.py", "add-results", "--run", self.run, "--results", extra)
        self.assertEqual(code, 0, out)
        self.assertIn("late-results.json", (Path(self.run) / "run.json").read_text())
        self.run_all(upto="forms")
        self.assertEqual(self.audit()[0], 0, self.audit()[1])

    def test_a_piped_command_cannot_hide_a_failure(self):
        self.sign(); self.init()
        code, out = py(SCRIPTS / "run_step.py", "run", "--run", self.run, "--step", "preflight", "--",
                       "bash", "-c", "false | cat")
        self.assertNotEqual(code, 0, out)
        self.assertIn("FAILED", out)

    def test_step_recorded_without_its_required_step_fails(self):
        self.sign(); self.init()
        self.assertEqual(step(self.run, "forms")[0], 0)
        self.assertFails("recorded before, or without, its required step")

    def test_human_run_holding_simulated_records_fails(self):
        self.sign("simulated"); self.init("human"); self.run_all(upto="signoff")
        self.assertFails("labelled human but the catalogue holds simulated")

    def test_missing_declared_evidence_is_recorded_as_a_failure(self):
        self.sign(); self.init()
        code, out = py(SCRIPTS / "run_step.py", "run", "--run", self.run, "--step", "preflight", "--evidence",
                       "reports/never.txt", "--", sys.executable, "-c", "print(1)")
        self.assertEqual(code, 3, out)
        self.assertEqual(self.audit("--complete")[0], 1)


if __name__ == "__main__":
    unittest.main()
