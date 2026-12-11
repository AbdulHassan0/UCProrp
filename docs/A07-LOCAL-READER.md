# A-07 private local reader — owner runbook

A-07 permits rendering only from a local file or literal localhost, never a hosted site. It does not authorize acquiring real data, running the real matcher, exports, outreach, filing or activation. A-08 is NOT APPROVED (unselected template); no aggregate export or calibration transfer. Do not change the gates. This is separate from the public TEST workspace.

## Locate and open
Reader: `local_reviewed_reader.html` at the root of the reviewed PR #10 checkout (`procovery-sprint5`); after owner merge, use the reviewed main revision. It is a self-contained HTML file, not the Pages bundle. Obtain the code only (no data) at the reviewed commit. Verify the file against the reviewed Git blob before copying it to an encrypted, access-controlled, non-synced local directory outside every repository. Example Windows location: `C:\ProcoveryPrivate\local_reviewed_reader.html`; on Linux/macOS use a similarly protected absolute path. The example is not a required directory or a real record.

1. Create a fresh disposable Chrome/Chromium profile. Do not sign in; disable sync, all extensions, password/autofill, cloud clipboard, translation, enhanced cloud spellcheck, browser crash/diagnostic upload and remote debugging. No shared machine, screen recording, screenshots, clipboard copy, browser assistant, cloud backup or developer tools with real data. Use disk encryption, restrictive directory permissions and no network-share path. Check the profile has no extensions at all; if enterprise policies prevent isolation, stop.
2. Disconnect network (including VPN) before opening the reader. Do not launch with web-security-disabled flags. In that profile press Ctrl+O (Cmd+O on macOS), select the copied HTML, and verify the address starts with `file:///`, e.g. `file:///C:/ProcoveryPrivate/local_reviewed_reader.html`. No HTTPS site, no Pages, no file-share URL, no localhost server required. The implemented origin check also permits literal localhost, but this runbook uses file only. No need to grant file access to extensions.
3. Verify the title Procovery · private local reader, enabled Reviewed matcher JSON file chooser, status No records loaded, and disabled Clear data. With the network disconnected, choose the privately generated matcher JSON from the file picker, not a URL. Never drag it into the public workspace. The persistent yellow REAL DATA LOADED, LOCAL ONLY banner must appear when a valid reviewed envelope is loaded; if not, stop and clear. A standard labeled TEST file is deliberately refused here (see rehearsal).
4. Leads lists exact normalized organization/city/state groups, listed cash and Held status, 25 groups/page. Previous/Next navigate pages. Click a group for Case: organization, city/state, size, grouped cash, property ID/type/cash, entity evidence URL as plain text, size evidence and review date. Five contact stages: entity review, authority not established, channels abstain, verification review, routing blocked. Leads returns to list; Case returns to selected group. All are held. No current entitlement, consent, eligibility, EV, rank tier or verified contact is inferred. Do not follow evidence URLs from this offline session.
5. Click Clear data; confirm banner, list, case, navigation and file selection disappear; status No records loaded. The page clears data and invalidates pending reads on pagehide, and clears on persisted pageshow. Close the tab and the entire disposable profile/browser, then delete the profile and its local caches/history/download history using the OS. Check for unintended copies; delete them using approved local retention policy. Clear is a logical memory/DOM reset, not secure erasure of RAM, swap, crash dumps, OS recent-file history or the source JSON. Keep required source files only in encrypted private storage; use approved disposal/key-destruction policy for expired copies. Never rely on browser private mode alone.

## Refusal behavior
Hosted origins, other loopback names/IPs and nonlocal schemes are refused. Exact reviewed business envelope/version/source, zero contact records, exact property fields, unique numeric IDs, valid cash/size/evidence/date, no pending/paid/multiple-owner/shares, score 10, consistent group evidence, maximum 10,000 claims and 10 MiB file. Unknown fields, standard labeled TEST output, malformed JSON, invalid schema and duplicate property IDs fail closed with a generic message; prior data is cleared. No network APIs, export controls, storage APIs or record logging in reader; CSP denies network connections and external resources. Validation is structural, not a legal or evidence-authenticity check. It does not independently verify freshness of a loaded review or publication. Stop if the browser behaves differently.

## Offline TEST rehearsal (before any real use)
From the reviewed code checkout, with Python installed, create a fresh disposable output directory outside the repo. The matcher TEST path only uses its fixed fixtures. Replace the example output path with a new path in that directory; exclusive creation refuses an existing file.

```bash
python business_archive_match.py --test-fixtures --output /path/to/private-rehearsal/TEST-reviewed-matches.json --confirm-private
```

Expected: 9 rows, 5 score-10 properties, 1 conflict held; four organization groups. This file is TEST-labeled and must be accepted only by the public TEST workspace, **refused** by the private reader (Invalid reviewed matcher JSON; no records retained). Follow the exact file-opening steps above to test rejection. Do not strip labels from arbitrary files.

Positive rehearsal uses only the fixed TEST fixture output and constructs the reviewed envelope in memory (changes envelope metadata only). Run the existing browser regression from the checkout after installing Playwright and Chromium in a TEST-only environment, before disconnecting network:
```bash
python -m pip install playwright
python -m playwright install chromium
python local_reader_browser.py
```
It exercises direct file navigation, a disk TEST file rejection, synthetic envelope acceptance (four Held groups), Case/Leads, Clear data, invalid input, pagehide, localhost and hosted refusal; checks zero post-load requests, console messages, page errors, cookies and usable browser storage. No screenshots, non-TEST records, real files or exports. The synthetic envelope banner is intentional and not evidence of a real run. Browser/profile OS-level hardening is an owner checklist, not certified by automated tests.

See FIRST-REAL-RUN.md for gated owner prerequisites. No real-data testing or publication is authorized.
