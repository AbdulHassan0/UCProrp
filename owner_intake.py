"""Private operator-recorded opt-in inquiries; no outbound messaging."""
import hashlib,hmac,re,secrets
from datetime import datetime,timezone
from pilot_engine import CLAIM_URL
CONSENT_VERSION="owner-inquiry-v1"
CONSENT_TEXT="I request optional help with a Texas unclaimed property inquiry and agree to be contacted by my selected method about this request. I can withdraw at any time. I can search and claim directly from the state for free."
TYPES={"individual","business","estate"}
SCHEMA="""
CREATE TABLE IF NOT EXISTS intake_secret (id INTEGER PRIMARY KEY CHECK(id=1), secret TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS intake_suppression (digest TEXT PRIMARY KEY, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS owner_inquiries(
 id TEXT PRIMARY KEY, owner_type TEXT NOT NULL, display_name TEXT, channel TEXT,
 contact TEXT, contact_digest TEXT NOT NULL, consent_version TEXT NOT NULL, consent_at TEXT NOT NULL,
 state TEXT NOT NULL CHECK(state IN ('new','reviewed','handoff','closed','withdrawn')),
 updated_at TEXT NOT NULL, synthetic INTEGER NOT NULL CHECK(synthetic IN (0,1))
);
CREATE UNIQUE INDEX IF NOT EXISTS intake_active_contact ON owner_inquiries(contact_digest)
 WHERE state IN ('new','reviewed','handoff');
CREATE TABLE IF NOT EXISTS intake_events(
 seq INTEGER PRIMARY KEY, inquiry_id TEXT NOT NULL REFERENCES owner_inquiries(id),
 event TEXT NOT NULL, at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS intake_no_update BEFORE UPDATE ON intake_events
 BEGIN SELECT RAISE(ABORT,'append only'); END;
CREATE TRIGGER IF NOT EXISTS intake_no_delete BEFORE DELETE ON intake_events
 BEGIN SELECT RAISE(ABORT,'append only'); END;
"""
def now():return datetime.now(timezone.utc).isoformat()
def normalize_contact(channel,contact):
    if not isinstance(contact,str) or len(contact)>254:raise ValueError("Invalid contact")
    value=contact.strip()
    if channel=="email":
        if not re.fullmatch(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",value):
            raise ValueError("Valid email required")
        return value.lower()
    if channel=="phone":
        if not re.fullmatch(r"[+0-9 ().-]+",value):raise ValueError("Valid US phone required")
        digits=re.sub(r"\D","",value)
        if len(digits)==11 and digits[0]=="1":digits=digits[1:]
        if len(digits)!=10 or digits[0] in "01" or digits[3] in "01":raise ValueError("Valid US phone required")
        return "+1"+digits
    raise ValueError("Choose email or phone")

class OwnerIntake:
    def __init__(self,store):
        self.store=store
        with store.tx() as c:
            c.executescript(SCHEMA)
            c.execute("INSERT OR IGNORE INTO intake_secret VALUES(1,?)",(secrets.token_hex(32),))
    def digest(self,c,channel,contact):
        key=bytes.fromhex(c.execute("SELECT secret FROM intake_secret WHERE id=1").fetchone()[0])
        return hmac.new(key,(channel+":"+contact).encode(),hashlib.sha256).hexdigest()
    def event(self,c,id,event):
        c.execute("INSERT INTO intake_events(inquiry_id,event,at) VALUES(?,?,?)",(id,event,now()))
    def get(self,c,id):
        row=c.execute("SELECT * FROM owner_inquiries WHERE id=?",(id,)).fetchone()
        if row is None:raise ValueError("Unknown inquiry")
        return row
    def add(self,owner_type,display_name,channel,contact,consent,consent_version,source,synthetic=False):
        if synthetic is not True:
            from hygiene_gate import require_operational_data
            require_operational_data()
        if owner_type not in TYPES or channel not in {"email","phone"} or type(synthetic) is not bool:
            raise ValueError("Invalid owner type or channel")
        if consent is not True or consent_version!=CONSENT_VERSION or source!="owner_requested":
            raise ValueError("Record only an owner's explicit, current request and contact consent")
        if not isinstance(display_name,str) or not 1<=len(display_name.strip())<=100 or any(ord(x)<32 for x in display_name):
            raise ValueError("Invalid display name")
        display_name=display_name.strip()
        contact=normalize_contact(channel,contact)
        reserved=(contact.endswith(".example") or contact.endswith(".invalid") or
                  (channel=="phone" and re.fullmatch(r"\+1[2-9][0-9]{2}55501[0-9]{2}",contact)))
        if bool(reserved)!=synthetic:raise ValueError("Use reserved contacts for synthetic inquiries only")
        if synthetic and not display_name.startswith("Demo "):raise ValueError("Synthetic display name required")
        with self.store.tx() as c:
            digest=self.digest(c,channel,contact)
            if c.execute("SELECT 1 FROM intake_suppression WHERE digest=?",(digest,)).fetchone():
                raise ValueError("Contact withdrawn; do not re-add")
            if c.execute("SELECT 1 FROM owner_inquiries WHERE contact_digest=? AND state IN ('new','reviewed','handoff')",(digest,)).fetchone():
                raise ValueError("Existing active inquiry for this contact; review rather than duplicate")
            id="INQ-"+secrets.token_hex(12)
            at=now()
            c.execute("INSERT INTO owner_inquiries VALUES(?,?,?,?,?,?,?,?,?,?,?)",(id,owner_type,display_name,channel,contact,digest,CONSENT_VERSION,at,"new",at,int(synthetic)))
            self.event(c,id,"consent_recorded")
            return id
    def review(self,id,request_confirmed,role_confirmed):
        if request_confirmed is not True or role_confirmed is not True:
            raise ValueError("Confirm request and claimant/representative role; not proof of ownership")
        with self.store.tx() as c:
            row=self.get(c,id)
            if row["state"]!="new":raise ValueError("New inquiry required")
            c.execute("UPDATE owner_inquiries SET state='reviewed',updated_at=? WHERE id=?",(now(),id))
            self.event(c,id,"request_and_role_reviewed")
    def handoff(self,id,free_option,claimant_files):
        if free_option is not True or claimant_files is not True:raise ValueError("Confirm free state option and claimant-controlled filing")
        with self.store.tx() as c:
            row=self.get(c,id)
            if row["state"]!="reviewed":raise ValueError("Reviewed inquiry required")
            if row["owner_type"]=="estate":raise ValueError("Estate inquiries require separate legal/authority review")
            c.execute("UPDATE owner_inquiries SET state='handoff',updated_at=? WHERE id=?",(now(),id))
            self.event(c,id,"self_service_handoff")
        return {"claim_url":CLAIM_URL,"claimant_files":True,"submission_performed":False}
    def close(self,id):
        with self.store.tx() as c:
            row=self.get(c,id)
            if row["state"] not in {"new","reviewed","handoff"}:raise ValueError("Active inquiry required")
            c.execute("UPDATE owner_inquiries SET state='closed',display_name=NULL,channel=NULL,contact=NULL,updated_at=? WHERE id=?",(now(),id))
            self.event(c,id,"closed_contact_removed")
    def withdraw(self,id):
        with self.store.tx() as c:
            row=self.get(c,id)
            if row["state"]=="withdrawn":return
            c.execute("INSERT OR IGNORE INTO intake_suppression VALUES(?,?)",(row["contact_digest"],now()))
            targets=c.execute("SELECT id FROM owner_inquiries WHERE contact_digest=? AND state!='withdrawn'",(row["contact_digest"],)).fetchall()
            for target in targets:
                c.execute("UPDATE owner_inquiries SET state='withdrawn',display_name=NULL,channel=NULL,contact=NULL,updated_at=? WHERE id=?",(now(),target["id"]))
                self.event(c,target["id"],"consent_withdrawn_contact_removed")
    def snapshot(self):
        with self.store.tx() as c:
            rows=[dict(r) for r in c.execute("SELECT id,owner_type,display_name,channel,contact,consent_version,consent_at,state,updated_at,synthetic FROM owner_inquiries ORDER BY updated_at DESC LIMIT 500")]
        return {"consent_version":CONSENT_VERSION,"consent_text":CONSENT_TEXT,"outreach_enabled":False,"inquiries":rows}
