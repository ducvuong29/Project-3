"""Access-token source for the runner: a static ``EVAL_JWT`` or a self-refreshing Supabase login.

Supabase access tokens last about an hour, so a long run logs in with ``EVAL_EMAIL`` /
``EVAL_PASSWORD`` and refreshes before expiry. Tokens, the password and the keys stay in
memory; errors name only the step and the HTTP status.
"""

from __future__ import annotations

import base64
import json
import time
from collections.abc import Callable, Mapping

import httpx

from runner.errors import RunAborted

LOGIN_NAMES = ("EVAL_EMAIL", "EVAL_PASSWORD", "SUPABASE_URL", "SUPABASE_ANON_KEY")
REFRESH_MARGIN_S = 300


def credentials_available(environ: Mapping[str, str]) -> bool:
    """True when either the static token or the full login set is present."""
    return bool(environ.get("EVAL_JWT")) or all(environ.get(n) for n in LOGIN_NAMES)


def auth_names_missing() -> str:
    return "EVAL_JWT (or " + ", ".join(LOGIN_NAMES) + ")"


def token_expiry(token: str) -> float:
    """``exp`` claim of a JWT (payload decoded, signature not checked); 0 when unreadable."""
    try:
        segment = token.split(".")[1]
        return float(json.loads(base64.urlsafe_b64decode(segment + "=" * (-len(segment) % 4)))["exp"])
    except (IndexError, ValueError, KeyError, TypeError):
        return 0.0


class StaticToken:
    """Today's behaviour: one ``EVAL_JWT`` for the whole run; a 401 cannot be repaired."""

    refreshable = False

    def __init__(self, token: str) -> None:
        self._token = token

    def token(self) -> str:
        return self._token

    def force_refresh(self) -> str:
        return self._token


class SupabaseSession:
    """Password login, then refresh-token renewal when the access token is within 5 minutes of ``exp``."""

    refreshable = True

    def __init__(
        self, *, url: str, anon_key: str, email: str, password: str,
        client: httpx.Client | None = None, clock: Callable[[], float] = time.time,
    ) -> None:
        self._url = url.rstrip("/")
        self._anon_key = anon_key
        self._email = email
        self._password = password
        self._client = client or httpx.Client(timeout=30.0)
        self._clock = clock
        self._access = ""
        self._refresh = ""

    def token(self) -> str:
        if not self._access:
            self._login()
        elif token_expiry(self._access) - self._clock() < REFRESH_MARGIN_S:
            self.force_refresh()
        return self._access

    def force_refresh(self) -> str:
        """Renew with the refresh token; a failed refresh falls back to a fresh password login."""
        if self._refresh:
            try:
                self._grant("refresh_token", {"refresh_token": self._refresh}, "refresh")
                return self._access
            except RunAborted:
                pass
        self._login()
        return self._access

    def _login(self) -> None:
        self._grant("password", {"email": self._email, "password": self._password}, "login")

    def _grant(self, grant_type: str, body: dict[str, str], step: str) -> None:
        try:
            response = self._client.post(
                f"{self._url}/auth/v1/token", params={"grant_type": grant_type},
                headers={"apikey": self._anon_key}, json=body,
            )
        except httpx.HTTPError as exc:
            raise RunAborted(f"{type(exc).__name__} during auth {step}") from None
        if response.status_code != 200:
            raise RunAborted(f"auth {step} failed: http {response.status_code}")
        try:
            data = response.json()
            self._access, self._refresh = data["access_token"], data["refresh_token"]
        except (ValueError, KeyError, TypeError):
            raise RunAborted(f"auth {step} failed: unexpected response") from None


def token_source(
    environ: Mapping[str, str], *, client: httpx.Client | None = None,
    clock: Callable[[], float] = time.time,
) -> StaticToken | SupabaseSession:
    """Self-refreshing login when the full email/password set is present, else the static JWT."""
    if all(environ.get(n) for n in LOGIN_NAMES):
        return SupabaseSession(
            url=environ["SUPABASE_URL"], anon_key=environ["SUPABASE_ANON_KEY"],
            email=environ["EVAL_EMAIL"], password=environ["EVAL_PASSWORD"], client=client, clock=clock,
        )
    return StaticToken(environ["EVAL_JWT"])
