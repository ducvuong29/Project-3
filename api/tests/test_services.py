"""Story 2.6b wire-up: ``build_services`` builds the Qdrant index only when configured."""

from __future__ import annotations

import pytest

from app.deps import services as services_module
from app.deps.services import build_services
from config.settings import load_settings


class FakeConn:
    def __init__(self) -> None:
        self.closed = False

    def close(self) -> None:
        self.closed = True


def _settings(**env: str):
    source = {
        "APP_ENV": "test",
        "SUPABASE_URL": "https://abc.supabase.co",
        "SUPABASE_SERVICE_ROLE_KEY": "service-role",
        "DATABASE_URL": "postgresql://db/rag",
        **env,
    }
    return load_settings(source)


@pytest.fixture
def wired(monkeypatch):
    conn = FakeConn()
    calls: dict[str, tuple[str, str | None]] = {}
    monkeypatch.setattr(services_module.psycopg, "connect", lambda dsn: conn)
    monkeypatch.setattr(
        services_module.object_store_adapter, "connect", lambda *args: object()
    )
    monkeypatch.setattr(
        services_module.storage_quota_adapter, "connect", lambda *args: object()
    )

    def connect_qdrant(url, api_key=None):
        calls["qdrant"] = (url, api_key)
        return "qdrant-client"

    monkeypatch.setattr(services_module.qdrant_adapter, "connect", connect_qdrant)
    monkeypatch.setattr(
        services_module.qdrant_adapter, "QdrantIndex", lambda client: ("index", client)
    )
    return conn, calls


def test_build_services_leaves_the_index_unset_without_a_qdrant_url(wired):
    conn, calls = wired
    services = build_services(_settings())
    assert services.index is None
    assert services.admin.index is None
    assert "qdrant" not in calls
    services.deps.conn.close()
    assert conn.closed


def test_build_services_wires_the_qdrant_url_and_key_into_the_index(wired):
    conn, calls = wired
    services = build_services(
        _settings(QDRANT_URL="http://localhost:6333", QDRANT_API_KEY="qdrant-key")
    )
    assert calls["qdrant"] == ("http://localhost:6333", "qdrant-key")
    assert services.index == ("index", "qdrant-client")
    assert services.admin.index == services.index
    assert services.admin.app_env == "test"
    services.deps.conn.close()
    assert conn.closed
