"""crop_anchor.py: crops in X,Y order, refuses a flat or out-of-range crop."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))
import crop_anchor  # noqa: E402


def shot(folder: Path) -> Path:
    # 40x20 white image with a dark 10x6 block at x=25..34, y=4..9
    rows = []
    for y in range(20):
        r = bytearray(b"\xff\xff\xff" * 40)
        if 4 <= y < 10:
            r[25 * 3:35 * 3] = b"\x10\x10\x10" * 10
        rows.append(bytes(r))
    p = folder / "s.png"
    crop_anchor.write_png(p, 40, 20, 3, rows)
    return p


def run(*a):
    p = subprocess.run([sys.executable, str(SCRIPTS / "crop_anchor.py"), *map(str, a)], capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


class Crop(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.s = shot(self.d)

    def test_crops_x_then_y(self):
        code, out = run(self.s, 22, 2, 16, 10, self.d / "a.png")
        self.assertEqual(code, 0, out)
        w, h, _, rows = crop_anchor.read_png(self.d / "a.png")
        self.assertEqual((w, h), (16, 10))
        self.assertEqual(bytes(rows[2][3 * 3:3 * 3 + 3]), b"\x10\x10\x10")  # x=25,y=4 is the block's corner

    def test_swapped_xy_lands_on_a_flat_area_and_is_refused(self):
        code, out = run(self.s, 4, 25, 6, 6, self.d / "b.png")   # swapped: y=25 is outside; use an in-range flat area
        self.assertEqual(code, 1, out)
        code, out = run(self.s, 0, 12, 10, 6, self.d / "c.png")
        self.assertEqual(code, 1, out)
        self.assertIn("single colour", out)

    def test_bad_arguments(self):
        self.assertEqual(run(self.s, "a", 1, 2, 3, self.d / "d.png")[0], 2)


if __name__ == "__main__":
    unittest.main()
