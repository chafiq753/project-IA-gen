from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from app.agents.extractor import extract_claims
from app.agents.judge import judge
from app.agents.researcher import ClaimInput, research
from app.forensics import preprocess_media, read_provenance

MAX_CLAIMS = 5


class State(TypedDict, total=False):
    text: str
    claim_date: str
    excluded_domains: list[str]
    media_name: str
    media: bytes
    preprocessed: dict | None
    full_text: str
    claims: list[dict]
    ignored_claims: int
    evidence: list[dict]
    forensics: dict
    verdicts: list[dict]


def preprocess_node(state: State) -> dict:
    media = None
    if state.get("media"):
        media = preprocess_media(state["media_name"], state["media"])
    parts = [state.get("text", "")]
    if media:
        parts += [(media["transcript"] or {}).get("text", ""), media["ocr_text"] or ""]
    return {"preprocessed": media, "full_text": "\n\n".join(p for p in parts if p.strip())}


def extract_node(state: State) -> dict:
    if not state["full_text"]:
        return {"claims": [], "ignored_claims": 0}
    claims = extract_claims(state["full_text"])["claims"]
    return {
        "claims": claims[:MAX_CLAIMS],
        "ignored_claims": max(0, len(claims) - MAX_CLAIMS),
    }


def research_node(state: State) -> dict:
    claims = [ClaimInput(claim=c["claim"], claim_fr=c["claim_fr"]) for c in state["claims"]]
    excluded = frozenset(state.get("excluded_domains", []))
    return {"evidence": research(claims, excluded)["results"]}


def forensics_node(state: State) -> dict:
    """Provenance seule ; les détecteurs CLIP et AASIST restent à ajouter."""
    if not state.get("media"):
        return {"forensics": {"status": "sans_objet"}}
    provenance = read_provenance(state["media_name"], state["media"])
    return {"forensics": {"status": "provenance_seule", "provenance": provenance}}


def judge_node(state: State) -> dict:
    return {"verdicts": judge(state["evidence"], state.get("claim_date"))["verdicts"]}


def build_graph():
    graph = StateGraph(State)
    graph.add_node("preprocess", preprocess_node)
    graph.add_node("extract", extract_node)
    graph.add_node("research", research_node)
    graph.add_node("forensic_analysis", forensics_node)
    graph.add_node("judge", judge_node)

    graph.add_edge(START, "preprocess")
    # Deux branches parallèles ; le juge attend la fin des deux.
    graph.add_edge("preprocess", "extract")
    graph.add_edge("extract", "research")
    graph.add_edge("preprocess", "forensic_analysis")
    graph.add_edge(["research", "forensic_analysis"], "judge")
    graph.add_edge("judge", END)
    return graph.compile()


pipeline = build_graph()
