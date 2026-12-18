from typing import BinaryIO

import httpx

from app.config import FORENSICS_URL

# Le premier appel télécharge les poids de Whisper.
TIMEOUT = httpx.Timeout(900, connect=10)


class ForensicsError(RuntimeError):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code


def _post(path: str, name: str, content: BinaryIO | bytes) -> dict:
    try:
        response = httpx.post(
            f"{FORENSICS_URL}{path}",
            files={"file": (name, content)},
            timeout=TIMEOUT,
        )
    except httpx.HTTPError as exc:
        raise ForensicsError(503, f"Service forensics indisponible : {exc}") from exc
    if response.status_code in (413, 415):
        raise ForensicsError(response.status_code, response.json()["detail"])
    if response.is_error:
        raise ForensicsError(
            502, f"Erreur du service forensics ({response.status_code})."
        )
    return response.json()


def preprocess_media(name: str, content: BinaryIO | bytes) -> dict:
    """Fait convertir un média en texte (Whisper, OCR, frames)."""
    return _post("/preprocess", name, content)


def read_provenance(name: str, content: BinaryIO | bytes) -> dict:
    """Fait lire l'origine déclarée d'un média (C2PA, métadonnées)."""
    return _post("/provenance", name, content)
