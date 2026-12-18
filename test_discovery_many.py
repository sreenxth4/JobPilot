import unittest
from discovery import discover_many
class BoardTests(unittest.TestCase):
    def test_parallel_multi_board_keeps_partial_results_and_deduplicates_inputs(self):
        def fetch(board,location):
            if board=="bad":raise ValueError("Unavailable")
            return [{"id":board+":1","board":board,"source_id":1,"updated_at":"2026-01-01",
                     "early_career_title":board=="good"}]
        out=discover_many(["GOOD","good","bad","other"],fetch=fetch)
        self.assertEqual([x["board"] for x in out["jobs"]],["good","other"])
        self.assertEqual([x["available"] for x in out["boards"]],[True,False,True])
    def test_invalid_board_never_reaches_transport(self):
        def never(*args):self.fail("Called transport")
        with self.assertRaises(ValueError):discover_many(["https://example.com"],fetch=never)
