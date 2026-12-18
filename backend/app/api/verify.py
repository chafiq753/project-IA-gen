from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, UploadFile

from app.forensics import ForensicsError
from app.graph.pipeline import pipeline
from app.llm import LLMError
from app.search.web import SearchError

router = APIRouter(tags=["verify"])


@router.post("/verify")
def verify(
    text: Annotated[str, Form(max_length=20_000)] = "",
    file: UploadFile | None = None,
) -> dict:
    """Vérifie un post complet : texte, média, ou les deux."""
    if not text.strip() and file is None:
        raise HTTPException(422, "Fournir un texte, un fichier ou les deux.")
    state = {"text": text}
    if file is not None:
        state |= {"media_name": file.filename or "media", "media": file.file.read()}
    try:
        result = pipeline.invoke(state)
    except ForensicsError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc
    except LLMError as exc:
        raise HTTPException(503, f"Modèle de langage indisponible : {exc}") from exc
    except SearchError as exc:
        raise HTTPException(503, f"Recherche indisponible : {exc}") from exc
    result.pop("media", None)
    return result
