"""FastAPI application entrypoint. Spec §10.

Structured logging, request-id tracing, versioned API, OpenAPI docs. Never exposes secrets or DB
connection strings. Run:  uvicorn app.main:app --host 0.0.0.0 --port 8080
"""
from __future__ import annotations

import time
import uuid

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.routes import chat, documents, health, retrieval
from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger

configure_logging()
log = get_logger("api")

app = FastAPI(
    title="ChatterBox RAG",
    version=get_settings().pipeline_version,
    description="Production multimodal RAG over ChatterBox lessons.",
)

API_V1 = "/api/v1"
app.include_router(health.router, prefix=API_V1)
app.include_router(documents.router, prefix=API_V1)
app.include_router(retrieval.router, prefix=API_V1)
app.include_router(chat.router, prefix=API_V1)


@app.middleware("http")
async def request_context(request: Request, call_next):
    request_id = request.headers.get("x-request-id", uuid.uuid4().hex[:12])
    start = time.time()
    try:
        response = await call_next(request)
    except Exception:
        log.exception("unhandled error", extra={"request_id": request_id})
        return JSONResponse(status_code=500, content={"detail": "internal error", "request_id": request_id})
    latency = int((time.time() - start) * 1000)
    log.info(
        "%s %s -> %s", request.method, request.url.path, response.status_code,
        extra={"request_id": request_id, "latency_ms": latency},
    )
    response.headers["x-request-id"] = request_id
    return response


@app.get("/")
def root():
    return {"service": "chatterbox-rag", "docs": "/docs", "api": API_V1}
