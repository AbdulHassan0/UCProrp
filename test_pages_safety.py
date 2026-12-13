import hashlib,re,tempfile,unittest
from pathlib import Path
from build_safe_pages import assemble,verify_layout,scan_bytes,git_blob,OFFICIAL_STATE_PHONES,ROOT_BLOBS,PREVIEW_SHA256,ROUTES
class PagesSafetyTests(unittest.TestCase):
    def test_manual_only_trigger_and_guard(self):
        s=Path(".github/workflows/pages.yml").read_text()
        block=re.search(r"^on:\n([\s\S]*?)(?=^\S)",s,re.M).group(1)
        self.assertEqual(re.findall(r"^  ([A-Za-z_]+):",block,re.M),["workflow_dispatch"])
        self.assertIn("github.ref == 'refs/heads/main'",s)
        self.assertIn("confirm_root_unchanged",s)
        self.assertIn("include-hidden-files: true",s)
        self.assertIn("needs: prepare",s)
        self.assertIn("uses: ./.github/actions/prepare-safe-pages",s)
    def test_exact_unchanged_root_and_phase2(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"root";root.mkdir()
            uploaded=Path(tmp)/"upload";(uploaded/"phase2").mkdir(parents=True)
            old=b"TEST root fixture";preview=b"TEST phase2 fixture"
            (root/"index.html").write_bytes(old);(uploaded/"phase2/index.html").write_bytes(preview)
            rb={"index.html":git_blob(old),".nojekyll":git_blob(b"")}
            pb={"index.html":hashlib.sha256(preview).hexdigest()}
            dest=Path(tmp)/"out"
            self.assertEqual(assemble(root,uploaded,dest,rb,pb),[".nojekyll","index.html","phase2/index.html"])
            self.assertEqual((dest/"index.html").read_bytes(),old)
            self.assertEqual((dest/"phase2/index.html").read_bytes(),preview)
            (dest/"index.html").unlink()
            with self.assertRaises(ValueError):verify_layout(dest,rb,pb)
            (dest/"index.html").write_bytes(b"modified")
            with self.assertRaises(ValueError):verify_layout(dest,rb,pb)
            (dest/"index.html").write_bytes(old);(dest/"extra").touch()
            with self.assertRaises(ValueError):verify_layout(dest,rb,pb)
            (uploaded/"phase2/extra").touch()
            with self.assertRaises(ValueError):assemble(root,uploaded,Path(tmp)/"bad",rb,pb)
    def test_hash_and_symlink_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"root";root.mkdir()
            (root/"index.html").write_bytes(b"TEST")
            uploaded=Path(tmp)/"upload";(uploaded/"phase2").mkdir(parents=True)
            (uploaded/"phase2/index.html").write_bytes(b"wrong")
            rb={"index.html":git_blob(b"TEST")}
            pb={"index.html":hashlib.sha256(b"expected").hexdigest()}
            with self.assertRaises(ValueError):assemble(root,uploaded,Path(tmp)/"bad",rb,pb)
            (uploaded/"phase2/index.html").unlink()
            (uploaded/"phase2/index.html").symlink_to(root/"index.html")
            with self.assertRaises(ValueError):assemble(root,uploaded,Path(tmp)/"bad",rb,pb)
    def test_reviewed_assistant_and_no_phone_exemptions(self):
        raw=Path('claim-assistant.html').read_bytes()
        self.assertEqual(git_blob(raw),ROOT_BLOBS['claim-assistant.html'])
        self.assertEqual(OFFICIAL_STATE_PHONES,{})
        self.assertEqual(scan_bytes('claim-assistant.html',raw),{})
        self.assertIn(b'TEST DATA - NOT REAL OWNERS - NO ACTIVITY OCCURS',raw)
        self.assertNotIn(b'file.arrayBuffer(',raw)
        self.assertIn(b'href="phase2/#case"',raw)
        self.assertNotIn(b'legacyExamples',raw)
        self.assertNotIn(b'TEST-EX-',raw)
        self.assertNotIn(b'type="file"',raw)
        self.assertNotIn(b'city of oakland',raw.lower())
        self.assertIn(b'No real matches loaded',raw)
    def test_patterns_and_external_resources(self):
        self.assertEqual(scan_bytes("index.html",b'<a href="https://example.com/">External link</a>'),{})
        self.assertIn("external_html_resource",scan_bytes("index.html",b'<img src="https://example.com/a.png">'))
        self.assertIn("network_interface",scan_bytes("test.js",b'fetch("https://example.com/")'))
        self.assertIn("external_css_resource",scan_bytes("test.css",b'@import "https://example.com/a.css";'))
        self.assertIn("email",scan_bytes("test.js",b"role"+b"@"+b"example.com"))
        self.assertIn("phone",scan_bytes("test.js",b"202"+b"-555-"+b"0100"))
        self.assertIn("ssn_tin",scan_bytes("test.js",b"000"+b"-00-"+b"0000"))
        field=b"owner_"+b"name:"
        self.assertEqual(scan_bytes("test.js",field+b'"TEST Owner 0001"'),{})
        self.assertIn("structured_name",scan_bytes("test.js",field+b'"TEST Owner invalid"'))
        self.assertIn("legacy_case_name",scan_bytes("test.js",b'{na'+b'me:"TEST Legacy",id:"TEST"}'))

    def test_sprint5_manifest_and_manual_path(self):
        self.assertEqual(set(PREVIEW_SHA256),{"index.html","data.js","sprint5.css","sprint5.js"})
        self.assertTrue(all(re.fullmatch(r"[0-9a-f]{64}",v) for v in PREVIEW_SHA256.values()))
        self.assertEqual(len(ROUTES),10)
        action=Path(".github/actions/prepare-safe-pages/action.yml").read_text()
        self.assertIn("run-id: '48989671353'",action)
        self.assertIn("name: TEST-sprint5-static-preview",action)
        self.assertIn("Blocking PII and external-resource scan",action)
        self.assertIn("Blocking Gitleaks scan",action)
