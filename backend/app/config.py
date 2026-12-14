"""App settings, loaded from environment variables / backend/.env."""

import re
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

    # Comma-separated browser origins allowed to call the API (your frontend's URL),
    # e.g. "http://localhost:5173,https://sondera.vercel.app". Exact matches only.
    cors_origins: str = "http://localhost:5173"

    @field_validator("cors_origins")
    @classmethod
    def _check_cors_origins(cls, value: str) -> str:
        for origin in (o.strip() for o in value.split(",")):
            # An origin is scheme://host[:port], with no path and no trailing slash
            # (browsers send it exactly like that, so anything else would never match).
            # "*" would let any website call the API with a user's token.
            if not re.fullmatch(r"https?://[A-Za-z0-9.-]+(:\d+)?", origin):
                raise ValueError(f"Invalid CORS origin {origin!r} (no '*', paths or trailing '/')")
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",")]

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
