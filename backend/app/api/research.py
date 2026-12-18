from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.agents.researcher import ClaimInput, research
from app.llm import LLMError
from app.search.web import SearchError

router = APIRouter(tags=["research"])


class ResearchRequest(BaseModel):
    claims: list[ClaimInput] = Field(max_length=10)


@router.post("/research")
def search_evidence(request: ResearchRequest) -> dict:
    """Cherche des sources pour chaque affirmation."""
    try:
        return research(request.claims)
    except LLMError as exc:
        raise HTTPException(503, f"Modèle de langage indisponible : {exc}") from exc
    except SearchError as exc:
        raise HTTPException(503, f"Recherche indisponible : {exc}") from exc
