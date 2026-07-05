"""Cross-encoder reranker — remote GPU first (persistent HTTP session + one
retry, V1 lesson #14), local CrossEncoder fallback, fused-order last resort.
Candidate text includes the V2 enrichment summary."""
from __future__ import annotations

import threading

from .config import settings

_session = None
_local_model = None
_lock = threading.Lock()


def _get_session():
    global _session
    if _session is None:
        import requests
        _session = requests.Session()
    return _session


def _get_local():
    global _local_model
    if _local_model is None:
        with _lock:
            if _local_model is None:
                from sentence_transformers import CrossEncoder
                _local_model = CrossEncoder(settings.reranker_local_model)
    return _local_model


def _cand_text(c: dict) -> str:
    lead = (c.get("summary") or "")
    kw = (c.get("keywords") or "")
    return f"{c['title']}. {lead} {kw} {c['text']}"[:2000]


def rerank(query: str, candidates: list[dict]) -> list[dict]:
    """Full ordering of candidates (caller slot-composes)."""
    if len(candidates) <= 1:
        return candidates

    texts = [_cand_text(c) for c in candidates]

    if settings.reranker_remote_url:
        for attempt in (1, 2):
            try:
                r = _get_session().post(
                    f"{settings.reranker_remote_url}/rerank",
                    json={"query": query, "texts": texts}, timeout=30.0)
                scores = r.json()["scores"]
                ranked = sorted(zip(candidates, scores), key=lambda cs: cs[1],
                                reverse=True)
                return [c for c, _ in ranked]
            except Exception as exc:
                if attempt == 2:
                    print(f"[rerank] remote failed twice: {exc} — local fallback")

    try:
        model = _get_local()
        scores = model.predict([[query, t] for t in texts])
        ranked = sorted(zip(candidates, scores), key=lambda cs: cs[1], reverse=True)
        return [c for c, _ in ranked]
    except Exception as exc:
        print(f"[rerank] local failed: {exc} — fused order")
        return candidates
