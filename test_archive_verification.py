import json,unittest
from unittest.mock import patch
from urllib.error import HTTPError
from archive_verification import safe_failure,verify,main
from california_source import column
class ArchiveLogTests(unittest.TestCase):
    def decode(self,e):
        prefix="Archive verification failed: "
        line=safe_failure(e)
        self.assertTrue(line.startswith(prefix))
        self.assertEqual(len(line.splitlines()),1)
        d=json.loads(line[len(prefix):])
        self.assertEqual(set(d),{"exception_type","function","file","line","message"})
        return d
    def test_fixed_diagnostic_location(self):
        try:column([],None,{"TEST"})
        except ValueError as exc:
            d=self.decode(exc)
            self.assertEqual(d["exception_type"],"ValueError")
            self.assertEqual(d["function"],"column")
            self.assertEqual(d["file"],"california_source.py")
            self.assertGreater(d["line"],0)
            self.assertEqual(d["message"],"Missing or ambiguous required column; supply explicit mapping")
        else:self.fail("Expected fixed TEST error")
    def test_dynamic_values_never_logged(self):
        canary="TEST PRIVATE ROW "+chr(64)+" fixture\nSECRET"
        for exc in (ValueError(canary),ValueError("Missing or ambiguous required column; supply explicit mapping "+canary),KeyError(canary),HTTPError("https://example.com/"+canary,400,canary,{},None)):
            try:raise exc
            except Exception as caught:
                d=self.decode(caught)
                self.assertNotIn(canary,safe_failure(caught))
                self.assertNotIn("PRIVATE ROW",safe_failure(caught))
                self.assertEqual(d["file"],"unknown")
                self.assertEqual(d["line"],0)
    def test_gate_prevents_download(self):
        with patch("archive_verification.download_and_summarize") as download:
            with self.assertRaises(SystemExit) as ctx:main()
            download.assert_not_called()
            d=json.loads(str(ctx.exception).split(": ",1)[1])
            self.assertEqual(d["exception_type"],"ValueError")
            self.assertEqual(d["file"],"hygiene_gate.py")
            self.assertGreater(d["line"],0)
    def test_synthetic_failure_in_verify(self):
        # Isolated offline callable; never invoke official downloader.
        def fail():raise ValueError("TEST arbitrary row content")
        with patch("archive_verification.require_operational_data"):
            try:verify(fail)
            except ValueError as exc:
                d=self.decode(exc)
                self.assertEqual(d["function"],"verify")
                self.assertEqual(d["file"],"archive_verification.py")
                self.assertEqual(d["message"],"Unrecognized exception message suppressed")
            else:self.fail("Expected TEST failure")
