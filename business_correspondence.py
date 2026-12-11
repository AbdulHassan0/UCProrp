"""Private business-contact confidence and requested correspondence.
No personal contact discovery, automatic sending, or claim/fee promises.
All identity and permission assertions are operator-reviewed, not independently verified.
"""
import re
from datetime import datetime,timezone,timedelta
from research_review import now,stamp,timestamp
from california_compliance import require_publication
from claim_queue import ClaimQueue
SCHEMA="""
CREATE TABLE IF NOT EXISTS contact_checks(
 evidence_id TEXT PRIMARY KEY REFERENCES research_evidence(evidence_id),
 legal_entity INTEGER NOT NULL CHECK(legal_entity IN (0,1)),
 official_site INTEGER NOT NULL CHECK(official_site IN (0,1)),
 published_role INTEGER NOT NULL CHECK(published_role IN (0,1)),
 independent_source INTEGER NOT NULL CHECK(independent_source IN (0,1)),
 reviewed_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS business_threads(
 evidence_id TEXT PRIMARY KEY REFERENCES research_evidence(evidence_id),
 domain TEXT NOT NULL UNIQUE,
 stage TEXT NOT NULL CHECK(stage IN ('requested','prepared','reported_sent','replied','closed','withdrawn')),
 requested_at TEXT NOT NULL,
 updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS business_thread_claims(
 evidence_id TEXT PRIMARY KEY REFERENCES business_threads(evidence_id),
 claim_id TEXT NOT NULL UNIQUE REFERENCES assistant_claims(id)
);
CREATE TABLE IF NOT EXISTS business_thread_events(
 seq INTEGER PRIMARY KEY,
 evidence_id TEXT NOT NULL,
 event TEXT NOT NULL,
 at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS business_thread_events_no_update BEFORE UPDATE ON business_thread_events
 BEGIN SELECT RAISE(ABORT,'append only'); END;
CREATE TRIGGER IF NOT EXISTS business_thread_events_no_delete BEFORE DELETE ON business_thread_events
 BEGIN SELECT RAISE(ABORT,'append only'); END;
"""
SUBJECT="Procovery — requested information"
BODY="""Thank you for requesting information about unclaimed property.

Procovery is an independent pilot, not a government agency. You can search for and claim California unclaimed property directly through the State Controller at no charge: https://claimit.ca.gov/

If you would like help understanding the official instructions, please reply with your general question. Do not send Social Security numbers, identification documents, bank details or passwords by email.

We are not offering a paid investigator agreement or filing claims on your behalf during this pilot. If you no longer wish to hear from us, please let us know.

Procovery"""
def score(row):
    if not row:return None
    return 3*row["legal_entity"]+2*row["official_site"]+2*row["published_role"]+2*row["independent_source"]
class BusinessCorrespondence:
    def __init__(self,store,research):
        self.store=store;self.research=research
        ClaimQueue(store)
        with store.tx() as c:c.executescript(SCHEMA)
    def event(self,c,eid,event):
        c.execute("INSERT INTO business_thread_events(evidence_id,event,at) VALUES(?,?,?)",(eid,event,stamp()))
    def evidence(self,c,eid):
        if not isinstance(eid,str) or not re.fullmatch(r"[a-f0-9]{64}",eid):raise ValueError("Invalid evidence reference")
        r=c.execute("SELECT * FROM research_evidence WHERE evidence_id=?",(eid,)).fetchone()
        if r is None:raise ValueError("Evidence not found")
        return r
    def active(self,c,r):
        host=r["email"].split("@")[1]
        if r["state"]!="accepted" or c.execute("SELECT 1 FROM research_suppression WHERE domain=?",(host,)).fetchone():
            raise ValueError("Accepted, unsuppressed business evidence required")
        timestamp(r["observed_at"])
        return host
    def review(self,eid,legal_entity,official_site,published_role,independent_source,confirmed):
        flags=[legal_entity,official_site,published_role,independent_source]
        if confirmed is not True or any(type(f) is not bool for f in flags):raise ValueError("Explicit review and four boolean checks required")
        with self.store.tx() as c:
            r=self.evidence(c,eid);self.active(c,r)
            c.execute("INSERT INTO contact_checks VALUES(?,?,?,?,?,?) ON CONFLICT(evidence_id) DO UPDATE SET legal_entity=excluded.legal_entity,official_site=excluded.official_site,published_role=excluded.published_role,independent_source=excluded.independent_source,reviewed_at=excluded.reviewed_at",(eid,*map(int,flags),stamp()))
            self.event(c,eid,"confidence_reviewed")
        return {"score":3*legal_entity+2*official_site+2*published_role+2*independent_source,"email_validity_verified":False}
    def ready(self,c,r):
        host=self.active(c,r)
        checks=c.execute("SELECT * FROM contact_checks WHERE evidence_id=?",(r["evidence_id"],)).fetchone()
        if score(checks) is None or score(checks)<9:raise ValueError("All four contact evidence checks required")
        timestamp(checks["reviewed_at"])
        return host
    def require_linked_publication(self, c, eid):
        link = c.execute("SELECT claim_id FROM business_thread_claims WHERE evidence_id=?", (eid,)).fetchone()
        require_publication(c, link["claim_id"] if link else None, business=True)

    def start(self,eid,requested,channel_confirmed,free_option,claim_id=None):
        if requested is not True or channel_confirmed is not True or free_option is not True:
            raise ValueError("Actual request, authorized role mailbox and free state option must be confirmed")
        with self.store.tx() as c:
            r=self.evidence(c,eid);host=self.ready(c,r)
            if c.execute("SELECT 1 FROM business_threads WHERE domain=?",(host,)).fetchone():
                raise ValueError("A pilot correspondence thread already exists for this organization")
            require_publication(c,claim_id,business=True)
            if c.execute("SELECT 1 FROM business_thread_claims WHERE claim_id=?", (claim_id,)).fetchone():
                raise ValueError("A correspondence thread already exists for this case")
            at=stamp()
            c.execute("INSERT INTO business_threads VALUES(?,?,?,?,?)",(eid,host,"requested",at,at))
            c.execute("INSERT INTO business_thread_claims VALUES(?,?)", (eid,claim_id))
            self.event(c,eid,"request_confirmed")
        return {"ok":True}
    def step(self,eid,action,confirmed):
        if confirmed is not True:raise ValueError("Explicit confirmation required")
        with self.store.tx() as c:
            r=self.evidence(c,eid)
            t=c.execute("SELECT * FROM business_threads WHERE evidence_id=?",(eid,)).fetchone()
            if not t or t["stage"] in {"withdrawn","closed"}:raise ValueError("Active thread required")
            stage=t["stage"]
            if action=="withdraw":
                new="withdrawn"
                host=t["domain"]
                c.execute("INSERT OR IGNORE INTO research_suppression VALUES(?,?)",(host,stamp()))
                for e in c.execute("SELECT evidence_id FROM research_evidence WHERE substr(email,instr(email,'@')+1)=? AND state!='suppressed'",(host,)).fetchall():
                    c.execute("UPDATE research_evidence SET state='suppressed' WHERE evidence_id=?",(e["evidence_id"],))
                    self.research.event(c,e["evidence_id"],"suppressed")
            elif action=="close":new="closed"
            elif action=="prepare" and stage=="requested":
                self.require_linked_publication(c,eid)
                self.ready(c,r);timestamp(t["requested_at"]);new="prepared"
            elif action=="reported_sent" and stage=="prepared":
                self.require_linked_publication(c,eid)
                self.ready(c,r);timestamp(t["requested_at"]);new="reported_sent"
            elif action=="replied" and stage=="reported_sent":new="replied"
            else:raise ValueError("Invalid correspondence transition")
            c.execute("UPDATE business_threads SET stage=?,updated_at=? WHERE evidence_id=?",(new,stamp(),eid))
            self.event(c,eid,new)
        return {"ok":True}
    def draft(self,eid):
        with self.store.tx() as c:
            r=self.evidence(c,eid);self.ready(c,r)
            t=c.execute("SELECT * FROM business_threads WHERE evidence_id=?",(eid,)).fetchone()
            if not t or t["stage"]!="prepared":raise ValueError("Prepared, unsent requested correspondence required")
            self.require_linked_publication(c,eid)
            timestamp(t["requested_at"])
            return {"to":r["email"],"subject":SUBJECT,"body":BODY,"sent":False}
    def snapshot(self):
        with self.store.tx() as c:
            rows=[]
            for r in c.execute("SELECT e.evidence_id,e.company,e.city,e.email,e.source,e.website,e.identity_evidence,e.state,e.observed_at,k.legal_entity,k.official_site,k.published_role,k.independent_source,k.reviewed_at AS checked_at,t.stage,t.requested_at,t.updated_at FROM research_evidence e LEFT JOIN contact_checks k USING(evidence_id) LEFT JOIN business_threads t USING(evidence_id) WHERE e.state='accepted' OR t.stage IS NOT NULL ORDER BY coalesce(t.updated_at,e.observed_at) DESC LIMIT 200"):
                d=dict(r)
                d["confidence"]=score(d) if d["checked_at"] else None
                d["email_validity_verified"]=False
                d["eligible"]=False
                try:
                    self.ready(c,r)
                    if d["requested_at"]:
                        self.require_linked_publication(c,r["evidence_id"])
                        timestamp(d["requested_at"])
                    d["eligible"]=True
                except ValueError:pass
                rows.append(d)
            counts=dict(c.execute("SELECT count(*) AS threads,count(CASE WHEN stage='requested' THEN 1 END) AS requested,count(CASE WHEN stage='prepared' THEN 1 END) AS prepared,count(CASE WHEN stage='reported_sent' THEN 1 END) AS awaiting_reply,count(CASE WHEN stage='replied' THEN 1 END) AS replied FROM business_threads").fetchone())
        return {"rows":rows,"counts":counts,"live_sending":False,"verified_delivery_count":None}
