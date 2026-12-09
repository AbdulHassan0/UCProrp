# SCORING — Item A0, 2026-12-09

## Provenance / current output
Inspected main 614acccddcf4a0872624e32e3168b9ab09ea575a, gate-0 a0d6d016a5a643539daeb2dc6708598b48b2a30c, synthetic-build 59f22d7cb3bfb85847cf3ef583b31ad4cba4bf0c and autonomous a93ff2ce09c6d75839e8fd82d70378ffa59b4dcd. Both aggregate JSON and both scoring Python blobs are identical on those refs (v1 report 2a7c18c87a9bacf1b2cfb65abd362dc0bbf3a253, v2 report d52f1f7a533b43682623e0d71cad9ade6a075b59, v1 code dacaa4dfd2ff8c3f72e7ee87d1292aefb3d4e4c8, v2 code 324f14db8dbd955c84d102b38513123301968f90).
- [v1 implementation](https://github.com/AbdulHassan0/UCProrp/blob/614acccddcf4a0872624e32e3168b9ab09ea575a/california_readiness.py), [v1 output](https://github.com/AbdulHassan0/UCProrp/blob/614acccddcf4a0872624e32e3168b9ab09ea575a/california-readiness.json)
- [v2 implementation](https://github.com/AbdulHassan0/UCProrp/blob/614acccddcf4a0872624e32e3168b9ab09ea575a/recovery_score_v2.py), [v2 output](https://github.com/AbdulHassan0/UCProrp/blob/614acccddcf4a0872624e32e3168b9ab09ea575a/california-readiness-v2.json)
- [release validator](https://github.com/AbdulHassan0/UCProrp/blob/procovery-autonomous/public_release.py) checks both: index.html primary data-score rows against v1 and v2-overview against v2; recovery-score.html uses data-v2-score; claim_queue.py imports v2 readiness and admits only score 10 plus authorization/availability/authority checks. Both reports are still in use; v2 is the later methodology and the operational queue baseline, not a replacement for the homepage's v1 snapshot.
- Tests: test_california_readiness.py checks 10/9, pending/paid/zero, invalid, dedup and conflict; test_recovery_score_v2.py checks direct-type/shares, holds, unknown inputs and separate pilot fit; test_public_release.py validates dashboard integrity. Prior completed TEST pilot CI: https://github.com/AbdulHassan0/UCProrp/actions/runs/48273993632. Phase 2 regression check pending.

## Inputs and weights
V1: nonnegative integer current cash cents, owner count (>0), pending claims count and paid claims count. Zero cash -> 0. Positive cash -> 5 + 3*(no pending) + 1*(no paid) + 1*(single owner). If pending, cap 3; else if paid, cap 6. Invalid -> null. Exact duplicates by property ID collapse; conflicting v1 feature tuples excluded from score. Amount has no weight beyond zero vs positive.

V2: same cash, owner and claim-count inputs, plus shares-reported flag and direct property-type code allowlist (DIRECT in code); CASH_REPORTED read/converted and used in duplicate/conflict tuple, not weighted. Positive cash -> 4 + 2*(no pending) + 1*(no paid) + 1*(single owner) + 1*(no shares) + 1*(direct type). Same caps 3 and 6, zero cash 0; missing/invalid -> null. Direct codes are selected check/account/miscellaneous/utility types in the code, not a legal conclusion. V2 deduplicates exact full FIELDS tuples, excludes all IDs with conflicting tuples, then validates amounts/shares/counts/type. Shares are not valued. Zero cash may be securities; neither v1 nor v2 measures total security value.

Band semantics: 0 no current cash (not proof of no value); 3 pending claim; 6 prior paid claim with positive remaining cash/no pending; v2 7–10 no pending/paid and 0–3 favorable single-owner/no-shares/direct-type flags beyond the 7 base; 9–10 v1 no pending/paid, differing owner count. Unused bands are not latent probabilities. No score implies likelihood of response, authority, eligibility, or payment.

## Owner types — separate, not scored
Neither aggregate scorer reads owner name, legal entity type or company size. V2 pilot_fit(owner_kind,size_verified,requested) receives externally reviewed inputs: requested false -> ineligible, independently verified small business -> preferred, independently verified large business -> secondary, public agency -> separate government workflow, individual -> claimant workflow, estate -> authority review, otherwise review. claim_queue.py admits explicitly authorized business/individual only and requires independent size verification for small/large; owner_intake.py receives owner-selected category and consent. business_archive_match.py matches against an operator-reviewed organization roster, not independent size ground truth. No validated automatic owner-type classifier for archive-wide use was found in these score functions. A0 owner classifier benchmark (200 independently labeled records, 20 human spot-check), owner-type x amount x score counts/dollars and per-owner-segment cap are BLOCKED by item 0; not inferable from existing aggregate JSON. No TEST metrics substituted.

## Reconciliation (existing aggregates only)
Both report 3,898,892 source rows and 3,364,790 unique properties/IDs. V1 reports no conflicts on narrower features, scores all IDs; v2 reports 21 conflicting IDs on expanded fields, scores 3,364,769. V1 processed 2026-12-04T07:08:03.878064Z; v2 2026-12-04T09:48:36.171795Z. Same declared user-supplied California $500+ archive provenance; archive hash not present so byte-identical source not established.

|Version|Score|Count|% scored|Cash USD|Average USD|Arithmetic 10% ceiling USD|
|---|---:|---:|---:|---:|---:|---:|
|v1|0|4,561|0.136|0|0|0|
|v1|3|168,653|5.012|1,104,174,065.50|6,547.02|110,417,406.55|
|v1|6|45,016|1.338|172,369,098.50|3,829.06|17,236,909.85|
|v1|9|448,869|13.340|1,606,863,483.63|3,579.80|160,686,348.36|
|v1|10|2,697,691|80.174|6,666,451,267.72|2,471.17|666,645,126.77|
|v2|0|4,561|0.136|0|0|0|
|v2|3|168,652|5.012|1,104,170,180.09|6,547.03|110,417,018.01|
|v2|6|45,014|1.338|172,362,755.02|3,829.09|17,236,275.50|
|v2|7|71,588|2.128|378,036,188.41|5,280.72|37,803,618.84|
|v2|8|541,556|16.095|1,883,887,420.96|3,478.66|188,388,742.10|
|v2|9|1,359,704|40.410|2,914,072,522.34|2,143.17|291,407,252.23|
|v2|10|1,173,694|34.882|3,097,245,166.21|2,638.89|309,724,516.62|

V1 total cash $9,549,857,915.35; v2 $9,549,774,233.03; difference $83,682.32 associated with excluded records / methodology, not an observed recovery. Score-10 count decreases 1,523,997; v2 creates 7 and 8 bands and expands 9. No row-level crosswalk available. Arithmetic ceilings above are hypothetical only if all corresponding cash were recovered at 10%; not fees earned, recoverable opportunity, revenue forecasts, or owner-segment totals. Fee due only after actual approval/payment under compliance rules.

V1 score 3 average ~2.65x score 10 because pending claims receive an automatic cap irrespective of positive amount. Code does not intentionally reward smaller balances: correlation is an aggregate association between claim status/owner count and value in this snapshot. V2 remains nonmonotonic (score 7 avg $5,281 vs score 9 $2,143, score 10 $2,639). Cannot identify causality or isolate property type/owner effects from these marginal distributions.

## Freshness
Both snapshot_date fields null; processed_at is processing time, not archive publication time. Neither score applies age, decay or expiry; no verified snapshot-age gate in these two aggregate reports. As of 2026-12-09, processed five calendar days earlier, source age unknown. Do not label as current verified holdings or use snapshot time as publication evidence. V3 should carry verified snapshot date separately and treat unknown/stale publication and ownership evidence as blocked or review.

## Still unverified
- Current archive contents, actual snapshot age, row-level v1-v2 migrations, owner-type/amount cross-tabs, max fee by owner segment, independent owner classifier benchmark. A-02 and green hygiene CI needed.
- No automatic inference of size from names or suffixes, no real archive read in this pass.
- Phase 2 CI pending; prior CI proves existing tests only.
