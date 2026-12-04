"""California source adapter: local CSV/ZIP to privacy-preserving market statistics.
No owner names, addresses, contact details, or property identifiers in outputs.
"""
import argparse,csv,hashlib,io,json,os,re,sqlite3,tempfile,zipfile
from pathlib import Path
from decimal import Decimal,InvalidOperation
from contextlib import contextmanager
from datetime import datetime,timezone

SOURCE="https://www.sco.ca.gov/upd_download_property_records.html"
CLAIM="https://claimit.ca.gov/app/claim-search"
INVESTIGATORS="https://sco.ca.gov/upd_faq_investigator_about_q01.html"
BANDS=(500,1000,5000,10000,25000,50000,100000)
MAX_UNCOMPRESSED=8*1024**3
def norm(s):return re.sub(r"[^A-Z0-9]","",s.upper())
def column(headers,explicit,aliases):
    if explicit:
        if explicit not in headers:raise ValueError("Specified column not present")
        return explicit
    matches=[h for h in headers if norm(h) in aliases]
    if len(matches)!=1:raise ValueError("Missing or ambiguous required column; supply explicit mapping")
    return matches[0]
def cents(raw):
    try:
        v=Decimal(raw.strip().replace("$","").replace(",",""))
        if not v.is_finite() or v<0 or v>Decimal("100000000000") or v*100!=(v*100).to_integral_value():return None
        return int(v*100)
    except (InvalidOperation,AttributeError,ValueError):return None
@contextmanager
def csv_input(path):
    path=Path(path)
    if path.suffix.lower()==".zip":
        with zipfile.ZipFile(path) as z:
            members=[m for m in z.infolist() if not m.is_dir() and m.filename.lower().endswith(".csv")]
            if len(members)!=1:raise ValueError("ZIP must contain exactly one CSV")
            if members[0].file_size>MAX_UNCOMPRESSED:raise ValueError("Archive exceeds configured size limit")
            with z.open(members[0]) as b,io.TextIOWrapper(b,encoding="utf-8-sig",errors="strict",newline="") as f:yield f
    elif path.suffix.lower()==".csv":
        if path.stat().st_size>MAX_UNCOMPRESSED:raise ValueError("CSV exceeds configured size limit")
        with path.open(encoding="utf-8-sig",newline="") as f:yield f
    else:raise ValueError("Use official CSV or ZIP")
def summarize(path,id_column=None,amount_column=None,minimum_group=10):
    if type(minimum_group) is not int or minimum_group<10:raise ValueError("Minimum group must be at least ten")
    # IDs are hashed with a temporary random key; no owner columns are stored or returned.
    key=os.urandom(32)
    with tempfile.TemporaryDirectory(prefix="rd-ca-") as tmp:
        con=sqlite3.connect(Path(tmp)/"aggregate.sqlite")
        try:
            con.execute("CREATE TABLE p(id BLOB PRIMARY KEY, amount INTEGER NOT NULL, conflict INTEGER NOT NULL DEFAULT 0)")
            scanned=invalid=duplicates=0
            with csv_input(path) as f:
                reader=csv.DictReader(f)
                headers=reader.fieldnames or []
                if len(headers)!=len(set(headers)):raise ValueError("Duplicate column headers")
                pid=column(headers,id_column,{"PROPERTYID","PROPERTYIDNUMBER","PROPID"})
                amount=column(headers,amount_column,{"CURRENTCASHBALANCE","CASHBALANCE","AVAILABLEBALANCE","AMOUNT","CASHREPORTED"})
                for row in reader:
                    scanned+=1
                    ident=(row.get(pid) or "").strip()
                    value=cents(row.get(amount))
                    if not ident or len(ident)>128 or value is None:
                        invalid+=1;continue
                    digest=hashlib.blake2b(ident.encode(),key=key,digest_size=24).digest()
                    cursor=con.execute("INSERT OR IGNORE INTO p(id,amount) VALUES(?,?)",(digest,value))
                    if not cursor.rowcount:
                        duplicates+=1
                        con.execute("UPDATE p SET conflict=1 WHERE id=? AND amount!=?",(digest,value))
                    if scanned%100000==0:con.commit()
            con.commit()
            conflict=con.execute("SELECT count(*) FROM p WHERE conflict=1").fetchone()[0]
            count,total=con.execute("SELECT count(*),coalesce(sum(amount),0) FROM p WHERE conflict=0").fetchone()
            bands=[]
            bounds=[0]+list(BANDS)
            for i,low in enumerate(bounds):
                high=bounds[i+1] if i+1<len(bounds) else None
                n,value=con.execute("SELECT count(*),coalesce(sum(amount),0) FROM p WHERE conflict=0 AND amount>=? AND (? IS NULL OR amount<?)",(low*100,None if high is None else high*100,None if high is None else high*100)).fetchone()
                bands.append({"min_usd":low,"max_exclusive_usd":high,"count":n if n==0 or n>=minimum_group else None,"cash_cents":value if n==0 or n>=minimum_group else None})
            # Do not expose totals that could reveal suppressed bands by subtraction.
            disclose_total=count>=minimum_group and all(b["count"] is not None for b in bands)
            return {"state":"CA","source":SOURCE,"claim_url":CLAIM,"mode":"aggregate_only",
                    "generated_at":datetime.now(timezone.utc).isoformat(),"rows_scanned":scanned if scanned>=minimum_group else None,
                    "invalid_rows":invalid if invalid>=minimum_group else None,"duplicate_rows":duplicates if duplicates>=minimum_group else None,
                    "conflicting_property_ids":conflict if conflict>=minimum_group else None,
                    "unique_properties":count if disclose_total else None,"cash_cents":total if disclose_total else None,
                    "bands":bands,"minimum_group":minimum_group,"owner_records_exported":0,
                    "note":"Cash only; duplicate property IDs counted once, conflicting balances excluded. Input provenance must be confirmed by operator."}
        finally:con.close()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("input",help="Official state CSV or ZIP downloaded locally")
    p.add_argument("--id-column");p.add_argument("--amount-column")
    p.add_argument("--output",required=True)
    a=p.parse_args()
    report=summarize(a.input,a.id_column,a.amount_column)
    out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(out,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"w",encoding="utf-8") as f:json.dump(report,f,indent=2)
    print("Aggregate report created. No individual records exported.")
if __name__=="__main__":main()
