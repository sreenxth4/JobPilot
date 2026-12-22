import unittest
from eligibility import analyze_eligibility,candidate_facts
from serve import review
class EligibilityTests(unittest.TestCase):
    def test_explicit_cohort_blocks_outreach_despite_keyword_fit(self):
        profile={"facts":[{"id":"x","skills":["Python"],"text":"Built Python APIs."}]}
        result=review({"jd":"Applicants graduating in 2028.\nRequired: Python","title":"Engineer","company":"Example",
                       "profile":profile,"eligibility_reviewed":True,"eligibility":{"graduation_year":2026}})
        self.assertEqual(result["required_coverage"]["supported"],1)
        self.assertEqual(result["eligibility"]["status"],"mismatch")
        self.assertIsNone(result["outreach"])
    def test_year_boundary_stays_uncertain(self):
        self.assertEqual(analyze_eligibility("Graduate by summer 2027.",{"graduation_year":2027})["checks"][0]["status"],"needs_review")
        self.assertEqual(analyze_eligibility("Graduate by summer 2027.",{"graduation_year":2026})["checks"][0]["status"],"matches")
    def test_cap_uses_only_explicit_professional_months(self):
        self.assertEqual(analyze_eligibility("No more than 18 months of professional experience.",{"professional_months":19})["checks"][0]["status"],"mismatch")
        self.assertEqual(analyze_eligibility("At least 4 years of production experience.",{"professional_months":16})["checks"][0]["status"],"needs_review")
    def test_preference_is_not_a_gate(self):
        out=analyze_eligibility("Preferred qualifications:\nAt least 4 years of professional experience.",{"professional_months":0})
        self.assertEqual(out["checks"][0]["status"],"preference_only")
    def test_experienced_tier_not_a_target_regardless_of_keyword_fit(self):
        hard=analyze_eligibility("Minimum qualifications:\n4–6 years of experience.")
        self.assertEqual(hard["status"],"mismatch")
        preferred=analyze_eligibility("Preferred qualifications:\n4–6 years of experience.")
        self.assertEqual(preferred["status"],"review_required")
        self.assertEqual(preferred["checks"][0]["status"],"preference_only")
        self.assertEqual(analyze_eligibility("Requirements:\n4 years of experience.")["status"],"mismatch")
        self.assertEqual(analyze_eligibility("Requirements:\nUp to 4 years of professional experience.")["status"],"review_required")
    def test_preserves_inline_markup_and_actual_degree_wording(self):
        from discovery import PlainText
        html=PlainText()
        html.feed('<h3>Minimum requirements</h3><p>Degree in CS, obtained by <strong>summer 2027</strong>.</p><p>At least <b>4 years</b> of production experience.</p>')
        checks=analyze_eligibility(html.text(),{"graduation_year":2026})["checks"]
        self.assertEqual([x["status"] for x in checks],["matches","needs_review","mismatch"])
    def test_reverse_minimum_and_graduation_date_preference(self):
        hard=analyze_eligibility("Minimum experience of 4-6 years required in ML Ops.")
        self.assertEqual(hard["status"],"mismatch")
        preferred=analyze_eligibility("Preferred graduation date after May 2024.",{"graduation_year":2026})
        self.assertEqual(preferred["checks"][0]["status"],"preference_only")
    def test_bound_validation(self):
        with self.assertRaises(ValueError):candidate_facts({"professional_months":True})

class CohortRegression(unittest.TestCase):
    def test_exact_cohorts_and_preferences(self):
        from eligibility import analyze_eligibility
        facts={"graduation_year":2026}
        for jd,expected in [
            ("2025 and 2026 graduates only","matches"),
            ("Graduating in 2025/2026","matches"),
            ("2027 and 2028 graduates only","mismatch"),
            ("2027 graduates encouraged to apply","preference_only"),
            ("2027 graduates","needs_review"),
        ]:
            checks=analyze_eligibility(jd,facts)["checks"]
            self.assertEqual(checks[0]["status"],expected,jd)
