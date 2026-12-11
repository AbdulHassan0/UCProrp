"""Repeatable offline TEST scenario; all external effects use a caller-owned test sink."""
from pathlib import Path

from private_ledger import PrivateLedger
from sandbox_provider import SandboxProvider
from claim_queue import ClaimQueue
from pilot_engine import extract_contacts, match_website
from pilot_store import PilotStore

OWNER = "TEST Example Business"
PROPERTY = "9900000001"  # Synthetic TEST property accepted by the numeric SCO adapter.


def run_test_case(database, record):
    ledger = PrivateLedger(Path(database).resolve().parent / "TEST-private-ledger")
    identity = ledger.enroll(PROPERTY, OWNER)
    if identity["case_key"] is None:
        raise ValueError("Conflicting TEST owner or property")

    def record_once(step, payload):
        def deliver(idempotency_key):
            if step == "outreach":
                SandboxProvider(ledger).capture(idempotency_key,payload["to"],"TEST "+payload["body"])
            record(step, {**payload, "idempotency_key": idempotency_key})
        ledger.dispatch(identity["case_key"], step, payload, deliver, mode="test")

    queue = ClaimQueue(PilotStore(database))
    listing = dict(property_ref=PROPERTY, role="business", size="small", size_verified=True,
                   balance_cents=500000, owners=1, pending=0, paid=0, shares=False,
                   property_type="CK01", requested=True, available=True, authority=True, free_option=True)
    case = queue._add(listing)["id"]  # Enforces the v2 score in the private case queue.
    current = queue.next()["id"]
    if current != case:
        status = queue._add(listing)
        if current is not None or status.get("disposition") != "completed":
            raise ValueError("Use an isolated TEST database")
    else:
        progress = queue.snapshot()["claim"]["progress"]
        queue.record_publication(case, True, "2025-01-01", "https://www.sco.ca.gov/TEST-notice.html", True)
        if progress <= 3:
            website = "https://test-business.example"
            match = match_website(OWNER, "TEST City", [dict(company=OWNER, city="TEST City", url=website,
                                                            approved=True, evidence="TEST verified directory")])
            contact = extract_contacts(match["url"], website + "/contact", "finance@test-business.example", True)[0]
            for step in range(progress, 3):
                queue.action(case, "confirm_step", True, step)
            draft = queue.action(case, "draft", True)
            record_once("outreach", {"label":"TEST", "to":contact["email"], "body":draft["body"], "approved":True})
            queue.action(case, "confirm_step", True, 3)
            progress = 4
        agreement = queue.action(case, "agreement", True)
        record_once("agreement", {"label":"TEST", "form":agreement["form_url"], "fee_basis_points":500})
        packet = {"label":"TEST", "property":PROPERTY, "owner":OWNER, "agreement":"TEST signed",
                  "documents":["TEST ownership evidence"], "submission":"TEST simulation"}
        record_once("claim_submission", packet)
        for step in range(progress,7):
            queue.action(case, "confirm_step", True, step)
    payment = {"label":"TEST", "status":"paid", "received_cents":listing["balance_cents"]}
    record_once("invoice", {"label":"TEST", "payment":payment, "fee_cents":payment["received_cents"]*500//10000})
    with queue.store.tx() as connection:
        connection.execute("""CREATE TABLE IF NOT EXISTS test_case_fees(
            id TEXT PRIMARY KEY, earned_cents INTEGER NOT NULL, earned_at TEXT NOT NULL)""")
        connection.execute("INSERT OR IGNORE INTO test_case_fees VALUES(?,?,date('now'))",
                           (case, payment["received_cents"]*500//10000))
    return queue.snapshot()["counts"]
