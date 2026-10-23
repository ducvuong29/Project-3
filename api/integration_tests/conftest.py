"""Fixtures for tests that run against the shared dev Supabase project.

Not under ``api/tests`` (the default testpaths): these need network access and secrets.
Users are created through the admin API only (``email_confirm``), so no email is ever sent.
"""

from __future__ import annotations

import os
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
