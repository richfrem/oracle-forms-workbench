#!/usr/bin/env python3
"""Tests for tests/synthetic_docs.py (WO-7C). Stdlib unittest only.

Run from the justiceflow folder:  python3 tests/test_synthetic_docs.py
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import synthetic_docs as sd  # noqa: E402


class SyntheticDocsTests(unittest.TestCase):

    def test_same_seed_gives_identical_bytes(self):
        for kind in sd.KINDS:
            first = sd.make_document(kind, 42, 7)
            second = sd.make_document(kind, 42, 7)
            self.assertEqual(first["bytes"], second["bytes"], kind)
            self.assertEqual(first["sha256"], second["sha256"], kind)

    def test_different_seed_gives_different_bytes(self):
        for kind in sd.KINDS:
            a = sd.make_document(kind, 1, 1)
            b = sd.make_document(kind, 2, 1)
            self.assertNotEqual(a["bytes"], b["bytes"], kind)

    def test_correct_hash_passes(self):
        for kind in sd.KINDS:
            doc = sd.make_document(kind, 3, 0)
            self.assertTrue(sd.verify_document(doc["bytes"], doc["sha256"], doc["length"]), kind)

    def test_wrong_hash_fails(self):
        doc = sd.make_document("court_order", 3, 0)
        self.assertFalse(sd.verify_document(doc["bytes"], "0" * 64, doc["length"]))
        self.assertFalse(sd.verify_document(doc["bytes"], doc["sha256"], doc["length"] + 1))

    def test_flipped_byte_fails(self):
        doc = sd.make_document("witness_statement", 5, 2)
        corrupted = bytearray(doc["bytes"])
        corrupted[len(corrupted) // 2] ^= 0x01
        self.assertFalse(sd.verify_document(bytes(corrupted), doc["sha256"], doc["length"]))

    def test_xref_is_valid(self):
        for kind in sd.KINDS:
            for ordinal in range(3):
                doc = sd.make_document(kind, 11, ordinal)
                self.assertEqual(sd.validate_pdf(doc["bytes"]), [], (kind, ordinal))

    def test_validator_detects_bad_xref_offset(self):
        doc = sd.make_document("police_report", 11, 0)
        data = doc["bytes"]
        # Shift the xref offset recorded for object 1 by one byte.
        first_entry = data.find(b"0000000000 65535 f \n") + 20
        self.assertGreaterEqual(first_entry, 20)
        entry = data[first_entry:first_entry + 20]
        off = int(entry[:10])
        bad_entry = ("%010d" % (off + 1)).encode("ascii") + entry[10:]
        broken = data[:first_entry] + bad_entry + data[first_entry + 20:]
        self.assertTrue(sd.validate_pdf(broken))

    def test_size_over_1500_bytes(self):
        for kind in sd.KINDS:
            for ordinal in range(4):
                doc = sd.make_document(kind, 9, ordinal)
                self.assertGreater(doc["length"], 1500, (kind, ordinal))
                self.assertEqual(doc["length"], len(doc["bytes"]))

    def test_ascii_only(self):
        for kind in sd.KINDS:
            for seed in (0, 1, 99999):
                data = sd.make_document(kind, seed, 4)["bytes"]
                data.decode("ascii")  # raises if any byte is non-ASCII

    def test_pages_in_range_and_match_page_tree(self):
        for kind in sd.KINDS:
            for ordinal in range(5):
                doc = sd.make_document(kind, 21, ordinal)
                self.assertGreaterEqual(doc["pages"], 1)
                self.assertLessEqual(doc["pages"], 6)
                self.assertEqual(sd.page_count(doc["bytes"]), doc["pages"], (kind, ordinal))

    def test_footer_marks_fictional_record(self):
        doc = sd.make_document("disclosure_index", 8, 8)
        self.assertIn(b"FICTIONAL DEMONSTRATION RECORD", doc["bytes"])
        self.assertIn(("PAGE %d OF %d" % (doc["pages"], doc["pages"])).encode("ascii"), doc["bytes"])

    def test_unknown_kind_rejected(self):
        with self.assertRaises(ValueError):
            sd.make_document("not_a_kind", 1, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
