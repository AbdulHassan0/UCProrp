import unittest,tempfile,json
from pathlib import Path
from sprint5_build import build,scan,data
from recovery_score_v3 import cfg_load
from screening_floors import screening_floors
from business_archive_match import test_fixture_run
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
        self.assertEqual(self.d["floor_presets_cents"],{r["segment"]:r["base_floor_cents"] for r in screening_floors()["ranges"] if r["base_floor_cents"] is not None})
    def test_build_and_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/"preview";build(dest)
            with (dest/"data.js").open("a") as f:f.write("role"+chr(64)+"example.com")
            with self.assertRaisesRegex(ValueError,"PII candidate"):scan(dest)

    def test_canonical_assumptions_and_docs(self):
        c=cfg_load()
        self.assertEqual(self.d["assumptions"],c)
        block=Path("SCORING.md").read_text().split("<!-- ASSUMPTIONS:BEGIN -->\n"+chr(96)*3+"json\n",1)[1].split("\n"+chr(96)*3+"\n<!-- ASSUMPTIONS:END -->",1)[0]
        self.assertEqual(json.loads(block),c)
        for r in self.d["rows"]:
            m=r["model"];a=c["segments"][r["segment"]]
            self.assertEqual(m["fee_rate"],c["fee_rate"])
            for k in ("research_cents","outreach_cents","support_cents"):self.assertEqual(m[k],a[k])
            self.assertEqual(m["response_probability"],a["response"])
        self.assertEqual(self.d["reviewed_sample"],test_fixture_run())
        self.assertFalse(self.d["real_import_allowed"])

    def test_loader_fixture_guard(self):
        from loader_fixture_guard import check,validate_fixture
        check()
        sample=test_fixture_run()
        validate_fixture(sample,[sample])
        bad=dict(sample);bad.pop("label")
        with self.assertRaisesRegex(ValueError,"Non-TEST loader"):validate_fixture(bad,[sample])
        altered=json.loads(json.dumps(sample));altered["claims"][0]["cents"]+=1
        with self.assertRaisesRegex(ValueError,"Unrecognized loader"):validate_fixture(altered,[sample])
        roster=json.loads(Path("fixtures/TEST-reviewed-roster.json").read_text())
        validate_fixture(roster,[roster])
        bad=json.loads(json.dumps(roster));bad[0]["city"]="UNLABELLED"
        with self.assertRaisesRegex(ValueError,"Non-TEST roster"):validate_fixture(bad,[roster])

    def test_local_reader_not_in_public_build(self):
        from sprint5_build import FILES
        self.assertNotIn("local_reviewed_reader.html",FILES)
        self.assertFalse(self.d["real_import_allowed"])
        h=Path("local_reviewed_reader.html").read_text()
        self.assertIn("connect-src 'none'",h)
        self.assertIn('location.hostname==="localhost"',h)
        self.assertIn('window.addEventListener("pagehide"',h)
        for forbidden in ("localStorage","sessionStorage","indexedDB","document.cookie","console.","fetch(","XMLHttpRequest","WebSocket"):
            self.assertNotIn(forbidden,h)
