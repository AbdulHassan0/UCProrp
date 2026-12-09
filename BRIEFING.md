# BRIEFING — 2026-12-09 | Phase 3
Branch procovery-phase3, based on Phase 2. PRODUCTION_ACTIVATION=false. No spend/signup, outreach, bulk request, archive access, secret changes, visibility change or merge. A-01 deferred, A-02 pending.

## Work and evidence
| Item | Result |
|---|---|
| 1 Economics | 6e32d5b exposes contact given match, exact expected cost/fee and independent hand test. $2,500 x 10% x 30% x 65% x 20% x 70% = $6.825 -> $6.83. Cost $3.88975 -> $3.89; EV $2.93525 -> $2.94. $10.50 omits conditional contact. [CI](https://github.com/AbdulHassan0/UCProrp/actions/runs/48283555304) |
| 2 Stack | 827d0a4: last pass eb5364b, first fail 206a5fa (adjacent observed commits); JS and TEST config excluded by Docker context. Fixed explicit allowlist and smoke checks. [Stack green](https://github.com/AbdulHassan0/UCProrp/actions/runs/48283555304/job/148232158112), [final stack green](https://github.com/AbdulHassan0/UCProrp/actions/runs/48284489398/job/148235385752). |
| 3 Hygiene | cc86e5e: scope explanation, unchanged gate extended. Latest 247 reachable commits / 343 path/blob versions, 118 email + 135 name = 253, 89 recognized and 164 residual; no SSN/TIN or Gitleaks candidates; native hook passed. [Audit red](https://github.com/AbdulHassan0/UCProrp/actions/runs/48284489404). |
| 4 Channels | b4ae438: AUP, own-domain and postal research with dated URLs, no cleared cold-email provider. TEST config includes attempt-based costs; legacy regression unchanged. [CI](https://github.com/AbdulHassan0/UCProrp/actions/runs/48283915987). |
| 5 Floors | ca25114: low/base/high ASSUMPTION grid, exact cent ceiling. Small business $6,821/$1,563.01/$689.05; individual $14,966.35/$3,091.29/$1,196.11 (consent); large business $28,287.46/$5,528.05/$1,971.03. Excluded segments null. [CI, 240 tests](https://github.com/AbdulHassan0/UCProrp/actions/runs/48284055582/job/148233887806). |
| 6 SOS | 7af2823: SOS-BULK-REQUEST.md information-only draft and permissions questions; not sent. |
| 7 Readiness | f007160: REAL-DATA-READINESS.md private run order, 200-label classifier protocol, v2/v3 comparison, aggregate evidence schema; no archive action. |
| 8 Raw EV | 2c0f8f8: replace decile assertion with raw EV spread, ties, and +/-20% conditional probability stability. [Final test job](https://github.com/AbdulHassan0/UCProrp/actions/runs/48284489398/job/148235385254): 242 tests OK; browser passed. 1,440 eligible, 360 blocked, 1,440 unique raw EV, 172 groups in rounded-cent ties, 66 negative and 1,374 positive. Raw EV median $32.50, p10 $3.75, p90 $116.56; 18 scenarios top100 overlap 100/100, ordinal Spearman .99334–.99700, mean absolute rank shift 23.47–37.89, sign flips 1–12. Synthetic only. [Final restore](https://github.com/AbdulHassan0/UCProrp/actions/runs/48284489398/job/148235385657) and [scale](https://github.com/AbdulHassan0/UCProrp/actions/runs/48284489398/job/148235386198) jobs green. |
 
## Still unverified / decisions
1. Actual observed probabilities, cost and fee collection; old conditional-cost model retained for regression. New channel costs are assumptions per attempt and modeled separately.
2. Root-cause bracket from historical CI and source inspection, not a fresh interactive git bisect; confirmed repaired TEST installation only, not hosted operation.
3. Like-for-like historical count bridge not calculated; identities not confirmed, unreachable objects not certified; 164 residual occurrences still need private review, green hygiene and recorded A-02.
4. Actual permitted sending and data use, counsel/provider approval, postage/response, sender identity, domain, budgets and legal review; proposed channels remain unapproved.
5. Floors hypothetical, not operational filters; no real costs/probabilities. Archive floors are lower bounds; no securities imputation.
6. SOS routing, source-specific terms, data format, permission, price and minimal schema; owner approval before sending, separate approval before order/access.
7. Real-feature adapter, authorized private runtime, snapshot and independently labeled benchmarks not performed; no real archive access or automatic activation. Evidence outputs defined, no invented metrics.
8. Raw EV stability only TEST, one probability at a time (not fee/cost perturbation); cents ranking retained for UI compatibility. Top-100 overlap alone not validation. Real calibration and acceptable stability tolerance unknown.

## Approvals / blockers
Hygiene remains red by design; A-01/A-02 unchanged, classify residuals privately and record spot-check before real archive. Attorney/source permission, unsent SOS request, channel/budget/sender/opt-out decisions, minimized private runtime, real label reviews, encrypted storage and actual host approval remain pending. Previous private-stack diagnostic blocker resolved for TEST CI only. No production activation. Final record-only commit skips redundant CI; evidence refers to tested code commit.
