from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.agents.extractor import extract_claims
from app.llm import LLMError

router = APIRouter(tags=["claims"])


class Post(BaseModel):
    text: str = Field(min_length=1, max_length=20_000)


@router.post("/claims")
def claims(post: Post) -> dict:
    """Extrait les affirmations vérifiables d'un texte."""
    try:
        return extract_claims(post.text)
    except LLMError as exc:
        raise HTTPException(503, f"Modèle de langage indisponible : {exc}") from exc
