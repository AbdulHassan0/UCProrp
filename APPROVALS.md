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

## Phase 2 stop / remaining approvals — 2026-12-09
- A-02 remains PENDING. Latest audit: 238 reachable commits, 314 path/blob versions; 118 email and 135 name candidates, 89 classified, 164 residual, zero SSN/TIN or Gitleaks findings. CI https://github.com/AbdulHassan0/UCProrp/actions/runs/48281612826. Owner privately review approximately 20 redacted references; remaining unresolved candidates must be resolved before gate closure. No real identities confirmed. If confirmed, obtain explicit approval for history rewrite, credential rotation if needed, and coordinated fork/cache remediation. No such action executed.
- C deployment STOP: private-stack smoke remained failing after JS packaging correction in https://github.com/AbdulHassan0/UCProrp/actions/runs/48280887804. Repeated failing smoke runs; do not deploy or certify full installation; require isolated diagnostic review before retrying this item. Browser/unit and scale results are separately green. Latest stack job at reporting: completed/failure. No new deployment authorized.
- Item 6: actual host cutover, encrypted offsite storage, escrow, key rotation and disaster recovery exercise remain pending separate owner approval. TEST restore alone is not production certification.
- Item 7: observed match rate and owner-group value distribution remain null; no archive access until hygiene green and A-02 recorded. Replace assumptions only with private independently reviewed aggregate measurements.

## Phase 3 channel decision — PENDING
No B2B prospect email provider cleared. Consider legally reviewed business postal letter or separately consented role-mailbox messaging; confirm policy, lawful data use, free direct claim disclosure, publication/possession, identity, opt-out, approved budget and sender/address before any pilot. Proposed internal ceiling zero now; conditional manually reviewed pilot 5/day, 25/week, one per owner group, only if explicitly approved. No setup or sending. Cost assumptions and alternatives in OUTREACH-CHANNELS.md. Do not switch provider to evade policies.

## Phase 3 SOS request — PENDING
Review and approve the unsent SOS-BULK-REQUEST.md information-only draft, recipient routing, sender identity and counsel review. No contact authorized; no bulk order, account, payment or receipt of data. Written permission and minimal entity-only dataset plus separate approval required before real processing. No implication that a government response constitutes legal advice.

## Phase 3 real-data release checklist — PENDING
Approve secure private runtime, lawful/sanctioned source access and minimized schema, independent owner-type size criterion, private real-feature adapter review and separate aggregate-only publication review after A-02 + green hygiene. No automatic archive run and no operational activation. Read REAL-DATA-READINESS.md; all actual benchmarks remain null.

## Phase 3 deployment disposition — 2026-12-09
Supersedes Phase 2 private-stack diagnostic STOP: TEST stack is now green after explicit Docker build-context allowlist correction. Verified first at https://github.com/AbdulHassan0/UCProrp/actions/runs/48283555304/job/148232158112 and again at https://github.com/AbdulHassan0/UCProrp/actions/runs/48284489398/job/148235385752. No real installation/hosting/activation authorized. All other pending approvals (hygiene, data permissions, outreach, budget, counsel, real benchmarks) remain pending.

## Phase 4 owner decisions — 2026-12-09
A-01 NOT APPROVED (visibility); A-02 NOT APPROVED (historical candidate review not recorded); A-03 NOT APPROVED (aggregate-only local real archive analysis); A-04 NOT APPROVED (blank; no scope assumed); A-05 NOT APPROVED (blank; no scope assumed). All prior approvals remain pending; no spending, real contact, signup, real archive processing, setting secrets, visibility change or merging authorized. A-03 also requires the previously documented historical hygiene closure and sanctioned source/minimized private runtime; no export or real-data results. A blank is not permission. Do not substitute TEST for real metrics.

## Phase 4 attorney review additions — PENDING
Review ATTORNEY-PACKET.md, approve counsel engagement and spend separately, obtain written legal review of postal business solicitation and inbound consented individual acquisition (including $5 planning assumption, absorbed by company, no claimant surcharge). No attorney contacted, no mail, ads, referral payments or consented lead acquisition authorized.

## Phase 4 prospective CI — historical gate unchanged
New-commit hygiene CI is a separate engineering control; historical 164 residual occurrences remain unresolved, A-02 NOT APPROVED. Green prospective CI does not close the historical gate or authorize real-data processing, merge or production. Full-history review remains private and pending; no history rewrite.

## Phase 4 merge and SCO schedule decision — PENDING
See MERGE-ORDER.md. #1 is non-default; #2 would introduce schedule to main, if merged. Secret never created by merge; existing presence unknown. Do not merge, retarget, set secret, dispatch or enable workflow without explicit approval. Require reviewed default-branch schedule hold or explicit approval of real refresh and Actions artifact policy before any merge containing it. A-03 local aggregate permission (not granted) would not by itself authorize scheduled real archive processing in Actions. Historical hygiene pending; prospective green does not clear it.

## Follow-up A-04 roster and A-06 preview — 2026-12-09
A-04 is the reviewed-roster sanctioned-source and contact-evidence approval, NOT APPROVED. See REVIEWED-ROSTER.md. A-02/A-03 remain closed, no real archive access or roster creation. A-06 now explicitly authorizes only an orphan-branch TEST demo preserving existing root, no main merge. Current-tree remediation does not clear historical A-02. No orphan commit, Pages configuration, merge, branch deletion, secret creation or live action authorized by this record. Static TEST artifact may be prepared; no deploy claimed.

## A-07 — local-only reviewed-match rendering — 2026-12-11
Owner supplied the unselected approval template. NOT APPROVED; no affirmative choice inferred. Non-TEST rendering and export remain disabled everywhere (including file and localhost). No changes to hygiene-gate.json or production activation. TEST roster helper, evidence recorder, top-N export and packet checklist authorized for synthetic rehearsal only. Real roster source approval A-04 remains pending.

## A-07 owner approval — 2026-12-11
APPROVED explicitly in owner opening statement; later unselected template does not override it. Scope: isolated local-only non-TEST reviewed matcher JSON rendering from file:// or literal localhost, no network after load, no storage, no record logging, clear and pagehide, persistent local-only banner. No hosted rendering, real export, real archive access by agent, outreach or production activation. Separate local_reviewed_reader.html is excluded from public static artifact and Pages allowlist; public workspace remains TEST-only. Hygiene gate unchanged; real matcher still blocked by A-02/A-03/A-04 and operational authorization. Browser tests construct synthetic envelope in memory only; no real data or screenshot. No real data processed by agent.
