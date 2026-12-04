import unittest
from recovery_score_v2 import readiness,pilot_fit
class RevisedScoreTests(unittest.TestCase):
    def test_cash_type_and_shares(self):
        self.assertEqual(readiness(100000,1,0,0,False,"CK01: CASHIER'S CHECKS"),10)
        self.assertEqual(readiness(100000,1,0,0,True,"SC12: SHARES"),8)
        self.assertEqual(readiness(100000,2,0,0,False,"MS08: ACCOUNTS PAYABLE"),9)
    def test_holds(self):
        self.assertEqual(readiness(100000,1,1,0,False,"MS08"),3)
        self.assertEqual(readiness(100000,1,0,1,False,"MS08"),6)
        self.assertEqual(readiness(0,1,0,0,False,"MS08"),0)
    def test_unknown(self):
        self.assertIsNone(readiness(100000,1,0,0,None,"MS08"))
        self.assertIsNone(readiness(100000,0,0,0,False,"MS08"))
        self.assertIsNone(readiness(100000,1,0,0,False,""))
    def test_size_is_not_claim_readiness(self):
        self.assertTrue(pilot_fit("small_business",True,True).startswith("Preferred"))
        self.assertTrue(pilot_fit("large_business",True,True).startswith("Secondary"))
        self.assertTrue(pilot_fit("small_business",False,True).startswith("Unverified"))
        self.assertTrue(pilot_fit("small_business",True,False).startswith("Not eligible"))
        self.assertEqual(pilot_fit("public_agency",False,True),"Separate government workflow")
        self.assertEqual(pilot_fit("individual",False,True),"Individual claimant workflow")
if __name__=="__main__":unittest.main()
