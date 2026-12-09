import tempfile,unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta
from pilot_store import PilotStore
from research_review import ResearchReview
from business_correspondence import BusinessCorrespondence
from claim_queue import ClaimQueue
class CorrespondenceTests(unittest.TestCase):
    def setUp(self):
        from unittest.mock import patch
        gate_patch=patch('hygiene_gate.require_operational_data')
        gate_patch.start();self.addCleanup(gate_patch.stop) # disposable synthetic fixtures only
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"test.sqlite3"
        self.store=PilotStore(self.path);self.research=ResearchReview(self.store)
        self.cor=BusinessCorrespondence(self.store,self.research)
        self.report={"mode":"network","email_sent":0,"created_at":datetime.now(timezone.utc).isoformat(),"results":[{"status":"found","company":"Fixture Organization","city":"Sacramento","website":"https://fixture-organization.com/","identity_evidence":"Offline test fixture, not real evidence","contacts":[{"type":"published_role","email":"finance@fixture-organization.com","source":"https://fixture-organization.com/contact"}]}]}
    def tearDown(self):self.tmp.cleanup()
    def accepted(self):
        self.research.ingest(self.report);eid=self.research.snapshot()["evidence"][0]["evidence_id"]
        self.research.decide(eid,"accepted",True);return eid
    def checked(self):
        eid=self.accepted();self.assertEqual(self.cor.review(eid,True,True,True,True,True)["score"],9);return eid
    def started(self):
        eid=self.checked()
        queue=ClaimQueue(self.store)
        claim_id=queue.add({"property_ref":"999","role":"business","size":"small","size_verified":True,
            "balance_cents":500000,"owners":1,"pending":0,"paid":0,"shares":False,"property_type":"CK01",
            "requested":True,"available":True,"authority":True,"free_option":True})["id"]
        queue.next()
        with self.assertRaisesRegex(ValueError,"verified notice"):
            self.cor.start(eid,True,True,True,claim_id)
        queue.record_publication(claim_id,True,"2025-01-01","https://www.sco.ca.gov/fixture-notice.html",True)
        with self.assertRaisesRegex(ValueError,"verified notice"):
            self.cor.start(eid,True,True,True)
        self.cor.start(eid,True,True,True,claim_id)
        return eid
    def test_empty(self):
        s=self.cor.snapshot();self.assertEqual(s["rows"],[]);self.assertEqual(s["counts"]["threads"],0);self.assertFalse(s["live_sending"])
    def test_checks_required(self):
        eid=self.accepted()
        with self.assertRaises(ValueError):self.cor.start(eid,True,True,True)
        self.cor.review(eid,True,True,True,False,True)
        self.assertEqual(self.cor.snapshot()["rows"][0]["confidence"],7)
        with self.assertRaises(ValueError):self.cor.start(eid,True,True,True)
    def test_permission(self):
        eid=self.checked()
        for flags in [(False,True,True),(True,False,True),(True,True,False)]:
            with self.assertRaises(ValueError):self.cor.start(eid,*flags)
        self.assertEqual(self.cor.snapshot()["counts"]["threads"],0)
    def test_pending_evidence(self):
        self.research.ingest(self.report);eid=self.research.snapshot()["evidence"][0]["evidence_id"]
        with self.assertRaises(ValueError):self.cor.review(eid,True,True,True,True,True)
    def test_lifecycle(self):
        eid=self.started()
        with self.assertRaises(ValueError):self.cor.draft(eid)
        with self.assertRaises(ValueError):self.cor.step(eid,"reported_sent",True)
        self.cor.step(eid,"prepare",True);d=self.cor.draft(eid)
        self.assertFalse(d["sent"]);self.assertIn("https://claimit.ca.gov/",d["body"])
        self.assertEqual(d["to"],"finance@fixture-organization.com")
        self.cor.step(eid,"reported_sent",True)
        with self.assertRaises(ValueError):self.cor.draft(eid)
        self.cor.step(eid,"replied",True)
        self.assertEqual(self.cor.snapshot()["counts"]["replied"],1)
        self.cor.step(eid,"close",True)
        self.assertEqual(self.cor.snapshot()["counts"]["replied"],0)
    def test_duplicate(self):
        eid=self.started()
        with self.assertRaises(ValueError):self.cor.start(eid,True,True,True)
    def test_stale(self):
        eid=self.started()
        with self.store.tx() as c:c.execute("UPDATE research_evidence SET observed_at=? WHERE evidence_id=?",((datetime.now(timezone.utc)-timedelta(days=31)).isoformat(),eid))
        with self.assertRaises(ValueError):self.cor.step(eid,"prepare",True)
        self.assertFalse(self.cor.snapshot()["rows"][0]["eligible"])
    def test_withdrawal(self):
        eid=self.started();self.cor.step(eid,"prepare",True);self.cor.step(eid,"withdraw",True)
        self.assertEqual(self.research.snapshot()["evidence"][0]["state"],"suppressed")
        with self.assertRaises(ValueError):self.cor.draft(eid)
        self.assertFalse(self.cor.snapshot()["rows"][0]["eligible"])
    def test_external_suppression(self):
        eid=self.started();self.cor.step(eid,"prepare",True);self.research.suppress(eid)
        with self.assertRaises(ValueError):self.cor.draft(eid)
        with self.assertRaises(ValueError):self.cor.step(eid,"reported_sent",True)
    def test_review_revocation(self):
        eid=self.started();self.cor.step(eid,"prepare",True);self.cor.review(eid,True,True,False,True,True)
        with self.assertRaises(ValueError):self.cor.draft(eid)
    def test_persistence(self):
        eid=self.started()
        s=PilotStore(self.path);c=BusinessCorrespondence(s,ResearchReview(s))
        self.assertEqual(c.snapshot()["rows"][0]["stage"],"requested")
    def test_notice_required_for_preexisting_prepared_thread(self):
        eid=self.started()
        self.cor.step(eid,"prepare",True)
        with self.store.tx() as c:
            c.execute("DELETE FROM business_thread_claims WHERE evidence_id=?",(eid,))
        with self.assertRaisesRegex(ValueError,"verified notice"):
            self.cor.draft(eid)
        with self.assertRaisesRegex(ValueError,"verified notice"):
            self.cor.step(eid,"reported_sent",True)
    def test_no_send_action(self):
        eid=self.started()
        with self.assertRaises(ValueError):self.cor.step(eid,"send",True)
if __name__=="__main__":unittest.main()
