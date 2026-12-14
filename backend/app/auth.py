"""Verifying Supabase access tokens (JWTs) on protected routes.

How it fits together:
1. The frontend logs in through Supabase Auth and gets an access token.
2. It sends that token on each request: `Authorization: Bearer <token>`.
3. `get_current_claims` (a FastAPI dependency) checks the token's signature against
   Supabase's *public* keys (the JWKS), then checks who issued it, who it's for,
   and that it hasn't expired. Any failure -> 401.

Add `claims: Annotated[AuthClaims, Depends(get_current_claims)]` to a route to protect it.
"""

import logging
import uuid
from dataclasses import dataclass
from functools import lru_cache
from typing import Annotated, Any

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import get_settings

logger = logging.getLogger(__name__)

# Only asymmetric algorithms: the server holds no signing secret, just public keys.
# Never allow "none" or HS256 here; that would let attackers forge tokens
# (HS256 with the public key as the "secret" is the classic algorithm-confusion attack).
ALLOWED_ALGORITHMS = ["ES256", "RS256"]
AUDIENCE = "authenticated"

# auto_error=False so we return our own 401 (with WWW-Authenticate) instead of FastAPI's 403.
_bearer = HTTPBearer(auto_error=False, description="Supabase access token")


@dataclass(frozen=True)
class AuthClaims:
    """The parts of a verified token the app uses."""

    user_id: uuid.UUID  # = Supabase auth user id = users.id
    email: str | None


def _unauthorized() -> HTTPException:
    # One generic message for every failure: don't tell attackers which check tripped.
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )


@lru_cache
def get_jwks_client() -> jwt.PyJWKClient:
    """One shared client that downloads Supabase's public keys and caches them.

    Keys are refetched after `lifespan` seconds, or right away if a token names a key
    id we haven't seen (Supabase rotated keys). Tests override this dependency.
    """
    return jwt.PyJWKClient(get_settings().jwks_url, cache_keys=True, lifespan=600, timeout=5)


def get_current_claims(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    jwks: Annotated[jwt.PyJWKClient, Depends(get_jwks_client)],
) -> AuthClaims:
    """FastAPI dependency: the verified identity of the caller, or a 401."""
    if credentials is None:
        raise _unauthorized()
    token = credentials.credentials

    try:
        # Picks the public key named by the token's "kid" header. Passing the PyJWK
        # (not just the raw key) makes PyJWT also insist the token uses that key's algorithm.
        signing_key = jwks.get_signing_key_from_jwt(token)
        payload: dict[str, Any] = jwt.decode(
            token,
            signing_key,
            algorithms=ALLOWED_ALGORITHMS,
            audience=AUDIENCE,
            issuer=get_settings().jwt_issuer,
            options={"require": ["exp", "iat", "sub", "aud", "iss"]},
            leeway=30,  # tolerate small clock differences between servers
        )
    except jwt.PyJWKClientConnectionError:
        # We couldn't reach Supabase to get keys: our problem, not the caller's.
        logger.exception("Could not fetch Supabase JWKS")
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Auth temporarily unavailable")
    except jwt.PyJWTError as exc:
        logger.info("Rejected token: %s", exc)
        raise _unauthorized()

    # Signed-in users have role "authenticated". Reject Supabase anonymous sign-ins,
    # which we don't support.
    if payload.get("role") != AUDIENCE or payload.get("is_anonymous") is True:
        logger.info("Rejected token: role=%r is_anonymous=%r", payload.get("role"), payload.get("is_anonymous"))
        raise _unauthorized()

    try:
        user_id = uuid.UUID(payload["sub"])
    except (ValueError, TypeError):
        logger.info("Rejected token: sub is not a UUID")
        raise _unauthorized()

    email = payload.get("email")
    return AuthClaims(user_id=user_id, email=email if isinstance(email, str) and email else None)


CurrentClaims = Annotated[AuthClaims, Depends(get_current_claims)]
