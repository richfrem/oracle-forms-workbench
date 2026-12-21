import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

D = Path(__file__).resolve().parents[1] / "scripts"


def run(script, *a):
    r = subprocess.run([sys.executable, str(D / script), *map(str, a)], capture_output=True, text=True)
    return r.returncode, r.stdout


def good():
    return {"reserved_accounts": {"verify": ["APP_VERIFY"], "admin": ["APP_ADMIN"]},
            "personas": [{"id": "P1", "role": "Clerk", "db_account": "APP_T_C1", "allowed_scenarios": ["SC-01"]}],
            "scenarios": [{"id": "SC-01", "persona": "P1", "slice": True, "layers": ["db", "api", "fsal"],
                           "steps": ["s"], "expected_source": "rules",
                           "expected": [{"assert": "a", "refs": ["R-1"]}]}]}


class Persona(unittest.TestCase):
    def go(self, d, *flags):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t, "p.json")
            p.write_text(json.dumps(d))
            return run("persona_check.py", p, *flags)

    def test_good(self):
        self.assertEqual(self.go(good(), "--require-ui-slice")[0], 0)

    def test_reserved_account_and_bad_source(self):
        d = good()
        d["personas"][0]["db_account"] = "app_verify"
        self.assertEqual(self.go(d)[0], 1)
        d = good()
        d["scenarios"][0]["expected_source"] = "implementation"
        self.assertEqual(self.go(d)[0], 1)

    def test_no_slice_and_not_allowed(self):
        d = good()
        d["scenarios"][0]["slice"] = False
        self.assertEqual(self.go(d)[0], 1)
        d = good()
        d["personas"][0]["allowed_scenarios"] = []
        self.assertEqual(self.go(d)[0], 1)

    def test_ui_slice_required(self):
        d = good()
        d["scenarios"][0]["layers"] = ["db", "api"]
        self.assertEqual(self.go(d)[0], 0)
        self.assertEqual(self.go(d, "--require-ui-slice")[0], 1)


class Slice(unittest.TestCase):
    def go(self, m, *flags):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t, "m.json")
            p.write_text(json.dumps(m))
            return run("slice_gate.py", p, *flags)

    def test_pass_fail_and_stop(self):
        ok = {"name": "a", "layer": "db", "argv": [sys.executable, "-c", "pass"]}
        bad = {"name": "b", "layer": "api", "argv": [sys.executable, "-c", "raise SystemExit(3)"]}
        after = {"name": "c", "layer": "api", "argv": [sys.executable, "-c", "pass"]}
        self.assertEqual(self.go({"steps": [ok]})[0], 0)
        code, out = self.go({"steps": [ok, bad, after]})
        self.assertEqual(code, 1)
        self.assertNotIn("PASS  c", out)

    def test_not_verified_is_partial(self):
        m = {"steps": [{"name": "u", "layer": "fsal", "not_verified": "no display"}]}
        self.assertEqual(self.go(m)[0], 1)
        self.assertEqual(self.go(m, "--allow-partial")[0], 0)
        self.assertIn("PARTIAL", self.go(m, "--allow-partial")[1])

    def test_path_with_at_sign_is_not_a_credential(self):
        m = {"steps": [{"name": "x", "layer": "db", "argv": ["/opt/homebrew/Cellar/python@3.14/bin/true"]}]}
        self.assertEqual(self.go(m, "--list")[0], 0)

    def test_refuses_credentials(self):
        m = {"steps": [{"name": "x", "argv": ["sqlplus", "u/secret99@db:1521/x"]}]}
        self.assertEqual(self.go(m)[0], 2)


if __name__ == "__main__":
    unittest.main()
