"""Local sentence-transformers embedder (default: bge-small-en-v1.5, ~130 MB).

Runs on CPU or Apple-Silicon MPS — no GPU, no API quota — so the full corpus
can be embedded for free during ingest (DESIGN.md §2). ``sentence-transformers``
(torch) is imported lazily so the app still starts for callers that never embed.
"""
from __future__ import annotations

import threading


class LocalEmbedder:
    def __init__(self, model_name: str, dim: int, device: str = "auto") -> None:
        self.model_name = model_name
        self.dim = dim
        self.device = device
        self._model = None
        self._lock = threading.Lock()

    def _resolve_device(self) -> str:
        if self.device != "auto":
            return self.device
        try:
            import torch
            if torch.backends.mps.is_available():   # Apple-Silicon GPU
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
                    from sentence_transformers import SentenceTransformer
                    dev = self._resolve_device()
                    self._model = SentenceTransformer(self.model_name, device=dev)
                    print(f"[embedder] {self.model_name} loaded on {dev}")
        return self._model

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        vecs = self._get_model().encode(
            texts, normalize_embeddings=True, convert_to_numpy=True
        )
        return [v.tolist() for v in vecs]

    def embed_query(self, text: str) -> list[float]:
        return self.embed([text])[0]
