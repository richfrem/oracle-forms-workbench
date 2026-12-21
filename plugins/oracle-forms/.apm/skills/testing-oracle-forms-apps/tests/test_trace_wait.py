"""Unit tests for scripts/trace_wait.py (unittest, stdlib only)."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
from trace_wait import IdentityMismatch, TraceCursor, TraceTimeout, assert_identity  # noqa: E402


class TraceWaitTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = os.path.join(self.tmp.name, "trace.log")

    def append(self, text):
        with open(self.path, "a") as fh:
            fh.write(text)

    def test_stale_marker_before_mark_does_not_satisfy(self):
        self.append("SAVED id=1\n")
        cur = TraceCursor(self.path)
        cur.mark()
        with self.assertRaises(TraceTimeout):
            cur.wait_for(r"SAVED id=(\d+)", timeout=0.2)

    def test_new_line_after_mark_satisfies(self):
        self.append("SAVED id=1\n")
        cur = TraceCursor(self.path)
        cur.mark()
        self.append("SAVED id=2\n")
        m = cur.wait_for(r"SAVED id=(\d+)", timeout=1)
        self.assertEqual(m.group(1), "2")

    def test_timeout_none_when_not_raising(self):
        cur = TraceCursor(self.path)
        self.assertIsNone(cur.wait_for("x", timeout=0.1, raise_on_timeout=False))

    def test_wrong_identity_fails(self):
        self.append("SAVED id=7\n")
        cur = TraceCursor(self.path)
        cur.offset = 0
        m = cur.wait_for(r"SAVED id=(\d+)", timeout=1)
        with self.assertRaises(IdentityMismatch):
            assert_identity(m, "8")
        self.assertEqual(assert_identity(m, "7"), "7")

    def test_rotated_file_handled(self):
        self.append("old line one\nold line two\n")
        cur = TraceCursor(self.path)
        with open(self.path, "w") as fh:  # truncate: smaller than offset
            fh.write("NEW ok\n")
        m = cur.wait_for("NEW", timeout=1)
        self.assertTrue(m)
        self.assertTrue(cur.rotated)
        self.assertTrue(cur.events)

    def test_missing_file_then_created(self):
        cur = TraceCursor(self.path)
        self.assertEqual(cur.new_lines(), [])
        self.append("hello\n")
        self.assertEqual(cur.wait_for("hello", timeout=1).group(0), "hello")

    def test_expect_runs_action_and_returns_groups(self):
        self.append("SAVED id=1\n")
        cur = TraceCursor(self.path)
        groups = cur.expect("save", r"SAVED id=(\d+)", timeout=1,
                            action=lambda: self.append("SAVED id=9\n"))
        self.assertEqual(groups, ("9",))
        with self.assertRaises(TraceTimeout):
            cur.expect("noop", r"SAVED id=(\d+)", timeout=0.2, action=lambda: None)

    def test_partial_line_not_consumed(self):
        cur = TraceCursor(self.path)
        self.append("PART")
        self.assertEqual(cur.new_lines(), [])
        self.append("IAL\n")
        self.assertEqual(cur.new_lines(), ["PARTIAL"])


if __name__ == "__main__":
    unittest.main()
