import unicodedata
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from jinja2 import Environment, FileSystemLoader
from weasyprint import HTML

TIMEZONE = ZoneInfo("Africa/Casablanca")
VERDICTS = {
    "vrai": "Vrai",
    "faux": "Faux",
    "trompeur": "Trompeur",
    "non_verifiable": "Non vérifiable",
}
SOURCE_TYPES = {
    "fact_checker": "fact-checker",
    "official": "source officielle",
    "encyclopedia": "encyclopédie",
    "social": "réseau social",
    "other": "autre source",
}
C2PA_STATUS = {
    "absent": "aucun manifeste",
    "valid": "signature valide",
    "invalid": "signature invalide : fichier modifié après signature",
    "unreadable": "illisible",
}

# L'échappement automatique neutralise tout HTML présent dans le post.
_env = Environment(loader=FileSystemLoader(Path(__file__).parent), autoescape=True)


def text_direction(text: str) -> str:
    """Sens d'après la première lettre : WeasyPrint ignore dir="auto"."""
    for char in text:
        kind = unicodedata.bidirectional(char)
        if kind in ("R", "AL"):
            return "rtl"
        if kind == "L":
            return "ltr"
    return "ltr"


_env.filters["direction"] = text_direction


def render_pdf(result: dict) -> bytes:
    """Produit le rapport PDF à partir d'un résultat de /verify."""
    html = _env.get_template("report.html").render(
        result=result,
        generated_at=datetime.now(TIMEZONE).strftime("%d/%m/%Y à %H:%M (UTC%z)"),
        verdict_labels=VERDICTS,
        source_labels=SOURCE_TYPES,
        c2pa_labels=C2PA_STATUS,
    )
    return HTML(string=html).write_pdf()
