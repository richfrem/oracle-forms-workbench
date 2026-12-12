#!/usr/bin/env python3
"""
test_interview.py (unit tests)
=====================================

Purpose:
    Proves the interview tree and its scripts: the tree is valid, the diagram matches it, every one of the six
    cases reaches the end, answers land in app.json, an interview resumes, a required answer cannot be skipped,
    owner time is recorded, and broken trees are caught.

Layer: Tooling / Skill Test (building-oracle-forms-apps)

Usage Examples:
    python3 -m unittest discover -s plugins/oracle-forms/.apm/skills/building-oracle-forms-apps/tests -v
"""

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
ASSETS = Path(__file__).resolve().parent.parent / "assets"
sys.path.insert(0, str(SCRIPTS))
import interview_state as ist  # noqa: E402
import render_tree_mmd as rmd  # noqa: E402

CASES = ["new_app", "new_form", "change_app", "change_form", "document_app", "document_form"]


def py(script, *args):
    p = subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)], capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def drive(app_dir, case, picks=None, stop_after=None):
    """Answer every question the tree asks; return the ids asked in order."""
    picks, asked = picks or {}, []
    while True:
        code, out = py("interview_state.py", "next", "--app-dir", app_dir, "--count", 3)
        assert code == 0, out
        data = json.loads(out)
        if data["done"] and not data["questions"]:
            return asked
        for q in data["questions"]:
            value = case if q["id"] == "entry" else picks.get(q["id"]) or (
                q["options"][0] if q["type"] in ("choice", "yesno") else ("line one\nline two" if q["type"] == "list" else "an answer"))
            code, out = py("interview_state.py", "answer", "--app-dir", app_dir, "--node", q["id"], "--value", value)
            assert code == 0, out
            asked.append(q["id"])
            if stop_after and q["id"] == stop_after:
                return asked


class TreeTests(unittest.TestCase):
    def test_committed_tree_is_valid(self):
        self.assertEqual(ist.validate_tree(ist.load_tree()), [])

    def test_committed_diagram_matches_the_tree(self):
        self.assertEqual(py("render_tree_mmd.py", "--out", ASSETS / "interview-tree.mmd", "--check")[0], 0)

    def test_hand_edited_diagram_is_detected(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "t.mmd"
            f.write_text(rmd.render(ist.load_tree()) + "    x --> y\n")
            self.assertEqual(py("render_tree_mmd.py", "--out", f, "--check")[0], 1)

    def test_diagram_is_deterministic(self):
        t = ist.load_tree()
        self.assertEqual(rmd.render(t), rmd.render(copy.deepcopy(t)))

    def test_broken_trees_are_caught(self):
        base = ist.load_tree()
        cases = {}
        t = copy.deepcopy(base); t["nodes"][1]["next"] = "nowhere"; cases["dangling next"] = (t, "does not exist")
        t = copy.deepcopy(base); t["nodes"].insert(1, {"id": "orphan", "kind": "question", "text": "?", "answer": {"type": "text"}, "sets": "x", "next": "summary"}); cases["unreachable"] = (t, "unreachable")
        t = copy.deepcopy(base); nodes = {n["id"]: n for n in t["nodes"]}; nodes["n_title"]["next"] = "n_purpose"; cases["cycle"] = (t, "cycle")
        t = copy.deepcopy(base); del t["nodes"][1]["sets"]; cases["missing sets"] = (t, "needs 'sets'")
        t = copy.deepcopy(base); t["nodes"][0]["next"]["by_answer"].pop("new_app"); cases["branch keys"] = (t, "by_answer keys")
        t = copy.deepcopy(base); t["nodes"][1]["answer"]["type"] = "nope"; cases["answer type"] = (t, "answer type")
        for name, (tree, needle) in cases.items():
            with self.subTest(name):
                self.assertTrue(any(needle in p for p in ist.validate_tree(tree)), ist.validate_tree(tree))


class InterviewTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.app = Path(self._tmp.name) / "demo"

    def tearDown(self):
        self._tmp.cleanup()

    def test_every_case_reaches_the_end_and_sets_acceptance_criteria(self):
        for case in CASES:
            with self.subTest(case):
                app = Path(self._tmp.name) / case
                asked = drive(app, case)
                data = json.loads((app / "app.json").read_text())
                self.assertEqual(data["interview"]["case"], case)
                self.assertIn("acceptance_criteria", data, "every case confirms acceptance criteria")
                self.assertEqual(json.loads(py("interview_state.py", "status", "--app-dir", app)[1])["done"], True)
                self.assertEqual(asked[0], "entry")

    def test_new_app_path_asks_about_data_but_documenting_does_not(self):
        self.assertIn("n_data", drive(Path(self._tmp.name) / "a", "new_app"))
        self.assertNotIn("n_data", drive(Path(self._tmp.name) / "b", "document_app"))
        self.assertIn("d_source", drive(Path(self._tmp.name) / "c", "document_form"))
        self.assertIn("c_goal", drive(Path(self._tmp.name) / "d", "change_form"))

    def test_documents_branch_asks_for_the_list_only_when_there_are_documents(self):
        yes = drive(Path(self._tmp.name) / "y", "new_app", picks={"n_docs": "yes"})
        no = drive(Path(self._tmp.name) / "n", "new_app", picks={"n_docs": "no"})
        self.assertIn("n_docs_list", yes)
        self.assertNotIn("n_docs_list", no)

    def test_answers_are_copied_into_app_json(self):
        drive(self.app, "new_app", picks={"n_users": "Clerk: enters\nManager: approves"})
        data = json.loads((self.app / "app.json").read_text())
        self.assertEqual(data["roles"], ["Clerk: enters", "Manager: approves"])
        self.assertEqual(data["data"]["source"], "synthetic")

    def test_interview_resumes_from_saved_state(self):
        drive(self.app, "new_app", stop_after="n_lifecycle")
        status = json.loads(py("interview_state.py", "status", "--app-dir", self.app)[1])
        self.assertFalse(status["done"])
        self.assertEqual(status["next"], "n_walkthrough")
        rest = drive(self.app, "new_app")
        self.assertEqual(rest[0], "n_walkthrough")
        self.assertIn("n_existing", rest)
        self.assertNotIn("entry", rest)

    def test_new_questions_surface_dual_roles_existing_data_and_the_walkthrough(self):
        asked = drive(Path(self._tmp.name) / "q", "new_app")
        for node in ("n_code", "n_dual_roles", "n_walkthrough", "n_existing"):
            self.assertIn(node, asked)

    def test_extracted_answers_are_listed_until_the_requestor_answers(self):
        py("interview_state.py", "next", "--app-dir", self.app, "--count", "1")
        py("interview_state.py", "answer", "--app-dir", self.app, "--node", "entry", "--value", "new_app", "--extracted")
        data = json.loads((self.app / "app.json").read_text())
        self.assertIn("entry", data["interview"]["extracted"])
        py("interview_state.py", "answer", "--app-dir", self.app, "--node", "entry", "--value", "new_app")
        self.assertNotIn("entry", json.loads((self.app / "app.json").read_text())["interview"]["extracted"])

    def test_next_returns_at_most_the_count_and_stops_at_a_branch(self):
        out = json.loads(py("interview_state.py", "next", "--app-dir", self.app, "--count", 5)[1])
        self.assertEqual([q["id"] for q in out["questions"]], ["entry"])

    def test_a_question_cannot_be_skipped_or_answered_with_nothing(self):
        py("interview_state.py", "next", "--app-dir", self.app)
        self.assertEqual(py("interview_state.py", "answer", "--app-dir", self.app, "--node", "entry")[0], 1)
        self.assertEqual(py("interview_state.py", "answer", "--app-dir", self.app, "--node", "entry", "--value", "  ")[0], 1)

    def test_invalid_choice_and_off_path_answers_are_refused(self):
        self.assertEqual(py("interview_state.py", "answer", "--app-dir", self.app, "--node", "entry", "--value", "bogus")[0], 1)
        self.assertEqual(py("interview_state.py", "answer", "--app-dir", self.app, "--node", "n_data", "--value", "csv")[0], 1)
        self.assertEqual(py("interview_state.py", "answer", "--app-dir", self.app, "--node", "nope", "--value", "x")[0], 2)

    def test_owner_time_is_the_gap_between_asking_and_answering(self):
        py("interview_state.py", "next", "--app-dir", self.app)
        f = self.app / "app.json"
        data = json.loads(f.read_text())
        data["interview"]["asked"]["entry"] -= 42
        f.write_text(json.dumps(data))
        py("interview_state.py", "answer", "--app-dir", self.app, "--node", "entry", "--value", "new_app")
        status = json.loads(py("interview_state.py", "status", "--app-dir", self.app)[1])
        self.assertGreaterEqual(status["owner_seconds"], 42)
        self.assertLess(status["owner_seconds"], 60)


if __name__ == "__main__":
    unittest.main()
