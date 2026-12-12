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


INPUT_SPEC = json.loads(json.dumps(SPEC))
INPUT_SPEC["entities"][0]["fields"] += ["note:text:60", "grade:text:10"]
INPUT_SPEC["lifecycle"]["transitions"][1]["inputs"] = ["note:text:60", {"name": "grade", "type": "text", "required": True,
                                                                          "choices": ["A", "B"]}]


class StepInputs(unittest.TestCase):
    def setUp(self):
        self.r, self.tmp = gen(INPUT_SPEC)
        self.pkg = (self.tmp / "demo/sql/03_packages.sql").read_text()

    def test_step_takes_the_inputs_and_sets_the_columns(self):
        self.assertEqual(self.r.returncode, 0, self.r.stdout)
        self.assertIn("PROCEDURE open_step (p_id IN NUMBER, p_version_no IN NUMBER, p_note IN VARCHAR2, p_grade IN VARCHAR2)", self.pkg)
        self.assertIn("SET status = 'OPEN', note = p_note, grade = p_grade", self.pkg)

    def test_required_and_listed_inputs_are_checked(self):
        self.assertIn("p_grade IS NULL THEN fail(4, 'INPUT'", self.pkg)
        self.assertIn("NOT IN ('A', 'B')", self.pkg)

    def test_kit_checks_carry_no_rule_id(self):
        self.assertNotIn("-BR-", self.pkg)
        self.assertIn("DEMO-KIT-' || p_tag", self.pkg)
        rules = json.loads((self.tmp / "demo/rules/demo-rules.json").read_text())
        self.assertEqual(rules["rules"], [])
        tests = (self.tmp / "demo/tests/db_tests.py").read_text()
        self.assertNotIn("-BR-", tests)
        self.assertIn("refused with a bad", tests)
        self.assertIn("create_item('Test title 1', 1)", tests)  # step inputs are not create parameters

    def test_generated_tests_pass_the_inputs(self):
        tests = (self.tmp / "demo/tests/db_tests.py").read_text()
        self.assertIn("'A'", tests)  # first choice as the valid value
        ast.parse(tests)

    def test_input_must_be_a_column_and_not_required(self):
        bad = json.loads(json.dumps(INPUT_SPEC)); bad["lifecycle"]["transitions"][1]["inputs"] = ["nope"]
        r, _ = gen(bad)
        self.assertNotEqual(r.returncode, 0)
        bad = json.loads(json.dumps(INPUT_SPEC)); bad["entities"][0]["fields"][-1] = "grade:text:10*"
        r, _ = gen(bad)
        self.assertNotEqual(r.returncode, 0)


class KitOptions(unittest.TestCase):
    def test_kit_rule_ids_name_the_rule_a_generic_check_implements(self):
        spec = json.loads(json.dumps(SPEC)); spec["kit_rule_ids"] = {"stale": "DEMO-BR-010"}
        r, tmp = gen(spec)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("WHEN 'STALE' THEN 'DEMO-BR-010'", (tmp / "demo/sql/03_packages.sql").read_text())
        spec["kit_rule_ids"] = {"nope": "X"}
        self.assertNotEqual(gen(spec)[0].returncode, 0)

    def test_reserved_entity_name_is_refused_with_advice(self):
        spec = json.loads(json.dumps(SPEC)); spec["entities"][0]["name"] = "return"; spec["lifecycle"]["entity"] = "return"
        r, _ = gen(spec)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("reserved", r.stdout + r.stderr)

    def test_build_script_has_separate_component_and_form_modes(self):
        _, tmp = gen(SPEC)
        sh = (tmp / "demo/forms/build_forms.sh").read_text()
        self.assertIn('MODE="${2:-all}"', sh)
        self.assertIn('if [ "$MODE" != forms ]', sh)
        self.assertIn('if [ "$MODE" != components ]', sh)

    def test_components_get_this_apps_text(self):
        _, tmp = gen(SPEC)
        comps = tmp / "comps"
        for kind, d in (("page-header", "app_header"), ("process-bar", "process_bar")):
            (comps / d).mkdir(parents=True)
            sample = {"kind": kind, "preview": {"cases": ["Field equipment loans;x"]},
                      "properties": [{"name": "TITLE", "example": "Field equipment loans"} if kind == "page-header" else
                                                          {"name": "STAGES", "example": "Capture|Triage"}]}
            (comps / d / "component.json").write_text(json.dumps(sample))
        res = subprocess.run([sys.executable, str(SCRIPT.parent / "personalise_components.py"), str(tmp / "demo/model.json"), str(comps)],
                             capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        text = (comps / "app_header/component.json").read_text() + (comps / "process_bar/component.json").read_text()
        self.assertNotIn("Field equipment", text)
        self.assertIn("Demo", text)
        self.assertIn("New|Open|Done", text)
