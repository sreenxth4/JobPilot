"""End-to-end HTTP pipeline with synthetic postings, profile and provider transports.

Only the loopback test server is used; no employer submissions or email sends.
"""
import base64, io, json, os, tempfile, threading, unittest, zipfile
from functools import partial
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import MagicMock, patch

import serve
import tracker
from export_tracker import snapshot

BOARD="fixture-company"
ID=733
URL=f"https://job-boards.greenhouse.io/{BOARD}/jobs/{ID}"
JD="Required: Python, FastAPI\nPreferred Skills: React\n2025 and 2026 graduates only"
POST={"id":ID,"title":"Junior Python Engineer","location":{"name":"Bengaluru, India"},
      "absolute_url":URL,"updated_at":"2026-12-20","content":"<p>Required: Python, FastAPI</p><p>Preferred Skills: React</p><p>2025 and 2026 graduates only</p>",
      "questions":[
          {"label":"First Name","required":True,"fields":[{"name":"first_name","type":"input_text"}]},
          {"label":"Email","required":True,"fields":[{"name":"email","type":"input_text"}]},
          {"label":"Resume","required":True,"fields":[{"name":"resume","type":"input_file"}]},
          {"label":"Work authorization","required":True,"fields":[{"name":"custom","type":"input_text"}]}],
      "data_compliance":[{"required":True}],"demographic_questions":[{"test":True}]}
PROFILE={"facts":[{"id":"api","skills":["Python","FastAPI"],"text":"Built a Python FastAPI prototype.","kind":"projects","group":"Fixture project"},
                  {"id":"ui","skills":["React"],"text":"Built a React page.","kind":"projects","group":"Fixture project"}],
         "resume":{"name":"Synthetic Candidate","contact":["candidate@example.test"],"education":["Synthetic University"]},
         "eligibility":{"graduation_year":2026,"professional_months":0}}
REVIEW={"title":POST["title"],"company":"Fixture Company","source_url":URL,
        "jd":JD,"profile":PROFILE,"integration_preview":True,"eligibility_reviewed":True,
        "employer_domain":"example.test","export_docx":True}
def fake_feed(board,job_id=None,questions=False):
    if board!=BOARD or (job_id is not None and job_id!=ID):
        raise AssertionError("unexpected external job request")
    return {"jobs":[POST]} if job_id is None else POST

class E2EPipelineTests(unittest.TestCase):
    def setUp(self):
        import langgraph  # This suite deliberately requires the actual CRM runtime.
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db=Path(self.temp.name)/"tracker.sqlite3"
        self.pc=MagicMock()
        self.pc.open.side_effect=lambda *a,**k:io.BytesIO(json.dumps({"results":[
            {"person":{"name":"Test Recruiter","job_title":"Talent Acquisition Partner"}},
            {"person":{"name":"Test Recruiter","job_title":"Talent Acquisition Partner"}},
            {"person":{"name":"Sales Fixture","job_title":"Sales Director"}}]}).encode())
        self.mail=MagicMock()
        self.mail.open.return_value.__enter__.return_value.status=201
        patches=[
            patch("discovery.load_feed",side_effect=fake_feed),
            patch("application.load_feed",side_effect=fake_feed),
            patch("integrations.outreach.build_opener",return_value=self.pc),
            patch("integrations.send.build_opener",return_value=self.mail),
            patch("serve.track",side_effect=partial(tracker.track,path=self.db)),
            patch("serve.list_posts",side_effect=partial(tracker.list_posts,path=self.db)),
            patch("serve.submitted_keys",side_effect=partial(tracker.submitted_keys,path=self.db)),
            patch.dict(os.environ,{"JOBPILOT_LIVE_OUTREACH":"0","PROSPEO_API_KEY":"fixture-key",
                "BREVO_API_KEY":"fixture-key","BREVO_SENDER_EMAIL":"candidate@example.test"})]
        for item in patches:
            item.start()
            self.addCleanup(item.stop)
        self.server=serve.ThreadingHTTPServer(("127.0.0.1",0),serve.Handler)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
        self.addCleanup(self.stop_server)
        self.base=f"http://127.0.0.1:{self.server.server_port}"
    def stop_server(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
    def request(self,path,data=None,expected=200):
        request=Request(self.base+path,data=None if data is None else json.dumps(data).encode(),
                        headers={"Content-Type":"application/json","Origin":self.base})
        try:
            with urlopen(request,timeout=15) as response:
                self.assertEqual(response.status,expected)
                return json.load(response)
        except HTTPError as error:
            with error:
                self.assertEqual(error.code,expected)
                return json.load(error)
    def test_end_to_end_ready_draft_and_tracker(self):
        posting=self.request("/api/discover",{"boards":[BOARD]})["jobs"][0]
        self.assertEqual(posting["source_id"],ID)
        self.assertEqual(posting["eligibility"],"unverified")
        detail=self.request("/api/job-description",{"board":BOARD,"id":ID})["description"]
        self.assertIn("Required: Python, FastAPI",detail)
        res=self.request("/api/review",{**REVIEW,"jd":detail})
        self.assertEqual(res["required_coverage"],{"checked":2,"supported":2})
        self.assertEqual(res["integration"]["crm"]["status"],"structured_draft")
        self.assertIn("api",res["integration"]["crm"]["fields"]["evidence_ids"])
        self.assertEqual(res["integration"]["crm"]["warnings"],[])
        handoff=res["integration"]["outreach"]
        self.assertFalse(handoff["provider_calls"])
        self.assertFalse(handoff["brevo_preview"]["sent"])
        self.assertIn("Built a Python FastAPI prototype.",handoff["brevo_preview"]["textContent"])
        with zipfile.ZipFile(io.BytesIO(base64.b64decode(res["resume_docx"]))) as archive:
            body=archive.read("word/document.xml").decode()
            self.assertIn("Synthetic University",body)
            self.assertIn("Built a Python FastAPI prototype.",body)
        form=self.request("/api/application-draft",{"board":BOARD,"id":ID,"eligibility_reviewed":True,
            "answers":{"first_name":"Synthetic","email":"candidate@example.test"}})
        self.assertFalse(form["submitted"])
        self.assertEqual([x["status"] for x in form["fields"]],["prefilled","prefilled","attach_manually","review_manually"])
        self.assertTrue(form["manual_consent_review"])
        self.assertTrue(form["manual_demographic_review"])
        self.pc.open.assert_not_called()
        self.mail.open.assert_not_called()
        # Explicitly simulate lookup via a fixture transport; only employer domain crosses the adapter.
        lookup=self.request("/api/review",{**REVIEW,"jd":detail,"lookup_recruiters":True})
        out=lookup["integration"]["outreach"]
        self.assertEqual(len(out["recruiter_candidates"]),1)
        self.assertEqual(self.pc.open.call_count,1)
        wire=self.pc.open.call_args.args[0]
        self.assertEqual(json.loads(wire.data),{"page":1,"filters":{"company":{"websites":{"include":["example.test"]}}}})
        self.assertNotIn("candidate@",wire.data.decode())
        draft={"board":BOARD,"id":ID,"recipient":"recruiter@example.test","subject":out["brevo_preview"]["subject"],
               "body":out["brevo_preview"]["textContent"]}
        preview=self.request("/api/outreach-preview",draft)
        self.assertFalse(preview["sent"])
        payload={**draft,"confirm":True,"fingerprint":preview["fingerprint"]}
        self.request("/api/outreach-deliver",{**payload,"mode":"live"},400)
        self.request("/api/outreach-deliver",{**payload,"mode":"sandbox","body":"changed"},400)
        self.mail.open.assert_not_called()
        # The one sandbox response is entirely simulated; no network/provider action occurs.
        result=self.request("/api/outreach-deliver",{**payload,"mode":"sandbox"})
        self.assertTrue(result["accepted"])
        self.assertFalse(result["sent"])
        self.assertEqual(self.mail.open.call_count,1)
        req=self.mail.open.call_args.args[0]
        self.assertEqual(req.get_header("X-sib-sandbox"),"drop")
        self.assertEqual(json.loads(req.data)["to"],[{"email":"recruiter@example.test"}])
        record={"board":BOARD,"id":ID,"title":POST["title"],"url":URL,"status":"draft_ready"}
        self.request("/api/track",record)
        self.assertEqual(self.request("/api/tracker")["postings"][0]["status"],"draft_ready")
        self.request("/api/track",{**record,"status":"submitted_manually"},400)
        self.request("/api/track",{**record,"status":"submitted_manually","confirmed_manual":True})
        self.request("/api/track",record)
        for n in range(1000,1207):
            tracker.track({**record,"id":n,"url":f"https://example.test/jobs/{n}?token=fixture"},self.db)
        self.assertEqual(len(self.request("/api/tracker")["postings"]),200)
        hidden=self.request("/api/discover",{"boards":[BOARD]})
        self.assertEqual(hidden["jobs"],[])
        self.assertEqual(hidden["already_applied_hidden"],1)
        exported=snapshot(self.db)
        self.assertEqual(exported["count"],208)
        self.assertNotIn("token",str(exported))
        self.assertEqual(sum(row["status"]=="submitted_manually" for row in exported["postings"]),1)
    def test_blocked_and_malformed_provider_paths(self):
        for jd,reviewed in [
            ("Required: Python, Angular",True),
            ("Required: Python\nMinimum 4 years of professional experience required",True),
            ("Required: Python",False),
            ("Python is useful here.",True),
        ]:
            result=self.request("/api/review",{**REVIEW,"jd":jd,"eligibility_reviewed":reviewed})
            self.assertEqual(result["integration"]["crm"]["status"],"needs_review")
            self.assertIsNone(result["integration"]["outreach"]["brevo_preview"])
            self.request("/api/review",{**REVIEW,"jd":jd,"eligibility_reviewed":reviewed,"lookup_recruiters":True},400)
        self.pc.open.assert_not_called()
        self.mail.open.assert_not_called()
        self.pc.open.side_effect=lambda *a,**k:io.BytesIO(b'{"results":null}')
        err=self.request("/api/review",{**REVIEW,"lookup_recruiters":True},400)
        self.assertIn("usable search result",err["error"])
        self.mail.open.assert_not_called()

if __name__=="__main__":
    unittest.main()
