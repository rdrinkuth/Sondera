"""Token verification (app/auth.py), exercised through GET /me.

Each test that expects a 401 builds a token that is wrong in exactly one way, so a
regression in any single check shows up as one failing test.
"""

import base64
import hashlib
import hmac
import json
import time
import uuid
from typing import Any

import jwt
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient

from app.auth import get_jwks_client
from app.main import app
from tests.conftest import TEST_ISSUER, make_token


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _assert_401(client: TestClient, token: str) -> None:
    response = client.get("/me", headers=_auth(token))
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"
    # Same message for every failure, so attackers learn nothing about which check failed.
    assert response.json() == {"detail": "Invalid or expired token"}


def test_missing_token_is_rejected(client: TestClient) -> None:
    response = client.get("/me")
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_garbage_token_is_rejected(client: TestClient) -> None:
    _assert_401(client, "not-a-jwt")


def test_expired_token_is_rejected(client: TestClient) -> None:
    _assert_401(client, make_token(exp=int(time.time()) - 60))


def test_token_without_expiry_is_rejected(client: TestClient) -> None:
    _assert_401(client, make_token(exp=None))


def test_wrong_audience_is_rejected(client: TestClient) -> None:
    _assert_401(client, make_token(aud="something-else"))


def test_wrong_issuer_is_rejected(client: TestClient) -> None:
    # A token from a *different* Supabase project must not work here.
    _assert_401(client, make_token(iss="https://other-project.supabase.co/auth/v1"))


def test_token_signed_by_another_key_is_rejected(client: TestClient) -> None:
    attacker_key = ec.generate_private_key(ec.SECP256R1())
    _assert_401(client, make_token(signing_key=attacker_key))


def test_unknown_key_id_is_rejected(client: TestClient) -> None:
    _assert_401(client, make_token(kid="unknown-kid"))


def test_alg_none_is_rejected(client: TestClient) -> None:
    claims = _valid_claims()
    token = jwt.encode(claims, key=None, algorithm="none", headers={"kid": "test-kid"})
    _assert_401(client, token)


def test_hs256_signed_with_public_key_is_rejected(client: TestClient, jwks_public_pem: bytes) -> None:
    """Classic "algorithm confusion": sign with HMAC, using the public key as the secret."""

    def b64(data: bytes) -> bytes:
        return base64.urlsafe_b64encode(data).rstrip(b"=")

    header = b64(json.dumps({"alg": "HS256", "typ": "JWT", "kid": "test-kid"}).encode())
    payload = b64(json.dumps(_valid_claims()).encode())
    signature = b64(hmac.new(jwks_public_pem, header + b"." + payload, hashlib.sha256).digest())
    _assert_401(client, (header + b"." + payload + b"." + signature).decode())


def test_anon_role_is_rejected(client: TestClient) -> None:
    _assert_401(client, make_token(role="anon"))


def test_anonymous_sign_in_is_rejected(client: TestClient) -> None:
    _assert_401(client, make_token(is_anonymous=True))


def test_non_uuid_subject_is_rejected(client: TestClient) -> None:
    _assert_401(client, make_token(sub="not-a-uuid"))


def test_jwks_unreachable_returns_503(client: TestClient) -> None:
    class DownJWKS:
        def get_signing_key_from_jwt(self, token: str) -> Any:
            raise jwt.PyJWKClientConnectionError("connection refused")

    app.dependency_overrides[get_jwks_client] = lambda: DownJWKS()
    response = client.get("/me", headers=_auth(make_token()))
    assert response.status_code == 503


def test_valid_token_without_profile_gets_404(client: TestClient) -> None:
    # Token is fine; the user just hasn't created a profile yet (POST /me).
    response = client.get("/me", headers=_auth(make_token()))
    assert response.status_code == 404
    assert response.json() == {"detail": "Profile not set up"}


def _valid_claims() -> dict[str, Any]:
    now = int(time.time())
    return {
        "sub": str(uuid.uuid4()),
        "aud": "authenticated",
        "iss": TEST_ISSUER,
        "role": "authenticated",
        "email": "someone@example.com",
        "iat": now,
        "exp": now + 3600,
    }
