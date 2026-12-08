from typing import Any

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    vt_api_key: str | None = None
    log_level: str = "INFO"
    env: str = "dev"
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.5-flash-lite"
    openrouter_api_key: str | None = None
    openrouter_model: str = "google/gemini-2.5-flash-lite"
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/dnscope"
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    rate_limit_per_minute: int = 60
    api_key_header_name: str = "X-API-Key"
    job_recovery_stale_seconds: int = 60
    api_key_hmac_secret: str = "dev-insecure-hmac-secret-change-in-production"
    cors_allowed_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    public_rate_limit_per_hour: int = 10
    public_llm_daily_cap: int = 500
    public_result_ttl_seconds: int = 3600

    @field_validator("cors_allowed_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, v: Any) -> list[str]:
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        if isinstance(v, list):
            return [str(origin).strip() for origin in v if str(origin).strip()]
        return []
