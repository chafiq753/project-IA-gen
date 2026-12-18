from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.config import GEMINI_API_KEY, GEMINI_MODELS

API_URL = "https://generativelanguage.googleapis.com/v1beta/models"
TIMEOUT = httpx.Timeout(90, connect=10)

T = TypeVar("T", bound=BaseModel)


class LLMError(RuntimeError):
    """Aucun modèle n'a fourni de réponse exploitable."""


def _http_error(response: httpx.Response) -> str:
    """Distingue le quota quotidien, inutile à réessayer, des limites passagères."""
    if response.status_code == 429 and "PerDay" in response.text:
        return "quota quotidien épuisé"
    return f"HTTP {response.status_code}"


def generate(system: str, prompt: str, schema: type[T]) -> tuple[T, str]:
    """Interroge Gemini et retourne (réponse conforme au schéma, modèle utilisé)."""
    if not GEMINI_API_KEY:
        raise LLMError("GEMINI_API_KEY absente du fichier .env.")

    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseJsonSchema": schema.model_json_schema(),
        },
    }
    errors = []
    # Les réessais de connexion couvrent les coupures DNS passagères.
    with httpx.Client(
        transport=httpx.HTTPTransport(retries=4),
        headers={"x-goog-api-key": GEMINI_API_KEY},
        timeout=TIMEOUT,
    ) as client:
        for model in GEMINI_MODELS:
            try:
                response = client.post(f"{API_URL}/{model}:generateContent", json=body)
                response.raise_for_status()
                parts = response.json()["candidates"][0]["content"]["parts"]
                text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
                return schema.model_validate_json(text), model
            except httpx.HTTPStatusError as exc:
                errors.append(f"{model} : {_http_error(exc.response)}")
            except httpx.HTTPError as exc:
                errors.append(f"{model} : {type(exc).__name__}")
            except (KeyError, IndexError, ValueError, ValidationError):
                # Réponse bloquée, tronquée ou non conforme.
                errors.append(f"{model} : réponse inexploitable")
    raise LLMError(" ; ".join(errors))
