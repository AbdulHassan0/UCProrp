import csv,io,json,tempfile,unittest,zipfile
from datetime import datetime,timezone,timedelta
from pathlib import Path
from business_archive_match import scan,validate_roster
FIELDS=["PROPERTY_ID","PROPERTY_TYPE","CASH_REPORTED","CURRENT_CASH_BALANCE","NO_OF_OWNERS","NUMBER_OF_PENDING_CLAIMS","NUMBER_OF_PAID_CLAIMS","SHARES_REPORTED","OWNER_NAME","OWNER_CITY","OWNER_STATE","OWNER_STREET_1","HOLDER_NAME"]
class ArchiveMatchTests(unittest.TestCase):
    def setUp(self):
        from unittest.mock import patch
        gate_patch=patch('hygiene_gate.require_operational_data')
        gate_patch.start();self.addCleanup(gate_patch.stop) # disposable synthetic fixtures only
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/"archive.zip"
        self.today=datetime.now(timezone.utc).date().isoformat()
    def tearDown(self):self.tmp.cleanup()
    def roster(self,name,size="small",**kw):
        return {"name":name,"city":"Sacramento","state":"CA","size":size,"entity_source":"https://example.org/entity","size_source":None if size=="unknown" else "https://example.org/size","reviewed_on":self.today,"entity_reviewed":True,**kw}
    def row(self,id,name,value="5000.00",**kw):
        return {"PROPERTY_ID":str(id),"PROPERTY_TYPE":"CK01: CASHIER CHECKS","CASH_REPORTED":value,"CURRENT_CASH_BALANCE":value,"NO_OF_OWNERS":"1","NUMBER_OF_PENDING_CLAIMS":"0","NUMBER_OF_PAID_CLAIMS":"0","SHARES_REPORTED":"0","OWNER_NAME":name,"OWNER_CITY":"Sacramento","OWNER_STATE":"CA","OWNER_STREET_1":"Never export this","HOLDER_NAME":"Never export holder",**kw}
    def write(self,*parts):
        with zipfile.ZipFile(self.path,"w") as z:
            for i,rows in enumerate(parts):
                s=io.StringIO();w=csv.DictWriter(s,fieldnames=FIELDS);w.writeheader();w.writerows(rows);z.writestr(f"part{i}.csv",s.getvalue())
    def test_priority_round_robin_and_dedup(self):
        a=self.row(1,"Fixture A LLC","7000");b=self.row(2,"Fixture A LLC","6000")
        c=self.row(3,"Fixture B INC","5000");d=self.row(4,"Fixture Large INC","90000");e=self.row(5,"Fixture Unknown LLC","100000");g=self.row(6,"Fixture Agency","200000")
        self.write([a,b,c],[a,d,e,g])
        roster=[self.roster("Fixture A LLC"),self.roster("Fixture B INC"),self.roster("Fixture Large INC","large"),self.roster("Fixture Unknown LLC","unknown"),self.roster("Fixture Agency","agency")]
        out=scan(self.path,roster)
        self.assertEqual([r["id"] for r in out["claims"]],["1","3","2","5","4","6"])
        self.assertEqual(out["rows_scanned"],7)
        self.assertEqual(out["owner_contact_records_exported"],0)
        self.assertNotIn("Never export",json.dumps(out))
    def test_second_pass_excludes_conflicting_id_even_unmatched_identity(self):
        a=self.row(1,"Fixture A LLC");b=self.row(1,"Unreviewed identity")
        self.write([a],[b])
        out=scan(self.path,[self.roster("Fixture A LLC")])
        self.assertEqual(out["conflicts_excluded"],1)
        self.assertEqual(out["claims"],[])
    def test_conflicting_cash_and_reported_cash(self):
        a=self.row(1,"Fixture A LLC");b=self.row(1,"Fixture A LLC",CASH_REPORTED="1")
        self.write([a],[b])
        self.assertEqual(scan(self.path,[self.roster("Fixture A LLC")])["claims"],[])
    def test_require_exact_name_city_and_score(self):
        self.write([self.row(1,"Fixture A LLC",OWNER_CITY="Stockton"),self.row(2,"Fixture A"),self.row(3,"Fixture A LLC",NUMBER_OF_PENDING_CLAIMS="1"),self.row(4,"Fixture A LLC",SHARES_REPORTED="1"),self.row(5,"Fixture A LLC",NO_OF_OWNERS="2"),self.row(6,"Fixture A LLC",PROPERTY_TYPE="SC12: SHARES"),self.row(7,"Fixture A LLC",NUMBER_OF_PAID_CLAIMS="1"),self.row(8,"Fixture A LLC",SHARES_REPORTED="")])
        self.assertEqual(scan(self.path,[self.roster("Fixture A LLC")])["claims"],[])
    def test_roster_validation(self):
        for r in [self.roster("Fixture LLC",entity_reviewed=False),self.roster("Fixture LLC",size_source=None),self.roster("Fixture LLC",size_source="javascript:alert(1)"),self.roster("Fixture LLC",reviewed_on=(datetime.now(timezone.utc).date()-timedelta(days=91)).isoformat())]:
            with self.assertRaises(ValueError):validate_roster([r])
        r=self.roster("Fixture LLC")
        with self.assertRaises(ValueError):validate_roster([r,r])
    def test_unknown_size_stays_unknown(self):
        self.write([self.row(1,"Fixture LLC")])
        out=scan(self.path,[self.roster("Fixture LLC","unknown")])
        self.assertEqual(out["claims"][0]["size"],"unknown")
        self.assertIsNone(out["claims"][0]["size_source"])
if __name__=="__main__":unittest.main()
