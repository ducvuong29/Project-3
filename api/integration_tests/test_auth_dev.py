"""Story 1.5a against dev: profile row, RLS, REST denial and the JWT role claim."""

from __future__ import annotations

import base64
import json

import httpx
import psycopg

from conftest import DevEnv


def _jwt_payload(token: str) -> dict:
    segment = token.split(".")[1]
    return json.loads(base64.urlsafe_b64decode(segment + "=" * (-len(segment) % 4)))


def _login(dev_env: DevEnv, user: dict[str, str]) -> str:
    response = httpx.post(
        f"{dev_env.url}/auth/v1/token",
        params={"grant_type": "password"},
        headers={"apikey": dev_env.anon_key},
        json={"email": user["email"], "password": user["password"]},
        timeout=30,
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def _user_role(claims: dict) -> str:
    role = claims.get("app_metadata", {}).get("user_role")
    assert role is not None, "custom_access_token_hook not enabled on dev (runbook §2.3)"
    return role


def test_signup_creates_profile_denies_clients_and_puts_role_in_jwt(
    dev_env: DevEnv, test_user: dict[str, str]
) -> None:
    with psycopg.connect(dev_env.database_url, autocommit=True) as conn:
        profile = conn.execute(
            "SELECT role FROM public.profiles WHERE id = %s", (test_user["id"],)
        ).fetchone()
        rls = conn.execute(
            "SELECT relrowsecurity FROM pg_class WHERE oid = 'public.profiles'::regclass"
        ).fetchone()
    assert profile is not None and profile[0] == "user"
    assert rls is not None and rls[0] is True

    rest = f"{dev_env.url}/rest/v1/profiles"
    anon = httpx.get(rest, headers={"apikey": dev_env.anon_key}, timeout=30)
    assert anon.status_code == 401, anon.text

    token = _login(dev_env, test_user)

    authed = httpx.get(
        rest,
        headers={"apikey": dev_env.anon_key, "Authorization": f"Bearer {token}"},
        timeout=30,
    )
    assert authed.status_code == 403, authed.text

    claims = _jwt_payload(token)
    assert _user_role(claims) == "user"
    assert claims["role"] == "authenticated"

    # The stored role, not the default, must reach the JWT.
    with psycopg.connect(dev_env.database_url, autocommit=True) as conn:
        conn.execute("UPDATE public.profiles SET role = 'editor' WHERE id = %s", (test_user["id"],))
    assert _user_role(_jwt_payload(_login(dev_env, test_user))) == "editor"
