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
        if len(candidates) <= top_k:
            return candidates[:top_k]
        try:
            model = self._get_model()
            # Score on title + body (summary as a lead-in), not a 512-char summary
            # slice — whole-section chunks need the body to rank correctly. The model
            # truncates to its own token limit internally.
            pairs = [[query, f"{c['title']}. {c.get('summary') or ''} {c['text']}"[:2000]]
                     for c in candidates]
            scores = model.predict(pairs)
            ranked = sorted(zip(candidates, scores), key=lambda cs: cs[1], reverse=True)
            return [c for c, _ in ranked[:top_k]]
        except Exception as exc:
            print(f"[cross_encoder] rerank failed: {exc} — using fused order")
            return candidates[:top_k]
