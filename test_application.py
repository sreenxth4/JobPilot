import unittest
from unittest.mock import patch
from application import draft_application, plan_form

POST={"id":123,"title":"Example job","questions":[
    {"label":"First name","required":True,"fields":[{"name":"first_name","type":"input_text"}]},
    {"label":"Resume","required":True,"fields":[{"name":"resume","type":"input_file"}]},
    {"label":"Are you authorized to work?","required":True,"fields":[{"name":"question_3","type":"multi_value_single_select"}]}],
    "data_compliance":[{"requires_consent":True}]}

class ApplicationTests(unittest.TestCase):
    def test_only_explicit_contact_and_no_submit(self):
        out=plan_form(POST,123,{"first_name":"Example"})
        self.assertEqual([x["answer"] for x in out["fields"]],["Example",None,None])
        self.assertEqual(out["required_for_review"],2)
        self.assertTrue(out["manual_consent_review"])
        self.assertFalse(out["submitted"])
    def test_preflight_refuses_missing_fields_and_does_not_submit(self):
        with patch("application.load_feed",return_value=POST):
            out=draft_application({"board":"example","id":123,"eligibility_reviewed":True,
                                   "answers":{"first_name":"Example"}})
        self.assertTrue(any("Resume" in x for x in out["preflight"]["blockers"]))
        self.assertEqual(out["preflight"]["state"],"blocked")
        self.assertFalse(out["preflight"]["submitted"])
    def test_complete_form_is_only_ready_for_manual_submission(self):
        single={"id":123,"questions":[POST["questions"][0]]}
        with patch("application.load_feed",return_value=single):
            out=draft_application({"board":"example","id":123,"eligibility_reviewed":True,
                                   "answers":{"first_name":"Example"}})
        self.assertEqual(out["preflight"]["state"],"ready_for_manual_submission")
        self.assertFalse(out["preflight"]["submitted"])
    def test_job_mismatch_rejected(self):
        with self.assertRaises(ValueError): plan_form(POST,321,{})
    def test_candidate_data_never_passed_to_fetcher(self):
        with patch("application.load_feed",return_value=POST) as get:
            draft_application({"board":"example","id":123,"answers":{"email":"a@example.com"}})
            get.assert_called_once_with("example",123,questions=True)
    def test_unsupported_profile_data_rejected(self):
        with self.assertRaises(ValueError): plan_form(POST,123,{"work_authorization":"yes"})
