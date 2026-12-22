"""OutreachFlow job-specific company/person search and safe Brevo preview."""
import re
import json
import os
from urllib.request import Request, build_opener
from urllib.error import URLError
from discovery import NoRedirect

RECRUITER = re.compile(r"\b(?:recruit(?:er|ing|ment)|talent acquisition|talent partner)\b", re.I)
DOMAIN = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}")

def prospeo_request(domain):
    if not isinstance(domain,str) or len(domain)>253 or not DOMAIN.fullmatch(domain.casefold()):
        raise ValueError("Supply the employer's official domain, not an application portal URL.")
    return {"page":1,"filters":{"company":{"websites":{"include":[domain.casefold()]}}}}

def recruiter_candidates(payload):
    results=[]
    seen=set()
    rows=payload.get("results") if isinstance(payload,dict) else None
    if not isinstance(rows,list):
        return []
    for row in rows:
        if not isinstance(row,dict) or not isinstance(row.get("person"),dict):
            continue
        person=row["person"]
        title=person.get("job_title") or person.get("current_job_title") or person.get("title") or ""
        if not isinstance(title,str) or not RECRUITER.search(title):
            continue
        name=person.get("full_name") or person.get("name")
        linkedin=person.get("linkedin_url") or ""
        if not isinstance(name,str) or not name.strip() or not isinstance(linkedin,str):
            continue
        key=(name.casefold().strip(),title.casefold().strip())
        if key in seen:
            continue
        seen.add(key)
        results.append({"name":name.strip(),"title":title.strip(),"linkedin_url":linkedin})
        if len(results)==3:
            break
    return results

def search_recruiters(domain, token, opener=None):
    """Call OutreachFlow's Prospeo search stage for one confirmed employer."""
    if not token:
        raise ValueError("Set PROSPEO_API_KEY locally to enable recruiter lookup.")
    request = Request("https://api.prospeo.io/search-person", data=json.dumps(prospeo_request(domain)).encode(),
                      headers={"X-KEY":token,"Content-Type":"application/json","Accept":"application/json"},method="POST")
    try:
        with (opener or build_opener(NoRedirect)).open(request,timeout=8) as response:
            raw=response.read(1024*1024+1)
            if len(raw)>1024*1024:
                raise ValueError("Recruiter lookup returned too much data.")
            payload=json.loads(raw)
    except (URLError,TimeoutError) as exc:
        raise ValueError("Recruiter lookup failed. Check your local key, provider allowance, or connection.") from exc
    if not isinstance(payload,dict) or payload.get("error") or not isinstance(payload.get("results"),list):
        raise ValueError("Prospeo did not return a usable search result.")
    return recruiter_candidates(payload)

def draft_brevo(outreach, crm):
    if not outreach or crm["warnings"]:
        return None
    return {"subject":outreach["subject"],"textContent":outreach["body"],"recipient_selected":False,"sent":False}

def prepare_outreach(crm, outreach, domain=None, lookup=False):
    request=prospeo_request(domain) if domain else None
    preview=draft_brevo(outreach,crm)
    if lookup is True:
        if not request or not preview:
            raise ValueError("Review the role and select a real profile before requesting a paid lookup.")
        contacts=search_recruiters(domain,os.getenv("PROSPEO_API_KEY"))
    else:
        contacts=[]
    return {"prospeo_request":request,"brevo_preview":preview,
            "recruiter_candidates":contacts,"provider_calls":lookup is True}
