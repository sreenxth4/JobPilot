"""Build offline text artifacts from the evidence selected for one posting."""
import re

def single_line(value, label):
    if not isinstance(value, str) or len(value) > 160 or any(ch in value for ch in "\r\n"):
        raise ValueError(f"{label} must be a single line of at most 160 characters.")
    return value.strip()

def make_artifacts(result, data):
    title = single_line(data.get("title", ""), "Job title")
    company = single_line(data.get("company", ""), "Company")
    role = " at ".join(filter(None, (title, company))) or "this posting"
    counts = {}
    for item in result["coverage"]:
        for fact in item["evidence_ids"]:
            counts[fact] = counts.get(fact, 0) + (2 if item["required"] else 1)
    facts = sorted(result["resume_points"], key=lambda x: (-counts.get(x["evidence_id"], 0), x["evidence_id"]))
    result["resume_points"] = facts
    checked = [x for x in result["coverage"] if x["required"]]
    result["required_coverage"] = {
        "checked": len(checked),
        "supported": sum(bool(x["evidence_ids"]) for x in checked),
    }
    if not facts:
        result["resume_draft"] = ""
        result["outreach"] = None
        return result
    lines = ["Tailored résumé excerpt", "Target: " + role, "", "Relevant experience and projects"]
    lines.extend("- " + item["text"] for item in facts[:8])
    result["resume_draft"] = "\n".join(lines)
    if not title or not company or result["missing_required"]:
        result["outreach"] = None
        return result
    example = re.sub(r"\s+", " ", facts[0]["text"]).strip()
    result["outreach"] = {
        "subject": f"Interest in the {title} role at {company}",
        "body": f"Hello,\n\nI'm interested in the {title} role at {company}. One relevant example from my experience:\n\n"
                f"{example}\n\nIf you're the right person for this opening, I'd welcome a quick conversation.\n\nThanks,",
        "sent": False,
    }
    return result
