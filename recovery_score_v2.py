"""Aggregate-only California cash claim complexity. No owner/contact fields read."""
import argparse,json,zipfile
from pathlib import Path
from datetime import datetime,timezone
VERSION='ca-cash-readiness-v2'
FIELDS=['PROPERTY_ID','PROPERTY_TYPE','CASH_REPORTED','SHARES_REPORTED','NO_OF_OWNERS','CURRENT_CASH_BALANCE','NUMBER_OF_PENDING_CLAIMS','NUMBER_OF_PAID_CLAIMS']
DIRECT=frozenset('CK01 CK02 CK03 CK04 CK05 CK06 CK07 CK10 CK12 CK13 CK14 CK15 CK16 AC01 AC02 AC03 AC04 AC06 MS05 MS08 MS09 MS10 MS11 MS16 UT01 UT03 28 56 57 61 79 82 83 85 87'.split())
def readiness(balance,owners,pending,paid,shares,property_type):
    if any(type(v) is not int or v<0 for v in (balance,owners,pending,paid)) or owners==0:return None
    if not isinstance(shares,bool) or not isinstance(property_type,str) or not property_type.strip():return None
    if balance==0:return 0
    n=4+2*(pending==0)+(paid==0)+(owners==1)+(not shares)+(property_type.split(':',1)[0].strip() in DIRECT)
    return min(n,3) if pending else min(n,6) if paid else n
def pilot_fit(owner_kind,size_verified,requested):
    if requested is not True:return 'Not eligible — no verified request'
    if owner_kind=='small_business' and size_verified is True:return 'Preferred pilot — verified small business'
    if owner_kind=='large_business' and size_verified is True:return 'Secondary pilot — verified large business'
    if owner_kind=='public_agency':return 'Separate government workflow'
    if owner_kind=='individual':return 'Individual claimant workflow'
    if owner_kind=='estate':return 'Authority review required'
    return 'Unverified organization size — review'
def summarize(path):
    from hygiene_gate import require_real_data
    require_real_data()
    import pandas as pd
    import numpy as np
    with zipfile.ZipFile(path) as z:
        members=[m for m in z.infolist() if not m.is_dir() and m.filename.lower().endswith('.csv')]
        if not 1<=len(members)<=32 or sum(m.file_size for m in members)>8*1024**3:raise ValueError('Invalid archive')
        parts=[]
        for m in members:
            with z.open(m) as f:
                parts.append(pd.read_csv(f,usecols=FIELDS,dtype={'PROPERTY_ID':'string','PROPERTY_TYPE':'string'},keep_default_na=False))
    data=pd.concat(parts,ignore_index=True);del parts
    scanned=len(data)
    for col in FIELDS[2:]:data[col]=pd.to_numeric(data[col],errors='coerce')
    if data.PROPERTY_ID.str.strip().eq('').any():raise ValueError('Missing property ID')
    u=data.drop_duplicates(subset=FIELDS);del data
    conflict=u.PROPERTY_ID.duplicated(keep=False)
    conflict_count=int(u.loc[conflict,'PROPERTY_ID'].nunique());u=u.loc[~conflict].copy()
    bal=u.CURRENT_CASH_BALANCE;cents=np.rint(bal*100)
    owners=u.NO_OF_OWNERS;pending=u.NUMBER_OF_PENDING_CLAIMS;paid=u.NUMBER_OF_PAID_CLAIMS;shares=u.SHARES_REPORTED
    valid=np.isfinite(bal)&(bal>=0)&(cents<=10**13)&(abs(bal*100-cents)<.001)&np.isfinite(shares)&(shares>=0)&u.PROPERTY_TYPE.str.strip().ne('')
    for col in (owners,pending,paid):valid &= np.isfinite(col)&(col>=0)&(col%1==0)
    valid &= owners>0
    direct=u.PROPERTY_TYPE.str.split(':',n=1).str[0].str.strip().isin(DIRECT)
    raw=4+2*(pending==0).astype(int)+(paid==0).astype(int)+(owners==1).astype(int)+(shares==0).astype(int)+direct.astype(int)
    scores=np.where(bal==0,0,np.where(pending>0,np.minimum(raw,3),np.where(paid>0,np.minimum(raw,6),raw)))
    groups=[]
    for s in range(11):
        mask=valid&(scores==s);n=int(mask.sum());v=int(cents[mask].sum());groups.append({'score':s,'count':n if n==0 or n>=10 else None,'cash_cents':v if n==0 or n>=10 else None})
    invalid=int((~valid).sum());clean=int(valid.sum());clean_cash=int(cents[valid].sum())
    return {'version':VERSION,'source':'user-supplied California $500+ archive','snapshot_date':None,'processed_at':datetime.now(timezone.utc).isoformat(),'rows_scanned':scanned,'unique_ids':len(u)+conflict_count,'conflicting_ids':conflict_count if conflict_count==0 or conflict_count>=10 else None,'invalid_ids':invalid if invalid==0 or invalid>=10 else None,'scored_ids':clean if all(g['count'] is not None for g in groups) else None,'scored_cash_cents':clean_cash if all(g['count'] is not None for g in groups) else None,'groups':groups,'owner_records_exported':0,'note':'Cash claim readiness heuristic, not a likelihood of recovery or conversion. Company size is not in the archive; pilot fit is separate and requires verified size and a claimant request.'}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive');p.add_argument('--output',required=True);a=p.parse_args()
    r=summarize(a.archive)
    with Path(a.output).open('x',encoding='utf-8') as f:json.dump(r,f,indent=2)
