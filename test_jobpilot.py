import unittest
from jobpilot import draft

class DraftTests(unittest.TestCase):
    def setUp(self):
        self.job = {"id":"example","source_url":"https://example.com/job",
                    "requirements":[{"id":"api","skill":" FastAPI ","required":True}]}
        self.profile = {"facts":[{"id":"fact","skills":["fastapi"],"text":"Built an API."}]}

    def test_matches_only_evidenced_facts(self):
        result = draft(self.job, self.profile)
        self.assertEqual(result["state"], "draft_ready")
        self.assertEqual(result["resume_points"], [{"evidence_id":"fact","text":"Built an API."}])
        self.assertFalse(result["submitted"])

    def test_unsupported_required_skill_stops_draft(self):
        self.job["requirements"][0]["skill"] = "Kubernetes"
        result = draft(self.job, self.profile)
        self.assertEqual(result["state"], "needs_review")
        self.assertEqual(result["missing_required"], ["api"])
        self.assertEqual(result["resume_points"], [])

    def test_duplicate_evidence_ids_rejected(self):
        self.profile["facts"] *= 2
        with self.assertRaises(ValueError):
            draft(self.job, self.profile)
