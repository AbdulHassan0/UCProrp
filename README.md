# Procovery

**Pro Recovery.** Owner-first recovery guidance, verified evidence, and transparent claim preparation. Previously named RecoveryDesk; repository and technical identifiers remain unchanged.

Texas unclaimed property recovery pilot. Listing acquisition is paused.

## Public demo

https://abdulhassan0.github.io/UCProrp/

Synthetic listings, contact fixtures, approvals and claimant handoff simulation. No real data or live sending. GitHub Pages serves only the public synthetic dashboard, owner demo and shared styling.

## Private persistent operator

Python 3.12+, standard library only.

    python -m unittest discover -v
    python private_server.py

Open http://127.0.0.1:8765/ and authenticate as operator with the password printed locally. You can set RECOVERYDESK_PASSWORD (at least 16 characters) before launching. State persists in private_data/pilot.sqlite3 by default. Use --db to choose another private path. Only bind to loopback; this is not a production hosting configuration. SQLite is not encrypted by this app; use an encrypted local disk. Never place private files in GitHub.

Features: batch fixture contact research, identity and source evidence, persistent draft review, duplicate blocking, non-deliverable .eml review copies, simulated delivery, seven-day follow-up dates, reply tracking, suppression, customer handoff checklist and append-only activity history. Only synthetic leads are accepted by this store.

## Separate authorized business website research

directory_batch.py matches companies to approved directory evidence and, only with explicit permission, runs bounded contact-page research.

Company CSV header: company,city

Directory CSV header: company,city,url,evidence,approved,permitted_access

Approval and access fields must be yes/no. Match must be verified independently; do not invent directory entries or assume public access implies permission. Offline planning is default:

    python directory_batch.py --companies private_data/companies.csv --directory private_data/directory.csv --output private_reports/plan.json

Add --execute only for a reviewed batch with documented permission, and choose a new report filename. Maximum 25 companies per batch, deduplicated by domain. No guessing contacts, no personal mailboxes, no search-engine scraping, no redirects, no bypass of robots or denied access. Reports stay private and do not import automatically into the synthetic store.

## Production blockers

- Real listing access and commercial-use/licensing review are paused.
- Independent validation of live research using authorized test sites is pending.
- A private authenticated HTTPS production backend and secure data policy are not deployed.
- No sender account, compliance-approved outreach, live delivery, inbound email integration, or claim filing is enabled.
- No customer claim is submitted by Procovery; the claimant uses the official state website directly.
- No fees, charges, real customer acquisition or revenue have been realized.

## v0.5: website candidates and private contact evidence

To discover possible official sites from the Wikidata read-only API, set WIKIDATA_CONTACT to an operator email or HTTPS contact page, then run:

    python website_candidates.py --company "Company legal name" --city Houston --output private_reports/candidates.json

The API is queried serially at six-second intervals. Candidates include source entity links and headquarters match indicators. All candidates remain unapproved; manually verify identity, access permission and terms before adding a website to the approved directory CSV. This source has incomplete coverage, especially for smaller businesses.

On the local operator dashboard, open Research evidence (/research) and import a completed network report produced by directory_batch.py. Imported records are untrusted until explicitly reviewed. Sources, role mailboxes, same-domain identity, timestamp, duplicates and suppression are checked. No contact can create a claim or send outreach from this screen. Research reports over 60 KB must be split into smaller batches.

## Email transport sandbox

mail_sandbox.py can capture an approved synthetic email at 127.0.0.1:1025 (or another explicitly selected local nonprivileged port). Use only a local SMTP capture server with forwarding disabled. Real provider delivery is not supported.

    from pilot_store import PilotStore
    from mail_sandbox import capture, test_reply
    s = PilotStore("private_data/pilot.sqlite3")
    # After approving a synthetic draft, with a local SMTP capture server running:
    capture(s, "DEMO-001", confirmed=True)
    # After marking simulated send in the dashboard:
    from pathlib import Path
    Path("private_data/test-reply.eml").write_bytes(test_reply("DEMO-001", "interested"))

Import the resulting test reply in the operator dashboard, after marking simulated send and explicitly reviewing the message. Message-ID replay is deduplicated; ambiguous replies require manual review; opt-outs suppress the synthetic company/domain. No remote SMTP or real email addresses are allowed.

Real hosted backend, live source validation, legal clearance, email provider credentials and consent-controlled outreach remain pending. Public Pages remains a synthetic UI, not the operator backend.

## v0.6: owner inquiries

The private operator now includes /owners, an authenticated local workspace for recording owner-requested assistance. Individuals, businesses and estates can select email or phone. Only explicit, versioned consent and an owner-provided contact may be recorded; this is not a public registration form. No scraped contacts, no bulk personal-data import, no outbound delivery, no ownership certification. Estate handoff remains blocked pending separate authority/legal review.

The intake records request/role review, free state option disclosure, claimant-controlled handoff, closure and withdrawal. Withdrawal removes contact/name from active records and retains a keyed suppression digest to block re-entry. Database, backups and SQLite remnants require protected local storage and a retention policy; removal from records is not forensic deletion. Do not use real inquiries until privacy and legal review is complete. The public owner-demo.html page uses fixed fictional samples and no storage or data collection.

Real listing acquisition, Render and email account integration remain paused.

## v0.8: unified local work desk

Run `python private_server.py` and open http://127.0.0.1:8765/desk using the local operator login. The desk gathers stage-specific business fixture tasks, opt-in synthetic owner inquiry tasks, pending evidence reviews and due follow-ups. It excludes suppressed and ineligible business leads, blocks duplicate drafts, and excludes real owner inquiries from the aggregate queue. No contact addresses are included in queue responses. Defer active tasks for 1–30 days or resume them immediately; estate authority holds cannot be deferred. Deferrals are stage-specific and persist in SQLite.

The owner case tracker accepts explicitly confirmed simulated claimant reports only after a non-estate synthetic inquiry has reached claimant-controlled handoff. Filing, pending status, resolution and closure are distinct milestones. Withdrawal removes the inquiry from active work and prevents later case updates. Milestones are not proof of claim, payment or recovery. No real filing occurs.

The public demo is still synthetic. Public display-size preferences may be retained in browser storage; lead records are not. The private application remains local-only, with no real email delivery or production claim handling. Review legal, privacy, secure deployment, retention and permission requirements before using actual records.

## California pilot: official bulk source

The official download page is https://www.sco.ca.gov/upd_download_property_records.html (files are updated Thursdays). Start with the $500+ archive. Inspiration: https://github.com/brshallo/escheat-finder (public methodological overview, not reusable matching code; the referenced project is noncommercial).

Run an explicitly initiated local download and aggregate analysis:

    python california_source.py --download --output private_reports/ca-summary.json

Or process a locally downloaded official file:

    python california_source.py private_data/california.zip --output private_reports/ca-summary.json

The command uses temporary local storage for ZIP bytes and keyed property ID deduplication, accepts unambiguous property ID and cash balance columns or explicit mappings, excludes conflicting balances, and suppresses small groups. It returns counts and cash totals by value band, not owner records or contact information. Source schema and live archive access still require independent live verification. The CLI has a fixed official endpoint, no redirect bypass, no retries, and size/deadline bounds. No scheduled download, real outreach, claim filing, fee collection, or production owner matching is enabled.

California agreements and licensing must be assessed separately from Texas. See https://sco.ca.gov/upd_faq_investigator_about_q01.html and CCP 1582. Official investigator agreements, post-transfer eligibility, signed disclosure and no upfront payment are required considerations; no fee above 10% of the recovered property under the ordinary state-property rule. The current Texas simulation is not a California agreement or filing engine.

## California claimant preparation and case register

The public `california-claim.html` page contains a role-specific preparation checklist and local-only text export. It uses current State Controller guidance at https://sco.ca.gov/upd_claim_property_filing_instruction.html and https://www.sco.ca.gov/upd_investigator_about.html. No customer details, agreements, documents or claim submissions are collected.

The authenticated private register is available at http://127.0.0.1:8765/california/cases after launching `python private_server.py`. It starts empty (no synthetic California cases seeded), requires an actual claimant request and free-option disclosure, and stores only generated case references, role, current listing status and explicitly reported milestones. Unknown, pending/paid and pretransfer status block handoff; estate cases require separate authority review. Claimant-reported filing/resolution is not verified state activity or revenue. No real filing, outbound messages, fee contracts or payments are enabled. The register is not a production identity or document system.

The public Pages workflow deploys the planner but never the private case register or its database. Browser tests use isolated temporary databases; those tests do not seed the operating instance.

## Requested business correspondence (private pilot)

Start the local operator with `python private_server.py` and open http://127.0.0.1:8765/correspondence. The workspace starts empty and only uses accepted business role-mailbox evidence imported through the authorized research workflow. Four manually verified checks total up to 9/10; the last email-validity point is intentionally withheld. Confidence is neither probability nor permission. Actual organization request, confirmation of its role mailbox, disclosure of the free state option, and a matching active business claim with verified publication are separately required. Current unsuppressed evidence and request review are checked again when preparing or retrieving a reply. One thread per domain is allowed during this pilot. No private individual contact matching, automatic delivery, commercial solicitation, fee agreement or claim filing is enabled.

The private draft can be copied into Gmail for manually reviewed requested correspondence. The app does not connect to Gmail, send messages, read an inbox or verify delivery. Recorded sent and reply milestones are operator-reported; dashboard counts represent current thread stages rather than cumulative conversion metrics. Withdrawal suppresses the domain in the existing research registry. A prepared reply is not an actual sent email. Do not record a fictional request in the operating database.

No private correspondence pages, databases or contact records are deployed to Pages. Commercial launch remains subject to the launch runbook and actual user-approved hosting and communication requirements.


## Private Claim Assistant queue

Run `python private_server.py` and open http://127.0.0.1:8765/claim-queue. Add one claimant-requested assessment at a time using the current official listing and the authorized representative's confirmed request. The server accepts only v2 score-10 cases with confirmed authority, current availability and free-option disclosure. Verify business size independently; select unknown if not established.

The queue reviews all enrolled eligible cases, prioritizing verified small businesses, then individuals, unknown-size businesses and large companies; value breaks ties within a category. Skip persists permanently by default, and completed or withdrawn cases are not recycled. Active case and workflow progress survive restarts. A keyed property-ID digest prevents duplicate enrollment, including leading-zero variants. Raw property IDs and owner identities are not retained. Drafts unlock after current-status and requested-channel checks and documented SCO notice publication. See [Gate 0 compliance review](COMPLIANCE.md). No automatic sending or filing is performed.

The 1,173,694 archive score-10 records are an aggregate market count, not an authorized customer queue. The public Claim Assistant remains a single agency example; the private queue starts empty and is populated by actual authorized cases. Queue milestones are separate from the California case register and are not state-verified outcomes. No real customer records are seeded by tests or deployment.


## Reviewed business archive browser

The public Claim Assistant defaults to the preferred small-business list. Legacy corporate and agency examples are a separate optional view and are not preferred prospects. The browser accepts a private reviewed match JSON (up to 50,000 claims and 50 MB) without uploading it. Only a file digest and cursor are stored in localStorage; claim records remain in browser memory. Reload and reselect the same file to restore the cursor. The arrow controls do not wrap.

Prepare a private JSON array of independently reviewed **legal organizations** (not individuals or sole-proprietor personal records). Each row has exactly these keys: name, city, state, size (small/unknown/large/agency), entity_source (clean HTTPS URL), size_source (clean HTTPS URL, or null for unknown), reviewed_on (YYYY-MM-DD, within 90 days), entity_reviewed (true only after actual review). The exact listed entity name, city and state must match. California's certified-firm directory is an optional source for reviewing small-business status; it is not evidence of contact permission. Review source use restrictions before using any roster.

Run locally:

    python business_archive_match.py 04_From_500_To_Beyond.zip private_data/reviewed-organizations.json --output private_data/reviewed-matches.json --confirm-private

The matcher scans every partition twice, uses v2 score-10 requirements, excludes conflicting property IDs including unmatched duplicate occurrences, prioritizes small businesses, then unknown-size and large businesses, and distributes one property per reviewed entity before returning to that entity's additional properties. The default preferred view displays small businesses only. Results are archive matches, not independently confirmed current eligibility or permission. No real small-business roster is bundled or published. No names, contact data or financial claim records are uploaded by the browser. The existing authenticated authorized claim queue remains separate.
