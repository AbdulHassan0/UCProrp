import tempfile
import unittest
from pathlib import Path

from owner_intake import OwnerIntake
from pilot_store import PilotStore
from research_review import ResearchReview
from work_desk import WorkDesk


class TESTBriefing(unittest.TestCase):
    def test_only_reviews_enter_approval_queue(self):
        with tempfile.TemporaryDirectory() as directory:
            store=PilotStore(Path(directory)/"TEST.sqlite3")
            OwnerIntake(store)
            ResearchReview(store)
            desk=WorkDesk(store)
            store.add("DEMO-901","Demo TEST Workshop","Other",500000)
            self.assertEqual(desk.snapshot()["approvals"],[])
            store.research("DEMO-901")
            store.draft("DEMO-901")
            view=desk.snapshot()
            self.assertEqual(view["briefing"]["approvals_needed"],1)
            self.assertEqual(view["approvals"][0]["action"],"review")
            self.assertEqual(view["briefing"]["pipeline"],{"draft_review":1})
            self.assertTrue(view["briefing"]["activity"])
            self.assertIsNone(view["briefing"]["earned_cents"])
