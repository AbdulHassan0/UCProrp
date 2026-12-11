"""Private TEST-only operations workspace. Indexed keyset pages; no delivery adapter."""
import os, json, sqlite3, hashlib, difflib, re
from datetime import datetime,timezone
from dataclasses import replace
from urllib.parse import parse_qs
from recovery_score_v3 import cfg_load,rank_properties
from test_ev_simulation import fixtures,AS_OF
from contact_pipeline_v3 import Evidence,resolve,draft_check

SCHEMA="""
CREATE TABLE IF NOT EXISTS phase2_leads(
 group_id TEXT PRIMARY KEY CHECK(group_id LIKE 'TEST-%'), segment TEXT NOT NULL,
 tier INTEGER NOT NULL, amount_cents INTEGER NOT NULL, ev_cents INTEGER NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('pending','blocked','owner_intake','approved_TEST','rejected_TEST')),
 payload TEXT NOT NULL, draft TEXT NOT NULL, digest TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS p2_ev ON phase2_leads(ev_cents DESC,group_id);
CREATE INDEX IF NOT EXISTS p2_amount ON phase2_leads(amount_cents DESC,group_id);
CREATE INDEX IF NOT EXISTS p2_status_ev ON phase2_leads(status,ev_cents DESC,group_id);
CREATE INDEX IF NOT EXISTS p2_status_amount ON phase2_leads(status,amount_cents DESC,group_id);
CREATE INDEX IF NOT EXISTS p2_segment_ev ON phase2_leads(segment,ev_cents DESC,group_id);
CREATE INDEX IF NOT EXISTS p2_segment_amount ON phase2_leads(segment,amount_cents DESC,group_id);
CREATE INDEX IF NOT EXISTS p2_tier_ev ON phase2_leads(tier,ev_cents DESC,group_id);
CREATE INDEX IF NOT EXISTS p2_tier_amount ON phase2_leads(tier,amount_cents DESC,group_id);
CREATE INDEX IF NOT EXISTS p2_composite_ev ON phase2_leads(status,segment,tier,ev_cents DESC,group_id);
CREATE INDEX IF NOT EXISTS p2_composite_amount ON phase2_leads(status,segment,tier,amount_cents DESC,group_id);
CREATE TABLE IF NOT EXISTS phase2_events(
 event_id INTEGER PRIMARY KEY,group_id TEXT NOT NULL REFERENCES phase2_leads(group_id),
 action TEXT NOT NULL,created_at TEXT NOT NULL,draft_digest TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS p2_event_case ON phase2_events(group_id,event_id);
CREATE TABLE IF NOT EXISTS phase2_views(name TEXT PRIMARY KEY,filters TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS phase2_seed(version TEXT PRIMARY KEY);
"""
SEGMENTS={"small_business","individual","large_business","estate","unknown","institutional"}
STATUSES={"pending","blocked","owner_intake","approved_TEST","rejected_TEST"}
SORTS={"ev":"ev_cents","amount":"amount_cents"}
COLUMNS="group_id,segment,tier,amount_cents,ev_cents,status,digest"
BASE_DRAFT="TEST DRAFT — simulated review only.\nThe owner may claim directly from the state for free."
def guard():
    if os.environ.get("PRODUCTION_ACTIVATION","false")!="false":raise ValueError("Phase 2 is TEST-only; production activation must remain false")
def stamp():return datetime.now(timezone.utc).isoformat()
def gid(v):
    if not isinstance(v,str) or not re.fullmatch(r"TEST-[A-Z0-9_-]{1,100}",v):raise ValueError("Opaque TEST case required")
    return v
def integer(v,lo,hi):
    if isinstance(v,str) and re.fullmatch(r"-?[0-9]{1,15}",v):v=int(v)
    if type(v) is not int or not lo<=v<=hi:raise ValueError("Invalid numeric filter")
    return v
def filters(data):
    if set(data)-{"sort","segment","status","tier","min_amount","max_amount","after_value","after_id","limit"}:raise ValueError("Unknown filter")
    f={}
    for k in ("segment","status"):
        v=data.get(k)
        if v not in (None,""):
            if v not in (SEGMENTS if k=="segment" else STATUSES):raise ValueError("Unknown filter choice")
            f[k]=v
    f["sort"]=data.get("sort","ev")
    if f["sort"] not in SORTS:raise ValueError("Invalid sort")
    for k in ("tier","min_amount","max_amount"):
        if data.get(k) not in (None,""):f[k]=integer(data[k],0,10 if k=="tier" else 10**13)
    if f.get("min_amount",0)>f.get("max_amount",10**13):raise ValueError("Amount range inverted")
    if "after_value" in data or "after_id" in data:
        f["after_value"]=integer(data.get("after_value"),-10**15,10**15);f["after_id"]=gid(data.get("after_id"))
    f["limit"]=integer(data.get("limit",50),1,100)
    return f
def page_query(data):
    f=filters(data);col=SORTS[f["sort"]];where=[];args=[]
    for k in ("segment","status","tier"):
        if k in f:where.append(k+"=?");args.append(f[k])
    for k,op in (("min_amount",">="),("max_amount","<=")):
        if k in f:where.append("amount_cents"+op+"?");args.append(f[k])
    if "after_id" in f:
        where.append("("+col+"<=? AND ("+col+"<? OR ("+col+"=? AND group_id>?)))")
        args.extend([f["after_value"]]*3+[f["after_id"]])
    sql="SELECT "+COLUMNS+" FROM phase2_leads"+(" WHERE "+" AND ".join(where) if where else "")+" ORDER BY "+col+" DESC,group_id ASC LIMIT ?"
    args.append(f["limit"]+1)
    return sql,args,f,col
def get_query(q):
    d=parse_qs(q,keep_blank_values=True)
    if any(len(v)!=1 for v in d.values()):raise ValueError("Duplicate query parameter")
    return {k:v[0] for k,v in d.items()}

def make_test_evidence(p,i,now):
    if p.segment=="individual":
        return [Evidence("TEST-C-"+str(i),"owner_consent","TEST-OWNER-"+str(i),"TEST-ENT-"+str(i),"https://consent.test/record",now.isoformat(),.90,consent_recorded=True)]
    if p.segment not in {"small_business","large_business"}:return []
    registry=Evidence("TEST-R-"+str(i),"registry","TEST-REGISTRY","TEST-ENT-"+str(i),"https://registry.test/record",now.isoformat(),.95,"active",authority_recorded=True)
    if i%11==0:return [registry]
    host=f"business-{i}.test"
    site=Evidence("TEST-S-"+str(i),"company_site","TEST-BIZ-"+str(i),"TEST-ENT-"+str(i),"https://"+host+"/contact",now.isoformat(),.90,role_mailbox="info"+"@"+host)
    return [registry,site]

class Phase2Desk:
    def __init__(self,store):
        self.store=store
        with store.tx() as c:c.executescript(SCHEMA)
    def read(self):
        # Read-only connections avoid serializing list queries with writes.
        c=sqlite3.connect(self.store.path,timeout=10);c.row_factory=sqlite3.Row
        c.execute("PRAGMA query_only=ON");return c
    def seed(self):
        guard()
        now=datetime(2026,12,9,tzinfo=timezone.utc);rows=[];contacts={}
        for i,p in enumerate(fixtures()):
            result=resolve(p.owner_group_id,p.segment,make_test_evidence(p,i,now),now)
            contacts[p.owner_group_id]=result
            p=replace(p,business_channel_verified=result["route"]=="verified_draft_queue",
                     contact_confidence="0.90" if result["route"]=="verified_draft_queue" else p.contact_confidence)
            rows.append(p)
        ranked=rank_properties(rows,cfg_load(),AS_OF);batch=[]
        for r in ranked:
            result=contacts[r["owner_group_id"]]
            check=draft_check(result,True,True,True,all(p["publication_verified"] for p in r["properties"]))
            pending=check["draft_queue_eligible"] and r["eligible_for_ranking"] and r["ev_cents"]>0
            state="pending" if pending else "owner_intake" if result["route"]=="owner_intake" and r["eligible_for_ranking"] else "blocked"
            draft=BASE_DRAFT+"\nTEST case "+r["owner_group_id"]+"\nTEST sender identity and postal address fixture.\nTEST opt-out fixture; no message will be sent." if pending else ""
            digest=hashlib.sha256(draft.encode()).hexdigest() if draft else ""
            payload=json.dumps({"score":r,"contact":result,"checks":check,"mode":"TEST"})
            batch.append((r["owner_group_id"],r["segment"],r["tier"] or 0,r["value_lower_bound_cents"],r["ev_cents"],state,payload,draft,digest))
        with self.store.tx() as c:
            if c.execute("SELECT 1 FROM phase2_seed WHERE version='TEST-v3-1'").fetchone():return {"inserted":0,"mode":"TEST"}
            c.executemany("INSERT INTO phase2_leads VALUES(?,?,?,?,?,?,?,?,?)",batch)
            c.executemany("INSERT INTO phase2_events(group_id,action,created_at,draft_digest) VALUES(?,?,?,?)",[(r[0],"seeded_TEST",stamp(),r[-1]) for r in batch])
            c.execute("INSERT INTO phase2_seed VALUES('TEST-v3-1')")
        return {"inserted":len(batch),"mode":"TEST"}
    def list(self,data):
        guard()
        sql,args,f,col=page_query(data)
        c=self.read()
        try:rows=[dict(r) for r in c.execute(sql,args)]
        finally:c.close()
        more=len(rows)>f["limit"];rows=rows[:f["limit"]]
        return {"mode":"TEST","rows":rows,"next":({"after_value":rows[-1][col],"after_id":rows[-1]["group_id"]} if more else None)}
    def detail(self,group_id):
        guard();gid(group_id);c=self.read()
        try:
            row=c.execute("SELECT * FROM phase2_leads WHERE group_id=?",(group_id,)).fetchone()
            if not row:raise ValueError("Unknown TEST case")
            out=dict(row);out["payload"]=json.loads(out["payload"])
            out["timeline"]=[dict(r) for r in c.execute("SELECT action,created_at FROM phase2_events WHERE group_id=? ORDER BY event_id",(group_id,))]
            out["diff"]="\n".join(difflib.unified_diff(BASE_DRAFT.splitlines(),out["draft"].splitlines(),fromfile="TEST baseline",tofile="TEST reviewed draft",lineterm="")) if out["draft"] else ""
            out["next_action"]={"pending":"Review exact TEST draft and approve or reject","blocked":"Resolve evidence or compliance reasons; no draft","owner_intake":"Owner-consent intake only; no automated contact","approved_TEST":"TEST approval recorded; delivery disabled","rejected_TEST":"TEST draft rejected; delivery disabled"}[out["status"]]
            return out
        finally:c.close()
    def summary(self):
        guard();c=self.read()
        try:
            states={r[0]:r[1] for r in c.execute("SELECT status,count(*) FROM phase2_leads GROUP BY status")}
            return {"mode":"TEST","production_activation":False,"counts":states,"total":sum(states.values()),"views":[{"name":r[0],"filters":json.loads(r[1])} for r in c.execute("SELECT name,filters FROM phase2_views ORDER BY name")]}
        finally:c.close()
    def approval(self,items,decision,confirmed):
        guard()
        if decision not in {"approve","reject"} or confirmed is not True or not isinstance(items,list) or not 1<=len(items)<=50:raise ValueError("Explicit batch review required")
        seen=set()
        with self.store.tx() as c:
            for item in items:
                if not isinstance(item,dict) or set(item)!={"group_id","digest"}:raise ValueError("Exact draft digest required")
                group_id=gid(item["group_id"])
                if group_id in seen:raise ValueError("Duplicate review item")
                seen.add(group_id)
                row=c.execute("SELECT status,payload,draft,digest FROM phase2_leads WHERE group_id=?",(group_id,)).fetchone()
                if not row or row["status"]!="pending" or row["digest"]!=item["digest"] or hashlib.sha256(row["draft"].encode()).hexdigest()!=row["digest"]:raise ValueError("Draft changed or is not pending")
                p=json.loads(row["payload"])
                if not p["checks"]["draft_queue_eligible"] or not all(p["checks"]["checks"].values()) or not p["score"]["eligible_for_ranking"] or p["score"]["ev_cents"]<=0 or p["contact"]["route"]!="verified_draft_queue":raise ValueError("Case is blocked")
            for item in items:
                state="approved_TEST" if decision=="approve" else "rejected_TEST"
                c.execute("UPDATE phase2_leads SET status=? WHERE group_id=?",(state,item["group_id"]))
                c.execute("INSERT INTO phase2_events(group_id,action,created_at,draft_digest) VALUES(?,?,?,?)",(item["group_id"],state,stamp(),item["digest"]))
        return {"mode":"TEST","recorded":len(items),"delivery_allowed":False}
    def save_view(self,name,data):
        guard()
        if not isinstance(name,str) or not re.fullmatch(r"TEST-[A-Za-z0-9 _-]{1,40}",name):raise ValueError("Use a TEST-prefixed view name")
        f=filters(data)
        for k in ("after_value","after_id","limit"):f.pop(k,None)
        with self.store.tx() as c:c.execute("INSERT OR REPLACE INTO phase2_views VALUES(?,?)",(name,json.dumps(f,sort_keys=True)))
        return {"saved":True,"mode":"TEST"}
    def action(self,d):
        guard()
        if not isinstance(d,dict):raise ValueError("Expected object")
        if d.get("action")=="seed_TEST" and set(d)=={"action"}:return self.seed()
        if d.get("action")=="review" and set(d)=={"action","items","decision","confirmed"}:return self.approval(d["items"],d["decision"],d["confirmed"])
        if d.get("action")=="save_view" and set(d)=={"action","name","filters"}:return self.save_view(d["name"],d["filters"])
        raise ValueError("Unsupported action; delivery is disabled")
