"""Unit tests for profile scaffolding, spec validation, Jinja2-compatible rendering, and standalone compile/test."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
SCRIPTS = SKILL / "scripts"
NEW_COMP = SCRIPTS / "new_component.py"
CAT_SCRIPT = SCRIPTS / "component_catalogue.py"
SPECS = SKILL / "assets" / "specs"
PROFILES = SKILL / "assets" / "templates" / "profiles"

sys.path.insert(0, str(SCRIPTS))
import new_component  # noqa: E402


def run_py(script: Path, *args: str):
    return subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=True,
        text=True,
    )


class ProfileScaffoldingTests(unittest.TestCase):
    def test_render_j2_rejects_unresolved_variable(self):
        with self.assertRaises(ValueError):
            new_component.render_j2("Hello {{ MISSING }}", {"NAME": "World"})

    def test_spec_validation_rejects_bad_inputs(self):
        base = json.loads((SPECS / "example-lightweight-status.json").read_text(encoding="utf-8"))

        bad_cls = dict(base, name="class")
        self.assertTrue(new_component.validate_spec(bad_cls))

        bad_pkg = dict(base, package="demo.switch.ui")
        self.assertTrue(new_component.validate_spec(bad_pkg))

        bad_size = dict(base, min_size={"width": 400, "height": 100}, bean_area={"width": 200, "height": 80})
        self.assertTrue(new_component.validate_spec(bad_size))

        dup_props = dict(base, properties=base["properties"] + [base["properties"][0]])
        self.assertTrue(new_component.validate_spec(dup_props))

        no_fallback = dict(base, native_fallback="")
        self.assertTrue(new_component.validate_spec(no_fallback))

    def test_legacy_kind_scaffolding_still_works(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "legacy_pb"
            r = run_py(NEW_COMP, "--kind", "process-bar", "--name", "LegacyBar",
                       "--package", "demo.legacy", "--out", str(out))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue((out / "component.json").is_file())
            self.assertTrue((out / "FORMS-USAGE.md").is_file())
            self.assertTrue((out / "src/demo/legacy/LegacyBar.java").is_file())
            self.assertTrue((out / "src/demo/legacy/LegacyBarPainter.java").is_file())

    def test_overwrite_guard_requires_force(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "status_hdr"
            spec = str(SPECS / "example-lightweight-status.json")
            r1 = run_py(NEW_COMP, "--spec", spec, "--out", str(out))
            self.assertEqual(r1.returncode, 0, r1.stderr)
            r2 = run_py(NEW_COMP, "--spec", spec, "--out", str(out))
            self.assertEqual(r2.returncode, 2)
            r3 = run_py(NEW_COMP, "--spec", spec, "--out", str(out), "--force")
            self.assertEqual(r3.returncode, 0, r3.stderr)

    def test_j2_templates_pass_governance_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            for j2 in PROFILES.rglob("*.java.j2"):
                # Copy with .java suffix so component_catalogue.py scans it
                dst = Path(tmp) / (j2.parent.name + "_" + j2.stem)
                dst.write_text(j2.read_text(encoding="utf-8"), encoding="utf-8")
            r = run_py(CAT_SCRIPT, "contract", tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_profile_a_compiles_and_passes_standalone(self):
        if not shutil.which("javac") or not shutil.which("java"):
            self.skipTest("JDK not available")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "status_header"
            r = run_py(NEW_COMP, "--spec", str(SPECS / "example-lightweight-status.json"), "--out", str(out))
            self.assertEqual(r.returncode, 0, r.stderr)
            cls = out / "classes"
            cls.mkdir()
            srcs = [
                str(out / "src/demo/components/StatusHeaderPainter.java"),
                str(out / "src/demo/components/StatusHeaderPreview.java"),
                str(out / "test/demo/components/StatusHeaderPainterTest.java"),
            ]
            c = subprocess.run(
                ["javac", "--release", "17", "-Xlint:all,-options,-serial", "-encoding", "UTF-8",
                 "-d", str(cls), *srcs],
                capture_output=True, text=True,
            )
            self.assertEqual(c.returncode, 0, c.stderr)
            t = subprocess.run(
                ["java", "-Djava.awt.headless=true", "-cp", str(cls), "demo.components.StatusHeaderPainterTest"],
                capture_output=True, text=True,
            )
            self.assertEqual(t.returncode, 0, t.stderr + t.stdout)
            self.assertIn("ALL PAINTER TESTS PASSED", t.stdout)

    def test_profile_b_compiles_and_passes_standalone(self):
        if not shutil.which("javac") or not shutil.which("java"):
            self.skipTest("JDK not available")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "resource_timeline"
            r = run_py(NEW_COMP, "--spec", str(SPECS / "example-structured-timeline.json"), "--out", str(out))
            self.assertEqual(r.returncode, 0, r.stderr)
            cls = out / "classes"
            cls.mkdir()
            srcs = [
                str(out / "src/demo/components/ResourceTimelineModel.java"),
                str(out / "src/demo/components/ResourceTimelineLayout.java"),
                str(out / "src/demo/components/ResourceTimelinePainter.java"),
                str(out / "src/demo/components/ResourceTimelinePreview.java"),
                str(out / "test/demo/components/ResourceTimelineModelTest.java"),
                str(out / "test/demo/components/ResourceTimelineLayoutTest.java"),
                str(out / "test/demo/components/ResourceTimelinePainterTest.java"),
            ]
            c = subprocess.run(
                ["javac", "--release", "17", "-Xlint:all,-options,-serial", "-encoding", "UTF-8",
                 "-d", str(cls), *srcs],
                capture_output=True, text=True,
            )
            self.assertEqual(c.returncode, 0, c.stderr)
            for main_cls, marker in [
                ("demo.components.ResourceTimelineModelTest", "ALL MODEL TESTS PASSED"),
                ("demo.components.ResourceTimelineLayoutTest", "ALL LAYOUT TESTS PASSED"),
                ("demo.components.ResourceTimelinePainterTest", "ALL PAINTER TESTS PASSED"),
            ]:
                t = subprocess.run(
                    ["java", "-Djava.awt.headless=true", "-cp", str(cls), main_cls],
                    capture_output=True, text=True,
                )
                self.assertEqual(t.returncode, 0, t.stderr + t.stdout)
                self.assertIn(marker, t.stdout)


if __name__ == "__main__":
    unittest.main()
