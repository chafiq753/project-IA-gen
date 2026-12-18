import httpx
from fastapi import APIRouter, HTTPException

from app.config import FORENSICS_URL

router = APIRouter(prefix="/health", tags=["health"])


@router.get("")
def health() -> dict:
    return {"status": "ok", "service": "backend"}


@router.get("/forensics")
def forensics_health() -> dict:
    """Relaie l'état du service forensics ; 503 s'il est injoignable ou en erreur."""
    try:
        response = httpx.get(f"{FORENSICS_URL}/health", timeout=10)
        response.raise_for_status()
        return response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(
            status_code=503, detail=f"Service forensics indisponible : {exc}"
        ) from exc
