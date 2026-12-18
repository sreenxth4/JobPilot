import json
import threading
import unittest
from urllib.request import urlopen, Request
from serve import Handler, ThreadingHTTPServer, review

class ReviewTests(unittest.TestCase):
    def test_plain_text_does_not_assume_eligibility(self):
        result = review({"jd":"Use FastAPI and React."})
        self.assertEqual(result["state"],"needs_review")
        self.assertEqual({r["skill"] for r in result["coverage"]},{"FastAPI","React"})

    def test_explicit_missing_requirement(self):
        result = review({"jd":"Required: FastAPI, Kubernetes"})
        self.assertEqual(result["missing_required"], ["2"])
        self.assertFalse(result["submitted"])

    def test_outreach_and_resume_excerpt_use_exact_evidence(self):
        out = review({"jd":"Required: FastAPI","title":"Backend Engineer","company":"Example Co","eligibility_reviewed":True,"profile":{"facts":[{"id":"one","skills":["FastAPI"],"text":"Built a FastAPI API."}]}})
        self.assertIn("Backend Engineer at Example Co",out["resume_draft"])
        self.assertIn(out["resume_points"][0]["text"],out["outreach"]["body"])
        self.assertFalse(out["outreach"]["sent"])
        self.assertEqual(out["required_coverage"],{"checked":1,"supported":1})

    def test_outreach_blocked_with_missing_evidence(self):
        out = review({"jd":"Required: FastAPI, Kubernetes","title":"Backend Engineer","company":"Example Co"})
        self.assertIsNone(out["outreach"])
        self.assertNotIn("Kubernetes",out["resume_draft"])
        self.assertEqual(out["required_coverage"],{"checked":2,"supported":1})

    def test_sample_and_unreviewed_outreach_are_blocked(self):
        sample = review({"jd":"Required: FastAPI","title":"Engineer","company":"Example","eligibility_reviewed":True})
        self.assertIsNone(sample["outreach"])
        self.assertTrue(sample["resume_draft"].startswith("DEMO ONLY"))
        profile = {"facts":[{"id":"one","skills":["FastAPI"],"text":"Built a FastAPI API."}]}
        self.assertIsNone(review({"jd":"We use FastAPI.","title":"Engineer","company":"Example",
                                  "eligibility_reviewed":True,"profile":profile})["outreach"])

    def test_invalid_company_rejected(self):
        with self.assertRaises(ValueError):
            review({"jd":"FastAPI","company":"line one\nline two"})

    def test_custom_profile_replaces_sample(self):
        own = {"facts":[{"id":"mine","skills":["Python"],"text":"Custom evidence."}]}
        result = review({"jd":"Required: Python, FastAPI","profile":own})
        self.assertEqual(result["missing_required"], ["2"])
        self.assertEqual(result["resume_points"], [{"evidence_id":"mine","text":"Custom evidence."}])

    def test_invalid_profile_rejected(self):
        with self.assertRaises(ValueError):
            review({"jd":"Python","profile":{"facts":[{"id":"bad","skills":"Python","text":"Bad."}]}})

    def test_browser_entry_point_and_review_route(self):
        with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
            worker=threading.Thread(target=server.serve_forever,daemon=True)
            worker.start()
            try:
                base=f"http://127.0.0.1:{server.server_port}"
                with urlopen(base,timeout=3) as response:
                    html = response.read()
                    self.assertIn(b"Review application", html)
                    self.assertIn(b"Load sample posting", html)
                    self.assertIn(b"Tracker", html)
                request=Request(base+"/api/review", data=b'{"jd":"Required: FastAPI"}',
                    headers={"Content-Type":"application/json"})
                with urlopen(request,timeout=3) as response:
                    self.assertEqual(json.load(response)["resume_points"][0]["evidence_id"],"project-1")
            finally:
                server.shutdown()
                worker.join()
