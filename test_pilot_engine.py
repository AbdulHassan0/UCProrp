import unittest
from datetime import date
from pilot_engine import *

class PilotTests(unittest.TestCase):
    def setUp(self):
        self.p=Pilot()
        self.l=Lead("DEMO-001","Demo Alpha LLC","Houston",1000000)
        self.p.add(self.l)
        self.directory=[dict(company=self.l.company,city=self.l.city,url="https://alpha.example/",evidence="Synthetic directory fixture",approved=True)]
        self.page="https://alpha.example/contact"
        self.html='<p>info@alpha.example</p><a href="mailto:finance@alpha.example">Finance</a><script>accounting@alpha.example</script><p>jane@alpha.example accounting@other.example</p>'
    def research(self):
        self.p.research(self.l,self.directory,self.page,self.html)
    def sent(self):
        self.research();self.p.draft(self.l);self.p.approve_simulation(self.l,True);self.p.simulate_sent(self.l,date(2026,12,3))
    def test_role_priority(self):
        self.research();self.assertEqual(self.l.contact["email"],"finance@alpha.example")
        self.assertEqual(self.l.contact["source"],self.page)
    def test_no_match(self):
        with self.assertRaises(ValueError): self.p.research(self.l,[],self.page,self.html)
    def test_ambiguous(self):
        self.directory.append(self.directory[0]|{"url":"https://other.example"})
        self.assertIsNone(match_website(self.l.company,self.l.city,self.directory))
    def test_wrong_city(self):
        self.directory[0]["city"]="Dallas"
        self.assertIsNone(match_website(self.l.company,self.l.city,self.directory))
    def test_cross_domain(self):
        with self.assertRaises(ValueError):self.p.research(self.l,self.directory,"https://other.example",self.html)
    def test_permission(self):
        with self.assertRaises(ValueError):extract_contacts(self.page,self.page,self.html,False)
    def test_no_guess(self):
        with self.assertRaises(ValueError):self.p.research(self.l,self.directory,self.page,"<p>jane@alpha.example</p>")
    def test_hidden(self):
        self.assertEqual(extract_contacts(self.page,self.page,"<script>finance@alpha.example</script>",True),[])
    def test_eligibility(self):
        self.l.value_cents=100
        with self.assertRaises(ValueError):self.research()
    def test_no_real_lead(self):
        with self.assertRaises(ValueError):self.p.add(Lead("REAL-001","Company","Houston",1000000))
    def test_duplicate(self):
        with self.assertRaises(ValueError):self.p.add(self.l)
    def test_review_required(self):
        self.research();self.p.draft(self.l)
        with self.assertRaises(ValueError):self.p.approve_simulation(self.l,False)
        with self.assertRaises(ValueError):self.p.simulate_sent(self.l,date.today())
    def test_duplicate_company_draft(self):
        self.research();self.p.draft(self.l)
        other=Lead("DEMO-002",self.l.company,self.l.city,1000000)
        self.p.add(other);self.p.research(other,self.directory,self.page,self.html)
        with self.assertRaises(ValueError):self.p.draft(other)
    def test_followup(self):
        self.sent()
        self.assertEqual(self.p.due(date(2026,12,9)),[])
        self.assertEqual(self.p.due(date(2026,12,10)),[self.l.id])
        self.p.simulate_reply(self.l,True)
        self.assertEqual(self.p.due(date(2026,12,10)),[])
    def test_suppression(self):
        self.sent();self.p.suppress(self.l)
        self.assertEqual(self.p.due(date(2026,12,10)),[])
        with self.assertRaises(ValueError):self.p.simulate_reply(self.l,True)
    def test_suppressed_company(self):
        self.sent();self.p.suppress(self.l)
        other=Lead("DEMO-002",self.l.company,self.l.city,1000000)
        self.p.add(other)
        with self.assertRaises(ValueError):self.p.research(other,self.directory,self.page,self.html)
    def test_handoff_requires_checklist(self):
        self.sent();self.p.simulate_reply(self.l,True)
        with self.assertRaises(ValueError):self.p.handoff(self.l,True,False,True)
    def test_decline(self):
        self.sent();self.p.simulate_reply(self.l,False)
        with self.assertRaises(ValueError):self.p.handoff(self.l,True,True,True)
    def test_end_to_end(self):
        self.sent();self.assertIn("free",self.l.draft);self.assertIn("DO NOT SEND",self.l.draft)
        self.p.simulate_reply(self.l,True)
        self.assertTrue(self.p.handoff(self.l,True,True,True)["claimant_files"])
        with self.assertRaises(ValueError):self.p.claim_reported(self.l,False)
        self.p.claim_reported(self.l,True);self.assertEqual(self.l.stage,"claim_demo")

if __name__=="__main__": unittest.main()
