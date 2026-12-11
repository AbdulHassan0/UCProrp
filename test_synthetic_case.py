import mailbox
import tempfile
import unittest
from pathlib import Path

from synthetic_case import run_test_case


class TESTCaliforniaPipeline(unittest.TestCase):
    def test_TEST_listing_to_paid_invoice(self):
        events = []
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory)/"TEST.sqlite3"
            def capture(step, data):
                events.append((step, data))
            counts = run_test_case(database, capture)
            self.assertEqual(run_test_case(database, capture), counts)
            outbox=mailbox.Maildir(Path(directory)/"TEST-private-ledger"/"TEST-delivery",create=False)
            self.assertEqual(len(outbox),1)
            self.assertEqual(next(iter(outbox.values()))["Subject"],"TEST requested information")
        self.assertEqual(len({data["idempotency_key"] for _, data in events}), 4)
        self.assertEqual(counts["completed"], 1)
        self.assertEqual([step for step,_ in events], ["outreach","agreement","claim_submission","invoice"])
        self.assertTrue(all(data["label"] == "TEST" for _,data in events))
        self.assertTrue(events[0][1]["approved"])
        self.assertEqual(events[-1][1]["payment"]["status"], "paid")
        self.assertEqual(events[-1][1]["fee_cents"], 25000)
