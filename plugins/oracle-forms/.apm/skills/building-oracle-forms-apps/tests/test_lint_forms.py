"""lint_forms.py catches the form mistakes the first visible runs found, and passes what the kit generates."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve()
LINT = HERE.parents[1] / "scripts" / "lint_forms.py"
sys.path.insert(0, str(HERE.parent))
from test_new_app import SPEC, gen  # noqa: E402

NS = 'xmlns="http://xmlns.oracle.com/Forms"'


def lint(xml: str):
    f = Path(tempfile.mkdtemp()) / "x_fmb.xml"
    f.write_text(f'<?xml version="1.0"?><Module {NS} version="141020000"><FormModule Name="X">{xml}</FormModule></Module>')
    r = subprocess.run([sys.executable, str(LINT), str(f)], capture_output=True, text=True)
    return r.returncode, r.stdout


class Lint(unittest.TestCase):
    def test_bare_commit_is_found(self):
        rc, out = lint('<Trigger Name="T" TriggerText="BEGIN COMMIT; END;"/>')
        self.assertEqual(rc, 1)
        self.assertIn("FORMS_DDL", out)

    def test_forms_ddl_commit_is_fine(self):
        rc, _ = lint("<Trigger Name=\"T\" TriggerText=\"BEGIN FORMS_DDL('COMMIT'); END;\"/>")
        self.assertEqual(rc, 0)

    def test_display_only_database_block_is_found(self):
        rc, out = lint('<Block Name="B" DatabaseBlock="true"><Item Name="A" ItemType="Display Item"/></Block>')
        self.assertEqual(rc, 1)
        self.assertIn("only Display Items", out)

    def test_visible_before_go_item_is_found(self):
        rc, out = lint('<ProgramUnit Name="P" ProgramUnitText="BEGIN SET_ITEM_PROPERTY(\'CTL.X\', VISIBLE, PROPERTY_FALSE); END;"/>')
        self.assertEqual(rc, 1)
        self.assertIn("FRM-41016", out)

    def test_hiding_a_block_that_is_entered_is_found(self):
        rc, out = lint('<ProgramUnit Name="P" ProgramUnitText="BEGIN GO_ITEM(\'CTL.B\'); SET_ITEM_PROPERTY(\'ITM.A\', VISIBLE, PROPERTY_FALSE); GO_BLOCK(\'ITM\'); END;"/>'
                       '<Block Name="ITM" DatabaseBlock="true"><Item Name="A" ItemType="Text Item"/></Block>')
        self.assertEqual(rc, 1)
        self.assertIn("FRM-40106", out)

    def test_generated_forms_are_clean(self):
        r, tmp = gen(SPEC)
        out = tmp / "src"
        subprocess.run([sys.executable, str(HERE.parents[1] / "scripts/new_app_forms.py"), str(tmp / "demo/model.json"), "--out", str(out)],
                       check=True, capture_output=True)
        res = subprocess.run([sys.executable, str(LINT), *map(str, out.glob("*.xml"))], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stdout)


if __name__ == "__main__":
    unittest.main()
