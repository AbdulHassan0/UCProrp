import unittest, sqlite3, copy
from dataclasses import replace
from decimal import Decimal
from recovery_score_v3 import *
from test_ev_simulation import fixture,fixtures,AS_OF,report

class V3Tests(unittest.TestCase):
    def setUp(self):self.c=cfg_load()
    def rank(self,*rows):return rank_properties(rows,self.c,AS_OF)
    def test_formula(self):
        self.assertEqual(expected_value(100000,".10",".5",".2",".8",100,100,100)[:3],(Decimal(800),Decimal(160),Decimal(640)))
        with self.assertRaises(ValueError):expected_value(100000,".11",".5",".2",".8",100,100,100)
    def test_dedup_group(self):
        p=fixture(1);q=replace(p,property_id="TEST-SECOND")
        r=self.rank(p,p,q)[0]
        self.assertEqual(r["value_lower_bound_cents"],2*p.current_cash_cents)
        self.assertEqual(r["duplicate_count"],1);self.assertEqual(r["property_count"],2)
        self.assertEqual(r["properties"][0]["v2_score"],pscore(p))
    def test_cross_group_and_variant_hold(self):
        p=fixture(1)
        for q in (replace(p,owner_group_id="TEST-OTHER"),replace(p,property_id="TEST-OTHER-P",owner_group_id="TEST-OTHER")):
            self.assertTrue(all(r["rank"] is None for r in self.rank(p,q)))
    def test_claim_publication_freshness(self):
        p=fixture(1)
        for q in (replace(p,already_claimed=True),replace(p,publication_verified=False),replace(p,snapshot_date=None),replace(p,snapshot_date="2020-01-01"),replace(p,pending=1),replace(p,segment="institutional",free_direct_route=True)):
            self.assertIsNone(self.rank(q)[0]["rank"])
    def test_individual_consent_and_company_channel(self):
        self.assertIsNone(self.rank(replace(fixture(2),consent=False))[0]["rank"])
        self.assertIsNone(self.rank(replace(fixture(1),business_channel_verified=False))[0]["rank"])
    def test_securities_floor_authority(self):
        p=fixture(1)
        self.assertIn("SECURITIES_OR_ZERO_CASH_REVIEW",self.rank(replace(p,current_cash_cents=0,shares=True))[0]["reason_codes"])
        self.assertIsNone(self.rank(replace(p,entity_status="dissolved"))[0]["rank"])
        self.assertIsNone(self.rank(replace(p,value_basis="published_floor",current_cash_cents=50000))[0]["v2_max"])
        with self.assertRaises(ValueError):self.rank(replace(p,value_basis="published_floor",current_cash_cents=49999))

    def test_raw_ev_spread_and_rank(self):
        rows=rank_properties(fixtures(),self.c,AS_OF);e=[x for x in rows if x["rank"]]
        self.assertGreaterEqual(len(e),1000)
        raw=raw_ev_report(rows);q=raw["quantiles_raw_cents"]
        self.assertGreater(Decimal(q["0.9"]),Decimal(q["0.1"]))
        self.assertGreater(raw["unique_raw_ev"],len(e)//2)
        self.assertEqual(raw["negative"]+raw["zero"]+raw["positive"],len(e))
        self.assertGreater(raw["negative"],0)
        self.assertGreaterEqual(raw["rounded_tied_groups"],raw["raw_tied_groups"])
        self.assertEqual([x["ev_cents"] for x in e],sorted((x["ev_cents"] for x in e),reverse=True))
        self.assertLess(aggregate_report(rows)["top1000_overlap"],1000)
    def test_exact_ties_and_permutation(self):
        p=fixture(1);q=replace(p,property_id="TEST-Q",owner_group_id="TEST-A",owner_variant_key="TEST-VQ")
        a=self.rank(p,q);b=self.rank(q,p)
        self.assertEqual(a,b)
        self.assertEqual(a[0]["owner_group_id"],"TEST-A")
        self.assertEqual(a[0]["raw_ev_cents"],a[1]["raw_ev_cents"])
        self.assertEqual(raw_ev_report(a)["raw_tied_groups"],2)
        self.assertTrue(all("EV_TIE_ORDINAL_SPLIT" in x["reason_codes"] for x in a))
    def test_stability_perturbation_and_identity(self):
        rows=fixtures(200);base=rank_properties(rows,self.c,AS_OF)
        ident=rank_stability(base,base,20);self.assertEqual(ident["spearman_ordinal_common"],1)
        self.assertEqual(ident["top_overlap"],20);self.assertEqual(ident["ev_sign_flips"],0)
        for factor in ("0.8","1.2"):
            c=copy.deepcopy(self.c);c["segments"]["small_business"]["approved"]=str(Decimal(".70")*Decimal(factor))
            changed=rank_properties(rows,c,AS_OF);m=rank_stability(base,changed,20)
            self.assertEqual(m["eligible_entrants"]+m["eligible_exits"],0)
            self.assertTrue(0<=m["top_overlap"]<=20)
            self.assertTrue(-1<=m["spearman_ordinal_common"]<=1)
            b={x["owner_group_id"]:x for x in base}
            for x in changed:
                old=b[x["owner_group_id"]]
                if x["segment"]!="small_business":self.assertEqual(x["raw_ev_cents"],old["raw_ev_cents"])
                elif factor=="0.8":self.assertLessEqual(Decimal(x["raw_ev_cents"]),Decimal(old["raw_ev_cents"]))
                else:self.assertGreaterEqual(Decimal(x["raw_ev_cents"]),Decimal(old["raw_ev_cents"]))
    def test_outcomes(self):
        with sqlite3.connect(":memory:") as db:
            s=OutcomeStore(db);g="TEST-G"
            with self.assertRaises(ValueError):s.record(g,"paid",str(AS_OF))
            for e in ("contact","response","signed","paid","paid"):s.record(g,e,str(AS_OF))
            self.assertEqual(s.counts()["paid"],1)
            with self.assertRaises(ValueError):s.record(g,"rejected",str(AS_OF))
    def test_non_test_rejected(self):
        with self.assertRaises(ValueError):self.rank(replace(fixture(1),property_id="REAL"))
    def test_synthetic_report(self):
        r=report();self.assertEqual(r["label"],"TEST");self.assertEqual(len(r["sensitivity"]),18)
        self.assertGreater(r["synthetic_outcome_counts"].get("contact",0),0)
        self.assertTrue(all(k.endswith(("_0.8","_1.2")) for k in r["sensitivity"]))
        self.assertTrue(all("spearman_ordinal_common" in x for x in r["sensitivity"].values()))
