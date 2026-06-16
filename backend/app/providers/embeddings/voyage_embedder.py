"""Voyage AI embedder (default: voyage-law-2, 1024-dim) — legal-domain tuned.

API-based, so it sidesteps local MPS limits and is far faster than embedding the
corpus on-device. Asymmetric retrieval: documents are embedded with
input_type="document" and queries with input_type="query" (Voyage's recommended
recipe — improves recall over a symmetric encode). Same interface as
LocalEmbedder so the swap is config-only: EMBEDDER=voyage.
"""
from __future__ import annotations

import time

import requests

_URL = "https://api.voyageai.com/v1/embeddings"


class VoyageEmbedder:
    def __init__(self, model_name: str, dim: int, api_key: str,
                 min_interval: float = 0.0) -> None:
        self.model_name = model_name or "voyage-law-2"
        self.dim = dim
        self._api_key = api_key
        # Min seconds between requests — set to ~21s for the free tier's 3 RPM cap
        # (no payment method); leave 0 once a card lifts the limit.
        self._min_interval = min_interval
        self._last_call = 0.0
        if not api_key:
            raise ValueError("VOYAGE_API_KEY is empty — set it in .env for embedder=voyage")

    def _post(self, inputs: list[str], input_type: str) -> list[list[float]]:
        headers = {"Authorization": f"Bearer {self._api_key}", "Content-Type": "application/json"}
        payload = {"model": self.model_name, "input": inputs, "input_type": input_type}
        for attempt in range(30):
            wait = self._min_interval - (time.time() - self._last_call)
            if wait > 0:
                time.sleep(wait)
            self._last_call = time.time()
            r = requests.post(_URL, json=payload, headers=headers, timeout=120)
            if r.status_code == 429:  # rate / token-per-minute limit — back off, keep trying
                time.sleep(max(self._min_interval, 25.0))
                continue
            r.raise_for_status()
            data = r.json()["data"]
            # API returns items with an "index" — preserve request order.
            return [d["embedding"] for d in sorted(data, key=lambda x: x["index"])]
        raise RuntimeError("Voyage embeddings: rate-limited after retries")

    def embed(self, texts: list[str], input_type: str = "document") -> list[list[float]]:
        if not texts:
            return []
        # Voyage caps batch size (128) and total tokens per request; chunk to stay
        # well under both for whole-section bodies.
        out: list[list[float]] = []
        BATCH = 64
        for i in range(0, len(texts), BATCH):
            out.extend(self._post(texts[i:i + BATCH], input_type))
        return out

    def embed_query(self, text: str) -> list[float]:
        return self._post([text], "query")[0]
