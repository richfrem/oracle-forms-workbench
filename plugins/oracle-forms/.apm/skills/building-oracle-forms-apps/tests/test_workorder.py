import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

S = Path(__file__).resolve().parents[1] / "scripts" / "workorder.py"


def run(*a):
    r = subprocess.run([sys.executable, str(S), *map(str, a)], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def wo(**kw):
    d = {"id": "WO-1", "title": "t", "budget_minutes": 10, "owns": ["a.py"], "reads": ["x.md"],
         "depends_on": [], "acceptance": ["a"], "verify": ["python3", "t.py"], "progress_file": "p.txt",
         "model_tier": "cheap"}
    d.update(kw)
    return d


class WorkOrders(unittest.TestCase):
    def w(self, tmp, name, d):
        p = Path(tmp) / name
        p.write_text(json.dumps(d))
        return p

    def test_valid_and_budget_rules(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(run("validate", self.w(t, "a.json", wo()))[0], 0)
            self.assertEqual(run("validate", self.w(t, "b.json", wo(budget_minutes=42)))[0], 1)
            self.assertEqual(run("validate", self.w(t, "c.json", wo(budget_minutes=42, split_plan=["WO-1a"])))[0], 0)

    def test_rejects_orchestrator_commands_and_wildcards(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(run("validate", self.w(t, "a.json", wo(verify=["bash", "install.sh"])))[0], 1)
            self.assertEqual(run("validate", self.w(t, "b.json", wo(owns=["forms/*.py"])))[0], 1)
            self.assertEqual(run("validate", self.w(t, "c.json", wo(owns=["../x"])))[0], 1)

    def test_ownership_conflict_needs_dependency(self):
        with tempfile.TemporaryDirectory() as t:
            self.w(t, "a.json", wo(id="A"))
            self.w(t, "b.json", wo(id="B"))
            self.assertEqual(run("conflicts", t)[0], 1)
            self.w(t, "b.json", wo(id="B", depends_on=["A"]))
            self.assertEqual(run("conflicts", t)[0], 0)

    def test_active_time_excludes_pause(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "l.jsonl"
            ev = [("active_start", "2026-12-20T10:00:00 x"), ("quota_pause", "2026-12-20T11:00:00"),
                  ("resume", "2026-12-20T15:00:00"), ("wave_close", "2026-12-20T15:30:00")]
            p.write_text("\n".join(json.dumps({"kind": k, "timestamp": ts}) for k, ts in ev))
            code, out = run("active-time", p)
            self.assertEqual(code, 0)
            self.assertIn("ACTIVE MINUTES 90.0", out)

    def test_decision_register(self):
        with tempfile.TemporaryDirectory() as t:
            ok = {"decisions": [{"id": "D1", "status": "APPROVED", "statement": "s", "recorded": "d"}]}
            self.assertEqual(run("decisions", self.w(t, "r.json", ok))[0], 0)
            bad = {"decisions": [{"id": "D1", "status": "MAYBE", "statement": "s", "recorded": "d"}]}
            self.assertEqual(run("decisions", self.w(t, "s.json", bad))[0], 1)


if __name__ == "__main__":
    unittest.main()
