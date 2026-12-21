import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_patch_ownership as cpo  # noqa: E402


def run(files, *extra):
    with tempfile.TemporaryDirectory() as t:
        for n, body in files.items():
            Path(t, n).write_text(body)
        return cpo.main(["--dir", t, *extra])


A = "-- OWNS: order_pkg\nCREATE OR REPLACE PACKAGE BODY app.order_pkg AS\n PROCEDURE hand_off IS BEGIN NULL; END;\nEND;\n/\n"


class PatchOwnership(unittest.TestCase):
    def test_clean_set_passes(self):
        self.assertEqual(run({"01_a.sql": A, "02_b.sql": "-- OWNS: t1\nCREATE TABLE t1 (id NUMBER);\n"}), 0)

    def test_stale_package_body_fails(self):
        stale = "-- OWNS: x_pkg\nCREATE OR REPLACE PACKAGE BODY order_pkg AS\nEND;\n"
        self.assertEqual(run({"01_a.sql": A, "17_stale.sql": stale}), 1)

    def test_unowned_object_fails(self):
        self.assertEqual(run({"01_a.sql": A + "CREATE VIEW v_orders AS SELECT 1 FROM dual;\n"}), 1)

    def test_owns_never_created_fails(self):
        self.assertEqual(run({"01_a.sql": "-- OWNS: ghost\nSELECT 1 FROM dual;\n"}), 1)

    def test_duplicate_ownership_fails_unless_superseded(self):
        self.assertEqual(run({"01_a.sql": A, "02_b.sql": A}), 1)
        self.assertEqual(run({"01_a.sql": A, "02_b.sql": "-- SUPERSEDES: 01_a.sql\n" + A}), 0)

    def test_missing_header_warns_or_fails_strict(self):
        f = {"01_a.sql": "CREATE TABLE t1 (id NUMBER);\n"}
        self.assertEqual(run(f), 0)
        self.assertEqual(run(f, "--strict"), 1)

    def test_create_in_comment_or_string_ignored(self):
        body = "-- OWNS: t1\n-- CREATE TABLE other (x NUMBER);\nCREATE TABLE t1 (c VARCHAR2(30) DEFAULT 'CREATE TABLE y (a)');\n"
        self.assertEqual(run({"01_a.sql": body}), 0)

    def test_marker_must_be_in_last_owner(self):
        newer = A
        older = A.replace("hand_off", "old_name")
        files = {"01_a.sql": newer, "02_b.sql": "-- SUPERSEDES: 01_a.sql\n" + older}
        self.assertEqual(run(files, "--marker", r"ORDER_PKG:PROCEDURE\s+hand_off"), 1)
        self.assertEqual(run({"01_a.sql": newer}, "--marker", r"ORDER_PKG:PROCEDURE\s+hand_off"), 0)


if __name__ == "__main__":
    unittest.main()
