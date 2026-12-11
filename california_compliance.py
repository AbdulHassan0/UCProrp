"""Gate 0 checks shared by the California case and correspondence paths."""
import re
from datetime import date, datetime
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

PUBLICATION_SCHEMA = """
CREATE TABLE IF NOT EXISTS california_publication(
 claim_id TEXT PRIMARY KEY REFERENCES assistant_claims(id),
 publication_date TEXT NOT NULL,
 source TEXT NOT NULL,
 checked_at TEXT NOT NULL,
 controller_possession INTEGER NOT NULL CHECK(controller_possession = 1)
);
"""
OFFICIAL_AGREEMENT = "https://www.sco.ca.gov/Files-UPD/form_investigator_agreement.pdf"


def publication_evidence(publication_date, source, controller_possession):
    today = datetime.now(ZoneInfo("America/Los_Angeles")).date()
    if not isinstance(publication_date, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", publication_date):
        raise ValueError("Enter the documented publication date")
    published = date.fromisoformat(publication_date)
    if published >= today:
        raise ValueError("Publication must be documented before today's California date")
    if not isinstance(source, str) or not re.fullmatch(r"https://(?:[a-z0-9-]+\.)*sco\.ca\.gov/[A-Za-z0-9./_-]{1,240}", source):
        raise ValueError("Enter an official SCO evidence URL without query parameters or personal details")
    if urlsplit(source).path.lower() in {
        "/upd_download_property_records.html", "/en/property/searchindex", "/en/property/search",
    }:
        raise ValueError("An archive or general search page does not verify publication")
    if controller_possession is not True:
        raise ValueError("Verify that the Controller holds the property after transfer")
    return publication_date, source


def require_publication(connection, claim_id, *, business=False):
    row = connection.execute(
        """SELECT p.publication_date, p.source, p.controller_possession, c.role
           FROM california_publication p JOIN assistant_claims c ON c.id = p.claim_id
           WHERE c.id = ? AND c.disposition = 'active'""",
        (claim_id,),
    ).fetchone()
    if row is None or (business and row["role"] != "business"):
        raise ValueError("An active case with verified notice publication is required")
    publication_evidence(row["publication_date"], row["source"], row["controller_possession"] == 1)
