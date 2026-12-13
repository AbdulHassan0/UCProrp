"""A-10: offline owner-run screening only. Never downloads, contacts, or enables claims.
CI may exercise only generated TEST archives. Existing A-02/A-03 evidence gate
remains mandatory for any owner real run. All types and EVs are unverified.
"""
import argparse,csv,hashlib,hmac,json,os,re,secrets,sqlite3,sys,tempfile,zipfile
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path
from california_source import csv_input
from business_archive_match import norm,ref,record
from recovery_score_v3 import cfg_load,expected_value,cent
from hygiene_gate import require_real_data

ROOT=Path(__file__).resolve().parent
VERSION="procovery-ranked-local-v1"
FIELDS=("PROPERTY_ID","PROPERTY_TYPE","CASH_REPORTED","CURRENT_CASH_BALANCE","NO_OF_OWNERS","NUMBER_OF_PENDING_CLAIMS","NUMBER_OF_PAID_CLAIMS","SHARES_REPORTED","OWNER_NAME","OWNER_CITY","OWNER_STATE")
TYPES=("business","large_business","government","individual","unknown")
LIMIT=500
MAX_SAFE=9007199254740991
GOV=re.compile(r"\b(?:CITY OF|COUNTY OF|STATE OF|TOWN OF|VILLAGE OF|BOROUGH OF|MUNICIPAL|MUNICIPALITY|GOVERNMENT|PUBLIC SCHOOL DISTRICT|SCHOOL DISTRICT|WATER DISTRICT|DEPARTMENT OF|UNITED STATES|AUTHORITY)\b")
BUS=re.compile(r"\b(?:LLC|LLP|LP|INC|INCORPORATED|CORP|CORPORATION|LTD|LIMITED|COMPANY|CO|PLC|PC)\.?$")
LARGE=re.compile(r"\b(?:MULTINATIONAL|WORLDWIDE|GLOBAL|NATIONAL|INTERNATIONAL)\b")
PERSON=re.compile(r"[A-Z][A-Z'-]+(?: [A-Z][A-Z'-]+){1,3}")

def classify(n):
    if GOV.search(n):return "government"
    if BUS.search(n):return "large_business" if LARGE.search(n) else "business"
    if PERSON.fullmatch(n) and not re.search(r"\b(?:TRUST|ESTATE|FOUNDATION|BANK|CHURCH|HOSPITAL|SCHOOL|UNIVERSITY|ASSOCIATION|SERVICES|GROUP|PARTNERS|FUND|INSURANCE)\b",n):return "individual"
    return "unknown"

def opaque(key,kind,value):
    return hmac.new(key,(kind+"\0"+value).encode(),hashlib.sha256).hexdigest()

def model_value(cash,typ,config):
    segment={"business":"small_business","government":"institutional"}.get(typ,typ)
    a=config["segments"][segment]
    # Scenario only: uses the published TEST segment inputs without implying
    # actual consent, channel access, authority, or measured owner size.
    _,_,ev,_=expected_value(cash,config["fee_rate"],a["contact"],a["response"],a["approved"],a["research_cents"],a["outreach_cents"],a["support_cents"])
    return cent(ev)

def partition(counter,keys):
    # Entire breakdown withheld when any nonzero small cell exists. Never
    # print a total from which suppressed counts could be reconstructed.
    if any(0<counter[k]<10 for k in keys):return {k:None for k in keys}
    return {k:counter[k] if counter[k]>=10 else None for k in keys}

def summary(types,tiers,queue):
    # Quantiles only with >=10 observations per quartile; rounded to $100.
    ev=sorted(g["ev_cents"] for g in queue)
    quantiles={k:None for k in ("p25_usd","p50_usd","p75_usd")}
    if len(ev)>=40 and all(v>=10 for v in tiers.values()):
        for k,p in (("p25_usd",.25),("p50_usd",.5),("p75_usd",.75)):
            quantiles[k]=int(round(ev[int((len(ev)-1)*p)]/10000)*100)
    counts=partition(types,TYPES)
    mix={k:None for k in TYPES}
    if all(v is not None for v in counts.values()):
        denom=sum(counts.values())
        mix={k:round(100*v/denom,1) for k,v in counts.items()}
    return {"minimum_cell":10,"suppressed":None,"owner_type_counts":counts,"queue_tier_counts":partition(tiers,("A","B","C","D")),"segment_mix_pct":mix,"queue_ev_quantiles_rounded_usd":quantiles,"model":"UNVERIFIED screening assumptions; not measured outcomes"}

def _rank(path,snapshot,mode,work):
    if mode not in ("TEST","LOCAL_UNVERIFIED"):raise ValueError("Unknown run mode")
    if mode=="LOCAL_UNVERIFIED":
        if any(os.environ.get(k) for k in ("CI","GITHUB_ACTIONS")):raise ValueError("Real mode prohibited in CI")
        require_real_data()
    cfg=cfg_load()
    key=secrets.token_bytes(32)
    # Local scratch database; only names needed for grouping are retained,
    # no street addresses, property identifiers, or contact values on output.
    with tempfile.TemporaryDirectory(prefix="rank-scratch-",dir=work) as tmp:
        db=sqlite3.connect(Path(tmp)/"rank.sqlite")
        try:
            db.execute("CREATE TABLE p(k TEXT PRIMARY KEY,sig TEXT NOT NULL,n TEXT NOT NULL,cash INTEGER NOT NULL,usable INTEGER NOT NULL,conflict INTEGER NOT NULL DEFAULT 0)")
            with csv_input(path) as stream:
                rows=iter(stream) if Path(path).suffix.lower()==".zip" else csv.reader(stream)
                headers=next(rows,[])
                if len(headers)!=len(set(headers)) or not set(FIELDS)<=set(headers):raise ValueError("Archive schema mismatch")
                indices={k:headers.index(k) for k in FIELDS}
                for i,row in enumerate(rows):
                    if len(row)!=len(headers):raise ValueError("Malformed archive row")
                    r={k:row[j] for k,j in indices.items()}
                    ident=ref(r["PROPERTY_ID"])
                    if ident is None:continue
                    n=norm(r["OWNER_NAME"])
                    if mode=="TEST" and not n.startswith("TEST "):raise ValueError("Non-TEST owner refused")
                    b,o,p,d,s,typ,reported,score=record(r)
                    valid_name=bool(n and len(n)<=160 and not any(ord(c)<32 or ord(c)==127 for c in n))
                    usable=int(valid_name and b is not None and b>0 and o==1 and p==0 and d==0 and s is not None and s==0)
                    # Include original field values in conflict signature;
                    # normalize owner name, city/state for exact duplicates.
                    fingerprint=json.dumps([n,norm(r["OWNER_CITY"]),norm(r["OWNER_STATE"]),str(b),str(o),str(p),str(d),str(s),typ,str(reported)],ensure_ascii=True,separators=(",",":"))
                    # Any conflicting owner, amount, claim state or metadata
                    # holds the entire ID, including otherwise unusable rows.
                    digest=opaque(key,"property",ident)
                    sig=opaque(key,"signature",fingerprint)
                    db.execute("INSERT INTO p(k,sig,n,cash,usable) VALUES(?,?,?,?,?) ON CONFLICT(k) DO UPDATE SET conflict=MAX(p.conflict,CASE WHEN p.sig!=excluded.sig THEN 1 ELSE 0 END)",(digest,sig,n if valid_name else "",b or 0,usable))
                    if i%100000==0:db.commit()
            db.commit()
            types=Counter(); tiers=Counter(); queue=[]; excluded=[]; queue_n=excluded_n=0
            # Group by exact normalized name only, never assert legal identity.
            # Sum in SQLite; overflow aborts, rather than silently rounding.
            for n,cash,count in db.execute("SELECT n,SUM(cash),COUNT(*) FROM p WHERE usable=1 AND conflict=0 GROUP BY n ORDER BY n"):
                if cash>MAX_SAFE or count>MAX_SAFE:raise ValueError("Group exceeds reader numeric bounds")
                typ=classify(n);types[typ]+=1
                g={"key":opaque(key,"group",n),"display":n,"owner_type":typ,"listed_cash_cents":cash,"property_count":count,"ev_cents":model_value(cash,typ,cfg),"tier":None}
                if typ in ("large_business","government","unknown"):
                    excluded_n+=1;target=excluded
                else:
                    queue_n+=1;target=queue
                target.append(g)
                # Keep a bounded top-500 per view. No score tie-break.
                if len(target)>LIMIT*2:
                    target.sort(key=lambda x:(-x["ev_cents"],x["key"]));del target[LIMIT:]
            for target in (queue,excluded):
                target.sort(key=lambda x:(-x["ev_cents"],x["key"]));del target[LIMIT:]
            for i,g in enumerate(queue):
                g["tier"]="ABCD"[min(3,i*4//len(queue))];tiers[g["tier"]]+=1
            result={"version":VERSION,"mode":mode,"snapshot_date":snapshot.isoformat(),"dataset":secrets.token_hex(32),"queue":queue,"excluded":excluded,"queue_total":queue_n,"excluded_total":excluded_n}
            return result,summary(types,tiers,queue)
        finally:db.close()

def test_archive(path,large=False):
    """Fixed fictional archive generator; no custom fixture path is read."""
    rows=[]
    names=["TEST ALPHA LLC","TEST BETA LLC","TEST GAMMA DELTA","TEST CITY OF EXAMPLE","TEST GLOBAL LLC","TEST UNKNOWN 42"]
    for i,n in enumerate(names,1):
        rows.append([str(i),"CK01","10000.00",str(10000+i*100)+".00","1","0","0","0",n,"TEST City","CA"])
    rows.append(rows[0][:])
    rows.extend([["99","CK01","1000","1000","1","0","0","0","TEST CONFLICT LLC","TEST City","CA"],["99","CK01","2000","2000","1","0","0","0","TEST CONFLICT LLC","TEST City","CA"]])
    if large:
        for i in range(1000,1600):
            rows.append([str(i),"CK01","10000",str(i*100),"1","0","0","0","TEST GROUP "+str(i)+" LLC","TEST City","CA"])
    with zipfile.ZipFile(path,"x",zipfile.ZIP_DEFLATED) as z:
        import io
        buf=io.StringIO(newline="");w=csv.writer(buf);w.writerow(FIELDS);w.writerows(rows);z.writestr("TEST-part.csv",buf.getvalue())

def write_new(path,data):
    with os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"w",encoding="utf-8") as f:
        json.dump(data,f,ensure_ascii=True,separators=(",",":"))

def date_input(value):
    if not value:
        if not sys.stdin.isatty():raise ValueError("Explicit download date required")
        value=input("Archive download date (YYYY-MM-DD): ").strip()
    d=date.fromisoformat(value)
    if d.isoformat()!=value or d>date.today():raise ValueError("Invalid archive download date")
    return d

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",nargs="?")
    p.add_argument("--snapshot-date")
    p.add_argument("--test-fixtures",action="store_true")
    p.add_argument("--output")
    p.add_argument("--confirm-private",action="store_true")
    a=p.parse_args()
    try:
        if not a.confirm_private:raise ValueError("Private confirmation required")
        if a.test_fixtures:
            if a.archive or not a.output or a.snapshot_date:raise ValueError("Fixed TEST fixture only")
            out=Path(a.output)
            if out.name!="TEST-ranked.json" or out.exists() or not out.parent.is_dir():raise ValueError("Use new TEST-ranked.json in disposable directory")
            with tempfile.TemporaryDirectory(prefix="TEST-rank-") as tmp:
                path=Path(tmp)/"TEST-archive.zip";test_archive(path)
                data,stats=_rank(path,date(2026,12,9),"TEST",Path(tmp))
            write_new(out,data)
        else:
            # Owner-only path: no gate override, network, or CI archive access.
            if any(os.environ.get(k) for k in ("CI","GITHUB_ACTIONS")):raise ValueError("Real mode prohibited in CI")
            require_real_data()
            private=ROOT/"private_data";reports=ROOT/"private_reports"
            if not a.archive or a.output or private.is_symlink() or reports.is_symlink() or not private.is_dir() or not reports.is_dir():raise ValueError("Use protected private directories and fixed output")
            path=Path(a.archive)
            if path.is_symlink() or path.resolve().parent!=private.resolve() or not path.is_file():raise ValueError("Archive must be in private_data")
            out=reports/"ranked.json"
            if out.exists() or out.is_symlink():raise ValueError("Refusing overwrite")
            data,stats=_rank(path,date_input(a.snapshot_date),"LOCAL_UNVERIFIED",reports)
            write_new(out,data)
        print(json.dumps(stats,sort_keys=True))
    except Exception:
        # Errors may contain private strings; never print exception, paths or rows.
        print("STOP: ranking refused or failed. Check private setup, data gates, schema and snapshot date.",file=sys.stderr)
        raise SystemExit(1) from None
if __name__=="__main__":main()
