"""Disposable 3.4M-row TEST metadata benchmark; no archive rows or real data."""
import json,re,sqlite3,tempfile,time
from pathlib import Path
from types import SimpleNamespace
from phase2_desk import Phase2Desk,SCHEMA,page_query
N=3_400_000
with tempfile.TemporaryDirectory(prefix="TEST-scale-") as tmp:
    db=Path(tmp)/"TEST-scale.sqlite3";conn=sqlite3.connect(db)
    conn.execute("PRAGMA journal_mode=OFF");conn.execute("PRAGMA synchronous=OFF")
    indices=re.findall(r"CREATE INDEX IF NOT EXISTS [^;]+;",SCHEMA)
    conn.executescript(re.sub(r"CREATE INDEX IF NOT EXISTS [^;]+;","",SCHEMA))
    for start in range(1,N+1,100000):
        end=min(N,start+99999)
        conn.execute("""WITH RECURSIVE seq(i) AS (SELECT ? UNION ALL SELECT i+1 FROM seq WHERE i<?)
        INSERT INTO phase2_leads SELECT printf('TEST-SCALE-%08d',i),
          CASE i%4 WHEN 0 THEN 'small_business' WHEN 1 THEN 'large_business' WHEN 2 THEN 'individual' ELSE 'estate' END,
          (i%10)+1,50000+(i*7919)%2500000,(i*97)%600000-25000,
          CASE i%3 WHEN 0 THEN 'pending' WHEN 1 THEN 'blocked' ELSE 'owner_intake' END,
          '{}','','' FROM seq""",(start,end));conn.commit()
    for ddl in indices:conn.execute(ddl)
    conn.execute("ANALYZE");conn.commit()
    assert conn.execute("SELECT count(*) FROM phase2_leads").fetchone()[0]==N
    conn.close()
    desk=object.__new__(Phase2Desk);desk.store=SimpleNamespace(path=db)
    results={}
    for name,query in {
        "ev":{},"amount":{"sort":"amount"},
        "status":{"status":"pending"},"segment":{"segment":"small_business"},
        "tier":{"tier":10},"combined":{"status":"pending","segment":"small_business","tier":9},
        "cash_range":{"sort":"amount","min_amount":200000,"max_amount":1000000}
    }.items():
        elapsed=[];seen=set();q={**query,"limit":50}
        for i in range(5):
            start=time.perf_counter();page=desk.list(q);elapsed.append((time.perf_counter()-start)*1000)
            assert len(page["rows"])==50 and page["next"]
            ids={r["group_id"] for r in page["rows"]};assert not ids&seen;seen|=ids
            q={**query,"limit":50,**page["next"]}
        # Target one-second metadata query budget on the CI runner; exclude fixture/index creation.
        results[name]={"p_max_ms":round(max(elapsed),2),"pages":5,"records":len(seen)}
        if max(elapsed)>1000:raise SystemExit("TEST lead query exceeded 1000 ms budget")
    print(json.dumps({"label":"TEST","rows":N,"page_budget_ms":1000,"queries":results},sort_keys=True))
