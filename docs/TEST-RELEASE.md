# TEST release and post-deployment check
Owner approved the reviewed public TEST deployment on 2026-12-11. This record does not open A-02/A-03/A-04/A-08 or production activation. The approved integrated release commit is a31cba636e1b113c552a553f00e90d19aa861de0; both post-merge application and hygiene CI completed successfully (284 application tests, all six jobs). Final candidate Pages validation run 48800799791 passed, including the ten-file allowlist, zero PII-pattern/secret findings and twenty desktop/mobile TEST route checks. Actual hosted deployment has not been performed by this record.
 
## Manual release
1. Open https://github.com/AbdulHassan0/UCProrp/actions/workflows/pages.yml and choose Run workflow.
2. Choose main; confirm the current commit and exact-head green checks. Keep the manual-only trigger, and do not edit the workflow or set secrets. Select confirm_root_unchanged only for the reviewed retained root and TEST Claim Assistant.
3. Click Run workflow once. Both prepare and deploy must succeed. If a check fails, do not override it. The pinned artifact is 16524897756 from run 48791406715, with expiration 2027-03-11; do not substitute an unreviewed build.
4. After success, run the verifier from this reviewed code, not from a public upload:
   `python verify_deployed_pages.py --confirm-deployed --browser`
   Install Playwright/Chromium locally if needed; do not install packages in an environment containing real owner files.
5. The verifier reads only the nine approved served files and two directory aliases at the expected project Pages URL; it refuses redirects, non-200, modified bytes and oversized responses. It writes only verified public bytes to an automatically removed temporary directory, checks manifest and privacy patterns, then optionally runs the existing isolated loopback browser test. No real data, credentials, network outside the fixed Pages URL, or body logging. The .nojekyll build marker is reconstructed locally, not claimed as served. No assertion about live headers, undiscoverable extra hosted files or historic copies is made. Do not run the live fetch in CI.
6. Separately inspect the actual deployed site in an isolated browser at https://abdulhassan0.github.io/UCProrp/ and /phase2/. Confirm the ten route banners and browser Network panel (no external automatic requests), no file import of real data and no unexpected content; do not upload records. Record only deployment run URL, exact commit and pass/fail. If mismatch, stop, disable the affected publication through owner-approved remediation; never publish an unreviewed rollback.

## Still blocked
Historical classification and residual resolution, lawful source/roster permission, verified private environment, real matcher enablement and any real outreach or aggregate export require their actual evidence and scoped authorization. Approval alone is not a completed audit. See FIRST-REAL-RUN.md. No real archive or real records in CI, GitHub, chat or hosted workspace.

## Pending PR #13 (not yet approved for deployment)
The previously reviewed main release remains the rollback reference. If the owner later merges #13 after its exact-head checks, use its newer manifest pin (run 48989671353, artifact 16622659527, expires 2027-03-12) and revised root assistant hash instead. Confirm final main CI and the manual deployment approval again; this candidate has not been deployed. Do not use the old pin with the revised UI. The separate local reader remains excluded from Pages.
