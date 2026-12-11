import copy,tempfile,unittest
from pathlib import Path
from pilot_store import PilotStore
from california_reports import CaliforniaReports,fixture,validate
class CaliforniaReportTests(unittest.TestCase):
    def setUp(self):
        from unittest.mock import patch
        gate_patch=patch('hygiene_gate.require_operational_data')
        gate_patch.start();self.addCleanup(gate_patch.stop) # disposable synthetic fixtures only
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"pilot.sqlite3"
        self.reports=CaliforniaReports(PilotStore(self.path))
    def tearDown(self):self.tmp.cleanup()
    def test_sample(self):
        r=self.reports.sample()
        self.assertFalse(r["duplicate"])
        self.assertTrue(self.reports.sample()["duplicate"])
        s=self.reports.snapshot()
        self.assertEqual(s["reports"][0]["provenance"],"fixture")
        self.assertFalse(s["live_archive_verified"])
        self.assertEqual(s["real_owner_records"],0)
    def test_confirmation(self):
        with self.assertRaises(ValueError):self.reports.ingest(fixture())
        self.reports.ingest(fixture(),confirmed=True)
        self.assertEqual(self.reports.snapshot()["reports"][0]["provenance"],"operator_confirmed")
    def test_persistent(self):
        r=self.reports.sample()
        second=CaliforniaReports(PilotStore(self.path))
        self.assertEqual(second.snapshot()["reports"][0]["id"],r["report_id"])
    def test_unexpected_records(self):
        report=fixture();report["owners"]=[{"name":"Fictional"}]
        with self.assertRaises(ValueError):validate(report)
    def test_nested_records(self):
        report=fixture();report["bands"][0]["owners"]=[]
        with self.assertRaises(ValueError):validate(report)
    def test_small_group(self):
        report=fixture();report["bands"][1]["count"]=1
        with self.assertRaises(ValueError):validate(report)
    def test_inconsistent_band(self):
        report=fixture();report["bands"][1]["cash_cents"]=1
        with self.assertRaises(ValueError):validate(report)
    def test_suppressed_total(self):
        report=fixture();report["bands"][1].update(count=None,cash_cents=None)
        with self.assertRaises(ValueError):validate(report)
        report.update(unique_properties=None,cash_cents=None)
        self.assertIsNone(validate(report)["cash_cents"])
    def test_inconsistent_total(self):
        report=fixture();report["unique_properties"]+=1
        with self.assertRaises(ValueError):validate(report)
    def test_free_text_discarded(self):
        report=fixture();report["note"]="Private text not retained";report["rows_scanned"]=1234
        clean=validate(report)
        self.assertNotIn("note",clean);self.assertNotIn("rows_scanned",clean)
    def test_source(self):
        report=fixture();report["source"]="https://example.com"
        with self.assertRaises(ValueError):validate(report)
    def test_idempotent_confirmed(self):
        r=fixture();a=self.reports.ingest(r,confirmed=True);b=self.reports.ingest(r,confirmed=True)
        self.assertTrue(b["duplicate"]);self.assertEqual(a["report_id"],b["report_id"])
if __name__=="__main__":unittest.main()
