"""Hybrid retrieval: lexical (FTS5) + vector (sqlite-vec) → RRF fuse → rerank.

Stage 1a — Lexical (FTS5 BM25): exact statutory refs ("Section 16(2)(b)", "Rule 36").
Stage 1b — Vector (sqlite-vec ANN): paraphrased facts → law (semantic recall).
Stage 1c — RRF fuse: rank-based merge (no score normalization).
Stage 2  — Reranker (provider): LLM-as-judge picks best top_k by legal relevance;
           falls back to fused order on any failure.

Degrades gracefully: if the vector index is empty or sqlite-vec is unavailable,
retrieval runs lexical-only — no breakage (DESIGN.md §4).

Replaces the previous in-RAM rank_bm25 implementation.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass

from ..config import settings
from ..providers.registry import (
    get_embedder, get_lexical_index, get_reranker, get_vector_index,
)
from .store import get_sections_by_ids

_LOCK = threading.Lock()

# Candidate pool pulled from each leg before fusion.
_POOL = 60
# How many fused candidates the reranker scores. Wider = the right section is
# more likely in-pool for the cross-encoder to surface (quality lever).
_RERANK_POOL = 40
# RRF constant — dampens the contribution of low-ranked items.
_RRF_K = 60


@dataclass
class Hit:
    text: str
    reference: str
    source: str
    score: float


def _rrf_fuse(*ranked_lists: list[tuple[int, float]]) -> list[int]:
    """Reciprocal Rank Fusion. Each input is [(chunk_id, score)] best-first.
    Returns chunk_ids ordered by fused score (best first)."""
    fused: dict[int, float] = {}
    for ranked in ranked_lists:
        for rank, (cid, _score) in enumerate(ranked):
            fused[cid] = fused.get(cid, 0.0) + 1.0 / (_RRF_K + rank + 1)
    return sorted(fused, key=lambda c: fused[c], reverse=True)


def _lexical(query: str) -> list[tuple[int, float]]:
    try:
        return get_lexical_index().search(query, _POOL)
    except Exception as exc:
        print(f"[retriever] lexical search failed: {exc}")
        return []


def _vector(query: str) -> list[tuple[int, float]]:
    try:
        qvec = get_embedder().embed_query(query)
        return get_vector_index().search(qvec, _POOL)
    except Exception as exc:
        print(f"[retriever] vector search failed: {exc}")
        return []


# Authority tiers — canonical statute/rules outrank guidance when content
# duplicates across sources (DESIGN.md §6). Lower = more authoritative.
_AUTHORITY = {"act": 0, "rule": 0, "schedule": 0,
              "judgment": 1, "circular": 1, "instruction": 2, "guideline": 2}


def _authority(section: dict) -> int:
    return _AUTHORITY.get(section.get("doc_type", "instruction"), 2)


def _dedupe_authority(candidates: list[dict]) -> list[dict]:
    """Collapse true duplicate chunks (same provision text appearing in several
    files), keeping the most authoritative copy. The key is a hash of the whole
    normalized body (whitespace/case-insensitive), so only verbatim copies merge —
    genuinely different same-numbered provisions (e.g. CGST vs IGST Section 16)
    both survive. Preserves fused order otherwise."""
    import hashlib
    seen: dict[str, int] = {}
    out: list[dict] = []
    for s in candidates:
        norm = " ".join((s.get("text") or "").lower().split())
        key = hashlib.md5(norm.encode()).hexdigest()
        if key in seen:
            kept = out[seen[key]]
            if _authority(s) < _authority(kept):
                out[seen[key]] = s  # replace with the more canonical copy
            continue
        seen[key] = len(out)
        out.append(s)
    return out


def _in_force(section: dict, as_of_date: str) -> bool:
    """True if the section version is in force on as_of_date (DESIGN.md §5).
    ISO date strings ("YYYY-MM-DD") compare correctly lexicographically."""
    ef = section.get("effective_from")
    et = section.get("effective_to")
    if ef and ef > as_of_date:
        return False
    if et and et < as_of_date:
        return False
    return True


def retrieve(query: str, top_k: int | None = None, as_of_date: str | None = None,
             scope: str | None = None) -> list[Hit]:
    with _LOCK:
        return _retrieve_locked(query, top_k, as_of_date, scope)


def _retrieve_locked(query: str, top_k: int | None = None, as_of_date: str | None = None,
                     scope: str | None = None) -> list[Hit]:
    top_k = top_k or settings.top_k
    # Always include the shared corpus; add the case's own context when scoped.
    allowed = {"global"} | ({scope} if scope else set())

    lexical = _lexical(query)
    vector = _vector(query)
    if not lexical and not vector:
        return []

    fused_ids = _rrf_fuse(lexical, vector)
    # Pull a wide pool (extra when filtering) so enough survive scope/as-of cuts
    # and the right section reaches the reranker.
    pool_n = _RERANK_POOL * (3 if (as_of_date or scope) else 2)
    pool_ids = fused_ids[:pool_n]

    by_id = get_sections_by_ids(pool_ids)
    candidates = [by_id[i] for i in pool_ids if i in by_id]
    candidates = [s for s in candidates if s.get("scope", "global") in allowed]
    if as_of_date:
        candidates = [s for s in candidates if _in_force(s, as_of_date)]
    candidates = _dedupe_authority(candidates)
    candidates = candidates[:_RERANK_POOL]
    if not candidates:
        return []

    final = get_reranker().rerank(query, candidates, top_k)

    # Score = fused rank position (1.0 best → lower), informational for the UI.
    rank_of = {cid: r for r, cid in enumerate(fused_ids)}
    return [
        Hit(
            text=s["text"],
            reference=s["title"],
            source=s["source"],
            score=round(1.0 / (rank_of.get(s["id"], 0) + 1), 4),
        )
        for s in final
    ]
