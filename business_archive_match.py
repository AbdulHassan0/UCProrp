"""Match a locally reviewed business roster to the California archive.

Only explicit, reviewed legal entities are eligible. No fuzzy personal matches,
owner-address or contact export, network calls, or publication. Archive matches
are not current state status, entitlement, permission to contact, or recovery.
"""
import argparse,csv,io,json,re,zipfile,os,hashlib,tempfile
from collections import defaultdict
from datetime import date,datetime,timezone,timedelta
from decimal import Decimal,InvalidOperation
from pathlib import Path
from urllib.parse import urlsplit
from recovery_score_v2 import readiness,DIRECT

VERSION="procovery-reviewed-business-list-v1"
FIELDS={"name","city","state","size","entity_source","size_source","reviewed_on","entity_reviewed"}
# Exact normalization only; no suffix removal, alias guessing or name parsing.
def norm(x):return " ".join(x.strip().upper().split())
def url(x):
    if not isinstance(x,str) or len(x)>500:raise ValueError("Invalid evidence URL")
    p=urlsplit(x)
    if p.scheme!="https" or not p.hostname or p.username or p.password or p.query or p.fragment:raise ValueError("Use a clean HTTPS evidence URL")
    return x
def textval(x,maxlen):
    if not isinstance(x,str) or not x.strip() or len(x)>maxlen or any(ord(c)<32 for c in x):raise ValueError("Invalid roster text")
    return x.strip()
def validate_roster(data,today=None):
    today=today or datetime.now(timezone.utc).date()
    if not isinstance(data,list) or not 1<=len(data)<=10000:raise ValueError("Roster must have 1–10,000 reviewed organizations")
    out={}
    for r in data:
        if not isinstance(r,dict) or set(r)!=FIELDS or r["entity_reviewed"] is not True:raise ValueError("Exact reviewed roster schema required")
        name=textval(r["name"],160);city=textval(r["city"],80);state=textval(r["state"],2).upper()
        if not re.fullmatch(r"[A-Z]{2}",state):raise ValueError("State abbreviation required")
        if r["size"] not in ("small","unknown","large","agency"):raise ValueError("Unsupported size category")
        reviewed=date.fromisoformat(r["reviewed_on"])
        if reviewed>today or reviewed<today-timedelta(days=90):raise ValueError("Refresh entity review (90-day maximum)")
        entity=url(r["entity_source"])
        size_source=url(r["size_source"]) if r["size"] in ("small","large","agency") else None
        if r["size"]=="unknown" and r["size_source"] is not None:raise ValueError("Unknown size has no verified source")
        k=(norm(name),norm(city),state)
        if k in out:raise ValueError("Duplicate roster entity and city")
        out[k]={**r,"name":name,"city":city,"state":state,"entity_source":entity,"size_source":size_source}
    return out
def decimal(x):
    try:
        v=Decimal(x.strip())
        if v.is_finite() and v>=0:return v
    except (InvalidOperation,ValueError,AttributeError):pass
    return None
def cents(x):
    v=decimal(x)
    if v is None or v>10**11 or v*100!=(v*100).to_integral_value():return None
    return int(v*100)
def uint(x):
    v=decimal(x)
    return int(v) if v is not None and v<=10**9 and v==v.to_integral_value() else None
def ref(x):
    x=x.strip()
    if not re.fullmatch(r"[0-9]{1,24}",x):return None
    return x.lstrip("0") or None
def record(row):
    b=cents(row["CURRENT_CASH_BALANCE"]);o=uint(row["NO_OF_OWNERS"]);p=uint(row["NUMBER_OF_PENDING_CLAIMS"]);d=uint(row["NUMBER_OF_PAID_CLAIMS"]);s=decimal(row["SHARES_REPORTED"])
    typ=row["PROPERTY_TYPE"].strip()
    score=readiness(b,o,p,d,None if s is None else s>0,typ)
    # Include original reported cash and complete type in conflict checks.
    return (b,o,p,d,s,typ,cents(row["CASH_REPORTED"]),score)
def identity(row):return (norm(row["OWNER_NAME"]),norm(row["OWNER_CITY"]),norm(row["OWNER_STATE"]))
def scan(path,roster):
    from hygiene_gate import require_operational_data
    require_operational_data()
    return _scan(path,roster)
def _scan(path,roster,today=None):
    vetted=validate_roster(roster,today=today)
    required={"PROPERTY_ID","PROPERTY_TYPE","CASH_REPORTED","CURRENT_CASH_BALANCE","NO_OF_OWNERS","NUMBER_OF_PENDING_CLAIMS","NUMBER_OF_PAID_CLAIMS","SHARES_REPORTED","OWNER_NAME","OWNER_CITY","OWNER_STATE"}
    found={};conflicts=set();rows=0
    with zipfile.ZipFile(path) as z:
        members=sorted([m for m in z.infolist() if not m.is_dir() and m.filename.lower().endswith(".csv")],key=lambda m:m.filename)
        if not 1<=len(members)<=32 or sum(m.file_size for m in members)>8*1024**3:raise ValueError("Invalid archive")
        def iterate():
            for m in members:
                with z.open(m) as f,io.TextIOWrapper(f,encoding="utf-8-sig",newline="") as stream:
                    reader=csv.DictReader(stream)
                    if not required<=set(reader.fieldnames or []):raise ValueError("Required archive column missing")
                    for r in reader:
                        if None in r or any(r.get(k) is None for k in required):raise ValueError("Malformed archive record")
                        yield r
        # First pass finds roster matches. Second checks every occurrence of those IDs,
        # including occurrences that do not match the roster.
        for r in iterate():
            rows+=1
            k=identity(r)
            if k not in vetted:continue
            i=ref(r["PROPERTY_ID"])
            if i is None:continue
            values=record(r)
            if values[-1]!=10 or values[6] is None:continue
            match=(k,values)
            if i in found and found[i]!=match:conflicts.add(i)
            found.setdefault(i,match)
        for r in iterate():
            i=ref(r["PROPERTY_ID"])
            if i in found and found[i]!=(identity(r),record(r)):conflicts.add(i)
    groups=defaultdict(list)
    for i,(k,values) in found.items():
        if i in conflicts:continue
        r=vetted[k]
        b,o,p,d,s,typ,reported,score=values
        groups[k].append({"id":i,"name":r["name"],"city":r["city"],"state":r["state"],"cents":b,"type":typ,"owners":o,"pending":p,"paid":d,"shares":False,"score":score,"size":r["size"],"entity_source":r["entity_source"],"size_source":r["size_source"],"reviewed_on":r["reviewed_on"]})
    ranks={"small":0,"unknown":1,"large":2,"agency":3}
    # One per organization per pass, within each priority tier.
    for g in groups.values():g.sort(key=lambda x:(-x["cents"],x["id"]))
    result=[]
    for size in ranks:
        current=[g for g in groups.values() if g[0]["size"]==size]
        current.sort(key=lambda g:(-g[0]["cents"],g[0]["name"],g[0]["id"]))
        for i in range(max(map(len,current),default=0)):
            result.extend(sorted((g[i] for g in current if i<len(g)),key=lambda x:(-x["cents"],x["name"],x["id"])))
    return {"version":VERSION,"source":"local California archive and operator-reviewed organization roster","rows_scanned":rows,"roster_count":len(vetted),"conflicts_excluded":len(conflicts),"claims":result,"snapshot_date":None,"owner_contact_records_exported":0}
# Immutable, bundled, offline TEST fixture contract. No caller-selected archive
# or roster accepted by this path. Compare fixture contents before processing.
def test_fixture_run():
    root=Path(__file__).resolve().parent/"fixtures"
    as_of=date(2026,12,9)
    expected=[]
    for i,size in ((1,"small"),(2,"small"),(3,"large"),(4,"unknown")):
        suffix=f"{i:04d}"
        expected.append(dict(name="TEST Owner "+suffix,city="TEST City",state="CA",size=size,
            entity_source="https://example.com/entity/"+suffix,
            size_source=None if size=="unknown" else "https://example.com/size/"+suffix,
            reviewed_on=as_of.isoformat(),entity_reviewed=True))
    expected_csv=(
        "PROPERTY_ID,PROPERTY_TYPE,CASH_REPORTED,CURRENT_CASH_BALANCE,NO_OF_OWNERS,NUMBER_OF_PENDING_CLAIMS,NUMBER_OF_PAID_CLAIMS,SHARES_REPORTED,OWNER_NAME,OWNER_CITY,OWNER_STATE\n"
        + "".join(f"{i},CK01,{v}.00,{v}.00,1,{pending},0,0,TEST Owner {owner:04d},TEST City,CA\n"
        for i,v,owner,pending in ((1,9000,1,0),(2,8000,1,0),(3,7000,2,0),(4,12000,3,0),(5,4000,4,0),(6,5000,2,1),(1,9000,1,0),(7,1000,1,0),(7,2000,2,0))))
    roster=json.loads((root/"TEST-reviewed-roster.json").read_text(encoding="utf-8"))
    data=(root/"TEST-archive.csv").read_text(encoding="utf-8")
    if roster!=expected or data!=expected_csv:raise ValueError("Bundled TEST fixtures do not match the fixed synthetic contract")
    with tempfile.TemporaryDirectory(prefix="TEST-matcher-") as tmp:
        archive=Path(tmp)/"TEST-archive.zip"
        with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED) as z:z.writestr("TEST-part.csv",data)
        result=_scan(archive,roster,today=as_of)
    result.update(label="TEST",source="TEST synthetic reviewed business matches")
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",nargs="?");p.add_argument("roster",nargs="?");p.add_argument("--test-fixtures",action="store_true",help="Run only fixed bundled TEST inputs");p.add_argument("--output",required=True);p.add_argument("--confirm-private",action="store_true")
    a=p.parse_args()
    if not a.confirm_private:p.error("Confirm private local output; do not publish the resulting records")
    if a.test_fixtures:
        if a.archive or a.roster:p.error("TEST fixtures do not accept custom inputs")
        result=test_fixture_run()
    else:
        if not a.archive or not a.roster:p.error("Provide archive and roster or --test-fixtures")
        from hygiene_gate import require_operational_data
        require_operational_data()
        roster=json.loads(Path(a.roster).read_text(encoding="utf-8"))
        result=scan(a.archive,roster)
    with os.fdopen(os.open(a.output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"w",encoding="utf-8") as f:json.dump(result,f,ensure_ascii=False)
    print("Rows scanned:",result["rows_scanned"],"matched score-10 claims:",len(result["claims"]),"conflicts held:",result["conflicts_excluded"])
if __name__=="__main__":main()
