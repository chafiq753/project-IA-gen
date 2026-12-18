import mimetypes

from PIL import Image, UnidentifiedImageError

from app.provenance.credentials import read_c2pa
from app.provenance.metadata import read_metadata

NOTE = (
    "Ces informations sont déclaratives. Leur absence ne prouve rien : la plupart "
    "des plateformes les suppriment à la publication."
)


def analyze_provenance(path: str, filename: str) -> dict:
    """Analyse l'origine déclarée d'un fichier : C2PA et métadonnées."""
    try:
        with Image.open(path) as image:
            mime_type = image.get_format_mimetype()
        metadata = read_metadata(path)
    except (UnidentifiedImageError, OSError, SyntaxError):
        mime_type, metadata = mimetypes.guess_type(filename)[0], None

    c2pa = read_c2pa(path, mime_type or "application/octet-stream")
    signals = list(metadata["ai_signals"]) if metadata else []
    if c2pa["status"] == "valid" and c2pa["ai_use"]:
        signals.insert(0, f"C2PA : contenu IA ({c2pa['ai_use']})")
    return {
        "c2pa": c2pa,
        "metadata": metadata,
        "ai_declared": bool(signals),
        "ai_signals": signals,
        "note": NOTE,
    }
