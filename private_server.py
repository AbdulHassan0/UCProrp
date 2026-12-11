"""Loopback-only operator server for the synthetic pilot.
Run: python private_server.py --db /path/to/private/pilot.sqlite3
Set RECOVERYDESK_PASSWORD to choose your local password. No live sends or filings.
"""
import argparse
import base64
import binascii
import hmac
import json
import os
from pathlib import Path
from urllib.parse import urlsplit
import secrets
import re
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pilot_store import PilotStore
from research_review import ResearchReview
from business_correspondence import BusinessCorrespondence
from owner_intake import OwnerIntake
from work_desk import WorkDesk
from california_reports import CaliforniaReports
from california_plans import CaliforniaPlans
from claim_queue import ClaimQueue
from phase2_desk import Phase2Desk, get_query
from california_readiness import readiness, VERSION as READINESS_VERSION

MAX_BODY=64*1024
MAX_CONNECTIONS=16

class LocalServer(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self,*args,**kwargs):
        self.slots=threading.BoundedSemaphore(MAX_CONNECTIONS)
        super().__init__(*args,**kwargs)
    def get_request(self):
        conn,addr=super().get_request()
        conn.settimeout(15)
        return conn,addr
    def process_request(self,request,address):
        if not self.slots.acquire(blocking=False):
            try:request.sendall(b'HTTP/1.0 503 Service Unavailable\r\nContent-Length: 0\r\nConnection: close\r\n\r\n')
            except OSError:pass
            finally:self.shutdown_request(request)
            return
        try:super().process_request(request,address)
        except BaseException:
            self.slots.release();raise
    def process_request_thread(self,request,address):
        try:super().process_request_thread(request,address)
        finally:self.slots.release()

def dispatch(store, data):
    if not isinstance(data,dict):
        raise ValueError("Expected JSON object")
    action=data.get("action")
    lead_id=data.get("id")
    if action=="add":
        return {"added":store.add(data.get("id",""),data.get("company",""),data.get("city",""),data.get("value_cents"))}
    if action=="batch_research":
        return {"results":store.batch_research(data.get("ids"))}
    if not isinstance(lead_id,str):
        raise ValueError("Lead ID required")
    handlers={
        "research":lambda:store.research(lead_id),
        "draft":lambda:store.draft(lead_id),
        "approve":lambda:store.approve(lead_id,data.get("reviewed")),
        "simulate_sent":lambda:store.simulate_sent(lead_id),
        "reply":lambda:store.reply(lead_id,data.get("interested")),
        "import_test_reply":lambda:store.import_test_reply(lead_id,base64.b64decode(data.get("message",""),validate=True),data.get("reviewed")),
        "handoff":lambda:store.handoff(lead_id,data.get("ownership"),data.get("free_option"),data.get("authorization")),
        "claim_reported":lambda:store.claim_reported(lead_id,data.get("confirmed")),
        "suppress":lambda:store.suppress(lead_id),
    }
    if action not in handlers: raise ValueError("Unsupported action")
    result=handlers[action]()
    return {"ok":True,**(result if isinstance(result,dict) else {})}

def make_server(store,password,port=8765):
    if os.environ.get("PRODUCTION_ACTIVATION","false")!="false":raise ValueError("Production activation is disabled")
    if not isinstance(password,str) or len(password)<16: raise ValueError("Password must be at least 16 characters")
    expected=("operator:"+password).encode("utf-8")
    page=Path(__file__).with_name("operator.html").read_bytes()
    research_page=Path(__file__).with_name("research.html").read_bytes()
    research=ResearchReview(store)
    correspondence=BusinessCorrespondence(store,research)
    correspondence_page=Path(__file__).with_name('correspondence.html').read_bytes()
    owners=OwnerIntake(store)
    desk=WorkDesk(store)
    california=CaliforniaReports(store)
    ca_plans=CaliforniaPlans(store)
    queue=ClaimQueue(store)
    queue_page=Path(__file__).with_name('claim-queue.html').read_bytes()
    ca_plans_page=Path(__file__).with_name('california-cases.html').read_bytes()
    california_page=Path(__file__).with_name('california.html').read_bytes()
    brand_css=Path(__file__).with_name('procovery.css').read_bytes()
    planner_page=Path(__file__).with_name('california-claim.html').read_bytes().replace(b'href="./"',b'href="/california"')
    score_page=Path(__file__).with_name('recovery-score.html').read_bytes().replace(b'href="./"',b'href="/california"').replace(b'href="claim-assistant.html"',b'href="/claim-assistant.html"')
    assistant_page=Path(__file__).with_name('claim-assistant.html').read_bytes().replace(b'href="./"',b'href="/california"').replace(b'href="recovery-score.html"',b'href="/recovery-score"').replace(b'href="california-claim.html"',b'href="https://claimit.ca.gov/"')
    desk_page=Path(__file__).with_name('workdesk.html').read_bytes()
    owners_page=Path(__file__).with_name('owners.html').read_bytes()
    phase2=Phase2Desk(store)
    phase2_assets={route:(Path(__file__).with_name(name).read_bytes(),mime) for route,name,mime in (("/phase2","phase2.html","text/html; charset=utf-8"),("/phase2.css","phase2.css","text/css; charset=utf-8"),("/phase2.js","phase2.js","application/javascript; charset=utf-8"))}
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass  # Never log request contents or credentials.
        def send_bytes(self,status,body,content_type,challenge=False):
            self.send_response(status)
            self.send_header("Content-Type",content_type)
            self.send_header("Content-Length",str(len(body)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Referrer-Policy","no-referrer")
            self.send_header("X-Frame-Options","DENY")
            self.send_header("Permissions-Policy","camera=(), microphone=(), geolocation=(), payment=()")
            self.send_header("Cross-Origin-Resource-Policy","same-origin")
            self.send_header("Content-Security-Policy","default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
            if challenge: self.send_header("WWW-Authenticate",'Basic realm="Procovery local pilot", charset="UTF-8"')
            self.end_headers()
            self.wfile.write(body)
        def send_json(self,status,obj,challenge=False):
            self.send_bytes(status,json.dumps(obj).encode(),"application/json; charset=utf-8",challenge)
        def allowed(self):
            host=f"127.0.0.1:{self.server.server_port}"
            if self.headers.get("Host")!=host:
                self.send_json(403,{"error":"Loopback Host required"});return False
            header=self.headers.get("Authorization","")
            try:
                auth=base64.b64decode(header[6:],validate=True) if header.startswith("Basic ") else b""
            except (ValueError,binascii.Error): auth=b""
            if not hmac.compare_digest(auth,expected):
                self.send_json(401,{"error":"Authentication required"},True);return False
            return True
        def do_GET(self):
            if not self.allowed(): return
            path=urlsplit(self.path).path
            if path=="/": self.send_bytes(200,page,"text/html; charset=utf-8")
            elif path in phase2_assets:
                body,mime=phase2_assets[path];self.send_bytes(200,body,mime)
            elif path in ("/api/phase2/summary","/api/phase2/leads","/api/phase2/case"):
                try:
                    q=get_query(urlsplit(self.path).query)
                    if path.endswith("/summary") and not q:result=phase2.summary()
                    elif path.endswith("/leads"):result=phase2.list(q)
                    elif path.endswith("/case") and set(q)=={"id"}:result=phase2.detail(q["id"])
                    else:raise ValueError("Invalid TEST query")
                    self.send_json(200,result)
                except (ValueError,TypeError,KeyError):self.send_json(400,{"error":"Invalid TEST query or case"})
                except Exception:self.send_json(500,{"error":"TEST query failed; no details exposed"})
            elif path=="/claim-queue": self.send_bytes(200,queue_page,"text/html; charset=utf-8")
            elif path=="/api/claim-queue": self.send_json(200,queue.snapshot())
            elif path=="/california/cases": self.send_bytes(200,ca_plans_page,"text/html; charset=utf-8")
            elif path=="/api/california/cases": self.send_json(200,ca_plans.snapshot())
            elif path=="/procovery.css": self.send_bytes(200,brand_css,"text/css; charset=utf-8")
            elif path=="/california-claim.html": self.send_bytes(200,planner_page,"text/html; charset=utf-8")
            elif path=="/claim-assistant.html": self.send_bytes(200,assistant_page,"text/html; charset=utf-8")
            elif path in ("/recovery-score","/recovery-score.html"): self.send_bytes(200,score_page,"text/html; charset=utf-8")
            elif path=="/california": self.send_bytes(200,california_page,"text/html; charset=utf-8")
            elif path=="/api/california": self.send_json(200,california.snapshot())
            elif path=="/desk": self.send_bytes(200,desk_page,"text/html; charset=utf-8")
            elif path=="/api/desk": self.send_json(200,desk.snapshot())
            elif path=="/correspondence": self.send_bytes(200,correspondence_page,"text/html; charset=utf-8")
            elif path=="/api/correspondence": self.send_json(200,correspondence.snapshot())
            elif path=="/research": self.send_bytes(200,research_page,"text/html; charset=utf-8")
            elif path=="/owners": self.send_bytes(200,owners_page,"text/html; charset=utf-8")
            elif path=="/api/owners": self.send_json(200,owners.snapshot())
            elif path=="/api/research": self.send_json(200,research.snapshot())
            elif path=="/api/state":
                self.send_json(200,store.snapshot()|{"due":store.due()})
            elif re.fullmatch(r"/api/review/DEMO-[0-9]{3,8}\.eml", path):
                try:
                    msg=store.review_message(path.split("/")[-1][:-4])
                    self.send_bytes(200,msg,"application/octet-stream")
                except ValueError as e:
                    self.send_json(400,{"error":str(e)})
            else: self.send_json(404,{"error":"Unknown route"})
        def do_POST(self):
            if not self.allowed(): return
            if self.path not in ("/api/action","/api/research","/api/owners","/api/desk","/api/california","/api/california/score","/api/california/cases","/api/correspondence","/api/claim-queue","/api/phase2/action"):
                self.send_json(404,{"error":"Unknown route"});return
            if self.headers.get("Origin")!=f"http://127.0.0.1:{self.server.server_port}":
                self.send_json(403,{"error":"Same-origin request required"});return
            if self.headers.get("Content-Type","").split(";")[0]!="application/json":
                self.send_json(415,{"error":"JSON required"});return
            try:
                if self.headers.get("Transfer-Encoding") is not None:raise ValueError("Transfer encoding not supported")
                lengths=self.headers.get_all("Content-Length",[])
                if len(lengths)!=1 or not re.fullmatch(r"[0-9]{1,6}",lengths[0]):raise ValueError("Invalid request size")
                n=int(lengths[0])
                if not 0<n<=MAX_BODY: raise ValueError("Invalid request size")
                raw=self.rfile.read(n)
                if len(raw)!=n:raise ValueError("Incomplete request")
                data=json.loads(raw,parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Invalid JSON number")))
                restricted = {
                    "/api/claim-queue": {"agreement", "draft"},
                    "/api/correspondence": {"prepare", "draft", "reported_sent"},
                }
                if (isinstance(data, dict) and data.get("action") in restricted.get(self.path, ())
                        and os.environ.get("PRODUCTION_ACTIVATION", "false") != "true"):
                    raise ValueError("Production activation is disabled")
                if self.path=="/api/phase2/action":
                    result=phase2.action(data)
                elif self.path=="/api/claim-queue":
                    if not isinstance(data,dict):raise ValueError("Expected object")
                    action=data.get("action")
                    if action=="add" and set(data)=={"action","assessment"} and isinstance(data["assessment"],dict):
                        result=queue.add(data["assessment"])
                    elif action=="next" and set(data)=={"action"}:
                        result=queue.next()
                    elif action=="confirm_step" and set(data)=={"action","id","confirmed","step"}:
                        result=queue.action(data["id"],action,data["confirmed"],data["step"])
                    elif action=="record_publication" and set(data)=={
                        "action","id","confirmed","publication_date","source","controller_possession"
                    }:
                        result=queue.record_publication(
                            data["id"],data["confirmed"],data["publication_date"],
                            data["source"],data["controller_possession"],
                        )
                    elif action in ("agreement","draft","skip","withdraw") and set(data)=={"action","id","confirmed"}:
                        result=queue.action(data["id"],action,data["confirmed"])
                    else:raise ValueError("Unsupported queue action or fields")
                elif self.path=="/api/correspondence":
                    if not isinstance(data,dict):raise ValueError("Expected object")
                    action=data.get("action");eid=data.get("id")
                    if action=="review":
                        fields={"action","id","legal_entity","official_site","published_role","independent_source","confirmed"}
                        if set(data)!=fields:raise ValueError("Unexpected review fields")
                        result=correspondence.review(eid,data["legal_entity"],data["official_site"],data["published_role"],data["independent_source"],data["confirmed"])
                    elif action=="start":
                        if set(data)!={"action","id","requested","channel_confirmed","free_option","claim_id"}:raise ValueError("Unexpected request fields")
                        result=correspondence.start(eid,data["requested"],data["channel_confirmed"],data["free_option"],data["claim_id"])
                    elif action=="draft":
                        if set(data)!={"action","id","confirmed"} or data["confirmed"] is not True:raise ValueError("Explicit draft review required")
                        result=correspondence.draft(eid)
                    elif action in ("prepare","reported_sent","replied","close","withdraw"):
                        if set(data)!={"action","id","confirmed"}:raise ValueError("Unexpected correspondence fields")
                        result=correspondence.step(eid,action,data["confirmed"])
                    else:raise ValueError("Unsupported correspondence action; no sending available")
                elif self.path=="/api/california/cases":
                    if not isinstance(data,dict):raise ValueError("Expected object")
                    action=data.get("action")
                    if action=="add":
                        if set(data)!={"action","role","status","requested","free_option"}:raise ValueError("Unexpected fields")
                        result=ca_plans.add(data["role"],data["status"],data["requested"],data["free_option"])
                    else:
                        if set(data)-{"action","id","confirmed","status"}:raise ValueError("Unexpected fields")
                        result=ca_plans.advance(data.get("id"),action,data.get("confirmed"),data.get("status"))
                elif self.path=="/api/california/score":
                    fields={"balance_cents","owners","pending","paid","requested"}
                    if not isinstance(data,dict) or set(data)!=fields or data.get("requested") is not True:
                        raise ValueError("Only customer-requested assessment with four numerical fields is accepted")
                    values=[data[k] for k in ("balance_cents","owners","pending","paid")]
                    if any(type(v) is not int or v<0 for v in values) or values[0]>10**13 or any(v>10**9 for v in values[1:]):
                        raise ValueError("Invalid assessment fields")
                    result={"score":readiness(*values),"version":READINESS_VERSION,"probability":False,"stored":False}
                elif self.path=="/api/california":
                    if not isinstance(data,dict):raise ValueError("Expected object")
                    action=data.get("action")
                    if action=="import":result=california.ingest(data.get("report"),confirmed=data.get("confirmed"))
                    else:raise ValueError("Unsupported California action")
                elif self.path=="/api/desk":
                    if not isinstance(data,dict):raise ValueError("Expected object")
                    action=data.get("action")
                    if action=="defer":desk.defer(data.get("key"),data.get("until"))
                    elif action=="resume":desk.resume(data.get("key"))
                    elif action=="case":desk.record_case(data.get("id"),data.get("stage"),data.get("confirmed"))
                    else:raise ValueError("Unsupported desk action")
                    result={"ok":True}
                elif self.path=="/api/owners":
                    if not isinstance(data,dict):raise ValueError("Expected object")
                    action=data.get("action")
                    id=data.get("id")
                    if action=="add":
                        if data.get("synthetic") is not True:raise ValueError("Real contact intake disabled pending production privacy review")
                        result={"id":owners.add(data.get("owner_type"),data.get("display_name"),data.get("channel"),data.get("contact"),data.get("consent"),data.get("consent_version"),data.get("source"),data.get("synthetic",False))}
                    elif action=="review":
                        owners.review(id,data.get("request_confirmed"),data.get("role_confirmed"));result={"ok":True}
                    elif action=="handoff":result=owners.handoff(id,data.get("free_option"),data.get("claimant_files"))
                    elif action=="withdraw":owners.withdraw(id);result={"ok":True}
                    elif action=="close":owners.close(id);result={"ok":True}
                    else:raise ValueError("Unsupported owner action")
                elif self.path=="/api/research":
                    if not isinstance(data,dict):raise ValueError("Expected object")
                    action=data.get("action")
                    if action=="import":result=research.ingest(data.get("report"))
                    elif action=="decide":
                        research.decide(data.get("id"),data.get("decision"),data.get("reviewed"));result={"ok":True}
                    elif action=="suppress":
                        research.suppress(data.get("id"));result={"ok":True}
                    else:raise ValueError("Unsupported research action")
                else:result=dispatch(store,data)
                self.send_json(200,result)
            except (socket.timeout,TimeoutError):
                self.close_connection=True
            except (ValueError,TypeError,KeyError) as e:
                self.send_json(400,{"error":str(e)[:200]})
            except Exception:
                self.send_json(500,{"error":"Operation failed; no details exposed"})
    return LocalServer(("127.0.0.1",port),Handler)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--db",default="private_data/pilot.sqlite3")
    parser.add_argument("--port",type=int,default=8765)
    parser.add_argument("--seed-demo",action="store_true",help="Explicitly seed fictional Texas leads; default workspace is empty")
    args=parser.parse_args()
    path=Path(args.db).expanduser()
    path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    if os.name=="posix": os.umask(0o077)
    store=PilotStore(path)
    for args_ in ([("DEMO-001","Demo Alpha Manufacturing LLC","Houston",2750000),("DEMO-002","Demo Cedar Logistics LLC","Dallas",1250000),("DEMO-003","Demo Bayou Supply Inc.","Beaumont",880000),("DEMO-004","Demo Summit Services LLC","Austin",500000)] if args.seed_demo else []):
        store.add(*args_)
    password=os.environ.get("RECOVERYDESK_PASSWORD") or secrets.token_urlsafe(24)
    server=make_server(store,password,args.port)
    print(f"California operations: http://127.0.0.1:{server.server_port}/california")
    print("User: operator")
    if "RECOVERYDESK_PASSWORD" not in os.environ:print("Temporary local password:",password)
    else:print("Password configured via environment (not printed).")
    print("Synthetic records only; never expose this server to the internet.")
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()

if __name__=="__main__": main()
