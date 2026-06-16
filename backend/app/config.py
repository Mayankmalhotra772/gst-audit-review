from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent

# Load .env into the process environment so modules that read knobs via
# os.getenv() (rag/retriever.py: CE_W, CE_BLEND, JUDG_*; providers/rerank/
# cross_encoder.py: RERANKER_REMOTE_URL) see the same values pydantic Settings
# reads below. override=False keeps CLI/shell overrides (e.g. `CE_W=3 python
# run_eval.py`) authoritative — .env is the locked default, not a hard override.
try:
    from dotenv import load_dotenv
    load_dotenv(BACKEND_DIR / ".env", override=False)
except ImportError:  # python-dotenv ships with pydantic-settings; guard anyway
    pass


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"), extra="ignore"
    )

    openrouter_api_key: str = ""
    openrouter_model: str = "meta-llama/llama-3.3-70b-instruct"
    openrouter_base_url: str = "https://openrouter.ai/api/v1"

    groq_api_key: str = ""
    groq_model: str = "llama-3.1-8b-instant"
    groq_base_url: str = "https://api.groq.com/openai/v1"

    cerebras_api_key: str = ""
    cerebras_base_url: str = "https://api.cerebras.ai/v1"
    cerebras_model: str = "gpt-oss-120b"

    # --- Role-based provider config (DESIGN.md §3) ---
    # Optional clean overrides; when unset, fall back to the legacy vars below.
    # Legacy naming trap: OPENROUTER_* actually points at NVIDIA NIM, GROQ_* at
    # Google AI Studio. The properties expose role-based names regardless.
    generator_api_key: str = ""
    generator_model: str = ""
    generator_base_url: str = ""
    reranker_api_key: str = ""
    reranker_base_url: str = ""
    reranker_llm_model: str = ""   # LLM-as-judge model (defaults to the summarizer's)
    summarizer_api_key: str = ""
    summarizer_model: str = ""
    summarizer_base_url: str = ""

    # OCR backend
    ocr_provider: str = "tesseract"  # "tesseract" | "nvidia"
    nvidia_api_key: str = ""
    nvidia_ocr_url: str = "https://ai.api.nvidia.com/v1/cv/nvidia/nemoretriever-ocr"
    ocr_dpi: int = 150

    data_dir: str = "data"
    gst_pdf: str = "../GST-Acts-and-Rules-Bare-Law-11-04-2025.pdf"
    # Folder of GST law/reference PDFs to ingest (relative to backend/).
    dataset_dir: str = "../dataset"

    top_k: int = 4

    # --- Retrieval providers (DESIGN.md §3) ---
    # Embedder: "local" (sentence-transformers, CPU/MPS, no API) — default for demo.
    embedder: str = "local"      # "local" | "voyage"
    embed_model: str = "BAAI/bge-small-en-v1.5"
    embed_dim: int = 384
    embed_device: str = "auto"   # "auto" | "mps" | "cuda" | "cpu"
    voyage_api_key: str = ""     # for embedder=voyage (voyage-law-2, 1024-dim)
    # Index engines: demo defaults are embedded-in-SQLite (no server, no quota).
    lexical_index: str = "fts5"        # "fts5" | "opensearch"
    vector_index: str = "sqlite_vec"   # "sqlite_vec" | "qdrant"
    # Qdrant (vector_index="qdrant") — self-hosted HNSW for the 17,662-judgment
    # corpus (~150k chunks) where sqlite-vec's brute-force scan no longer holds
    # (idea.txt §1). Config flip + re-index via the provider seam, not a rewrite.
    qdrant_url: str = "http://localhost:6333"
    qdrant_collection: str = "gst_chunks"
    # Cross-encoder (local, no rate-limit, higher quality) is the default; the
    # LLM-as-judge remains available for hosted-only setups.
    reranker_kind: str = "cross_encoder"   # "cross_encoder" | "llm" | "cohere"
    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    cohere_api_key: str = ""               # for reranker_kind=cohere
    cohere_rerank_model: str = "rerank-v3.5"

    # Max concurrent Groq calls during bulk remark generation. Caps the burst so
    # we don't fire all paragraphs at once; retries absorb any rate-limit hits.
    gen_concurrency: int = 4

    frontend_origin: str = "http://localhost:3000"

    # Role-based provider resolution: prefer the clean GENERATOR_*/RERANKER_*/
    # SUMMARIZER_* vars; fall back to the legacy (mis-named) OPENROUTER_*/GROQ_*/
    # CEREBRAS_* so existing .env files keep working unchanged.
    @property
    def generator(self) -> dict:
        return {
            "api_key": self.generator_api_key or self.openrouter_api_key,
            "model": self.generator_model or self.openrouter_model,
            "base_url": self.generator_base_url or self.openrouter_base_url,
        }

    @property
    def reranker(self) -> dict:
        # LLM-as-judge reranker config (used when reranker_kind == "llm").
        # Defaults to the SAME OpenRouter endpoint as the summarizer (Llama 3.3 70B);
        # RERANKER_* vars override it. (The cross-encoder model is reranker_model.)
        s = self.summarizer
        return {
            "api_key": self.reranker_api_key or s["api_key"],
            "model": self.reranker_llm_model or s["model"],
            "base_url": self.reranker_base_url or s["base_url"],
        }

    @property
    def summarizer(self) -> dict:
        return {
            "api_key": self.summarizer_api_key or self.cerebras_api_key,
            "model": self.summarizer_model or self.cerebras_model,
            "base_url": self.summarizer_base_url or self.cerebras_base_url,
        }

    @property
    def data_path(self) -> Path:
        p = (BACKEND_DIR / self.data_dir).resolve()
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def uploads_path(self) -> Path:
        p = self.data_path / "uploads"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def exports_path(self) -> Path:
        p = self.data_path / "exports"
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def db_path(self) -> Path:
        return self.data_path / "app.db"

    @property
    def gst_pdf_path(self) -> Path:
        return (BACKEND_DIR / self.gst_pdf).resolve()

    @property
    def dataset_path(self) -> Path:
        return (BACKEND_DIR / self.dataset_dir).resolve()


settings = Settings()
