from fastapi import APIRouter, HTTPException, UploadFile

from app.forensics import ForensicsError, preprocess_media

router = APIRouter(tags=["preprocess"])


@router.post("/preprocess")
def preprocess(file: UploadFile) -> dict:
    """Transmet le média au service forensics (Whisper, OCR, frames)."""
    try:
        return preprocess_media(file.filename or "media", file.file)
    except ForensicsError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc
