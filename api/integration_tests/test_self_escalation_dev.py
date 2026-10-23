"""Story 1.7b against dev: no client path may turn a ``user`` into an editor or admin."""

from __future__ import annotations

import uuid

import httpx
import psycopg
from fastapi.testclient import TestClient

from conftest import DevEnv, jwt_payload, login_session
from config.settings import load_settings
from testing.probe import build_probe_app


def test_client_paths_cannot_escalate_a_user(dev_env: DevEnv, test_user: dict[str, str]) -> None:
    session = login_session(dev_env, test_user["email"], test_user["password"])
    token = session["access_token"]
    headers = {"apikey": dev_env.anon_key, "Authorization": f"Bearer {token}"}
    rest = f"{dev_env.url}/rest/v1"

    # Auth API: metadata writes are accepted or rejected, but must never reach the role.
    put = httpx.put(
        f"{dev_env.url}/auth/v1/user",
        headers=headers,
        json={"data": {"user_role": "admin"}, "app_metadata": {"user_role": "admin"}},
        timeout=30,
    )
    assert put.status_code < 500, put.status_code
    if put.is_success:
        assert put.json().get("app_metadata", {}).get("user_role") != "admin"

    attempts = [
        httpx.patch(f"{rest}/profiles", headers=headers, params={"id": f"eq.{test_user['id']}"},
                    json={"role": "admin"}, timeout=30),
        httpx.delete(f"{rest}/profiles", headers=headers, params={"id": f"eq.{test_user['id']}"}, timeout=30),
        httpx.post(f"{rest}/profiles", headers=headers,
                   json={"id": str(uuid.uuid4()), "role": "admin"}, timeout=30),
        httpx.post(f"{rest}/rpc/custom_access_token_hook", headers=headers,
                   json={"event": {"user_id": test_user["id"], "claims": {}}}, timeout=30),
        httpx.post(f"{rest}/rpc/handle_new_user", headers=headers, json={}, timeout=30),
    ]
    assert [r.status_code for r in attempts if r.is_success] == []

    with psycopg.connect(dev_env.database_url, autocommit=True) as conn:
        row = conn.execute("SELECT role FROM public.profiles WHERE id = %s", (test_user["id"],)).fetchone()
    assert row == ("user",)

    refreshed = httpx.post(
        f"{dev_env.url}/auth/v1/token",
        params={"grant_type": "refresh_token"},
        headers={"apikey": dev_env.anon_key},
        json={"refresh_token": session["refresh_token"]},
        timeout=30,
    )
    assert refreshed.status_code == 200, refreshed.text
    new_token = refreshed.json()["access_token"]
    assert jwt_payload(new_token)["app_metadata"]["user_role"] == "user"

    client = TestClient(build_probe_app(load_settings({"APP_ENV": "test", "SUPABASE_URL": dev_env.url})))
    assert client.get("/probe/admin", headers={"Authorization": f"Bearer {new_token}"}).status_code == 403
