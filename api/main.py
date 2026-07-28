"""FastAPI application — wraps the LangGraph pipeline."""

import os

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from api.models import ChatRequest, ChatResponse
from db.constants import DEFAULT_DOMAIN
from graph.pipeline import run_pipeline

load_dotenv()

app = FastAPI(title="Biased AI API")

DEFAULT_ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://localhost:3000",
]
VERCEL_ORIGIN_REGEX = r"https://.*\.vercel\.app"

_extra_origins_env = os.getenv("ALLOWED_ORIGINS", "")
_extra_origins = [origin.strip() for origin in _extra_origins_env.split(",") if origin.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=DEFAULT_ALLOWED_ORIGINS + _extra_origins,
    allow_origin_regex=VERCEL_ORIGIN_REGEX,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict:
    """No auth, no logic — just confirms the API is up."""
    return {"status": "ok", "domain": DEFAULT_DOMAIN}


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    """Runs the full LangGraph pipeline for one user message.

    Pipeline errors (a candidate that failed to score, a generation that
    failed to parse, etc.) are expected operating conditions, not server
    errors — they come back as HTTP 200 with the error field populated so
    the frontend can display them, rather than as a 500.
    """
    message = request.message.strip()
    print(f"/chat: received message: {message[:100]!r}")

    if not message:
        raise HTTPException(status_code=400, detail="message must not be empty")

    try:
        result = run_pipeline(message, request.domain)
    except Exception as exc:
        print(f"/chat: unexpected exception from run_pipeline: {exc}")
        response = ChatResponse(error="internal error", domain=request.domain)
        print(f"/chat: response perspective_count={response.perspective_count}")
        return response

    result = result or {}

    if result.get("error"):
        response = ChatResponse(
            error=result["error"],
            domain=result.get("domain", request.domain),
            low_confidence=result.get("low_confidence", False),
        )
        print(f"/chat: response perspective_count={response.perspective_count}")
        return response

    try:
        response = ChatResponse(**result)
    except Exception as exc:
        print(f"/chat: failed to parse pipeline result into ChatResponse: {exc}")
        response = ChatResponse(error="internal error", domain=request.domain)

    print(f"/chat: response perspective_count={response.perspective_count}")
    return response
