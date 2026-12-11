import unittest,copy
from decimal import Decimal
from screening_floors import screening_floors
from recovery_score_v3 import cfg_load
from unit_economics import scenario
class TestScreeningFloors(unittest.TestCase):
    def test_grid_and_exact_floor(self):
        c=cfg_load();r=screening_floors(c)["rows"];self.assertEqual(len(r),18)
        for a in r:
            if a["floor_cents"] is None:
                self.assertIn(a["segment"],{"estate","unknown","institutional"})
                continue
            d=Decimal(a["fee_rate"])*Decimal(a["match"])*Decimal(a["contact_given_match"])*Decimal(a["response_given_contact"])*Decimal(a["approval_payment_given_response"])
            cost=Decimal(a["cost_cents_unrounded"]);floor=a["floor_cents"]
            self.assertGreaterEqual(d*floor,cost)
            self.assertLess(d*(floor-1),cost)
            self.assertGreaterEqual(a["effective_archive_screening_floor_cents"],50000)
            if a["segment"]=="individual":self.assertEqual(a["channel"],"consented_email")
        for seg in ("small_business","large_business","individual"):
            by={a["scenario"]:a["floor_cents"] for a in r if a["segment"]==seg}
            self.assertGreater(by["low"],by["base"]);self.assertGreater(by["base"],by["high"])
    def test_zero_fee_no_floor(self):
        c=cfg_load();c["fee_rate"]="0"
        self.assertTrue(all(a["floor_cents"] is None for a in screening_floors(c)["rows"]))

    def test_ranges_and_real_counts_blocked(self):
        c=cfg_load();a=screening_floors(c)
        self.assertEqual(a["monthly_fixed_cents"],13880)
        self.assertEqual(a["monthly_screened_groups"],100)
        self.assertEqual(a["real_distribution_status"],"NOT_RUN_NO_APPROVAL")
        for row in a["ranges"]:
            for k in ("real_owner_group_count","real_groups_above_minimum_floor","real_groups_above_base_floor","real_groups_above_maximum_floor","real_expected_group_count_range","real_value_distribution"):
                self.assertIsNone(row[k])
            if row["minimum_floor_cents"] is not None:
                self.assertLessEqual(row["minimum_floor_cents"],row["base_floor_cents"])
                self.assertLessEqual(row["base_floor_cents"],row["maximum_floor_cents"])
        i=next(x for x in a["ranges"] if x["segment"]=="individual")
        c["portfolio_assumptions"]["individual_acquisition_cents_per_screened_consented_group"]=0
        j=next(x for x in screening_floors(c)["ranges"] if x["segment"]=="individual")
        self.assertGreater(i["base_floor_cents"],j["base_floor_cents"])
