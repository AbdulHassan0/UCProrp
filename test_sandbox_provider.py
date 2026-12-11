import sqlite3
import tempfile
import unittest
from email.message import EmailMessage

from private_ledger import PrivateLedger
from sandbox_provider import SandboxProvider


class TESTProvider(unittest.TestCase):
    def test_send_sync_and_persistent_suppression(self):
        for response in ("TEST opt-out","TEST bounce","TEST reply"):
            with self.subTest(response=response), tempfile.TemporaryDirectory() as directory:
                ledger=PrivateLedger(directory)
                provider=SandboxProvider(ledger)
                case=ledger.enroll("TEST-1","TEST One")["case_key"]
                target="finance@test-one.example"
                for _ in range(2):
                    provider.send(case,target,"TEST approved")
                self.assertEqual(len(provider.outbox),1)
                msg=EmailMessage()
                msg["From"]="postmaster@test-procovery.example" if response=="TEST bounce" else target
                msg["In-Reply-To"]=next(iter(provider.outbox.values()))["Message-ID"]
                msg["Message-ID"]="<TEST-response@test-one.example>"
                msg.set_content(response)
                provider.inbox.add(msg)
                provider.sync()
                with sqlite3.connect(provider.db) as c:
                    self.assertEqual(c.execute("SELECT kind FROM events").fetchone()[0],response[5:])
                another=ledger.enroll("TEST-2","TEST Two")["case_key"]
                if response!="TEST reply":
                    with self.assertRaisesRegex(ValueError,"suppressed"):
                        SandboxProvider(ledger).send(another,target,"TEST approved")
                    self.assertEqual(len(provider.outbox),1)
