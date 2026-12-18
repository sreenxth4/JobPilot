import concurrent.futures
from pathlib import Path
import tempfile
import unittest
from tracker import list_posts, track

POST={"board":"Example","id":42,"title":"Software Engineer","url":"https://example.com/jobs/42"}

class TrackerTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db=Path(self.temp.name)/"private"/"tracker.sqlite3"
    def test_deduplicates_one_posting_but_preserves_distinct_ids(self):
        self.assertEqual(list_posts(self.db),[])
        track({**POST,"status":"saved"},self.db)
        response=track({**POST,"board":"example","status":"saved"},self.db)
        self.assertTrue(response["already_tracked"])
        self.assertFalse(response["changed"])
        track({**POST,"id":43,"status":"saved"},self.db)
        self.assertEqual(len(list_posts(self.db)),2)
    def test_manual_submission_is_explicit_and_not_downgraded(self):
        with self.assertRaises(ValueError):
            track({**POST,"status":"submitted_manually"},self.db)
        marked=track({**POST,"status":"submitted_manually","confirmed_manual":True},self.db)
        self.assertFalse(marked["sent"])
        response=track({**POST,"status":"needs_review"},self.db)
        self.assertEqual(response["posting"]["status"],"submitted_manually")
    def test_never_persists_application_answers(self):
        response=track({**POST,"status":"draft_ready","email":"private@example.com","resume":"private resume"},self.db)
        self.assertNotIn("email",response["posting"])
        self.assertNotIn("private@example.com",str(list_posts(self.db)))
    def test_concurrent_first_save_creates_one_row(self):
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            result=list(pool.map(lambda _:track({**POST,"status":"saved"},self.db),range(10)))
        self.assertEqual(sum(x["changed"] for x in result),1)
        self.assertEqual(len(list_posts(self.db)),1)
