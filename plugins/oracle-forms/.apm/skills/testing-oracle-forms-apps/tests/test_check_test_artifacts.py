import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
S = ROOT / "scripts" / "check_test_artifacts.py"
TPL = ROOT / "assets" / "templates"


def run(*a):
    r = subprocess.run([sys.executable, str(S), *map(str, a)], capture_output=True, text=True)
    return r.returncode, r.stdout


class Artifacts(unittest.TestCase):
    def test_every_template_is_structurally_valid_and_blank_fails_when_filled_check(self):
        names = [p for p in TPL.glob("*.json")]
        self.assertEqual(len(names), 9)
        for p in names:
            self.assertEqual(run("artifact", "--template", p)[0], 0, p.name)
            self.assertEqual(run("artifact", p)[0], 1, p.name)  # placeholders left in: not a filled artifact

    def go(self, d):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t, "a.json")
            p.write_text(json.dumps(d))
            return run("artifact", p)[0]

    def test_classification_and_expected_source_and_mode(self):
        v = {"schema": "independent-verification-result/1", "finding_id": "F1", "verified_by": "V", "classification": "confirmed defect", "rationale": "r"}
        self.assertEqual(self.go(v), 0)
        v["classification"] = "bug"
        self.assertEqual(self.go(v), 1)
        e = {"schema": "expected-outcome/1", "id": "E1", "scenario_id": "S1", "expected_source": "implementation", "source_refs": ["R1"]}
        self.assertEqual(self.go(e), 1)
        e["expected_source"] = "rules"
        self.assertEqual(self.go(e), 0)
        x = {"schema": "simulation-execution-record/1", "run_id": "1", "scenario_id": "S", "persona_id": "P", "mode": "both", "steps": ["a"], "evidence": ["e"]}
        self.assertEqual(self.go(x), 1)

    def test_regression_needs_failing_first_and_secret_detected(self):
        r = {"schema": "regression-conversion-record/1", "defect_id": "D", "expected_behaviour": "x", "failing_test": "t", "passed_after_fix": True, "failed_before_fix": False}
        self.assertEqual(self.go(r), 1)
        r.update(failed_before_fix=True, baseline_passed=True)
        self.assertEqual(self.go(r), 0)
        r["expected_behaviour"] = "password=hunter22abc"
        self.assertEqual(self.go(r), 1)

    def test_diagrams_lint(self):
        self.assertEqual(run("diagrams", ROOT / "references" / "diagrams")[0], 0)
        with tempfile.TemporaryDirectory() as t:
            Path(t, "bad.mmd").write_text('flowchart TD\n A["x]:::nope\n')
            self.assertEqual(run("diagrams", t)[0], 1)


if __name__ == "__main__":
    unittest.main()
