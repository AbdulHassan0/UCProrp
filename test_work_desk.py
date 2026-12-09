import tempfile
import unittest
from pathlib import Path
from datetime import timedelta
from pilot_store import PilotStore
from owner_intake import OwnerIntake,CONSENT_VERSION
from research_review import ResearchReview
from work_desk import WorkDesk,day

class DeskTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.store=PilotStore(Path(self.tmp.name)/"db.sqlite")
        self.owners=OwnerIntake(self.store)
        ResearchReview(self.store)
        self.desk=WorkDesk(self.store)
    def tearDown(self):self.tmp.cleanup()
    def owner(self,kind="individual",contact="demo@owner.example",synthetic=True):
        return self.owners.add(kind,"Demo Owner","email",contact,True,CONSENT_VERSION,"owner_requested",synthetic)
    def business(self,id="DEMO-001",name="Demo Business LLC",value=800000):
        self.store.add(id,name,"Houston",value)
        return id
    def task(self,id):return next(t for t in self.desk.snapshot()["tasks"] if t["id"]==id)
    def test_empty(self):
        s=self.desk.snapshot()
        self.assertEqual(s["counts"]["active"],0)
        self.assertFalse(s["live_sending"])
    def test_eligible_and_priority(self):
        a=self.business();b=self.business("DEMO-002","Demo Other LLC",100000)
        i=self.owner()
        s=self.desk.snapshot()
        self.assertEqual([x["id"] for x in s["tasks"]],[i,a])
    def test_stage_change(self):
        a=self.business()
        self.assertEqual(self.task(a)["action"],"research")
        self.store.research(a)
        self.assertEqual(self.task(a)["action"],"draft")
        self.store.draft(a)
        self.assertEqual(self.task(a)["action"],"review")
    def test_duplicate_draft_excluded(self):
        a=self.business();b=self.business("DEMO-002")
        self.store.research(a);self.store.research(b);self.store.draft(a)
        self.assertNotIn(b,[t["id"] for t in self.desk.snapshot()["tasks"]])
    def test_suppression(self):
        a=self.business();self.store.suppress(a)
        self.assertFalse(self.desk.snapshot()["tasks"])
    def test_defer_resume(self):
        a=self.business();key=self.task(a)["key"]
        self.desk.defer(key,(day()+timedelta(days=1)).isoformat())
        self.assertEqual(self.desk.snapshot()["counts"]["deferred"],1)
        self.assertEqual(self.desk.snapshot()["counts"]["active"],0)
        self.desk.resume(key)
        self.assertEqual(self.desk.snapshot()["counts"]["active"],1)
    def test_deferral_stage_specific(self):
        a=self.business();key=self.task(a)["key"]
        self.desk.defer(key,(day()+timedelta(days=1)).isoformat())
        self.store.research(a)
        self.assertIsNone(self.task(a)["deferred_until"])
    def test_deferral_limits(self):
        a=self.business();key=self.task(a)["key"]
        for d in [day(),day()+timedelta(days=31)]:
            with self.assertRaises(ValueError):self.desk.defer(key,d.isoformat())
        with self.assertRaises(ValueError):self.desk.defer("not-a-task",(day()+timedelta(days=1)).isoformat())
    def test_owner_handoff(self):
        i=self.owner();self.owners.review(i,True,True);self.owners.handoff(i,True,True)
        self.assertEqual(self.task(i)["action"],"filed")
        self.desk.record_case(i,"reported_filed",True)
        self.assertEqual(self.task(i)["action"],"status")
        self.desk.record_case(i,"reported_pending",True)
        self.desk.record_case(i,"reported_resolved",True)
        self.assertEqual(self.desk.snapshot()["tasks"],[])
        self.assertEqual(self.desk.snapshot()["cases"][0]["case_stage"],"reported_resolved")
        self.assertEqual(self.desk.snapshot()["real_claims"],0)
    def test_no_skipping(self):
        i=self.owner();self.owners.review(i,True,True);self.owners.handoff(i,True,True)
        with self.assertRaises(ValueError):self.desk.record_case(i,"reported_resolved",True)
        with self.assertRaises(ValueError):self.desk.record_case(i,"reported_filed",False)
    def test_estate_hold(self):
        i=self.owner("estate");self.owners.review(i,True,True)
        t=self.task(i)
        self.assertEqual(t["action"],"estate_review")
        with self.assertRaises(ValueError):self.desk.defer(t["key"],(day()+timedelta(days=1)).isoformat())
        with self.assertRaises(ValueError):self.desk.record_case(i,"reported_filed",True)
    def test_withdrawn_case_removed(self):
        i=self.owner();self.owners.review(i,True,True);self.owners.handoff(i,True,True)
        self.desk.record_case(i,"reported_filed",True)
        self.owners.withdraw(i)
        self.assertEqual(self.desk.snapshot()["cases"],[])
        self.assertEqual(self.desk.snapshot()["tasks"],[])
        with self.assertRaises(ValueError):self.desk.record_case(i,"reported_pending",True)
    def test_no_actual_owner_exposure(self):
        from unittest.mock import patch
        # Emulate a legacy record with the existing offline fixture; never open the real gate.
        with patch('hygiene_gate.require_operational_data'):
            i=self.owner(contact="fixture@not-a-real-owner.com",synthetic=False)
        self.assertEqual(self.desk.snapshot()["tasks"],[])
    def test_restart(self):
        i=self.owner();self.owners.review(i,True,True);self.owners.handoff(i,True,True)
        self.desk.record_case(i,"reported_filed",True)
        second=WorkDesk(PilotStore(self.store.path))
        self.assertEqual(second.snapshot()["cases"][0]["case_stage"],"reported_filed")
    def test_no_contact_in_payload(self):
        i=self.owner()
        self.assertNotIn("demo@owner.example",str(self.desk.snapshot()))

if __name__=="__main__":unittest.main()
