"""Batch public business-contact research from an approved private directory export.
Planning is offline; --execute enables bounded website research only for rows with
explicit permitted_access=yes. No listing collection or email sending.
"""
import argparse
import csv
import json
import os
from pathlib import Path
from datetime import datetime, timezone
from pilot_engine import org, domain, match_website
from contact_discovery import discover

MAX_ROWS=1000
MAX_BATCH=25

def read_rows(path, required):
    with open(path,encoding="utf-8-sig",newline="") as f:
        reader=csv.DictReader(f)
        if not reader.fieldnames or not set(required)<=set(reader.fieldnames) or len(set(reader.fieldnames))!=len(reader.fieldnames):
            raise ValueError("Missing or duplicate CSV headers: "+", ".join(required))
        result=[]
        for row in reader:
            if len(result)>=MAX_ROWS:raise ValueError("CSV exceeds 1,000 rows")
            if None in row or any(row.get(k) is None for k in required):raise ValueError("Malformed CSV")
            clean={k:row[k].strip() for k in required}
            if any(len(v)>500 for v in clean.values()):raise ValueError("Field too long")
            result.append(clean)
        return result

def directory_rows(path):
    raw=read_rows(path,["company","city","url","evidence","approved","permitted_access"])
    result=[]
    for r in raw:
        if not all(r[k] for k in ("company","city","url","evidence")):
            raise ValueError("Directory evidence fields required")
        if r["approved"] not in {"yes","no"} or r["permitted_access"] not in {"yes","no"}:
            raise ValueError("Approval and permission must be yes/no")
        domain(r["url"])
        result.append(r|{"approved":r["approved"]=="yes","permitted_access":r["permitted_access"]=="yes"})
    return result

def run_batch(leads,directory,execute=False,lookup=discover):
    if len(leads)>MAX_BATCH:raise ValueError("At most 25 companies per batch")
    seen=set();used_domains=set();out=[]
    for l in leads:
        company,city=l["company"],l["city"]
        if not company or not city:raise ValueError("Company and city required")
        key=(org(company),org(city))
        if key in seen:continue
        seen.add(key)
        entry={"company":company,"city":city,"contacts":[]}
        m=match_website(company,city,directory)
        if not m:
            out.append(entry|{"status":"identity_review"});continue
        d=domain(m["url"])
        relevant=[r for r in directory if org(r["company"])==key[0] and org(r["city"])==key[1] and r.get("approved") is True and domain(r["url"])==d]
        entry|={"website":m["url"],"identity_evidence":m["evidence"]}
        if not all(r.get("permitted_access") is True for r in relevant):
            out.append(entry|{"status":"permission_required"});continue
        if d in used_domains:
            out.append(entry|{"status":"domain_already_processed"});continue
        used_domains.add(d)
        if not execute:
            out.append(entry|{"status":"planned"});continue
        try:
            result=lookup(company,city,directory,permission=True)
            out.append(entry|result)
        except (OSError,ValueError,RuntimeError):
            out.append(entry|{"status":"lookup_failed"})
    return out

def write_private(path, report):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    # Never silently overwrite a previous report or follow a symlink.
    with os.fdopen(os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),"w",encoding="utf-8") as f:
        json.dump(report,f,indent=2,ensure_ascii=False)
        f.write("\n")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--companies",required=True)
    p.add_argument("--directory",required=True)
    p.add_argument("--output",required=True)
    p.add_argument("--execute",action="store_true",help="Enable only authorized business website requests")
    args=p.parse_args()
    from hygiene_gate import require_operational_data
    require_operational_data()
    results=run_batch(read_rows(args.companies,["company","city"]),directory_rows(args.directory),args.execute)
    report={"created_at":datetime.now(timezone.utc).isoformat(),"mode":"network" if args.execute else "offline_plan","results":results,"email_sent":0}
    write_private(args.output,report)
    counts={}
    for r in results:counts[r["status"]]=counts.get(r["status"],0)+1
    print(json.dumps({"counts":counts,"email_sent":0,"output":str(args.output)}))

if __name__=="__main__":main()
