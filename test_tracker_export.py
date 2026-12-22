import hashlib
from pathlib import Path
import tempfile
import unittest
from export_tracker import snapshot
from tracker import track
class ExportTests(unittest.TestCase):
    def test_full_history_and_no_sensitive_urls(self):
        with tempfile.TemporaryDirectory() as temp:
            db=Path(temp)/"tracker.sqlite3"
            for i in range(1,208):
                track(dict(board="Example",id=i,title="Engineer",url=f"https://example.com/jobs/{i}?token=synthetic-private",
                    status="submitted_manually" if i==1 else "saved",confirmed_manual=i==1),db)
            before=hashlib.sha256(db.read_bytes()).digest()
            export=snapshot(db)
            self.assertEqual(export["count"],207)
            self.assertEqual(export["postings"][0]["status"],"submitted_manually")
            self.assertNotIn("token",str(export))
            self.assertNotIn("url",str(export))
            self.assertEqual(hashlib.sha256(db.read_bytes()).digest(),before)
