"""Local-only application review server. No external network calls."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import base64
import re
import sys
from jobpilot import draft
from drafts import make_artifacts
from discovery import DEFAULT_BOARDS, discover_many, get_description
from resume import KINDS, render_resume, validate_details
from resume_docx import render_docx
from integrations.tailor import suggest, apply_reviewed
from integrations.send import deliver, email_preview
from eligibility import analyze_eligibility, candidate_facts
from application import draft_application
from tracker import track, list_posts
from integrations.crm import run_crm
from integrations.outreach import prepare_outreach

ROOT = Path(__file__).resolve().parent
MAX_BYTES = 64 * 1024

def validate_profile(value):
    if not isinstance(value, dict) or "facts" not in value or set(value) - {"facts", "resume", "eligibility"}:
        raise ValueError("Profile JSON must contain facts and may optionally contain résumé details.")
    if "resume" in value:
        validate_details(value["resume"])
    if "eligibility" in value:
        candidate_facts(value["eligibility"])
    facts = value["facts"]
    if not isinstance(facts, list) or not 1 <= len(facts) <= 300:
        raise ValueError("Profile must contain between 1 and 300 facts.")
    for fact in facts:
        if not isinstance(fact, dict) or not {"id", "skills", "text"} <= set(fact) or set(fact) - {"id", "skills", "text", "kind", "group"}:
            raise ValueError("Each fact must contain id, skills and text; kind and group are optional.")
        if "kind" in fact and fact["kind"] not in KINDS:
            raise ValueError("Unrecognized résumé section.")
        if "group" in fact and not isinstance(fact["group"], str):
            raise ValueError("Résumé group must be text.")
        if any(not isinstance(fact[k], str) or not fact[k].strip() for k in ("id", "text")):
            raise ValueError("Fact ID and text must be nonempty strings.")
        if not isinstance(fact["skills"], list) or any(
            not isinstance(s, str) or not s.strip() for s in fact["skills"]
        ):
            raise ValueError("Skills must be a list of nonempty strings.")
    return value

def review(data):
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object.")
    jd = data.get("jd")
    url = data.get("source_url", "")
    if not isinstance(jd, str) or not jd.strip() or not isinstance(url, str):
        raise ValueError("Paste a job description or a list of requirements.")
    if url and not url.startswith(("https://", "http://")):
        raise ValueError("Job URL must begin with https:// or http://.")
    personal = "profile" in data
    profile = validate_profile(data["profile"]) if personal else json.loads((ROOT / "examples/profile.json").read_text(encoding="utf-8"))
    skills = sorted({s for fact in profile["facts"] for s in fact["skills"]}, key=str.casefold)
    requirements = []
    explicit = {}
    for line in jd.splitlines():
        line = line.strip().lstrip("*•- ").strip()
        marker, sep, value = line.partition(":")
        marker = marker.strip().casefold()
        hard = marker in {"required", "required skill", "required skills", "mandatory skill", "mandatory skills"}
        soft = marker in {"optional", "optional skills", "preferred skill", "preferred skills"}
        if sep and (hard or soft) and value.strip():
            parts = [value] if re.search(r"\b(?:one of|either|any of|or)\b",value,re.I) else re.split(r"[,;]",value)
            for skill in (s.strip().rstrip(".").strip() for s in parts):
                if skill:
                    key = skill.casefold()
                    if key not in explicit or hard:
                        explicit[key] = {"skill":skill,"required":hard}
    requirements = [{"id":str(i),**r} for i,r in enumerate(explicit.values(),1)]
    if not requirements:
        for skill in skills:
            if re.search(r"(?<!\w)" + re.escape(skill) + r"(?!\w)", jd, re.I):
                requirements.append({"id": str(len(requirements)+1), "skill": skill, "required": False})
    result = draft({"id":"manual-review","source_url":url,"requirements":requirements}, profile)
    result["state"] = "needs_review"
    result["note"] = ("Explicit Required and Mandatory Skills lines are checked; review alternatives against the full posting. "
                      "Other detected skills are suggestions, not a full eligibility check. " +
                      ("Your selected profile was used without saving it." if personal else "This demo uses a synthetic profile."))
    result = make_artifacts(result, data)
    facts={**profile.get("eligibility",{}),**candidate_facts(data.get("eligibility"))}
    result["eligibility"]=analyze_eligibility(jd,facts)
    if result["eligibility"]["status"]=="mismatch":
        result["outreach"]=None
    if not personal:
        if result["resume_draft"]:
            result["resume_draft"] = "DEMO ONLY — SYNTHETIC PROFILE\n" + result["resume_draft"]
        result["outreach"] = None
    elif data.get("eligibility_reviewed") is not True or not result["required_coverage"]["checked"]:
        result["outreach"] = None
    result["full_resume"] = render_resume(profile, [f["evidence_id"] for f in result["resume_points"]]) if personal else ""
    if data.get("export_docx") is True and result["full_resume"]:
        result["resume_docx"] = base64.b64encode(render_docx(result["full_resume"])).decode("ascii")
    if data.get("integration_preview") is True:
        crm = run_crm({"title":data.get("title"),"company":data.get("company"),"review":result})
        result["integration"] = {"crm":crm,"outreach":prepare_outreach(crm,result["outreach"],data.get("employer_domain") or None,data.get("lookup_recruiters") is True)}
    if data.get("ai_tailor") is True:
        if not personal:
            result["ai_suggestions_error"] = "Load your local profile before requesting AI suggestions."
        else:
            try:
                result["ai_suggestions"] = suggest(jd,result["resume_points"])
            except ValueError as exc:
                result["ai_suggestions_error"] = str(exc)
    return result

class Handler(BaseHTTPRequestHandler):
    def send_body(self, status, mime, body):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            self.send_body(200, "text/html; charset=utf-8", (ROOT / "index.html").read_bytes())
        elif self.path == "/api/tracker":
            host=self.headers.get("Host","")
            if host not in {f"127.0.0.1:{self.server.server_port}",f"localhost:{self.server.server_port}"}:
                self.send_body(403,"application/json",b'{"error":"Local requests only."}')
                return
            self.send_body(200,"application/json",json.dumps({"postings":list_posts()}).encode())
        else:
            self.send_error(404)

    def do_POST(self):
        host = self.headers.get("Host", "")
        origin = self.headers.get("Origin")
        allowed = {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}
        if host not in allowed or (origin and origin != f"http://{host}"):
            self.send_body(403, "application/json", b'{"error":"Local requests only."}')
            return
        if self.headers.get_content_type() != "application/json":
            self.send_body(415, "application/json", b'{"error":"Expected application/json."}')
            return
        if self.path not in {"/api/review", "/api/discover", "/api/job-description", "/api/application-draft", "/api/track", "/api/resume-export", "/api/outreach-preview", "/api/outreach-deliver"}:
            self.send_error(404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_BYTES:
                self.send_body(413, "application/json", b'{"error":"Request too large or empty."}')
                return
            data = json.loads(self.rfile.read(length))
            if self.path == "/api/discover":
                if not isinstance(data, dict):
                    raise ValueError("Expected a JSON object.")
                boards=data.get("boards")
                if boards is None:
                    boards=[data["board"]] if data.get("board") else list(DEFAULT_BOARDS)
                result=discover_many(boards)
                applied={(item["board"],item["job_id"]) for item in list_posts()
                         if item["status"]=="submitted_manually"}
                before=len(result["jobs"])
                result["jobs"]=[item for item in result["jobs"] if (item["board"],item["source_id"]) not in applied]
                result["already_applied_hidden"]=before-len(result["jobs"])
                result["jobs"]=result["jobs"][:50]
            elif self.path == "/api/job-description":
                if not isinstance(data, dict):
                    raise ValueError("Expected a JSON object.")
                result = {"description":get_description(data.get("board"), data.get("id"))}
            elif self.path == "/api/application-draft":
                result = draft_application(data)
            elif self.path == "/api/resume-export":
                if not isinstance(data,dict):
                    raise ValueError("Expected a JSON object.")
                revised=apply_reviewed(data.get("resume"),data.get("edits"))
                result={"resume_docx":base64.b64encode(render_docx(revised)).decode("ascii")}
            elif self.path == "/api/outreach-preview":
                result = email_preview(data)
            elif self.path == "/api/outreach-deliver":
                result = deliver(data)
            elif self.path == "/api/track":
                result = track(data)
            else:
                result = review(data)
            self.send_body(200, "application/json", json.dumps(result).encode())
        except (ValueError, UnicodeError) as error:
            self.send_body(400, "application/json", json.dumps({"error": str(error)}).encode())

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        print(f"JobPilot: http://127.0.0.1:{port}", flush=True)
        server.serve_forever()
