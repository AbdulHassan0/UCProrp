import base64
import http.client
import json
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from pilot_store import PilotStore
from private_server import make_server

class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"pilot.sqlite3"
        self.s=PilotStore(self.path)
        self.id="DEMO-001"
        self.s.add(self.id,"TEST Owner 0008 LLC","Houston",1000000)
    def tearDown(self):
        self.tmp.cleanup()
    def row(self):
        return self.s.snapshot()["leads"][0]
    def researched(self):
        self.s.research(self.id)
    def sent(self):
        self.researched();self.s.draft(self.id);self.s.approve(self.id,True);self.s.simulate_sent(self.id)
    def test_restart(self):
        self.researched();self.s.draft(self.id)
        second=PilotStore(self.path)
        row=second.snapshot()["leads"][0]
        self.assertEqual(row["stage"],"draft_review")
        self.assertEqual(row["email"],"finance@demo-001.example")
        self.assertEqual(len(row["history"]),3)
    def test_duplicate_import(self):
        self.assertFalse(self.s.add(self.id,"TEST Owner 0008 LLC","Houston",1000000))
        with self.assertRaises(ValueError):self.s.add(self.id,"TEST Owner 0008 LLC","Houston",1000001)
    def test_no_real_data(self):
        with self.assertRaises(ValueError):self.s.add("REAL-001","Company","Houston",1000000)
    def test_unknown_value(self):
        self.s.add("DEMO-002","TEST Owner 0009","Austin",None)
        with self.assertRaises(ValueError):self.s.research("DEMO-002")
    def test_batch(self):
        r=self.s.batch_research([self.id,self.id,"DEMO-404"])
        self.assertEqual([x["status"] for x in r],["contact_found","skipped"])
        self.assertEqual(self.s.batch_research([self.id])[0]["status"],"skipped")
    def test_batch_limit(self):
        with self.assertRaises(ValueError):self.s.batch_research([self.id]*26)
    def test_duplicate_company(self):
        self.researched();self.s.draft(self.id)
        self.s.add("DEMO-002","TEST Owner 0008 LLC","Austin",1000000)
        self.s.research("DEMO-002")
        with self.assertRaises(ValueError):self.s.draft("DEMO-002")
    def test_transaction_rollback(self):
        self.researched()
        with self.assertRaises(ValueError):self.s.approve(self.id,True)
        self.assertEqual(self.row()["stage"],"contact_found")
        self.assertEqual(len(self.row()["history"]),2)
    def test_approval(self):
        self.researched();self.s.draft(self.id)
        with self.assertRaises(ValueError):self.s.simulate_sent(self.id)
        with self.assertRaises(ValueError):self.s.approve(self.id,False)
        self.s.approve(self.id,True)
        self.s.simulate_sent(self.id)
        with self.assertRaises(ValueError):self.s.simulate_sent(self.id)
    def test_review_artifact(self):
        self.researched();self.s.draft(self.id)
        with self.assertRaises(ValueError):self.s.review_message(self.id)
        self.s.approve(self.id,True)
        from email import policy
        from email.parser import BytesParser
        msg=BytesParser(policy=policy.default).parsebytes(self.s.review_message(self.id))
        self.assertEqual(msg["To"].addresses[0].addr_spec,"review@recoverydesk.example")
        self.assertIn("DO NOT SEND",msg.get_content())
        self.s.suppress(self.id)
        with self.assertRaises(ValueError):self.s.review_message(self.id)
    def test_followup(self):
        self.sent()
        self.assertEqual(self.s.due("9999-01-01T00:00:00+00:00")[0]["id"],self.id)
        self.s.reply(self.id,True)
        self.assertEqual(self.s.due("9999-01-01T00:00:00+00:00"),[])
    def test_handoff(self):
        self.sent();self.s.reply(self.id,True)
        with self.assertRaises(ValueError):self.s.handoff(self.id,True,False,True)
        self.s.handoff(self.id,True,True,True)
        with self.assertRaises(ValueError):self.s.claim_reported(self.id,False)
        self.s.claim_reported(self.id,True)
        self.assertEqual(self.row()["stage"],"claim_demo")
        self.assertEqual(self.s.snapshot()["real_claims"],0)
    def test_suppression_persists(self):
        self.sent();self.s.suppress(self.id)
        second=PilotStore(self.path)
        self.assertEqual(second.due("9999-01-01T00:00:00+00:00"),[])
        second.add("DEMO-002","TEST Owner 0008 LLC","Dallas",1000000)
        with self.assertRaises(ValueError):second.research("DEMO-002")
    def test_audit_immutable(self):
        with self.assertRaises(sqlite3.IntegrityError):
            with self.s.tx() as c:c.execute("DELETE FROM audit")
    def test_concurrent_draft(self):
        self.researched()
        outcomes=[]
        def worker():
            try:self.s.draft(self.id);outcomes.append(True)
            except ValueError:outcomes.append(False)
        threads=[threading.Thread(target=worker) for _ in range(2)]
        for t in threads:t.start()
        for t in threads:t.join()
        self.assertEqual(sorted(outcomes),[False,True])
    def test_no_sensitive_source(self):
        with self.assertRaises(ValueError):self.s.add("DEMO-002","TEST Owner 0009","Austin",1000000,"actual record")

class ApiTests(unittest.TestCase):
    def setUp(self):
        from unittest.mock import patch
        gate_patch=patch('hygiene_gate.require_operational_data')
        gate_patch.start();self.addCleanup(gate_patch.stop) # disposable synthetic fixtures only
        self.tmp=tempfile.TemporaryDirectory()
        self.store=PilotStore(Path(self.tmp.name)/"pilot.sqlite3")
        self.server=make_server(self.store,"sample-password-123456",0)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
        self.auth="Basic "+base64.b64encode(b"operator:sample-password-123456").decode()
        self.origin=f"http://127.0.0.1:{self.server.server_port}"
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join();self.tmp.cleanup()
    def req(self,method,path,data=None,auth=True,origin=None,host=None):
        c=http.client.HTTPConnection("127.0.0.1",self.server.server_port,timeout=5)
        headers={}
        if auth:headers["Authorization"]=self.auth
        if origin:headers["Origin"]=origin
        if host:headers["Host"]=host
        if data is not None:headers["Content-Type"]="application/json"
        c.request(method,path,json.dumps(data) if data is not None else None,headers)
        r=c.getresponse();result=(r.status,r.read(),dict(r.getheaders()));c.close();return result
    def test_auth(self):
        self.assertEqual(self.req("GET","/api/state",auth=False)[0],401)
        self.assertEqual(self.req("GET","/api/state")[0],200)
    def test_host(self):
        self.assertEqual(self.req("GET","/api/state",host="attacker.example")[0],403)
    def test_csrf(self):
        self.assertEqual(self.req("POST","/api/action",{"action":"add"},origin="https://other.example")[0],403)
        self.assertEqual(self.req("POST","/api/action",{"action":"add"})[0],403)
    def test_no_live_action(self):
        self.assertEqual(self.req("POST","/api/action",{"action":"send","id":"DEMO-001"},origin=self.origin)[0],400)
    def test_end_to_end_api(self):
        data={"action":"add","id":"DEMO-009","company":"TEST Owner 0010","city":"Houston","value_cents":1000000}
        self.assertEqual(self.req("POST","/api/action",data,origin=self.origin)[0],200)
        for action,extra in [("research",{}),("draft",{}),("approve",{"reviewed":True}),("simulate_sent",{}),("reply",{"interested":True}),("handoff",{"ownership":True,"free_option":True,"authorization":True}),("claim_reported",{"confirmed":True})]:
            status,body,_=self.req("POST","/api/action",{"action":action,"id":"DEMO-009",**extra},origin=self.origin)
            self.assertEqual(status,200,body)
        snapshot=json.loads(self.req("GET","/api/state")[1])
        self.assertEqual(snapshot["leads"][0]["stage"],"claim_demo")
        self.assertFalse(snapshot["live_sending"])
        self.assertEqual(self.req("GET","/api/review/DEMO-009.eml",auth=False)[0],401)
        self.assertIn(b"simulation-only",self.req("GET","/api/review/DEMO-009.eml")[1])
    def test_owner_api(self):
        from owner_intake import CONSENT_VERSION
        self.assertEqual(self.req("GET","/api/owners",auth=False)[0],401)
        self.assertEqual(self.req("GET","/owners")[0],200)
        data={"action":"add","owner_type":"individual","display_name":"Demo Owner","channel":"email","contact":"owner@demo.example","consent":True,"consent_version":CONSENT_VERSION,"source":"owner_requested","synthetic":True}
        self.assertEqual(self.req("POST","/api/owners",data,origin="https://other.example")[0],403)
        status,body,_=self.req("POST","/api/owners",data,origin=self.origin)
        self.assertEqual(status,200,body)
        id=json.loads(body)["id"]
        for action,extra in [("review",{"request_confirmed":True,"role_confirmed":True}),("handoff",{"free_option":True,"claimant_files":True}),("withdraw",{})]:
            status,body,_=self.req("POST","/api/owners",{"action":action,"id":id,**extra},origin=self.origin)
            self.assertEqual(status,200,body)
        record=json.loads(self.req("GET","/api/owners")[1])["inquiries"][0]
        self.assertEqual(record["state"],"withdrawn")
        self.assertIsNone(record["contact"])
        self.assertEqual(json.loads(self.req("GET","/api/state")[1])["leads"],[])
    def test_desk_api(self):
        from datetime import timedelta
        from work_desk import day
        self.store.add("DEMO-010","Demo Desk LLC","Houston",900000)
        self.assertEqual(self.req("GET","/api/desk",auth=False)[0],401)
        self.assertEqual(self.req("GET","/desk")[0],200)
        self.assertEqual(self.req("GET","/?select=DEMO-010")[0],200)
        self.assertEqual(self.req("GET","/owners?select=sample")[0],200)
        task=json.loads(self.req("GET","/api/desk")[1])["tasks"][0]
        data={"action":"defer","key":task["key"],"until":(day()+timedelta(days=1)).isoformat()}
        self.assertEqual(self.req("POST","/api/desk",data,origin="https://other.example")[0],403)
        self.assertEqual(self.req("POST","/api/desk",data,origin=self.origin)[0],200)
        self.assertEqual(json.loads(self.req("GET","/api/desk")[1])["counts"]["deferred"],1)
        self.assertEqual(self.req("POST","/api/desk",{"action":"resume","key":task["key"]},origin=self.origin)[0],200)
        self.assertEqual(self.req("POST","/api/desk",{"action":"send"},origin=self.origin)[0],400)
    def test_california_plans_api(self):
        route="/api/california/cases"
        data={"action":"add","role":"individual","status":"available","requested":True,"free_option":True}
        self.assertEqual(self.req("GET",route,auth=False)[0],401)
        self.assertEqual(self.req("GET","/california/cases")[0],200)
        self.assertEqual(self.req("POST",route,data,origin="https://other.example")[0],403)
        self.assertEqual(self.req("POST",route,{**data,"name":"Fixture"},origin=self.origin)[0],400)
        status,body,_=self.req("POST",route,data,origin=self.origin)
        self.assertEqual(status,200,body)
        id=json.loads(body)["id"]
        self.assertEqual(self.req("POST",route,{"action":"filed","id":id,"confirmed":True},origin=self.origin)[0],400)
        self.assertEqual(self.req("POST",route,{"action":"handoff","id":id,"confirmed":True},origin=self.origin)[0],200)
        self.assertEqual(json.loads(self.req("GET",route)[1])["plans"][0]["stage"],"self_service_handoff")
    def test_california_score_api(self):
        route="/api/california/score"
        data={"balance_cents":50000,"owners":1,"pending":0,"paid":0,"requested":True}
        self.assertEqual(self.req("POST",route,data,auth=False,origin=self.origin)[0],401)
        self.assertEqual(self.req("POST",route,data,origin="https://other.example")[0],403)
        status,body,_=self.req("POST",route,data,origin=self.origin)
        self.assertEqual(status,200,body)
        self.assertEqual(json.loads(body)["score"],10)
        self.assertFalse(json.loads(body)["stored"])
        self.assertEqual(self.req("POST",route,{**data,"requested":False},origin=self.origin)[0],400)
        self.assertEqual(self.req("POST",route,{**data,"name":"Fixture"},origin=self.origin)[0],400)
    def test_california_api(self):
        self.assertEqual(self.req("GET","/api/california",auth=False)[0],401)
        self.assertEqual(self.req("GET","/california")[0],200)
        self.assertEqual(self.req("POST","/api/california",{"action":"sample"},origin="https://other.example")[0],403)
        self.assertEqual(self.req("POST","/api/california",{"action":"sample"},origin=self.origin)[0],400)
        data=json.loads(self.req("GET","/api/california")[1])
        self.assertEqual(data["reports"],[])
        self.assertFalse(data["live_archive_verified"])
        self.assertEqual(self.req("POST","/api/california",{"action":"download"},origin=self.origin)[0],400)
    def test_activation_default_blocks_operational_paths(self):
        from unittest.mock import patch
        with patch.dict("os.environ", {"PRODUCTION_ACTIVATION":"false"}):
            for route, action in [("/api/claim-queue","agreement"),("/api/claim-queue","draft"),
                                  ("/api/correspondence","prepare"),("/api/correspondence","reported_sent")]:
                code, body, _=self.req("POST",route,{"action":action},origin=self.origin)
                self.assertEqual(code,400)
                self.assertIn(b"activation is disabled",body)

    def test_correspondence_api(self):
        from unittest.mock import patch
        active = patch.dict("os.environ", {"PRODUCTION_ACTIVATION":"true"})
        active.start()
        self.addCleanup(active.stop)
        from research_review import ResearchReview
        from datetime import datetime,timezone
        route="/api/correspondence"
        self.assertEqual(self.req("GET",route,auth=False)[0],401)
        self.assertEqual(self.req("GET","/correspondence")[0],200)
        self.assertEqual(json.loads(self.req("GET",route)[1])["rows"],[])
        review=ResearchReview(self.store)
        review.ingest({"mode":"network","email_sent":0,"created_at":datetime.now(timezone.utc).isoformat(),"results":[{"status":"found","company":"Fixture Org","city":"Sacramento","website":"https://example.com/","identity_evidence":"Offline API test","contacts":[{"type":"published_role","email":"finance@example.com","source":"https://example.com/contact"}]}]})
        eid=review.snapshot()["evidence"][0]["evidence_id"]
        review.decide(eid,"accepted",True)
        data={"action":"review","id":eid,"legal_entity":True,"official_site":True,"published_role":True,"independent_source":True,"confirmed":True}
        self.assertEqual(self.req("POST",route,data,origin="https://other.example")[0],403)
        self.assertEqual(self.req("POST",route,{**data,"contact":"Fixture"},origin=self.origin)[0],400)
        self.assertEqual(self.req("POST",route,data,origin=self.origin)[0],200)
        queue="/api/claim-queue"
        assessment={"property_ref":"123","role":"business","size":"unknown","size_verified":False,
            "balance_cents":500000,"owners":1,"pending":0,"paid":0,"shares":False,"property_type":"CK01",
            "requested":True,"available":True,"authority":True,"free_option":True}
        code,payload,_=self.req("POST",queue,{"action":"add","assessment":assessment},origin=self.origin)
        self.assertEqual(code,200)
        claim_id=json.loads(payload)["id"]
        self.assertEqual(self.req("POST",queue,{"action":"next"},origin=self.origin)[0],200)
        start={"action":"start","id":eid,"requested":True,"channel_confirmed":True,"free_option":True,"claim_id":claim_id}
        self.assertEqual(self.req("POST",route,start,origin=self.origin)[0],400)
        case_action={"id":claim_id,"confirmed":True}
        publication={"action":"record_publication",**case_action,"publication_date":"2025-01-01",
            "source":"https://www.sco.ca.gov/fixture-notice.html","controller_possession":True}
        for step in range(3):
            self.assertEqual(self.req("POST",queue,{"action":"confirm_step",**case_action,"step":step},origin=self.origin)[0],200)
        for action in ("agreement","draft"):
            self.assertEqual(self.req("POST",queue,{"action":action,**case_action},origin=self.origin)[0],400)
        self.assertEqual(self.req("POST",queue,publication,origin="https://other.example")[0],403)
        self.assertEqual(self.req("POST",queue,publication,origin=self.origin)[0],200)
        self.assertEqual(self.req("POST",queue,{"action":"draft",**case_action},origin=self.origin)[0],200)
        self.assertEqual(self.req("POST",queue,{"action":"confirm_step",**case_action,"step":3},origin=self.origin)[0],200)
        code,payload,_=self.req("POST",queue,{"action":"agreement",**case_action},origin=self.origin)
        self.assertEqual(code,200)
        self.assertIn("form_investigator_agreement.pdf",json.loads(payload)["form_url"])
        self.assertEqual(self.req("POST",route,{**start,"requested":False},origin=self.origin)[0],400)
        self.assertEqual(self.req("POST",route,start,origin=self.origin)[0],200)
        self.assertEqual(self.req("POST",route,{"action":"prepare","id":eid,"confirmed":True},origin=self.origin)[0],200)
        code,body,_=self.req("POST",route,{"action":"draft","id":eid,"confirmed":True},origin=self.origin)
        self.assertEqual(code,200,body);self.assertFalse(json.loads(body)["sent"])
        self.assertEqual(self.req("POST",route,{"action":"send","id":eid,"confirmed":True},origin=self.origin)[0],400)
        self.assertEqual(self.req("POST",route,{"action":"withdraw","id":eid,"confirmed":True},origin=self.origin)[0],200)
        self.assertEqual(self.req("POST",route,{"action":"draft","id":eid,"confirmed":True},origin=self.origin)[0],400)
    def test_real_contact_intake_locked(self):
        from owner_intake import CONSENT_VERSION
        data={"action":"add","owner_type":"individual","display_name":"Fixture","channel":"email","contact":"fixture@example.com","consent":True,"consent_version":CONSENT_VERSION,"source":"owner_requested","synthetic":False}
        self.assertEqual(self.req("POST","/api/owners",data,origin=self.origin)[0],400)
        self.assertEqual(json.loads(self.req("GET","/api/owners")[1])["inquiries"],[])
    def test_invalid_json_numbers(self):
        status,body,_=self.req("POST","/api/california/score",{"balance_cents":float("nan"),"owners":1,"pending":0,"paid":0,"requested":True},origin=self.origin)
        self.assertEqual(status,400)
    def test_private_security_headers(self):
        status,body,headers=self.req("GET","/api/california")
        self.assertEqual(status,200)
        self.assertEqual(headers["Cross-Origin-Resource-Policy"],"same-origin")
        self.assertIn("camera=()",headers["Permissions-Policy"])
    def test_page_headers(self):
        status,body,headers=self.req("GET","/")
        self.assertEqual(status,200)
        self.assertIn(b"Private pilot",body)
        self.assertEqual(headers["Cache-Control"],"no-store")

if __name__=="__main__": unittest.main()
