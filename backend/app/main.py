from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .db import init_db
from .rag.store import section_count
from .routers import chat, documents, paragraphs, rag
from .services.chat_store import ensure_tables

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
    ensure_tables()          # chatbot tables (same app.db, additive only)


@app.get("/api/health")
def health():
    from .providers.registry import get_generator
    gen = get_generator()
    return {
        "status": "ok",
        "llm_model": gen.model,
        "llm_configured": gen.configured,
        "indexed_chunks": section_count(),
    }


import os
import sys
from pathlib import Path

v2_path = str(Path(__file__).resolve().parents[2] / "v2")
if v2_path not in sys.path:
    sys.path.insert(0, v2_path)

try:
    from gstrag.api import router as v2_router
    app.include_router(v2_router)
except Exception as exc:
    print(f"[V2 Router Mount Warning]: {exc}")

app.include_router(rag.router)
app.include_router(documents.router)
app.include_router(paragraphs.router)
app.include_router(chat.router)

