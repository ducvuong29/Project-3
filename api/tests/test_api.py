"""Wiring checks for the FastAPI entrypoint and CORS middleware."""

from __future__ import annotations

from collections.abc import Mapping

from fastapi.testclient import TestClient

from app.main import create_app
from config.settings import load_settings


def _client(environ: Mapping[str, str] | None = None) -> TestClient:
    settings = load_settings({"APP_ENV": "dev", **(environ or {})})
    return TestClient(create_app(settings))


def test_healthz_returns_200() -> None:
    response = _client().get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_foreign_origin_preflight_has_no_acao_header() -> None:
    response = _client().options(
        "/healthz",
        headers={
            "Origin": "https://evil.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert "access-control-allow-origin" not in response.headers


def test_allowed_origin_preflight_has_acao_header() -> None:
    response = _client().options(
        "/healthz",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"


def test_preview_regex_origin_is_allowed() -> None:
    client = _client(
        {"CORS_PREVIEW_REGEX": r"https://rag-web-[a-z0-9-]+\.vercel\.app"}
    )
    response = client.options(
        "/healthz",
        headers={
            "Origin": "https://rag-web-abc123.vercel.app",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert (
        response.headers["access-control-allow-origin"]
        == "https://rag-web-abc123.vercel.app"
    )
