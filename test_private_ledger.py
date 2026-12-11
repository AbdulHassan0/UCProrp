import concurrent.futures
from pathlib import Path
import tempfile
import threading
import unittest

from private_ledger import PendingOperation, PrivateLedger, REPO, STEPS


class PrivateLedgerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="TEST-ledger-")
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.ledger = PrivateLedger(self.directory)
        self.case = self.ledger.enroll("TEST-100", "TEST Example Owner")["case_key"]

    def test_property_only_and_owner_only_duplicates(self):
        duplicate = self.ledger.enroll("test-100", "TEST Different Owner")
        self.assertTrue(duplicate["duplicate_property"])
        self.assertFalse(duplicate["duplicate_owner"])
        self.assertIsNone(duplicate["case_key"])
        duplicate = self.ledger.enroll("TEST-200", "  TEST  Example   OWNER  ")
        self.assertTrue(duplicate["duplicate_owner"])
        self.assertFalse(duplicate["duplicate_property"])
        self.assertIsNone(duplicate["case_key"])
        retried = self.ledger.enroll("TEST-100", "TEST Example Owner")
        self.assertTrue(retried["existing"])
        self.assertEqual(self.case, retried["case_key"])

    def test_numerical_property_alias(self):
        first = self.ledger.enroll("000123", "TEST Numeric Owner")
        retry = self.ledger.enroll("123", "TEST Numeric Owner")
        self.assertEqual(first["case_key"], retry["case_key"])

    def test_all_outbound_steps_once_even_after_restart(self):
        invocations = []
        for step in STEPS:
            first = self.ledger.dispatch(self.case, step, {"label": "TEST"}, invocations.append)
            again = PrivateLedger(self.directory).dispatch(self.case, step, {"label": "TEST"}, invocations.append)
            self.assertEqual(first, again)
            self.assertEqual(invocations.count(first["idempotency_key"]), 1)
            with self.assertRaisesRegex(ValueError, "Conflicting payload"):
                self.ledger.dispatch(self.case, step, {"label": "TEST changed"}, invocations.append)
        self.assertEqual(len(set(invocations)), 4)

    def test_concurrent_reservation(self):
        entered = threading.Event()
        release = threading.Event()
        def hold(key):
            entered.set()
            self.assertTrue(release.wait(3))
        with concurrent.futures.ThreadPoolExecutor() as pool:
            operation = pool.submit(self.ledger.dispatch, self.case, "outreach", "TEST", hold)
            try:
                self.assertTrue(entered.wait(3))
                with self.assertRaises(PendingOperation):
                    self.ledger.dispatch(self.case, "outreach", "TEST", self.fail)
            finally:
                release.set()
            self.assertTrue(operation.result()["completed"])

    def test_unknown_delivery_outcome_blocks_resend(self):
        def ambiguous(key):
            raise TimeoutError("TEST uncertain acknowledgement")
        with self.assertRaises(TimeoutError):
            self.ledger.dispatch(self.case, "invoice", "TEST", ambiguous)
        with self.assertRaises(PendingOperation):
            PrivateLedger(self.directory).dispatch(self.case, "invoice", "TEST", self.fail)

    def test_keeps_identity_and_payload_out_of_ledger(self):
        self.ledger.record_step(self.case, "agreement", "TEST classified payload")
        database = self.ledger.database.read_bytes()
        for value in [b"TEST-100", b"TEST Example Owner", b"TEST classified payload", self.ledger.secret]:
            self.assertNotIn(value, database)

    def test_wrong_or_missing_key_and_repo_storage(self):
        with self.assertRaises(ValueError):
            PrivateLedger(REPO / "private_data")
        key = self.directory / "ledger.key"
        key.write_bytes(b"x" * 32)
        with self.assertRaisesRegex(ValueError, "matching ledger"):
            PrivateLedger(self.directory)
        key.unlink()
        with self.assertRaisesRegex(ValueError, "matching ledger"):
            PrivateLedger(self.directory)
