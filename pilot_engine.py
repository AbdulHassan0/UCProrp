"""RecoveryDesk contact research and controlled first-customer workflow.
No listing collection, SMTP, government filing, or personal contact enrichment.
Use authorized business directory evidence and public role-email evidence only.
"""
from dataclasses import dataclass, field
from datetime import date, timedelta
from html.parser import HTMLParser
from urllib.parse import urlsplit
import re

ROLES = {"accounting", "finance", "treasury", "ap", "accounts", "contact", "info", "office"}
CLAIM_URL = "https://www.claimittexas.gov/"
def org(value):
    return " ".join(value.casefold().split())

def domain(url):
    p = urlsplit(url)
    if p.scheme != "https" or not p.hostname or p.username or p.password or p.port not in (None, 443):
        raise ValueError("Public HTTPS business URL required")
    if not re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", p.hostname):
        raise ValueError("Invalid business domain")
    return p.hostname.removeprefix("www.")

def match_website(company, city, directory):
    """Directory rows must have independently verified provenance."""
    matches = [r for r in directory if org(r["company"]) == org(company)
               and org(r["city"]) == org(city) and r.get("approved") is True and r.get("evidence")]
    if not matches or len({domain(r["url"]) for r in matches}) != 1:
        return None
    return matches[0]

class PublicText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0
    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "template"}:
            self.hidden += 1
        if tag == "a" and not self.hidden:
            href = dict(attrs).get("href") or ""
            if href.lower().startswith("mailto:"):
                self.parts.append(href[7:].split("?")[0])
    def handle_endtag(self, tag):
        if tag in {"script", "style", "template"}:
            self.hidden = max(0, self.hidden - 1)
    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)

def extract_contacts(verified_url, page_url, html, permitted):
    if permitted is not True or domain(verified_url) != domain(page_url):
        raise ValueError("Verified same-company source and permission required")
    if len(html) > 250_000:
        raise ValueError("Page too large")
    parser = PublicText()
    parser.feed(html)
    found = set()
    for text in parser.parts:
        for match in re.findall(r"(?<![\w.+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?![\w.-])", text):
            email = match.casefold()
            local, host = email.rsplit("@", 1)
            if local in ROLES and host == domain(verified_url):
                found.add(email)
    return [{"email": email, "source": page_url, "type": "published_role"}
            for email in sorted(found, key=lambda e: (e.split("@")[0] not in {"accounting", "finance", "treasury", "ap", "accounts"}, e))]

@dataclass
class Lead:
    id: str
    company: str
    city: str
    value_cents: int
    stage: str = "candidate"
    contact: dict | None = None
    draft: str | None = None
    followup: date | None = None
    suppressed: bool = False
    history: list = field(default_factory=list)

@dataclass
class Pilot:
    leads: dict = field(default_factory=dict)
    suppressed_domains: set = field(default_factory=set)
    suppressed_companies: set = field(default_factory=set)
    # This pilot cannot activate production; all milestones are simulated.
    def add(self, lead):
        if not lead.id.startswith("DEMO-") or not lead.company.startswith("Demo "):
            raise ValueError("Synthetic test leads only")
        if lead.id in self.leads:
            raise ValueError("Duplicate lead")
        self.leads[lead.id] = lead

    def _check(self, lead, expected):
        if lead.suppressed or org(lead.company) in self.suppressed_companies:
            raise ValueError("Suppressed lead")
        if lead.contact and lead.contact["email"].split("@")[1] in self.suppressed_domains:
            raise ValueError("Suppressed domain")
        if lead.value_cents < 500_000 or lead.stage != expected:
            raise ValueError("Ineligible or invalid stage")

    def _advance(self, lead, stage):
        lead.stage = stage
        lead.history.append(stage)

    def research(self, lead, directory, page_url, html):
        self._check(lead, "candidate")
        match = match_website(lead.company, lead.city, directory)
        if not match or not domain(match["url"]).endswith(".example"):
            raise ValueError("Verified synthetic directory match required")
        if domain(match["url"]) in self.suppressed_domains:
            raise ValueError("Suppressed domain")
        contacts = extract_contacts(match["url"], page_url, html, match["approved"])
        if not contacts:
            raise ValueError("No published role email; do not guess")
        lead.contact = contacts[0] | {"identity_evidence": match["evidence"]}
        self._advance(lead, "contact_found")

    def draft(self, lead):
        self._check(lead, "contact_found")
        for other in self.leads.values():
            if other is not lead and other.draft and (org(other.company) == org(lead.company)
                    or other.contact["email"].split("@")[1] == lead.contact["email"].split("@")[1]):
                raise ValueError("Existing company outreach draft")
        lead.draft = (
            "DEMO - DO NOT SEND\nSubject: Possible Texas unclaimed property\n\n"
            f"Hello {lead.company},\nA sample Texas listing suggests property may be associated with your company. "
            f"Verify ownership and recover directly from the state for free at {CLAIM_URL}. "
            "We are a private business, not a government agency. Optional assistance requires a separate agreement. "
            "No recovery is guaranteed.\n[Verified sender and postal address]\n[Working opt-out instructions]"
        )
        self._advance(lead, "draft_review")

    def approve_simulation(self, lead, reviewed):
        self._check(lead, "draft_review")
        if reviewed is not True:
            raise ValueError("Review required")
        self._advance(lead, "approved_demo")

    def simulate_sent(self, lead, today):
        self._check(lead, "approved_demo")
        lead.followup = today + timedelta(days=7)
        self._advance(lead, "sent_demo")

    def simulate_reply(self, lead, interested):
        self._check(lead, "sent_demo")
        lead.followup = None
        self._advance(lead, "interested_demo" if interested else "declined_demo")

    def handoff(self, lead, ownership_reviewed, free_option_disclosed, authorization_reviewed):
        self._check(lead, "interested_demo")
        if not all(v is True for v in (ownership_reviewed, free_option_disclosed, authorization_reviewed)):
            raise ValueError("Handoff checklist incomplete")
        self._advance(lead, "handoff_demo")
        return {"claim_url": CLAIM_URL, "claimant_files": True, "synthetic": True}

    def claim_reported(self, lead, claimant_confirmed):
        self._check(lead, "handoff_demo")
        if claimant_confirmed is not True:
            raise ValueError("Simulated claimant confirmation required")
        self._advance(lead, "claim_demo")

    def suppress(self, lead):
        lead.suppressed = True
        self.suppressed_companies.add(org(lead.company))
        if lead.contact:
            self.suppressed_domains.add(lead.contact["email"].split("@")[1])
        for other in self.leads.values():
            if org(other.company) in self.suppressed_companies or (other.contact and other.contact["email"].split("@")[1] in self.suppressed_domains):
                other.suppressed = True
                other.followup = None
        lead.history.append("suppressed")

    def due(self, today):
        return [lead.id for lead in self.leads.values() if not lead.suppressed and lead.stage == "sent_demo" and lead.followup and lead.followup <= today]
