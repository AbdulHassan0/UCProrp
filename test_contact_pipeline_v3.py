import unittest
from dataclasses import replace
from datetime import datetime,timezone,timedelta
from contact_pipeline_v3 import *
NOW=datetime(2026,12,9,tzinfo=timezone.utc)
def evidence():
    return [Evidence("TEST-R","registry","TEST-SOS","TEST-ENTITY","https://registry.test/record",NOW.isoformat(),.95,"active",authority_recorded=True),
       Evidence("TEST-S","company_site","TEST-BIZ","TEST-ENTITY","https://business.test/contact",NOW.isoformat(),.92,role_mailbox="info@business.test",business_phone="TEST-PHONE-1")]
class ContactV3Tests(unittest.TestCase):
    def resolve(self,ev,seg="small_business"):return resolve("TEST-G",seg,ev,NOW)
    def test_verified_and_no_delivery(self):
        r=self.resolve(evidence());self.assertEqual(r["route"],"verified_draft_queue")
        self.assertTrue(draft_check(r,True,True,True,True,True)["draft_queue_eligible"])
        self.assertFalse(draft_check(r,True,True,True,True,True)["delivery_allowed"])
        self.assertFalse(draft_check(r,True,False,True,True)["draft_queue_eligible"])
    def test_independence_ambiguity(self):
        r,s=evidence()
        self.assertEqual(self.resolve([r,replace(s,publisher_id=r.publisher_id)])["route"],"human_review")
        self.assertEqual(self.resolve([r,s,replace(r,evidence_id="TEST-R2",entity_id="TEST-OTHER")])["route"],"human_review")
        self.assertEqual(self.resolve([r,replace(s,confidence=.6)])["route"],"human_review")
    def test_consent_and_authority(self):
        with self.assertRaises(ValueError):self.resolve(evidence(),"individual")
        self.assertEqual(self.resolve([],"individual")["route"],"abstain")
        r,s=evidence()
        self.assertIn("AUTHORITY_DOCUMENTS_REQUIRED",self.resolve([replace(r,entity_status="dissolved"),s])["reason_codes"])
    def test_abstain_and_old(self):
        self.assertIsNotNone(self.resolve([])["retry_at"])
        self.assertEqual(self.resolve([replace(e,observed_at=(NOW-timedelta(days=31)).isoformat()) for e in evidence()])["route"],"abstain")
    def test_reject_external(self):
        r,s=evidence()
        with self.assertRaises(ValueError):self.resolve([replace(r,url="https://external.example.com")])
        with self.assertRaises(ValueError):self.resolve([r,replace(s,role_mailbox="TEST@business.test")])
    def test_metrics(self):
        rows=[{"record_id":f"TEST-{i}","confidence":.95 if i%2 else .60,"label":"confirmed" if i%2 else "not_found","proposed":True,"correct_match":bool(i%2),"agent_labeled":True,"independent_evidence":True} for i in range(100)]
        r=evaluate_benchmark(rows[:60],rows[60:]);self.assertEqual(r["holdout"]["precision"]["value"],1)
        self.assertEqual(r["holdout"]["recall"]["value"],1);self.assertEqual(r["holdout"]["abstain_rate"]["value"],.5)
        self.assertLess(r["holdout"]["precision"]["ci95"][0],1)
        with self.assertRaises(ValueError):evaluate_benchmark(rows[:60],rows[:40])
