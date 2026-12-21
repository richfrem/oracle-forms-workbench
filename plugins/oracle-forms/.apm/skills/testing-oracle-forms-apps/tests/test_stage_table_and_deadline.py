import io, json, os, sys, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import check_stage_decision_table as st
import run_with_deadline as rd


def table(observed, source="BR-1"):
    return {"stages": ["A", "B", "C"], "rules": [{"id": "R1", "source": source, "when": {"f": "x"}, "expect": {"A": "done", "B": "current"}}],
            "cases": [{"name": "c", "facts": {"f": "x"}, "observed": observed}]}


class T(unittest.TestCase):
    def test_pass(self):
        self.assertEqual(st.check(table({"A": "done", "B": "current", "C": "todo"})), [])

    def test_rule_without_source_fails(self):
        self.assertTrue(any("no source" in e for e in st.check(table({"A": "done", "B": "current", "C": "todo"}, source=""))))

    def test_two_current_stages_fail(self):  # the court-bar shape: two current stages
        e = st.check(table({"A": "done", "B": "current", "C": "current"}))
        self.assertTrue(any("more than one current" in x for x in e))

    def test_rule_mismatch_and_done_after_todo(self):
        e = st.check(table({"A": "todo", "B": "current", "C": "done"}))
        self.assertTrue(any("expects A=done" in x for x in e))
        self.assertTrue(any("done after a todo" in x for x in e))

    def test_skipped_is_allowed_and_unknown_is_not_todo(self):
        self.assertEqual(st.check({"stages": ["A", "B"], "rules": [], "cases": [{"name": "c", "observed": {"A": "skipped", "B": "current"}}]}), [])

    def test_deadline_kills_and_returns_124(self):
        out = io.StringIO()
        code = rd.run(1.5, 0, [sys.executable, "-c", "import time;print('x',flush=True);time.sleep(30)"], out)
        self.assertEqual(code, 124)
        self.assertIn("TERMINATING", out.getvalue())

    def test_stall_returns_125_and_progress_is_streamed(self):
        out = io.StringIO()
        code = rd.run(30, 1.5, [sys.executable, "-c", "import time;print('first',flush=True);time.sleep(30)"], out)
        self.assertEqual(code, 125)
        self.assertIn("] first", out.getvalue())

    def test_normal_exit_code_passthrough(self):
        out = io.StringIO()
        self.assertEqual(rd.run(10, 0, [sys.executable, "-c", "print('ok')"], out), 0)


if __name__ == "__main__":
    unittest.main()
