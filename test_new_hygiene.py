"""Disposable TEST Git histories; no real identifiers."""
import contextlib, io, subprocess, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from scripts import repo_hygiene as h
class NewHygieneTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.git("init","-q")
        self.git("config","user.name","TEST")
        self.git("config","user.email","test"+"@"+"example.com")
        # Detector-shaped fictional label with no real name/identity.
        self.fake='owner_'+'name: "UNCLASSIFIED_TEST_CANARY"'
        (self.root/"fixture.txt").write_text(self.fake+"\n")
        self.base=self.commit()
        self.patch=patch.object(h,"git",self.git);self.patch.start();self.addCleanup(self.patch.stop)
    def git(self,*args):
        return subprocess.run(["git",*args],cwd=self.root,check=True,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL).stdout
    def commit(self,msg="TEST change"):
        self.git("add","-A");self.git("commit","-qm",msg)
        return self.git("rev-parse","HEAD").decode().strip()
    def scan(self,head):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            rc=h.audit_new(self.base,head)
        return rc,out.getvalue()
    def test_unchanged_history_and_reserved(self):
        (self.root/"fixture.txt").write_text(self.fake+"\n"+"test"+"@"+"example.com\n")
        rc,log=self.scan(self.commit())
        self.assertEqual(rc,0);self.assertIn("new_unclassified_total=0",log)
        self.assertIn("historical_gate=PENDING_A02_NOT_EVALUATED",log)
    def test_added_then_removed_detected(self):
        (self.root/"fixture.txt").write_text(self.fake+"\n"+self.fake+"\n");self.commit()
        (self.root/"fixture.txt").write_text(self.fake+"\n");head=self.commit()
        rc,log=self.scan(head);self.assertEqual(rc,1)
        self.assertIn("new_name_candidates=1",log);self.assertNotIn(self.fake,log)
    def test_copied_candidate_and_private_path(self):
        (self.root/"copy.txt").write_text(self.fake)
        (self.root/"private").mkdir();(self.root/"private"/"TEST.txt").write_text("TEST")
        rc,log=self.scan(self.commit())
        self.assertEqual(rc,1);self.assertIn("new_name_candidates=1",log);self.assertIn("new_private_path_candidates=1",log)
    def test_commit_message_and_invalid_range(self):
        (self.root/"ok.txt").write_text("TEST")
        rc,log=self.scan(self.commit(self.fake))
        self.assertEqual(rc,1);self.assertNotIn(self.fake,log)
        with self.assertRaises(ValueError):h.audit_new("bad",self.base)

    def test_current_tree_does_not_ignore_historical_candidate(self):
        with patch.object(h,"ANCHOR",self.base),contextlib.redirect_stdout(io.StringIO()) as out:
            rc=h.audit_tree(self.base)
        self.assertEqual(rc,1)
        self.assertIn("current_tree_name_candidates=1",out.getvalue())
        self.assertNotIn(self.fake,out.getvalue())
    def test_current_tree_clean_after_candidate_removed(self):
        (self.root/"fixture.txt").write_text("TEST clean")
        head=self.commit()
        with patch.object(h,"ANCHOR",self.base),contextlib.redirect_stdout(io.StringIO()) as out:
            rc=h.audit_tree(head)
        self.assertEqual(rc,0)
        self.assertIn("current_tree_unclassified_total=0",out.getvalue())

    def test_numbered_test_name_and_reserved_domains(self):
        for name in (b"TEST Owner 0001",b"TEST Owner 9999"):
            self.assertEqual(list(h.candidates(b'owner_'+b'name: "'+name+b'"')),[])
        for name in (b"TEST Owner 1",b"TEST Owner 00001",b"TEST Owner 1234 suffix",b"TEST Owner OTHER"):
            self.assertIsNone(list(h.candidates(b'owner_'+b'name: "'+name+b'"'))[0][2])
        for domain in (b"example.com",b"fixture.test"):
            self.assertEqual(list(h.candidates(b"role"+b"@"+domain))[0][2],"reserved_documentation_domain")
        self.assertIsNone(list(h.candidates(b"role"+b"@"+b"example.com.invalid-domain"))[0][2])

    def test_exact_generated_name_expression_only(self):
        prefix=b"company:"+b"'TEST Owner '"
        self.assertEqual(list(h.candidates(prefix+b"+String(n).padStart(4,'0'),city:")),[])
        for suffix in (b"+other,city:",b"+String(n).padStart(5,'0'),city:",b"",b"+String(n).padStart(4,'0'),other:"):
            self.assertIsNone(list(h.candidates(prefix+suffix))[0][2])

    def test_detector_source_concatenation_is_not_a_name(self):
        line=b'prefix=b"com'+b'pany:"+b"'+b"'TEST Owner '\""
        self.assertEqual(list(h.candidates(line)),[])
        for x in (line+b" + other",line.replace(b"prefix",b"other"),line.replace(b"Owner",b"Other")):
            self.assertIsNone(list(h.candidates(x))[0][2])
