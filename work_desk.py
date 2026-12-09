"""Unified local work queue and simulated claimant-controlled case tracking.
No listing acquisition, real outreach, filing, payments or recovery representations.
"""
from datetime import datetime,timezone,date,timedelta
from pilot_engine import CLAIM_URL

SCHEMA="""
CREATE TABLE IF NOT EXISTS owner_case_status(
 inquiry_id TEXT PRIMARY KEY REFERENCES owner_inquiries(id),
 stage TEXT NOT NULL CHECK(stage IN ('reported_filed','reported_pending','reported_resolved','reported_closed')),
 updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS case_events(
 seq INTEGER PRIMARY KEY, inquiry_id TEXT NOT NULL REFERENCES owner_inquiries(id),
 stage TEXT NOT NULL, at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS case_events_no_update BEFORE UPDATE ON case_events
 BEGIN SELECT RAISE(ABORT,'append only'); END;
CREATE TRIGGER IF NOT EXISTS case_events_no_delete BEFORE DELETE ON case_events
 BEGIN SELECT RAISE(ABORT,'append only'); END;
CREATE TABLE IF NOT EXISTS task_deferrals(
 task_key TEXT PRIMARY KEY, until_date TEXT NOT NULL
);
"""
BUSINESS_TASKS={
 "candidate":("research","Research sample contact",40),
 "contact_found":("draft","Prepare sample draft",30),
 "draft_review":("review","Review sample outreach",20),
 "approved_demo":("simulate","Simulate approved send",25),
 "interested_demo":("handoff","Review claimant handoff",10),
 "handoff_demo":("confirm","Record sample filing confirmation",15),
}
CASE_NEXT={
 None:{"reported_filed"},
 "reported_filed":{"reported_pending","reported_resolved","reported_closed"},
 "reported_pending":{"reported_resolved","reported_closed"},
 "reported_resolved":set(),
 "reported_closed":set()
}
def now():return datetime.now(timezone.utc).isoformat()
def day():return datetime.now(timezone.utc).date()
def parse_day(value):
    if not isinstance(value,str):raise ValueError("Use YYYY-MM-DD")
    try:d=date.fromisoformat(value)
    except ValueError:raise ValueError("Use YYYY-MM-DD")
    if value!=d.isoformat():raise ValueError("Use YYYY-MM-DD")
    return d

class WorkDesk:
    def __init__(self,store):
        self.store=store
        with store.tx() as c:c.executescript(SCHEMA)
    def _tasks(self,c,today):
        tasks=[]
        def add(kind,id,stage,label,priority,link,value=None,due=None):
            tasks.append({"key":kind+":"+id+":"+stage,"kind":kind,"id":id,"action":stage,
                          "title":label,"priority":priority,"route":link,"value_cents":value,"due":due})
        # Business queue: excludes ineligible, suppressed, and duplicate draft candidates.
        leads=c.execute("""SELECT l.id,l.stage,l.value_cents,d.followup_at,
                 EXISTS(SELECT 1 FROM drafts other WHERE other.company_key=l.company_key) AS has_draft
                 FROM leads l LEFT JOIN drafts d ON d.lead_id=l.id
                 WHERE l.synthetic=1 AND l.suppressed=0 AND l.value_cents>=500000""").fetchall()
        for r in leads:
            if r["stage"] in BUSINESS_TASKS:
                action,title,priority=BUSINESS_TASKS[r["stage"]]
                if action=="draft" and r["has_draft"]:continue
                add("business",r["id"],action,title,priority,"/",r["value_cents"])
            elif r["stage"]=="sent_demo" and r["followup_at"] and r["followup_at"][:10]<=today:
                add("business",r["id"],"followup","Review due sample follow-up",12,"/",r["value_cents"],r["followup_at"][:10])
        # Owner inquiries are synthetic only in this combined desk until production approval.
        owners=c.execute("""SELECT i.id,i.owner_type,i.state,s.stage AS case_stage
                           FROM owner_inquiries i LEFT JOIN owner_case_status s ON s.inquiry_id=i.id
                           WHERE i.synthetic=1 AND i.state IN ('new','reviewed','handoff')""").fetchall()
        for r in owners:
            if r["state"]=="new":add("owner",r["id"],"review","Review owner request and role",18,"/owners")
            elif r["state"]=="reviewed":
                if r["owner_type"]=="estate":add("owner",r["id"],"estate_review","Estate authority review required",9,"/owners")
                else:add("owner",r["id"],"handoff","Record owner-controlled handoff",10,"/owners")
            elif r["state"]=="handoff":
                if r["case_stage"] is None:add("owner",r["id"],"filed","Record simulated claimant filing",15,"/desk")
                elif r["case_stage"] in {"reported_filed","reported_pending"}:
                    add("owner",r["id"],"status","Review simulated claim status",35,"/desk")
        # Evidence review is separate; no personal or business contacts in task payloads.
        for r in c.execute("SELECT evidence_id,observed_at FROM research_evidence WHERE state='pending'"):
            add("evidence",r["evidence_id"],"review","Review business evidence",50,"/research")
        return sorted(tasks,key=lambda x:(x["priority"],-(x["value_cents"] or 0),x["key"]))
    def snapshot(self):
        with self.store.tx() as c:
            today=day().isoformat();tasks=self._tasks(c,today)
            deferred={r["task_key"]:r["until_date"] for r in c.execute("SELECT * FROM task_deferrals WHERE until_date>?",(today,))}
            for task in tasks:
                task["deferred_until"]=deferred.get(task["key"])
            active=[t for t in tasks if not t["deferred_until"]]
            cases=[dict(r) for r in c.execute("""SELECT i.id,i.owner_type,i.state,s.stage AS case_stage,s.updated_at
                    FROM owner_inquiries i LEFT JOIN owner_case_status s ON i.id=s.inquiry_id
                    WHERE i.synthetic=1 AND i.state='handoff' ORDER BY i.id""")]
            for case in cases:
                case["allowed_next"]=sorted(CASE_NEXT[case["case_stage"]])
            approvals = [task for task in active if task["action"] in ("review","estate_review")]
            activity = dict(c.execute(
                "SELECT event,count(*) FROM audit WHERE substr(at,1,10)=? GROUP BY event",(today,)
            ).fetchall())
            pipeline = dict(c.execute(
                "SELECT stage,count(*) FROM leads WHERE synthetic=1 AND suppressed=0 GROUP BY stage"
            ).fetchall())
            test_fees = None
            if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='test_case_fees'").fetchone():
                test_fees = c.execute("SELECT coalesce(sum(earned_cents),0) FROM test_case_fees WHERE earned_at=?",
                                      (today,)).fetchone()[0]
            briefing = {"date_utc":today, "activity":activity, "pipeline":pipeline,
                        "earned_cents":test_fees, "approvals_needed":len(approvals),
                        "estate_holds":sum(task["action"]=="estate_review" for task in tasks),
                        "overdue_followups":sum(task["action"]=="followup" and task["due"][:10]<today
                                                for task in tasks)}
            return {"approvals":approvals,"briefing":briefing,"mode":"local_simulation","live_sending":False,"real_claims":0,
                    "counts":{"active":len(active),"deferred":len(tasks)-len(active),
                              "business":sum(t["kind"]=="business" for t in active),
                              "owner":sum(t["kind"]=="owner" for t in active),
                              "evidence":sum(t["kind"]=="evidence" for t in active)},
                    "tasks":tasks,"cases":cases,"claim_url":CLAIM_URL}
    def defer(self,key,until):
        d=parse_day(until);today=day()
        if not today<d<=today+timedelta(days=30):raise ValueError("Choose a date 1–30 days ahead")
        with self.store.tx() as c:
            tasks=self._tasks(c,today.isoformat())
            task=next((t for t in tasks if t["key"]==key),None)
            if not task:raise ValueError("Task is no longer active")
            if task["action"]=="estate_review":raise ValueError("Estate authority hold cannot be deferred")
            c.execute("INSERT INTO task_deferrals VALUES(?,?) ON CONFLICT(task_key) DO UPDATE SET until_date=excluded.until_date",(key,d.isoformat()))
    def resume(self,key):
        with self.store.tx() as c:
            c.execute("DELETE FROM task_deferrals WHERE task_key=?",(key,))
    def record_case(self,id,stage,confirmed):
        if confirmed is not True:raise ValueError("Explicit simulated claimant report required")
        if not isinstance(stage,str):raise ValueError("Invalid case stage")
        with self.store.tx() as c:
            r=c.execute("SELECT * FROM owner_inquiries WHERE id=?",(id,)).fetchone()
            if not r or r["synthetic"]!=1 or r["state"]!="handoff" or r["owner_type"]=="estate":
                raise ValueError("Active synthetic non-estate handoff required")
            prev=c.execute("SELECT stage FROM owner_case_status WHERE inquiry_id=?",(id,)).fetchone()
            old=prev["stage"] if prev else None
            if stage not in CASE_NEXT[old]:raise ValueError("Invalid case transition")
            at=now()
            c.execute("INSERT INTO owner_case_status VALUES(?,?,?) ON CONFLICT(inquiry_id) DO UPDATE SET stage=excluded.stage,updated_at=excluded.updated_at",(id,stage,at))
            c.execute("INSERT INTO case_events(inquiry_id,stage,at) VALUES(?,?,?)",(id,stage,at))
