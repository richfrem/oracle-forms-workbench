import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

S = Path(__file__).resolve().parents[1] / "scripts" / "component_catalogue.py"


def run(*a):
    r = subprocess.run([sys.executable, str(S), *map(str, a)], capture_output=True, text=True)
    return r.returncode, r.stdout


class Catalogue(unittest.TestCase):
    def test_catalogue_is_current(self):
        self.assertEqual(run("check")[0], 0)

    def test_contract_flags_db_and_authorization(self):
        with tempfile.TemporaryDirectory() as t:
            Path(t, "Bad.java").write_text("import java.sql.Connection;\nclass B { boolean x(){ return hasRole(\"a\"); } }\n")
            code, out = run("contract", t)
            self.assertEqual(code, 1)
            self.assertIn("database access", out)
            self.assertIn("authorization", out)

    def test_contract_passes_clean_and_templates(self):
        with tempfile.TemporaryDirectory() as t:
            Path(t, "Ok.java").write_text("// uses java.sql in a comment only\nclass Ok { int x; }\n")
            self.assertEqual(run("contract", t)[0], 0)
        tpl = Path(S).parents[1] / "assets" / "templates" / "profiles"
        for k in sorted(tpl.iterdir()):
            if k.is_dir():
                self.assertEqual(run("contract", k)[0], 0, k.name)

    def test_empty_folder_is_bad_input(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(run("contract", t)[0], 2)


if __name__ == "__main__":
    unittest.main()
