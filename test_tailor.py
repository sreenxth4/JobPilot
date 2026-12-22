import json
import unittest
from unittest.mock import Mock, patch
from integrations.tailor import apply_reviewed,make_input,suggest

class TailoringTests(unittest.TestCase):
    def test_only_sourced_suggested_text_returned(self):
        facts=[{"evidence_id":"python1","text":"Built a Python API handling 20 requests."}]
        model=Mock(return_value=json.dumps({"suggestions":[
            {"evidence_id":"s1","text":"Implemented a Python API handling 200 requests."},
            {"evidence_id":"unknown","text":"Built a production Go platform."},
            {"evidence_id":"s1","text":"Built a Python API that handled 20 requests."}]}))
        out=suggest("Seeking Python.",facts,model)
        self.assertEqual(len(out),1)
        self.assertEqual(out[0]["evidence_id"],"python1")
        self.assertEqual(out[0]["source"],facts[0]["text"])
        self.assertNotIn("python1",str(model.call_args.args))
    def test_reviewed_copy_changes_only_selected_source(self):
        resume="Candidate\nPROJECTS\n- Built a Python API.\n- Tested SQL queries.\n"
        updated=apply_reviewed(resume,[{"source":"Built a Python API.","suggestion":"Implemented a Python API."}])
        self.assertIn("- Implemented a Python API.",updated)
        self.assertIn("- Tested SQL queries.",updated)
        with self.assertRaises(ValueError):
            apply_reviewed(resume,[{"source":"Different source.","suggestion":"Changed wording."}])
    def test_contact_bullets_are_not_sent(self):
        payload,actual=make_input("Contact employer@example.com",[{"evidence_id":"x","text":"Email me at private@example.com."}])
        self.assertEqual(payload["evidence"],[])
        self.assertEqual(actual,{})
        self.assertNotIn("employer@example.com",payload["job_description"])
    def test_suggestions_separate_from_export_and_not_default(self):
        from serve import review
        profile={"resume":{"name":"Synthetic"},"facts":[{"id":"x","skills":["Python"],"text":"Built an API in Python."}]}
        data={"jd":"Required: Python","profile":profile}
        with patch("serve.suggest",return_value=[{"evidence_id":"x","source":"Built an API in Python.","suggestion":"Rephrased."}]) as provider:
            self.assertNotIn("ai_suggestions",review(data))
            provider.assert_not_called()
            out=review({**data,"ai_tailor":True})
            self.assertEqual(out["ai_suggestions"][0]["suggestion"],"Rephrased.")
            self.assertIn("Built an API in Python.",out["full_resume"])
            self.assertNotIn("Rephrased.",out["full_resume"])


    def test_rejects_semantically_risky_rewrites(self):
        pairs=[
            ("Built a Flask prototype.","Built a Flask production service."),
            ("Built a Flask API.","Built a FastAPI API."),
            ("Contributed to a team project.","Led a team project."),
            ("Handled 20 requests.","Handled 20 ms."),
            ("Reduced latency from 20 to 10 ms.","Reduced latency from 10 to 20 ms."),
            ("Worked on a prototype.","Worked on a prototype at scale."),
            ("Did not deploy the API.","Did deploy the API."),
            ("Worked as an intern.","Worked as a full-time engineer."),
        ]
        for original,changed in pairs:
            with self.subTest(changed=changed):
                model=Mock(return_value=json.dumps({"suggestions":[{"evidence_id":"s1","text":changed}]}))
                self.assertEqual(suggest("Python API",[{"evidence_id":"1","text":original}],model),[])
                with self.assertRaises(ValueError):
                    apply_reviewed("Name\n- "+original,[{"source":original,"suggestion":changed}])
