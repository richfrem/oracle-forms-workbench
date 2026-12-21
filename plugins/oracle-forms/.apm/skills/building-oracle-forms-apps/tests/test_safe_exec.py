import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

S = Path(__file__).resolve().parents[1] / "scripts" / "safe_exec.py"


def run(*a, stdin=None):
    r = subprocess.run([sys.executable, str(S), *map(str, a)], capture_output=True, text=True, input=stdin)
    return r.returncode, r.stdout + r.stderr


class SafeExec(unittest.TestCase):
    def test_lint_flags_each_pattern(self):
        bad = ['rm -rf "$S"/*', "rm -rf /", 'rm -rf "$DIR"', "printenv", "env | sort", "cat .env",
               'echo "$JFLOW_TEST_PASSWORD"', "sqlplus scott/tiger1@db:1521/x", "tool --password hunter22",
               "build.sh | tail -5"]
        for c in bad:
            code, out = run("lint", "--command", c)
            self.assertEqual(code, 1, c + " -> " + out)

    def test_lint_passes_safe_commands(self):
        for c in ['ls "$S"', 'python3 safe_exec.py rm --root "$S" "$S/a"', "git status", "/opt/homebrew/Cellar/python@3.14/3.14.0/bin/python3 x.py", "grep -n foo file.txt"]:
            self.assertEqual(run("lint", "--command", c)[0], 0, c)

    def test_pipefail_script_allows_pipe(self):
        with tempfile.TemporaryDirectory() as t:
            a = Path(t) / "a.sh"
            a.write_text("set -o pipefail\nbuild | tee log\n")
            b = Path(t) / "b.sh"
            b.write_text("build | tee log\n")
            self.assertEqual(run("lint", a)[0], 0)
            self.assertEqual(run("lint", b)[0], 1)

    def test_rm_refuses_outside_wildcard_root_and_symlink(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t, "root").resolve()
            root.mkdir()
            outside = Path(t, "outside").resolve()
            outside.mkdir()
            (root / "ok.txt").write_text("x")
            (root / "link").symlink_to(outside)
            self.assertEqual(run("rm", "--root", root, root / "ok.txt")[0], 0)
            self.assertFalse((root / "ok.txt").exists())
            self.assertEqual(run("rm", "--root", root, outside)[0], 1)
            self.assertEqual(run("rm", "--root", root, root)[0], 1)
            self.assertEqual(run("rm", "--root", root, str(root) + "/*")[0], 1)
            self.assertEqual(run("rm", "--root", root, root / "link")[0], 1)
            self.assertTrue(outside.exists())

    def test_rm_refuses_home_as_root(self):
        self.assertEqual(run("rm", "--root", Path.home(), Path.home() / "x")[0], 2)

    def test_hook_blocks_and_allows(self):
        blk = json.dumps({"tool_name": "Bash", "tool_input": {"command": "cat .env"}})
        okc = json.dumps({"tool_name": "Bash", "tool_input": {"command": "ls"}})
        self.assertEqual(run("hook", stdin=blk)[0], 2)
        self.assertEqual(run("hook", stdin=okc)[0], 0)


if __name__ == "__main__":
    unittest.main()
