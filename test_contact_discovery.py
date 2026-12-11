import unittest
from contact_discovery import discover

class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.directory=[dict(company="TEST Owner 0008",city="Houston",url="https://alpha.example/",approved=True,evidence="Fixture")]
    def run_lookup(self,pages,permission=True,directory=None):
        self.calls=[]
        def getter(url):
            self.calls.append(url)
            return pages.get(url,(404,""))
        return discover("TEST Owner 0008","Houston",self.directory if directory is None else directory,permission,getter,lambda _:None)
    def test_find(self):
        r=self.run_lookup({"https://alpha.example/contact":(200,"<p>finance@alpha.example</p>")})
        self.assertEqual(r["contacts"][0]["email"],"finance@alpha.example")
        self.assertEqual(r["status"],"found")
    def test_no_guess(self):
        self.assertEqual(self.run_lookup({})["status"],"no_published_contact")
    def test_disallowed(self):
        self.assertEqual(self.run_lookup({"https://alpha.example/robots.txt":(200,"User-agent: *\nDisallow: /")})["status"],"no_published_contact")
        self.assertEqual(len(self.calls),1)
    def test_rate_limited(self):
        self.assertEqual(self.run_lookup({"https://alpha.example/":(429,"")})["status"],"access_blocked")
        self.assertEqual(len(self.calls),2)
    def test_permission(self):
        with self.assertRaises(ValueError): self.run_lookup({},False)
        self.assertEqual(self.calls,[])
    def test_ambiguous(self):
        self.assertEqual(self.run_lookup({},directory=[])["status"],"identity_review")
        self.assertEqual(self.calls,[])
    def test_robots_denied(self):
        self.assertEqual(self.run_lookup({"https://alpha.example/robots.txt":(403,"")})["status"],"access_blocked")
    def test_no_redirect(self):
        self.assertEqual(self.run_lookup({"https://alpha.example/":(302,"finance@alpha.example")})["status"],"no_published_contact")

if __name__=="__main__": unittest.main()
