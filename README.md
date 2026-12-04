# RecoveryDesk

Texas unclaimed property recovery pilot. Listing acquisition is paused.

## Public demo

https://abdulhassan0.github.io/UCProrp/

Synthetic listings, contact fixtures, approvals and claimant handoff simulation. No real data or live sending. GitHub Pages serves only index.html.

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
- No customer claim is submitted by RecoveryDesk; the claimant uses the official state website directly.
- No fees, charges, real customer acquisition or revenue have been realized.
