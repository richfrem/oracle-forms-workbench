"""Tests for the forms generator, the scenarios and the build graph (no database needed)."""
import json
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve()
SCRIPTS = HERE.parents[1] / "scripts"
sys.path.insert(0, str(HERE.parent))
from test_new_app import SPEC, gen  # noqa: E402


class KitForms(unittest.TestCase):
    def setUp(self):
        r, self.tmp = gen(SPEC)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.app = self.tmp / "demo"

    def test_forms_xml_is_well_formed_and_has_a_button_per_step(self):
        out = self.tmp / "src"
        r = subprocess.run([sys.executable, str(SCRIPTS / "new_app_forms.py"), str(self.app / "model.json"), "--out", str(out)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        item = ET.parse(out / "demo_item_fmb.xml").getroot()
        names = {e.get("Name") for e in item.iter() if e.get("Name")}
        self.assertTrue({"BTN_OPEN_STEP", "BTN_CLOSE_STEP", "BTN_CREATE", "PROCESS_BAR", "APP_HEADER"} <= names, names)
        self.assertTrue((out / "demo_search_fmb.xml").exists())

    def test_scenarios_are_generated_and_pass_a_dry_run(self):
        files = sorted((self.app / "tests/ui_scenarios").glob("*.json"))
        self.assertEqual(len(files), 3)
        runner = SCRIPTS.parents[1] / "testing-oracle-forms-apps/scripts/run_scenario.py"
        for f in files:
            r = subprocess.run([sys.executable, str(runner), "--dry-run", str(f)], capture_output=True, text=True,
                               env={"DEMO_TEST_PASSWORD": "x", "PATH": "/usr/bin:/bin", "OFW_WORK_DIR": str(self.tmp)})
            self.assertEqual(r.returncode, 0, f"{f.name}: {r.stdout}{r.stderr}")

    def test_scenarios_never_hold_a_password(self):
        for f in (self.app / "tests/ui_scenarios").glob("*.json"):
            d = json.loads(f.read_text())
            self.assertIn("password_env", d["launch"])
            self.assertNotIn("password\"", f.read_text())


class ItemFormBehaviour(unittest.TestCase):
    def forms(self, spec):
        r, tmp = gen(spec)
        out = tmp / "src"
        subprocess.run([sys.executable, str(SCRIPTS / "new_app_forms.py"), str(tmp / "demo/model.json"), "--out", str(out)], check=True,
                       capture_output=True)
        return ET.parse(out / "demo_item_fmb.xml").getroot()

    def test_item_fields_are_navigable_not_display_items(self):
        root = self.forms(SPEC)
        itm = [b for b in root.iter() if b.get("Name") == "ITM" and b.tag.endswith("Block")][0]
        kinds = {i.get("ItemType") for i in itm if i.tag.endswith("Item")}
        self.assertEqual(kinds, {"Text Item"})  # an all-Display-Item block cannot be entered (GO_BLOCK fails)

    def test_step_inputs_become_items_and_button_arguments(self):
        from test_new_app import INPUT_SPEC
        root = self.forms(INPUT_SPEC)
        names = {i.get("Name") for i in root.iter() if i.tag.endswith("Item")}
        self.assertTrue({"N_NOTE", "N_GRADE"} <= names)
        btn = [i for i in root.iter() if i.get("Name") == "BTN_OPEN_STEP"][0]
        code = "".join(t.get("TriggerText") for t in btn.iter() if t.tag.endswith("Trigger"))
        self.assertIn(":ITM.VERSION_NO, :CTL.N_NOTE, :CTL.N_GRADE", code)
        self.assertIn(":CTL.N_GRADE := NULL;", code)
        unit = [u for u in root.iter() if u.get("Name") == "LOAD_ITEM"][0].get("ProgramUnitText")
        self.assertIn("CTL.N_GRADE", unit)  # shown for an existing item, hidden for a new one

    def test_status_line_shows_the_rule_text_not_the_oracle_stack(self):
        root = self.forms(SPEC)
        say = [u for u in root.iter() if u.get("Name") == "SAY"][0].get("ProgramUnitText")
        self.assertIn("INSTR(v_msg, CHR(10))", say)        # first line only (drops ORA-06512)
        self.assertIn("SUBSTR(v_msg, 1, 6) = 'ORA-20'", say)  # drops the ORA-20nnn prefix
        self.assertIn("trace(CASE WHEN p_text LIKE 'ORA-%'", say)  # the trace keeps the raw text

    def test_enable_is_only_set_on_displayed_buttons(self):
        # FRM-41033: ENABLED cannot be set on a hidden item; the create button is enabled only for a new item
        unit = [u for u in self.forms(SPEC).iter() if u.get("Name") == "LOAD_ITEM"][0].get("ProgramUnitText")
        create = unit.index("SET_ITEM_PROPERTY('CTL.BTN_CREATE', ENABLED")
        self.assertLess(unit.rindex("IF v_new THEN", 0, create), create)
        self.assertGreater(unit.index("ELSE", create), create)
        self.assertIn("'CTL.BTN_", unit[unit.index("ELSE", create):])  # step buttons only in the existing-item branch

    def test_side_exit_status_replaces_the_last_stage(self):
        spec = json.loads(json.dumps(SPEC))
        spec["lifecycle"]["statuses"] = ["NEW", "OPEN", "REJECTED", "DONE"]
        spec["lifecycle"]["transitions"].append({"from": "OPEN", "to": "REJECTED", "action": "Reject", "actor": "BOSS"})
        spec["lifecycle"]["transitions"][2] = {"from": "OPEN", "to": "DONE", "action": "Finish", "actor": "BOSS"}
        root = self.forms(spec)
        unit = [u for u in root.iter() if u.get("Name") == "LOAD_ITEM"][0].get("ProgramUnitText")
        self.assertIn("v_alt := 'Rejected'", unit)
        self.assertIn("'New|Open|' || NVL(v_alt, 'Done')", unit)  # Rejected is not a stage of its own
        self.assertIn("'danger'", unit)

    def test_no_bare_commit_or_rollback_in_form_code(self):
        # a bare COMMIT in Forms is a form commit: it raises FRM-40401 (a dialog) when nothing changed; ROLLBACK clears the form
        import re
        root = self.forms(SPEC)
        text = " ".join((e.get("TriggerText") or "") + (e.get("ProgramUnitText") or "") for e in root.iter())
        self.assertIsNone(re.search(r"(?<![\w'(])(COMMIT|ROLLBACK)\s*;", text))
        self.assertIn("FORMS_DDL('COMMIT')", text)

    def test_create_panel_and_item_fields_swap_visibility(self):
        root = self.forms(SPEC)
        unit = [u for u in root.iter() if u.get("Name") == "LOAD_ITEM"][0].get("ProgramUnitText")
        self.assertIn("SET_ITEM_PROPERTY('CTL.BTN_CREATE', VISIBLE, CASE WHEN v_new", unit)
        # Forms raises FRM-41016 when the property of the current item is set, so the cursor moves to BTN_BACK
        # before any VISIBLE change; items are shown before GO_BLOCK (all-hidden block cannot be entered)
        self.assertLess(unit.index("GO_ITEM('CTL.BTN_BACK')"), unit.index("VISIBLE"))

        self.assertIn("SET_ITEM_PROPERTY('CTL.BTN_OPEN_STEP', VISIBLE, CASE WHEN NOT v_new", unit)
        self.assertNotIn("'ITM.", unit.split("GO_BLOCK('ITM')")[0] + "".join(l for l in unit.splitlines() if "VISIBLE" in l))


class Graph(unittest.TestCase):
    def test_graph_matches_checklist_and_validates(self):
        out = Path(tempfile.mkdtemp()) / "graph.json"
        r = subprocess.run([sys.executable, str(SCRIPTS / "plan_app.py"), "--app-dir", str(out.parent), "--code", "demo",
                            "--out", str(out)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        g = json.loads(out.read_text())
        self.assertEqual(g["nodes"][0]["role"], "approval")
        self.assertEqual([n["id"] for n in g["nodes"]][3:5], ["signoff", "database"])
        sign = next(n for n in g["nodes"] if n["id"] == "signoff")
        self.assertIn("--stage build", sign["command_or_eval"])
        db = next(n for n in g["nodes"] if n["id"] == "database")
        self.assertIn("signoff", db["depends_on"])


if __name__ == "__main__":
    unittest.main()
