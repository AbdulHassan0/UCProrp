# COSTS — proposal only, verified 2026-12-09
PRODUCTION_ACTIVATION=false. No purchase/account signup/secret/DNS change performed. USD/month list prices before tax, usage overage, domain, backup storage outside VM, support and operator labor. Quote again at approval; availability varies by region. 4 GB RAM / 2 vCPU target for single-host private Compose TEST pilot; full archive sizing remains unverified.

| Hosting option | Published base | Backup illustration | Monthly estimate | Residency / fit |
|---|---:|---:|---:|---|
| DigitalOcean Basic regular 4 GiB, 2 vCPU, 80 GiB | $24 | weekly 20% = $4.80 | $28.80 | choose US region e.g. NYC or SFO; private SSH tunnel, Compose fits existing design |
| AWS Lightsail Medium-4GB Linux public IPv4, 2 vCPU, 80 GB | $24 | ASSUMPTION 80 GB total billable snapshot storage x $0.05/GB = $4 | $28.00 | US East Ohio or US West Oregon; restrict firewall/SSH; actual snapshots variable |
| Vultr regular shared compute vc2-2c-4gb | $20 | automatic backup 20% = $4 | $24.00 | US region, e.g. Dallas subject to SKU availability; provider pricing agent lists SKU, direct pricing page unavailable; reconfirm before approval |

Sources (checked 2026-12-09):
- DigitalOcean https://www.digitalocean.com/pricing/droplets ; https://docs.digitalocean.com/products/backups/details/pricing/ ; https://docs.digitalocean.com/platform/regional-availability/
- Lightsail https://docs.aws.amazon.com/lightsail/latest/userguide/amazon-lightsail-bundles.html ; https://docs.aws.amazon.com/lightsail/latest/userguide/amazon-lightsail-frequently-asked-questions-faq-billing-and-account-management.html ; https://docs.aws.amazon.com/lightsail/latest/userguide/understanding-regions-and-availability-zones-in-amazon-lightsail.html
- Vultr https://agent.vultr.com/ (published provider SKU/price, not a purchase quote); https://docs.vultr.com/support/platform/billing/how-much-does-it-cost-to-enable-automatic-backups ; https://docs.vultr.com/reference/vultr-cli/regions ; https://docs.vultr.com/support/platform/billing/is-pricing-the-same-in-all-data-center-locations

Recommendation: keep current local TEST workspace at $0 incremental spend for now. After gates, propose DigitalOcean 4 GiB + weekly backup at $28.80/month base because fully documented predictable plan and existing private Compose deployment fits. This is not a hard budget ceiling; provision nothing. Provider VM backup is not a substitute for separately encrypted application backups and key custody; estimate separate protected offsite storage only after measured size. Region selection does not guarantee all telemetry/support/subprocessors stay in US; DPA and backups location review pending. 4 GB/80 GB may be insufficient for full archive processing and 3.4M owner records; measure first, retain only necessary data. No public web port; key-only SSH restricted to operator IP, local encrypted data volume, OS updates, firewall, separate backups and budgets/alerts before pilot.

## Email (consent-only future usage; no signup)
| Provider | Published price | Residency/retention | Suitability |
|---|---|---|---|
| Postmark | free Developer 100/mo; Basic 10k/mo $15 | US storage, default 45-day message retention, retention add-on | Permission-based lists required; not appropriate for cold lists |
| Resend | free plan; Pro 50k transactional emails/mo $20 | US storage, sending region does not change residency; default 30 days | AUP explicitly prohibits cold outreach and scraped lists; opt-in only |

Sources checked 2026-12-09:
- https://postmarkapp.com/pricing ; https://postmarkapp.com/support/article/1218-gdpr-faq ; https://postmarkapp.com/support/article/is-postmark-secure-and-redundant ; https://postmarkapp.com/terms-of-service (Appropriate Email Practices)
- https://resend.com/pricing?product=transactional ; https://resend.com/security/gdpr/ ; https://resend.com/legal/acceptable-use (Prohibited Sending Purposes / Appropriate Mailing Lists).

Neither provider is approved for unsolicited SCO prospect outreach. Public role mailbox or verified channel does not imply consent. A separate opt-in workflow and counsel/provider terms review required; do not relabel marketing as transactional or seek workarounds. If future permission-based pilot approved, Postmark $15/month for 10k is a planning candidate (DO + Postmark $43.80 before variable costs). No production email adapter or purchase. No provider cost assumed in present TEST EV results; cost per lead remains configurable.

## SPF/DKIM/DMARC checklist (pending; no DNS changes)
1. Approve owner-controlled sending domain/subdomain and authorized use, valid sender identity and postal address; confirm provider account and opt-in list permissions. Keep credentials outside Git.
2. Publish exactly the provider-issued SPF TXT on the envelope MAIL FROM domain; maintain one SPF record per name, evaluate DNS lookup count <=10; avoid broad +all. Check return-path alignment and any existing MX.
3. Publish provider-issued DKIM selector CNAME/TXT; use supported 2048-bit key where possible; verify signatures and align d= with visible From. Rotate separately, remove old selector only after transition.
4. Add _dmarc.<domain> TXT using v=DMARC1; p=none and authorized aggregate report destination initially. Do not publish a real destination before approval. Check alignment, reporting access and privacy; gradually quarantine/reject only after legitimate sources pass.
5. Verify DNS externally, use TEST-only sandbox with no real recipients; after explicit approval verify actual SPF/DKIM/DMARC headers, bounce/complaint handling, visible opt-out and suppression, no unauthorized list upload. Never bypass rate limits or unsubscribe.
6. Set provider spend/overage caps, minimal retention, access control, key rotation and monitor complaints/opt-outs. No auto send without server approval record, consent and approved provider policy.

Still unverified: checkout/region price availability, archive sizing, full residency/DPA/backup costs, approved sender domain, provider permission and deliverability. Queue spend and signup approval separately; no action until owner records it.
