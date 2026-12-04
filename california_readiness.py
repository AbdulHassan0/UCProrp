"""Aggregate cash claim readiness, not probability of outreach response or recovery."""
import argparse,csv,io,zipfile,sqlite3,tempfile,json,hashlib,os
from decimal import Decimal,InvalidOperation
from pathlib import Path
from datetime import datetime,timezone
VERSION='ca-cash-readiness-v1'
FIELDS=('PROPERTY_ID','CURRENT_CASH_BALANCE','NO_OF_OWNERS','NUMBER_OF_PENDING_CLAIMS','NUMBER_OF_PAID_CLAIMS')
def uint(v):
    v=v.strip()
    return int(v) if v.isascii() and v.isdecimal() and len(v)<=9 else None
def cash(v):
    try:
        n=Decimal(v.strip())*100
        return int(n) if n.is_finite() and 0<=n<=10**13 and n==n.to_integral_value() else None
    except (InvalidOperation,ValueError):return None
def readiness(balance,owners,pending,paid):
    if any(type(x) is not int or x<0 for x in (balance,owners,pending,paid)) or owners==0:return None
    if balance==0:return 0
    score=5+3*(pending==0)+int(paid==0)+int(owners==1)
    if pending:score=min(score,3)
    elif paid:score=min(score,6)
    return score

def summarize(path):
    with tempfile.TemporaryDirectory(prefix='ca-readiness-') as tmp,zipfile.ZipFile(path) as z:
        members=sorted((m for m in z.infolist() if not m.is_dir() and m.filename.lower().endswith('.csv')),key=lambda m:m.filename)
        if not 1<=len(members)<=32 or sum(m.file_size for m in members)>8*1024**3:raise ValueError('Invalid archive')
        db=sqlite3.connect(Path(tmp)/'scratch.sqlite');db.execute('PRAGMA synchronous=OFF');db.execute('PRAGMA journal_mode=OFF')
        db.execute('CREATE TABLE p(id BLOB PRIMARY KEY,amount INTEGER,owners INTEGER,pending INTEGER,paid INTEGER,conflict INTEGER DEFAULT 0) WITHOUT ROWID')
        key=os.urandom(32);scanned=invalid=0;batch=[]
        stmt='INSERT INTO p(id,amount,owners,pending,paid) VALUES(?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET conflict=1 WHERE p.amount IS NOT excluded.amount OR p.owners IS NOT excluded.owners OR p.pending IS NOT excluded.pending OR p.paid IS NOT excluded.paid'
        try:
            for member in members:
                with z.open(member) as b,io.TextIOWrapper(b,encoding='utf-8-sig',newline='') as f:
                    reader=csv.reader(f);headers=next(reader);idx=[headers.index(h) for h in FIELDS]
                    for row in reader:
                        scanned+=1
                        if len(row)!=len(headers):invalid+=1;continue
                        ident=row[idx[0]].strip();v=cash(row[idx[1]])
                        if not ident or len(ident)>128 or v is None:invalid+=1;continue
                        values=[uint(row[i]) for i in idx[2:]]
                        digest=hashlib.blake2b(ident.encode(),key=key,digest_size=16).digest()
                        batch.append((digest,v,*values))
                        if len(batch)>=20000:db.executemany(stmt,batch);db.commit();batch.clear()
            db.executemany(stmt,batch);db.commit()
            db.create_function('readiness',4,readiness,deterministic=True)
            counts=db.execute('SELECT CASE WHEN conflict=1 THEN NULL ELSE readiness(amount,owners,pending,paid) END AS score,count(*),sum(amount) FROM p GROUP BY score').fetchall()
            total=db.execute('SELECT count(*) FROM p').fetchone()[0]
            conflicts=db.execute('SELECT count(*) FROM p WHERE conflict=1').fetchone()[0]
            groups=[];raw={s:(n,v) for s,n,v in counts}
            for score in list(range(11))+[None]:
                n,v=raw.get(score,(0,0));groups.append({'score':score,'count':n if n==0 or n>=10 else None,'cash_cents':v if n==0 or n>=10 else None})
            return {'version':VERSION,'state':'CA','processed_at':datetime.now(timezone.utc).isoformat(),'source':'user-supplied California $500+ archive','snapshot_date':None,'rows_scanned':scanned,'unique_properties':total if all(g['count'] is not None for g in groups) else None,'invalid_rows':invalid if invalid==0 or invalid>=10 else None,'conflicting_properties':conflicts if conflicts==0 or conflicts>=10 else None,'groups':groups,'owner_records_exported':0,'note':'Heuristic cash claim readiness; not outreach response, ownership verification, legal eligibility or predicted probability. Zero cash may include securities.'}
        finally:db.close()
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive');p.add_argument('--output',required=True);a=p.parse_args();r=summarize(a.archive)
    with os.fdopen(os.open(a.output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'w') as f:json.dump(r,f,indent=2)
