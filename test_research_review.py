import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from pilot_store import PilotStore
from research_review import ResearchReview, parse_report

class ResearchTests(unittest.TestCase):
    def setUp(self):
        from unittest.mock import patch
        gate_patch=patch('hygiene_gate.require_operational_data')
        gate_patch.start();self.addCleanup(gate_patch.stop) # disposable synthetic fixtures only
        self.tmp=tempfile.TemporaryDirectory()
        self.store=PilotStore(Path(self.tmp.name)/"pilot.sqlite3")
        self.review=ResearchReview(self.store)
        # Pure fixture; no requests to the domain are made.
        self.report={"mode":"network","email_sent":0,"created_at":datetime.now(timezone.utc).isoformat(),"results":[
            {"status":"found","company":"Fixture Organization","city":"Houston","website":"https://fixture-organization.com/",
             "identity_evidence":"Fixture evidence, not an actual organization",
             "contacts":[{"type":"published_role","email":"finance@fixture-organization.com","source":"https://fixture-organization.com/contact"}]}]}
    def tearDown(self):self.tmp.cleanup()
    def row(self):return self.review.snapshot()["evidence"][0]
    def import_(self):self.review.ingest(self.report)
    def test_persist(self):
        self.assertEqual(self.review.ingest(self.report)["inserted"],1)
        self.assertEqual(self.review.ingest(self.report)["duplicate_records"],1)
        second=ResearchReview(PilotStore(Path(self.tmp.name)/"pilot.sqlite3"))
        self.assertEqual(second.snapshot()["evidence"][0]["state"],"pending")
    def test_plan_rejected(self):
        self.report["mode"]="offline_plan"
        with self.assertRaises(ValueError):self.import_()
    def test_stale(self):
        self.report["created_at"]=(datetime.now(timezone.utc)-timedelta(days=31)).isoformat()
        with self.assertRaises(ValueError):self.import_()
    def test_no_personal_email(self):
        self.report["results"][0]["contacts"][0]["email"]="jane@fixture-organization.com"
        with self.assertRaises(ValueError):self.import_()
    def test_same_domain(self):
        self.report["results"][0]["contacts"][0]["source"]="https://other-organization.com/contact"
        with self.assertRaises(ValueError):self.import_()
    def test_review(self):
        self.import_();eid=self.row()["evidence_id"]
        with self.assertRaises(ValueError):self.review.decide(eid,"accepted",False)
        self.review.decide(eid,"accepted",True)
        self.assertEqual(self.row()["state"],"accepted")
        self.assertFalse(self.review.snapshot()["outreach_enabled"])
    def test_suppression(self):
        self.import_();self.review.suppress(self.row()["evidence_id"])
        self.report["created_at"]=(datetime.now(timezone.utc)+timedelta(seconds=1)).isoformat()
        self.import_()
        self.assertTrue(all(r["state"]=="suppressed" for r in self.review.snapshot()["evidence"]))
    def test_synthetic_rejected(self):
        self.report["results"][0]["website"]="https://demo.example/"
        with self.assertRaises(ValueError):self.import_()
    def test_separate_from_claims(self):
        self.import_()
        self.assertEqual(self.store.snapshot()["leads"],[])
    def test_skipped_result(self):
        self.report["results"][0]["status"]="no_published_contact"
        self.assertEqual(self.review.ingest(self.report)["inserted"],0)

if __name__=="__main__":unittest.main()
