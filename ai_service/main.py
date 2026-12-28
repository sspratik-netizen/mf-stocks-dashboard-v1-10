"""AI research API for the MF Stocks Dashboard.

M1 scope: secure OpenAI Responses API connectivity and a grounded research endpoint.
Financial evidence is supplied by the existing Node.js dashboard in a later integration step.
"""
from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from openai import OpenAI
from pydantic import BaseModel, Field

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger("ai-research")

APP_VERSION = "0.1.0"
MODEL = os.getenv("OPENAI_MODEL", "gpt-6.3-astra")
API_TOKEN = os.getenv("AI_SERVICE_TOKEN", "").strip()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()

app = FastAPI(
    title="MF Stocks AI Research API",
    version=APP_VERSION,
    description="Grounded AI research service for the existing MF Stocks Dashboard.",
)

allowed_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-AI-Service-Token"],
)


class Evidence(BaseModel):
    """Evidence collected by the existing dashboard; no provider is invented here."""

    source: str = Field(min_length=1, max_length=200)
    as_of: str = Field(min_length=1, max_length=80)
    metrics: dict[str, Any] = Field(default_factory=dict)
    notes: list[str] = Field(default_factory=list)


class ResearchRequest(BaseModel):
    symbol: str = Field(min_length=1, max_length=30, pattern=r"^[A-Za-z0-9&._-]+$")
    exchange: str = Field(default="NSE", max_length=10)
    question: str = Field(
        default="Summarise the available evidence, strengths, risks and missing information.",
        min_length=5,
        max_length=2000,
    )
    evidence: Evidence


class ResearchResponse(BaseModel):
    symbol: str
    exchange: str
    model: str
    generated_at: str
    evidence_source: str
    evidence_as_of: str
    analysis: str


def verify_service_token(
    x_ai_service_token: str | None = Header(default=None, alias="X-AI-Service-Token"),
) -> None:
    # Local development may omit a token. Set AI_SERVICE_TOKEN on Render to
    # require authenticated Node.js-to-Python requests in deployed environments.
    if API_TOKEN and x_ai_service_token != API_TOKEN:
        raise HTTPException(status_code=401, detail="Invalid AI service token")


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "ok": True,
        "service": "mf-stocks-ai-research",
        "version": APP_VERSION,
        "openai_configured": bool(OPENAI_API_KEY),
        "model": MODEL,
        "service_auth_enabled": bool(API_TOKEN),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.post("/api/ai/research", response_model=ResearchResponse)
def research(
    payload: ResearchRequest,
    _: None = Depends(verify_service_token),
) -> ResearchResponse:
    if not OPENAI_API_KEY:
        raise HTTPException(status_code=503, detail="OpenAI is not configured on the AI service.")

    if not payload.evidence.metrics and not payload.evidence.notes:
        raise HTTPException(
            status_code=422,
            detail="No financial evidence supplied. The dashboard data adapter must provide metrics or notes.",
        )

    client = OpenAI(api_key=OPENAI_API_KEY)
    evidence_text = payload.evidence.model_dump_json(indent=2)
    instructions = (
        "You are an Indian equity research assistant. Analyse only the evidence supplied by the "
        "application. Do not invent prices, ratios, financial results, dates, news, forecasts, or "
        "sources. Clearly label missing information and distinguish reported facts from interpretation. "
        "Do not give personalised buy/sell instructions or guarantee returns. If the evidence is "
        "insufficient for a conclusion, say so. Use concise headings: Evidence summary, Strengths, "
        "Risks, Missing information, and Provisional conclusion."
    )
    user_input = (
        f"Company symbol: {payload.symbol.upper()}\n"
        f"Exchange: {payload.exchange.upper()}\n"
        f"Research question: {payload.question}\n\n"
        f"Verified dashboard evidence (treat as the only factual source):\n{evidence_text}"
    )

    try:
        response = client.responses.create(
            model=MODEL,
            instructions=instructions,
            input=user_input,
            max_output_tokens=1800,
        )
        analysis = (response.output_text or "").strip()
        if not analysis:
            raise RuntimeError("The model returned an empty response.")
    except Exception:
        logger.exception("OpenAI research request failed for %s", payload.symbol)
        raise HTTPException(status_code=502, detail="AI research request failed. Check service logs.")

    return ResearchResponse(
        symbol=payload.symbol.upper(),
        exchange=payload.exchange.upper(),
        model=MODEL,
        generated_at=datetime.now(timezone.utc).isoformat(),
        evidence_source=payload.evidence.source,
        evidence_as_of=payload.evidence.as_of,
        analysis=analysis,
    )
