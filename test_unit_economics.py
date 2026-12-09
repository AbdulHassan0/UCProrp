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

    def test_hand_reconciliation(self):
        # Independent arithmetic, not a call to expected_value.
        D=Decimal
        a=scenario("small_business",250000,".30",2880,100,channel_allowed=True)
        contact=D(".30")*D(".65")
        gross=D(250000)*D(".10")*contact*D(".20")*D(".70")
        cost=D(250)+contact*D(125)+contact*D(".20")*D(2200)+D(2880)/100
        self.assertEqual(gross,D("682.5000000000"))
        self.assertEqual(cost,D("388.9750"))
        self.assertEqual(a["contact_given_match"],"0.65")
        self.assertEqual(D(a["effective_contact"]),D(".195"))
        self.assertEqual(D(a["paid_probability_per_screened_group"]),D(".0273"))
        self.assertEqual(D(a["expected_fee_cents_unrounded"]),gross)
        self.assertEqual(D(a["expected_cost_cents_unrounded"]),cost)
        self.assertEqual((a["expected_fee_cents"],a["cost_per_screened_group_cents"],a["net_ev_cents"]),(683,389,294))
        self.assertEqual(D(250000)*D(".10")*D(".30")*D(".20")*D(".70"),D(1050))

    def test_attempt_cost_not_success_weighted(self):
        a=scenario("small_business",250000,".30",2880,100,channel_allowed=True,channel="postal_business")
        self.assertEqual(Decimal(a["expected_outreach_cost_cents_unrounded"]),Decimal("62.1"))
        self.assertEqual(a["outreach_cost_per_attempt_cents"],207)
        self.assertEqual(a["outreach_cost_basis"],"attempt")
        self.assertEqual(a["expected_fee_cents"],683)
        self.assertEqual(a["cost_per_screened_group_cents"],427)
        self.assertEqual(scenario("small_business",250000,".30",2880,100,channel_allowed=False,channel="postal_business")["expected_outreach_cost_cents_unrounded"],"0")
        with self.assertRaises(ValueError):scenario("individual",250000,".30",2880,100,channel_allowed=True,channel="postal_business")
