"""Evidence-based checks for explicit eligibility statements."""
import re

YEAR=r"20[2-9][0-9]"
DEGREE=re.compile(rf"\b(?:graduate|graduated|graduation(?:\s+date)?|degree\s+completed|complete\s+your\s+degree)\s+(by|after)\s+(?:[A-Za-z]{{3,9}}\s+)?({YEAR})\b",re.I)
DEGREE_OBTAINED=re.compile(rf"\bdegree\b[^.;\n]{{0,150}}?\bobtained\s+(by)\s+(?:[A-Za-z]{{3,9}}\s+)?({YEAR})\b",re.I)
COHORT_YEARS=rf"{YEAR}(?:\s*(?:or\s+|and\s+|,\s*|/\s*){YEAR})*"
COHORT=re.compile(rf"\bgraduat(?:ing|e|ed)\s+in\s+({COHORT_YEARS})\b",re.I)
COHORT_BEFORE=re.compile(rf"\b({COHORT_YEARS})\s+(?:batch\s+)?graduates?\b",re.I)
EXP=re.compile(r"\b(at least|minimum(?: of)?|no more than|at most|up to|maximum(?: of)?)\s+(\d{1,2})\s*(years?|months?)(?:\s+of)?\s+((?:(?:full[- ]time|professional|production|industry|relevant|work)\s+){0,4})experience\b",re.I)
RANGE=re.compile(r"\b(\d{1,2})(?:\s*[–-]\s*\d{1,2}|\+)?\s*(years?|months?)(?:\s+of)?\s+(?:(?:full[- ]time|professional|production|industry|relevant|work)\s+){0,4}experience\b",re.I)
REVERSED=re.compile(r"\bminimum\s+(?:(?:professional|full[- ]time)\s+)?experience\s+of\s+(\d{1,2})(?:\s*[–-]\s*\d{1,2}|\+)?\s*(years?|months?)\b",re.I)
LABELED = re.compile(r"^\s*(?:[-*•]\s*)?(?:(required|minimum|mandatory|preferred)\s+)?experience(?:\s+required)?\s*:\s*(\d{1,2})(?:\s*[-–—]\s*(\d{1,2})|\s*\+)?\s*(years?|months?)\b",re.I)
PREFERRED=re.compile(r"\b(?:preferred|nice to have|nice-to-have|a plus|ideally|bonus)\b",re.I)

def candidate_facts(raw):
    if raw is None: return {}
    if not isinstance(raw,dict) or set(raw)-{"graduation_year","professional_months"}:
        raise ValueError("Eligibility details must be graduation year and professional months.")
    limits={"graduation_year":(2020,2099),"professional_months":(0,600)}
    for key,value in raw.items():
        low,high=limits[key]
        if type(value) is not int or not low<=value<=high:
            raise ValueError("Enter a valid graduation year and professional experience in months.")
    return raw

def analyze_eligibility(jd,facts=None):
    facts=candidate_facts(facts)
    years,months=facts.get("graduation_year"),facts.get("professional_months")
    checks=[]; seen=set(); preference_section=False; requirement_section=False
    def add(label,evidence,condition,preferred):
        if label not in seen:
            seen.add(label)
            status="preference_only" if preferred else "needs_review" if condition is None else "matches" if condition else "mismatch"
            checks.append({"label":label,"evidence":evidence[:260],"status":status})
    lines=re.split(r"[\n\r]+|(?<=[.!?])\s+(?=[A-Z])",jd)
    for raw in lines[:250]:
        line=raw.strip()
        heading=line.rstrip(":").casefold()
        if heading in {"preferred qualifications","nice to have","nice-to-have","bonus points"}:
            preference_section=True
            requirement_section=False
            continue
        if heading in {"minimum qualifications","required qualifications","requirements","basic qualifications","minimum requirements","must have"}:
            preference_section=False
            requirement_section=True
            continue
        preferred=preference_section or bool(PREFERRED.search(line))
        labeled=LABELED.match(line)
        if labeled:
            qualifier,low,high,unit=labeled.groups()
            label=f"Experience: {low}" + (f"–{high}" if high else ("+" if "+" in labeled[0] else "")) + f" {unit.lower()} (confirm scope)"
            explicit=bool(re.search(r"\b(required|minimum|mandatory)\b",line.split(":",1)[0],re.I))
            outside=int(low)*(12 if unit.lower().startswith("year") else 1)>24
            add(label,line,False if outside and (explicit or requirement_section) else None,preferred and not explicit)
            continue
        for match in [*DEGREE.finditer(line),*DEGREE_OBTAINED.finditer(line)]:
            kind,year=match[1].lower(),int(match[2])
            decision=None if years is None or years==year else years<year if kind=="by" else years>year
            add(f"Graduation {kind} {year}",line,decision,preferred)
        for match in [*COHORT.finditer(line),*COHORT_BEFORE.finditer(line)]:
            options=[int(x) for x in re.findall(YEAR,match[1])]
            soft=preferred or bool(re.search(r"\b(?:welcome|encouraged)\b",line,re.I))
            explicit=bool(re.search(r"\b(?:only|must|required|eligible|exclusively)\b",line,re.I))
            decision=None if years is None else years in options
            if decision is False and match.re is COHORT_BEFORE and not (explicit or requirement_section):
                decision=None
            add("Graduation cohorts: "+", ".join(map(str,options)),line,decision,soft)
        for match in EXP.finditer(line):
            direction,n,unit,qualification=match.groups()
            upper=direction.casefold().startswith(("no more","at most","up to","maximum"))
            bound=int(n)*(12 if unit.lower().startswith("year") else 1)
            known=bool(re.search(r"professional|full[- ]time",qualification,re.I))
            decision=None if months is None or not known else months<=bound if upper else months>=bound
            scope="professional experience" if known else "experience (confirm scope)"
            add(f"{'Maximum' if upper else 'Minimum'} {bound} months of {scope}",line,decision,preferred)
            if not upper and bound>24:
                add("Outside early-career target",line,False,preferred)
        for match in REVERSED.finditer(line):
            bound=int(match[1])*(12 if match[2].lower().startswith("year") else 1)
            if bound>24:
                add("Outside early-career target",line,False,preferred)
        quantified=list(EXP.finditer(line))
        for match in RANGE.finditer(line):
            if any(x.start()<=match.start()<x.end() for x in quantified):
                continue
            bound=int(match[1])*(12 if match[2].lower().startswith("year") else 1)
            if bound>24:
                add("Outside early-career target",line,False if requirement_section or re.search(r"\b(?:required|must)\b",line,re.I) else None,preferred)
    state="mismatch" if any(x["status"]=="mismatch" for x in checks) else "review_required"
    return {"status":state,"checks":checks,"note":"Only explicit graduation and experience conditions are checked. Review the full posting."}
