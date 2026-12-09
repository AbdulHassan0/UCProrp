import unittest,tempfile,json
from pathlib import Path
from sprint5_build import build,scan,data
class Sprint5Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.d=data()
    def test_seed_and_model(self):
        self.assertEqual(len(self.d["rows"]),1800)
        self.assertFalse(self.d["production_activation"])
        self.assertTrue(any(r["contact"]["route"]=="abstain" for r in self.d["rows"]))
        self.assertTrue(any(r["contact"]["route"]=="owner_intake" for r in self.d["rows"]))
        self.assertTrue(any(not r["model"]["eligible_for_ranking"] for r in self.d["rows"]))
        self.assertTrue(all("role_mailbox" not in r["contact"] for r in self.d["rows"]))
    def test_bands_and_presets(self):
        self.assertEqual(sum(b["count"] for b in self.d["historical_bands"]),3364790)
        self.assertEqual(self.d["floor_presets_cents"]["small_business"],196594)
    def test_build_and_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/"preview";build(dest)
            with (dest/"data.js").open("a") as f:f.write("role"+chr(64)+"example.com")
            with self.assertRaisesRegex(ValueError,"PII candidate"):scan(dest)
