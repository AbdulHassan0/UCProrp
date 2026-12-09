import unittest,tempfile
from pathlib import Path
from pilot_store import PilotStore
from phase2_desk import *
class Phase2DeskTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.store=PilotStore(Path(cls.tmp.name)/"TEST.sqlite")
        cls.desk=Phase2Desk(cls.store);cls.desk.seed()
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def test_seed_and_cursor(self):
        self.assertEqual(self.desk.summary()["total"],1800)
        self.assertEqual(self.desk.seed()["inserted"],0)
        p=self.desk.list({"limit":10});q=self.desk.list({"limit":10,**p["next"]})
        self.assertFalse({r["group_id"] for r in p["rows"]}&{r["group_id"] for r in q["rows"]})
        self.assertGreaterEqual(p["rows"][-1]["ev_cents"],q["rows"][0]["ev_cents"])
        self.assertTrue(all(r["segment"]=="small_business" for r in self.desk.list({"segment":"small_business"})["rows"]))
    def test_atomic_review_and_digest(self):
        rows=self.desk.list({"status":"pending","limit":3})["rows"];self.assertGreaterEqual(len(rows),3)
        a,b,c=[{"group_id":r["group_id"],"digest":r["digest"]} for r in rows]
        with self.assertRaises(ValueError):self.desk.approval([a,{**b,"digest":"wrong"}],"approve",True)
        self.assertEqual(self.desk.detail(a["group_id"])["status"],"pending")
        with self.assertRaises(ValueError):self.desk.approval([a],"approve",False)
        self.assertFalse(self.desk.approval([a,b],"approve",True)["delivery_allowed"])
        self.assertEqual(self.desk.detail(a["group_id"])["status"],"approved_TEST")
        with self.assertRaises(ValueError):self.desk.approval([a],"approve",True)
        self.assertEqual(self.desk.approval([c],"reject",True)["recorded"],1)
    def test_blocked_and_invalid(self):
        r=self.desk.list({"status":"blocked","limit":1})["rows"][0]
        with self.assertRaises(ValueError):self.desk.approval([{"group_id":r["group_id"],"digest":r["digest"]}],"approve",True)
        with self.assertRaises(ValueError):self.desk.list({"sort":"bad"})
        with self.assertRaises(ValueError):self.desk.action({"action":"send"})
        self.assertTrue(self.desk.save_view("TEST-priority",{"tier":"10","sort":"ev"})["saved"])
        self.assertEqual(self.desk.summary()["views"][0]["filters"]["tier"],10)
    def test_index_plan(self):
        conn=self.desk.read()
        try:
            sql,args,_,_=page_query({"status":"pending","sort":"ev","limit":50})
            plan=" ".join(str(tuple(x)) for x in conn.execute("EXPLAIN QUERY PLAN "+sql,args))
            self.assertIn("p2_status_ev",plan)
            self.assertNotIn("TEMP B-TREE",plan.upper())
        finally:conn.close()
