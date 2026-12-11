import tempfile
import unittest
from pathlib import Path
from pilot_store import PilotStore
from mail_sandbox import capture,test_reply,parse_test_reply

class MailTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.s=PilotStore(Path(self.tmp.name)/"pilot.sqlite3")
        self.id="DEMO-001"
        self.s.add(self.id,"TEST Owner 0008","Houston",1000000)
        self.s.research(self.id);self.s.draft(self.id);self.s.approve(self.id,True)
    def tearDown(self):self.tmp.cleanup()
    def test_capture(self):
        calls=[]
        class Fake:
            def __init__(self,host,port,timeout):calls.append((host,port))
            def __enter__(self):return self
            def __exit__(self,*a):pass
            def send_message(self,msg,from_addr,to_addrs):
                calls.append((from_addr,to_addrs));return {}
        self.assertFalse(capture(self.s,self.id,confirmed=True,smtp_factory=Fake)["external_delivery"])
        self.assertEqual(calls,[("127.0.0.1",1025),("sender@recoverydesk.example",["review@recoverydesk.example"])])
    def test_confirmation(self):
        with self.assertRaises(ValueError):capture(self.s,self.id)
    def test_correlated_reply(self):
        self.s.simulate_sent(self.id)
        raw=test_reply(self.id,"interested")
        self.assertEqual(self.s.import_test_reply(self.id,raw,True)["classification"],"interested")
        self.assertTrue(self.s.import_test_reply(self.id,raw,True)["duplicate"])
        self.assertEqual(self.s.snapshot()["leads"][0]["stage"],"interested_demo")
    def test_unreviewed(self):
        self.s.simulate_sent(self.id)
        with self.assertRaises(ValueError):self.s.import_test_reply(self.id,test_reply(self.id,"declined"),False)
    def test_optout(self):
        self.s.simulate_sent(self.id)
        self.s.import_test_reply(self.id,test_reply(self.id,"opt-out"),True)
        self.assertTrue(self.s.snapshot()["leads"][0]["suppressed"])
        self.assertEqual(self.s.due("9999-01-01T00:00:00+00:00"),[])
    def test_mismatched(self):
        with self.assertRaises(ValueError):parse_test_reply(test_reply(self.id,"interested"),"DEMO-002")
    def test_external_addresses(self):
        raw=test_reply(self.id,"interested").replace(b"review@recoverydesk.example",b"real@example.com")
        with self.assertRaises(ValueError):parse_test_reply(raw,self.id)
    def test_ambiguous(self):
        raw=test_reply(self.id,"interested").replace(b"\r\ninterested\r\n",b"\r\nmaybe interested\r\n")
        with self.assertRaises(ValueError):parse_test_reply(raw,self.id)
    def test_invalid_stage(self):
        with self.assertRaises(ValueError):self.s.import_test_reply(self.id,test_reply(self.id,"interested"),True)
    def test_duplicate_conflict(self):
        self.s.simulate_sent(self.id);raw=test_reply(self.id,"interested")
        self.s.import_test_reply(self.id,raw,True)
        with self.assertRaises(ValueError):self.s.import_test_reply(self.id,raw.replace(b"Re: synthetic test",b"Re: changed"),True)

if __name__=="__main__":unittest.main()
