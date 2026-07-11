"""V2 configuration — all retrieval knobs live HERE with their locked values as
code defaults (V1 lesson: locked values must not depend on .env presence).

Environment overrides come from v2/.env (V2_ prefix) or the process env.
"""
from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

V2_DIR = Path(__file__).resolve().parent.parent          # .../v2
REPO_DIR = V2_DIR.parent                                  # .../gst-audit-review


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(V2_DIR / ".env"), env_prefix="V2_", extra="ignore"
    )

    # ---- paths (defaults point at the real repo corpora) ----
    data_dir: str = str(V2_DIR / "data")
    statute_dir: str = str(REPO_DIR / "dataset")          # bare law + guidance PDFs
    guidance_html_dir: str = str(REPO_DIR / "circulars")  # Taxmann guidance HTML (+16 pdf)
    cases_dir: str = str(REPO_DIR / "cases")              # Taxmann judgment HTML

    # ---- local LLM (enrichment + generation) ----
    vllm_base_url: str = "http://localhost:8001/v1"
    vllm_model: str = "Qwen/Qwen2.5-14B-Instruct-AWQ"
    vllm_api_key: str = "dummy"
    enrich_concurrency: int = 6
    enrich_max_tokens: int = 600

    # ---- embeddings (query side local; corpus side offline JSONL hand-off) ----
    embed_model: str = "BAAI/bge-m3"
    embed_dim: int = 1024
    embed_device: str = "auto"

    # ---- indexes ----
    qdrant_url: str = "http://localhost:6333"
    qdrant_collection: str = "gst_chunks_v2"

    # ---- reranker ----
    reranker_remote_url: str = ""          # e.g. http://localhost:8080
    reranker_local_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"

    # ---- retrieval knobs: LOCKED DEFAULTS IN CODE (V1 gate-passing values) ----
    top_k: int = 4
    pool: int = 250                # per-leg candidate depth
    rerank_pool: int = 40          # CE pool
    rrf_k: int = 60
    judg_vec_pool: int = 100       # judgment dense lane depth
    judg_fused_lane: int = 6       # judgment fused lane size
    judg_lead_margin: float = 0.05 # dense-similarity margin for judgment lead
    ce_weight: float = 2.25        # CE term weight in CE⊕fused blend
    guidance_cap: int = 2
    judgment_cap: int = 2
    pin_reserved_slots: int = 2    # V2: pinned provisions guaranteed final slots (max)
    guidance_rerank_quota: int = 8   # LOCKED 2026-07-04 (q8_b6+children gate run)
    #   max guidance docs among the rerank_pool(40)
    #   CE candidates — the 1.9k-chunk guidance corpus floods the CE pool at
    #   ENTRY (same physics as V1's judgment flood, T3.6); statute must survive
    #   into the pool for the CE to rank it at all. 0 = disabled.
    statute_blend_bonus: float = 0.006  # LOCKED 2026-07-04. blend bonus for act/rule
    #   rows (typical blend scores ~0.02-0.05; try 0.002-0.006). Lifts the
    #   parent statute over topically-equivalent guidance the CE prefers.
    #   Default 0 = off; adopt only on gate pass.

    # ---- 2026-07-10 metadata retrieval knobs (corpus-survey schema) ----
    current_statute_edition: str = "2025-04-11"  # non-current editions (the
    #   2022 download PDFs) are retrieval-excluded; kept in DB for the
    #   amendment timeline. '' on a chunk = edition-less source, allowed.
    act_match_bonus: float = 0.004  # blend bonus when a statute row's act
    #   matches the act the query names (or CGST when none named — soft
    #   default, never a hard filter). Gate before raising.

    # ---- reference viewer ----
    refcache_dir_name: str = "refcache"    # annotated/display PDFs cache

    @property
    def data_path(self) -> Path:
        p = Path(self.data_dir); p.mkdir(parents=True, exist_ok=True); return p

    @property
    def db_path(self) -> Path:
        return self.data_path / "app_v2.db"

    @property
    def refcache_path(self) -> Path:
        p = self.data_path / self.refcache_dir_name
        p.mkdir(parents=True, exist_ok=True)
        return p

    def echo(self) -> str:
        """One-line effective-config stamp for startup logs (V1 lesson #27)."""
        keys = ("pool", "rerank_pool", "rrf_k", "judg_vec_pool", "judg_lead_margin",
                "ce_weight", "guidance_cap", "judgment_cap", "pin_reserved_slots",
                "guidance_rerank_quota", "qdrant_collection", "embed_model")
        return "v2-config " + " ".join(f"{k}={getattr(self, k)}" for k in keys)


settings = Settings()

GST_START = "2017-07-01"
