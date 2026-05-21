"""FastAPI application entrypoint.

Run locally with::

    uvicorn backend.api.main:app --reload
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend import __version__
from backend.api.routes import market, stocks
from backend.models.schemas import DISCLAIMER
from backend.utils.config import get_settings
from backend.utils.logging import configure_logging, get_logger

settings = get_settings()
configure_logging(settings.log_level)
logger = get_logger(__name__)

app = FastAPI(
    title="Omen — AI Market Trend Analyzer",
    version=__version__,
    description=(
        "AI financial research assistant: deterministic market analytics, "
        "technical indicators, and (in later phases) AI-generated summaries.\n\n"
        f"**{DISCLAIMER}**"
    ),
)

# CORS — permissive for local development; tighten before any public deploy.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
)

app.include_router(stocks.router)
app.include_router(market.router)


@app.get("/", tags=["meta"], summary="API metadata")
def root() -> dict:
    """Return basic API metadata and the standing disclaimer."""
    return {
        "name": "Omen — AI Market Trend Analyzer",
        "version": __version__,
        "phase": "Phase 1 — Core Data Pipeline",
        "docs": "/docs",
        "disclaimer": DISCLAIMER,
    }


@app.get("/health", tags=["meta"], summary="Liveness check")
def health() -> dict:
    """Liveness probe used by local tooling and (later) Azure health checks."""
    return {"status": "ok"}


@app.on_event("startup")
def _log_startup() -> None:
    providers = "yfinance"
    if settings.has_finnhub:
        providers += ", finnhub"
    if settings.has_alphavantage:
        providers += ", alphavantage"
    logger.info("Omen API v%s started. Active providers: %s", __version__, providers)
