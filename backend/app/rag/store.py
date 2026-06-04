"""ChromaDB persistent store with local (offline) embeddings."""
from __future__ import annotations

import chromadb
from chromadb.utils import embedding_functions

from ..config import settings

COLLECTION = "gst_law"

_client = None
_embed_fn = None


def _get_embed_fn():
    global _embed_fn
    if _embed_fn is None:
        # all-MiniLM-L6-v2 via onnxruntime — downloads once, then fully offline.
        _embed_fn = embedding_functions.DefaultEmbeddingFunction()
    return _embed_fn


def get_client():
    global _client
    if _client is None:
        from chromadb.config import Settings as ChromaSettings

        _client = chromadb.PersistentClient(
            path=str(settings.chroma_path),
            settings=ChromaSettings(anonymized_telemetry=False),
        )
    return _client


def get_collection():
    return get_client().get_or_create_collection(
        name=COLLECTION,
        embedding_function=_get_embed_fn(),
        metadata={"hnsw:space": "cosine"},
    )


def get_by_reference(reference: str, limit: int = 3) -> list[dict]:
    """Return stored GST chunks whose metadata reference matches exactly."""
    col = get_collection()
    if col.count() == 0:
        return []
    res = col.get(where={"reference": reference}, limit=limit,
                  include=["documents", "metadatas"])
    docs = res.get("documents", []) or []
    metas = res.get("metadatas", []) or []
    return [
        {"text": d, "reference": (m or {}).get("reference", reference),
         "source": (m or {}).get("source", "")}
        for d, m in zip(docs, metas)
    ]


def collection_count() -> int:
    try:
        return get_collection().count()
    except Exception:
        return 0


def reset_collection():
    client = get_client()
    try:
        client.delete_collection(COLLECTION)
    except Exception:
        pass
    return get_collection()
