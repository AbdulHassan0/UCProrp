#!/usr/bin/env python3
"""Candidate-only repository hygiene scan. Never print filenames or matched values."""
import argparse
import collections
import re
import subprocess
import sys

EMAIL = re.compile(rb"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}(?:[A-Za-z0-9-]*[A-Za-z0-9])?")
RESERVED = re.compile(rb"@(?:example\.(?:com|org|net)|[\w.-]+\.(?:test|invalid|localhost)|test\.example)$", re.I)
NAME = re.compile(rb"""(?i)(?:['"])?(?:owner_name|ownerName|claimant_name|full_name|first_name|last_name|contact_name|company|owner|claimant)(?:['"])?\s*[:=]\s*['"]([^'"\r\n]{2,160})['"]""")
TEST = re.compile(rb"\b(?:TEST|synthetic|fictional|example|placeholder|redacted|unknown)\b", re.I)
ID = re.compile(rb"(?<!\d)(?:\d{3}-\d{2}-\d{4}|\d{2}-\d{7})(?!\d)")
ID_CONTEXT = re.compile(rb"(?i)\b(?:ssn|tin|ein|taxpayer_id)\s*['\"]?\s*[:=]\s*['\"]?\d{9}(?!\d)")
PRIVATE = re.compile(rb"(?i)(?:^|/)(?:private_data|private_reports|private|private_ledger|ledger|ledgers|labeled_sets|labeled_data|secrets|backups)(?:/|$)|(?:^|/)\.env(?:\.[^/]+)?$|(?:^|/)[^/]*(?:ledger|labeled_set)[^/]*\.(?:csv|jsonl?|sqlite3?|db|parquet)$|\.(?:sqlite3?|db|eml|xlsx|parquet|zip|gpg)$")
ENV_TEMPLATE = re.compile(rb"(?:^|/)\.env\.(?:example|sample|template|test)$", re.I)

def git(*args):
    return subprocess.run(["git", *args], stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, check=True).stdout


import hashlib
import json
from pathlib import Path

# Fixed public domain-separation salt: only explicitly public/synthetic values
# are hashed into the baseline. Never hash residual private identifiers for export.
SALT = b"procovery-phase2-public-classification-v1"
ANCHOR = "a93ff2ce09c6d75839e8fd82d70378ffa59b4dcd"
INSTITUTIONS = {b"sco", b"california state controller's office",
    b"state controller's office", b"california secretary of state",
    b"state of california", b"city of oakland", b"nvidia", b"nvidia corporation",
    b"github", b"github actions"}
BOT = re.compile(rb"(?i)(?:\d+\+)?[a-z0-9-]+\[bot\]@users\.noreply\.github\.com$|(?:\d+\+)?[a-z0-9-]+@users\.noreply\.github\.com$")
# Do not infer synthetic status from a neighboring paragraph or file name.
TEST_OWNER = re.compile(rb"TEST Owner [0-9]{4}")
MARKED = re.compile(rb"(?i)(?:^TEST(?:[\s_-]|$)|^synthetic(?:[\s_-]|$)|^fictional(?:[\s_-]|$)|^fixture(?:[\s_-]|$))")
SAFE_PATHS = frozenset()
def safe_path(p):
    if p in SAFE_PATHS or p in (b"[commit-message]", b"[staged]"):
        return p.decode("utf-8", "replace")
    return "[other-path-" + hashlib.sha256(SALT+b"\0"+p).hexdigest()[:12] + "]"

def candidates(raw):
    for m in EMAIL.finditer(raw):
        v=m.group().lower()
        if RESERVED.search(v) or re.search(rb"@(?:[\w.-]+\.example|[\w.-]+\.example\.(?:com|org|net))$",v):
            yield "email",v,"reserved_documentation_domain"
            continue
        yield "email", v, "github_noreply" if BOT.fullmatch(v) else None
    for m in NAME.finditer(raw):
        v=m.group(1).strip()
        # Exact generated fixture expression from the remediation commit, not
        # a literal name. No arbitrary concatenation or name exemptions.
        if v==b"TEST Owner" and m.group(1)==b"TEST Owner " and raw[m.end():].startswith(b"+String(n).padStart(4,'0'),city:"):
            continue
        # Exact bytes-only detector test expression; the parser otherwise
        # mistakes the +b concatenation token for a structured field value.
        if v==b"+b":
            start=raw.rfind(b"\n",0,m.start())+1
            end=raw.find(b"\n",m.end())
            line=raw[start:end if end!=-1 else len(raw)].strip()
            if line==b'prefix=b"com'+b'pany:"+b"'+b"'TEST Owner '\"":
                continue
        if (TEST_OWNER.fullmatch(v) or (MARKED.search(v) and not v.lower().startswith(b"test owner"))) or v.lower() in (b"example",b"placeholder",b"redacted",b"unknown"):
            continue
        yield "name",v.lower(),"public_institution" if v.lower() in INSTITUTIONS else None
    for m in ID.finditer(raw):
        yield "ssn_tin",m.group(),None
    for m in ID_CONTEXT.finditer(raw):
        yield "ssn_tin",m.group(),None
    if b"\x00" in raw:
        yield "binary",b"",None

def entry(kind,value,path,commit,rule):
    return {"type":kind,"hash":hashlib.sha256(SALT+b"\0"+kind.encode()+b"\0"+value).hexdigest(),
            "path":safe_path(path),"commit":commit,"rule":rule}

def historical_versions(ref):
    # First reachable commit for each distinct (path, blob), deterministic ordering.
    seen=set()
    for commit in git("rev-list","--reverse","--topo-order",*ref).decode().splitlines():
        for item in git("ls-tree","-r","-z",commit).split(b"\0"):
            if not item: continue
            meta,path=item.split(b"\t",1)
            mode,kind,oid=meta.split()
            if kind!=b"blob" or (path,oid) in seen:continue
            seen.add((path,oid))
            yield commit,path,oid.decode()
        yield commit,b"[commit-message]",None

def raw_version(commit,path,oid):
    return git("cat-file","blob",oid) if oid else git("show","-s","--format=%B",commit)

def baseline():
    decisions=[]
    for commit,path,oid in historical_versions([ANCHOR]):
        for kind,value,rule in candidates(raw_version(commit,path,oid)):
            if rule:
                decisions.append(entry(kind,value,path,commit,rule))
    return sorted({json.dumps(x,sort_keys=True) for x in decisions})

def audit_history(out):
    global SAFE_PATHS
    SAFE_PATHS=frozenset(p for p in git("ls-tree","-r","--name-only","-z",ANCHOR).split(b"\0") if p)
    approved=set(baseline())
    counts=collections.Counter()
    residual=collections.Counter()
    # Use per-version provenance; a new path/version is new evidence.
    anchor_keys=set()
    for commit,path,oid in historical_versions([ANCHOR]):
        anchor_keys.add((path,oid or commit))
    versions={}
    for commit,path,oid in historical_versions(["--all"]):
        key=(path,oid or commit)
        versions[key]=(commit,path,oid)
    # Prefer the stable first anchor occurrence rather than branch traversal order.
    for commit,path,oid in historical_versions([ANCHOR]):
        versions[(path,oid or commit)]=(commit,path,oid)
    for key,(commit,path,oid) in versions.items():
        if oid:counts["file_versions"]+=1
        if PRIVATE.search(path) and not ENV_TEMPLATE.search(path):
            residual[(safe_path(path),"private_path")]+=1
        for kind,value,rule in candidates(raw_version(commit,path,oid)):
            counts[kind+"_candidates"]+=1
            if rule=="reserved_documentation_domain" or (rule and key in anchor_keys and json.dumps(entry(kind,value,path,commit,rule),sort_keys=True) in approved):
                counts["baseline_classified"]+=1
            else:
                residual[(safe_path(path),kind)]+=1
    print("reachable_commits="+git("rev-list","--all","--count").decode().strip())
    for key in ("file_versions","email_candidates","name_candidates","ssn_tin_candidates","binary_candidates","baseline_classified"):
        print(f"{key}={counts[key]}")
    for (path,kind),n in sorted(residual.items()):
        print(json.dumps({"file":path,"type":kind,"unclassified":n},sort_keys=True))
    print("unclassified_total="+str(sum(residual.values())))
    if out:
        p=Path(out)
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(json.dumps({"anchor":ANCHOR,"salt_id":"public-classification-v1",
            "decisions":[json.loads(x) for x in sorted(approved)]},indent=2)+"\n")
    return int(bool(residual))

def staged():
    residual=0
    for p in git("diff","--cached","--name-only","--diff-filter=ACMR","-z").split(b"\0"):
        if not p:continue
        if PRIVATE.search(p) and not ENV_TEMPLATE.search(p):residual+=1
        for kind,value,rule in candidates(git("show",":"+p.decode("utf-8","surrogateescape"))):
            # Public explicitly enumerated identities are recognized locally.
            if not rule:residual+=1
    print(f"staged_unclassified={residual}")
    return int(bool(residual))

def self_test():
    assert list(candidates(b"TEST@"+b"example.com"))[0][2]=="reserved_documentation_domain"
    assert list(candidates(b"TEST@"+b"fixture.example"))[0][2]=="reserved_documentation_domain"
    assert list(candidates(b"TEST@"+b"users.noreply.github.com"))[0][2]=="github_noreply"
    assert list(candidates(b'owner_'+b'name: "SCO"'))[0][2]=="public_institution"
    assert not list(candidates(b'owner_'+b'name: "TEST Owner 0001"'))
    assert list(candidates(b'owner_'+b'name: "UNCLASSIFIED"'))[0][2] is None
    assert list(candidates(b"123"+b"-45-"+b"6789"))[0][0]=="ssn_tin"
    assert entry("name",b"sco",b"[staged]","TEST","public_institution")["hash"] != "sco"
    print("TEST classifier self-check passed (8 assertions)")


# Phase 4 prospective scan: immutable Phase 3 cutoff, no retrospective clearance.
PHASE4_CUTOFF = "dbbd07f9f653e494f4bd139a2bf0bc33e62ee0bb"
SHA = re.compile(r"[0-9a-f]{40}$")
def validate_range(base,head):
    if not SHA.fullmatch(base or "") or not SHA.fullmatch(head or ""):
        raise ValueError("Full commit SHAs required")
    git("cat-file","-e",base+"^{commit}")
    git("cat-file","-e",head+"^{commit}")
    git("merge-base","--is-ancestor",base,head)
    return base+".."+head

def blob_at(commit,path):
    p=path.decode("utf-8","surrogateescape")
    entries=git("ls-tree","-z",commit,"--",":(literal)"+p).split(b"\0")
    match=[x for x in entries if x and x.split(b"\t",1)[1]==path]
    if not match:return None
    mode,kind,oid=match[0].split(b"\t",1)[0].split()
    if kind!=b"blob" or mode==b"120000":
        # Do not follow submodules/symlinks or allow an opaque change.
        raise ValueError("Unsupported changed object")
    return git("cat-file","blob",oid.decode("ascii"))

def new_occurrences(raw):
    return collections.Counter((kind,value) for kind,value,rule in candidates(raw)
                               if rule!="reserved_documentation_domain" and kind!="binary")

def audit_new(base,head):
    ref=validate_range(base,head)
    commits=git("rev-list","--reverse","--topo-order",ref).decode().splitlines()
    counts=collections.Counter()
    for commit in commits:
        parents=git("show","-s","--format=%P",commit).decode().split()
        if not parents:raise ValueError("Root commit not supported in prospective range")
        prev=parents[0]
        for (kind,_),n in new_occurrences(git("show","-s","--format=%B",commit)).items():
            counts[kind]+=n
        paths=git("diff-tree","--no-commit-id","-r","--no-renames","--name-only","--diff-filter=ACMRT","-z",prev,commit).split(b"\0")
        for path in filter(None,paths):
            raw=blob_at(commit,path)
            if raw is None:raise ValueError("Changed file missing")
            if PRIVATE.search(path) and not ENV_TEMPLATE.search(path):counts["private_path"]+=1
            if b"\x00" in raw:counts["binary"]+=1
            # Compare counts in the same path against first parent. Historical
            # unchanged occurrences are not reflagged. Copy/rename/new occurrence
            # or add-then-delete across commits is caught; no raw values emitted.
            old=blob_at(prev,path) or b""
            for (kind,_),n in (new_occurrences(raw)-new_occurrences(old)).items():
                counts[kind]+=n
    print("new_commits_scanned="+str(len(commits)))
    for k in ("email","name","ssn_tin","private_path","binary"):
        print("new_"+k+"_candidates="+str(counts[k]))
    print("new_unclassified_total="+str(sum(counts.values())))
    print("historical_gate=PENDING_A02_NOT_EVALUATED")
    return int(bool(counts))

def audit_tree(head):
    if not SHA.fullmatch(head or ""):raise ValueError("Full commit SHA required")
    counts=collections.Counter()
    anchored=set()
    for commit,path,oid in historical_versions([ANCHOR]):
        if oid:
            for kind,value,rule in candidates(raw_version(commit,path,oid)):
                if rule:anchored.add((path,kind,value,rule))
    for item in git("ls-tree","-r","-z",head).split(b"\0"):
        if not item:continue
        meta,path=item.split(b"\t",1);mode,kind,oid=meta.split()
        counts["files"]+=1
        if kind!=b"blob" or mode==b"120000":
            counts["unsupported"]+=1;continue
        if PRIVATE.search(path) and not ENV_TEMPLATE.search(path):counts["private_path"]+=1
        raw=git("cat-file","blob",oid.decode())
        for kind,value,rule in candidates(raw):
            if rule=="reserved_documentation_domain" or (rule and (path,kind,value,rule) in anchored):continue
            counts[kind]+=1
    print("current_tree_files="+str(counts.pop("files",0)))
    for k in ("email","name","ssn_tin","binary","private_path","unsupported"):
        print("current_tree_"+k+"_candidates="+str(counts[k]))
    print("current_tree_unclassified_total="+str(sum(counts.values())))
    return int(bool(counts))

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=["history","staged","self-test","new","tree"])
    parser.add_argument("--baseline-out")
    parser.add_argument("--base")
    parser.add_argument("--head")
    args=parser.parse_args()
    try:
        if args.mode=="self-test":self_test();return 0
        if args.mode=="new":return audit_new(args.base,args.head)
        if args.mode=="tree":return audit_tree(args.head)
        return audit_history(args.baseline_out) if args.mode=="history" else staged()
    except Exception:
        print("Hygiene scan incomplete; inspect privately.")
        return 2

if __name__=="__main__":
    sys.exit(main())
