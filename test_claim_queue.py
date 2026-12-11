import tempfile,unittest
from pathlib import Path
from pilot_store import PilotStore
from claim_queue import ClaimQueue
class ClaimQueueTests(unittest.TestCase):
    def setUp(self):
        from unittest.mock import patch
        gate_patch=patch('hygiene_gate.require_operational_data')
        gate_patch.start();self.addCleanup(gate_patch.stop) # disposable synthetic fixtures only
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"private.sqlite3"
        self.queue=ClaimQueue(PilotStore(self.path))
    def tearDown(self):self.tmp.cleanup()
    def data(self,ref="10001",**kw):
        return {"property_ref":ref,"role":"business","size":"small","size_verified":True,"balance_cents":500000,"owners":1,"pending":0,"paid":0,"shares":False,"property_type":"CK01","requested":True,"available":True,"authority":True,"free_option":True,**kw}
    def add(self,ref,**kw):return self.queue.add(self.data(ref,**kw))["id"]
    def test_empty(self):
        self.assertIsNone(self.queue.next()["id"])
        self.assertIsNone(self.queue.snapshot()["claim"])
    def test_no_repeat_across_restarts(self):
        a=self.add("10001");b=self.add("10002",balance_cents=300000)
        self.assertEqual(self.queue.next()["id"],a)
        self.assertEqual(self.queue.next()["id"],a)
        self.queue.action(a,"skip",True)
        self.queue=ClaimQueue(PilotStore(self.path))
        self.assertEqual(self.queue.next()["id"],b)
        duplicate=self.queue.add(self.data("00010001"))
        self.assertTrue(duplicate["duplicate"]);self.assertEqual(duplicate["id"],a)
        self.assertEqual(duplicate["disposition"],"skipped")
        self.queue.action(b,"skip",True)
        self.assertIsNone(self.queue.next()["id"])
        self.assertEqual(self.queue.snapshot()["counts"]["skipped"],2)
    def test_size_priority_then_value(self):
        large=self.add("1",size="large",balance_cents=10000000)
        unknown=self.add("2",size="unknown",size_verified=False,balance_cents=20000000)
        individual=self.add("3",role="individual",size="not_applicable",size_verified=False)
        small=self.add("4",balance_cents=100)
        small2=self.add("5",balance_cents=200)
        for expected in (small2,small,individual,unknown,large):
            self.assertEqual(self.queue.next()["id"],expected)
            self.queue.action(expected,"skip",True)
        self.assertIsNone(self.queue.next()["id"])
    def test_gate(self):
        for override in [{"requested":False},{"available":False},{"authority":False},{"free_option":False},{"size_verified":False},{"pending":1},{"paid":1},{"shares":True},{"owners":2},{"property_type":"SC12"},{"balance_cents":0},{"role":"estate"},{"extra":"private"}]:
            with self.assertRaises(ValueError):self.queue.add(self.data(**override))
        self.assertEqual(self.queue.snapshot()["counts"]["total"],0)
    def test_progress_and_draft_gate(self):
        a=self.add("1");self.queue.next()
        with self.assertRaises(ValueError):self.queue.action(a,"draft",True)
        with self.assertRaises(ValueError):self.queue.action(a,"confirm_step",True,1)
        for step in range(3):self.queue.action(a,"confirm_step",True,step)
        self.assertEqual(self.queue.snapshot()["claim"]["notice_published"],"unknown")
        for action in ("draft","agreement","confirm_step"):
            with self.assertRaisesRegex(ValueError,"verified notice"):
                self.queue.action(a,action,True,3)
        source="https://www.sco.ca.gov/fixture-notice.html"
        for published,url,possession in [
            ("9999-01-01",source,True),("2025-02-30",source,True),
            ("2025-01-01","https://sco.ca.gov.invalid/fixture.html",True),
            ("2025-01-01","https://www.sco.ca.gov/upd_download_property_records.html",True),
            ("2025-01-01",source,False),
        ]:
            with self.assertRaises(ValueError):
                self.queue.record_publication(a,True,published,url,possession)
        self.queue.record_publication(a,True,"2025-01-01",source,True)
        d=self.queue.action(a,"draft",True)
        self.assertFalse(d["sent"]);self.assertIn("https://claimit.ca.gov/",d["body"])
        self.queue=ClaimQueue(PilotStore(self.path))
        self.assertEqual(self.queue.snapshot()["claim"]["progress"],3)
        claim=self.queue.snapshot()["claim"]
        self.assertTrue(claim["notice_published"])
        self.assertEqual(claim["publication_evidence"]["source"],source)
        self.assertEqual(claim["publication_evidence"]["publication_date"],"2025-01-01")
        self.assertTrue(claim["publication_evidence"]["checked_at"])
        self.queue.action(a,"confirm_step",True,3)
        agreement=self.queue.action(a,"agreement",True)
        self.assertIn("form_investigator_agreement.pdf",agreement["form_url"])
        for term in ("10%","12 months","actually pays"):
            self.assertIn(term,agreement["instructions"])
        for step in range(4,7):self.queue.action(a,"confirm_step",True,step)
        self.assertEqual(self.queue.snapshot()["counts"]["completed"],1)
        self.assertIsNone(self.queue.next()["id"])
    def test_no_raw_property_id(self):
        a=self.add("12345678901234567890");self.queue.next()
        row=self.queue.snapshot()["claim"]
        self.assertEqual(row["id"],a)
        self.assertNotIn("property_key",row)
        self.assertNotIn("property_ref",row)
        with self.queue.store.tx() as c:
            self.assertNotIn("12345678901234567890",str(dict(c.execute("SELECT * FROM assistant_claims").fetchone())))
    def test_withdraw_is_terminal(self):
        a=self.add("9");self.queue.next();self.queue.action(a,"withdraw",True)
        self.assertIsNone(self.queue.next()["id"])
        self.assertEqual(self.queue.add(self.data("9"))["disposition"],"withdrawn")
        with self.assertRaises(ValueError):self.queue.action(a,"draft",True)
if __name__=="__main__":unittest.main()
