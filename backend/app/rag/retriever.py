"""Retrieval pipeline: BM25 first-pass → Groq reranker (optional).

Stage 1 — BM25 (instant, free):
  Score all sections by keyword overlap with the audit paragraph.
  Uses summary + text for richer token coverage.
  Returns top-10 candidates.

Stage 2 — Groq reranker (if GROQ_API_KEY set):
  llama-3.1-8b-instant reads 10 section summaries + query.
  Picks the best top_k (default 4) by legal relevance.
  ~0.5s per call, free tier.
"""
from __future__ import annotations

import json
import re
import threading
from dataclasses import dataclass

from ..config import settings
from .store import get_all_sections, section_count

_LOCK = threading.Lock()

_bm25 = None
_bm25_sections: list[dict] = []
_bm25_count = -1

RERANK_SYSTEM = (
    "You are a GST audit legal expert. "
    "Given an audit paragraph and candidate GST sections, "
    "return the node_ids of the most legally relevant sections. "
    'Respond ONLY with a JSON array of node_id strings, e.g. ["section_16", "rule_36"].'
)


@dataclass
class Hit:
    text: str
    reference: str
    source: str
    score: float


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def _bm25_corpus(section: dict) -> str:
    """Combine summary + text excerpt for richer BM25 tokens."""
    summary = section.get("summary") or ""
    text = section.get("text") or ""
    return f"{summary} {text[:600]}"


def _ensure_bm25() -> bool:
    global _bm25, _bm25_sections, _bm25_count
    try:
        from rank_bm25 import BM25Okapi
    except Exception:
        return False

    count = section_count()
    if _bm25 is not None and count == _bm25_count:
        return True
    if count == 0:
        return False

    sections = get_all_sections()
    tokenized = [_tokenize(_bm25_corpus(s)) for s in sections]
    _bm25 = BM25Okapi(tokenized)
    _bm25_sections = sections
    _bm25_count = count
    return True


def _groq_rerank(query: str, candidates: list[dict], top_k: int) -> list[dict]:
    """Call Groq to pick the best top_k sections from candidates."""
    try:
        from openai import OpenAI
        client = OpenAI(
            api_key=settings.groq_api_key,
            base_url=settings.groq_base_url,
            max_retries=2,
            timeout=20.0,
        )

        lines = []
        for i, s in enumerate(candidates, 1):
            summary = s.get("summary") or s["text"][:200]
            lines.append(f'{i}. node_id="{s["node_id"]}" | {s["title"]}: {summary}')

        user_prompt = (
            f"Audit paragraph:\n{query}\n\n"
            f"Candidate sections:\n" + "\n".join(lines) +
            f"\n\nReturn the {top_k} most relevant node_ids as a JSON array."
        )

        resp = client.chat.completions.create(
            model=settings.groq_model,
            messages=[
                {"role": "system", "content": RERANK_SYSTEM},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.0,
            max_tokens=100,
        )
        raw = resp.choices[0].message.content or "[]"
        # Extract JSON array from response.
        match = re.search(r"\[.*?\]", raw, re.DOTALL)
        chosen_ids: list[str] = json.loads(match.group()) if match else []

        # Return sections in the chosen order.
        id_map = {s["node_id"]: s for s in candidates}
        reranked = [id_map[nid] for nid in chosen_ids if nid in id_map]
        # Append any unchosen that weren't picked (in case reranker returns < top_k).
        seen = set(chosen_ids)
        for s in candidates:
            if len(reranked) >= top_k:
                break
            if s["node_id"] not in seen:
                reranked.append(s)
        return reranked[:top_k]

    except Exception as exc:
        print(f"[retriever] Groq rerank failed: {exc} — using BM25 order")
        return candidates[:top_k]


def retrieve(query: str, top_k: int | None = None) -> list[Hit]:
    with _LOCK:
        return _retrieve_locked(query, top_k)


def _retrieve_locked(query: str, top_k: int | None = None) -> list[Hit]:
    top_k = top_k or settings.top_k

    if not _ensure_bm25():
        return []

    # Stage 1: BM25 — get top-10 candidates.
    bm25_pool = max(top_k * 3, 10)
    scores = _bm25.get_scores(_tokenize(query))  # type: ignore[union-attr]
    ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
    candidates = [_bm25_sections[i] for i in ranked[:bm25_pool]]

    # Stage 2: Groq reranker (if configured) — pick best top_k.
    if settings.groq_api_key and len(candidates) > top_k:
        final = _groq_rerank(query, candidates, top_k)
    else:
        final = candidates[:top_k]

    return [
        Hit(
            text=s["text"],
            reference=s["title"],
            source=s["source"],
            score=round(float(scores[ranked[i]]), 4),
        )
        for i, s in enumerate(final)
    ]
