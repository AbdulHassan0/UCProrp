import json, unittest
from pathlib import Path

class ExistingScoreAuditTests(unittest.TestCase):
    def test_aggregate_reconciliation(self):
        root=Path(__file__).parent
        v1=json.loads((root/"california-readiness.json").read_text())
        v2=json.loads((root/"california-readiness-v2.json").read_text())
        self.assertEqual(v1["rows_scanned"],v2["rows_scanned"])
        self.assertEqual(v1["unique_properties"],v2["unique_ids"])
        for report, count in ((v1,v1["unique_properties"]),(v2,v2["scored_ids"])):
            self.assertEqual(sum(g["count"] for g in report["groups"]),count)
            self.assertIsNone(report["snapshot_date"])
            self.assertEqual(report["owner_records_exported"],0)
        self.assertEqual(v2["scored_ids"]+v2["conflicting_ids"],v2["unique_ids"])
        self.assertEqual(sum(g["cash_cents"] for g in v1["groups"]),954985791535)
        self.assertEqual(sum(g["cash_cents"] for g in v2["groups"]),954977423303)
        self.assertEqual(v1["groups"][10]["count"]-v2["groups"][10]["count"],1523997)
