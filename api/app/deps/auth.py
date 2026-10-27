"""Authentication guards: verify Supabase JWTs via JWKS and read the role from ``app_metadata``.

The top-level ``role`` claim (always ``authenticated``) is never read.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import jwt
from fastapi import Request
from jwt import PyJWKClient
from jwt.exceptions import PyJWKClientConnectionError, PyJWKClientError, PyJWKSetError

from app.errors import forbidden, misconfigured, unauthorized, unavailable

logger = logging.getLogger(__name__)

ALGORITHMS = ["ES256", "RS256"]
AUDIENCE = "authenticated"
LEEWAY_SECONDS = 10
ROLES = ("user", "editor", "admin")
ADMIN_ROLES = frozenset({"editor", "admin"})
REQUIRED_CLAIMS = ["exp", "iat", "sub", "iss", "aud"]


@dataclass(frozen=True)
class Caller:
    user_id: str
    role: str
    email: str | None = None


class JwtVerifier:
    """Verifies a bearer token and returns the caller.

    ``signing_key_for(token)`` returns the public key for the token's ``kid``; it is a
    parameter so tests can supply local keys without network.
    """

    def __init__(self, issuer: str, audience: str, signing_key_for: Callable[[str], Any]) -> None:
        self.issuer = issuer
        self.audience = audience
        self._signing_key_for = signing_key_for

    @classmethod
    def from_supabase_url(cls, supabase_url: str) -> JwtVerifier:
        issuer = f"{supabase_url}/auth/v1"
        client = PyJWKClient(
            f"{issuer}/.well-known/jwks.json", cache_keys=False, lifespan=300, timeout=3
        )
        return cls(issuer, AUDIENCE, lambda token: client.get_signing_key_from_jwt(token).key)

    def verify(self, token: str) -> Caller:
        try:
            header = jwt.get_unverified_header(token)
        except jwt.InvalidTokenError:
            raise unauthorized() from None
        if header.get("alg") not in ALGORITHMS or not header.get("kid"):
            raise unauthorized()
        try:
            key = self._signing_key_for(token)
        except (PyJWKClientConnectionError, PyJWKSetError, ValueError):
            logger.warning("JWKS unavailable")
            raise unavailable() from None
        except PyJWKClientError:
            raise unauthorized() from None
        except jwt.InvalidTokenError:
            raise unauthorized() from None
        try:
            claims = jwt.decode(
                token,
                key,
                algorithms=ALGORITHMS,
                issuer=self.issuer,
                audience=self.audience,
                leeway=LEEWAY_SECONDS,
                options={"require": REQUIRED_CLAIMS},
            )
        except (jwt.InvalidTokenError, jwt.InvalidKeyError, TypeError, ValueError):
            raise unauthorized() from None
        if claims.get("is_anonymous") is True:
            raise unauthorized()
        sub = claims.get("sub")
        if not isinstance(sub, str) or not sub:
            raise unauthorized()
        return Caller(user_id=sub, role=_role_of(claims), email=_email_of(claims))


def _role_of(claims: dict[str, Any]) -> str:
    app_metadata = claims.get("app_metadata")
    role = app_metadata.get("user_role") if isinstance(app_metadata, dict) else None
    return role if isinstance(role, str) and role in ROLES else "user"


def _email_of(claims: dict[str, Any]) -> str | None:
    email = claims.get("email")
    return email if isinstance(email, str) and email else None


def _bearer_token(request: Request) -> str:
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    token = token.strip()
    if scheme.lower() != "bearer" or not token:
        raise unauthorized()
    return token


def require_user(request: Request) -> Caller:
    """Any signed-in caller (sync, so the JWKS fetch runs in the threadpool)."""
    token = _bearer_token(request)
    verifier: JwtVerifier | None = getattr(request.app.state, "verifier", None)
    if verifier is None:
        logger.error("SUPABASE_URL is not set; cannot verify tokens")
        raise misconfigured()
    return verifier.verify(token)


def require_admin(request: Request) -> Caller:
    """An ``editor`` or ``admin`` caller."""
    caller = require_user(request)
    if caller.role not in ADMIN_ROLES:
        raise forbidden()
    return caller
