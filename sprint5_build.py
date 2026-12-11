"""Generate a deterministic TEST-only sprint bundle; no archive or live source reads."""
import argparse,json,re,tempfile,os
from pathlib import Path
from urllib.parse import urlsplit
from decimal import Decimal
from pilot_store import PilotStore
from phase2_desk import Phase2Desk,guard
from recovery_score_v3 import cfg_load,expected_value,cent
from screening_floors import screening_floors
from business_archive_match import test_fixture_run
from scripts.repo_hygiene import candidates,EMAIL,ID,ID_CONTEXT
ROOT=Path(__file__).resolve().parent
FILES={"index.html","sprint5.css","sprint5.js","data.js"}
PREFIX="window.SPRINT5_TEST="
def project(row,i,cfg):
    s=row["payload"]["score"];c=row["payload"]["contact"];a=cfg["segments"][row["segment"]]
    evidence=[]
    for e in c["evidence"]:
        if not (urlsplit(e["url"]).hostname or "").endswith(".test"):raise ValueError("Non-TEST source")
        evidence.append({k:e[k] for k in ("kind","url","observed_at","confidence")})
    model={k:s[k] for k in ("fee_rate","contact_probability","response_probability","approval_probability","eligible_for_ranking","v2_max","tier","reason_codes","top_factors","ev_cents","expected_fee_cents","expected_cost_cents")}
    model.update({k:a[k] for k in ("research_cents","outreach_cents","support_cents")})
    gross,cost,ev,_=expected_value(row["amount_cents"],model["fee_rate"],model["contact_probability"],model["response_probability"],model["approval_probability"],model["research_cents"],model["outreach_cents"],model["support_cents"])
    if cent(ev)!=row["ev_cents"]:raise ValueError("EV projection mismatch")
    return {"group_id":row["group_id"],"display_name":f"TEST Owner {i:04d}","segment":row["segment"],"amount_cents":row["amount_cents"],"status":row["status"],"draft":row["draft"],"digest":row["digest"],"diff":row["diff"],"checks":row["payload"]["checks"]["checks"],"model":model,
            "properties":[{k:p[k] for k in ("property_id","current_cash_cents","v2_score")} for p in s["properties"]],
            "contact":{"route":c["route"],"authority_recorded":c["authority_recorded"],"entity_status":c["entity_status"],"reason_codes":c["reason_codes"],"evidence":evidence}}
def data():
    guard()
    gate=json.loads((ROOT/"hygiene-gate.json").read_text())
    if gate["historical_status"]!="CLOSED" or gate["production_activation"] is not False:raise ValueError("Gate must remain closed")
    cfg=cfg_load()
    with tempfile.TemporaryDirectory(prefix="TEST-sprint5-") as tmp:
        desk=Phase2Desk(PilotStore(Path(tmp)/"TEST.sqlite"))
        if desk.seed()["inserted"]!=1800:raise ValueError("Unexpected TEST seed")
        db=desk.read()
        try:ids=[r[0] for r in db.execute("SELECT group_id FROM phase2_leads ORDER BY group_id")]
        finally:db.close()
        rows=[project(desk.detail(g),i,cfg) for i,g in enumerate(ids,1)]
    bands=json.loads((ROOT/"sprint5-historical-bands.json").read_text())
    v1=json.loads((ROOT/"california-readiness.json").read_text())
    if bands["display_band_count"]!=sum(x["count"] for x in v1["groups"]) or bands["aggregate_cash_cents"]!=sum(x["cash_cents"] for x in v1["groups"]) or sum(x["count"] for x in bands["bands"])!=bands["display_band_count"] or abs(sum(x["display_cash_usd"] for x in bands["bands"])*100-bands["aggregate_cash_cents"])>400:raise ValueError("Aggregate reconciliation failed")
    floors={x["segment"]:x["base_floor_cents"] for x in screening_floors()["ranges"] if x["base_floor_cents"] is not None}
    return {"mode":"TEST","production_activation":False,"rows":rows,"historical_bands":bands["bands"],"floor_presets_cents":floors,"assumptions":cfg,"reviewed_sample":test_fixture_run(),"real_import_allowed":False}
def scan(dest):
    if set(p.name for p in dest.iterdir())!=FILES:raise ValueError("Unexpected sprint asset")
    for n in FILES:
        p=dest/n
        if p.is_symlink() or not p.is_file():raise ValueError("Unsafe asset")
        raw=p.read_bytes();raw.decode("utf-8")
        if EMAIL.search(raw) or ID.search(raw) or ID_CONTEXT.search(raw) or list(candidates(raw)):raise ValueError("PII candidate in sprint asset: "+n)
        if re.search(rb"\b(?:fetch|XMLHttpRequest|WebSocket|EventSource|sendBeacon)\s*\(",raw):raise ValueError("Network interface detected")
    raw=(dest/"data.js").read_text()
    if not raw.startswith(PREFIX) or not raw.endswith(";\n"):raise ValueError("Invalid data envelope")
    d=json.loads(raw[len(PREFIX):-2])
    if d["mode"]!="TEST" or d["production_activation"] is not False or len(d["rows"])!=1800:raise ValueError("Invalid seed")
    if d["assumptions"]!=cfg_load() or d["reviewed_sample"]!=test_fixture_run() or d["real_import_allowed"] is not False:raise ValueError("Unexpected assumption or import config")
    seen=set()
    for i,r in enumerate(d["rows"],1):
        if r["display_name"]!=f"TEST Owner {i:04d}" or not re.fullmatch(r"TEST-G-[0-9]{6}",r["group_id"]) or r["group_id"] in seen:raise ValueError("Invalid TEST identity")
        seen.add(r["group_id"])
        for p in r["properties"]:
            if not re.fullmatch(r"TEST-P-[0-9]{6}",p["property_id"]):raise ValueError("Invalid TEST property")
        for e in r["contact"]["evidence"]:
            if not (urlsplit(e["url"]).hostname or "").endswith(".test"):raise ValueError("Invalid TEST evidence")
    print("Sprint 5 scan: four assets, 1800 canonical TEST groups, zero PII patterns and network interfaces")
def build(dest):
    if dest.exists():raise ValueError("Output must not exist")
    d=data();dest.mkdir(parents=True)
    for src,n in (("sprint5.html","index.html"),("sprint5.css","sprint5.css"),("sprint5.js","sprint5.js")):
        (dest/n).write_bytes((ROOT/src).read_bytes())
    (dest/"data.js").write_text(PREFIX+json.dumps(d,ensure_ascii=True,separators=(",",":"))+";\n")
    scan(dest)
    import hashlib
    for n in sorted(FILES):print("SPRINT5 ASSET "+n+" sha256="+hashlib.sha256((dest/n).read_bytes()).hexdigest())
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--output",type=Path,required=True);build(p.parse_args().output)
