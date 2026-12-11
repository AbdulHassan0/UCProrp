"""Persistent private RecoveryDesk pilot. No live outreach or claim submission.
SQLite data belongs on a private machine, never GitHub. Production is locked.
"""
import sqlite3
import json
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
from pathlib import Path
from email.message import EmailMessage
from email import policy
import re
from pilot_engine import org, domain, ROLES, CLAIM_URL

def utcnow():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()

SCHEMA = """
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS leads(
 id TEXT PRIMARY KEY, company TEXT NOT NULL, company_key TEXT NOT NULL,
 city TEXT NOT NULL, value_cents INTEGER CHECK(value_cents>=0), source TEXT NOT NULL,
 synthetic INTEGER NOT NULL CHECK(synthetic=1),
 stage TEXT NOT NULL DEFAULT 'candidate', suppressed INTEGER NOT NULL DEFAULT 0,
 updated TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS contacts(
 lead_id TEXT PRIMARY KEY REFERENCES leads(id), email TEXT NOT NULL,
 website TEXT NOT NULL, source TEXT NOT NULL, identity_evidence TEXT NOT NULL,
 discovered_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS drafts(
 lead_id TEXT PRIMARY KEY REFERENCES leads(id), company_key TEXT NOT NULL UNIQUE,
 email TEXT NOT NULL UNIQUE, subject TEXT NOT NULL, body TEXT NOT NULL,
 approved_at TEXT, sent_demo_at TEXT, followup_at TEXT
);
CREATE TABLE IF NOT EXISTS reply_receipts(
 message_id TEXT PRIMARY KEY, lead_id TEXT NOT NULL REFERENCES leads(id),
 digest TEXT NOT NULL, classification TEXT NOT NULL, received_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS suppression(
 kind TEXT NOT NULL, value TEXT NOT NULL, created TEXT NOT NULL,
 PRIMARY KEY(kind,value)
);
CREATE TABLE IF NOT EXISTS audit(
 seq INTEGER PRIMARY KEY AUTOINCREMENT, lead_id TEXT REFERENCES leads(id),
 event TEXT NOT NULL, at TEXT NOT NULL, detail TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit
BEGIN SELECT RAISE(ABORT,'audit is append only'); END;
CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON audit
BEGIN SELECT RAISE(ABORT,'audit is append only'); END;
"""

class PilotStore:
    def __init__(self, path):
        self.path = str(path)
        if self.path == ":memory:":
            raise ValueError("Use a private persistent database path")
        with self.tx() as c:
            c.executescript(SCHEMA)

    @contextmanager
    def tx(self):
        c = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        c.row_factory = sqlite3.Row
        try:
            c.execute("PRAGMA foreign_keys=ON")
            c.execute("BEGIN IMMEDIATE")
            yield c
            c.commit()
        except BaseException:
            c.rollback()
            raise
        finally:
            c.close()

    def _row(self,c,id):
        row=c.execute("SELECT * FROM leads WHERE id=?", (id,)).fetchone()
        if row is None: raise ValueError("Unknown lead")
        return row

    def _blocked(self,c,lead,email=None):
        if lead["suppressed"]: return True
        if c.execute("SELECT 1 FROM suppression WHERE kind='company' AND value=?", (lead["company_key"],)).fetchone(): return True
        return bool(email and c.execute("SELECT 1 FROM suppression WHERE kind='domain' AND value=?", (email.rsplit("@",1)[1],)).fetchone())

    def _require(self,c,id,stage):
        lead=self._row(c,id)
        contact=c.execute("SELECT email FROM contacts WHERE lead_id=?", (id,)).fetchone()
        if self._blocked(c,lead,contact["email"] if contact else None):
            raise ValueError("Suppressed lead")
        if lead["stage"]!=stage or lead["value_cents"] is None or lead["value_cents"]<500000:
            raise ValueError("Invalid stage or ineligible lead")
        return lead

    def _audit(self,c,id,event,detail=None):
        c.execute("INSERT INTO audit(lead_id,event,at,detail) VALUES(?,?,?,?)",
                  (id,event,utcnow(),json.dumps(detail or {},sort_keys=True)))

    def _advance(self,c,id,stage):
        c.execute("UPDATE leads SET stage=?,updated=? WHERE id=?", (stage,utcnow(),id))
        self._audit(c,id,stage)

    def add(self,id,company,city,value_cents,source="Synthetic fixture"):
        if not re.fullmatch(r"DEMO-[0-9]{3,8}",id) or not re.fullmatch(r"(?:Demo [A-Za-z0-9 .&-]{1,65}|TEST Owner [0-9]{4})",company):
            raise ValueError("Synthetic records only")
        if city not in {"Houston","Dallas","Austin","Beaumont","El Paso","Fort Worth","San Antonio","Other"}:
            raise ValueError("Unsupported city")
        if value_cents is not None and (type(value_cents) is not int or not 0<=value_cents<=99_999_999_999):
            raise ValueError("Invalid value")
        if source!="Synthetic fixture": raise ValueError("Synthetic source only")
        with self.tx() as c:
            old=c.execute("SELECT * FROM leads WHERE id=?", (id,)).fetchone()
            if old:
                if (old["company"],old["city"],old["value_cents"])!=(company,city,value_cents):
                    raise ValueError("Conflicting duplicate ID")
                return False
            blocked=bool(c.execute("SELECT 1 FROM suppression WHERE kind='company' AND value=?", (org(company),)).fetchone())
            c.execute("INSERT INTO leads(id,company,company_key,city,value_cents,source,synthetic,suppressed,updated) VALUES(?,?,?,?,?,?,1,?,?)",(id,company,org(company),city,value_cents,source,int(blocked),utcnow()))
            self._audit(c,id,"candidate")
            return True

    def research(self,id):
        # Deliberate fixture, never presented as real network evidence.
        from pilot_engine import match_website, extract_contacts
        with self.tx() as c:
            lead=self._require(c,id,"candidate")
            host=id.lower()+".example"
            website="https://"+host+"/"
            page=website+"contact"
            directory=[{"company":lead["company"],"city":lead["city"],"url":website,"approved":True,"evidence":"Synthetic exact-name/city directory fixture"}]
            verified=match_website(lead["company"],lead["city"],directory)
            html='<p>info@'+host+'</p><a href="mailto:finance@'+host+'">Finance</a><p>person@'+host+'</p>'
            contacts=extract_contacts(verified["url"],page,html,True)
            contact=contacts[0]
            if self._blocked(c,lead,contact["email"]): raise ValueError("Suppressed domain")
            c.execute("INSERT INTO contacts VALUES(?,?,?,?,?,?)",(id,contact["email"],website,page,verified["evidence"],utcnow()))
            self._advance(c,id,"contact_found")

    def batch_research(self,ids):
        if not isinstance(ids,list) or len(ids)>25 or not all(isinstance(x,str) for x in ids):
            raise ValueError("Batch must contain at most 25 lead IDs")
        result=[]
        for id in dict.fromkeys(ids):
            try:
                self.research(id)
                result.append({"id":id,"status":"contact_found"})
            except ValueError as e:
                result.append({"id":id,"status":"skipped","reason":str(e)})
        return result

    def draft(self,id):
        with self.tx() as c:
            lead=self._require(c,id,"contact_found")
            contact=c.execute("SELECT * FROM contacts WHERE lead_id=?", (id,)).fetchone()
            if not contact: raise ValueError("Missing evidence")
            if c.execute("SELECT 1 FROM drafts WHERE company_key=? OR email=?", (lead["company_key"],contact["email"])).fetchone():
                raise ValueError("Existing company or email draft")
            subject="DEMO — Possible Texas unclaimed property"
            body=("DEMO — DO NOT SEND\n\nHello "+lead["company"]+",\n"
                  "A fictional Texas listing suggests property may be associated with your company. "
                  "You can verify and recover property directly from the state for free at "+CLAIM_URL+". "
                  "We are a private business, not a government agency. Optional assistance requires a separate agreement. "
                  "No recovery is guaranteed.\n[Verified sender and postal address]\n[Working opt-out instructions]")
            c.execute("INSERT INTO drafts(lead_id,company_key,email,subject,body) VALUES(?,?,?,?,?)",(id,lead["company_key"],contact["email"],subject,body))
            self._advance(c,id,"draft_review")

    def approve(self,id,reviewed):
        if reviewed is not True: raise ValueError("Explicit review required")
        with self.tx() as c:
            self._require(c,id,"draft_review")
            c.execute("UPDATE drafts SET approved_at=? WHERE lead_id=?", (utcnow(),id))
            self._advance(c,id,"approved_demo")

    def simulate_sent(self,id):
        with self.tx() as c:
            self._require(c,id,"approved_demo")
            now=datetime.now(timezone.utc).replace(microsecond=0)
            c.execute("UPDATE drafts SET sent_demo_at=?,followup_at=? WHERE lead_id=?", (now.isoformat(),(now+timedelta(days=7)).isoformat(),id))
            self._advance(c,id,"sent_demo")

    def reply(self,id,interested):
        if type(interested) is not bool: raise ValueError("Explicit response required")
        with self.tx() as c:
            self._require(c,id,"sent_demo")
            c.execute("UPDATE drafts SET followup_at=NULL WHERE lead_id=?", (id,))
            self._advance(c,id,"interested_demo" if interested else "declined_demo")

    def import_test_reply(self,id,raw,reviewed):
        from mail_sandbox import parse_test_reply
        if reviewed is not True:raise ValueError("Explicit synthetic reply review required")
        parsed=parse_test_reply(raw,id)
        with self.tx() as c:
            old=c.execute("SELECT * FROM reply_receipts WHERE message_id=?",(parsed["message_id"],)).fetchone()
            if old:
                if old["digest"]!=parsed["digest"] or old["lead_id"]!=id:
                    raise ValueError("Conflicting duplicate message")
                return {"duplicate":True}
            lead=self._require(c,id,"sent_demo")
            classification=parsed["classification"]
            c.execute("INSERT INTO reply_receipts VALUES(?,?,?,?,?)",(parsed["message_id"],id,parsed["digest"],classification,utcnow()))
            c.execute("UPDATE drafts SET followup_at=NULL WHERE lead_id=?",(id,))
            if classification=="opt-out":
                contact=c.execute("SELECT email FROM contacts WHERE lead_id=?",(id,)).fetchone()
                host=contact["email"].split("@")[1]
                for kind,value in (("company",lead["company_key"]),("domain",host)):
                    c.execute("INSERT OR IGNORE INTO suppression VALUES(?,?,?)",(kind,value,utcnow()))
                targets=c.execute("SELECT DISTINCT l.id FROM leads l LEFT JOIN contacts co ON co.lead_id=l.id WHERE l.company_key=? OR substr(co.email,instr(co.email,'@')+1)=?",(lead["company_key"],host)).fetchall()
                for target in targets:
                    c.execute("UPDATE leads SET suppressed=1,updated=? WHERE id=?",(utcnow(),target["id"]))
                    c.execute("UPDATE drafts SET followup_at=NULL WHERE lead_id=?",(target["id"],))
                    self._audit(c,target["id"],"synthetic_opt_out")
            else:
                self._advance(c,id,"interested_demo" if classification=="interested" else "declined_demo")
            self._audit(c,id,"test_reply_imported",{"classification":classification})
            return {"duplicate":False,"classification":classification}

    def handoff(self,id,ownership,free_option,authorization):
        if not all(x is True for x in (ownership,free_option,authorization)):
            raise ValueError("Complete all simulated checklist items")
        with self.tx() as c:
            self._require(c,id,"interested_demo")
            self._advance(c,id,"handoff_demo")

    def claim_reported(self,id,confirmed):
        if confirmed is not True: raise ValueError("Claimant confirmation required")
        with self.tx() as c:
            self._require(c,id,"handoff_demo")
            self._advance(c,id,"claim_demo")

    def suppress(self,id):
        with self.tx() as c:
            lead=self._row(c,id)
            contact=c.execute("SELECT email FROM contacts WHERE lead_id=?", (id,)).fetchone()
            host=contact["email"].rsplit("@",1)[1] if contact else None
            keys=[("company",lead["company_key"])]
            if host: keys.append(("domain",host))
            for kind,value in keys:
                c.execute("INSERT OR IGNORE INTO suppression VALUES(?,?,?)",(kind,value,utcnow()))
            targets=c.execute("SELECT DISTINCT l.id FROM leads l LEFT JOIN contacts co ON co.lead_id=l.id WHERE l.company_key=? OR (? IS NOT NULL AND substr(co.email,instr(co.email,'@')+1)=?)",(lead["company_key"],host,host)).fetchall()
            for t in targets:
                c.execute("UPDATE leads SET suppressed=1,updated=? WHERE id=?", (utcnow(),t["id"]))
                c.execute("UPDATE drafts SET followup_at=NULL WHERE lead_id=?", (t["id"],))
                self._audit(c,t["id"],"suppressed")

    def review_message(self,id):
        """Generate a non-deliverable RFC822 review copy. Never connects to a provider."""
        with self.tx() as c:
            lead=self._row(c,id)
            draft=c.execute("SELECT * FROM drafts WHERE lead_id=?", (id,)).fetchone()
            if not draft or not draft["approved_at"] or self._blocked(c,lead,draft["email"]):
                raise ValueError("Approved, unsuppressed draft required")
            message=EmailMessage(policy=policy.SMTP)
            message["From"]="RecoveryDesk Demo <sender@recoverydesk.example>"
            message["To"]="Review only <review@recoverydesk.example>"
            message["Subject"]="[NON-DELIVERABLE TEST] "+draft["subject"]
            message["X-RecoveryDesk-Mode"]="simulation-only"
            message.set_content("TEST ARTIFACT ONLY. DO NOT SEND.\nFictional intended recipient: "+draft["email"]+"\n\n"+draft["body"])
            return message.as_bytes()

    def snapshot(self):
        with self.tx() as c:
            leads=[dict(r) for r in c.execute("SELECT l.*,co.email,co.website,co.source AS contact_source,co.identity_evidence,d.subject,d.body,d.approved_at,d.sent_demo_at,d.followup_at FROM leads l LEFT JOIN contacts co ON l.id=co.lead_id LEFT JOIN drafts d ON l.id=d.lead_id ORDER BY l.value_cents DESC,l.id")]
            for l in leads:
                l["history"]=[dict(r) for r in c.execute("SELECT event,at FROM audit WHERE lead_id=? ORDER BY seq",(l["id"],))]
            return {"synthetic":True,"live_sending":False,"real_claims":0,"leads":leads}

    def due(self,at=None):
        with self.tx() as c:
            return [dict(r) for r in c.execute("SELECT l.id,l.company,d.followup_at FROM leads l JOIN drafts d ON l.id=d.lead_id WHERE l.suppressed=0 AND l.stage='sent_demo' AND d.followup_at<=? ORDER BY d.followup_at",(at or utcnow(),))]
