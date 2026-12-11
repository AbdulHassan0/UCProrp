"""Local queue for individually authorized, verified claim assessments.
No bulk archive import, personal contact enrichment, sending, or filing.
"""
import hashlib,hmac,secrets,re
from datetime import datetime,timezone
from pathlib import Path
from recovery_score_v2 import readiness
from california_compliance import OFFICIAL_AGREEMENT, PUBLICATION_SCHEMA, publication_evidence, require_publication
SCHEMA="""
CREATE TABLE IF NOT EXISTS assistant_secret(singleton INTEGER PRIMARY KEY CHECK(singleton=1), secret TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS assistant_claims(
 id TEXT PRIMARY KEY, property_key TEXT NOT NULL UNIQUE,
 role TEXT NOT NULL, size TEXT NOT NULL, balance INTEGER NOT NULL,
 property_type TEXT NOT NULL, created TEXT NOT NULL, updated TEXT NOT NULL,
 disposition TEXT NOT NULL DEFAULT 'queued',
 progress INTEGER NOT NULL DEFAULT 0 CHECK(progress BETWEEN 0 AND 7)
);
CREATE INDEX IF NOT EXISTS assistant_next_idx ON assistant_claims(disposition,size,balance DESC,created,id);
CREATE TABLE IF NOT EXISTS assistant_events(
 seq INTEGER PRIMARY KEY, id TEXT NOT NULL REFERENCES assistant_claims(id), action TEXT NOT NULL, at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS assistant_events_no_update BEFORE UPDATE ON assistant_events BEGIN SELECT RAISE(ABORT,'append only'); END;
CREATE TRIGGER IF NOT EXISTS assistant_events_no_delete BEFORE DELETE ON assistant_events BEGIN SELECT RAISE(ABORT,'append only'); END;
"""
def now():return datetime.now(timezone.utc).isoformat()
STEPS=("Review opportunity","Verify current listing","Confirm claimant authority and requested channel","Review requested reply","Prepare documents","Record claimant-reported filing","Record claimant-reported resolution")
DRAFT={"subject":"California unclaimed property — requested information","body":"Hello,\n\nThank you for requesting guidance with your California unclaimed property claim. Please verify the current listing and follow the State Controller's instructions. The official process is free: https://claimit.ca.gov/\n\nProcovery is an independent pilot, not a government agency. We do not charge a fee or submit claims on your behalf during the pilot. Please do not send identity documents, tax identifiers or banking details by email.\n\nThank you,\nProcovery"}
class ClaimQueue:
    def __init__(self,store):
        self.store=store
        with store.tx() as c:
            c.executescript(SCHEMA + PUBLICATION_SCHEMA)
            c.execute("INSERT OR IGNORE INTO assistant_secret VALUES(1,?)",(secrets.token_hex(32),))
    def event(self,c,id,action):
        c.execute("INSERT INTO assistant_events(id,action,at) VALUES(?,?,?)",(id,action,now()))
    def add(self,d):
        from hygiene_gate import require_operational_data
        require_operational_data()
        return self._add(d)
    def _add(self,d):
        # Internal queue mechanics; only the fixed offline TEST pipeline may call directly.
        fields={"property_ref","role","size","size_verified","balance_cents","owners","pending","paid","shares","property_type","requested","available","authority","free_option"}
        if set(d)!=fields:raise ValueError("Expected only the authorized assessment fields")
        if any(d[k] is not True for k in ("requested","available","authority","free_option")):raise ValueError("Actual claimant request, authority, current listing and free option required")
        ref=d["property_ref"]
        if not isinstance(ref,str) or not re.fullmatch(r"[0-9]{1,24}",ref.strip()):raise ValueError("Enter the verified numeric state property ID")
        ref=ref.strip().lstrip("0") or "0"
        if ref=="0":raise ValueError("Invalid property ID")
        role=d["role"];size=d["size"]
        if role not in ("business","individual") or size not in ("small","large","unknown","not_applicable"):raise ValueError("Only authorized business or individual claims; agency and estate workflows separate")
        if type(d["size_verified"]) is not bool:raise ValueError("Size review must be explicit")
        if role=="individual" and size!="not_applicable" or role=="business" and size=="not_applicable":raise ValueError("Size category does not match role")
        if size in ("small","large") and d["size_verified"] is not True:raise ValueError("Verify size independently or choose unknown")
        for k in ("balance_cents","owners","pending","paid"):
            if type(d[k]) is not int or not 0<=d[k]<=10**13:raise ValueError("Invalid numeric field")
        typ=d["property_type"]
        if not isinstance(typ,str) or not re.fullmatch(r"[A-Z0-9]{2,4}",typ):raise ValueError("Enter the official property type code")
        if readiness(d["balance_cents"],d["owners"],d["pending"],d["paid"],d["shares"],typ)!=10:raise ValueError("Only v2 score-10 cases enter this queue")
        with self.store.tx() as c:
            secret=bytes.fromhex(c.execute("SELECT secret FROM assistant_secret WHERE singleton=1").fetchone()[0])
            key=hmac.new(secret,ref.encode(),hashlib.sha256).hexdigest()
            existing=c.execute("SELECT id,disposition FROM assistant_claims WHERE property_key=?",(key,)).fetchone()
            if existing:return {"id":existing["id"],"duplicate":True,"disposition":existing["disposition"]}
            id="PC-"+secrets.token_hex(8);at=now()
            c.execute("INSERT INTO assistant_claims(id,property_key,role,size,balance,property_type,created,updated) VALUES(?,?,?,?,?,?,?,?)",(id,key,role,size,d["balance_cents"],typ,at,at))
            self.event(c,id,"authorized_assessment_added")
            return {"id":id,"duplicate":False}
    def record_publication(self, claim_id, confirmed, publication_date, source, controller_possession):
        if confirmed is not True:
            raise ValueError("Confirm that the evidence applies to this specific listing")
        evidence = publication_evidence(publication_date, source, controller_possession)
        with self.store.tx() as c:
            row = c.execute(
                "SELECT id FROM assistant_claims WHERE id=? AND disposition='active'", (claim_id,)
            ).fetchone()
            if row is None:
                raise ValueError("Active claim required")
            c.execute(
                """INSERT INTO california_publication VALUES(?,?,?,?,1)
                   ON CONFLICT(claim_id) DO UPDATE SET publication_date=excluded.publication_date,
                   source=excluded.source, checked_at=excluded.checked_at""",
                (claim_id, *evidence, now()),
            )
            self.event(c, claim_id, "notice_publication_reviewed")
        return {"ok": True}

    def snapshot(self):
        with self.store.tx() as c:
            row=c.execute("SELECT id,role,size,balance,property_type,created,updated,disposition,progress FROM assistant_claims WHERE disposition='active' ORDER BY created,id LIMIT 1").fetchone()
            counts=dict(c.execute("SELECT count(*) AS total,count(CASE WHEN disposition='queued' THEN 1 END) AS queued,count(CASE WHEN disposition='active' THEN 1 END) AS active,count(CASE WHEN disposition='skipped' THEN 1 END) AS skipped,count(CASE WHEN disposition='completed' THEN 1 END) AS completed,count(CASE WHEN disposition='withdrawn' THEN 1 END) AS withdrawn FROM assistant_claims").fetchone())
            claim = dict(row) if row else None
            if claim:
                publication = c.execute(
                    "SELECT publication_date,source,checked_at FROM california_publication WHERE claim_id=?",
                    (claim["id"],),
                ).fetchone()
                claim["notice_published"] = True if publication else "unknown"
                claim["publication_evidence"] = dict(publication) if publication else None
            return {"claim":claim,"counts":counts,"steps":list(STEPS),"score_version":"ca-cash-readiness-v2","live_sending":False}
    def next(self):
        with self.store.tx() as c:
            active=c.execute("SELECT id FROM assistant_claims WHERE disposition='active'").fetchone()
            if active:return {"id":active["id"]}
            row=c.execute("SELECT id FROM assistant_claims WHERE disposition='queued' ORDER BY CASE size WHEN 'small' THEN 0 WHEN 'not_applicable' THEN 1 WHEN 'unknown' THEN 2 ELSE 3 END,balance DESC,created,id LIMIT 1").fetchone()
            if not row:return {"id":None}
            c.execute("UPDATE assistant_claims SET disposition='active',updated=? WHERE id=?",(now(),row["id"]))
            self.event(c,row["id"],"selected")
            return {"id":row["id"]}
    def action(self,id,action,confirmed,step=None):
        if confirmed is not True or not isinstance(id,str):raise ValueError("Explicit case confirmation required")
        with self.store.tx() as c:
            row=c.execute("SELECT * FROM assistant_claims WHERE id=? AND disposition='active'",(id,)).fetchone()
            if not row:raise ValueError("Active claim required; refresh queue")
            p=row["progress"]
            if action=="agreement":
                require_publication(c,id)
                if p<4:
                    raise ValueError("Complete the preceding claimant checks before preparing the agreement")
                template = Path(__file__).with_name("california-investigator-agreement.md")
                return {"form_url": OFFICIAL_AGREEMENT, "instructions": template.read_text(encoding="utf-8")}
            if action=="draft":
                require_publication(c,id)
                if p!=3:raise ValueError("Confirm listing, authority and requested channel before preparing a reply")
                return dict(DRAFT,sent=False)
            if action in ("skip","withdraw"):
                status="skipped" if action=="skip" else "withdrawn"
            elif action=="confirm_step":
                if type(step) is not int or step!=p or p>=7:raise ValueError("Confirm the current step only")
                if p==3:require_publication(c,id)
                p+=1;status="completed" if p==7 else "active"
            else:raise ValueError("Unsupported action")
            c.execute("UPDATE assistant_claims SET disposition=?,progress=?,updated=? WHERE id=?",(status,p,now(),id))
            self.event(c,id,action+("_"+str(p) if action=="confirm_step" else ""))
            return {"ok":True}
