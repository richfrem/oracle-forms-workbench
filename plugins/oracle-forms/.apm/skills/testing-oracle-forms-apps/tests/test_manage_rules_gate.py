#!/usr/bin/env python3
"""
test_manage_rules_gate.py (unit tests)
=====================================

Purpose:
    Proves the `gate` command, the requestor type (human or simulated) and the bulk-acceptance marker of
    manage_rules.py with throwaway catalogues. Good and bad cases: the gate must open only when it should.

Layer: Tooling / Skill Test (testing-oracle-forms-apps)

Usage Examples:
    python3 -m unittest discover -s plugins/oracle-forms/.apm/skills/testing-oracle-forms-apps/tests -v
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "manage_rules.py"


def run(*args):
    p = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def make_catalogue(folder: Path) -> Path:
    rules = []
    for n in (1, 2):
        rules.append({"id": f"T-BR-{n:03d}", "title": f"Rule {n}", "statement": f"Statement {n}", "stages": "A",
                      "database": {"enforced_in": ["PKG"], "error": f"ORA-2000{n}"}, "ui": "",
                      "acceptance": [{"id": f"T-BR-{n:03d}.AC1", "as": "a", "given": "g", "when": "w", "then": "t",
                                      "tests": [f"db_{n}", f"form_{n}"], "uat": {"check": True}}]})
    path = folder / "rules.json"
    path.write_text(json.dumps({"app": "t", "title": "T", "prefix": "T-BR-", "rules": rules}, indent=2))
    return path


def make_results(folder: Path, db=True, form=True, fail=None) -> list:
    out = []
    if db:
        f = folder / "db.json"
        f.write_text(json.dumps({"suite": "db", "results": [
            {"name": f"db_{n}", "rules": [f"T-BR-{n:03d}"], "passed": fail != f"db_{n}"} for n in (1, 2)]}))
        out += ["--results", f]
    if form:
        for n in (1, 2):
            f = folder / f"form_{n}.json"
            f.write_text(json.dumps({"kind": "scenario", "name": f"form_{n}", "rules": [f"T-BR-{n:03d}"],
                                     "file": f"form_{n}.json", "status": "FAIL" if fail == f"form_{n}" else "PASS"}))
            out += ["--results", f]
    return out


class GateTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.cat = make_catalogue(self.dir)

    def tearDown(self):
        self._tmp.cleanup()

    def approve_and_sign(self, actor="human"):
        self.assertEqual(run("review", self.cat, "--all", "--decision", "approve", "--by", "r", "--actor", actor)[0], 0)
        self.assertEqual(run("signoff", self.cat, "--by", "r", "--actor", actor)[0], 0)

    def accept_one_by_one(self, actor="human"):
        for n in (1, 2):
            self.assertEqual(run("uat", self.cat, "--ac", f"T-BR-{n:03d}.AC1", "--result", "pass", "--by", "r",
                                 "--actor", actor)[0], 0)

    def full_uat(self, actor="human"):
        self.approve_and_sign(actor)
        self.accept_one_by_one(actor)
        self.assertEqual(run("signoff", self.cat, "--stage", "uat", "--by", "r", "--actor", actor,
                             *make_results(self.dir))[0], 0)

    # --- build gate -------------------------------------------------------------------------------
    def test_build_gate_fails_when_unsigned(self):
        code, out = run("gate", self.cat, "--stage", "build")
        self.assertEqual(code, 1, out)
        self.assertIn("GATE FAIL", out)

    def test_build_gate_passes_when_signed_without_any_test_results(self):
        self.approve_and_sign()
        code, out = run("gate", self.cat, "--stage", "build")
        self.assertEqual(code, 0, out)
        self.assertIn("run type: human", out)

    def test_build_gate_fails_when_rules_change_after_signoff(self):
        self.approve_and_sign()
        data = json.loads(self.cat.read_text())
        data["rules"][0]["statement"] = "edited after sign-off"
        self.cat.write_text(json.dumps(data))
        code, out = run("gate", self.cat, "--stage", "build")
        self.assertEqual(code, 1, out)
        self.assertIn("changed since sign-off", out)

    def test_check_still_fails_before_tests_exist(self):
        """The reason `gate` exists: `check` cannot be the build gate."""
        self.approve_and_sign()
        self.assertEqual(run("check", self.cat)[0], 1)

    # --- uat gate ---------------------------------------------------------------------------------
    def test_uat_gate_passes_for_a_full_one_by_one_acceptance(self):
        self.full_uat()
        code, out = run("gate", self.cat, "--stage", "uat", *make_results(self.dir))
        self.assertEqual(code, 0, out)

    def test_uat_gate_fails_without_form_results(self):
        self.full_uat()
        code, out = run("gate", self.cat, "--stage", "uat", *make_results(self.dir, form=False))
        self.assertEqual(code, 1, out)
        self.assertIn("no form tests", out)

    def test_uat_gate_fails_without_database_results(self):
        self.full_uat()
        code, out = run("gate", self.cat, "--stage", "uat", *make_results(self.dir, db=False))
        self.assertEqual(code, 1, out)
        self.assertIn("no database tests", out)

    def test_uat_gate_fails_with_a_failing_test(self):
        self.full_uat()
        code, out = run("gate", self.cat, "--stage", "uat", *make_results(self.dir, fail="form_2"))
        self.assertEqual(code, 1, out)
        self.assertIn("failing tests", out)

    def test_uat_gate_fails_without_a_uat_signoff(self):
        self.approve_and_sign()
        self.accept_one_by_one()
        code, out = run("gate", self.cat, "--stage", "uat", *make_results(self.dir))
        self.assertEqual(code, 1, out)
        self.assertIn("no current UAT sign-off", out)

    def test_uat_gate_fails_with_an_unanswered_criterion(self):
        self.approve_and_sign()
        run("uat", self.cat, "--ac", "T-BR-001.AC1", "--result", "pass", "--by", "r")
        code, out = run("gate", self.cat, "--stage", "uat", *make_results(self.dir))
        self.assertEqual(code, 1, out)
        self.assertIn("T-BR-002.AC1", out)

    def test_bulk_acceptance_is_refused_unless_allowed(self):
        self.approve_and_sign()
        self.assertEqual(run("uat", self.cat, "--all", "--result", "pass", "--by", "r")[0], 0)
        run("signoff", self.cat, "--stage", "uat", "--by", "r", *make_results(self.dir))
        code, out = run("gate", self.cat, "--stage", "uat", *make_results(self.dir))
        self.assertEqual(code, 1, out)
        self.assertIn("in bulk", out)
        code, out = run("gate", self.cat, "--stage", "uat", "--allow-bulk", *make_results(self.dir))
        self.assertEqual(code, 0, out)

    # --- requestor type ---------------------------------------------------------------------------
    def test_simulated_run_passes_but_is_labelled_and_refused_when_human_required(self):
        self.full_uat(actor="simulated")
        code, out = run("gate", self.cat, "--stage", "uat", *make_results(self.dir))
        self.assertEqual(code, 0, out)
        self.assertIn("run type: simulated", out)
        self.assertIn("not an acceptance by a person", out)
        code, out = run("gate", self.cat, "--stage", "uat", "--require-human", *make_results(self.dir))
        self.assertEqual(code, 1, out)
        self.assertIn("simulated requestor", out)

    def test_one_simulated_record_makes_the_whole_run_simulated(self):
        self.approve_and_sign()
        run("uat", self.cat, "--ac", "T-BR-001.AC1", "--result", "pass", "--by", "r", "--actor", "simulated")
        self.assertIn("run type: simulated", run("gate", self.cat, "--stage", "build")[1])

    def test_records_without_an_actor_count_as_human(self):
        self.approve_and_sign()
        data = json.loads(self.cat.read_text())
        for key in ("signoff",):
            data[key].pop("actor", None)
        self.cat.write_text(json.dumps(data))
        self.assertIn("run type: human", run("gate", self.cat, "--stage", "build")[1])


class AddCriterion(unittest.TestCase):
    def test_add_ac_numbers_criteria_and_lists_them_for_uat(self):
        cat = make_catalogue(Path(tempfile.mkdtemp()))
        args = ["--rule", "T-BR-001", "--as", "a clerk", "--given", "g", "--when", "w", "--then", "t"]
        code, out = run("add-ac", cat, *args, "--test", "t_one")
        self.assertEqual(code, 0, out)
        code, out = run("add-ac", cat, *args, "--tests-only")
        self.assertEqual(code, 0, out)
        acs = [r for r in json.loads(cat.read_text())["rules"] if r["id"] == "T-BR-001"][0]["acceptance"]
        self.assertEqual([a["id"] for a in acs][-2:], ["T-BR-001.AC2", "T-BR-001.AC3"] if len(acs) > 2 else ["T-BR-001.AC1", "T-BR-001.AC2"])
        self.assertTrue(acs[-2]["uat"]["check"])
        self.assertNotIn("uat", acs[-1])

    def test_add_ac_refuses_an_unknown_rule(self):
        cat = make_catalogue(Path(tempfile.mkdtemp()))
        code, _ = run("add-ac", cat, "--rule", "NOPE", "--as", "a", "--given", "g", "--when", "w", "--then", "t")
        self.assertEqual(code, 2)


class CategorizedSqlRuleScan(unittest.TestCase):
    def test_check_finds_flat_and_categorized_sql_rule_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sql_dir = root / "sql"
            sql_dir.mkdir()
            (sql_dir / "01_rules.sql").write_text(
                "-- JF-SEC-001: no base table grants\n"
                "-- JF-XCTX-009: alternative measures\n"
                "-- JF-001: flat style\n"
            )
            cat = root / "rules.json"
            cat.write_text(json.dumps({
                "app": "jf",
                "title": "JF",
                "prefix": "JF-",
                "sql": [str(sql_dir)],
                "rules": [
                    {"id": "JF-SEC-001", "title": "Sec", "statement": "s", "database": {"enforced_in": [], "error": ""}},
                    {"id": "JF-XCTX-009", "title": "Ctx", "statement": "s", "database": {"enforced_in": [], "error": ""}},
                    {"id": "JF-001", "title": "Flat", "statement": "s", "database": {"enforced_in": [], "error": ""}},
                ],
            }, indent=2))
            res = root / "db.json"
            res.write_text(json.dumps({"suite": "db", "results": [
                {"name": "t1", "rules": ["JF-SEC-001", "JF-XCTX-009", "JF-001"], "passed": True},
            ]}))
            code, out = run("check", cat, "--results", res, "--sql", sql_dir)
            self.assertEqual(code, 0, out)
            self.assertNotIn("not mentioned in SQL", out)

    def test_check_finds_flat_csc_style_sql_rule_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sql_dir = root / "sql"
            sql_dir.mkdir()
            (sql_dir / "01_rules.sql").write_text("-- CSC-BR-001: office isolation\n")
            cat = root / "rules.json"
            cat.write_text(json.dumps({
                "app": "csc",
                "title": "CSC",
                "prefix": "CSC-BR-",
                "sql": [str(sql_dir)],
                "rules": [
                    {"id": "CSC-BR-001", "title": "Office", "statement": "s", "database": {"enforced_in": [], "error": ""}},
                ],
            }, indent=2))
            res = root / "db.json"
            res.write_text(json.dumps({"suite": "db", "results": [
                {"name": "t1", "rules": ["CSC-BR-001"], "passed": True},
            ]}))
            code, out = run("check", cat, "--results", res, "--sql", sql_dir)
            self.assertEqual(code, 0, out)
            self.assertNotIn("not mentioned in SQL", out)


if __name__ == "__main__":
    unittest.main()
