"""Build only the synthetic Phase 2 static preview, outside the repo.
No source archive, contact enrichment, backend or publish operation.
"""
import argparse,json,re,os,tempfile
from pathlib import Path
from urllib.parse import urlsplit
from pilot_store import PilotStore
from phase2_desk import Phase2Desk,guard
from scripts.repo_hygiene import candidates,EMAIL,ID,ID_CONTEXT
ROOT=Path(__file__).resolve().parent
FILES={"index.html","phase2.css","phase2.js","demo-adapter.js","data.js"}
BANNER="TEST DATA - NOT REAL OWNERS - NO ACTIVITY OCCURS"
MODEL="ASSUMPTION MODEL, not a forecast"
PREFIX="window.PROCOVERY_TEST_DATA="
SEGMENTS={"small_business","individual","large_business","estate","unknown","institutional"}
STATES={"pending","blocked","owner_intake","approved_TEST","rejected_TEST"}
def subset(d,keys):
    return {k:d[k] for k in keys}
def project(row,index):
    p=row["payload"]["score"];c=row["payload"]["contact"]
    score=subset(p,("value_lower_bound_cents","ev_cents","v2_max","tier","property_count","reason","assumption_source","reason_codes","top_factors"))
    score["properties"]=[subset(x,("property_id","current_cash_cents","v2_score")) for x in p["properties"]]
    evidence=[]
    for e in c["evidence"]:
        # Only the modeled evidence fields the static UI actually renders.
        url=e["url"]
        if not (urlsplit(url).hostname or "").endswith(".test"):raise ValueError("Non-TEST evidence host")
        evidence.append(subset(e,("kind","url","observed_at","confidence")))
    result=subset(row,("group_id","segment","tier","amount_cents","ev_cents","status","digest","draft","diff","next_action"))
    result["display_name"]=f"TEST Owner {index:04d}"
    result["payload"]={"score":score,"contact":{"reason_codes":c["reason_codes"],"evidence":evidence},"checks":{"checks":row["payload"]["checks"]["checks"]}}
    result["timeline"]=[{"action":"seeded_TEST","created_at":"2026-12-09 TEST fixture"}]
    return result
def validate_data(d):
    if set(d)!={"mode","production_activation","rows"} or d["mode"]!="TEST" or d["production_activation"] is not False or len(d["rows"])!=1800:raise ValueError("Expected exactly 1800 TEST groups")
    seen=set()
    for i,r in enumerate(d["rows"],1):
        if r["display_name"]!=f"TEST Owner {i:04d}" or not re.fullmatch(r"TEST-G-[0-9]{6}",r["group_id"]) or r["group_id"] in seen or r["segment"] not in SEGMENTS or r["status"] not in STATES:
            raise ValueError("Unexpected owner identity or state")
        seen.add(r["group_id"])
        for p in r["payload"]["score"]["properties"]:
            if not re.fullmatch(r"TEST-P-[0-9]{6}",p["property_id"]):raise ValueError("Non-TEST property identifier")
        for e in r["payload"]["contact"]["evidence"]:
            if not (urlsplit(e["url"]).hostname or "").endswith(".test"):raise ValueError("Non-TEST evidence host")
def scan_bundle(dest):
    dest=Path(dest)
    if set(p.name for p in dest.iterdir())!=FILES:raise ValueError("Unexpected preview asset")
    for name in sorted(FILES):
        p=dest/name
        if p.is_symlink() or not p.is_file():raise ValueError("Linked or missing preview asset")
        raw=p.read_bytes()
        raw.decode("utf-8",errors="strict")
        # Strict preview policy: no emails even if reserved, and no non-TEST structured names.
        if EMAIL.search(raw) or ID.search(raw) or ID_CONTEXT.search(raw) or list(candidates(raw)):
            raise ValueError("Preview asset contains candidate PII")
        if name.endswith(".js") and re.search(rb"\b(?:fetch|XMLHttpRequest|WebSocket|sendBeacon)\s*\(",raw):raise ValueError("Unexpected network interface")
    html=(dest/"index.html").read_text()
    if BANNER not in html or MODEL not in html or "connect-src 'none'" not in html:raise ValueError("Missing TEST guard")
    data=(dest/"data.js").read_text()
    if not data.startswith(PREFIX) or not data.endswith(";\n"):raise ValueError("Unexpected data asset")
    validate_data(json.loads(data[len(PREFIX):-2]))
    print("TEST preview scan: 5 allowlisted assets; zero email, SSN/TIN or structured-name candidates; 1800 canonical TEST owner groups")
def build(dest):
    guard()
    if json.loads((ROOT/"hygiene-gate.json").read_text())["historical_status"]!="CLOSED":raise ValueError("Expected closed real-data gate")
    dest=Path(dest)
    if dest.exists() or dest.is_symlink():raise FileExistsError("Preview destination must be new")
    with tempfile.TemporaryDirectory(prefix="TEST-phase2-preview-") as tmp:
        desk=Phase2Desk(PilotStore(Path(tmp)/"TEST.sqlite"))
        if desk.seed()["inserted"]!=1800:raise ValueError("Expected fixed TEST seed")
        db=desk.read()
        try:ids=[r[0] for r in db.execute("SELECT group_id FROM phase2_leads ORDER BY group_id")]
        finally:db.close()
        rows=[project(desk.detail(g),i) for i,g in enumerate(ids,1)]
    d={"mode":"TEST","production_activation":False,"rows":rows}
    validate_data(d)
    html=(ROOT/"phase2.html").read_text().replace('href="/phase2.css"','href="phase2.css"').replace('<script src="/phase2.js" defer></script>','<script src="data.js" defer></script><script src="demo-adapter.js" defer></script><script src="phase2.js" defer></script>')
    html=html.replace('<meta charset="utf-8">','<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; script-src \'self\'; style-src \'self\'; img-src \'self\'; connect-src \'none\'; form-action \'none\'; base-uri \'none\'">')
    html=html.replace('<span class="test">TEST workspace · delivery disabled</span><a href="/desk">Legacy desk</a>','<span class="test">Static TEST preview</span>')
    html=html.replace('</header>','</header><div class="demo-banner" role="note">'+BANNER+'<span>'+MODEL+'</span></div>')
    html=html.replace("Load TEST fixtures","Reset TEST fixtures").replace("from the private database","from the static TEST dataset").replace("must pass on the server","are simulated here; no server exists").replace("Local private storage; no real data imported.","In-memory TEST simulation; reload resets all changes. No real data imported.")
    js=(ROOT/"phase2.js").read_text()
    old=re.search(r"async function api\(path,data\)\{[^\n]*\}",js)
    if not old:raise ValueError("Phase 2 API adapter changed")
    js=js[:old.start()]+"async function api(path,data){return window.demoApi(path,data)}"+js[old.end():]
    js=js.replace("function view(name){current=name;","function view(name){window.history.replaceState(null,'','#'+name);current=name;")
    js=js.replace("view(\"today\");\n","function route(){const name=location.hash.slice(1);view(nav.some(n=>n.dataset.view===name)?name:'today')}window.addEventListener('hashchange',route);route();\n")
    js=js.replace('$(\"case-title\").textContent=d.group_id;', '$(\"case-title\").textContent=d.display_name+\" · \"+d.group_id;')
    js=js.replace('const v of [r.group_id,words(r.segment)', 'const v of [r.display_name+\" · \"+r.group_id,words(r.segment)')
    css=(ROOT/"phase2.css").read_text()+"\n.demo-banner{position:sticky;top:0;z-index:10;padding:10px 18px;background:#fff0c9;color:#513500;border-bottom:1px solid #e5bf66;font-weight:800;text-align:center;font-size:14px}.demo-banner span{display:block;font-size:12px;font-weight:650}\n"
    dest.mkdir(parents=True)
    for name,content in {"index.html":html,"phase2.css":css,"phase2.js":js,"demo-adapter.js":(ROOT/"demo-adapter.js").read_text(),"data.js":PREFIX+json.dumps(d,ensure_ascii=True,separators=(",",":"))+";\n"}.items():
        (dest/name).write_text(content,encoding="utf-8")
    scan_bundle(dest)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",required=True)
    a=p.parse_args()
    build(a.output)
