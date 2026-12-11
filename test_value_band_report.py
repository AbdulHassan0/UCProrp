import json,tempfile,unittest
from pathlib import Path
from value_band_report import check,generate,parse_bands
class ValueBandTests(unittest.TestCase):
    def test_committed_report_and_homepage(self):
        check(".","index.html","california-value-bands.json")
        r=json.loads(Path("california-value-bands.json").read_text())
        self.assertEqual(len(r["bands"]),8)
        self.assertEqual(r["display_band_count"],3364790)
        self.assertEqual(r["aggregate_cash_cents"],954985791535)
        self.assertEqual(r["rounding_difference_cents"],65)
        self.assertIn("not an independently recomputed",r["provenance"])
    def test_changed_band_same_total_rejected(self):
        html=Path("index.html").read_text().replace("1,574,226 properties","1,574,227 properties",1).replace("1,478,127 properties","1,478,126 properties",1)
        self.assertEqual(sum(x["count"] for x in parse_bands(html)),3364790)
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"index.html";p.write_text(html)
            with self.assertRaisesRegex(ValueError,"Homepage value bands differ"):check(".",p,"california-value-bands.json")
    def test_missing_band_rejected(self):
        with self.assertRaises(ValueError):parse_bands('<div id="caBands"></div>')
