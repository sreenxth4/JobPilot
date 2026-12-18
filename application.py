"""Prefill a local draft from a public Greenhouse form definition. No writes."""
import re
from discovery import load_feed
from preflight import preflight

BASIC = {"first_name", "last_name", "email", "phone", "linkedin_url", "website"}
SUPPORTED_TYPES = {"input_text", "textarea"}
EMAIL = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")

def validate_answers(raw):
    if not isinstance(raw, dict) or set(raw)-BASIC:
        raise ValueError("Applicant answers may contain only standard contact fields.")
    if any(not isinstance(v,str) or len(v)>250 or not v.strip() or "\n" in v or "\r" in v
           for v in raw.values()):
        raise ValueError("Applicant contact fields must be single lines.")
    if "email" in raw and not EMAIL.fullmatch(raw["email"].strip()):
        raise ValueError("Applicant email is not valid.")
    for field in ("linkedin_url","website"):
        if field in raw and not raw[field].strip().startswith("https://"):
            raise ValueError("Applicant links must use HTTPS.")
    return {k:v.strip() for k,v in raw.items()}

def plan_form(post, expected_id, answers):
    answers = validate_answers(answers)
    if not isinstance(post,dict) or post.get("id") != expected_id or not isinstance(post.get("questions"),list):
        raise ValueError("Could not verify this job's application questions.")
    rows = []
    for group in ("questions","location_questions","compliance"):
        for question in (post.get(group) or []):
            if not isinstance(question,dict):
                continue
            label = str(question.get("label") or "Unlabeled question")[:250]
            fields = [field for field in question.get("fields",[]) if isinstance(field,dict)]
            entry = {"label":label,"required":question.get("required") is True,"group":group,
                     "answer":None,"status":"review_manually"}
            if group == "questions" and len(fields)==1:
                field = fields[0]
                key = field.get("name")
                if isinstance(key,str) and key in BASIC and field.get("type") in SUPPORTED_TYPES and key in answers:
                    entry.update(answer=answers[key],status="prefilled")
                elif field.get("type") == "input_file":
                    entry["status"] = "attach_manually"
            if group == "questions" and fields and any(field.get("type") == "input_file" for field in fields):
                entry["status"] = "attach_manually"
            rows.append(entry)
    demographics = post.get("demographic_questions")
    consent = post.get("data_compliance")
    return {"job_id":expected_id, "title":str(post.get("title") or ""), "fields":rows,
            "required_for_review":sum(x["required"] and x["status"]!="prefilled" for x in rows),
            "manual_consent_review":bool(consent), "manual_demographic_review":bool(demographics),
            "submitted":False}

def draft_application(data):
    if not isinstance(data,dict):
        raise ValueError("Expected an object.")
    board, job_id = data.get("board"), data.get("id")
    answers = validate_answers(data.get("answers",{}))
    if isinstance(job_id,bool) or not isinstance(job_id,int) or job_id<1:
        raise ValueError("Select a real posting before building its application draft.")
    result = plan_form(load_feed(board,job_id,questions=True),job_id,answers)
    result["preflight"] = preflight(result,data.get("eligibility_reviewed",False))
    return result
