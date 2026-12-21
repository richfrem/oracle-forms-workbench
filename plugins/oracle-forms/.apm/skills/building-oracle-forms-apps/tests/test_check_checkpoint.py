import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_checkpoint as cc  # noqa: E402

GOOD = {
    "events": [{"at": "2026-01-01T00:00Z", "kind": "note", "text": "ui rerun pending"}],
    "current": {"branch": "main", "commit": "abc", "merged": True, "pushed": True,
                "status": "merged and verified", "remote": "pushed to origin",
                "regression": {"db": {"result": "pass", "commit": "abc"},
                               "ui": {"result": "pass", "commit": "abc"}},
                "open_decisions": []},
}


def run(doc, *extra):
    with tempfile.TemporaryDirectory() as t:
        p = Path(t, "c.json")
        p.write_text(json.dumps(doc))
        return cc.main([str(p), *extra])


class Checkpoint(unittest.TestCase):
    def test_consistent_passes_even_with_old_pending_in_events(self):
        self.assertEqual(run(GOOD), 0)

    def test_merged_not_pushed_needs_note(self):
        d = copy.deepcopy(GOOD)
        d["current"]["pushed"] = False
        d["current"]["remote"] = "local only"
        self.assertEqual(run(d), 1)
        d["current"]["note"] = "remote is read-only for this run"
        self.assertEqual(run(d), 0)

    def test_stale_text_fails(self):
        d = copy.deepcopy(GOOD)
        d["current"]["remote"] = "nothing pushed or merged"
        self.assertEqual(run(d), 1)
        d = copy.deepcopy(GOOD)
        d["current"]["status"] = "ui rerun pending"
        self.assertEqual(run(d), 1)

    def test_stale_regression_commit_fails(self):
        d = copy.deepcopy(GOOD)
        d["current"]["regression"]["ui"]["commit"] = "old1"
        self.assertEqual(run(d), 1)

    def test_legacy_is_info_only_unless_strict(self):
        d = {"status": "nothing pushed", "remote": "pending"}
        self.assertEqual(run(d), 0)
        self.assertEqual(run(d, "--strict"), 1)

    def test_missing_current_in_new_format_fails(self):
        self.assertEqual(run({"events": []}), 1)

    def test_bad_file_exit_2(self):
        self.assertEqual(cc.main(["/nonexistent/none.json"]), 2)


if __name__ == "__main__":
    unittest.main()
