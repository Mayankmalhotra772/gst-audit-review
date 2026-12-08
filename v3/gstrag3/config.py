"""V3 configuration — locked V2 knobs as code defaults, V3_ env prefix."""
from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

V3_DIR = Path(__file__).resolve().parent.parent          # .../v3
REPO_DIR = V3_DIR.parent

GST_START = "2017-07-01"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(V3_DIR / ".env"), env_prefix="V3_", extra="ignore")

    data_dir: str = str(V3_DIR / "data")
    statute_dir: str = str(REPO_DIR / "dataset")
    guidance_html_dir: str = str(REPO_DIR / "circulars")
    cases_dir: str = str(REPO_DIR / "cases")

    # LLM enrichment endpoint (Local vLLM running on Portainer server)
    llm_base_url: str = "http://localhost:8001/v1"
    llm_api_key: str = ""                     # set V3_LLM_API_KEY in v3/.env
    llm_model: str = "Qwen/Qwen3.6-27B-FP8"
    enrich_concurrency: int = 48

    embed_model: str = "BAAI/bge-m3"
    embed_dim: int = 1024

    qdrant_url: str = "http://localhost:6333"
    qdrant_collection: str = "gst_chunks_v3"
    reranker_remote_url: str = ""
    reranker_local_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"

    # retrieval knobs — V2 gate-locked values
    top_k: int = 4
    pool: int = 250
    rerank_pool: int = 40
    rrf_k: int = 60
    judg_vec_pool: int = 100
    judg_fused_lane: int = 6
    judg_lead_margin: float = 0.05
    ce_weight: float = 2.25
    guidance_cap: int = 2
    judgment_cap: int = 2
    pin_reserved_slots: int = 2
    guidance_rerank_quota: int = 8
    statute_blend_bonus: float = 0.006
    act_match_bonus: float = 0.004
    llm_query_fallback: bool = True  # LLM query-understanding when regex
    #   planner finds nothing actionable; structured fields only, corpus-
    #   verified before applying (planner_llm.py) — cannot fabricate docs
    instrument_match_bonus: float = 0.006  # query says 'instruction/notification/
    #   circular' → matching instrument_type rows lifted in the blend (soft)
    pin_blend_bonus: float = 0.008   # lifts query-cited provisions into top-k
    #   when no CE is available (CE normally does this); never forces rank-1
    current_statute_edition: str = "2025-04-11"
    expand_budget_chars: int = 12000     # parent-expansion token budget (~chars)
    child_split_chars: int = 1200        # subsection larger than this → clause children
    parent_only_chars: int = 800         # section smaller than this → no children

    @property
    def data_path(self) -> Path:
        p = Path(self.data_dir); p.mkdir(parents=True, exist_ok=True); return p

    @property
    def db_path(self) -> Path:
        return self.data_path / "app_v3.db"

    @property
    def refcache_path(self) -> Path:
        p = self.data_path / "refcache"; p.mkdir(parents=True, exist_ok=True)
        return p


settings = Settings()
