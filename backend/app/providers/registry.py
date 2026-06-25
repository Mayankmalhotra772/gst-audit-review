"""Build provider singletons from settings (DESIGN.md §3).

P1 scope: embedder + lexical/vector indexes. Generator/Reranker/Parser are added
in P0-rest. Kept tiny and lazy so importing this never triggers heavy deps.
"""
from __future__ import annotations

from functools import lru_cache

from ..config import settings


@lru_cache(maxsize=1)
def get_embedder():
    if settings.embedder == "local":
        from .embeddings.local_embedder import LocalEmbedder
        return LocalEmbedder(settings.embed_model, settings.embed_dim, settings.embed_device)
    if settings.embedder == "voyage":
        from .embeddings.voyage_embedder import VoyageEmbedder
        return VoyageEmbedder(settings.embed_model, settings.embed_dim, settings.voyage_api_key)
    raise ValueError(f"Unknown embedder: {settings.embedder}")


@lru_cache(maxsize=1)
def get_lexical_index():
    if settings.lexical_index == "fts5":
        from .index.fts5 import Fts5Index
        return Fts5Index()
    raise ValueError(f"Unknown lexical_index: {settings.lexical_index}")


@lru_cache(maxsize=1)
def get_vector_index():
    if settings.vector_index == "sqlite_vec":
        from .index.sqlite_vec import SqliteVecIndex
        return SqliteVecIndex()
    if settings.vector_index == "qdrant":
        from .index.qdrant import QdrantIndex
        return QdrantIndex()
    raise ValueError(f"Unknown vector_index: {settings.vector_index}")


@lru_cache(maxsize=1)
def get_generator():
    """LLM for remark generation (role: generator → NVIDIA NIM in the demo)."""
    from .generate.openai_compat import OpenAICompatGenerator
    
    # 1. If a custom generator URL is explicitly set (e.g. in remote production), respect it first
    is_custom_local = ("localhost" in settings.openrouter_base_url or "127.0.0.1" in settings.openrouter_base_url) and "openrouter.ai" not in settings.openrouter_base_url
    if settings.generator_base_url or is_custom_local:
        cfg = settings.generator
        return OpenAICompatGenerator(
            cfg["api_key"], cfg["model"], cfg["base_url"],
            default_headers={"HTTP-Referer": "http://localhost:3000", "X-Title": "GST Audit Review"},
        )

    # 2. Otherwise, check if local/tunneled vLLM is active on port 8001 (default local developer shortcut)
    import socket
    import sys
    vllm_active = False
    try:
        with socket.create_connection(("127.0.0.1", 8001), timeout=0.2):
            vllm_active = True
    except Exception:
        pass

    if vllm_active:
        print("[generator] Active local vLLM tunnel detected on port 8001 — using Qwen/Qwen2.5-14B-Instruct-AWQ", file=sys.stderr)
        return OpenAICompatGenerator(
            "dummy", "Qwen/Qwen2.5-14B-Instruct-AWQ", "http://localhost:8001/v1"
        )

    # 3. Fall back to settings (default NVIDIA NIM, etc.)
    cfg = settings.generator
    return OpenAICompatGenerator(
        cfg["api_key"], cfg["model"], cfg["base_url"],
        default_headers={"HTTP-Referer": "http://localhost:3000", "X-Title": "GST Audit Review"},
    )



@lru_cache(maxsize=1)
def get_summarizer():
    """LLM for section summaries (role: summarizer → Cerebras in the demo)."""
    from .generate.openai_compat import OpenAICompatGenerator
    cfg = settings.summarizer
    return OpenAICompatGenerator(cfg["api_key"], cfg["model"], cfg["base_url"], timeout=60.0)


@lru_cache(maxsize=1)
def get_reranker():
    """Reranker (role: reranker → Google AI Studio LLM-as-judge in the demo)."""
    if settings.reranker_kind == "cross_encoder":
        from .rerank.cross_encoder import CrossEncoderReranker
        return CrossEncoderReranker(settings.reranker_model, settings.embed_device)
    if settings.reranker_kind == "cohere":
        from .rerank.cohere_reranker import CohereReranker
        return CohereReranker(settings.cohere_api_key, settings.cohere_rerank_model)
    from .generate.openai_compat import OpenAICompatGenerator
    from .rerank.llm_reranker import LLMReranker
    cfg = settings.reranker
    gen = OpenAICompatGenerator(cfg["api_key"], cfg["model"], cfg["base_url"],
                                max_retries=2, timeout=20.0)
    return LLMReranker(gen)
