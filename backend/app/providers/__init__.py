"""Provider-abstraction layer.

Swappable implementations selected by config via `registry.py`, so demo (free-tier
APIs / local CPU models on a Mac) and production (self-hosted open-source on a GPU
box) differ only by config — see DESIGN.md §3.

  embeddings/  local bge-small (sentence-transformers)
  generate/    openai_compat (NVIDIA NIM / OpenRouter / Cerebras / Ollama / vLLM)
  rerank/      cross_encoder (default) | llm_reranker (LLM-as-judge)
  index/       fts5 (lexical) | sqlite_vec (vector)
"""
