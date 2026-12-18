import unittest
from resume import render_resume
from serve import review

PROFILE={"resume":{"name":"Sample Candidate","education":["Example University"]},
         "facts":[{"id":"a","skills":["Python"],"text":"Built the job importer.","kind":"projects","group":"Sample project"},
                  {"id":"b","skills":["SQL"],"text":"Maintained scheduling records.","kind":"projects","group":"Sample project"},
                  {"id":"c","skills":["React"],"text":"Built a dashboard.","kind":"experience","group":"Sample internship"}]}

class ResumeTests(unittest.TestCase):
    def test_full_resume_prioritizes_without_dropping_records(self):
        text=render_resume(PROFILE,["b","b","unknown"])
        self.assertLess(text.index("Maintained"),text.index("Built the job importer"))
        self.assertEqual(text.count("Maintained"),1)
        self.assertIn("Example University",text)
        self.assertIn("Built a dashboard.",text)
        self.assertNotIn("unknown",text)
    def test_personal_profile_enables_full_export(self):
        out=review({"jd":"Required: SQL","profile":PROFILE})
        self.assertIn("EDUCATION",out["full_resume"])
        self.assertFalse(out["submitted"])
    def test_default_sample_exports_no_full_resume(self):
        self.assertEqual(review({"jd":"FastAPI"})["full_resume"],"")
