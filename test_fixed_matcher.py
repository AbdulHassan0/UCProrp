import json,subprocess,sys,tempfile,unittest
from pathlib import Path
from business_archive_match import test_fixture_run,scan
class FixedMatcherTests(unittest.TestCase):
    def test_end_to_end_closed_gate(self):
        result=test_fixture_run()
        self.assertEqual(result["label"],"TEST")
        self.assertEqual(result["rows_scanned"],9)
        self.assertEqual(result["roster_count"],4)
        self.assertEqual(result["conflicts_excluded"],1)
        self.assertEqual([r["id"] for r in result["claims"]],["1","3","2","5","4"])
        self.assertEqual(result["owner_contact_records_exported"],0)
        self.assertTrue(all(r["name"].startswith("TEST Owner ") for r in result["claims"]))
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/"TEST-output.json"
            command=[sys.executable,"business_archive_match.py","--test-fixtures","--output",str(dest),"--confirm-private"]
            subprocess.run(command,check=True,capture_output=True)
            self.assertEqual(json.loads(dest.read_text()),result)
            self.assertNotEqual(subprocess.run(command,capture_output=True).returncode,0)
            self.assertNotEqual(subprocess.run(command+["TEST-other.zip","TEST-other.json"],capture_output=True).returncode,0)
        with self.assertRaisesRegex(ValueError,"Real-data gate CLOSED"):scan("TEST-nonexistent.zip",[])
