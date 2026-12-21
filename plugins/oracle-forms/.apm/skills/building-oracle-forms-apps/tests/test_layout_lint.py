import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

S = Path(__file__).resolve().parents[1] / "scripts" / "layout_lint.py"
NS = 'xmlns="http://xmlns.oracle.com/Forms"'


def xml(btn_w=100, label="Refresh", color="", x=10):
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<Module {NS}><FormModule Name="F">
 <Canvas Name="C" CanvasType="Content" Width="800" Height="400" {color}/>
 <Block Name="CTL" DatabaseBlock="false">
  <Item Name="B1" ItemType="Push Button" Label="{label}" CanvasName="C" XPosition="{x}" YPosition="10" Width="{btn_w}"/>
  <Item Name="BREADCRUMB" ItemType="Display Item" CanvasName="C" XPosition="10" YPosition="40" Width="100" InitializeValue="x"/>
 </Block></FormModule></Module>'''


def run(text, *flags):
    with tempfile.TemporaryDirectory() as t:
        p = Path(t) / "f_fmb.xml"
        p.write_text(text)
        r = subprocess.run([sys.executable, str(S), *flags, str(p)], capture_output=True, text=True)
        return r.returncode, r.stdout


class LayoutLint(unittest.TestCase):
    def test_clean(self):
        self.assertEqual(run(xml())[0], 0)

    def test_narrow_button(self):
        code, out = run(xml(btn_w=40))
        self.assertEqual(code, 1)
        self.assertIn("B1", out)

    def test_metric_scale_is_stricter(self):
        # ceil(7.7*7+24)=78 passes at 80; at 1.3 the need is 94
        self.assertEqual(run(xml(btn_w=80))[0], 0)
        self.assertEqual(run(xml(btn_w=80), "--metric-scale", "1.3")[0], 1)

    def test_width_clipping_and_black_colour(self):
        self.assertEqual(run(xml(x=1250), "--width", "1272")[0], 1)
        self.assertEqual(run(xml(color='BackColor="r50g50b50"'))[0], 1)

    def test_required_heading(self):
        self.assertEqual(run(xml(), "--headings", "BREADCRUMB")[0], 0)
        self.assertEqual(run(xml(), "--headings", "SCREEN_TITLE")[0], 1)

    def test_usage(self):
        r = subprocess.run([sys.executable, str(S)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
