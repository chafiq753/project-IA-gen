import os

import torch
from faster_whisper import WhisperModel

from app.gpu import exclusive_model

WHISPER_MODEL = os.getenv("WHISPER_MODEL", "large-v3-turbo")


def _load() -> WhisperModel:
    if torch.cuda.is_available():
        return WhisperModel(WHISPER_MODEL, device="cuda", compute_type="int8_float16")
    return WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")


def transcribe(path: str) -> dict:
    """Transcrit la piste audio ; la langue est détectée automatiquement."""
    with exclusive_model(_load, lambda m: m.model.unload_model()) as model:
        # vad_filter écarte les silences, sur lesquels Whisper invente du texte.
        segments, info = model.transcribe(path, vad_filter=True)
        items = [
            {"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip()}
            for s in segments
        ]
    return {
        "model": WHISPER_MODEL,
        "language": info.language if items else None,
        "language_probability": round(info.language_probability, 3) if items else None,
        "text": " ".join(item["text"] for item in items),
        "segments": items,
    }
