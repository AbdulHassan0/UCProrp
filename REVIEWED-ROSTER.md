# reviewed-roster.json — reviewed business identity evidence
Real roster creation, source permissions and contact-discovery approval depend on A-04 (NOT APPROVED). A-02 and A-03 remain closed; even aggregate authorization does not permit business match exports or operational intake. Do not collect, download, scrape, build a real roster or run the real matcher until applicable approvals and independent legal/source review are recorded.

## Input
JSON array, 1–10,000 unique legal entity / city / state tuples; each object has exactly eight fields:
| Field | Type | Rule |
|---|---|---|
| name | string | exact verified legal organization name, 1–160 characters |
| city | string | verified organization city, 1–80 characters |
| state | string | two-letter state abbreviation |
| size | enum | small, unknown, large, agency; never guess by suffix or property balance |
| entity_source | URL | clean HTTPS independent official evidence, no credentials/query/fragment |
| size_source | URL or null | separate evidence for small/large/agency; null only for unknown |
| reviewed_on | ISO date | operator verified within 90 days, not future |
| entity_reviewed | boolean | true only after independent review |

Reviewed means an operator verified legal existence/name, jurisdiction/location and exact entity match against sanctioned evidence, checked conflicts and recorded date and clean evidence URL. Size requires independent evidence from a sanctioned certification/official record or reliable permitted source; if absent, use unknown, not a guessed size. Names alone are not proof of authority, possession, publication or entitlement. No individual contacts, registered-agent personal data, residential addresses or SSN/TIN. For dissolved/merged entities, ambiguous city or successor hold for authority review rather than fuzzy matching. 
Proposed sanctioned source candidates: official California SOS business-entity records via authorized bulk/public-records route (see SOS-BULK-REQUEST.md; permission not obtained), California DGS certification directory only if its applicable terms permit this use, and independently verified organization website when terms allow. Do not scrape restricted interactive SOS pages, bypass access controls or infer permission from public availability. Verify source terms, allowed automated access, retention and use with counsel and written owner A-04 approval before accessing; no sources approved by this document. Store actual roster outside repo in private local storage, e.g. private_data/reviewed-roster.json, output private_reports/reviewed-matches.json; both paths gitignored. Exact real command, currently blocked:
`python business_archive_match.py private_data/archive.zip private_data/reviewed-roster.json --output private_reports/reviewed-matches.json --confirm-private`
 
## Offline TEST path
fixtures/TEST-reviewed-roster.json and fixtures/TEST-archive.csv are fixed synthetic data, numbered TEST Owner names, reserved example.com URLs, no real archive rows. ZIP is built in a temporary directory at runtime (no binary committed). The TEST command accepts no custom archive or roster paths; it verifies exact fixture contents against the deterministic contract before scanning; no real gate opened.
```bash
mkdir -p private_reports
python business_archive_match.py --test-fixtures --output private_reports/TEST-reviewed-matches.json --confirm-private
```
Expected 9 rows, 4 roster entries, 1 conflicting property held, 5 matches with score 10, small-first round robin order 1,3,2,5,4; one pending excluded, one exact duplicate collapsed, one conflicting ID excluded. TEST output includes label TEST and source TEST synthetic reviewed business matches, version procovery-reviewed-business-list-v1; accepted by Claim Assistant. Fixed fictional review date 2026-12-09, not real evidence. Output exclusive-create, no overwrite. No owner-level real data, no networking.

## TEST roster helper
The Sprint workspace generates the exact eight-field matcher array as reviewed-roster.json. Fictional entity ID and verifier initials are retained in a separate downloadable TEST review log, not passed into the matcher. Requires two reserved source hosts, explicit TEST review confirmation and a date in the last 90 days. No real verification, sanctioned source access or matcher execution on arbitrary inputs; fixed TEST matcher remains the only approved run.
