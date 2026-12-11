"""Application configuration (env-only, validated at startup)."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_FALLBACK_JWT_SECRET = "dev-only-insecure-secret-change-me"  # noqa: S105

# Local development often runs the UI on localhost, on 127.0.0.1, or - on WSL2 -
# on a private LAN address that the Windows browser uses. Allowing those origins
# in dev only avoids a CORS "Failed to fetch" during the demo. Production never
# uses this pattern.
DEV_CORS_ORIGIN_REGEX = (
    r"^https?://("
    r"localhost|127\.0\.0\.1|\[::1\]"
    r"|10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
    r"|192\.168\.\d{1,3}\.\d{1,3}"
    r"|172\.(1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}"
    r")(:\d{1,5})?$"
)


class Settings(BaseSettings):
    """All configuration comes from environment variables (or a local .env).

    The application refuses to start when a required value is missing or
    malformed. No secret has a production default.
    """

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        # A failed validation must never print the loaded values: they include
        # database passwords and API keys (found during the T067 runbook run).
        hide_input_in_errors=True,
    )

    # --- runtime -----------------------------------------------------------
    app_env: Literal["dev", "production"] = "dev"
    app_name: str = "EDU_SAAS"
    api_prefix: str = "/api/v1"
    log_level: str = "INFO"

    # --- database ----------------------------------------------------------
    database_url: str = "sqlite+aiosqlite:///./demo.db"
    database_echo: bool = False
    database_pool_size: int = 5
    database_max_overflow: int = 5
    # Optional DDL-capable URL used only by Alembic (e.g. the app_migrator role).
    # Empty means migrations use DATABASE_URL, as before.
    migration_database_url: str = ""
    # Optional URL used only by scripts/bootstrap_admin.py (002 R-7, app_bootstrap).
    # Empty means the bootstrap uses DATABASE_URL.
    bootstrap_database_url: str = ""

    # --- authentication ----------------------------------------------------
    auth_mode: Literal["dev", "supabase"] = "dev"
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_jwt_secret: str = ""
    supabase_jwt_issuer: str = ""
    supabase_jwt_audience: str = "authenticated"
    dev_jwt_secret: str = DEV_FALLBACK_JWT_SECRET
    dev_auth_email: str = "student@example.com"

    # --- academic context --------------------------------------------------
    server_timezone: str = "Africa/Cairo"

    # --- conversation memory / sessions ------------------------------------
    session_inactivity_minutes: int = Field(default=15, ge=1, le=24 * 60)
    rolling_summary_interval: int = Field(default=5, ge=1, le=50)
    recent_message_window_min: int = Field(default=2, ge=0, le=20)
    recent_message_window_max: int = Field(default=4, ge=1, le=50)

    # --- AI (provider selection is an open governance decision R-4) --------
    ai_provider: Literal["mock", "openai", "groq", "gemini", "custom"] = "mock"
    ai_model: str = "mock-grounded-v1"
    ai_api_key: str = ""
    ai_base_url: str = ""
    # Optional second provider, used only when the primary fails (V2.1).
    ai_fallback_provider: Literal["none", "openai", "groq", "gemini", "custom"] = "none"
    ai_fallback_model: str = ""
    ai_fallback_api_key: str = ""
    ai_fallback_base_url: str = ""
    # Per-vendor keys; used when AI_API_KEY / AI_FALLBACK_API_KEY are empty.
    groq_api_key: str = ""
    gemini_api_key: str = ""
    ai_timeout_seconds: float = Field(default=45.0, gt=0, le=300)
    # Bounded retries for transient provider failures only (429, 5xx, timeouts).
    ai_max_retries: int = Field(default=2, ge=0, le=5)
    ai_retry_backoff_seconds: float = Field(default=0.5, ge=0, le=8)

    # --- http --------------------------------------------------------------
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    # Optional regex for extra allowed origins (e.g. a LAN address).
    cors_origin_regex: str = ""

    @field_validator("cors_origins")
    @classmethod
    def _strip_origins(cls, value: str) -> str:
        return value.strip()

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def effective_cors_origin_regex(self) -> str | None:
        """Explicit regex wins; dev otherwise accepts local/private-network UIs."""
        if self.cors_origin_regex:
            return self.cors_origin_regex
        return None if self.is_production else DEV_CORS_ORIGIN_REGEX

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def effective_migration_database_url(self) -> str:
        """URL Alembic connects with; the runtime engine never uses it."""
        return self.migration_database_url or self.database_url

    @property
    def effective_supabase_issuer(self) -> str | None:
        """Explicit issuer wins; otherwise derive the standard Supabase issuer."""
        if self.supabase_jwt_issuer:
            return self.supabase_jwt_issuer.rstrip("/")
        if self.supabase_url:
            return f"{self.supabase_url.rstrip('/')}/auth/v1"
        return None

    @model_validator(mode="after")
    def _enforce_production_invariants(self) -> Settings:
        if self.recent_message_window_min > self.recent_message_window_max:
            raise ValueError("RECENT_MESSAGE_WINDOW_MIN must be <= RECENT_MESSAGE_WINDOW_MAX")

        if not self.is_production:
            return self

        problems: list[str] = []
        if self.auth_mode != "supabase":
            problems.append("AUTH_MODE must be 'supabase' in production")
        if not self.supabase_url:
            problems.append("SUPABASE_URL is required in production")
        if not (self.supabase_jwt_secret or self.supabase_url):
            problems.append("SUPABASE_JWT_SECRET or SUPABASE_URL is required in production")
        if self.dev_jwt_secret == DEV_FALLBACK_JWT_SECRET:
            problems.append("DEV_JWT_SECRET must not use the insecure development default")
        if self.database_url.startswith("sqlite"):
            problems.append("DATABASE_URL must point to PostgreSQL in production")
        if problems:
            raise ValueError("Invalid production configuration: " + "; ".join(problems))
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
