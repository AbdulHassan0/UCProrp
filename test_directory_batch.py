import tempfile
import unittest
from pathlib import Path
from directory_batch import run_batch,directory_rows,write_private

class BatchTests(unittest.TestCase):
    def setUp(self):
        self.leads=[{"company":"TEST Owner 0008","city":"Houston"}]
        self.directory=[{"company":"TEST Owner 0008","city":"Houston","url":"https://alpha.example/","evidence":"fixture","approved":True,"permitted_access":True}]
        self.calls=[]
    def lookup(self,*a,**kw):
        self.calls.append((a,kw))
        return {"status":"found","contacts":[{"email":"finance@alpha.example","source":"https://alpha.example/contact"}]}
    def test_plan_no_network(self):
        self.assertEqual(run_batch(self.leads,self.directory,False,self.lookup)[0]["status"],"planned")
        self.assertFalse(self.calls)
    def test_execute(self):
        self.assertEqual(run_batch(self.leads,self.directory,True,self.lookup)[0]["status"],"found")
        self.assertTrue(self.calls[0][1]["permission"])
    def test_permission(self):
        self.directory[0]["permitted_access"]=False
        self.assertEqual(run_batch(self.leads,self.directory,True,self.lookup)[0]["status"],"permission_required")
        self.assertFalse(self.calls)
    def test_conflicting_permission(self):
        self.directory.append(self.directory[0]|{"permitted_access":False})
        self.assertEqual(run_batch(self.leads,self.directory,True,self.lookup)[0]["status"],"permission_required")
    def test_ambiguous(self):
        self.directory.append(self.directory[0]|{"url":"https://beta.example/"})
        self.assertEqual(run_batch(self.leads,self.directory,True,self.lookup)[0]["status"],"identity_review")
        self.assertFalse(self.calls)
    def test_domain_dedup(self):
        self.leads.append({"company":"TEST Owner 0009","city":"Houston"})
        self.directory.append(self.directory[0]|{"company":"TEST Owner 0009"})
        self.assertEqual([r["status"] for r in run_batch(self.leads,self.directory,True,self.lookup)],["found","domain_already_processed"])
        self.assertEqual(len(self.calls),1)
    def test_write_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"private"/"report.json"
            write_private(p,{"fixture":True})
            with self.assertRaises(FileExistsError):write_private(p,{"fixture":False})
    def test_csv_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"directory.csv"
            p.write_text("company,city,url,evidence,approved,permitted_access\nTEST Owner 0008,Houston,https://alpha.example/,fixture,yes,maybe\n")
            with self.assertRaises(ValueError):directory_rows(p)

if __name__=="__main__": unittest.main()
