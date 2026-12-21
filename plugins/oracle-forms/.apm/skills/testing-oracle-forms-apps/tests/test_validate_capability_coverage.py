import json, os, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import validate_capability_coverage as v


def base():
    return {"commit": "c1",
            "capabilities": [{"id": "CAP-A", "statement": "x", "surfaces": ["api", "form"], "artifacts": ["forms/a.py"]}],
            "tests": [{"id": "t_db", "file": "db.py", "layer": "L1"}, {"id": "t_ui", "file": "ui.py", "layer": "L3"}],
            "links": [{"capability": "CAP-A", "test": "t_db", "strength": "asserts", "layer": "L1", "surface": "api"}],
            "evidence": [{"test": "t_db", "commit": "c1", "result": "pass"}]}


class T(unittest.TestCase):
    def test_db_only_ui_claim_is_partial(self):
        e, w, o = v.validate(base())
        self.assertEqual(o["CAP-A"]["status"], "PARTIAL")
        self.assertIn("form", o["CAP-A"]["missing_surfaces"])

    def test_smoke_does_not_verify(self):
        m = base()
        m["links"].append({"capability": "CAP-A", "test": "t_ui", "strength": "smoke", "layer": "L3", "surface": "form"})
        m["evidence"].append({"test": "t_ui", "commit": "c1", "result": "pass"})
        e, w, o = v.validate(m)
        self.assertNotEqual(o["CAP-A"]["status"], "VERIFIED")
        self.assertTrue(any(x.startswith("V05") for x in w))

    def test_asserting_ui_verifies(self):
        m = base()
        m["links"].append({"capability": "CAP-A", "test": "t_ui", "strength": "asserts", "layer": "L3", "surface": "form"})
        m["evidence"].append({"test": "t_ui", "commit": "c1", "result": "pass"})
        e, w, o = v.validate(m)
        self.assertEqual((e, o["CAP-A"]["status"]), ([], "VERIFIED"))

    def test_phantom_test_and_duplicate(self):
        m = base()
        m["links"].append({"capability": "CAP-A", "test": "nope", "strength": "asserts", "layer": "L3"})
        m["tests"].append({"id": "t_db", "file": "x", "layer": "L1"})
        e, w, o = v.validate(m)
        self.assertTrue(any("V01" in x for x in e))
        self.assertTrue(any("V02" in x for x in e))

    def test_stale_evidence(self):
        m = base()
        m["links"].append({"capability": "CAP-A", "test": "t_ui", "strength": "asserts", "layer": "L3", "surface": "form"})
        m["evidence"].append({"test": "t_ui", "commit": "old", "result": "pass"})
        e, w, o = v.validate(m)
        self.assertTrue(any(x.startswith("V06") for x in w))
        self.assertEqual(o["CAP-A"]["status"], "PARTIAL")

    def test_declared_verified_unsupported(self):
        m = base(); m["capabilities"][0]["declared_status"] = "VERIFIED"
        e, w, o = v.validate(m)
        self.assertTrue(any("V07" in x for x in e))

    def test_owner_acceptance_needs_signature_and_verified(self):
        m = base(); m["capabilities"][0]["owner_acceptance"] = {"by": "o"}
        e, w, o = v.validate(m)
        self.assertTrue(any("V07" in x for x in e))

    def test_open_defect_blocks_verified(self):
        m = base()
        m["links"].append({"capability": "CAP-A", "test": "t_ui", "strength": "independent", "layer": "L3", "surface": "form"})
        m["evidence"].append({"test": "t_ui", "commit": "c1", "result": "pass"})
        m["defects"] = [{"id": "D1", "status": "open", "capabilities": ["CAP-A"]}]
        e, w, o = v.validate(m)
        self.assertTrue(any("V10" in x for x in e))

    def test_proposed_requirement_not_error_and_legacy_value_mapped(self):
        m = base(); m["capabilities"][0]["requirement_approval"] = "OWNER_ACCEPTED"
        e, w, o = v.validate(m)
        self.assertEqual(o["CAP-A"]["requirement_approval"], "REQUIREMENT_APPROVED")

    def test_changed_selection_and_cli_exit(self):
        m = base()
        caps, ts = v.select(m, ["forms/a.py"])
        self.assertEqual((caps, ts), (["CAP-A"], ["t_db"]))
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "m.json"); json.dump(m, open(p, "w"))
            self.assertEqual(v.main([p, "--json"]), 0)
            m["capabilities"][0]["declared_status"] = "VERIFIED"; json.dump(m, open(p, "w"))
            self.assertEqual(v.main([p, "--json"]), 1)

    def test_api_persona_cannot_prove_screen_surface(self):
        m = base()
        m["links"].append({"capability": "CAP-A", "test": "t_ui", "strength": "independent", "layer": "L5", "mode": "persona_api", "surface": "form"})
        m["evidence"].append({"test": "t_ui", "commit": "c1", "result": "pass"})
        e, w, o = v.validate(m)
        self.assertTrue(any(x.startswith("V13") for x in w))
        self.assertEqual(o["CAP-A"]["status"], "PARTIAL")


if __name__ == "__main__":
    unittest.main()
