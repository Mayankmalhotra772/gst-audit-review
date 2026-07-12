"""V3 API — FastAPI, /api/v3/*.

Run:  cd v3 && uvicorn gstrag3.api:app --port 8300
Endpoints:
  GET /api/v3/status
  GET /api/v3/search?q=&top_k=&as_of=          → typed hits (grouped cards data)
  GET /api/v3/provision/{node_id}?as_of=       → whole provision + versions + timeline
  GET /api/v3/timeline/{node_id}               → amendment events + notification links
  GET /api/v3/reference/{chunk_id}             → viewer payload
  GET /api/v3/reference/{chunk_id}/pdf         → original/display PDF (highlighted)
"""
from __future__ import annotations

from dataclasses import asdict

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from .config import settings
from .db import get_conn, timeline_for, version_for
from .retriever import retrieve

app = FastAPI(title="GST RAG V3", docs_url="/api/v3/docs", openapi_url="/api/v3/openapi.json")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"],
                   allow_headers=["*"])


@app.get("/api/v3/status")
def status():
    with get_conn() as conn:
        chunks = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        nodes = conn.execute("SELECT COUNT(*) FROM nodes").fetchone()[0]
        amendments = conn.execute("SELECT COUNT(*) FROM amendments").fetchone()[0]
        enriched = conn.execute(
            "SELECT COUNT(*) FROM chunks WHERE enriched_at IS NOT NULL"
            " AND enriched_at NOT LIKE '%#rejected%'").fetchone()[0]
    vectors = 0
    try:
        from .index.qdrant_index import QdrantIndex
        vectors = QdrantIndex().count()
    except Exception:
        pass
    return {"chunks": chunks, "nodes": nodes, "amendments": amendments,
            "enriched": enriched, "vectors": vectors,
            "collection": settings.qdrant_collection}


@app.get("/api/v3/search")
def search(q: str, top_k: int = 5, as_of: str | None = None):
    hits = retrieve(q, top_k=top_k, as_of_date=as_of)
    return {"query": q, "as_of": as_of, "hits": [asdict(h) for h in hits]}


def _node_pk(conn, node_id: str) -> int:
    r = conn.execute("SELECT id FROM nodes WHERE node_id=?", (node_id,)).fetchone()
    if not r:
        raise HTTPException(404, f"node {node_id} not found")
    return r["id"]


@app.get("/api/v3/provision/{node_id:path}")
def provision(node_id: str, as_of: str | None = None):
    """Whole provision by hierarchy id ('cgst_act/s-17'), optionally as of a
    date. Returns the version text, note, children and timeline."""
    with get_conn() as conn:
        pk = _node_pk(conn, node_id)
        n = dict(conn.execute("SELECT * FROM nodes WHERE id=?", (pk,)).fetchone())
        v = version_for(conn, pk, as_of) if as_of else None
        parent = conn.execute(
            "SELECT * FROM chunks WHERE node_id=? AND role='parent'"
            " AND excluded=0 LIMIT 1", (pk,)).fetchone()
        if v is None and parent is None:
            raise HTTPException(404, "no live chunk for node")
        text = v["text"] if v else parent["text"]
        note = v["title_note"] if v else ""
        versions = [dict(r) for r in conn.execute(
            "SELECT version, effective_from, effective_to, reconstruction,"
            " title_note FROM versions WHERE node_id=? ORDER BY version", (pk,))]
        children = [dict(r)["title"] for r in conn.execute(
            "SELECT title FROM chunks WHERE parent_chunk_id=? ORDER BY id",
            (parent["id"],))] if parent else []
        return {"node_id": node_id, "label": n["label"], "heading": n["heading"],
                "act": n["act"], "page_start": n["page_start"],
                "as_of": as_of, "version_note": note, "text": text,
                "versions": versions, "children": children,
                "timeline": timeline_for(conn, pk),
                "chunk_id": parent["id"] if parent else None}


@app.get("/api/v3/timeline/{node_id:path}")
def timeline(node_id: str):
    with get_conn() as conn:
        pk = _node_pk(conn, node_id)
        return {"node_id": node_id, "events": timeline_for(conn, pk)}


@app.get("/api/v3/reference/{chunk_id}")
def reference(chunk_id: int, highlight: bool = True):
    from .reference import resolve_reference
    try:
        rv = resolve_reference(chunk_id, highlight=highlight)
    except KeyError as exc:
        raise HTTPException(404, str(exc))
    return {"chunk_id": rv.chunk_id, "title": rv.title, "doc_type": rv.doc_type,
            "source": rv.source_filename, "page": rv.page,
            "page_end": rv.page_end, "highlighted": rv.highlighted,
            "generated": rv.generated, "snippet": rv.snippet[:1200],
            "pdf_url": f"/api/v3/reference/{chunk_id}/pdf#page={rv.page}"}


@app.get("/api/v3/reference/{chunk_id}/pdf")
def reference_pdf(chunk_id: int, highlight: bool = True):
    from .reference import resolve_reference
    try:
        rv = resolve_reference(chunk_id, highlight=highlight)
    except KeyError as exc:
        raise HTTPException(404, str(exc))
    return FileResponse(rv.pdf_path, media_type="application/pdf",
                        filename=rv.source_filename.replace(".html", ".pdf"))
