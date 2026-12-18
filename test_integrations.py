import unittest
from integrations.crm import extract, compliance
from integrations.outreach import prospeo_request, recruiter_candidates, draft_brevo, search_recruiters, prepare_outreach
from unittest.mock import Mock, patch
import io
import json

class IntegrationTests(unittest.TestCase):
    def test_crm_handoff_blocks_missing_evidence(self):
        fields=extract({"intake":{"title":"Engineer","company":"Example","review":{"resume_points":[],"missing_required":["1"]}}})
        gated=compliance(fields)
        self.assertTrue(gated["warnings"])
        self.assertIsNone(draft_brevo({"subject":"A","body":"B"},gated))
    def test_uses_original_request_shape_and_filters_recruiters(self):
        self.assertEqual(prospeo_request("example.com")["filters"]["company"]["websites"]["include"],["example.com"])
        data={"results":[{"person":{"job_title":"Talent Acquisition Partner","name":"Example"}},
                         {"person":{"job_title":"Director of Sales","name":"Exclude"}}]}
        self.assertEqual([row["name"] for row in recruiter_candidates(data)],["Example"])
    def test_one_provider_request_excludes_candidate_data(self):
        opener=Mock()
        opener.open.return_value=io.BytesIO(json.dumps({"results":[{"person":{"job_title":"Tech Recruiter","name":"Sample Person"}}]}).encode())
        contacts=search_recruiters("example.com","synthetic-test-key",opener)
        self.assertEqual(contacts[0]["name"],"Sample Person")
        request=opener.open.call_args.args[0]
        self.assertEqual(request.get_method(),"POST")
        self.assertEqual(json.loads(request.data),prospeo_request("example.com"))
    def test_unreviewed_lookup_cannot_spend_credits(self):
        with self.assertRaises(ValueError):
            prepare_outreach({"warnings":["missing"]},None,"example.com",True)
    def test_draft_never_claims_send(self):
        out=draft_brevo({"subject":"A","body":"B"},{"warnings":[]})
        self.assertEqual(out["textContent"],"B")
        self.assertFalse(out["sent"])
        self.assertFalse(out["recipient_selected"])
    def test_review_passes_graph_result_to_outreach(self):
        from serve import review
        crm={"fields":{"evidence_ids":["x"]},"warnings":[],"status":"structured_draft"}
        with patch("serve.run_crm",return_value=crm) as graph:
            result=review({"jd":"Required: Python","title":"Engineer","company":"Example",
                           "employer_domain":"example.com","integration_preview":True,"eligibility_reviewed":True,
                           "profile":{"facts":[{"id":"x","skills":["Python"],"text":"Built a Python tool."}]}})
        self.assertEqual(graph.call_args.args[0]["review"]["resume_points"][0]["evidence_id"],"x")
        self.assertFalse(result["integration"]["outreach"]["brevo_preview"]["sent"])
    def test_no_external_graph_calls(self):
        try:
            import langgraph
        except ImportError:
            self.skipTest("Optional integration requirements not installed")
        from integrations.crm import run_crm
        state=run_crm({"title":"Engineer","company":"Example","review":{"resume_points":[{"evidence_id":"x"}],"missing_required":[]}})
        self.assertEqual(state["fields"]["evidence_ids"],["x"])
        self.assertEqual(state["warnings"],[])
