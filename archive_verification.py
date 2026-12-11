"""Privacy-preserving diagnostic formatting for explicit archive verification.
Do not emit raw exception text, traceback source lines, paths, locals, or rows.
"""
import json
from pathlib import Path
from urllib.error import HTTPError,URLError
from california_source import download_and_summarize
from california_reports import validate
from hygiene_gate import require_operational_data

ROOT=Path(__file__).resolve().parent
SAFE_FILES={"archive_verification.py","california_source.py","california_reports.py","hygiene_gate.py"}
SAFE_TYPES={"ValueError","TypeError","KeyError","OverflowError","UnicodeDecodeError","UnicodeError","BadZipFile","LargeZipFile","Error","OSError","FileNotFoundError","PermissionError","TimeoutError","HTTPError","URLError","RuntimeError","OperationalError","DatabaseError","IntegrityError","JSONDecodeError","MemoryError","EOFError","ConnectionError","ConnectionResetError","IncompleteRead"}
# Exact fixed source literals only. Never interpolate or partially redact arbitrary messages.
SAFE_MESSAGES=frozenset([
    "No qualifying aggregate groups verified",
    "Specified column not present",
    "Missing or ambiguous required column; supply explicit mapping",
    "ZIP must contain 1–32 CSV partitions",
    "Archive exceeds configured size limit",
    "Empty CSV partition",
    "CSV partition headers differ",
    "CSV exceeds configured size limit",
    "Use official CSV or ZIP",
    "Minimum group must be at least ten",
    "Duplicate column headers",
    "Official archive unavailable",
    "Download exceeds configured limit",
    "Download deadline exceeded",
    "Incomplete archive",
    "Invalid aggregate number",
    "Expected aggregate report",
    "Unexpected report field; raw records are not accepted",
    "Only California aggregate-only reports accepted",
    "Unknown archive URL",
    "Invalid report timestamp",
    "Invalid report time",
    "Invalid value bands",
    "Unexpected value band",
    "Suppressed bands cannot disclose values",
    "Band value inconsistent with its bounds",
    "Incomplete totals",
    "Inconsistent or disclosive totals",
    "Real-data gate CLOSED: recorded A-02 historical review and A-03 authorization required",
    "Real operational features disabled: PRODUCTION_ACTIVATION=false; separate owner approval required"
])
def safe_failure(exc):
    kind=type(exc).__name__
    if kind not in SAFE_TYPES:kind="OtherException"
    location={"function":"unknown","file":"unknown","line":0}
    tb=exc.__traceback__
    while tb is not None:
        co=tb.tb_frame.f_code
        f=Path(co.co_filename)
        if f.name in SAFE_FILES and f.resolve()==ROOT/f.name:
            function=co.co_name
            if function.isidentifier() or function in ("<module>","<genexpr>"):
                location={"function":function,"file":f.name,"line":tb.tb_lineno}
        tb=tb.tb_next
    message="Unrecognized exception message suppressed"
    if isinstance(exc,HTTPError):message="Official archive HTTP request failed"
    elif isinstance(exc,URLError):message="Official archive connection failed"
    elif type(exc) is ValueError and len(exc.args)==1 and type(exc.args[0]) is str and exc.args[0] in SAFE_MESSAGES:
        message=exc.args[0]
    return "Archive verification failed: "+json.dumps({"exception_type":kind,**location,"message":message},ensure_ascii=True,separators=(",",":"))
def verify(download=None):
    require_operational_data()
    report=validate((download or download_and_summarize)())
    if not any(b["count"] and b["cash_cents"] is not None for b in report["bands"]):
        raise ValueError("No qualifying aggregate groups verified")
    return report
def main():
    try:
        report=verify()
        out=Path("private_reports")
        out.mkdir(exist_ok=True)
        with (out/"ca-official-aggregate.json").open("x",encoding="utf-8") as f:json.dump(report,f,indent=2)
    except Exception as exc:
        raise SystemExit(safe_failure(exc)) from None
    print("Official aggregate validated; no owner records exported")
if __name__=="__main__":main()
