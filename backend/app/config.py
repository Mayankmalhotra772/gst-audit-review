from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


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
    # OCR backend
    ocr_provider: str = "tesseract"  # "tesseract" | "nvidia"
    nvidia_api_key: str = ""
    nvidia_ocr_url: str = "https://ai.api.nvidia.com/v1/cv/nvidia/nemoretriever-ocr"
    ocr_dpi: int = 150

    data_dir: str = "data"
    gst_pdf: str = "../GST-Acts-and-Rules-Bare-Law-11-04-2025.pdf"

    top_k: int = 4

    # Max concurrent Groq calls during bulk remark generation. Caps the burst so
    # we don't fire all paragraphs at once; retries absorb any rate-limit hits.
    gen_concurrency: int = 4

    frontend_origin: str = "http://localhost:3000"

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


settings = Settings()
