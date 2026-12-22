"""Fixtures for tests that run against the shared dev Supabase project.

Not under ``api/tests`` (the default testpaths): these need network access and secrets.
Users are created through the admin API only (``email_confirm``), so no email is ever sent.
"""

from __future__ import annotations

import base64
import json
import os
import secrets
import uuid
from collections.abc import Iterator
from dataclasses import dataclass, field

import httpx
import psycopg
import pytest

REQUIRED_ENV = (
    "DEV_DATABASE_URL",
    "SUPABASE_DEV_URL",
    "SUPABASE_DEV_ANON_KEY",
    "SUPABASE_DEV_SERVICE_ROLE_KEY",
)
STALE_EMAIL_PATTERN = "it-%@example.com"
FIXTURE_LOCK_KEY = 7_017_001  # advisory lock held while the fixture users are seeded
FIXTURE_ROLES = {"a": "user", "b": "user", "editor": "editor", "admin": "admin"}


@dataclass(frozen=True)
class DevEnv:
    database_url: str = field(repr=False)
    url: str
    anon_key: str = field(repr=False)
    service_key: str = field(repr=False)


@pytest.fixture(scope="session")
def dev_env() -> DevEnv:
    missing = [name for name in REQUIRED_ENV if not os.environ.get(name)]
    if missing:
        pytest.fail("missing required environment variable(s): " + ", ".join(missing), pytrace=False)
    return DevEnv(
        database_url=os.environ["DEV_DATABASE_URL"],
        url=os.environ["SUPABASE_DEV_URL"].rstrip("/"),
        anon_key=os.environ["SUPABASE_DEV_ANON_KEY"],
        service_key=os.environ["SUPABASE_DEV_SERVICE_ROLE_KEY"],
    )


@pytest.fixture(scope="session", autouse=True)
def _sweep_stale_users(dev_env: DevEnv) -> None:
    """Remove users left behind by an interrupted earlier run (cascades to profiles)."""
    with psycopg.connect(dev_env.database_url, autocommit=True) as conn:
        conn.execute("DELETE FROM auth.users WHERE email LIKE %s AND created_at < now() - interval '1 hour'",
            (STALE_EMAIL_PATTERN,),
        )


@pytest.fixture()
def test_user(dev_env: DevEnv) -> Iterator[dict[str, str]]:
    email = f"it-{uuid.uuid4()}@example.com"
    password = f"Pw-{uuid.uuid4().hex}"
    headers = {
        "apikey": dev_env.service_key,
        "Authorization": f"Bearer {dev_env.service_key}",
    }
    response = httpx.post(
        f"{dev_env.url}/auth/v1/admin/users",
        headers=headers,
        json={"email": email, "password": password, "email_confirm": True},
        timeout=30,
    )
    assert response.status_code == 200, f"admin create failed: {response.status_code}"
    user_id = response.json()["id"]
    try:
        yield {"id": user_id, "email": email, "password": password}
    finally:
        httpx.delete(f"{dev_env.url}/auth/v1/admin/users/{user_id}", headers=headers, timeout=30)


def jwt_payload(token: str) -> dict:
    segment = token.split(".")[1]
    return json.loads(base64.urlsafe_b64decode(segment + "=" * (-len(segment) % 4)))


def login_session(dev_env: DevEnv, email: str, password: str) -> dict:
    """Password grant; the response carries ``access_token`` and ``refresh_token``."""
    response = httpx.post(
        f"{dev_env.url}/auth/v1/token",
        params={"grant_type": "password"},
        headers={"apikey": dev_env.anon_key},
        json={"email": email, "password": password},
        timeout=30,
    )
    assert response.status_code == 200, response.text
    return response.json()


def login(dev_env: DevEnv, user: dict[str, str]) -> str:
    return login_session(dev_env, user["email"], user["password"])["access_token"]


@dataclass(frozen=True)
class FixtureUser:
    id: str
    email: str
    role: str
    token: str = field(repr=False)


def _admin_headers(dev_env: DevEnv) -> dict[str, str]:
    return {"apikey": dev_env.service_key, "Authorization": f"Bearer {dev_env.service_key}"}


def seed_fixture_users(dev_env: DevEnv) -> dict[str, FixtureUser]:
    """Idempotently ensure the four fixed users exist with their roles; mint tokens in memory.

    Each run sets a fresh random password (never stored or printed) and logs in at once.
    """
    users: dict[str, FixtureUser] = {}
    with psycopg.connect(dev_env.database_url, autocommit=True) as conn:
        conn.execute("SET lock_timeout = '120s'")  # fail with a clear error instead of waiting forever
        conn.execute("SELECT pg_advisory_lock(%s)", (FIXTURE_LOCK_KEY,))
        try:
            for name, role in FIXTURE_ROLES.items():
                email = f"rag-fixture-{name}@example.com"
                password = f"Pw-{secrets.token_hex(16)}"
                row = conn.execute(
                    "SELECT id FROM auth.users WHERE lower(email) = %s", (email,)
                ).fetchone()
                if row is None:
                    response = httpx.post(
                        f"{dev_env.url}/auth/v1/admin/users",
                        headers=_admin_headers(dev_env),
                        json={"email": email, "password": password, "email_confirm": True},
                        timeout=30,
                    )
                    assert response.status_code == 200, f"create {email}: {response.status_code}"
                    user_id = response.json()["id"]
                else:
                    user_id = str(row[0])
                    response = httpx.put(
                        f"{dev_env.url}/auth/v1/admin/users/{user_id}",
                        headers=_admin_headers(dev_env),
                        json={"password": password, "email_confirm": True},
                        timeout=30,
                    )
                    assert response.status_code == 200, f"update {email}: {response.status_code}"
                conn.execute(
                    "INSERT INTO public.profiles (id, role) VALUES (%s, %s) "
                    "ON CONFLICT (id) DO UPDATE SET role = EXCLUDED.role",
                    (user_id, role),
                )
                token = login_session(dev_env, email, password)["access_token"]
                users[name] = FixtureUser(id=user_id, email=email, role=role, token=token)
        finally:
            conn.execute("SELECT pg_advisory_unlock(%s)", (FIXTURE_LOCK_KEY,))
    return users


@pytest.fixture(scope="session")
def fixture_users(dev_env: DevEnv) -> dict[str, FixtureUser]:
    return seed_fixture_users(dev_env)
