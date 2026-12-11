"""Structural tests for new_app.py (no database needed)."""
import ast
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve()
SCRIPT = HERE.parents[1] / "scripts" / "new_app.py"
REPO = next(p for p in HERE.parents if (p / "plugins/oracle-forms").exists())

SPEC = {
    "identity": {"code": "demo", "title": "Demo"},
    "roles": [{"code": "CLERK", "accounts": ["demo_clerk_a"]}, {"code": "BOSS", "accounts": ["demo_boss_a"]}],
    "entities": [{"name": "demo_request", "fields": ["request_id", "title:text:80*", "amount:number"]}],
    "lifecycle": {"entity": "demo_request", "statuses": ["NEW", "OPEN", "DONE"],
                  "transitions": [{"from": None, "to": "NEW", "action": "Create", "actor": "CLERK"},
                                  {"from": "NEW", "to": "OPEN", "action": "Open", "actor": "BOSS"},
                                  {"from": "OPEN", "to": "DONE", "action": "Close", "actor": "BOSS"}]},
}


def gen(spec, *extra):
    tmp = tempfile.mkdtemp()
    f = Path(tmp) / "app.json"
    f.write_text(json.dumps(spec))
    r = subprocess.run([sys.executable, str(SCRIPT), str(f), "--target", tmp, *extra], capture_output=True, text=True)
    return r, Path(tmp)


class NewApp(unittest.TestCase):
    def test_generates_files_and_valid_python(self):
        r, tmp = gen(SPEC)
        self.assertEqual(r.returncode, 0, r.stdout)
        for rel in ("sql/00_uninstall.sql", "sql/03_packages.sql", "install.sh", "rules/demo-rules.json", "tests/db_tests.py"):
            self.assertTrue((tmp / "demo" / rel).exists(), rel)
        ast.parse((tmp / "demo/tests/db_tests.py").read_text())

    def test_reserved_word_step_is_renamed(self):
        _, tmp = gen(SPEC)
        pkg = (tmp / "demo/sql/03_packages.sql").read_text()
        self.assertIn("PROCEDURE close_step", pkg)
        self.assertNotIn("PROCEDURE close (", pkg)

    def test_no_password_written(self):
        _, tmp = gen(SPEC)
        text = "".join(p.read_text() for p in (tmp / "demo").rglob("*") if p.is_file())
        self.assertNotIn("IDENTIFIED BY \"", text.replace('"&test_pwd"', "").replace('"&build_pwd"', ""))

    def test_code_override_renames_tables(self):
        spec = json.loads(json.dumps(SPEC))
        r, tmp = gen(spec, "--code", "dmx")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("dmx_request", (tmp / "dmx/sql/02_tables.sql").read_text())

    def test_refuses_existing_target_and_bad_code(self):
        r, tmp = gen(SPEC)
        again = subprocess.run([sys.executable, str(SCRIPT), str(tmp / "app.json"), "--target", str(tmp)], capture_output=True, text=True)
        self.assertEqual(again.returncode, 1)
        r2, _ = gen(SPEC, "--code", "Bad!")
        self.assertEqual(r2.returncode, 2)

    def test_force_refuses_to_overwrite_edited_files(self):
        r, tmp = gen(SPEC)
        pkg = tmp / "demo/sql/03_packages.sql"
        pkg.write_text(pkg.read_text() + "\n-- hand-written rule\n")
        again = subprocess.run([sys.executable, str(SCRIPT), str(tmp / "app.json"), "--target", str(tmp), "--force"],
                               capture_output=True, text=True)
        self.assertEqual(again.returncode, 1)
        self.assertIn("hand-edited", again.stdout)
        ok = subprocess.run([sys.executable, str(SCRIPT), str(tmp / "app.json"), "--target", str(tmp), "--force",
                             "--discard-edits"], capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0)

    def test_role_without_account_is_refused(self):
        spec = json.loads(json.dumps(SPEC))
        spec["roles"][0]["accounts"] = []
        r, _ = gen(spec)
        self.assertEqual(r.returncode, 1)

    def test_unsafe_identifier_is_refused(self):
        spec = json.loads(json.dumps(SPEC))
        spec["entities"][0]["fields"].append("x; drop table y")
        r, _ = gen(spec)
        self.assertEqual(r.returncode, 1)


if __name__ == "__main__":
    unittest.main()
