from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .db import init_db
from .rag.store import collection_count
from .routers import documents, paragraphs, rag

app = FastAPI(title="GST Audit Review API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin, "http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def _startup():
    init_db()


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "llm_model": settings.openrouter_model,
        "llm_configured": bool(settings.openrouter_api_key),
        "indexed_chunks": collection_count(),
    }


app.include_router(rag.router)
app.include_router(documents.router)
app.include_router(paragraphs.router)
