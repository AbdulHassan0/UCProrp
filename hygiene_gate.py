"""Fail closed before any real archive or real-claim intake; no environment bypass."""
import json
from pathlib import Path
GATE=Path(__file__).resolve().with_name("hygiene-gate.json")
def require_real_data():
    try:
        d=json.loads(GATE.read_text(encoding="utf-8"))
        if set(d)!={"schema_version","historical_status","a02_recorded","a03_recorded","review_evidence","production_activation"} or type(d["schema_version"]) is not int or d["schema_version"]!=1 or d["historical_status"]!="OPEN" or d["a02_recorded"] is not True or d["a03_recorded"] is not True or d["production_activation"] is not False or not isinstance(d["review_evidence"],str) or not d["review_evidence"].strip():
            raise ValueError("Not authorized")
    except (OSError,ValueError,TypeError,KeyError):
        raise ValueError("Real-data gate CLOSED: recorded A-02 historical review and A-03 authorization required") from None

def require_operational_data():
    """Aggregate authorization never grants real intake, enrichment, export or delivery."""
    require_real_data()
    raise ValueError("Real operational features disabled: PRODUCTION_ACTIVATION=false; separate owner approval required")
