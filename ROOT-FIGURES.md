# Root-page aggregate figure inventory — owner decision pending
Reviewed on 2026-12-09 from the last successful Pages deployment source 6924696232316c767806101fd7e4a487a250d406 (run 47320971827). Main 614acccd differs only in README.md; five allowlisted root assets and both committed aggregate JSON files are byte-identical to that source. No real archive accessed or recomputed. This is an inventory of previously published values, not independent archive verification. Snapshot date unknown. No decision made to remove or retain figures; the PR preserves bytes and requires owner confirmation before any manual deploy. Confirmation cannot bypass scanning.

## index.html — hero, market and historical v1
| Figure | Visible value | Source |
|---|---:|---|
| Unique properties (hero, bulk, v1 panel) | 3,364,790 | california-readiness.json unique_properties |
| Current cash balance (hero and bulk) | $9.55B | california-readiness.json groups cash_cents sum = $9,549,857,915.35 |
| V2 score 10 (hero and distribution) | 1,173,694 | california-readiness-v2.json groups score 10 |
| V2 scored properties | 3,364,769 | california-readiness-v2.json scored_ids |
| V2 conflicts held | 21 | california-readiness-v2.json conflicting_ids |
| Rows processed | 3,898,892 | california-readiness.json rows_scanned; V2 same |
| Duplicate rows removed | 534,102 | california-readiness.json rows_scanned minus unique_properties |
| Invalid rows | 0 | california-readiness.json invalid_rows |
| V1 conflicts | 0 | california-readiness.json conflicting_properties |
| V1 score 10 count | 2,697,691 | california-readiness.json groups |
| V1 score 10 share | 80.2% | V1 score-10 count / unique properties |
| V1 score 9–10 gross balance | $8.27B | V1 score 9 + 10 cash = $8,273,314,751.35 |
| Pending flag / V1 score 3 | 168,653 | california-readiness.json groups |
| Processing date | December 4, 2026 | V1/V2 processed_at (07:08:03.878064 / 09:48:36.171795 UTC) |
| CSV partitions stated | 4 | index.html narrative only; no raw input rechecked |

The V2 homepage chart displays 10: 1,173,694; 9: 1,359,704; 8: 541,556; 7: 71,588; 6: 45,014; 3: 168,652; 0: 4,561. Source: california-readiness-v2.json groups; counts repeated below. Chart bar lengths are visual derivatives of these counts.

### Bulk value bands on index.html
Source: the embedded caBands HTML section. No separate committed band-report JSON found in the main tree; cannot independently verify these bands against source rows. Displayed cash is rounded to whole dollars, counts total 3,364,790 and displayed cash sums to $9,549,857,916 ($0.65 higher than exact V1 total, consistent with rounding). Visual bar widths are derived from the displayed distribution; no new data.
| Band | Properties | Cash displayed |
|---|---:|---:|
| $0 to under $500 | 4,561 | $0 |
| $500 to under $1,000 | 1,574,226 | $1,077,246,774 |
| $1,000 to under $5,000 | 1,478,127 | $2,949,727,259 |
| $5,000 to under $10,000 | 174,107 | $1,175,790,772 |
| $10,000 to under $25,000 | 90,752 | $1,348,644,400 |
| $25,000 to under $50,000 | 25,633 | $875,033,478 |
| $50,000 to under $100,000 | 11,069 | $748,000,827 |
| $100,000+ | 6,315 | $1,375,414,406 |

### V1 score rows, index.html
Source: california-readiness.json groups. Display rounded to whole dollars; exact cents below for owner review.
| Score | Count | Displayed cash | Exact cash |
|---|---:|---:|---:|
| 10 | 2,697,691 | $6,666,451,268 | $6,666,451,267.72 |
| 9 | 448,869 | $1,606,863,484 | $1,606,863,483.63 |
| 6 | 45,016 | $172,369,099 | $172,369,098.50 |
| 3 | 168,653 | $1,104,174,066 | $1,104,174,065.50 |
| 0 | 4,561 | $0 | $0.00 |
Scores 1,2,4,5,7,8 and unscored have zero records; narrative states no invalid/conflicting properties. The filter (index.html scoreSelection JS summing V1 data-score/data-count/data-cents) displays these totals at its five options:
| Minimum | Count | Exact cash (display rounded) |
|---|---:|---:|
| All | 3,364,790 | $9,549,857,915.35 |
| 3 | 3,360,229 | $9,549,857,915.35 |
| 6 | 3,191,576 | $8,445,683,849.85 |
| 9 | 3,146,560 | $8,273,314,751.35 |
| 10 | 2,697,691 | $6,666,451,267.72 |

## recovery-score.html — V2
Source: california-readiness-v2.json. Header 1,173,694 score-10 properties; $3.10B score-10 listed cash (exact $3,097,245,166.21); 21 conflicting IDs; 3,364,769 scored properties; $9,549,774,233.03 scored cash; processed December 4, 2026, unknown snapshot date. Legacy comparison 2,697,691 score-10 count sourced to california-readiness.json.
| Score | Count (also homepage) | Displayed cash | Exact cash |
|---|---:|---:|---:|
| 10 | 1,173,694 | $3,097,245,166 | $3,097,245,166.21 |
| 9 | 1,359,704 | $2,914,072,522 | $2,914,072,522.34 |
| 8 | 541,556 | $1,883,887,421 | $1,883,887,420.96 |
| 7 | 71,588 | $378,036,188 | $378,036,188.41 |
| 6 | 45,014 | $172,362,755 | $172,362,755.02 |
| 3 | 168,652 | $1,104,170,180 | $1,104,170,180.09 |
| 0 | 4,561 | $0 | $0.00 |
Scores 1,2,4,5 are zero in JSON and not displayed. Filter selection JS sums V2 data-v2-score/data-count/data-cents:
| Minimum | Count | Exact cash (display rounded) |
|---|---:|---:|
| All | 3,364,769 | $9,549,774,233.03 |
| 7 | 3,146,542 | $8,273,241,297.92 |
| 8 | 3,074,954 | $7,895,205,109.51 |
| 9 | 2,533,398 | $6,011,317,688.55 |
| 10 | 1,173,694 | $3,097,245,166.21 |

## Other root figures / limitations
- index.html also shows 84M+ properties and $15B+ statewide value, attributed there to a February 5, 2026 SCO announcement. These are separate statewide figures, not archive aggregates; no fresh source verification requested/performed. Review them separately.
- california-claim.html and claim-assistant.html: no identified archive **aggregate** values. Claim Assistant includes five legacy non-aggregate case examples (not TEST) and public-agency contact references. Do not confuse these with aggregate metrics. No individual case identifiers, names or contact values reproduced here. They may trigger conservative release scanning and must be resolved by review before publication; unchanged root preservation does not authorize bypassing findings.
- Calculator inputs, scoring-rule weights, score cutoffs, procedural time limits and thresholds are not measured archive aggregates. No claimed recovery rate or revenue from listed cash.
- Existing root pages and external user-initiated navigation links are unchanged. Automated external resource loads / API requests are blocked in safety checks. Browser checks do not click external links.
- No current public HTTP verification, no real archive retry, no owner-level validation, no approval of aggregate retention. The verified synthetic Phase 2 bundle remains separate; any expiry or digest mismatch fails closed. Future root changes require a reviewed root manifest and new provenance; never silently swap a baseline.

## Follow-up: committed display report
`california-value-bands.json` and `value_band_report.py` preserve the eight historical displayed bands, reconcile to the existing V1 aggregate total and enforce homepage equality in CI. This is a transcription/reconciliation from the pinned historical HTML, NOT independent archive-derived band reconstruction. No real source access. The updated Claim Assistant is synthetic-only (see ROOT-CANDIDATE-REVIEW.md); prior legacy case records are not included in the proposed release. Other root assets and aggregate figures unchanged pending owner decision.
