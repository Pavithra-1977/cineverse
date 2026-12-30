"""All settings come from environment variables or backend/.env."""

from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    environment: Literal["development", "production"] = "development"
    database_url: str
    supabase_url: str
    supabase_secret_key: str
    redis_url: str = ""
    cors_origins: str = "http://localhost:5173"
    trust_proxy: bool = False

    documents_bucket: str = "vendor-documents"
    document_link_seconds: int = 300
    max_document_bytes: int = 5 * 1024 * 1024
    max_documents: int = 5
    posters_bucket: str = "posters"
    max_poster_bytes: int = 2 * 1024 * 1024

    requests_per_minute: int = 120
    applications_per_hour: int = 10

    hold_seconds: int = 300
    max_seats_per_booking: int = 10

    # Demo figures for an educational project, not real tax advice.
    convenience_fee_percent: int = 5
    tax_percent: int = 18
    cancel_until_hours: int = 2

    # The chatbot is off until there is a key. Suggestions never need one.
    anthropic_api_key: str = ""
    chat_model: str = "claude-opus-5-6"
    chat_questions_per_day: int = 30
    chat_questions_per_day_everyone: int = 300

    @field_validator("supabase_url")
    @classmethod
    def no_trailing_slash(cls, value: str) -> str:
        return value.strip().rstrip("/")

    @model_validator(mode="after")
    def ready_for_the_public(self) -> Self:
        """Stops a public release from starting with settings meant for one computer."""
        if self.environment == "production":
            if not self.redis_url:
                raise ValueError("REDIS_URL is needed in production")
            if "localhost" in self.cors_origins or "*" in self.cors_origins:
                raise ValueError("CORS_ORIGINS must be the website's own https address")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def jwt_issuer(self) -> str:
        return f"{self.supabase_url}/auth/v1"

    @property
    def jwks_url(self) -> str:
        return f"{self.jwt_issuer}/.well-known/jwks.json"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
