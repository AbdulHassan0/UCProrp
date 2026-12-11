import unittest,tempfile,json
from pathlib import Path
from unittest.mock import patch
import hygiene_gate
from business_archive_match import scan
from california_source import summarize,official_archive
from sco_refresh import refresh
from claim_queue import ClaimQueue
class GateTests(unittest.TestCase):
    def test_closed_before_file_or_network(self):
        from recovery_score_v2 import summarize as v2_summarize
        missing=Path("TEST-nonexistent.zip")
        for fn in (lambda:scan(missing,[]),lambda:summarize(missing),lambda:v2_summarize(missing),lambda:refresh(missing,None,missing,b"TEST"),lambda:ClaimQueue.add(None,{})):
            with self.assertRaisesRegex(ValueError,"Real-data gate CLOSED"):fn()
        with patch("california_source.build_opener") as opener:
            with self.assertRaisesRegex(ValueError,"Real-data gate CLOSED"):
                with official_archive():pass
            opener.assert_not_called()
    def test_malformed_missing_or_unapproved(self):
        with tempfile.TemporaryDirectory() as tmp:
            gate=Path(tmp)/"gate.json"
            with patch.object(hygiene_gate,"GATE",gate):
                for data in (None,{},{"schema_version":1,"historical_status":"OPEN","a02_recorded":True,"a03_recorded":False,"review_evidence":"TEST review","production_activation":False}):
                    if data is not None:gate.write_text(json.dumps(data))
                    with self.assertRaisesRegex(ValueError,"CLOSED"):hygiene_gate.require_real_data()

    def test_aggregate_approval_does_not_enable_operational_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            gate=Path(tmp)/"gate.json"
            gate.write_text(json.dumps({"schema_version":1,"historical_status":"OPEN","a02_recorded":True,"a03_recorded":True,"review_evidence":"TEST only","production_activation":False}))
            with patch.object(hygiene_gate,"GATE",gate):
                hygiene_gate.require_real_data()
                with self.assertRaisesRegex(ValueError,"Real operational features disabled"):
                    hygiene_gate.require_operational_data()

    def test_operational_entrypoints_closed_before_access(self):
        from owner_intake import OwnerIntake
        from california_reports import CaliforniaReports
        from research_review import ResearchReview
        from contact_discovery import fetch
        for fn in (lambda:OwnerIntake.add(None,None,None,None,None,None,None,None),lambda:CaliforniaReports.ingest(None,{}),lambda:ResearchReview.ingest(None,{}),lambda:fetch("https://example.org/")):
            with self.assertRaisesRegex(ValueError,"Real-data gate CLOSED"):fn()
