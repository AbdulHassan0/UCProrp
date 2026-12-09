# Minimum owner-group value — Phase 3
All probabilities/costs below are ASSUMPTIONS, not observed data. Low/base/high match = 10/30/60%; conditional contact, response and approval/payment = segment base × 0.8/1.0/1.2, capped at 1. Fee 10%, overhead $28.80 per 100 screened groups, original segment research/support, postal business $2.07 per attempt, consented email $1.32 per attempt for individuals. One attempt per eligible match. The individual scenario requires actual owner-provided consent, not personal contact discovery. These are counterfactual channels, not approved. No estate, unknown or institutional floor while excluded. Break-even floor = ceil to cent(cost/(fee × match × contact × response × approval)); cost=research+match×attempt+match×contact×response×support+overhead/group. Below floor negative EV under that scenario; above floor not proof of recovery. Archive $500+ selection is a source floor, so screening threshold max($500, EV floor) for this archive; noncash/unknown lower bounds still require review. Use conservative low scenario until calibrated; do not auto-reject legally eligible claims or use thresholds as solicitation permission.

| Segment | Scenario | Match | Contact given match | Response | Approval/payment | EV floor USD | Archive screening floor USD |
|---|---|---:|---:|---:|---:|---:|---:|
| small_business | low | 10% | 52.0% | 16.0% | 56.0% | $6821.00 | $6821.00 |
| small_business | base | 30% | 65.0% | 20.0% | 70.0% | $1563.01 | $1563.01 |
| small_business | high | 60% | 78.0% | 24.0% | 84.0% | $689.05 | $689.05 |
| individual | low | 10% | 16.0% | 20.0% | 52.0% | $14966.35 | $14966.35 |
| individual | base | 30% | 20.0% | 25.0% | 65.0% | $3091.29 | $3091.29 |
| individual | high | 60% | 24.0% | 30.0% | 78.0% | $1196.11 | $1196.11 |
| large_business | low | 10% | 28.0% | 9.6% | 60.0% | $28287.46 | $28287.46 |
| large_business | base | 30% | 35.0% | 12.0% | 75.0% | $5528.05 | $5528.05 |
| large_business | high | 60% | 42.0% | 14.4% | 90.0% | $1971.03 | $1971.03 |

Still unverified: actual match/contact/response/approval probabilities by channel, true costs and overhead, verified owner-group distribution, consent and postal suitability. CI runs screening_floors.py and independent inequalities; no actual revenue projections.
