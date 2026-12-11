import csv,json,tempfile,unittest,zipfile
from pathlib import Path
from california_source import summarize,cents,download_and_summarize,ARCHIVE
import io
class CaliforniaTests(unittest.TestCase):
    def setUp(self):
        from unittest.mock import patch
        gate_patch=patch('hygiene_gate.require_real_data')
        gate_patch.start();self.addCleanup(gate_patch.stop) # disposable synthetic fixtures only
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"sample.csv"
    def tearDown(self):self.tmp.cleanup()
    def write(self,rows,headers=("PROPERTY_ID","CURRENT_CASH_BALANCE","OWNER_NAME")):
        with self.path.open("w",newline="") as f:
            w=csv.writer(f);w.writerow(headers);w.writerows(rows)
    def test_aggregate(self):
        self.write([(str(i),"6000","Fictional Owner "+str(i)) for i in range(12)])
        r=summarize(self.path)
        self.assertEqual(r["unique_properties"],12)
        self.assertEqual(r["cash_cents"],7200000)
        self.assertEqual(r["owner_records_exported"],0)
        self.assertNotIn("Fictional Owner",json.dumps(r))
    def test_dedup_conflict(self):
        self.write([(str(i),"6000","Demo") for i in range(12)]+[("1","6000","Other"),("2","9000","Other")])
        r=summarize(self.path)
        self.assertEqual(r["unique_properties"],11)
        self.assertEqual(r["cash_cents"],6600000)
    def test_small_band(self):
        self.write([(str(i),"6000","Demo") for i in range(12)]+[("different","600","Demo")])
        r=summarize(self.path)
        self.assertIsNone(r["unique_properties"])
        self.assertIsNone(r["cash_cents"])
        self.assertIsNone(next(b for b in r["bands"] if b["min_usd"]==500)["count"])
    def test_zip(self):
        self.write([(str(i),"500","Demo") for i in range(10)])
        z=self.path.with_suffix(".zip")
        with zipfile.ZipFile(z,"w") as f:f.write(self.path,"fixture.csv")
        self.assertEqual(summarize(z)["unique_properties"],10)
    def test_multipart_official_schema(self):
        self.write([(str(i),"900","6000","Demo") for i in range(12)],("PROPERTY_ID","CASH_REPORTED","CURRENT_CASH_BALANCE","OWNER_NAME"))
        z=self.path.with_suffix(".zip")
        with zipfile.ZipFile(z,"w") as archive:
            archive.write(self.path,"part1.csv")
            archive.write(self.path,"part2.csv")
        r=summarize(z)
        self.assertEqual(r["unique_properties"],12)
        self.assertEqual(r["cash_cents"],7200000)
        self.assertEqual(r["duplicate_rows"],12)
    def test_partition_header_mismatch(self):
        z=self.path.with_suffix(".zip")
        with zipfile.ZipFile(z,"w") as archive:
            archive.writestr("part1.csv","PROPERTY_ID,CURRENT_CASH_BALANCE\n1,500\n")
            archive.writestr("part2.csv","PROPERTY_ID,CASH_REPORTED\n2,600\n")
        with self.assertRaises(ValueError):summarize(z)
    def test_mapping(self):
        self.write([(str(i),"500","Demo") for i in range(10)],("ID","USD","OWNER"))
        with self.assertRaises(ValueError):summarize(self.path)
        self.assertEqual(summarize(self.path,"ID","USD")["cash_cents"],500000)
    def test_invalid_amounts(self):
        for v in ["-10","NaN","Infinity","2.001",""]:
            self.assertIsNone(cents(v))
        self.assertEqual(cents("$1,234.56"),123456)
    def test_duplicate_headers(self):
        self.write([],("PROPERTY_ID","PROPERTY_ID","AMOUNT"))
        with self.assertRaises(ValueError):summarize(self.path)
    def test_official_download(self):
        self.write([(str(i),"500","Demo") for i in range(10)])
        data=io.BytesIO()
        with zipfile.ZipFile(data,"w") as z:z.write(self.path,"fixture.csv")
        payload=data.getvalue()
        class Response(io.BytesIO):
            status=200
            headers={"Content-Length":str(len(payload))}
            def geturl(self):return ARCHIVE
        class Opener:
            def open(self,request,timeout):
                assert request.full_url==ARCHIVE
                return Response(payload)
        r=download_and_summarize(opener=Opener())
        self.assertEqual(r["unique_properties"],10)
        self.assertEqual(r["download_url"],ARCHIVE)
    def test_redirect_rejected(self):
        class Response(io.BytesIO):
            status=200
            headers={}
            def geturl(self):return "https://other.example/file.zip"
        class Opener:
            def open(self,*args,**kwargs):return Response(b"")
        with self.assertRaises(ValueError):download_and_summarize(opener=Opener())
    def test_group_floor(self):
        self.write([])
        with self.assertRaises(ValueError):summarize(self.path,minimum_group=1)
if __name__=="__main__":unittest.main()
