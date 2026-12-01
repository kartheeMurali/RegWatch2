"""Configuration and calibrated pipeline constants for RegWatch."""
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    openai_api_key: str = ""
    anthropic_api_key: str = ""
    llm_provider: str = "openai"
    llm_model: str = "gpt-4o"
    embeddings: str = "local"
    local_embedding_model: str = "BAAI/bge-small-en-v1.5"
    app_env: str = "dev"
    database_url: str = f"sqlite:///{(ROOT_DIR / 'data' / 'regwatch.db').as_posix()}"
    faiss_index_path: str = str(ROOT_DIR / "data" / "faiss.index")

    # HITL Checkpoint 4: Hybrid Retrieval & Judge Thresholds
    retrieval_top_k: int = 15
    rerank_top_k: int = 5
    embedding_dim: int = 384  # bge-small-en-v1.5 dimension

    # HITL Checkpoint 5: Severity Bands (score threshold, SLA days)
    severity_critical_min: float = 0.80
    severity_high_min: float = 0.60
    severity_medium_min: float = 0.40
    sla_critical_days: int = 7
    sla_high_days: int = 30
    sla_medium_days: int = 60
    sla_low_days: int = 90

    @property
    def samples_dir(self) -> Path:
        return ROOT_DIR / "samples"

    @property
    def data_dir(self) -> Path:
        p = Path(self.faiss_index_path).parent
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def has_real_llm_key(self) -> bool:
        if self.llm_provider == "anthropic":
            key = (self.anthropic_api_key or "").strip()
            return bool(key) and not key.startswith("your-")
        key = (self.openai_api_key or "").strip()
        return bool(key) and not key.startswith("your-")


settings = Settings()
