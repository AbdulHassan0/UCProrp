# Root Claim Assistant remediation — 2026-12-09
Original root source 6924696232316c767806101fd7e4a487a250d406; previous Pages PR scan 48334174052. No raw values reproduced.
| File | Original line | Type | What it is / disposition |
|---|---:|---|---|
| claim-assistant.html | 3 | phone | Municipal Treasury display; removed |
| claim-assistant.html | 10 | phone | Municipal Finance Administration guidance; removed |
| claim-assistant.html | 10 | phone | Municipal Treasury Bureau guidance; removed |
| claim-assistant.html | 98 | phone | Repeat of municipal Treasury display in JS; removed |
| claim-assistant.html | 17 | name | Legacy agency case fixture; replaced by TEST Owner 0001 |
| claim-assistant.html | 18 | name | Legacy corporate case fixture; replaced by TEST Owner 0002 |
| claim-assistant.html | 19 | name | Legacy corporate case fixture; replaced by TEST Owner 0003 |
| claim-assistant.html | 20 | name | Legacy corporate case fixture; replaced by TEST Owner 0004 |
| claim-assistant.html | 21 | name | Legacy corporate case fixture; replaced by TEST Owner 0005 |

All three distinct phone strings (four occurrences) were associated by source code context with a municipal government, not the California SCO or a state department. None retained. Exact official-state-phone allowlist is empty; no retained phone source URLs apply. Original context linked to https://www.oaklandca.gov/Government/Finance-Budget/Contact-the-Finance-Department (not a state source; not contacted). No phone lookup, call, email or real archive access. No blanket exceptions.
Replaced entire five case records (names, IDs, amounts, partition details), hidden default display and old agency contact instructions; all case details fictional. Reused integration TEST-only assistant UX, embedded fixed TEST sample to avoid fetch, disabled arbitrary real file imports in public preview. No external automatic calls. No real case links in walkthrough. Existing aggregate pages unchanged; separate owner decision on retaining them still pending. Root manifest must pin the revised assistant and preserve every other existing asset.
Value-band limitation: committed V1/V2 aggregate JSONs have score distributions, not cash-band counts/cash. New value_band_report.py + california-value-bands.json transcribe the pinned historical homepage bands and reconcile count and rounded cash to V1 totals. No claim of reconstructing independently from score totals; impossible with currently available aggregate data. Tests compare homepage to committed report, including same-total redistribution rejection. Real independent reconstruction requires A-03 and sanctioned source, not approved.
