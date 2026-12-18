import shutil
import tempfile

from fastapi import APIRouter, UploadFile

from app.provenance.analyze import analyze_provenance

router = APIRouter(tags=["provenance"])


@router.post("/provenance")
def provenance(file: UploadFile) -> dict:
    """Lit l'origine déclarée d'un fichier (C2PA, EXIF, XMP)."""
    with tempfile.NamedTemporaryFile() as tmp:
        shutil.copyfileobj(file.file, tmp)
        tmp.flush()
        return analyze_provenance(tmp.name, file.filename or "media")
