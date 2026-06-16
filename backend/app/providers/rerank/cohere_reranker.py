"""Cohere Rerank API reranker (rerank-v3.5).

Hosted cross-encoder — stronger than the local MiniLM and far faster than
bge-reranker-v2-m3 on Mac MPS. Same Reranker Protocol as the other rerankers, so
the swap is config-only: RERANKER_KIND=cohere. Scores title+summary+body per
candidate; falls back to fused order on any transport/parse failure.
"""
from __future__ import annotations

import requests

_URL = "https://api.cohere.com/v2/rerank"


class CohereReranker:
    def __init__(self, api_key: str, model: str = "rerank-v3.5", timeout: float = 30.0) -> None:
        self.api_key = api_key
        self.model = model or "rerank-v3.5"
        self._timeout = timeout

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def rerank(self, query: str, candidates: list[dict], top_k: int) -> list[dict]:
        if len(candidates) <= top_k:
            return candidates[:top_k]
        # One document string per candidate: title leads (statutory ref), then the
        # operational summary, then the body. Cohere truncates to its own limit.
        docs = [f"{c['title']}. {c.get('summary') or ''} {c['text']}"[:4000] for c in candidates]
        try:
            r = requests.post(
                _URL,
                headers={"Authorization": f"Bearer {self.api_key}",
                         "Content-Type": "application/json"},
                json={"model": self.model, "query": query, "documents": docs, "top_n": top_k},
                timeout=self._timeout,
            )
            r.raise_for_status()
            results = r.json()["results"]  # [{index, relevance_score}, ...] best-first
            return [candidates[res["index"]] for res in results]
        except Exception as exc:
            print(f"[cohere] rerank failed: {exc} — using fused order")
            return candidates[:top_k]
