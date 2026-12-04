import tempfile
import unittest
from pathlib import Path
from owner_intake import OwnerIntake,CONSENT_VERSION,normalize_contact
from pilot_store import PilotStore

class IntakeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"pilot.sqlite3"
        self.i=OwnerIntake(PilotStore(self.path))
    def tearDown(self):self.tmp.cleanup()
    def add(self,**kw):
        data=dict(owner_type="individual",display_name="Demo Owner",channel="email",contact="owner@demo.example",consent=True,consent_version=CONSENT_VERSION,source="owner_requested",synthetic=True)
        return self.i.add(**(data|kw))
    def test_individual(self):
        id=self.add()
        self.i.review(id,True,True)
        result=self.i.handoff(id,True,True)
        self.assertFalse(result["submission_performed"])
        self.assertEqual(self.i.snapshot()["inquiries"][0]["state"],"handoff")
    def test_business(self):
        id=self.add(owner_type="business")
        self.i.review(id,True,True)
        self.assertTrue(self.i.handoff(id,True,True)["claimant_files"])
    def test_estate_review(self):
        id=self.add(owner_type="estate");self.i.review(id,True,True)
        with self.assertRaises(ValueError):self.i.handoff(id,True,True)
    def test_no_consent(self):
        with self.assertRaises(ValueError):self.add(consent=False)
    def test_wrong_version(self):
        with self.assertRaises(ValueError):self.add(consent_version="old")
    def test_scraped_source(self):
        with self.assertRaises(ValueError):self.add(source="scraped")
    def test_duplicate(self):
        self.add()
        with self.assertRaises(ValueError):self.add(contact="OWNER@DEMO.EXAMPLE")
    def test_phone(self):
        self.assertEqual(normalize_contact("phone","(713) 555-0101"),"+17135550101")
        self.add(channel="phone",contact="713-555-0101")
        with self.assertRaises(ValueError):self.add(channel="phone",contact="+1 713 555 0101")
    def test_bad_phone(self):
        with self.assertRaises(ValueError):self.add(channel="phone",contact="123")
    def test_reserved_real(self):
        with self.assertRaises(ValueError):self.add(synthetic=False)
    def test_review_required(self):
        id=self.add()
        with self.assertRaises(ValueError):self.i.handoff(id,True,True)
        with self.assertRaises(ValueError):self.i.review(id,True,False)
    def test_free_disclosure(self):
        id=self.add();self.i.review(id,True,True)
        with self.assertRaises(ValueError):self.i.handoff(id,False,True)
    def test_withdrawal(self):
        id=self.add();self.i.withdraw(id)
        row=self.i.snapshot()["inquiries"][0]
        self.assertIsNone(row["contact"]);self.assertIsNone(row["display_name"])
        self.assertEqual(row["state"],"withdrawn")
        with self.assertRaises(ValueError):self.add()
    def test_persistence(self):
        id=self.add()
        second=OwnerIntake(PilotStore(self.path))
        self.assertEqual(second.snapshot()["inquiries"][0]["id"],id)
        second.withdraw(id)
        with self.assertRaises(ValueError):self.add()
    def test_close(self):
        id=self.add();self.i.close(id)
        self.assertIsNone(self.i.snapshot()["inquiries"][0]["contact"])
        self.add()
        self.i.withdraw(id)
        self.assertTrue(all(r["state"]=="withdrawn" for r in self.i.snapshot()["inquiries"]))
    def test_separate(self):
        self.add()
        self.assertEqual(self.i.store.snapshot()["leads"],[])
        self.assertFalse(self.i.snapshot()["outreach_enabled"])

if __name__=="__main__":unittest.main()
