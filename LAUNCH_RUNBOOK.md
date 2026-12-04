# RecoveryDesk launch runbook — 2026-12-04

## Release scope

The public California claim planner and aggregate analytics can run as informational, self-service tools. They do not collect customer identifiers or accept paid engagements. The authenticated local workspace is not an internet-facing production backend. Do not expose it through a tunnel or reverse proxy. The Texas demo is separate from California operational data. No production sender, payment processing, automated filing, bulk owner outreach or raw owner contact discovery is enabled.

## Technical release checklist

- Verify the completed GitHub Pages CI run for the exact release commit, including Python tests, JavaScript syntax, desktop/mobile public and private workflows, and the allowlisted packaging check.
- Confirm the published California scores reconcile to the processed aggregate report. The archive's actual state snapshot date remains unknown. Re-check current state status for any claimant-requested case.
- Check the public claimant planner on desktop/mobile; state links, checklist download and privacy disclosure must work.
- Confirm no private pages, source archives, individual records, SQLite data, credentials or reports containing private details are included in the Pages artifact.
- Run the private backend on loopback only and an encrypted local drive. Set a strong unique RECOVERYDESK_PASSWORD outside source control. Default startup does not seed leads; --seed-demo is a separate test option.
- Test a verified backup and restore on a separate path before pilot operations. Store backups on protected local storage with access limits and a reviewed retention/deletion policy. SQLite backup files are not encrypted by this tool.
- Resolve failures before treating the release as ready. Deployment success is not a security certification.

## Local operating commands

    python private_server.py
    python backup_local.py backup private_data/pilot.sqlite3 private_data/backups/backup-20261204.sqlite3 --confirm-local
    python backup_local.py restore private_data/backups/backup-20261204.sqlite3 private_data/restore-check.sqlite3 --confirm-local

Review the restored database using a separate local instance, never replace an active database. The copy operation does not overwrite existing files.

## Commercial release gates (all outstanding unless separately evidenced)

| Gate | Evidence required |
|---|---|
| Business identity and jurisdiction | Confirm entity, business address, applicable Texas/local and California registration/licensing requirements with qualified advice. |
| California investigator onboarding | Submit information through the official SCO investigator registration process and retain its confirmation securely. The SCO says state investigator licensure is not required but advises checking other applicable licensing rules; registration is encouraged and not an official certification. |
| Service agreement | Obtain legal review of the current official Standard Investigator Agreement and required disclosures, with special handling for estates. Do not offer or contract for pending-transfer property. For ordinary state-held property, no fee before claim approval and payment and no more than 10% of actual property returned. |
| Privacy and security | Review data collection, retention, withdrawal, access controls, secure document transfer, encryption, incident handling and backup protection before accepting identifiers. |
| Hosting and identity | Approve a private HTTPS deployment with proper authentication, session management, isolation and monitoring. Local Basic Auth is not a public hosting design. |
| Customer communication | Approve business mailbox/domain, disclosure, consent/opt-out procedures and lawful delivery practices. No live sending is enabled. |
| Pilot economics | Obtain an actual voluntary claimant request, confirm current listing and authority, document agreed scope after clearance, and validate an actual outcome. Do not treat listed cash or readiness scores as expected revenue. |

## Official references (checked 2026-12-04)

- Investigator registration, applicable licensing and fee restrictions: https://sco.ca.gov/upd_faq_investigator_about_q01.html
- Investigator handbook and official agreements: https://www.sco.ca.gov/upd_form_investigator.html
- Consumer investigator guidance: https://www.sco.ca.gov/upd_investigator_about.html
- Filing instructions: https://sco.ca.gov/upd_claim_property_filing_instruction.html
- Claim support: https://sco.ca.gov/upd_claims_contact_us.html

Use the official registration instructions directly; do not paste identity documents or tax identifiers into this repository or a chat. No registration or legal approval is implied by this runbook.

## Release decision

Informational public release: eligible only after the exact build passes. Commercial launch: NO-GO until the gates above have documented approval and the production system has been independently reviewed. No switch in the application enables real customer contact collection or paid engagement.
