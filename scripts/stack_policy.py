"""Single stack-head setting; fail closed on malformed configuration."""
import json,os,re
from pathlib import Path
CONFIG=Path(__file__).resolve().parents[1]/"stack-policy.json"
def should_scan(event,head,base,draft,config):
    if set(config)!={"stack_head"} or not isinstance(config["stack_head"],str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,100}",config["stack_head"]):
        raise ValueError("Invalid stack policy")
    if event!="pull_request":return True
    if type(draft) is not bool or not head or not base:raise ValueError("Missing PR event metadata")
    return not draft or base=="main" or head==config["stack_head"]
def main():
    event=os.environ["GITHUB_EVENT_NAME"]
    data=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    pr=data.get("pull_request",{})
    run=should_scan(event,pr.get("head",{}).get("ref"),pr.get("base",{}).get("ref"),pr.get("draft"),json.loads(CONFIG.read_text()))
    with open(os.environ["GITHUB_OUTPUT"],"a") as out:out.write("run_scan="+str(run).lower()+"\n")
    print("Blocking hygiene scan selected" if run else "Older stacked draft PR: branch push remains covered")
if __name__=="__main__":main()
