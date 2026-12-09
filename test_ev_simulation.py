"""Deterministic TEST data and sensitivity/backtest; not an archive benchmark."""
from dataclasses import replace
from datetime import date
from decimal import Decimal
from collections import Counter
import json, random, sqlite3, copy, argparse
from recovery_score_v3 import Property, cfg_load,rank_properties,aggregate_report,OutcomeStore,dec
AS_OF=date(2026,12,9)
def fixture(i):
    segment=("small_business","small_business","individual","large_business","estate")[i%5]
    return Property(f"TEST-P-{i:06}",f"TEST-G-{i:06}",f"TEST-V-{i:06}",segment,True,
       "not_applicable" if segment=="individual" else "active",50000+(i*7919)%2500000,"published_cash",
       1+(i%7==0),0,0,i%17==0,"MS08" if i%3 else "SC12","2023-01-01","2026-12-08",
       True,True,False,False,"weak" if i%13==0 else "strong","financial",
       "0.85" if i%6 else "0.60",segment=="individual",segment in {"small_business","large_business"})
def fixtures(n=1800):
    return [fixture(i) for i in range(n)]
def report():
    cfg=cfg_load();rows=fixtures();ranked=rank_properties(rows,cfg,AS_OF);r=aggregate_report(ranked)
    base={x["owner_group_id"] for x in ranked if x["rank"] and x["rank"]<=100}
    sensitivity={}
    for segment in ("small_business","individual","large_business"):
        for parameter in ("contact","response","approved"):
            for multiplier in ("0.5","1.5"):
                c=copy.deepcopy(cfg);old=dec(c["segments"][segment][parameter]);c["segments"][segment][parameter]=str(min(Decimal(1),old*dec(multiplier)))
                rr=rank_properties(rows,c,AS_OF)
                top={x["owner_group_id"] for x in rr if x["rank"] and x["rank"]<=100}
                sensitivity[segment+"_"+parameter+"_"+multiplier]={"top100_overlap":len(top&base),"total_ev_cents":sum(x["ev_cents"] for x in rr)}
    rng=random.Random(20261209)
    with sqlite3.connect(":memory:") as db:
        outcomes=OutcomeStore(db)
        for x in ranked:
            if not x["eligible_for_ranking"]:continue
            g=x["owner_group_id"]
            if rng.random()<float(x["contact_probability"]):
                outcomes.record(g,"contact",str(AS_OF))
                if rng.random()<float(x["response_probability"]):
                    outcomes.record(g,"response",str(AS_OF));outcomes.record(g,"signed",str(AS_OF))
                    outcomes.record(g,"paid" if rng.random()<float(x["approval_probability"]) else "rejected",str(AS_OF))
        r["synthetic_outcome_counts"]=outcomes.counts()
    r["sensitivity"]=sensitivity;r["assumption_source"]=cfg["source"];r["simulation_seed"]=20261209
    return r
if __name__=="__main__":
    print(json.dumps(report(),sort_keys=True))
