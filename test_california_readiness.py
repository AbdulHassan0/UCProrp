import csv,io,json,tempfile,unittest,zipfile
from pathlib import Path
from california_readiness import readiness,summarize,FIELDS
class ReadinessTests(unittest.TestCase):
    def test_high(self):
        self.assertEqual(readiness(50000,1,0,0),10)
        self.assertEqual(readiness(50000,2,0,0),9)
    def test_holds(self):
        self.assertEqual(readiness(50000,1,1,0),3)
        self.assertEqual(readiness(50000,2,1,1),3)
        self.assertEqual(readiness(50000,1,0,1),6)
    def test_no_cash(self):
        self.assertEqual(readiness(0,1,0,0),0)
    def test_invalid(self):
        for values in [(None,1,0,0),(50000,0,0,0),(50000,1,-1,0),(True,1,0,0),(50000,1,None,0)]:
            self.assertIsNone(readiness(*values))
    def test_archive_dedup_and_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'data.zip'
            def content(rows):
                f=io.StringIO();w=csv.writer(f);w.writerow([*FIELDS,'OWNER_NAME']);w.writerows(rows);return f.getvalue()
            good=[(str(i),'500',1,0,0,'Fixture name') for i in range(12)]
            pending=[('p'+str(i),'500',1,1,0,'Fixture name') for i in range(10)]
            with zipfile.ZipFile(path,'w') as z:
                z.writestr('part1.csv',content(good+pending))
                z.writestr('part2.csv',content(good+[('0','500',1,1,0,'Other fixture')]))
            r=summarize(path);g={x['score']:x for x in r['groups']}
            self.assertEqual(g[10]['count'],11)
            self.assertEqual(g[3]['count'],10)
            self.assertIsNone(g[None]['count'])
            self.assertIsNone(r['unique_properties'])
            self.assertNotIn('Fixture name',json.dumps(r))
            self.assertEqual(r['owner_records_exported'],0)
if __name__=='__main__':unittest.main()
