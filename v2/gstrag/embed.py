"""Embedding — query side local (bge-m3), corpus side offline JSONL hand-off.

CRITICAL INVARIANT (carried from V1): the corpus embed recipe and the query
embedder must use the same model (bge-m3, normalized). The V2 recipe adds the
enrichment fields on the DOCUMENT side only:

    "{title}. {title}. {summary} {keywords} {questions} {text[:1500]}"

Export writes embed_texts_v2.jsonl; embed on the GPU box with bge-m3
(normalize_embeddings=True); import embed_vectors_v2.jsonl into Qdrant.
"""
from __future__ import annotations

import json
import threading
from pathlib import Path

from .config import settings
from .db import get_conn

RECIPE_VERSION = "v2_enriched_1"


def doc_embed_text(row: dict) -> str:
    parts = [f"{row['title']}. {row['title']}."]
    for f in ("summary", "keywords", "questions"):
        v = (row.get(f) or "").replace("\n", " ").strip()
        if v:
            parts.append(v)
    parts.append((row.get("text") or "")[:1500])
    return " ".join(" ".join(parts).split())


# Body-window children (V1-proven; V2 regression fixed 2026-07-04): long
# provisions are only retrievable on tail content (e.g. RCM lives in Section
# 9(3), past the primary's 1500-char head) if windows past the head get their
# own vectors. Qdrant search already collapses child points to the parent
# chunk via the chunk_id payload.
CHILD_POINT_BASE = 10_000_000
_WIN_START = 1500
_WIN_SIZE = 1200
_WIN_OVERLAP = 200
_WIN_MAX = 6
_CHILD_DOC_TYPES = ("act", "rule", "schedule")


def _body_windows(text: str) -> list[str]:
    body = (text or "").strip()
    if len(body) <= _WIN_START:
        return []
    out: list[str] = []
    pos = _WIN_START - _WIN_OVERLAP
    while pos < len(body) and len(out) < _WIN_MAX:
        out.append(body[pos:pos + _WIN_SIZE])
        pos += _WIN_SIZE - _WIN_OVERLAP
    return out


def export_embed_texts(out_path: str | Path | None = None,
                       children_only: bool = False) -> Path:
    default = "embed_texts_v2_children.jsonl" if children_only else "embed_texts_v2.jsonl"
    out = Path(out_path or settings.data_path / default)
    n = n_child = 0
    child_pid = CHILD_POINT_BASE
    with get_conn() as conn, open(out, "w", encoding="utf-8") as f:
        rows = conn.execute(
            "SELECT id, title, summary, keywords, questions, text, doc_type,"
            "       COALESCE(act,'') act, COALESCE(tax_family,'') tax_family,"
            "       COALESCE(instrument_type,'') instrument_type,"
            "       COALESCE(year,0) year"
            " FROM chunks WHERE excluded=0 AND scope='global' ORDER BY id").fetchall()
        for r in rows:
            # 2026-07-10: metadata rides along to become Qdrant payload.
            meta = {k: r[k] for k in ("act", "tax_family", "instrument_type", "year")
                    if r[k]}
            if not children_only:
                f.write(json.dumps({
                    "id": r["id"], "chunk_id": r["id"], "doc_type": r["doc_type"],
                    "meta": meta, "text": doc_embed_text(dict(r)),
                    "recipe": RECIPE_VERSION}) + "\n")
                n += 1
            if r["doc_type"] in _CHILD_DOC_TYPES:
                for win in _body_windows(r["text"]):
                    f.write(json.dumps({
                        "id": child_pid, "chunk_id": r["id"],
                        "doc_type": r["doc_type"], "meta": meta,
                        "text": f"{r['title']}. {win}",
                        "recipe": RECIPE_VERSION + "_child"}) + "\n")
                    child_pid += 1
                    n_child += 1
    print(f"[embed] exported {n} primaries + {n_child} body-window children → {out}")
    return out


def import_vectors(vec_path: str | Path | None = None) -> int:
    """embed_vectors_v2.jsonl lines: {"id": chunk_id, "doc_type": ..., "v": [...]}."""
    from .index.qdrant_index import QdrantIndex
    p = Path(vec_path or settings.data_path / "embed_vectors_v2.jsonl")
    idx = QdrantIndex()
    items, n = [], 0
    with open(p, encoding="utf-8") as f:
        for line in f:
            o = json.loads(line)
            v = o["v"]
            assert len(v) == settings.embed_dim, \
                f"dim {len(v)} != {settings.embed_dim} (recipe/model mismatch?)"
            items.append((o["id"], v, o.get("chunk_id", o["id"]),
                          o.get("doc_type", "act"), o.get("meta") or {}))
            if len(items) >= 2048:
                n += idx.upsert(items); items = []
    if items:
        n += idx.upsert(items)
    print(f"[embed] imported {n} vectors → {settings.qdrant_collection}")
    return n


# ---- query-side local embedder (bge-m3) with a tiny LRU (V1 lesson #16) ----

_model = None
_model_lock = threading.Lock()
_qcache: dict[str, list[float]] = {}
_QCACHE_MAX = 256


def _get_model():
    global _model
    if _model is None:
        with _model_lock:
            if _model is None:
                from sentence_transformers import SentenceTransformer
                device = settings.embed_device
                if device == "auto":
                    device = None
                _model = SentenceTransformer(settings.embed_model, device=device)
    return _model


def embed_query(text: str) -> list[float]:
    key = text[:2000]
    if key in _qcache:
        return _qcache[key]
    vec = _get_model().encode([key], normalize_embeddings=True)[0].tolist()
    if len(_qcache) >= _QCACHE_MAX:
        _qcache.pop(next(iter(_qcache)))
    _qcache[key] = vec
    return vec
