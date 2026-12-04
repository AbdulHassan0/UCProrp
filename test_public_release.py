import tempfile,unittest,sqlite3,os,shutil
from pathlib import Path
from pilot_store import PilotStore
from backup_local import copy_database
from public_release import build,PUBLIC_FILES
ROOT=Path(__file__).resolve().parent

class ReleaseTests(unittest.TestCase):
    def test_public_allowlist(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/"site"
            result=build(ROOT,dest)
            self.assertEqual(set(p.name for p in dest.iterdir()),set(PUBLIC_FILES)|{".nojekyll"})
            self.assertEqual(result["unique_properties"],3364790)
            self.assertEqual(result["cash_cents"],954985791535)
            with self.assertRaises(FileExistsError):build(ROOT,dest)
    def test_public_rejects_tampering(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"src";root.mkdir()
            for name in (*PUBLIC_FILES,"california-readiness.json","california-readiness-v2.json"):shutil.copyfile(ROOT/name,root/name)
            p=root/"index.html";p.write_text(p.read_text().replace('data-count="2697691"','data-count="2697692"'),encoding="utf-8")
            with self.assertRaises(ValueError):build(root,Path(tmp)/"site")
            self.assertFalse((Path(tmp)/"site").exists())
    def test_public_rejects_private_api(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"src";root.mkdir()
            for name in (*PUBLIC_FILES,"california-readiness.json","california-readiness-v2.json"):shutil.copyfile(ROOT/name,root/name)
            p=root/"california-claim.html";p.write_text(p.read_text()+'<script>fetch("/api/owners")</script>',encoding="utf-8")
            with self.assertRaises(ValueError):build(root,Path(tmp)/"site")
    def test_v2_rejects_tampering(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"src";root.mkdir()
            for name in (*PUBLIC_FILES,"california-readiness.json","california-readiness-v2.json"):shutil.copyfile(ROOT/name,root/name)
            p=root/"recovery-score.html";p.write_text(p.read_text().replace('data-count="1173694"','data-count="1173695"'),encoding="utf-8")
            with self.assertRaises(ValueError):build(root,Path(tmp)/"site")
    def test_backup_and_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/"original.sqlite3";backup=root/"backup.sqlite3";restored=root/"restored.sqlite3"
            store=PilotStore(source);store.add("DEMO-100","Demo Backup LLC","Houston",800000)
            copy_database(source,backup);copy_database(backup,restored)
            self.assertEqual(PilotStore(restored).snapshot(),store.snapshot())
            if os.name=="posix":self.assertEqual(backup.stat().st_mode&0o777,0o600)
            with self.assertRaises(FileExistsError):copy_database(source,backup)
    def test_backup_rejects_non_database(self):
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/"bad.sqlite3";source.write_text("not sqlite")
            dest=Path(tmp)/"backup.sqlite3"
            with self.assertRaises((ValueError,sqlite3.Error)):copy_database(source,dest)
            self.assertFalse(dest.exists())

if __name__=="__main__":unittest.main()
