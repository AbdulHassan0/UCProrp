import contextlib,io,json,tempfile,unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch
import rank_archive_local as r
class LocalRankTests(unittest.TestCase):
    def test_fixed_archive_and_conflict(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);z=root/"TEST-archive.zip";r.test_archive(z)
            d,s=r._rank(z,date(2026,12,9),"TEST",root)
            self.assertEqual(len(d["queue"]),3)
            self.assertEqual(len(d["excluded"]),3)
            self.assertEqual({x["owner_type"] for x in d["excluded"]},{"large_business","government","unknown"})
            self.assertEqual(sum(x["property_count"] for x in d["queue"]),3)
            self.assertTrue(all(x["display"].startswith("TEST ") and len(x["key"])==64 for x in d["queue"]+d["excluded"]))
            self.assertTrue(all(v is None for v in s["owner_type_counts"].values()))
            self.assertTrue(all(v is None for v in s["queue_ev_quantiles_rounded_usd"].values()))
            self.assertNotIn("TEST ALPHA",json.dumps(s))
    def test_top_500(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);z=root/"TEST-archive.zip";r.test_archive(z,large=True)
            d,s=r._rank(z,date(2026,12,9),"TEST",root)
            self.assertEqual(len(d["queue"]),500)
            self.assertEqual(d["queue_total"],603)
            self.assertEqual([x["ev_cents"] for x in d["queue"]],sorted((x["ev_cents"] for x in d["queue"]),reverse=True))
            self.assertEqual(len({x["key"] for x in d["queue"]}),500)
            self.assertEqual(sum(s["queue_tier_counts"].values()),500)
    def test_complementary_suppression(self):
        from collections import Counter
        self.assertEqual(r.partition(Counter({"business":100,"individual":1}),r.TYPES),{k:None for k in r.TYPES})
    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/"TEST-ranked.json";r.write_new(path,{"mode":"TEST"})
            with self.assertRaises(FileExistsError):r.write_new(path,{})
    def test_real_mode_ci_refused_before_gate(self):
        with patch.dict("os.environ",{"CI":"true"}),patch("sys.argv",["rank_archive_local.py","TEST-do-not-open.zip","--confirm-private"]),patch.object(r,"require_real_data") as gate,contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):r.main()
            gate.assert_not_called()
    def test_closed_gate_refuses_before_input(self):
        with patch.dict("os.environ",{},clear=True),patch("sys.argv",["rank_archive_local.py","TEST-do-not-open.zip","--confirm-private"]),patch.object(r,"require_real_data",side_effect=ValueError("closed")),patch.object(r,"_rank") as rank,contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):r.main()
            rank.assert_not_called()
