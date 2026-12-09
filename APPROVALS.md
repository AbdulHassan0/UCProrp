# APPROVALS — 2026-12-09

All entries are PENDING, not approvals. PRODUCTION_ACTIVATION=false. No spend, signups, secret changes, default-branch merge, repository visibility changes, or real-person contact.

## A-01 — Recommend private repository
Owner decision: change visibility only after assessing existing forks/caches, GitHub plan, and synthetic public-demo migration. This is a recommendation, not permission. On GitHub Free, Pages requires a public repository; the existing Pages demo may be unpublished or stop building after privatization. On eligible paid plans, Pages may still be public; private repository visibility alone does not protect a published site. Private Actions usage may consume included quota and incur charges. Do not upgrade, pay, change visibility or deploy elsewhere without separate approval. A separate public synthetic-only demo is an option, not authorized work.
Sources verified 2026-12-09: https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits ; https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site ; https://docs.github.com/en/actions/concepts/billing-and-usage

## A-02 — Hygiene verification / potential findings
Full-history scan pending. If candidates appear, owner or authorized private reviewer must classify them without copying raw values into the repo, prompts, public logs or artifacts. Confirm unexpected real-person data, rotate any exposed credentials outside this repo, and approve any history rewriting/remediation separately; no rewriting or secret changes now. Do not treat a heuristic hit as confirmed personal data.

## Planned owner-only gates (not yet prepared)
- SCO: authorize reviewed merge to default, set SCO_REFRESH_SECRET privately, and authorize workflow_dispatch after dry-run verification. Existing schedule is not activated.
- Legal: attorney review of agreement, outreach template, fee flow and unresolved questions.
- Benchmark: independently spot-check 20 rows in the private labeled set; no row-level data in GitHub.
- Hosting/email: approve selected spend and any account or DNS changes before action.
