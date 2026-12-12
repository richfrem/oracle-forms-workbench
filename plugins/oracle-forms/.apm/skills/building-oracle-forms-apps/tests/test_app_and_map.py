#!/usr/bin/env python3
"""
test_app_and_map.py (unit tests)
=====================================

Purpose:
    Proves validate_app.py (the app spec checks) and check_skill_map.py (the skill map checks), with the real
    CSC spec as the good case and mutated copies as the bad cases.

Layer: Tooling / Skill Test (building-oracle-forms-apps)

Usage Examples:
    python3 -m unittest discover -s plugins/oracle-forms/.apm/skills/building-oracle-forms-apps/tests -v
"""

import copy
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))
import validate_app as va  # noqa: E402

ROOT = next(p for p in SKILL.parents if (p / ".git").exists())
CSC = json.loads((ROOT / "examples" / "csc" / "app.json").read_text())


def check_map(*args):
    p = subprocess.run([sys.executable, str(SKILL / "scripts" / "check_skill_map.py"), *args], capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


class AppTests(unittest.TestCase):
    def problems(self, mutate):
        app = copy.deepcopy(CSC)
        mutate(app)
        return va.validate(app, "spec", ROOT)

    def test_csc_spec_is_valid(self):
        self.assertEqual(va.validate(CSC, "spec", ROOT), [])

    def test_bad_specs_are_caught(self):
        cases = {
            "missing acceptance": (lambda a: a.pop("acceptance_criteria"), "acceptance_criteria: missing"),
            "empty roles": (lambda a: a.update(roles=[]), "needs at least 1"),
            "bad code": (lambda a: a["identity"].update(code="Bad Code"), "identity.code"),
            "unknown actor": (lambda a: a["lifecycle"]["transitions"][1].update(actor="NOBODY"), "unknown actor role"),
            "unknown status": (lambda a: a["lifecycle"]["transitions"][1].update(to="LIMBO"), "unknown to status"),
            "unreached status": (lambda a: a["lifecycle"]["statuses"].append("ORPHAN"), "never reached"),
            "screen role": (lambda a: a["screens"][0].update(roles=["GHOST"]), "unknown role"),
            "catalogue missing": (lambda a: a["rules"].update(catalogue="nope/none.json"), "not found"),
            "sensitive real data": (lambda a: a["data"].update(sensitive=True, source="extract"), "must use synthetic"),
        }
        for name, (mutate, needle) in cases.items():
            with self.subTest(name):
                found = self.problems(mutate)
                self.assertTrue(any(needle in p for p in found), found)

    def test_spec_can_be_shown_before_the_catalogue_exists(self):
        app = copy.deepcopy(CSC)
        app["rules"]["catalogue"] = "nope/none.json"
        self.assertTrue(va.validate(app, "spec", ROOT))
        self.assertEqual(va.validate(app, "spec", ROOT, None, False), [])

    def test_step_inputs_need_a_name(self):
        app = copy.deepcopy(CSC)
        app["lifecycle"]["transitions"][1]["inputs"] = [{"type": "text"}]
        self.assertTrue(any("input needs a name" in p for p in va.validate(app, "spec", ROOT)))

    def test_interview_stage_needs_case_and_acceptance_criteria(self):
        self.assertTrue(va.validate({}, "interview", ROOT))
        self.assertEqual(va.validate({"interview": {"case": "new_app"}, "acceptance_criteria": ["x"]}, "interview", ROOT), [])


class MapTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.skills = Path(self._tmp.name) / "skills"
        shutil.copytree(SKILL.parent, self.skills, ignore=shutil.ignore_patterns("__pycache__", "tests", "evals", "assets"))
        self.map = self.skills / SKILL.name / "references" / "skill-map.md"

    def tearDown(self):
        self._tmp.cleanup()

    def run_check(self):
        return check_map("--skills-dir", self.skills, "--map", self.map, "--global-dir", self._tmp.name)

    def test_real_map_passes(self):
        self.assertEqual(check_map()[0], 0, check_map()[1])

    def test_renamed_skill_is_caught(self):
        (self.skills / "connecting-to-oracle-databases").rename(self.skills / "connecting-to-databases")
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertIn("not in", out)

    def test_unmapped_new_skill_is_caught(self):
        new = self.skills / "brand-new-skill"
        new.mkdir()
        (new / "SKILL.md").write_text("---\nname: brand-new-skill\n---\n")
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertIn("neither mapped nor listed", out)

    def test_copied_script_is_caught(self):
        src = self.skills / "testing-oracle-forms-apps" / "scripts" / "manage_rules.py"
        dst = self.skills / "working-with-oracle-database-objects" / "scripts" / "manage_rules_copy.py"
        shutil.copy(src, dst)
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertIn("copied script", out)


if __name__ == "__main__":
    unittest.main()
