"""Private review of authorized business contact research, separate from demo leads.
No property claims, messaging, or personal mailbox collection in this module.
"""
import hashlib
import json
import re
import sqlite3
from datetime import datetime, timezone, timedelta
from pilot_engine import domain, org, ROLES

SCHEMA = """
CREATE TABLE IF NOT EXISTS research_evidence(
 evidence_id TEXT PRIMARY KEY, company TEXT NOT NULL, city TEXT NOT NULL,
 website TEXT NOT NULL, email TEXT NOT NULL, source TEXT NOT NULL,
 identity_evidence TEXT NOT NULL, observed_at TEXT NOT NULL,
 state TEXT NOT NULL DEFAULT 'pending', reviewed_at TEXT,
 CHECK(state IN ('pending','accepted','rejected','suppressed'))
);
CREATE INDEX IF NOT EXISTS research_company_idx ON research_evidence(company, city);
CREATE TABLE IF NOT EXISTS research_suppression(
 domain TEXT PRIMARY KEY, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS research_events(
 seq INTEGER PRIMARY KEY, evidence_id TEXT NOT NULL, event TEXT NOT NULL, at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS research_events_no_update BEFORE UPDATE ON research_events
BEGIN SELECT RAISE(ABORT,'append only'); END;
CREATE TRIGGER IF NOT EXISTS research_events_no_delete BEFORE DELETE ON research_events
BEGIN SELECT RAISE(ABORT,'append only'); END;
"""
def now():
    return datetime.now(timezone.utc)
def stamp():
    return now().isoformat()
def validate_text(v,limit):
    if not isinstance(v,str) or not v.strip() or len(v)>limit or any(ord(c)<32 for c in v):
        raise ValueError("Missing or invalid evidence field")
    return v.strip()
def timestamp(v):
    try: t=datetime.fromisoformat(v)
    except (TypeError,ValueError):raise ValueError("Invalid research timestamp")
    if t.tzinfo is None: raise ValueError("Timezone required")
    t=t.astimezone(timezone.utc)
    if t>now()+timedelta(minutes=5) or t<now()-timedelta(days=30):
        raise ValueError("Research must be current (within 30 days)")
    return t.isoformat()

def parse_report(report):
    if not isinstance(report,dict) or report.get("mode")!="network" or report.get("email_sent")!=0:
        raise ValueError("Only completed network research reports are accepted")
    observed=timestamp(report.get("created_at"))
    results=report.get("results")
    if not isinstance(results,list) or len(results)>25:
        raise ValueError("Invalid research batch")
    rows=[]
    for item in results:
        if not isinstance(item,dict):raise ValueError("Invalid result")
        if item.get("status")!="found":continue
        company=validate_text(item.get("company"),160)
        city=validate_text(item.get("city"),100)
        website=validate_text(item.get("website"),500)
        host=domain(website)
        if host.endswith(".example") or host.endswith(".test") or host.endswith(".invalid"):
            raise ValueError("Synthetic evidence belongs in the demo workspace")
        identity=validate_text(item.get("identity_evidence"),500)
        contacts=item.get("contacts")
        if not isinstance(contacts,list) or not 1<=len(contacts)<=20:
            raise ValueError("Invalid contact evidence list")
        for c in contacts:
            if not isinstance(c,dict) or c.get("type")!="published_role":
                raise ValueError("Only published business role evidence is accepted")
            email=validate_text(c.get("email"),254).lower()
            if not re.fullmatch(r"[a-z]+@[a-z0-9.-]+\.[a-z]{2,}",email):
                raise ValueError("Invalid role mailbox")
            local,mailhost=email.split("@")
            source=validate_text(c.get("source"),500)
            if local not in ROLES or mailhost!=host or domain(source)!=host:
                raise ValueError("Contact and evidence must match verified business domain")
            key=json.dumps([org(company),org(city),host,email,source,identity,observed],separators=(",",":"))
            eid=hashlib.sha256(key.encode()).hexdigest()
            rows.append((eid,company,city,website,email,source,identity,observed))
    return rows

class ResearchReview:
    def __init__(self,store):
        self.store=store
        with store.tx() as c:c.executescript(SCHEMA)
    def event(self,c,eid,event):
        c.execute("INSERT INTO research_events(evidence_id,event,at) VALUES(?,?,?)",(eid,event,stamp()))
    def ingest(self,report):
        from hygiene_gate import require_operational_data
        require_operational_data()
        rows=parse_report(report)
        inserted=0
        with self.store.tx() as c:
            for row in rows:
                host=row[4].rsplit("@",1)[1]
                suppressed=c.execute("SELECT 1 FROM research_suppression WHERE domain=?",(host,)).fetchone()
                state="suppressed" if suppressed else "pending"
                result=c.execute("INSERT OR IGNORE INTO research_evidence(evidence_id,company,city,website,email,source,identity_evidence,observed_at,state) VALUES(?,?,?,?,?,?,?,?,?)",row+(state,))
                if result.rowcount:
                    inserted+=1;self.event(c,row[0],"imported_"+state)
        return {"inserted":inserted,"duplicate_records":len(rows)-inserted}
    def decide(self,eid,decision,reviewed):
        if decision not in {"accepted","rejected"} or reviewed is not True:
            raise ValueError("Explicit evidence review required")
        with self.store.tx() as c:
            row=c.execute("SELECT * FROM research_evidence WHERE evidence_id=?",(eid,)).fetchone()
            if not row or row["state"]!="pending":raise ValueError("Pending evidence required")
            if decision=="accepted":timestamp(row["observed_at"])
            c.execute("UPDATE research_evidence SET state=?,reviewed_at=? WHERE evidence_id=?",(decision,stamp(),eid))
            self.event(c,eid,decision)
    def suppress(self,eid):
        with self.store.tx() as c:
            row=c.execute("SELECT email FROM research_evidence WHERE evidence_id=?",(eid,)).fetchone()
            if not row:raise ValueError("Unknown evidence")
            host=row["email"].split("@")[1]
            c.execute("INSERT OR IGNORE INTO research_suppression VALUES(?,?)",(host,stamp()))
            ids=c.execute("SELECT evidence_id FROM research_evidence WHERE substr(email,instr(email,'@')+1)=? AND state!='suppressed'",(host,)).fetchall()
            for item in ids:
                c.execute("UPDATE research_evidence SET state='suppressed' WHERE evidence_id=?",(item["evidence_id"],))
                self.event(c,item["evidence_id"],"suppressed")
    def snapshot(self):
        with self.store.tx() as c:
            rows=[dict(r) for r in c.execute("SELECT * FROM research_evidence ORDER BY observed_at DESC,evidence_id LIMIT 500")]
        for r in rows:
            r["stale"]=datetime.fromisoformat(r["observed_at"])<now()-timedelta(days=30)
        return {"research_only":True,"outreach_enabled":False,"evidence":rows}
