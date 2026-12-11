import csv
import json
import tempfile
import unittest
from pathlib import Path

from sco_refresh import refresh


class TESTRefresh(unittest.TestCase):
    key = b"TEST-only synthetic key for refresh tests"

    def setUp(self):
        from unittest.mock import patch
        gate_patch=patch('hygiene_gate.require_operational_data')
        gate_patch.start();self.addCleanup(gate_patch.stop) # disposable synthetic fixtures only
        self.tmp = tempfile.TemporaryDirectory(prefix="TEST-refresh-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def rows(self, values):
        path = self.root / "TEST-listings.csv"
        with path.open("w", newline="") as out:
            w = csv.writer(out)
            w.writerow(["PROPERTY_ID", "CURRENT_CASH_BALANCE", "OWNER_NAME"])
            w.writerows(values)
        return path

    def test_TEST_first_diff_repeat_and_private_output(self):
        original = [(1, 500, "TEST Alpha"), (1, 500, "TEST Alias"), (2, 501, "TEST Bravo"),
                    (3, 502, "TEST Charlie"), (4, 503, "TEST Delta")]
        before, after = self.root / "before", self.root / "after"
        first = refresh(self.rows(original), None, before, self.key)
        self.assertEqual(("baseline", 4, "unknown"), (first["mode"], first["listings"], first["new"]))
        current = [("001", 500, "TEST Alpha"), (2, 505, "TEST Bravo"), (4, 503, "TEST Delta"),
                   (5, 600, "TEST Echo"), (5, 600, "TEST Echo")]
        report = refresh(self.rows(current), before, after, self.key)
        self.assertEqual((1, 2, 1), tuple(report[k] for k in ("new", "changed", "removed")))
        repeated = refresh(self.rows(current[::-1]), after, self.root / "again", self.key)
        self.assertEqual((0, 0, 0), tuple(repeated[k] for k in ("new", "changed", "removed")))
        self.assertNotIn(b"TEST Echo", after.read_bytes())
        self.assertNotIn("TEST Echo", json.dumps(report))

    def test_TEST_failed_input_does_not_replace_baseline(self):
        old, out = self.root / "old", self.root / "new"
        archive = self.rows([(1, 500, "TEST Alpha")])
        refresh(archive, None, old, self.key)
        original = old.read_bytes()
        with self.assertRaises(ValueError):
            refresh(archive, old, out, self.key[::-1])
        for records in ([], [("TEST-bad-ID", 800, "TEST Bravo")], [(2, 700)]):
            with self.assertRaises(ValueError):
                refresh(self.rows(records), old, out, self.key)
            self.assertFalse(out.exists())
            self.assertEqual(original, old.read_bytes())


if __name__ == "__main__":
    unittest.main()
