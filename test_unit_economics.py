import unittest
from decimal import Decimal
from unit_economics import scenario,sensitivity,portfolio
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

    def test_individual_acquisition_cost(self):
        import copy
        c=cfg_load()
        a=scenario("individual",500000,".30",0,100,channel_allowed=True,channel="consented_email",config=c)
        c0=copy.deepcopy(c);c0["portfolio_assumptions"]["individual_acquisition_cents_per_screened_consented_group"]=0
        b=scenario("individual",500000,".30",0,100,channel_allowed=True,channel="consented_email",config=c0)
        self.assertEqual(a["individual_acquisition_cents_per_screened_group"],500)
        self.assertEqual(Decimal(a["expected_cost_cents_unrounded"])-Decimal(b["expected_cost_cents_unrounded"]),500)
        self.assertEqual(a["expected_fee_cents"],b["expected_fee_cents"])
        self.assertEqual(scenario("individual",500000,"0",0,100,channel_allowed=True,channel="consented_email")["individual_acquisition_cents_per_screened_group"],500)
        self.assertEqual(scenario("individual",500000,".30",0,100,channel_allowed=False)["individual_acquisition_cents_per_screened_group"],0)
    def test_portfolio_hand_calculation(self):
        # Hand calculation for two equal-valued groups, 100% conversion; independent of scenario().
        c=cfg_load();c["portfolio_assumptions"]["segments"]={"small_business":{"monthly_screened_groups":2,"value_cents":100000,"match":"1","channel":"postal_business"}}
        c["segments"]["small_business"].update(contact="1",response="1",approved="1")
        c["portfolio_assumptions"]["monthly_overhead_cents"]={"attorney":1000,"hosting":500,"registration":500}
        a=portfolio(c)
        self.assertEqual(Decimal(a["monthly_expected_paid_claims"]),2)
        self.assertEqual(Decimal(a["monthly_expected_fee_cents"]),20000)
        self.assertEqual(Decimal(a["monthly_variable_cost_cents"]),5314)
        self.assertEqual(Decimal(a["monthly_net_ev_cents"]),12686)
        self.assertEqual(a["break_even_paid_claims_at_fixed_screening_volume"],1)
        self.assertEqual(a["break_even_paid_claims_at_constant_mix_scaling"],1)
    def test_portfolio_no_paid_and_negative_contribution(self):
        c=cfg_load()
        for s in c["portfolio_assumptions"]["segments"].values():s["match"]="0"
        a=portfolio(c)
        self.assertIsNone(a["break_even_paid_claims_at_fixed_screening_volume"])
        self.assertIsNone(a["break_even_paid_claims_at_constant_mix_scaling"])
        self.assertFalse(a["expected_paid_claims_cover_costs"])
        c=cfg_load()
        for s in c["portfolio_assumptions"]["segments"].values():s["value_cents"]=1
        a=portfolio(c)
        self.assertIsNone(a["break_even_paid_claims_at_constant_mix_scaling"])
        self.assertFalse(a["break_even_possible_within_screened_group_count"])
