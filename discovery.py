"""Read-only discovery from the documented public Greenhouse Job Board API."""
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, HTTPRedirectHandler, build_opener
import json
import re

HOST = "boards-api.greenhouse.io"
MAX_FEED = 8 * 1024 * 1024
PREFERRED = ("hyderabad", "bengaluru", "bangalore", "india")
TARGET = re.compile(r"\b(?:software|sde|backend|back[- ]end|front[ -]?end|full[ -]?stack|python|machine learning|ai|llm|data engineer|(?:model|coding|llm|ai) evaluation|benchmark(?:ing)? engineer)\b", re.I)
SENIOR = re.compile(r"\b(?:senior|sr|staff|principal|director|manager|architect|lead|head)\b", re.I)
EARLY = re.compile(r"\b(?:junior|associate|graduate|intern|entry|early careers?|new grad|trainee|engineer\s+(?:i|1))\b", re.I)

TRAINEE = re.compile(r'^(?:(?:graduate|associate|junior)\s+)?engineer(?:ing)? trainee$|^graduate engineer$', re.I)
NON_SOFTWARE = re.compile(r'\b(?:hardware|mechanical|civil|electrical|manufacturing)\b', re.I)

def prioritize(rows):
    ranked = sorted(rows, key=lambda x:(not x.get('description_review_only',False),x['early_career_title'],x['updated_at'],x['id']), reverse=True)
    return [x for x in ranked if not x.get('description_review_only',False)] + [x for x in ranked if x.get('description_review_only',False)][:5]

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

class PlainText(HTMLParser):
    BLOCKS={"p","div","li","ul","ol","section","br","h1","h2","h3","h4","h5","h6","tr"}
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts=[]
        self.ignored=0
    def handle_starttag(self, tag, attrs):
        if tag in {"script","style"}:
            self.ignored+=1
        elif not self.ignored and tag in self.BLOCKS:
            self.parts.append("\n")
    def handle_endtag(self, tag):
        if tag in {"script","style"} and self.ignored:
            self.ignored-=1
        elif not self.ignored and tag in self.BLOCKS:
            self.parts.append("\n")
    def handle_data(self, data):
        if not self.ignored:
            self.parts.append(re.sub(r"\s+"," ",data))
    def text(self):
        return "\n".join(part.strip() for part in "".join(self.parts).splitlines() if part.strip())

def postings(payload, board, locations=PREFERRED, *, limit_trainees=True):
    if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
        raise ValueError("Job board returned an unexpected format.")
    by_id = {}
    for item in payload["jobs"]:
        if not isinstance(item, dict):
            continue
        ident, title, location, url = (item.get(key) for key in ("id","title","location","absolute_url"))
        city = location.get("name") if isinstance(location, dict) else None
        if not isinstance(ident, int) or not all(isinstance(s, str) for s in (title,city,url)):
            continue
        try:
            parsed = urlsplit(url)
            if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
                continue
        except ValueError:
            continue
        direct = bool(TARGET.search(title)) and not (NON_SOFTWARE.search(title) and re.search(r"\bbenchmark", title, re.I) and not re.search(r"\b(?:software|ai|llm|model)\b", title, re.I))
        review_only = not direct and bool(TRAINEE.fullmatch(title.strip()))
        if SENIOR.search(title) or not (direct or review_only):
            continue
        if locations and not any(re.search(r"(?<!\w)" + re.escape(x) + r"(?!\w)", city, re.I) for x in locations):
            continue
        description = item.get("content")
        parser = PlainText()
        if isinstance(description,str):
            from html import unescape
            parser.feed(unescape(description[:100000]))
        updated = item.get("updated_at")
        updated = updated if isinstance(updated,str) else ""
        record = {"id": f"greenhouse:{board}:{ident}", "title":title,"location":city,"url":url,"source_id":ident,"board":board.casefold(),
                  "updated_at":updated,"description":parser.text()[:12000],
                  "eligibility":"unverified","early_career_title":bool(EARLY.search(title)), "description_review_only":review_only}
        if ident not in by_id or updated > by_id[ident]["updated_at"]:
            by_id[ident] = record
    return prioritize(by_id.values()) if limit_trainees else list(by_id.values())

def load_feed(board, job_id=None, questions=False):
    if not isinstance(board,str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}",board):
        raise ValueError("Enter the Greenhouse board name, not a URL.")
    if job_id is not None and (not isinstance(job_id,int) or job_id < 1):
        raise ValueError("Invalid job ID.")
    suffix = "" if job_id is None else f"/{job_id}" + ("?questions=true" if questions else "")
    req = Request(f"https://{HOST}/v1/boards/{board}/jobs{suffix}",headers={"Accept":"application/json"})
    try:
        with build_opener(NoRedirect).open(req, timeout=8) as response:
            raw = response.read(MAX_FEED+1)
            if len(raw)>MAX_FEED:
                raise ValueError("The employer feed is too large to process.")
    except (HTTPError, URLError, TimeoutError) as exc:
        raise ValueError("The employer feed could not be reached. Check its board name or try again.") from exc
    return json.loads(raw)

def discover(board, locations=PREFERRED, *, limit_trainees=True):
    return postings(load_feed(board), board, locations, limit_trainees=limit_trainees)

def get_description(board, job_id):
    data = load_feed(board, job_id)
    if not isinstance(data, dict) or data.get("id") != job_id:
        raise ValueError("This posting could not be verified.")
    description = data.get("content")
    if not isinstance(description, str):
        raise ValueError("This posting does not include a readable description.")
    from html import unescape
    parser = PlainText()
    parser.feed(unescape(description[:100000]))
    return parser.text()[:12000]

DEFAULT_BOARDS=("stripe","rubrik","superapp")

def discover_many(boards, locations=PREFERRED, fetch=None, *, submitted_keys=()):
    if not isinstance(boards,list) or not 1<=len(boards)<=5:
        raise ValueError("Enter between one and five board names.")
    if any(not isinstance(board,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",board) for board in boards):
        raise ValueError("Use board names such as stripe, not URLs.")
    boards=list(dict.fromkeys(board.casefold() for board in boards))
    submitted_keys = set(submitted_keys)
    def read(board):
        try:
            jobs = discover(board, locations, limit_trainees=False) if fetch is None else fetch(board, locations)
            return {"board":board,"jobs":jobs}
        except (ValueError,URLError,TimeoutError):
            return {"board":board,"error":"Employer board unavailable."}
    with ThreadPoolExecutor(max_workers=len(boards)) as executor:
        results=list(executor.map(read,boards))
    jobs={}
    for row in results:
        for job in row.get("jobs",[]):
            old=jobs.get(job["id"])
            if old is None or job["updated_at"]>old["updated_at"]:
                jobs[job["id"]]=job
    unseen = [job for job in jobs.values() if (job["board"],job["source_id"]) not in submitted_keys]
    return {"jobs":prioritize(unseen), "already_applied_hidden":len(jobs)-len(unseen),
            "boards":[{"name":row["board"],"available":"error" not in row,
                       "matches":len(row.get("jobs",[]))} for row in results]}

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("board")
    parser.add_argument("--all-locations",action="store_true")
    options = parser.parse_args()
    print(json.dumps(discover(options.board, () if options.all_locations else PREFERRED),indent=2))
