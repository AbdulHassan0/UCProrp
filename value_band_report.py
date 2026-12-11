"""Reproduce the historical *display* report, not an independent archive distribution.
Only previously committed aggregate/public HTML files are read. No archive/network.
"""
import argparse,json,re
from pathlib import Path
SOURCE_COMMIT="6924696232316c767806101fd7e4a487a250d406"
PROVENANCE="historical homepage transcription reconciled to committed V1 totals; not an independently recomputed archive distribution"
BAND=re.compile(r'<div class="ca-band"><span>\$([\d,]+)(?: to under \$([\d,]+)|\+) · ([\d,]+) properties</span><span>\$([\d,]+)</span>')
def num(s):return int(s.replace(",",""))
def parse_bands(html):
    if html.count('id="caBands"')!=1:raise ValueError("Missing or duplicate historical band container")
    section=html.split('id="caBands"',1)[1].split("</details>",1)[0]
    rows=[dict(min_usd=num(lo),max_exclusive_usd=num(hi) if hi else None,count=num(n),display_cash_usd=num(v)) for lo,hi,n,v in BAND.findall(section)]
    edges=[0,500,1000,5000,10000,25000,50000,100000]
    if [r["min_usd"] for r in rows]!=edges or [r["max_exclusive_usd"] for r in rows]!=edges[1:]+[None]:raise ValueError("Unexpected band edges")
    for r in rows:
        if r["count"]<10 or r["display_cash_usd"]<0:raise ValueError("Invalid historical band")
    return rows
def generate(root):
    root=Path(root)
    a=json.loads((root/"california-readiness.json").read_text())
    if a.get("version")!="ca-cash-readiness-v1" or a.get("owner_records_exported")!=0:raise ValueError("Unexpected aggregate provenance")
    rows=parse_bands((root/"index.html").read_text())
    n=sum(r["count"] for r in rows)
    c=sum(r["display_cash_usd"] for r in rows)
    ac=sum(g["cash_cents"] for g in a["groups"])
    if n!=a["unique_properties"] or n!=sum(g["count"] for g in a["groups"]) or abs(c*100-ac)>len(rows)*50:raise ValueError("Historical band totals do not reconcile")
    return dict(version="ca-value-bands-historical-display-v1",provenance=PROVENANCE,source_commit=SOURCE_COMMIT,source_file="index.html#caBands",aggregate_source="california-readiness.json",snapshot_date=a["snapshot_date"],processed_at=a["processed_at"],unique_properties=a["unique_properties"],aggregate_cash_cents=ac,display_band_count=n,display_band_cash_usd=c,rounding_difference_cents=c*100-ac,bands=rows)
def check(source_root,homepage,report_path):
    expected=json.loads(Path(report_path).read_text())
    if generate(source_root)!=expected:raise ValueError("Committed historical report differs from source snapshot or aggregate totals")
    if parse_bands(Path(homepage).read_text())!=expected["bands"]:raise ValueError("Homepage value bands differ from committed report")
    print("Historical value bands: 8 rows match; count and rounded cash reconcile to committed V1 totals; no independent archive distribution verified")
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-root",type=Path,default=Path("."))
    p.add_argument("--homepage",type=Path,default=Path("index.html"))
    p.add_argument("--report",type=Path,default=Path("california-value-bands.json"))
    p.add_argument("--write",action="store_true",help="Create report from pinned historical display; does not replace existing file")
    a=p.parse_args()
    if a.write:
        with a.report.open("x",encoding="utf-8") as f:json.dump(generate(a.source_root),f,indent=2);f.write("\n")
    else:check(a.source_root,a.homepage,a.report)
