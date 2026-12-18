import logging

from fastapi import FastAPI

from app.api.claims import router as claims_router
from app.api.health import router as health_router
from app.api.preprocess import router as preprocess_router
from app.api.report import router as report_router
from app.api.research import router as research_router
from app.api.verify import router as verify_router

# Journalise les moteurs de recherche qui ont répondu.
logging.basicConfig(level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)

app = FastAPI(title="FactCheck Agent - Backend")
app.include_router(health_router)
app.include_router(preprocess_router)
app.include_router(claims_router)
app.include_router(research_router)
app.include_router(verify_router)
app.include_router(report_router)
