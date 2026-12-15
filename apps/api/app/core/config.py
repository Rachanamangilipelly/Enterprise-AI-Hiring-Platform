"""Typed application settings loaded strictly from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_RESOLVED_FILE = Path(__file__).resolve()
API_DIR = _RESOLVED_FILE.parents[2]
ROOT_DIR = _RESOLVED_FILE.parents[4] if len(_RESOLVED_FILE.parents) > 4 else API_DIR


class Settings(BaseSettings):
    """Application configuration sourced from environment variables and .env."""

    model_config = SettingsConfigDict(
        env_file=(str(ROOT_DIR / ".env"), str(API_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Enterprise AI Hiring Platform"
    app_env: Literal["development", "staging", "production", "test"] = "development"
    debug: bool = True
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Persistence
    database_url: str = Field(
        default=f"sqlite+aiosqlite:///{(API_DIR / 'storage' / 'ai_hiring.db').as_posix()}"
    )
    redis_url: str = "redis://localhost:6379/0"

    # LLM Gateway
    llm_provider: Literal["mock", "gemini"] = "mock"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    gemini_embedding_model: str = "text-embedding-004"
    embedding_dim: int = 768

    # Security & JWT
    jwt_secret: str = "dev-only-insecure-secret-change-in-production-32chars"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 120
    rate_limit_per_minute: int = 120

    # Storage
    storage_backend: Literal["local", "s3"] = "local"
    local_storage_path: str = str(API_DIR / "storage" / "uploads")
    s3_bucket: str = "ai-hiring-platform-artifacts"
    aws_region: str = "us-east-1"
    max_upload_bytes: int = 10 * 1024 * 1024  # 10 MB

    # Isolated Code Execution (Judge0)
    judge0_enabled: bool = False
    judge0_url: str = "http://localhost:2358"
    judge0_auth_token: str = ""

    # Speech & LiveKit
    speech_provider: Literal["mock", "openai", "deepgram"] = "mock"
    livekit_url: str = ""
    livekit_api_key: str = ""
    livekit_api_secret: str = ""

    # Email Notifications
    email_provider: Literal["console", "smtp"] = "console"
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_from: str = "noreply@aihiring.local"

    @property
    def cors_origin_list(self) -> list[str]:
        """Return parsed CORS allowed origin URLs."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_postgres(self) -> bool:
        """Return True when configured with a PostgreSQL DSN."""
        return self.database_url.startswith("postgresql")

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        """Reject insecure defaults when running in production."""
        if self.app_env == "production" and (
            "insecure" in self.jwt_secret or len(self.jwt_secret) < 32
        ):
            raise ValueError("Production requires a strong JWT_SECRET (>= 32 characters).")
        return self


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
