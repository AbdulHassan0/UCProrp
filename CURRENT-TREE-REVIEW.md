# Current-tree candidate remediation (redacted)
Original tree e6a03e7. No values or hashes emitted. Every occurrence is a fixture/test field, based on source context (not identity verification). Synthetic literals replaced rather than classified as real data. No A-02 closure, no history rewrite.

| File | Original line | Type | Category |
|---|---:|---|---|
| browser_check.py | 360 | email | offline browser fixture |
| demo-fixtures.html | 57 | name | synthetic seed fixture |
| demo-fixtures.html | 57 | name | synthetic seed fixture |
| demo-fixtures.html | 57 | name | synthetic seed fixture |
| demo-fixtures.html | 57 | name | synthetic seed fixture |
| demo-fixtures.html | 57 | name | synthetic seed fixture |
| demo-fixtures.html | 57 | name | synthetic seed fixture |
| demo-fixtures.html | 158 | name | synthetic generated fixture |
| test_business_correspondence.py | 17 | email | offline research fixture |
| test_business_correspondence.py | 60 | email | expected fixture assertion |
| test_contact_discovery.py | 6 | name | offline directory fixture |
| test_directory_batch.py | 8 | name | offline lead fixture |
| test_directory_batch.py | 9 | name | offline directory fixture |
| test_directory_batch.py | 32 | name | duplicate-domain fixture |
| test_directory_batch.py | 33 | name | duplicate-domain fixture |
| test_mail_sandbox.py | 44 | email | negative address control |
| test_pilot_store.py | 145 | name | synthetic API fixture |
| test_pilot_store.py | 240 | email | offline API fixture |
| test_research_review.py | 20 | email | role mailbox fixture |
| test_research_review.py | 36 | email | negative personal mailbox control |
| test_work_desk.py | 95 | email | legacy exclusion fixture |
Numbered TEST Owner names and reserved documentation domains only. Negative mailbox and nonconforming name/domain tests retained. Existing historical baseline remains pending; no candidate values copied to this report.

First new detector test exposed a reserved-domain prefix false clearance on a hyphenated suffix. Expanded host matching to include hyphenated TLD tail; no new email exemptions. Retest required.

Intermediate tree reached zero unresolved on 98fd104. A subsequent detector-test concatenation was itself flagged as a name-shaped code token. The scanner recognizes only the exact generated fixture expression and the exact bytes-only detector test construction, with negative controls for modified expressions. No exemption for a file, a name, or a real address. Final scan evidence is required.

Final implementation e292f78f462ff918d49f20a82748b669d5f7395b: [branch-push scan](https://github.com/AbdulHassan0/UCProrp/actions/runs/48319825520), [head PR scan](https://github.com/AbdulHassan0/UCProrp/actions/runs/48319839050) both SUCCESS. 24 prospective commits, 154 current-tree files, zero unresolved email/name/SSN-TIN/private path/binary/unsupported candidates in both scopes; both Gitleaks scopes clear and 9 scanner tests OK. Original 21 resolved by TEST remediation, not a historical clearance. No raw values or hashes exported.
