import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
S = ROOT / "scripts" / "check_ui_design.py"


def run(*a):
    r = subprocess.run([sys.executable, str(S), *map(str, a)], capture_output=True, text=True)
    return r.returncode, r.stdout


def full():
    c = json.loads((ROOT / "assets" / "ui-design-checklist.json").read_text())
    c.update(screen="S", personas=["Clerk"], task="t", pattern="queue", hierarchy_level="native",
             business_wording_only=True, layout_lint_clean=True, desktop_screenshot="a.png",
             environments_recorded=["h.json", "d.json"], keyboard_path_checked=True)
    c["states"] = {"empty": "e", "denied": "d", "conflict": "c", "loading": "n/a"}
    return c


class UiDesign(unittest.TestCase):
    def go(self, c, *f):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t, "c.json")
            p.write_text(json.dumps(c))
            return run("checklist", p, *f)[0]

    def test_blank_template_fails_every_stage(self):
        blank = json.loads((ROOT / "assets" / "ui-design-checklist.json").read_text())
        for st in ("design", "build", "verify"):
            self.assertEqual(self.go(blank, "--stage", st), 1)

    def test_stages(self):
        c = full()
        self.assertEqual(self.go(c), 0)
        c["desktop_screenshot"] = ""
        self.assertEqual(self.go(c), 1)
        self.assertEqual(self.go(c, "--stage", "build"), 0)

    def test_component_template_blank_fails_filled_passes(self):
        tpl = ROOT / "assets" / "component-decision-template.md"
        self.assertEqual(run("component", tpl)[0], 1)
        with tempfile.TemporaryDirectory() as t:
            p = Path(t, "d.md")
            lines = [f"- **{s}:** x" for s in ["Business usability requirement", "Native Forms alternatives considered",
                     "Existing catalogue components considered", "Expected reuse across applications",
                     "Maintenance and deployment cost", "Native fallback",
                     "Accessibility and keyboard interaction", "Testing and configuration contract"]]
            p.write_text("\n".join(lines) + "\n- **Decision:** reuse side-nav\n")
            self.assertEqual(run("component", p)[0], 0)


if __name__ == "__main__":
    unittest.main()
