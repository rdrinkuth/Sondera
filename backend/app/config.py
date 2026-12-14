"""App settings, loaded from environment variables / backend/.env."""

from functools import lru_cache
from pathlib import Path

from pydantic import HttpUrl, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/.env, found relative to this file so it works no matter where you run from.
ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    app_name: str = "Sondera API"
    # Real environment variables override values in .env.
    database_url: str
    test_database_url: str = "postgresql+psycopg://localhost/sondera_test"
    # Your Supabase project URL, e.g. https://abcd1234.supabase.co (Project Settings > API).
    # Tokens are only accepted if Supabase at this URL issued them.
    supabase_url: HttpUrl

    @field_validator("supabase_url")
    @classmethod
    def _require_https(cls, url: HttpUrl) -> HttpUrl:
        # Keys fetched over plain http could be swapped by anyone on the network.
        if url.scheme != "https":
            raise ValueError("SUPABASE_URL must use https")
        return url

    @property
    def jwt_issuer(self) -> str:
        """The `iss` claim Supabase puts in every access token for this project."""
        return f"{str(self.supabase_url).rstrip('/')}/auth/v1"

    @property
    def jwks_url(self) -> str:
        """Where Supabase publishes the public keys that sign its tokens."""
        return f"{self.jwt_issuer}/.well-known/jwks.json"


@lru_cache
def get_settings() -> Settings:
    """Read settings once and reuse them (lru_cache = simple memoization)."""
    return Settings()  # type: ignore[call-arg]  # values come from env, not args
