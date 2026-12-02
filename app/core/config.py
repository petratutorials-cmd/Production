"""Typed application configuration (env + Secret Manager), ported from notebook §①.

All runtime configuration lives here, never hardcoded in modules (rule 6). Secrets come from the
environment (locally via .env; in GCP via Secret Manager injected as env vars).
"""
from __future__ import annotations

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="CHATTERBOX_", extra="ignore")

    # ---- identity / environment ----
    environment: str = "dev"
    pipeline_version: str = "2.0.0"
    parser_version: str = "pymupdf+docling-1"

    # ---- models (notebook §①) ----
    embed_model: str = "text-embedding-3-large"        # 3072-d, best quality
    embed_dim: int = 3072
    vision_model: str = "gpt-4o-mini"
    gen_model: str = "gpt-4o-mini"
    rerank_model: str = "rerank-3.5"

    # ---- secrets (never committed) ----
    openai_api_key: str | None = Field(default=None)
    cohere_api_key: str | None = Field(default=None)

    # ---- chunking (notebook §⑥) ----
    max_tokens: int = Field(256, ge=64, le=2000)
    overlap_tokens: int = Field(48, ge=0, le=400)
    min_chars: int = Field(24, ge=1)

    # ---- parsing (notebook §④) ----
    raster_dpi: int = Field(150, ge=72, le=300)
    require_docling: bool = False

    # ---- corpus defaults ----
    grade_band: str = "Grades_Pre-K-1st"
    program: str = "soundshop"

    # ---- storage ----
    gcs_bucket_pdfs: str = "chatterbox-pdfs"
    gcs_bucket_artifacts: str = "chatterbox-artifacts"
    gcs_bucket_images: str = "chatterbox-images"
    database_url: str = "postgresql+psycopg://chatterbox:chatterbox@localhost:5432/chatterbox"

    # ---- retrieval ----
    retrieval_pool: int = 20
    rrf_k: int = 60

    @field_validator("overlap_tokens")
    @classmethod
    def _overlap_lt_window(cls, v, info):
        if v >= info.data.get("max_tokens", 256):
            raise ValueError("overlap_tokens must be < max_tokens")
        return v

    @property
    def openai_live(self) -> bool:
        return bool(self.openai_api_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()
