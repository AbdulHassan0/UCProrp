import unittest
from decimal import Decimal
from unit_economics import scenario,sensitivity
from recovery_score_v3 import cfg_load,expected_value
class TestUnitEconomics(unittest.TestCase):
    def test_same_v3_formula(self):
        s=cfg_load()["segments"]["small_business"]
        gross,cost,ev,be=expected_value(250000,".10",Decimal(".65")*Decimal(".30"),s["response"],s["approved"],s["research_cents"],s["outreach_cents"],s["support_cents"])
        a=scenario("small_business",250000,".30",0,100,channel_allowed=True)
        self.assertEqual(Decimal(a["break_even_approval_given_response"]),be)
        self.assertEqual(a["expected_fee_cents"],683)
        self.assertEqual(a["cost_per_screened_group_cents"],360)
    def test_guards(self):
        for seg in ("individual","small_business","estate","institutional"):
            a=scenario(seg,250000,".30",0,100,channel_allowed=False)
            self.assertEqual(a["expected_fee_cents"],0)
            self.assertIsNone(a["break_even_approval_given_response"])
        with self.assertRaises(ValueError):scenario("small_business",1,"1.1",0,100)
        with self.assertRaises(ValueError):scenario("small_business",1,".30",0,0)
    def test_sensitivity(self):
        a=sensitivity()
        self.assertEqual(len(a["rows"]),36)
        self.assertIsNone(a["observed_match_rate"])
        self.assertTrue(all(not r["production_activation"] for r in a["rows"]))
        low=scenario("small_business",50000,".10",2880,100,channel_allowed=True)
        high=scenario("small_business",1000000,".60",2880,100,channel_allowed=True)
        self.assertGreater(Decimal(low["break_even_approval_given_response"]),Decimal(high["break_even_approval_given_response"]))
