import unittest
from website_candidates import candidate_search, Wikidata

def statement(value,**kwargs):
    return {"rank":"normal","mainsnak":{"snaktype":"value","datavalue":{"value":value}},**kwargs}

class CandidateTests(unittest.TestCase):
    def setUp(self):
        self.company={"labels":{"en":{"value":"Demo Corporation"}},"claims":{"P856":[statement("https://demo.example/")],"P159":[statement({"id":"Q2"})]}}
        self.calls=[]
    def request(self,p):
        self.calls.append(p)
        if p["action"]=="wbsearchentities":return {"search":[{"id":"Q1"}]}
        if p["ids"]=="Q1":return {"entities":{"Q1":self.company}}
        return {"entities":{"Q2":{"labels":{"en":{"value":"Houston"}}}}}
    def test_candidate_never_approved(self):
        rows=candidate_search("Demo Corporation","Houston",self.request)
        self.assertEqual(len(rows),1);self.assertTrue(rows[0]["city_match"])
        self.assertEqual(rows[0]["approved"],"no")
        self.assertEqual(rows[0]["permitted_access"],"no")
        self.assertEqual(len(self.calls),3)
    def test_wrong_name(self):
        self.assertEqual(candidate_search("Other Company","Houston",self.request),[])
    def test_wrong_city(self):
        self.assertFalse(candidate_search("Demo Corporation","Dallas",self.request)[0]["city_match"])
    def test_historical(self):
        self.company["claims"]["P856"][0]["qualifiers"]={"P582":[{}]}
        self.assertEqual(candidate_search("Demo Corporation","Houston",self.request),[])
    def test_http_rejected(self):
        self.company["claims"]["P856"]=[statement("http://demo.example/")]
        self.assertEqual(candidate_search("Demo Corporation","Houston",self.request),[])
    def test_no_operator_identity(self):
        with self.assertRaises(ValueError):Wikidata(None)
    def test_no_results(self):
        self.assertEqual(candidate_search("Demo Corporation","Houston",lambda _:{"search":[]}),[])

if __name__=="__main__":unittest.main()
