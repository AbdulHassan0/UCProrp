"""CI check for disabled production configuration; no secret access."""
import json,os,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def verify(root=ROOT,environment=None):
    env=os.environ if environment is None else environment
    if env.get("PRODUCTION_ACTIVATION","false")!="false":raise ValueError("Runtime production activation must be false")
    gate=json.loads((root/"hygiene-gate.json").read_text())
    if gate.get("production_activation") is not False:raise ValueError("Gate production activation must be false")
    compose=(root/"deployment/compose.yml").read_text()
    if re.findall(r"^\s*PRODUCTION_ACTIVATION:\s*(.+)$",compose,re.M)!=["'false'"]:raise ValueError("Compose production activation must be literal false")
    sample=(root/"deployment/.env.example").read_text().strip()
    if sample!="PRODUCTION_ACTIVATION=false":raise ValueError("Environment sample must be false")
    count=0
    for path in (root/".github/workflows").glob("*.yml"):
        for value in re.findall(r"^\s*PRODUCTION_ACTIVATION:\s*(.+)$",path.read_text(),re.M):
            if value not in ("'false'",'"false"',"false"):raise ValueError("Workflow production activation must be false")
            count+=1
    if not count:raise ValueError("CI activation check missing")
    print("TEST activation guard: runtime, gate, Compose, env example and workflow configuration false")
if __name__=="__main__":verify()
