"""Assemble and check the preserved public release + immutable synthetic preview.
No live archive access. Findings report path, category and count only.
"""
import argparse,hashlib,json,os,re
from html.parser import HTMLParser
from pathlib import Path

ROOT_REF="6924696232316c767806101fd7e4a487a250d406"
ROOT_BLOBS={
    "index.html":"f15fcc929634417c6a5fbb0119e2d8c6aa27b995",
    "california-claim.html":"0bbb2e3a4d779be2fc51d947297a53268d6f93ef",
    "claim-assistant.html":"827781b71dd5fd540d652f0d763eb319e05f3d66",
    "recovery-score.html":"8c210c0e19eee218bd6156684a725df03dbfe4f6",
    "procovery.css":"41ab0abbe01271f7e1354a55df58c2e6e7aa5b00",
    ".nojekyll":"e69de29bb2d1d6434b8b29ae775ad8c2e48c5391",
}
REVIEWED_ROOT_FILES={'claim-assistant.html'}
# No official state phone occurs in the old assistant. No exceptions granted.
OFFICIAL_STATE_PHONES={}
# Verified optional-readiness Claim Assistant build 48ebe8c; run 48989671353, artifact 16622659527.
PREVIEW_SHA256={
    "data.js":"366c13494b388c21d05255d05342bb0a03afc1f56b43406338d4690c2f63336a",
    "index.html":"194858f6353fbbd702b740b08d33204ca38fae6b6deb9616426760eeb726bb6b",
    "sprint5.css":"c456920857c67f1bc80b6b34e4fa8ce844b3599311d6eeb82f0ed89ce001a00e",
    "sprint5.js":"321bdf5c6b8337a39ac6fcd15a38ef469f04f93b7def8d96e1b979296e044cf2",
}
BANNER="TEST DATA - NOT REAL OWNERS - NO ACTIVITY OCCURS"
MODEL="ASSUMPTION MODEL, not a forecast"
ROUTES=("today","leads","case","review","roster","score","explorer","pipeline","compliance","settings")
PATTERNS={
    "email":re.compile(rb"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}(?:[A-Za-z0-9-]*[A-Za-z0-9])?"),
    "ssn_tin":re.compile(rb"(?<!\d)(?:\d{3}-\d{2}-\d{4}|\d{2}-\d{7})(?!\d)"),
    "ssn_tin_context":re.compile(rb"(?i)\b(?:ssn|tin|ein|taxpayer_id)\s*['\"]?\s*[:=]\s*['\"]?\d{9}(?!\d)"),
    # Conservative candidate screen, including publicly listed phones: no automatic clearance.
    "phone":re.compile(rb"(?<!\d)(?:\+?1[ .-]?)?\(?[2-9]\d{2}\)?[ .-]\d{3}[ .-]\d{4}(?!\d)"),
}
NAME=re.compile(rb"""(?i)(?:['"])?(?:owner_name|ownerName|claimant_name|full_name|first_name|last_name|contact_name|company|owner|claimant)(?:['"])?\s*[:=]\s*['"]([^'"\r\n]{2,160})['"]""")
CASE_NAME=re.compile(rb"""(?i)(?:\{|,)\s*['"]?name['"]?\s*:\s*['"]([^'"\r\n]{2,160})['"]\s*,\s*['"]?id['"]?\s*:""")
NETWORK=re.compile(rb"\b(?:fetch|XMLHttpRequest|WebSocket|EventSource|sendBeacon|importScripts)\s*\(|\bnew\s+(?:Image|XMLHttpRequest|WebSocket|EventSource)\b|\bwindow\.open\s*\(|\blocation\.(?:assign|replace)\s*\(",re.I)
CSS_NETWORK=re.compile(rb"""(?i)(?:@import\s+(?:url\(\s*)?['"]?|url\(\s*['"]?)(?:https?:)?//""")
def git_blob(raw):return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
def read_regular(p):
    if p.is_symlink() or not p.is_file():raise ValueError("Missing or nonregular expected file")
    return p.read_bytes()
def files(root):
    if root.is_symlink() or not root.is_dir():raise ValueError("Unexpected artifact directory")
    result=set()
    for p in root.rglob("*"):
        if p.is_symlink() or not (p.is_file() or p.is_dir()):raise ValueError("Linked or unsupported artifact member")
        if p.is_file():result.add(p.relative_to(root).as_posix())
    return result
def verify_layout(dest,root_blobs=ROOT_BLOBS,preview_sha=PREVIEW_SHA256):
    expected=set(root_blobs)|{"phase2/"+n for n in preview_sha}
    if files(dest)!=expected:raise ValueError("Missing or extra release asset")
    for n,digest in root_blobs.items():
        if git_blob(read_regular(dest/n))!=digest:raise ValueError("Root asset changed: "+n)
    for n,digest in preview_sha.items():
        if hashlib.sha256(read_regular(dest/"phase2"/n)).hexdigest()!=digest:raise ValueError("TEST asset changed: "+n)
    return sorted(expected)
def assemble(root,uploaded,dest,root_blobs=ROOT_BLOBS,preview_sha=PREVIEW_SHA256,reviewed_root=None):
    if dest.exists() or dest.is_symlink():raise ValueError("Destination must be new")
    if files(uploaded)!={"phase2/"+n for n in preview_sha}:raise ValueError("Unexpected downloaded artifact members")
    # Validate all bytes before writing. The historical root build generated an empty .nojekyll.
    contents={}
    for n,digest in root_blobs.items():
        source=reviewed_root if n in REVIEWED_ROOT_FILES and reviewed_root is not None else root
        raw=b"" if n==".nojekyll" else read_regular(source/n)
        if git_blob(raw)!=digest:raise ValueError("Pinned root asset mismatch: "+n)
        contents[n]=raw
    for n,digest in preview_sha.items():
        raw=read_regular(uploaded/"phase2"/n)
        if hashlib.sha256(raw).hexdigest()!=digest:raise ValueError("Pinned TEST artifact mismatch: "+n)
        contents["phase2/"+n]=raw
    dest.mkdir(parents=True)
    (dest/"phase2").mkdir()
    for n,raw in contents.items():(dest/n).write_bytes(raw)
    names=verify_layout(dest,root_blobs,preview_sha)
    print("Reviewed root files + pinned TEST bundle: "+str(len(names))+" files")
    summary=os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary,"a",encoding="utf-8") as f:
            f.write("## Exact candidate Pages file list\n\n")
            for n in names:f.write("- "+n+"\n")
    for n in names:print("FILE "+n)
    return names

def external(v):return bool(re.match(r"(?i)^\s*(?:https?:|//|javascript:|data:|file:|blob:)",v or ""))
class Resources(HTMLParser):
    def __init__(self):super().__init__(convert_charrefs=True);self.count=0
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        # Ordinary <a href> links are preserved user-initiated navigation, not automatic requests.
        # Pings, resource URLs, executable URLs and external form targets are not permitted.
        if "ping" in a or "srcdoc" in a or (tag=="meta" and (a.get("http-equiv") or "").lower()=="refresh"):self.count+=1
        for k,v in attrs:
            if k in ("src","poster","data","action","formaction","xlink:href") or (k=="href" and tag!="a"):
                self.count+=int(external(v))
            if k=="srcset" and re.search(r"(?i)(?:https?:|//)",v or ""):self.count+=1
            if tag=="a" and k=="href" and re.match(r"(?i)^\s*(?:javascript:|data:)",v or ""):self.count+=1
def scan_bytes(n,raw):
    raw.decode("utf-8",errors="strict")
    counts={k:len(p.findall(raw)) for k,p in PATTERNS.items()}
    # Exact allowlist only; scope and source URL must be explicit. Currently empty.
    counts["phone"]=sum((n,m.group(0)) not in OFFICIAL_STATE_PHONES for m in PATTERNS["phone"].finditer(raw))
    counts["structured_name"]=sum(not re.fullmatch(rb"TEST Owner [0-9]{4}",v.strip()) for v in NAME.findall(raw))
    counts["legacy_case_name"]=sum(not re.fullmatch(rb"TEST Owner [0-9]{4}",v.strip()) for v in CASE_NAME.findall(raw))
    counts["network_interface"]=len(NETWORK.findall(raw))
    counts["external_css_resource"]=len(CSS_NETWORK.findall(raw))
    if n.endswith(".html"):
        p=Resources();p.feed(raw.decode());p.close();counts["external_html_resource"]=p.count
    return {k:v for k,v in counts.items() if v}
def verify_test_data(site):
    raw=read_regular(site/"phase2/data.js").decode()
    prefix="window.SPRINT5_TEST="
    if not raw.startswith(prefix) or not raw.endswith(";\n"):raise ValueError("Invalid TEST asset envelope")
    d=json.loads(raw[len(prefix):-2])
    if set(d)!={"mode","production_activation","rows","historical_bands","floor_presets_cents","assumptions","reviewed_sample","real_import_allowed"} or d["real_import_allowed"] is not False or d["mode"]!="TEST" or d["production_activation"] is not False or len(d["rows"])!=1800:raise ValueError("TEST groups invalid")
    seen=set()
    from urllib.parse import urlsplit
    for i,r in enumerate(d["rows"],1):
        g=r["group_id"]
        if r["display_name"]!=f"TEST Owner {i:04d}" or not re.fullmatch(r"TEST-G-[0-9]{6}",g) or g in seen:raise ValueError("Invalid TEST owner")
        seen.add(g)
        for p in r["properties"]:
            if not re.fullmatch(r"TEST-P-[0-9]{6}",p["property_id"]):raise ValueError("Invalid TEST property")
        for e in r["contact"]["evidence"]:
            if not (urlsplit(e["url"]).hostname or "").endswith(".test"):raise ValueError("Non-TEST evidence")
    sample=d["reviewed_sample"]
    if sample["label"]!="TEST" or sample["source"]!="TEST synthetic reviewed business matches" or sample["owner_contact_records_exported"]!=0 or len(sample["claims"])!=5:
        raise ValueError("Invalid matcher TEST sample")
    for claim in sample["claims"]:
        if not re.fullmatch(r"TEST Owner [0-9]{4}",claim["name"]) or claim["city"]!="TEST City":
            raise ValueError("Invalid matcher TEST identity")
        for key in ("entity_source","size_source"):
            if claim[key] is not None and urlsplit(claim[key]).hostname!="example.com":
                raise ValueError("Non-TEST sample evidence")
    h=read_regular(site/"phase2/index.html").decode()
    if BANNER not in h or MODEL not in h or "connect-src 'none'" not in h:raise ValueError("Missing TEST banner or CSP")
def scan(dest):
    names=verify_layout(dest)
    verify_test_data(dest)
    findings=0
    for n in names:
        for kind,count in scan_bytes(n,read_regular(dest/n)).items():
            print(f"BLOCKING candidate: {n} | {kind} | {count}")
            findings+=count
    print(f"Pages candidate findings: {findings} (no raw matches logged)")
    if findings:raise SystemExit("Pages release blocked: unresolved candidate patterns")
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("operation",choices=["assemble","scan"])
    p.add_argument("--root",type=Path)
    p.add_argument("--uploaded",type=Path)
    p.add_argument("--reviewed-root",type=Path)
    p.add_argument("--dest",type=Path,required=True)
    a=p.parse_args()
    if a.operation=="assemble":assemble(a.root,a.uploaded,a.dest,reviewed_root=a.reviewed_root)
    else:scan(a.dest)
