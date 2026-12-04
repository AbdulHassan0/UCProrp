"""Local, claimant-requested California assistance plans; no identity data or filing."""
import secrets
from datetime import datetime,timezone
ROLES={"individual","business","estate"}
STATUSES={"unknown","available","pending","pretransfer"}
SCHEMA="""
CREATE TABLE IF NOT EXISTS ca_plans(
 id TEXT PRIMARY KEY, role TEXT NOT NULL,
 property_status TEXT NOT NULL, stage TEXT NOT NULL,
 created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ca_plan_events(
 seq INTEGER PRIMARY KEY, plan_id TEXT NOT NULL REFERENCES ca_plans(id),
 event TEXT NOT NULL, at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS ca_plan_events_no_update BEFORE UPDATE ON ca_plan_events
 BEGIN SELECT RAISE(ABORT,'append only'); END;
CREATE TRIGGER IF NOT EXISTS ca_plan_events_no_delete BEFORE DELETE ON ca_plan_events
 BEGIN SELECT RAISE(ABORT,'append only'); END;
"""
def now():return datetime.now(timezone.utc).isoformat()
class CaliforniaPlans:
    def __init__(self,store):
        self.store=store
        with store.tx() as c:c.executescript(SCHEMA)
    def event(self,c,id,event):
        c.execute("INSERT INTO ca_plan_events(plan_id,event,at) VALUES(?,?,?)",(id,event,now()))
    def add(self,role,status,requested,free_option):
        if not isinstance(role,str) or role not in ROLES or not isinstance(status,str) or status not in STATUSES:
            raise ValueError("Choose a valid role and property status")
        if requested is not True or free_option is not True:raise ValueError("Claimant request and free state option must be confirmed")
        id="CA-"+secrets.token_hex(10);at=now()
        with self.store.tx() as c:
            c.execute("INSERT INTO ca_plans VALUES(?,?,?,?,?,?)",(id,role,status,"preparation",at,at))
            self.event(c,id,"request_and_free_option_confirmed")
        return {"id":id}
    def advance(self,id,action,confirmed,status=None):
        if confirmed is not True:raise ValueError("Explicit confirmation required")
        with self.store.tx() as c:
            r=c.execute("SELECT * FROM ca_plans WHERE id=?",(id,)).fetchone()
            if not r or r["stage"] in {"closed","withdrawn"}:raise ValueError("Active assistance plan required")
            old=r["stage"];current=r["property_status"]
            if action=="withdraw":stage="withdrawn"
            elif action=="close":stage="closed"
            elif action=="status":
                if old!="preparation" or not isinstance(status,str) or status not in STATUSES:raise ValueError("Status review only during preparation")
                stage=old;current=status
            elif action=="handoff":
                if old!="preparation" or current!="available" or r["role"]=="estate":
                    raise ValueError("Confirmed available non-estate property required; estate authority review is separate")
                stage="self_service_handoff"
            elif action=="filed":
                if old!="self_service_handoff":raise ValueError("Record state handoff first")
                stage="claimant_reported_filed"
            elif action=="resolved":
                if old!="claimant_reported_filed":raise ValueError("Record claimant-reported filing first")
                stage="claimant_reported_resolved"
            else:raise ValueError("Unsupported action")
            c.execute("UPDATE ca_plans SET stage=?,property_status=?,updated_at=? WHERE id=?",(stage,current,now(),id))
            self.event(c,id,"property_status_"+current if action=="status" else stage)
            return {"ok":True}
    def snapshot(self):
        with self.store.tx() as c:
            rows=[dict(r) for r in c.execute("SELECT * FROM ca_plans ORDER BY updated_at DESC LIMIT 200")]
            for r in rows:
                r["events"]=[dict(e) for e in c.execute("SELECT event,at FROM ca_plan_events WHERE plan_id=? ORDER BY seq",(r["id"],))]
            counts=c.execute("SELECT count(CASE WHEN stage NOT IN ('closed','withdrawn') THEN 1 END) AS active, count(CASE WHEN stage IN ('claimant_reported_filed','claimant_reported_resolved') THEN 1 END) AS reported FROM ca_plans").fetchone()
        return {"plans":rows,"counts":dict(counts),"actual_claims_filed":0,"payments_processed":0}
