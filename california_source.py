"""California source adapter: local CSV/ZIP to privacy-preserving market statistics.
No owner names, addresses, contact details, or property identifiers in outputs.
"""
import argparse,csv,hashlib,io,json,os,re,sqlite3,tempfile,zipfile,time
from urllib.request import Request,build_opener,HTTPRedirectHandler
from urllib.error import HTTPError
from pathlib import Path
from decimal import Decimal,InvalidOperation
from contextlib import contextmanager
from datetime import datetime,timezone

SOURCE="https://www.sco.ca.gov/upd_download_property_records.html"
CLAIM="https://claimit.ca.gov/app/claim-search"
ARCHIVE="https://claimit.ca.gov/upd-property-records/04_From_500_To_Beyond.zip"
MAX_DOWNLOAD=2*1024**3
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
            if not 1<=len(members)<=32:raise ValueError("ZIP must contain 1–32 CSV partitions")
            if sum(m.file_size for m in members)>MAX_UNCOMPRESSED:raise ValueError("Archive exceeds configured size limit")
            def combined():
                expected=None
                for member in sorted(members,key=lambda m:m.filename):
                    with z.open(member) as b,io.TextIOWrapper(b,encoding="utf-8-sig",errors="strict",newline="") as f:
                        reader=csv.reader(f)
                        header=next(reader,None)
                        if not header:raise ValueError("Empty CSV partition")
                        if expected is None:
                            expected=header
                            yield header
                        elif header!=expected:raise ValueError("CSV partition headers differ")
                        yield from reader
            yield combined()
    elif path.suffix.lower()==".csv":
        if path.stat().st_size>MAX_UNCOMPRESSED:raise ValueError("CSV exceeds configured size limit")
        with path.open(encoding="utf-8-sig",newline="") as f:yield f
    else:raise ValueError("Use official CSV or ZIP")
def summarize(path,id_column=None,amount_column=None,minimum_group=10):
    from hygiene_gate import require_real_data
    require_real_data()
    if type(minimum_group) is not int or minimum_group<10:raise ValueError("Minimum group must be at least ten")
    # IDs are hashed with a temporary random key; no owner columns are stored or returned.
    key=os.urandom(32)
    with tempfile.TemporaryDirectory(prefix="rd-ca-") as tmp:
        con=sqlite3.connect(Path(tmp)/"aggregate.sqlite")
        try:
            con.execute("CREATE TABLE p(id BLOB PRIMARY KEY, amount INTEGER NOT NULL, conflict INTEGER NOT NULL DEFAULT 0)")
            scanned=invalid=duplicates=0
            with csv_input(path) as f:
                reader=iter(f) if Path(path).suffix.lower()==".zip" else csv.reader(f)
                headers=next(reader,[])
                if len(headers)!=len(set(headers)):raise ValueError("Duplicate column headers")
                pid=column(headers,id_column,{"PROPERTYID","PROPERTYIDNUMBER","PROPID"})
                amount=column(headers,amount_column,{"CURRENTCASHBALANCE"}) if amount_column or any(norm(h)=="CURRENTCASHBALANCE" for h in headers) else column(headers,None,{"CASHBALANCE","AVAILABLEBALANCE","AMOUNT","CASHREPORTED"})
                id_idx,amount_idx=headers.index(pid),headers.index(amount)
                for row in reader:
                    scanned+=1
                    if len(row)!=len(headers):
                        invalid+=1;continue
                    ident=row[id_idx].strip()
                    value=cents(row[amount_idx])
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
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
@contextmanager
def official_archive(opener=None):
    """Explicit local run, fixed official URL, no retries or redirect bypass."""
    from hygiene_gate import require_real_data
    require_real_data()
    opener=opener or build_opener(NoRedirect())
    req=Request(ARCHIVE,headers={"User-Agent":"RecoveryDesk aggregate analysis/1.0"})
    deadline=time.monotonic()+900
    with tempfile.TemporaryDirectory(prefix="rd-ca-download-") as tmp:
        path=Path(tmp)/"state.zip"
        with opener.open(req,timeout=30) as response,path.open("xb") as out:
            if response.geturl()!=ARCHIVE or response.status!=200:
                raise ValueError("Official archive unavailable")
            length=response.headers.get("Content-Length")
            if length and int(length)>MAX_DOWNLOAD:raise ValueError("Download exceeds configured limit")
            size=0
            while True:
                if time.monotonic()>deadline:raise ValueError("Download deadline exceeded")
                chunk=response.read(1024*1024)
                if not chunk:break
                size+=len(chunk)
                if size>MAX_DOWNLOAD:raise ValueError("Download exceeds configured limit")
                out.write(chunk)
            if length and size!=int(length):raise ValueError("Incomplete archive")
        yield path

def download_and_summarize(id_column=None,amount_column=None,opener=None):
    with official_archive(opener) as path:
        report=summarize(path,id_column,amount_column)
    report["download_url"]=ARCHIVE
    return report
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("input",nargs="?",help="Official state CSV or ZIP downloaded locally")
    p.add_argument("--download",action="store_true",help="Fetch the official $500+ ZIP once, process locally and discard temporary archive")
    p.add_argument("--id-column");p.add_argument("--amount-column")
    p.add_argument("--output",required=True)
    a=p.parse_args()
    if bool(a.input)==a.download:p.error('Choose a local input or --download')
    report=download_and_summarize(a.id_column,a.amount_column) if a.download else summarize(a.input,a.id_column,a.amount_column)
    out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(out,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"w",encoding="utf-8") as f:json.dump(report,f,indent=2)
    print("Aggregate report created. No individual records exported.")
if __name__=="__main__":main()
