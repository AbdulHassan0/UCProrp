"""Network-free TEST coverage for the public release verifier."""
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import verify_deployed_pages as v
from build_safe_pages import git_blob

class TestDeployedPages(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dest = Path(self.tmp.name) / "site"
        self.files = {"index.html": b"TEST root", "phase2/index.html": b"TEST preview"}
        self.root = {"index.html": git_blob(self.files["index.html"]), ".nojekyll": git_blob(b"")}
        self.preview = {"index.html": hashlib.sha256(self.files["phase2/index.html"]).hexdigest()}
        self.files[""] = self.files["index.html"]
        self.files["phase2/"] = self.files["phase2/index.html"]
        for obj, attr, value in ((v, "ROOT_BLOBS", self.root), (v, "PREVIEW_SHA256", self.preview),
                                 (v, "verify_layout", lambda dest: None)):
            p = patch.object(obj, attr, value)
            p.start()
            self.addCleanup(p.stop)
    def fetch(self, path):
        return self.files[path]
    def test_exact_files_and_aliases(self):
        v.verify_remote(self.dest, fetch=self.fetch)
        self.assertEqual((self.dest / "phase2/index.html").read_bytes(), b"TEST preview")
        self.assertEqual((self.dest / ".nojekyll").read_bytes(), b"")
    def test_modified_root_refused_before_write(self):
        self.files["index.html"] = b"TEST wrong"
        with self.assertRaisesRegex(ValueError, "Pinned root mismatch"):
            v.verify_remote(self.dest, fetch=self.fetch)
        self.assertFalse(self.dest.exists())
    def test_modified_preview_refused_before_write(self):
        self.files["phase2/index.html"] = b"TEST wrong"
        with self.assertRaisesRegex(ValueError, "Pinned TEST mismatch"):
            v.verify_remote(self.dest, fetch=self.fetch)
        self.assertFalse(self.dest.exists())
    def test_alias_mismatch_refused_before_write(self):
        self.files["phase2/"] = b"TEST wrong"
        with self.assertRaisesRegex(ValueError, "Directory alias mismatch"):
            v.verify_remote(self.dest, fetch=self.fetch)
        self.assertFalse(self.dest.exists())
    def test_missing_response_refused_before_write(self):
        del self.files["phase2/index.html"]
        with self.assertRaises(KeyError):
            v.verify_remote(self.dest, fetch=self.fetch)
        self.assertFalse(self.dest.exists())
    def test_existing_destination_refused(self):
        self.dest.mkdir()
        with self.assertRaisesRegex(ValueError, "Destination must be new"):
            v.verify_remote(self.dest, fetch=self.fetch)
    def test_unapproved_url_not_requested(self):
        with patch.object(v, "build_opener") as opener:
            with self.assertRaisesRegex(ValueError, "Unapproved public path"):
                v.fetch_public("https://example.com/")
            opener.assert_not_called()
    def test_redirect_handler_refuses(self):
        with self.assertRaisesRegex(ValueError, "Redirect refused"):
            v.NoRedirect().redirect_request(None, None, 302, "", {}, "https://example.com/")
    def test_fetch_error_does_not_echo_raw_details(self):
        with patch.object(v, "build_opener", side_effect=OSError("TEST private details")):
            with self.assertRaisesRegex(ValueError, "^Public HTTP verification failed: index.html$"):
                v.fetch_public("index.html")
