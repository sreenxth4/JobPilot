"""Render a complete local résumé using only source-profile fields and facts."""
from collections import defaultdict

KINDS = ("experience", "projects", "other")
HEADINGS = {"experience":"EXPERIENCE","projects":"PROJECTS","other":"ADDITIONAL EXPERIENCE"}
DETAILS = ("name", "contact", "summary", "education", "certifications")

def validate_details(details):
    if not isinstance(details, dict) or set(details) - set(DETAILS):
        raise ValueError("Résumé details contain an unsupported field.")
    for key in ("name", "summary"):
        if key in details and (not isinstance(details[key],str) or not details[key].strip()):
            raise ValueError(f"Résumé {key} must be text.")
    for key in ("contact", "education", "certifications"):
        if key in details and (not isinstance(details[key], list) or any(
            not isinstance(x,str) or not x.strip() for x in details[key])):
            raise ValueError(f"Résumé {key} must be a list of text lines.")
    return details

def ordered_unique(values):
    seen = set()
    for val in values:
        if val.casefold() not in seen:
            seen.add(val.casefold())
            yield val

def render_resume(profile, selected_ids):
    details = profile.get("resume")
    if not details or not details.get("name"):
        return ""
    available = {fact["id"]:fact for fact in profile["facts"]}
    chosen = list(ordered_unique(i for i in selected_ids if i in available))
    other = [fact["id"] for fact in profile["facts"] if fact["id"] not in chosen]
    ordered = [available[i] for i in chosen + other]
    sections = defaultdict(dict)
    for fact in ordered:
        kind = fact.get("kind", "other")
        sections[kind].setdefault(fact.get("group", ""), []).append(fact["text"])
    lines = [details["name"]]
    if details.get("contact"):
        lines.append(" | ".join(details["contact"]))
    if details.get("summary"):
        lines.extend(["","SUMMARY",details["summary"]])
    skills = list(ordered_unique(s for fact in ordered for s in fact["skills"]))
    if skills:
        lines.extend(["","SKILLS",", ".join(skills)])
    for kind in KINDS:
        if not sections[kind]:
            continue
        lines.extend(["",HEADINGS[kind]])
        for label, bullets in sections[kind].items():
            if label:
                lines.append(label)
            lines.extend("- " + bullet for bullet in bullets)
    for key in ("education","certifications"):
        if details.get(key):
            lines.extend(["",key.upper(),*details[key]])
    return "\n".join(lines) + "\n"
