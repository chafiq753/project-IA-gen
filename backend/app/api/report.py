from typing import Literal

from fastapi import APIRouter, Response
from pydantic import BaseModel, HttpUrl

from app.report.render import render_pdf

router = APIRouter(tags=["report"])


class ReportCitation(BaseModel):
    url: HttpUrl
    title: str
    source_type: Literal["fact_checker", "official", "encyclopedia", "social", "other"]
    quote: str


class ReportVerdict(BaseModel):
    claim: str
    claim_fr: str
    verdict: Literal["vrai", "faux", "trompeur", "non_verifiable"]
    confidence: float | None
    explanation: str
    citations: list[ReportCitation]


class ReportRequest(BaseModel):
    """Résultat de /verify ; les champs inutiles au rapport sont ignorés."""

    full_text: str
    media_name: str | None = None
    preprocessed: dict | None = None
    verdicts: list[ReportVerdict]
    ignored_claims: int = 0
    forensics: dict


@router.post("/report", response_class=Response)
def report(request: ReportRequest) -> Response:
    """Convertit un résultat de /verify en rapport PDF."""
    return Response(
        render_pdf(request.model_dump(mode="json")),
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="rapport.pdf"'},
    )
