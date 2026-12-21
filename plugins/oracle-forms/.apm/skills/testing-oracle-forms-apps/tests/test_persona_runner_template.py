"""Unit tests for assets/persona_runner_template.py (unittest, stdlib only)."""
import contextlib
import importlib.util
import io
import json
import os
import tempfile
import unittest
import unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = importlib.util.spec_from_file_location(
    "persona_runner_template", os.path.join(HERE, "..", "assets", "persona_runner_template.py"))
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)

SECRET = "s3cr3t-FAKE-value-12345"


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        env = {"PERSONA_LOG_DIR": self.tmp.name, "PERSONA_CALL_BUDGET": "2",
               "PERSONA_CRED_KEYS": "FAKE_PW", "FAKE_PW": SECRET}
        patcher = unittest.mock.patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.orig = dict(runner.COMMANDS)
        runner.COMMANDS["echo_secret"] = (
            lambda a: "pw is " + runner.get_credentials()["FAKE_PW"], 0, 0)
        runner.COMMANDS["hello"] = (lambda a: "hi", 0, 0)
        self.addCleanup(lambda: (runner.COMMANDS.clear(), runner.COMMANDS.update(self.orig)))

    def call(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = runner.run(list(argv))
        return code, out.getvalue() + err.getvalue()

    def log_text(self):
        with open(os.path.join(self.tmp.name, runner.LOG_NAME)) as fh:
            return fh.read()

    def test_unknown_command_refused(self):
        code, _ = self.call("rm")
        self.assertEqual(code, 2)
        self.assertIn('"status": "refused"', self.log_text())

    def test_budget_enforced(self):
        self.assertEqual(self.call("hello")[0], 0)
        self.assertEqual(self.call("hello")[0], 0)
        self.assertEqual(self.call("hello")[0], 3)

    def test_log_line_written(self):
        self.call("hello")
        rec = json.loads(self.log_text().splitlines()[0])
        self.assertEqual((rec["command"], rec["status"]), ("hello", "ok"))

    def test_credentials_never_in_output_or_log(self):
        code, text = self.call("echo_secret")
        self.assertEqual(code, 0)
        self.assertNotIn(SECRET, text)
        self.assertNotIn(SECRET, self.log_text())

    def test_placeholder_reports_not_implemented(self):
        self.assertEqual(self.call("list_records")[0], 4)

    def test_bad_argument_refused(self):
        self.assertEqual(self.call("show_record", "a;rm -rf")[0], 2)

    def test_operation_must_be_approved_for_persona(self):
        runner.PERSONA_OPERATIONS = {"police": {"account_key": "K", "roles": ["POLICE"], "operations": ["hello"]}}
        self.addCleanup(lambda: setattr(runner, "PERSONA_OPERATIONS", {}))
        code, _ = self.call("--persona", "police", "hello")
        self.assertEqual(code, 0)
        code, _ = self.call("--persona", "police", "list_records")
        self.assertEqual(code, 2)
        code, _ = self.call("--persona", "crown", "hello")
        self.assertEqual(code, 2)
        self.assertIn("operation not approved", self.log_text())


if __name__ == "__main__":
    import unittest.mock  # noqa: F401
    unittest.main()
