"""
app/core/config.py
------------------
Centralised application configuration using Pydantic BaseSettings.

All values can be overridden through environment variables or a .env file.
The `get_settings()` function is LRU-cached so the same Settings instance is
reused throughout the process lifetime.
"""

from __future__ import annotations

from functools import lru_cache
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application-wide configuration.

    Priority (highest → lowest):
      1. Actual environment variables
      2. Variables declared in the .env file
      3. Default values defined here
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        # Ignore extra keys present in .env that are not declared here
        extra="ignore",
    )

    # ------------------------------------------------------------------ #
    # Application                                                          #
    # ------------------------------------------------------------------ #
    APP_NAME: str = "SRE Copilot"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    # ------------------------------------------------------------------ #
    # API Server                                                           #
    # ------------------------------------------------------------------ #
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000

    # Optional API key for authentication.
    # When left as empty string, authentication is disabled (development mode).
    API_KEY: str = Field(default="", description="Bearer/X-API-Key token for request auth")

    # ------------------------------------------------------------------ #
    # Google / Gemini                                                      #
    # ------------------------------------------------------------------ #
    GOOGLE_API_KEY: str = Field(..., description="Google AI Studio API key (required)")
    GEMINI_MODEL: str = "gemini-1.5-pro"
    GEMINI_EMBEDDING_MODEL: str = "models/text-embedding-004"

    # ------------------------------------------------------------------ #
    # ChromaDB (vector store)                                              #
    # ------------------------------------------------------------------ #
    CHROMA_HOST: str = "localhost"
    CHROMA_PORT: int = 8001
    CHROMA_COLLECTION: str = "sre_knowledge_base"

    # ------------------------------------------------------------------ #
    # Observability back-ends                                              #
    # ------------------------------------------------------------------ #
    PROMETHEUS_URL: str = "http://localhost:9090"
    LOKI_URL: str = "http://localhost:3100"
    GRAFANA_URL: str = "http://localhost:3000"

    # ------------------------------------------------------------------ #
    # RAG / chunking                                                       #
    # ------------------------------------------------------------------ #
    CHUNK_SIZE: int = Field(default=1000, ge=100, description="Characters per document chunk")
    CHUNK_OVERLAP: int = Field(default=200, ge=0, description="Overlap between consecutive chunks")
    RETRIEVER_TOP_K: int = Field(default=5, ge=1, le=50, description="Number of docs to retrieve")

    # ------------------------------------------------------------------ #
    # LLM generation parameters                                           #
    # ------------------------------------------------------------------ #
    MAX_TOKENS: int = Field(default=8192, ge=256, description="Maximum output tokens per request")
    TEMPERATURE: float = Field(
        default=0.1, ge=0.0, le=2.0, description="Sampling temperature for the model"
    )

    # ------------------------------------------------------------------ #
    # CORS                                                                 #
    # ------------------------------------------------------------------ #
    CORS_ORIGINS: List[str] = Field(
        default=["*"],
        description="List of allowed CORS origins; use ['*'] to allow all",
    )

    # ------------------------------------------------------------------ #
    # Logging                                                              #
    # ------------------------------------------------------------------ #
    LOG_LEVEL: str = Field(
        default="INFO",
        description="Python logging level: DEBUG, INFO, WARNING, ERROR, CRITICAL",
    )

    # ------------------------------------------------------------------ #
    # Convenience helpers                                                  #
    # ------------------------------------------------------------------ #

    @property
    def chroma_url(self) -> str:
        """Full HTTP URL for the ChromaDB HTTP client."""
        return f"http://{self.CHROMA_HOST}:{self.CHROMA_PORT}"

    @property
    def auth_enabled(self) -> bool:
        """Return True when API key authentication is active."""
        return bool(self.API_KEY)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """
    Return the cached singleton Settings instance.

    Using ``@lru_cache`` means the .env file and environment variables are read
    exactly once per process, which is cheap and thread-safe for reads.

    Example::

        from app.core.config import get_settings
        settings = get_settings()
        print(settings.GEMINI_MODEL)
    """
    return Settings()  # type: ignore[call-arg]
