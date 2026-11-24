"""Centralised application settings loaded from environment / .env file."""

from __future__ import annotations

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application-wide configuration via environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── Pinecone ──────────────────────────────────────────────────────────────
    pinecone_api_key: str = Field(..., alias="PINECONE_API_KEY")
    pinecone_environment: str = Field("us-east-1-aws", alias="PINECONE_ENVIRONMENT")
    pinecone_index_name: str = Field("structurag-index", alias="PINECONE_INDEX_NAME")

    # ── GroqCloud ─────────────────────────────────────────────────────────────
    groq_api_key: str = Field(..., alias="GROQ_API_KEY")
    groq_model: str = Field("openai/gpt-oss-120b", alias="GROQ_MODEL")

    # ── Embeddings ────────────────────────────────────────────────────────────
    embed_model_name: str = Field("llama-text-embed-v2", alias="EMBED_MODEL_NAME")
    embed_dimension: int = Field(1024, alias="EMBED_DIMENSION")

    # ── OCR ───────────────────────────────────────────────────────────────────
    ocr_device: str = Field("cpu", alias="OCR_DEVICE")
    ocr_threads: int = Field(4, alias="OCR_THREADS")

    # ── App ───────────────────────────────────────────────────────────────────
    app_host: str = Field("0.0.0.0", alias="APP_HOST")
    app_port: int = Field(8000, alias="APP_PORT")
    log_level: str = Field("info", alias="LOG_LEVEL")
    upload_dir: Path = Field(Path("./uploads"), alias="UPLOAD_DIR")

    def model_post_init(self, __context: object) -> None:  # noqa: D401
        """Ensure upload directory exists on startup."""
        self.upload_dir.mkdir(parents=True, exist_ok=True)


# Singleton — import this everywhere
settings = Settings()  # type: ignore[call-arg]
