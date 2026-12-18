"""Job-specific version of AI-CRM's StateGraph → extract → compliance flow."""
from typing import TypedDict

class State(TypedDict):
    intake: dict
    fields: dict
    warnings: list[str]

def extract(state):
    intake=state["intake"]
    fields={key:intake[key].strip() for key in ("title","company") if isinstance(intake.get(key),str) and intake[key].strip()}
    fields["evidence_ids"]=[row["evidence_id"] for row in intake["review"]["resume_points"]]
    fields["missing_requirements"]=intake["review"]["missing_required"]
    return {"fields":fields}

def compliance(state):
    fields=state["fields"]
    warnings=[]
    if "title" not in fields or "company" not in fields:
        warnings.append("Missing job title or company.")
    if not fields["evidence_ids"]:
        warnings.append("No matching résumé evidence.")
    if fields["missing_requirements"]:
        warnings.append("The profile does not support every stated required skill.")
    return {"warnings":warnings}

def run_crm(intake):
    try:
        from langgraph.graph import StateGraph, START, END
    except ImportError as exc:
        raise ValueError("Install requirements-integrations.txt to enable the AI-CRM graph.") from exc
    graph=StateGraph(State)
    graph.add_node("extract",extract)
    graph.add_node("compliance",compliance)
    graph.add_edge(START,"extract")
    graph.add_edge("extract","compliance")
    graph.add_edge("compliance",END)
    result=graph.compile().invoke({"intake":intake,"fields":{},"warnings":[]})
    return {"fields":result["fields"],"warnings":result["warnings"],"status":"needs_review" if result["warnings"] else "structured_draft"}
