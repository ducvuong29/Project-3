"""Story 1.5a against dev: profile row, RLS, REST denial and the JWT role claim."""

from __future__ import annotations

import httpx
import psycopg

from conftest import DevEnv, jwt_payload, login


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

    token = login(dev_env, test_user)

    authed = httpx.get(
        rest,
        headers={"apikey": dev_env.anon_key, "Authorization": f"Bearer {token}"},
        timeout=30,
    )
    assert authed.status_code == 403, authed.text

    claims = jwt_payload(token)
    assert _user_role(claims) == "user"
    assert claims["role"] == "authenticated"

    # The stored role, not the default, must reach the JWT.
    with psycopg.connect(dev_env.database_url, autocommit=True) as conn:
        conn.execute("UPDATE public.profiles SET role = 'editor' WHERE id = %s", (test_user["id"],))
    assert _user_role(jwt_payload(login(dev_env, test_user))) == "editor"
