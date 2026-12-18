import hashlib
import shutil
import tempfile
from pathlib import Path

from fastapi import APIRouter, HTTPException, UploadFile
from PIL import Image

from app.preprocess.media import detect_kind, extract_frames, has_audio
from app.preprocess.ocr import read_text
from app.preprocess.transcribe import transcribe

PROCESSED_DIR = Path("/data/processed")
MAX_BYTES = 200 * 1024**2

router = APIRouter(tags=["preprocess"])


@router.post("/preprocess")
def preprocess(file: UploadFile) -> dict:
    """Convertit une image, une vidéo ou un audio en texte exploitable."""
    if file.size is not None and file.size > MAX_BYTES:
        raise HTTPException(413, "Fichier trop volumineux (200 Mo maximum).")

    with tempfile.NamedTemporaryFile() as tmp:
        shutil.copyfileobj(file.file, tmp)
        tmp.flush()
        tmp.seek(0)
        digest = hashlib.file_digest(tmp, "sha256").hexdigest()
        try:
            kind = detect_kind(tmp.name)
        except ValueError as exc:
            raise HTTPException(415, str(exc)) from exc

        result = {
            "sha256": digest,
            "kind": kind,
            "transcript": None,
            "ocr_text": None,
            "frames": [],
        }
        if kind == "image":
            with Image.open(tmp.name) as image:
                result["ocr_text"] = read_text(image)
        elif kind == "audio":
            result["transcript"] = transcribe(tmp.name)
        else:
            out_dir = PROCESSED_DIR / digest
            result["frames"] = extract_frames(tmp.name, out_dir)
            texts = []
            for item in result["frames"]:
                with Image.open(out_dir / item["file"]) as image:
                    item["ocr_text"] = read_text(image)
                # Un bandeau reste affiché sur plusieurs images : pas de doublon.
                if item["ocr_text"] and item["ocr_text"] not in texts:
                    texts.append(item["ocr_text"])
            result["ocr_text"] = "\n".join(texts)
            if has_audio(tmp.name):
                result["transcript"] = transcribe(tmp.name)
    return result
