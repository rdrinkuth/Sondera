"""Shared test fixtures.

Tests run against the local TEST_DATABASE_URL database, never your dev or Supabase DB.
Each test runs inside a transaction that is rolled back afterwards, so tests can't
leave data behind or affect each other.
"""

import os
import time
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

# Must be set before app modules read settings. Tests never contact this URL:
# the JWKS client is replaced by FakeJWKS below.
os.environ["SUPABASE_URL"] = "https://test-project.supabase.co"

import jwt  # noqa: E402
import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from cryptography.hazmat.primitives import serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import ec  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.auth import get_jwks_client  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.db import get_db  # noqa: E402
from app.main import app  # noqa: E402

BACKEND_DIR = Path(__file__).resolve().parent.parent
TEST_DATABASE_URL = get_settings().test_database_url
test_engine = create_engine(TEST_DATABASE_URL)


@pytest.fixture(scope="session", autouse=True)
def migrated_test_db() -> None:
    """Bring the test database up to the latest migration once per test run."""
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    config.set_main_option("sqlalchemy.url", TEST_DATABASE_URL)
    command.upgrade(config, "head")


@pytest.fixture
def db_session() -> Iterator[Session]:
    """A session whose changes are all rolled back when the test ends."""
    connection = test_engine.connect()
    transaction = connection.begin()
    # create_savepoint: code under test can call commit() without really committing.
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


# ---------- Fake Supabase signing key ----------
# Stands in for Supabase's key pair: tests sign tokens with the private half, and the
# app verifies them with the public half, exactly as it would with real Supabase.
TEST_ISSUER = "https://test-project.supabase.co/auth/v1"
TEST_KID = "test-kid"
TEST_PRIVATE_KEY = ec.generate_private_key(ec.SECP256R1())

_UNSET: Any = object()


class FakeJWKS:
    """Same interface as jwt.PyJWKClient, but serves our test key without any network."""

    def __init__(self) -> None:
        public_jwk = jwt.algorithms.ECAlgorithm.to_jwk(TEST_PRIVATE_KEY.public_key(), as_dict=True)
        self._keys = {TEST_KID: jwt.PyJWK({**public_jwk, "kid": TEST_KID, "alg": "ES256"})}

    def get_signing_key_from_jwt(self, token: str) -> jwt.PyJWK:
        kid = jwt.get_unverified_header(token).get("kid")
        if kid not in self._keys:
            raise jwt.PyJWKClientError(f"Unable to find a signing key that matches: {kid}")
        return self._keys[kid]


def make_token(
    *,
    sub: str | None = None,
    email: str = "someone@example.com",
    signing_key: ec.EllipticCurvePrivateKey = TEST_PRIVATE_KEY,
    kid: str = TEST_KID,
    exp: int | None = _UNSET,
    **overrides: Any,
) -> str:
    """A Supabase-style access token. Override any claim; pass exp=None to drop it."""
    now = int(time.time())
    claims: dict[str, Any] = {
        "sub": sub or str(uuid.uuid4()),
        "aud": "authenticated",
        "iss": TEST_ISSUER,
        "role": "authenticated",
        "email": email,
        "is_anonymous": False,
        "iat": now,
        "exp": now + 3600 if exp is _UNSET else exp,
        **overrides,
    }
    claims = {k: v for k, v in claims.items() if v is not None}
    return jwt.encode(claims, signing_key, algorithm="ES256", headers={"kid": kid})


@pytest.fixture
def jwks_public_pem() -> bytes:
    return TEST_PRIVATE_KEY.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )


@pytest.fixture
def client(db_session: Session) -> Iterator[TestClient]:
    """HTTP client for the app, using the test DB session and the fake signing key."""
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_jwks_client] = FakeJWKS
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
