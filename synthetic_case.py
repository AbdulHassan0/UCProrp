"""Repeatable offline TEST scenario; all external effects use a caller-owned test sink."""
from claim_queue import ClaimQueue
from pilot_engine import extract_contacts, match_website
from pilot_store import PilotStore

OWNER = "TEST Example Business"
PROPERTY = "9900000001"  # Synthetic TEST property accepted by the numeric SCO adapter.


def run_test_case(database, record):
    queue = ClaimQueue(PilotStore(database))
    listing = dict(property_ref=PROPERTY, role="business", size="small", size_verified=True,
                   balance_cents=500000, owners=1, pending=0, paid=0, shares=False,
                   property_type="CK01", requested=True, available=True, authority=True, free_option=True)
    case = queue.add(listing)["id"]  # Enforces the same v2 score as the private case queue.
    if queue.next()["id"] != case:
        raise ValueError("Use an isolated TEST database")
    queue.record_publication(case, True, "2025-01-01", "https://www.sco.ca.gov/TEST-notice.html", True)
    website = "https://test-business.example"
    match = match_website(OWNER, "TEST City", [dict(company=OWNER, city="TEST City", url=website,
                                                    approved=True, evidence="TEST verified directory")])
    contact = extract_contacts(match["url"], website + "/contact", "finance@test-business.example", True)[0]
    for step in range(3):
        queue.action(case, "confirm_step", True, step)
    draft = queue.action(case, "draft", True)
    queue.action(case, "confirm_step", True, 3)
    record("outreach", {"label":"TEST", "to":contact["email"], "body":draft["body"], "approved":True})
    agreement = queue.action(case, "agreement", True)
    record("agreement", {"label":"TEST", "form":agreement["form_url"], "fee_basis_points":500})
    packet = {"label":"TEST", "property":PROPERTY, "owner":OWNER, "agreement":"TEST signed",
              "documents":["TEST ownership evidence"], "submission":"TEST simulation"}
    record("claim_submission", packet)
    for step in range(4,7):
        queue.action(case, "confirm_step", True, step)
    payment = {"label":"TEST", "status":"paid", "received_cents":listing["balance_cents"]}
    record("invoice", {"label":"TEST", "payment":payment, "fee_cents":payment["received_cents"]*500//10000})
    return queue.snapshot()["counts"]
