"""Fail closed on non-TEST loader fixtures. No raw records or paths printed."""
import hashlib,json,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def validate_fixture(value,expected):
    if isinstance(value,dict) and (value.get("version")=="procovery-reviewed-business-list-v1" or "claims" in value):
        if value.get("label")!="TEST" or value.get("source")!="TEST synthetic reviewed business matches" or not isinstance(value.get("claims"),list):
            raise ValueError("Non-TEST loader fixture")
        for claim in value["claims"]:
            if not isinstance(claim,dict) or not re.fullmatch(r"TEST(?: Owner [0-9]{4}| (?:Small [AB] LLC|Large Corporation))",str(claim.get("name",""))) or claim.get("city")!="TEST City":
                raise ValueError("Non-TEST loader identity")
        if value not in expected:raise ValueError("Unrecognized loader fixture")
    elif isinstance(value,list) and any(isinstance(x,dict) and ("entity_reviewed" in x or "entity_source" in x) for x in value):
        if not all(isinstance(x,dict) and re.fullmatch(r"TEST Owner [0-9]{4}",str(x.get("name",""))) and x.get("city")=="TEST City" for x in value):
            raise ValueError("Non-TEST roster fixture")
        if value not in expected:raise ValueError("Unrecognized roster fixture")
    elif isinstance(value,dict):
        for v in value.values():
            if isinstance(v,(dict,list)):validate_fixture(v,expected)
    elif isinstance(value,list):
        for v in value:
            if isinstance(v,(dict,list)):validate_fixture(v,expected)
def check(root=ROOT):
    from business_archive_match import test_fixture_run
    root=Path(root)
    legacy=(root/"TEST-claim-matches.json").read_bytes()
    if hashlib.sha1(b"blob "+str(len(legacy)).encode()+b"\0"+legacy).hexdigest()!="760d6749f672676f8a4a46a8d2480102fe45bcbe":
        raise ValueError("Pinned legacy TEST loader fixture changed")
    expected=[test_fixture_run(),json.loads(legacy),json.loads((root/"fixtures/TEST-reviewed-roster.json").read_text())]
    paths=subprocess.check_output(["git","ls-files","-z"],cwd=root).decode().split("\0")
    count=0
    for rel in paths:
        if not rel or Path(rel).suffix.lower() not in (".json",".jsonl"):continue
        path=root/rel
        if path.is_symlink() or not path.is_file():raise ValueError("Invalid tracked fixture file")
        raw=path.read_text()
        values=[json.loads(raw)] if path.suffix.lower()==".json" else [json.loads(l) for l in raw.splitlines() if l.strip()]
        for v in values:validate_fixture(v,expected)
        count+=1
    print("TEST loader fixture guard: checked "+str(count)+" tracked JSON/JSONL files; no non-TEST loader fixtures")
if __name__=="__main__":check()
