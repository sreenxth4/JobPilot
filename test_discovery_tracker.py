"""Regression: an old submission must not mask an unseen trainee."""
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.request import Request, urlopen
from tracker import track, list_posts, submitted_keys
from serve import Handler, ThreadingHTTPServer

class DiscoveryTrackerTests(unittest.TestCase):
    def test_hidden_before_caps_and_complete_tracker(self):
        with tempfile.TemporaryDirectory() as temp:
            db = Path(temp) / "tracker.sqlite3"
            # Six same-board candidates; five most recent already submitted.
            for i in range(2, 7):
                track(dict(board="example",id=i,title="Engineer Trainee",
                    url=f"https://example.com/{i}",status="submitted_manually",
                    confirmed_manual=True),db)
            for i in range(100, 301):
                track(dict(board="other",id=i,title="Software Engineer",
                    url=f"https://example.com/{i}",status="saved"),db)
            self.assertEqual(len(list_posts(db)),200)
            self.assertEqual(submitted_keys(db),{("example",i) for i in range(2,7)})
            feed = {"jobs":[dict(id=i,title="Engineer Trainee",
                location={"name":"Bengaluru"},absolute_url=f"https://example.com/{i}",
                updated_at=f"2026-12-{i:02d}") for i in range(1,7)]}
            with patch("discovery.load_feed",return_value=feed), patch("serve.submitted_keys",side_effect=lambda:submitted_keys(db)):
                with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
                    worker=threading.Thread(target=server.serve_forever,daemon=True)
                    worker.start()
                    try:
                        req=Request(f"http://127.0.0.1:{server.server_port}/api/discover",
                            data=b'{"boards":["example"]}',headers={"Content-Type":"application/json"})
                        with urlopen(req,timeout=5) as response: result=json.load(response)
                    finally:
                        server.shutdown()
                        worker.join()
            self.assertEqual(result["already_applied_hidden"],5)
            own=[job for job in result["jobs"] if job["board"]=="example"]
            self.assertEqual([j["source_id"] for j in own],[1])
            with patch("discovery.load_feed",return_value=feed):
                from discovery import discover_many
                unseen=discover_many(["example"],submitted_keys=submitted_keys(db))
            self.assertEqual([j["source_id"] for j in unseen["jobs"]],[1])
            self.assertTrue(unseen["jobs"][0]["description_review_only"])
            self.assertEqual(unseen["jobs"][0]["eligibility"],"unverified")
