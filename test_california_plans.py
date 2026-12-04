import tempfile,unittest,sqlite3
from pathlib import Path
from pilot_store import PilotStore
from california_plans import CaliforniaPlans
class PlanTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"pilot.sqlite3"
        self.store=PilotStore(self.path)
        self.plans=CaliforniaPlans(self.store)
    def tearDown(self):self.tmp.cleanup()
    def add(self,role="individual",status="available"):
        return self.plans.add(role,status,True,True)["id"]
    def test_explicit_request(self):
        with self.assertRaises(ValueError):self.plans.add("individual","available",False,True)
        with self.assertRaises(ValueError):self.plans.add("individual","available",True,False)
        self.assertEqual(self.plans.snapshot()["plans"],[])
    def test_ordered_lifecycle(self):
        id=self.add()
        with self.assertRaises(ValueError):self.plans.advance(id,"filed",True)
        for action in ["handoff","filed","resolved","close"]:self.plans.advance(id,action,True)
        row=self.plans.snapshot()["plans"][0]
        self.assertEqual(row["stage"],"closed")
        self.assertEqual(len(row["events"]),5)
        self.assertEqual(self.plans.snapshot()["actual_claims_filed"],0)
    def test_status_holds(self):
        for status in ("unknown","pending","pretransfer"):
            id=self.add(status=status)
            with self.assertRaises(ValueError):self.plans.advance(id,"handoff",True)
            self.plans.advance(id,"status",True,"available")
            self.plans.advance(id,"handoff",True)
    def test_estate_hold(self):
        id=self.add("estate")
        with self.assertRaises(ValueError):self.plans.advance(id,"handoff",True)
    def test_withdrawal_terminal(self):
        id=self.add()
        self.plans.advance(id,"withdraw",True)
        with self.assertRaises(ValueError):self.plans.advance(id,"handoff",True)
    def test_confirmation(self):
        id=self.add()
        with self.assertRaises(ValueError):self.plans.advance(id,"handoff",False)
    def test_invalid_input(self):
        for role,status in (("unknown","available"),("business","bad"),("business",[]),([],"available")):
            with self.assertRaises(ValueError):self.plans.add(role,status,True,True)
    def test_persistence_and_no_identifiers(self):
        id=self.add()
        self.plans.advance(id,"handoff",True)
        second=CaliforniaPlans(PilotStore(self.path))
        row=second.snapshot()["plans"][0]
        self.assertEqual(row["id"],id)
        self.assertEqual(row["stage"],"self_service_handoff")
        self.assertEqual(set(row),{"id","role","property_status","stage","created_at","updated_at","events"})
    def test_dashboard_counts(self):
        self.assertEqual(self.plans.snapshot()["counts"],{"active":0,"reported":0})
        a=self.add();b=self.add()
        self.plans.advance(a,"handoff",True)
        self.plans.advance(a,"filed",True)
        self.plans.advance(b,"withdraw",True)
        self.assertEqual(self.plans.snapshot()["counts"],{"active":1,"reported":1})
    def test_audit_immutable(self):
        self.add()
        with self.assertRaises(sqlite3.IntegrityError):
            with self.store.tx() as c:c.execute("DELETE FROM ca_plan_events")
if __name__=="__main__":unittest.main()
