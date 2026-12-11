"""Private California aggregate report registry; never stores raw property records."""
import hashlib,json
from datetime import datetime,timezone,timedelta
from california_source import SOURCE,CLAIM,ARCHIVE,BANDS
SCHEMA="""
CREATE TABLE IF NOT EXISTS ca_reports(
 report_id TEXT PRIMARY KEY,
 created_at TEXT NOT NULL,
 imported_at TEXT NOT NULL,
 provenance TEXT NOT NULL CHECK(provenance IN ('fixture','operator_confirmed')),
 payload TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ca_reports_date ON ca_reports(imported_at);
"""
def stamp():return datetime.now(timezone.utc).isoformat()
def number(v,limit=10**18):
    if v is None:return None
    if type(v) is not int or not 0<=v<=limit:raise ValueError("Invalid aggregate number")
    return v
def validate(report):
    if not isinstance(report,dict):raise ValueError("Expected aggregate report")
    allowed={"state","source","claim_url","mode","generated_at","rows_scanned","invalid_rows","duplicate_rows","conflicting_property_ids","unique_properties","cash_cents","bands","minimum_group","owner_records_exported","note","download_url"}
    if set(report)-allowed:raise ValueError("Unexpected report field; raw records are not accepted")
    if report.get("state")!="CA" or report.get("mode")!="aggregate_only" or report.get("source")!=SOURCE or report.get("claim_url")!=CLAIM or type(report.get("owner_records_exported")) is not int or report["owner_records_exported"]!=0:
        raise ValueError("Only California aggregate-only reports accepted")
    if "download_url" in report and report["download_url"]!=ARCHIVE:raise ValueError("Unknown archive URL")
    try:t=datetime.fromisoformat(report["generated_at"])
    except (KeyError,TypeError,ValueError):raise ValueError("Invalid report timestamp")
    if t.tzinfo is None or t>datetime.now(timezone.utc)+timedelta(minutes=5):raise ValueError("Invalid report time")
    floor=number(report.get("minimum_group"),1000000)
    if floor is None or floor<10:raise ValueError("Minimum group must be at least ten")
    bands=report.get("bands")
    bounds=[0]+list(BANDS)
    if not isinstance(bands,list) or len(bands)!=len(bounds):raise ValueError("Invalid value bands")
    clean=[]
    for i,b in enumerate(bands):
        hi=bounds[i+1] if i+1<len(bounds) else None
        if not isinstance(b,dict) or set(b)!={"min_usd","max_exclusive_usd","count","cash_cents"} or type(b["min_usd"]) is not int or b["min_usd"]!=bounds[i] or b["max_exclusive_usd"]!=hi:raise ValueError("Unexpected value band")
        n=number(b["count"],10**10);v=number(b["cash_cents"])
        if (n is None)!=(v is None) or (n is not None and 0<n<floor):raise ValueError("Suppressed bands cannot disclose values")
        if n is not None and (v<n*bounds[i]*100 or (hi is not None and v>=n*hi*100 and n>0) or (n==0 and v!=0)):raise ValueError("Band value inconsistent with its bounds")
        clean.append({"min_usd":bounds[i],"max_exclusive_usd":hi,"count":n,"cash_cents":v})
    total=number(report.get("unique_properties"),10**10);cash=number(report.get("cash_cents"))
    if (total is None)!=(cash is None):raise ValueError("Incomplete totals")
    if total is not None:
        if any(b["count"] is None for b in clean) or total<floor or total!=sum(b["count"] for b in clean) or cash!=sum(b["cash_cents"] for b in clean):raise ValueError("Inconsistent or disclosive totals")
    result={"state":"CA","source":SOURCE,"claim_url":CLAIM,"mode":"aggregate_only","generated_at":t.astimezone(timezone.utc).isoformat(),"minimum_group":floor,"owner_records_exported":0,"bands":clean,"unique_properties":total,"cash_cents":cash}
    # Deliberately discard free text and row diagnostics, which can leak small counts.
    if report.get("download_url")==ARCHIVE:result["download_url"]=ARCHIVE
    return result
def fixture():
    counts=[0,120,240,96,48,24,12,10]
    amounts=[0,750,3000,7500,17500,35000,75000,125000]
    bounds=[0]+list(BANDS)
    bands=[{"min_usd":lo,"max_exclusive_usd":bounds[i+1] if i+1<len(bounds) else None,"count":counts[i],"cash_cents":counts[i]*amounts[i]*100} for i,lo in enumerate(bounds)]
    return {"state":"CA","source":SOURCE,"claim_url":CLAIM,"mode":"aggregate_only","generated_at":stamp(),"minimum_group":10,"owner_records_exported":0,"bands":bands,"unique_properties":sum(counts),"cash_cents":sum(b["cash_cents"] for b in bands)}
class CaliforniaReports:
    def __init__(self,store):
        self.store=store
        with store.tx() as c:c.executescript(SCHEMA)
    def ingest(self,report,confirmed=False,synthetic=False):
        if synthetic is not True:
            from hygiene_gate import require_operational_data
            require_operational_data()
        if synthetic is not True and confirmed is not True:raise ValueError("Confirm official-file provenance before importing")
        clean=validate(report)
        provenance="fixture" if synthetic is True else "operator_confirmed"
        payload=json.dumps(clean,sort_keys=True,separators=(",",":"))
        key=hashlib.sha256((provenance+":"+payload).encode()).hexdigest()
        with self.store.tx() as c:
            result=c.execute("INSERT OR IGNORE INTO ca_reports VALUES(?,?,?,?,?)",(key,clean["generated_at"],stamp(),provenance,payload))
            return {"report_id":key,"duplicate":result.rowcount==0}
    def sample(self):
        report=fixture()
        report["generated_at"]="2026-01-01T00:00:00+00:00"
        return self.ingest(report,synthetic=True)
    def snapshot(self):
        with self.store.tx() as c:
            rows=c.execute("SELECT * FROM ca_reports ORDER BY imported_at DESC LIMIT 30").fetchall()
            reports=[{"id":r["report_id"],"imported_at":r["imported_at"],"provenance":r["provenance"],"report":json.loads(r["payload"])} for r in rows]
        return {"reports":reports,"live_archive_verified":False,"real_owner_records":0,"source":SOURCE,"claim_url":CLAIM}
