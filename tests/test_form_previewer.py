#!/usr/bin/env python3
"""
test_form_previewer.py
=====================================
Purpose: checks build_form_previewer.py with synthetic forms and a synthetic menu.
Key Input Dependencies: plugins/oracle-forms/.apm/skills/compiling-and-running-oracle-forms/scripts/build_form_previewer.py
Index: PreviewerTest (setUp, run_tool, test_*)
"""
import sys
import tempfile
import unittest
import xml.dom.minidom
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "plugins/oracle-forms/.apm/skills/compiling-and-running-oracle-forms/scripts"))
import build_form_previewer as bfp  # noqa: E402

MENU = """<?xml version="1.0"?>
<Module version="141020000" xmlns="http://xmlns.oracle.com/Forms">
   <MenuModule Name="APPMENU" MainMenu="MAIN_MENU">
      <Menu Name="MAIN_MENU">
         <MenuItem Name="FILE_MENU" Label="File" SubMenuName="FILE_MENU" CommandType="Menu"/>
      </Menu>
      <Menu Name="FILE_MENU"><MenuItem Name="QUIT" Label="Quit" MenuItemCode="EXIT_FORM;"/></Menu>
   </MenuModule>
</Module>
"""


class PreviewerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.comp, self.src, self.out = (self.tmp / n for n in ("comp", "src", "out"))
        self.comp.mkdir()
        self.src.mkdir()
        for n in ("orders", "customers", "logon", "pick_dept"):
            (self.comp / f"{n}.fmx").write_bytes(b"x")
        (self.comp / "lib.plx").write_bytes(b"x")
        (self.src / "orders_fmb.xml").write_text('<Module><FormModule Name="ORDERS" Title="Orders &amp; Lines">'
                                                   '<Trigger TriggerText=":global.b := :GLOBAL.a_id;"/></FormModule></Module>')
        (self.src / "appmenu_mmb.xml").write_text(MENU)

    def run_tool(self, *extra, out=None):
        return bfp.main(["--compiled-dir", str(self.comp), "--xml-dir", str(self.src), "--menu-xml", str(self.src / "appmenu_mmb.xml"),
                         "--out-dir", str(out or self.out), "--allow-connect", "devdb", "--exclude", "logon*", "--call", "pick*", *extra])

    def test_lists_only_compiled_forms_and_keeps_the_menu(self):
        self.assertEqual(self.run_tool(), 0)
        form = (self.out / "ofw_form_previewer_fmb.xml").read_text()
        xml.dom.minidom.parseString(form)
        self.assertIn("CUSTOMERS", form)
        self.assertNotIn("LOGON", form.replace("LOGON_", ""))
        self.assertIn("pick_dept", form)
        self.assertEqual(form.count('Value="CALL"'), 2)  # the mode list and the one dialog form
        self.assertIn("NOT IN (&apos;DEVDB&apos;)".replace("&apos;", "'"), form)
        self.assertIn('Value="A_ID,B"', form)  # globals the form needs are created empty
        self.assertNotIn("CTL.MODULE", form)  # what opens is the text shown, not a hidden item
        menu = (self.out / "appmenu_mmb.xml").read_text()
        xml.dom.minidom.parseString(menu)
        for line in MENU.splitlines():
            self.assertIn(line.strip(), menu)
        self.assertEqual(menu.count("<MenuItem "), MENU.count("<MenuItem ") + 3)

    def test_uses_application_routines(self):
        self.assertEqual(self.run_tool("--open-routine", "AppForm.Open", "--call-routine", "AppForm.Call"), 0)
        menu = (self.out / "appmenu_mmb.xml").read_text()
        self.assertIn("AppForm.Open(f, ACTIVATE, SESSION);", menu)
        self.assertIn("AppForm.Call(f, NO_HIDE, NO_REPLACE, QUERY_ONLY);", menu)

    def test_refuses_the_repository_the_source_folder_and_bad_names(self):
        self.assertEqual(self.run_tool(out=ROOT / "temp" / "x"), 1)
        self.assertEqual(self.run_tool(out=self.src), 1)
        self.assertEqual(self.run_tool("--open-routine", "x; drop"), 1)
        with self.assertRaises(ValueError):
            bfp.connect_list(["a'b"])
        with self.assertRaises(ValueError):
            bfp.add_menu(bfp.add_menu(MENU, "Test", []), "Test", [])

    def test_diagnosis_takes_only_plain_queries_and_harmless_globals(self):
        form = bfp.picker_xml([("a", "A", "SESSION", "-", "-")], ["DEVDB"], bfp.load_diagnostics(""))
        xml.dom.minidom.parseString(form)
        self.assertIn("session_roles", form)
        for bad in ({"sections": [{"title": "t", "sql": "delete from emp"}]}, {"sections": [{"title": "t", "sql": "select 1 line from dual; drop"}]},
                    {"globals": ["APP_KEY1"]}, {"globals": ["USER_PASSWORD"]}):
            f = self.tmp / "d.json"
            f.write_text(bfp.json.dumps(bad))
            with self.assertRaises(ValueError):
                bfp.load_diagnostics(str(f))


if __name__ == "__main__":
    unittest.main()
