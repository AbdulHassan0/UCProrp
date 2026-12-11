"""Build a strictly allowlisted public release. Never copy private data or API pages."""
import argparse,json,re,shutil,tempfile
from pathlib import Path
PUBLIC_FILES=("index.html","california-claim.html","claim-assistant.html","recovery-score.html","procovery.css","TEST-claim-matches.json")
def check_aggregate(root):
    r=json.loads((root/"california-readiness.json").read_text(encoding="utf-8"))
    if r.get("state")!="CA" or r.get("version")!="ca-cash-readiness-v1" or r.get("owner_records_exported")!=0:
        raise ValueError("Invalid public aggregate provenance")
    if set(r)!={"version","state","processed_at","source","snapshot_date","rows_scanned","unique_properties","invalid_rows","conflicting_properties","groups","owner_records_exported","note"}:
        raise ValueError("Unexpected public aggregate keys")
    groups=r["groups"]
    if len(groups)!=12 or [g["score"] for g in groups]!=list(range(11))+[None]:
        raise ValueError("Unexpected score groups")
    for g in groups:
        if set(g)!={"score","count","cash_cents"}:raise ValueError("Unexpected score fields")
        n,v=g["count"],g["cash_cents"]
        if type(n) is not int or type(v) is not int or n<0 or v<0 or 0<n<10 or (n==0 and v!=0):
            raise ValueError("Unpublishable score group")
    total=sum(g["count"] for g in groups)
    cash=sum(g["cash_cents"] for g in groups)
    if total!=r["unique_properties"]:raise ValueError("Aggregate count mismatch")
    html=(root/"index.html").read_text(encoding="utf-8")
    if 'id="rows"' in html or 'const seed=' in html or 'owner-demo.html' in html or 'demo-fixtures.html' in html:
        raise ValueError("Synthetic workflow found on operational homepage")
    visible={int(s):(int(n),int(v)) for s,n,v in re.findall(r'data-score="(\d+)" data-count="(\d+)" data-cents="(\d+)"',html)}
    expected={g["score"]:(g["count"],g["cash_cents"]) for g in groups if g["score"] is not None and g["count"]}
    if visible!=expected or sum(n for n,v in visible.values())!=total or sum(v for n,v in visible.values())!=cash:
        raise ValueError("Public score display does not reconcile to aggregate")
    return {"unique_properties":total,"cash_cents":cash}

def check_v2(root):
    r=json.loads((root/"california-readiness-v2.json").read_text(encoding="utf-8"))
    if r.get("version")!="ca-cash-readiness-v2" or r.get("owner_records_exported")!=0:raise ValueError("Invalid v2 report")
    groups=r["groups"]
    if [g["score"] for g in groups]!=list(range(11)):raise ValueError("Invalid v2 groups")
    for g in groups:
        if set(g)!={"score","count","cash_cents"} or type(g["count"]) is not int or type(g["cash_cents"]) is not int or g["count"]<0 or g["cash_cents"]<0 or 0<g["count"]<10:raise ValueError("Invalid v2 group")
    expected={g["score"]:(g["count"],g["cash_cents"]) for g in groups if g["count"]}
    page=(root/"recovery-score.html").read_text(encoding="utf-8")
    visible={int(s):(int(n),int(v)) for s,n,v in re.findall(r'data-v2-score="(\d+)" data-count="(\d+)" data-cents="(\d+)"',page)}
    if visible!=expected or sum(n for n,v in visible.values())!=r["scored_ids"] or sum(v for n,v in visible.values())!=r["scored_cash_cents"]:raise ValueError("V2 dashboard mismatch")
    if r["scored_ids"]+r["conflicting_ids"]+r["invalid_ids"]!=r["unique_ids"]:raise ValueError("V2 ID count mismatch")
    home=(root/"index.html").read_text(encoding="utf-8")
    section=home.split('id="v2-overview"',1)[-1].split("</section>",1)[0]
    homepage={int(s):int(n.replace(",","")) for s,n in re.findall(r'<strong>(\d+)/10</strong><div class="pro-bar-track"[^>]*><i[^>]*></i></div><span>([\d,]+)</span>',section)}
    if homepage!={s:n for s,(n,v) in expected.items()}:raise ValueError("V2 homepage distribution mismatch")

def build(root,dest):
    root=Path(root).resolve(strict=True);dest=Path(dest).absolute()
    if dest.exists() or dest.is_symlink():raise FileExistsError("Release destination must be new")
    totals=check_aggregate(root)
    check_v2(root)
    for name in PUBLIC_FILES:
        p=root/name
        if p.is_symlink() or not p.is_file():raise ValueError("Missing or linked public asset")
        if p.stat().st_size>2*1024*1024:raise ValueError("Unexpectedly large public asset")
        if name.endswith(".html"):
            h=p.read_text(encoding="utf-8")
            if re.search(r'(?i)(?:fetch\s*\(\s*["\x27]/api/|action\s*=\s*["\x27]/api/|href\s*=\s*["\x27]/(?:desk|owners|research|correspondence|claim-queue|california/cases)(?:["\x27?]))',h):
                raise ValueError("Private API or workspace referenced from public asset")
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".rd-release-",dir=dest.parent) as tmp:
        stage=Path(tmp)/"site";stage.mkdir()
        for name in PUBLIC_FILES:shutil.copyfile(root/name,stage/name)
        (stage/".nojekyll").touch()
        if set(p.name for p in stage.iterdir())!=set(PUBLIC_FILES)|{".nojekyll"}:raise ValueError("Unexpected public release file")
        stage.rename(dest)
    return totals

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",default=".");p.add_argument("--output",default="_site")
    a=p.parse_args();print(json.dumps(build(a.root,a.output),sort_keys=True))
