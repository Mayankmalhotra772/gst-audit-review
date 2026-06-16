"""Cross-encoder reranker (DESIGN.md §3/§5, production).

Scores each (query, candidate) pair with a local cross-encoder — no API, no rate
limits, higher quality than LLM-as-judge. Runs on GPU in production (or MPS/CPU
on the Mac for testing). Same Reranker Protocol as the demo LLM reranker, so the
swap is config-only: RERANKER_KIND=cross_encoder.
"""
from __future__ import annotations

import threading


class CrossEncoderReranker:
    def __init__(self, model_name: str, device: str = "auto") -> None:
        # Default to a small, fast cross-encoder; production can point at
        # BAAI/bge-reranker-v2-m3 on the GPU via RERANKER_MODEL.
        self.model_name = model_name or "cross-encoder/ms-marco-MiniLM-L-6-v2"
        self.device = device
        self._model = None
        self._lock = threading.Lock()

    @property
    def configured(self) -> bool:
        return True  # local model, always available once weights are present

    def _resolve_device(self) -> str | None:
        if self.device != "auto":
            return self.device
        try:
            import torch
            if torch.backends.mps.is_available():
                return "mps"
            if torch.cuda.is_available():
                return "cuda"
        except Exception:
            pass
        return "cpu"

    def _get_model(self):
        if self._model is None:
            with self._lock:
                if self._model is None:
                    from sentence_transformers import CrossEncoder
                    self._model = CrossEncoder(self.model_name, device=self._resolve_device())
        return self._model

    def rerank(self, query: str, candidates: list[dict], top_k: int) -> list[dict]:
        # Score even when top_k == len(candidates): the retriever requests the
        # FULL cross-encoder ordering and slot-composes the final top-k itself.
        if len(candidates) <= 1:
            return candidates[:top_k]

        # Check if we should delegate to the GPU server via HTTP
        import os as _os
        import requests
        remote_url = _os.getenv("RERANKER_REMOTE_URL")
        _ce_exp = _os.getenv("CE_EXP") == "1"
        if remote_url:
            try:
                texts = []
                for c in candidates:
                    exp = (c.get("expansion_text") or "")[:350] if _ce_exp else ""
                    lead = (exp + " " if exp else "") + (c.get("summary") or "")
                    texts.append(f"{c['title']}. {lead} {c['text']}"[:2000])
                
                # Make POST request to the GPU server
                r = requests.post(f"{remote_url}/rerank", json={"query": query, "texts": texts}, timeout=30.0)
                scores = r.json()["scores"]
                ranked = sorted(zip(candidates, scores), key=lambda cs: cs[1], reverse=True)
                return [c for c, _ in ranked[:top_k]]
            except Exception as exc:
                print(f"[cross_encoder] remote rerank failed: {exc} — falling back to local MiniLM")

        try:
            model = self._get_model()
            pairs = []
            for c in candidates:
                exp = (c.get("expansion_text") or "")[:350] if _ce_exp else ""
                lead = (exp + " " if exp else "") + (c.get("summary") or "")
                pairs.append([query, f"{c['title']}. {lead} {c['text']}"[:2000]])
            scores = model.predict(pairs)
            ranked = sorted(zip(candidates, scores), key=lambda cs: cs[1], reverse=True)
            return [c for c, _ in ranked[:top_k]]
        except Exception as exc:
            print(f"[cross_encoder] rerank failed: {exc} — using fused order")
            return candidates[:top_k]
