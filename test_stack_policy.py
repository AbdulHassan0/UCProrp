import unittest
from scripts.stack_policy import should_scan
class StackPolicyTests(unittest.TestCase):
    def test_head_and_older_draft(self):
        c={"stack_head":"TEST-head"}
        self.assertTrue(should_scan("pull_request","TEST-head","TEST-parent",True,c))
        self.assertFalse(should_scan("pull_request","TEST-parent","TEST-base",True,c))
        self.assertTrue(should_scan("pull_request","TEST-parent","main",True,c))
        self.assertTrue(should_scan("pull_request","TEST-parent","TEST-base",False,c))
        self.assertTrue(should_scan("push",None,None,None,c))
        self.assertTrue(should_scan("workflow_dispatch",None,None,None,c))
    def test_changed_config_and_fail_closed(self):
        c={"stack_head":"TEST-new"}
        self.assertTrue(should_scan("pull_request","TEST-new","TEST-base",True,c))
        self.assertFalse(should_scan("pull_request","TEST-head","TEST-base",True,c))
        for bad in ({},{ "stack_head":""},{"stack_head":5},{"stack_head":"TEST-head","extra":True}):
            with self.assertRaises(ValueError):should_scan("push",None,None,None,bad)
        with self.assertRaises(ValueError):should_scan("pull_request",None,"TEST-base",True,c)
