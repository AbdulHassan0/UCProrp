# APPROVALS — 2026-12-09

All entries are PENDING, not approvals. PRODUCTION_ACTIVATION=false. No spend, signups, secret changes, default-branch merge, repository visibility changes, or real-person contact authorized.

## A-01 — Recommend private repository
Owner decision: change visibility only after assessing existing forks/caches, GitHub plan, and synthetic public-demo migration. On GitHub Free, Pages requires a public repository; the existing Pages demo may be unpublished or stop building after privatization. On eligible paid plans, Pages may still be public; private repository visibility alone does not protect a published site. Private Actions usage may consume included quota and incur charges. Do not upgrade, pay, change visibility or deploy elsewhere without separate approval. A separate public synthetic-only demo is an option, not authorized work.
Sources verified 2026-12-09: https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits ; https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site ; https://docs.github.com/en/actions/concepts/billing-and-usage

## A-02 — STOP: private classification of history candidates
Completed audit: https://github.com/AbdulHassan0/UCProrp/actions/runs/48273955468. 226 reachable commits, 269 unique blobs, 110 non-reserved email candidates, 131 unlabeled structured name candidates, zero SSN/TIN pattern candidates, zero private path candidates, zero binary blobs requiring review; Gitleaks reported no candidates. Overall fail-closed gate failed. No actual real-person identity or exposed credential is confirmed; heuristic hits are not facts about individuals.

Awaiting authorization for a secure private reviewer/environment to classify candidate occurrences without copying raw values into the repo, prompts, public logs or artifacts. If confirmed unexpected real personal data is found, record only redacted categories, scope and remediation status. Any credential rotation, history rewriting, force push, visibility change or external contact requires separate approval. Do not weaken the scanner to advance. After classification, rerun and verify the gate before continuing the queue.

## Planned owner-only gates (not yet prepared)
- SCO: reviewed merge to default, set SCO_REFRESH_SECRET privately, and authorize workflow_dispatch after dry-run verification. Existing schedule not activated by this pass.
- Legal: attorney review of agreement, outreach template, fee flow and unresolved questions.
- Benchmark: independently spot-check 20 rows in private labeled set; no row-level data in GitHub.
- Hosting/email: approve selected spend and any account or DNS changes before action.

## Phase 2 owner decisions — unselected placeholders
A-01 DEFER / not approved for action. A-02 PENDING; no recorded spot-check. No visibility changes. Queue a private review of approximately 20 redacted residual candidate references, then record the result without raw values. If actual unexpected personal data is confirmed, separate approval required for scoped history rewrite, force-push/fork/cache remediation and credential rotation if relevant. No actual leak is confirmed by a heuristic. Real-archive work remains locked until green CI and recorded owner review. Baseline auto-classification limited to anchor and exact public institutional names/GitHub noreply forms; no broad wildcard for arbitrary organizations. New or unclassified candidates stay blocking.

## Phase 2 A0 — independent owner-type benchmark
PENDING: green hygiene CI and owner A-02 recorded before real archive access. Then 200 independently labeled rows in a private environment, agent-labeled, with 20-row human spot-check; no real personal data in repo/logs/prompts. No inferred sizes. Cross-tab and per-segment cap remain unverified.

## Phase 2 B — sanctioned entity source and benchmark
PENDING: attorney/source review of SOS bizfile prohibited uses and filing-data terms; determine sanctioned bulk-order scope, cost and permissions before any order or signup. No interactive automated access. Real benchmark only after hygiene gate and A-02; 100 independent business labels and 20-row private spot-check. Sender identity, postal address and working opt-out require separate production approval. No delivery enabled.

## Phase 2 item 5 — optional hosting/spend
PENDING: remain local until owner approves. Proposed DigitalOcean US 4 GiB + weekly backups $28.80/month base, plus unverified offsite backup/tax/overage; no spending until budget cap and DPA approved. Email separately pending consent-based use, provider terms, approved domain/identity/opt-out and $15/month Postmark candidate. Resend expressly forbids unsolicited cold outreach; Postmark requires permission-based lists. Do not sign up, buy a domain, publish DNS, or send. Source URLs in COSTS.md.
