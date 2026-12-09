# California pilot compliance review

Reviewed December 9, 2026 (America/Chicago). Scope is one consenting claimant and one California State Controller's Office (SCO) abandoned-property listing.

## Statute and investigator materials

- [CCP §1582, SCO February 2026 compilation, pp. 43–44](https://www.sco.ca.gov/Files-UPD/guide_upd_updlaw.pdf#page=43). Cross-checked against the [2026 section text](https://codes.findlaw.com/ca/code-of-civil-procedure/ccp-sect-1582/). The [Legislature's section page](https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=CCP&sectionNum=1582.) could not be retrieved in this review.
- §1582(a) makes a recovery agreement invalid during the period between the holder's report and delivery to the Controller. After delivery, the agreement must be written, disclose the property's nature and value, explain who holds it and where the owner can claim it, and be signed by the owner after disclosure. Total compensation is capped at 10% of what is recovered. Payment cannot be due before claim approval and payment by the SCO to the owner.
- §1582(b) governs public access to records. It allows public access after notice publication or, where publication is not required, one year after delivery. Under [§1531, SCO compilation p. 27](https://www.sco.ca.gov/Files-UPD/guide_upd_updlaw.pdf#page=27), the Controller publishes notice after transfer as provided by that section. Procovery's pilot requires affirmative, dated publication evidence even where the statutory alternative might apply. The archive timestamp, a general search page and a holder's pre-transfer letter cannot establish publication for a listing.
- [SCO Investigator Handbook and Forms](https://www.sco.ca.gov/upd_form_investigator.html), the [handbook](https://www.sco.ca.gov/Files-UPD/guide_investigator_handbook.pdf), and the [Standard Investigator Agreement](https://www.sco.ca.gov/Files-UPD/form_investigator_agreement.pdf) confirm the official form and disclosure workflow. The 12 months run from the claimant's signature date under the SCO form. [SCO consumer guidance](https://www.sco.ca.gov/upd_investigator_about.html) confirms the all-in fee and free direct claim route.
- [SCO investigator filing FAQ](https://www.sco.ca.gov/upd_faq_investigator_claim_about_q08.html) says an investigator can initiate online and must mail the package, citing original signatures. Verify the official route and acceptable signatures for an owner-filed case involving a paid investigator before enabling e-signature.

## Data use and outreach

The [SCO bulk download page](https://www.sco.ca.gov/upd_download_property_records.html) expressly describes downloading, sorting, and conducting outreach to people and businesses who may be unaware of their property. The [SCO privacy policy](https://www.sco.ca.gov/eo_privacy.html) generally permits reuse of its public-domain website information as allowed by law and excepts pictures and official symbols. The investigator materials recognize fee-based recovery under §1582. Together these sources support the limited purpose of identifying a listing and contacting a consenting claimant about it, subject to applicable law. The materials reviewed did not establish a blanket commercial data license or resolve bulk solicitation, redistribution, enrichment, resale, or automation. This milestone uses one authorized claimant and manual SCO verification.

## Open questions before live use

- What date-bearing evidence will SCO accept for §1531 notice tied to the exact property ID? Will official written confirmation or a publication by another medium be needed if the listing page lacks a date?
- Is any commercially conditioned use of the bulk source or specific third-party contact evidence subject to additional terms? What privacy, retention, deletion, and email solicitation rules apply to Procovery's planned storage and messages?
- What business registrations, local licenses, or other requirements apply to the operator and this California service?
- Which original signatures, electronic signatures, and notarization are accepted for the chosen owner-filed route? Does using the investigator form affect the route or paperwork when the owner submits directly?
- How does the 12-month term affect compensation if the owner files within the term but receives payment after expiry?

## Gate 0 implementation

On the authenticated local Claim Assistant, the operator must verify the publication date, the official evidence source, its match to the particular listing, and current post-transfer SCO possession. The local case stores the date, source and verification timestamp. Existing and new cases without evidence display `unknown`. No case values were verified live in this gate. The supported evidence input is a dated, official SCO URL without query parameters or personal details. If the evidence cannot be represented that way, leave the case blocked and resolve the evidence source first.

The case's draft, outreach milestone and agreement preparation check publication on the server. The separate business reply workflow also requires an explicit link to an active business case with recorded publication evidence. Existing threads without that link cannot prepare, retrieve, or record sending a draft. Synthetic-only fixtures are isolated. The existing reply copy remains unchanged pending Gate 2. The guarded agreement preparation uses the official form and a local completion sheet. Fields containing private data are completed outside the app.

## Phase 4 attorney packet (draft; not reviewed or sent)
See ATTORNEY-PACKET.md for postal-business solicitation and inbound individual acquisition questions. No new legal conclusions or approved channel. All expenses and acquisition estimates hypothetical; no new attorney engagement, registration, advertisements or outreach. Existing publication, possession, consent, authority, fee and privacy gates unchanged.
