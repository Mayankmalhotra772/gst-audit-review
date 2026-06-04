"""Hybrid retrieval for audit paragraphs: dense (embeddings) + sparse (BM25),
combined with Reciprocal Rank Fusion (RRF). Falls back to dense-only if BM25
is unavailable. Re-uses the existing ChromaDB index — no re-ingest needed.
"""
from __future__ import annotations

import re
import threading
from dataclasses import dataclass

from ..config import settings
from .store import get_collection

RRF_K = 60  # standard RRF damping constant

# ChromaDB + onnxruntime are not thread-safe. Bulk generation calls retrieve()
# from multiple worker threads, so serialize all index access behind one lock.
_RETRIEVE_LOCK = threading.Lock()


@dataclass
class Hit:
    text: str
    reference: str
    source: str
    score: float


# ----------------------------------------------------------------- BM25 index
_bm25 = None
_bm25_ids: list[str] = []
_corpus: dict[str, dict] = {}
_bm25_count = -1


def _tokenize(text: str) -> list[str]:
    # Keep alphanumerics so statute tokens (16, 4, 74a, rfd) survive.
    return re.findall(r"[a-z0-9]+", text.lower())


def _ensure_bm25() -> bool:
    """Build/refresh the in-memory BM25 index from the Chroma collection.
    Returns False if BM25 can't be used (then caller does dense-only)."""
    global _bm25, _bm25_ids, _corpus, _bm25_count
    try:
        from rank_bm25 import BM25Okapi
    except Exception:
        return False

    col = get_collection()
    count = col.count()
    if _bm25 is not None and count == _bm25_count:
        return True
    if count == 0:
        return False

    data = col.get(include=["documents", "metadatas"])
    ids = data.get("ids", []) or []
    docs = data.get("documents", []) or []
    metas = data.get("metadatas", []) or []

    corpus: dict[str, dict] = {}
    tokenized: list[list[str]] = []
    ordered_ids: list[str] = []
    for _id, doc, meta in zip(ids, docs, metas):
        corpus[_id] = {
            "text": doc,
            "reference": (meta or {}).get("reference", "GST Acts & Rules"),
            "source": (meta or {}).get("source", ""),
        }
        tokenized.append(_tokenize(doc))
        ordered_ids.append(_id)

    _bm25 = BM25Okapi(tokenized)
    _bm25_ids = ordered_ids
    _corpus = corpus
    _bm25_count = count
    return True


# --------------------------------------------------------------- public API
def retrieve(query: str, top_k: int | None = None) -> list[Hit]:
    # Serialize all index access — ChromaDB/onnxruntime/BM25 globals aren't
    # thread-safe and bulk generation calls this from worker threads.
    with _RETRIEVE_LOCK:
        return _retrieve_locked(query, top_k)


def _retrieve_locked(query: str, top_k: int | None = None) -> list[Hit]:
    top_k = top_k or settings.top_k
    col = get_collection()
    if col.count() == 0:
        return []

    pool = max(top_k * 3, 10)  # candidates per retriever before fusion

    # Dense candidates.
    res = col.query(
        query_texts=[query],
        n_results=pool,
        include=["documents", "metadatas", "distances"],
    )
    dense_ids = (res.get("ids") or [[]])[0]
    dense_docs = (res.get("documents") or [[]])[0]
    dense_metas = (res.get("metadatas") or [[]])[0]

    # Keep a meta map so we can render any fused id even without BM25.
    info: dict[str, dict] = {}
    for _id, doc, meta in zip(dense_ids, dense_docs, dense_metas):
        info[_id] = {
            "text": doc,
            "reference": (meta or {}).get("reference", "GST Acts & Rules"),
            "source": (meta or {}).get("source", ""),
        }

    # Sparse candidates (BM25). Dense-only fallback if unavailable.
    sparse_ids: list[str] = []
    if _ensure_bm25():
        scores = _bm25.get_scores(_tokenize(query))  # type: ignore[union-attr]
        ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
        sparse_ids = [_bm25_ids[i] for i in ranked[:pool]]
        info.update({i: _corpus[i] for i in sparse_ids if i in _corpus})
    else:
        # No BM25 -> pure dense, preserve original behaviour.
        return [
            Hit(text=info[i]["text"], reference=info[i]["reference"],
                source=info[i]["source"], score=round(1.0 - float(d), 4))
            for i, d in zip(dense_ids, (res.get("distances") or [[]])[0])
        ][:top_k]

    # Reciprocal Rank Fusion.
    fused: dict[str, float] = {}
    for rank, _id in enumerate(dense_ids):
        fused[_id] = fused.get(_id, 0.0) + 1.0 / (RRF_K + rank + 1)
    for rank, _id in enumerate(sparse_ids):
        fused[_id] = fused.get(_id, 0.0) + 1.0 / (RRF_K + rank + 1)

    order = sorted(fused, key=lambda i: fused[i], reverse=True)[:top_k]
    hits: list[Hit] = []
    for _id in order:
        meta = info.get(_id) or _corpus.get(_id)
        if not meta:
            continue
        hits.append(
            Hit(text=meta["text"], reference=meta["reference"],
                source=meta["source"], score=round(fused[_id], 5))
        )
    return hits
