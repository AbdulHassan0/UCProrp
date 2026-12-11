"""Owner-run, read-only public Pages verification. No deploy, credentials or real-data access.
Run only after the approved manual Pages deployment. Unit tests never use the network.
"""
import argparse
import hashlib
import tempfile
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler
from build_safe_pages import ROOT_BLOBS, PREVIEW_SHA256, git_blob, verify_layout, scan

SITE = "https://abdulhassan0.github.io/UCProrp/"
MAX_BYTES = 8 * 1024 * 1024
TIMEOUT = 15

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("Redirect refused")

def fetch_public(path):
    # The caller may only request exact reviewed paths or their directory aliases.
    allowed = (set(ROOT_BLOBS) - {".nojekyll"}) | {
        "phase2/" + name for name in PREVIEW_SHA256
    } | {"", "phase2/"}
    if path not in allowed:
        raise ValueError("Unapproved public path")
    url = SITE + path
    try:
        opener = build_opener(ProxyHandler({}), NoRedirect())
        request = Request(url, headers={"Accept-Encoding": "identity", "Cache-Control": "no-cache"})
        with opener.open(request, timeout=TIMEOUT) as response:
            if response.status != 200 or response.geturl() != url:
                raise ValueError("Unexpected response")
            if response.headers.get("Content-Encoding", "identity").lower() != "identity":
                raise ValueError("Unexpected encoding")
            raw = response.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise ValueError("Response exceeds limit")
            return raw
    except Exception:
        # No raw body, exception detail, headers or potentially identifying values.
        raise ValueError("Public HTTP verification failed: " + (path or "/")) from None

def verify_remote(dest, fetch=fetch_public):
    """Verify exact bytes before writing any response to the local temporary mirror."""
    if dest.exists() or dest.is_symlink():
        raise ValueError("Destination must be new")
    verified = {}
    for name, digest in ROOT_BLOBS.items():
        # .nojekyll is a build marker, not a guaranteed served HTTP resource.
        raw = b"" if name == ".nojekyll" else fetch(name)
        if git_blob(raw) != digest:
            raise ValueError("Pinned root mismatch: " + name)
        verified[name] = raw
    for name, digest in PREVIEW_SHA256.items():
        path = "phase2/" + name
        raw = fetch(path)
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("Pinned TEST mismatch: " + path)
        verified[path] = raw
    for alias, target in (("", "index.html"), ("phase2/", "phase2/index.html")):
        if fetch(alias) != verified[target]:
            raise ValueError("Directory alias mismatch: " + (alias or "/"))
    dest.mkdir()
    (dest / "phase2").mkdir()
    for name, raw in verified.items():
        (dest / name).write_bytes(raw)
    verify_layout(dest)
    print("Public HTTP: nine served files and two directory aliases match exact reviewed bytes")
    print("Build marker .nojekyll reconstructed locally; not verified over HTTP")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--confirm-deployed", action="store_true", required=True)
    p.add_argument("--browser", action="store_true", help="Run existing loopback-only browser checks on verified bytes")
    args = p.parse_args()
    try:
        with tempfile.TemporaryDirectory(prefix="procovery-verified-") as folder:
            dest = Path(folder) / "site"
            verify_remote(dest)
            scan(dest)
            if args.browser:
                from pages_safety_browser import check
                check(dest)
                print("Verified hosted bytes: local browser checks passed; live browser headers not assessed")
            else:
                print("Browser verification not requested")
    except Exception as exc:
        # Only internal, fixed-path ValueError messages from our own preflight are safe;
        # all other exception details, including browser errors, are withheld.
        print("STOP: post-deploy verification failed; no response bodies logged")
        raise SystemExit(1) from None

if __name__ == "__main__":
    main()
