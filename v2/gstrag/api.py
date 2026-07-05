"""V2 FastAPI app — mountable standalone (`uvicorn gstrag.api:app`) or as a
router inside the V1 backend (`from gstrag.api import router`, prefix /api/v2)
without touching V1 code."""
from __future__ import annotations

from fastapi import APIRouter, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse

from .config import settings
from .db import chunk_count, get_conn, init_db

router = APIRouter(prefix="/api/v2", tags=["v2"])


@router.get("/status")
def status():
    init_db()
    with get_conn() as conn:
        by_type = dict(conn.execute(
            "SELECT doc_type, COUNT(*) FROM chunks GROUP BY doc_type").fetchall())
        enriched = conn.execute(
            "SELECT COUNT(*) FROM chunks WHERE enriched_at IS NOT NULL").fetchone()[0]
        edges = conn.execute("SELECT COUNT(*) FROM citation_edges").fetchone()[0]
        srcs = conn.execute("SELECT corpus, COUNT(*) FROM sources GROUP BY corpus").fetchall()
    from .index.qdrant_index import QdrantIndex
    return {"config": settings.echo(), "chunks": chunk_count(),
            "chunks_by_type": by_type, "enriched": enriched,
            "citation_edges": edges, "sources": dict(srcs),
            "vectors": QdrantIndex().count()}


@router.post("/ingest")
def ingest(corpus: str = Query("all", pattern="^(all|statute|guidance|judgments)$"),
           limit: int | None = None):
    from . import ingest as ing
    if corpus == "statute":
        return ing.ingest_statute_dir()
    if corpus == "guidance":
        return ing.ingest_guidance_html_dir(limit=limit)
    if corpus == "judgments":
        return ing.ingest_judgments_dir(limit=limit)
    return ing.ingest_all(judgment_limit=limit)


@router.post("/enrich")
def enrich(limit: int | None = None):
    from .enrich import enrich_pending
    return enrich_pending(limit=limit)


@router.get("/search")
def search(q: str, k: int = 4, as_of: str | None = None, scope: str | None = None):
    from .retriever import retrieve
    hits = retrieve(q, top_k=k, as_of_date=as_of, scope=scope)
    return {"query": q, "as_of": as_of, "hits": [{
        "chunk_id": h.chunk_id, "reference": h.reference, "doc_type": h.doc_type,
        "score": h.score, "page_start": h.page_start, "page_end": h.page_end,
        "text": h.text[:600],
        "expanded": [{"title": e["title"], "text": e["text"][:300]}
                     for e in h.expanded],
    } for h in hits]}


@router.get("/reference/{chunk_id}")
def reference(chunk_id: int, highlight: bool = True):
    """GST Reference panel payload: original doc name, exact page(s),
    snippet, and the URL of the (highlighted) full PDF."""
    from .reference import resolve_reference
    try:
        rv = resolve_reference(chunk_id, highlight=highlight)
    except KeyError as exc:
        raise HTTPException(404, str(exc))
    return {"chunk_id": rv.chunk_id, "title": rv.title, "doc_type": rv.doc_type,
            "document_name": rv.source_filename,
            "page": rv.page, "page_end": rv.page_end,
            "highlighted": rv.highlighted, "generated_display_pdf": rv.generated,
            "snippet": rv.snippet,
            "pdf_url": f"/api/v2/reference/{rv.chunk_id}/pdf"
                       f"?highlight={'1' if highlight else '0'}"
                       f"#page={rv.page}"}


@router.get("/reference/{chunk_id}/pdf")
def reference_pdf(chunk_id: int, highlight: bool = True):
    """The complete original document (highlight annotations baked in when
    possible). The frontend opens it at `page` from the metadata endpoint —
    standard viewers honor the #page=N fragment."""
    from pathlib import Path

    from .reference import resolve_reference
    try:
        rv = resolve_reference(chunk_id, highlight=highlight)
    except KeyError as exc:
        raise HTTPException(404, str(exc))
    p = Path(rv.pdf_path)
    if not p.exists():
        raise HTTPException(404, "source document missing on disk")
    return FileResponse(p, media_type="application/pdf",
                        filename=rv.source_filename
                        if p.suffix == ".pdf" else f"{rv.source_filename}.pdf",
                        headers={"X-Open-Page": str(rv.page),
                                 "X-Highlighted": str(rv.highlighted).lower()})


@router.get("/gap-report")
def gap_report():
    from .citations import unresolved_report
    with get_conn() as conn:
        return {"report_markdown": unresolved_report(conn)}


def create_app() -> FastAPI:
    app = FastAPI(title="GST Audit Review V2")
    init_db()
    print(settings.echo())
    app.include_router(router)
    return app


app = create_app()
