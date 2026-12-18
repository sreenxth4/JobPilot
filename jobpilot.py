"""Offline, evidence-backed application drafts. Never contacts an employer."""
import json
import sys

def draft(job, profile):
    facts = profile["facts"]
    if len({fact["id"] for fact in facts}) != len(facts):
        raise ValueError("Evidence IDs must be unique")
    requirements = job["requirements"]
    if len({req["id"] for req in requirements}) != len(requirements):
        raise ValueError("Requirement IDs must be unique")
    coverage = []
    selected = set()
    for item in requirements:
        skill = item["skill"].strip().casefold()
        hits = [
            fact["id"] for fact in facts
            if skill and skill in {value.strip().casefold() for value in fact["skills"]}
        ]
        selected.update(hits)
        coverage.append({"id": item["id"], "skill": item["skill"],
                         "required": item["required"], "evidence_ids": hits})
    missing = [x["id"] for x in coverage if x["required"] and not x["evidence_ids"]]
    return {"job_id": job["id"], "source_url": job["source_url"],
            "coverage": coverage, "missing_required": missing,
            "resume_points": [{"evidence_id": f["id"], "text": f["text"]}
                              for f in facts if f["id"] in selected],
            "state": "needs_review" if missing else "draft_ready",
            "submitted": False}

def main():
    with open(sys.argv[1], encoding="utf-8") as job, open(sys.argv[2], encoding="utf-8") as profile:
        print(json.dumps(draft(json.load(job), json.load(profile)), indent=2))

if __name__ == "__main__":
    main()
