"""S7 — embeddings. Query side local bge-m3; corpus side offline JSONL.
Recipe (plan.md S7): title + path + enrichment fields + text head."""
from __future__ import annotations

import json
import threading
from pathlib import Path

from .config import settings
from .db import get_conn

RECIPE_VERSION = "v3_hier_1"


def doc_embed_text(r: dict) -> str:
    parts = [f"{r['title']}.", f"{r.get('path') or ''}."]
    for f in ("resolved_refs", "summary", "keywords", "aliases", "questions"):
        v = (r.get(f) or "").replace("\n", " ").strip()
        if v:
            parts.append(v)
    parts.append((r.get("text") or "")[:1500])
    return " ".join(" ".join(parts).split())


def export_embed_texts(out_path: str | Path | None = None) -> Path:
    out = Path(out_path or settings.data_path / "embed_texts_v3.jsonl")
    n = 0
    with get_conn() as conn, open(out, "w", encoding="utf-8") as f:
        rows = conn.execute(
            "SELECT id, title, path, summary, keywords, questions,"
            " resolved_refs, aliases, text, doc_type, role, act, tax_family,"
            " instrument_type, year FROM chunks"
            " WHERE excluded=0 AND scope='global' ORDER BY id").fetchall()
        for r in rows:
            meta = {k: r[k] for k in ("act", "tax_family", "instrument_type",
                                      "year", "role") if r[k]}
            f.write(json.dumps({"id": r["id"], "chunk_id": r["id"],
                                "doc_type": r["doc_type"], "meta": meta,
                                "text": doc_embed_text(dict(r)),
                                "recipe": RECIPE_VERSION}) + "\n")
            n += 1
    print(f"[embed] exported {n} → {out}")
    return out


def import_vectors(vec_path: str | Path | None = None) -> int:
    from .index.qdrant_index import QdrantIndex
    p = Path(vec_path or settings.data_path / "embed_vectors_v3.jsonl")
    idx = QdrantIndex()
    items, n = [], 0
    with open(p, encoding="utf-8") as f:
        for line in f:
            o = json.loads(line)
            assert len(o["v"]) == settings.embed_dim
            items.append((o["id"], o["v"], o.get("chunk_id", o["id"]),
                          o.get("doc_type", "act"), o.get("meta") or {}))
            if len(items) >= 2048:
                n += idx.upsert(items); items = []
    if items:
        n += idx.upsert(items)
    print(f"[embed] imported {n} → {settings.qdrant_collection}")
    return n


_model = None
_lock = threading.Lock()
_cache: dict[str, list[float]] = {}


def embed_query(text: str) -> list[float]:
    global _model
    key = text[:2000]
    if key in _cache:
        return _cache[key]
    if _model is None:
        with _lock:
            if _model is None:
                from sentence_transformers import SentenceTransformer
                _model = SentenceTransformer(settings.embed_model)
    v = _model.encode([key], normalize_embeddings=True)[0].tolist()
    if len(_cache) >= 256:
        _cache.pop(next(iter(_cache)))
    _cache[key] = v
    return v
