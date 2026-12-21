import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

S = Path(__file__).resolve().parents[1] / "scripts" / "display_env.py"


def run(*a):
    r = subprocess.run([sys.executable, str(S), *map(str, a)], capture_output=True, text=True)
    return r.returncode, r.stdout


class DisplayEnv(unittest.TestCase):
    def test_record_and_compare(self):
        with tempfile.TemporaryDirectory() as t:
            h, d = Path(t, "h.json"), Path(t, "d.json")
            self.assertEqual(run("record", "--kind", "headless", "--screen", "1280x800x24", "--window", "1280x800", "--out", h)[0], 0)
            self.assertEqual(run("record", "--kind", "desktop", "--window", "1280x800", "--out", d)[0], 0)
            code, out = run("compare", h, d)
            self.assertEqual(code, 1)
            self.assertIn("NOT COMPARABLE", out)
            self.assertEqual(run("compare", h, h)[0], 0)

    def test_requires_kind(self):
        self.assertEqual(run("record", "--out", "x")[0], 2)


if __name__ == "__main__":
    unittest.main()
