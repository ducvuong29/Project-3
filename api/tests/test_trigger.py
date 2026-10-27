"""The best-effort Cloud Run Jobs trigger over injected token/post seams (no network)."""

from __future__ import annotations

import logging
import sys
from types import SimpleNamespace

import pytest

from rag.ingest import trigger as mod


class Response:
    def __init__(self, status_code: int) -> None:
        self.status_code = status_code


def post_recorder(status: int = 202):
    calls = []

    def post(url, **kwargs):
        calls.append((url, kwargs))
        return Response(status)

    return post, calls


def test_success_posts_to_the_run_api_without_overrides():
    post, calls = post_recorder(202)
    ok = mod.trigger_ingest(
        "my-project", "asia-southeast1", "ingest",
        token_provider=lambda: "tok", http_post=post,
    )
    assert ok is True
    url, kwargs = calls[0]
    assert url == (
        "https://run.googleapis.com/v2/projects/my-project"
        "/locations/asia-southeast1/jobs/ingest:run"
    )
    assert kwargs == {
        "headers": {"Authorization": "Bearer tok"},
        "json": {},
        "timeout": mod.TRIGGER_TIMEOUT_SECONDS,
    }


@pytest.mark.parametrize("status,expected", [(200, True), (204, True), (299, True),
                                             (300, False), (404, False), (503, False)])
def test_only_2xx_counts_as_triggered(status, expected):
    post, _ = post_recorder(status)
    assert mod.trigger_ingest(
        "p", "l", "j", token_provider=lambda: "t", http_post=post
    ) is expected


def test_a_post_error_is_swallowed(caplog):
    def post(*args, **kwargs):
        raise RuntimeError("connection reset")

    with caplog.at_level(logging.WARNING, logger=mod.logger.name):
        assert mod.trigger_ingest(
            "p", "l", "j", token_provider=lambda: "t", http_post=post
        ) is False
    assert "connection reset" in caplog.text


def test_a_token_error_is_swallowed(caplog):
    def provider():
        raise RuntimeError("no credentials")

    with caplog.at_level(logging.WARNING, logger=mod.logger.name):
        assert mod.trigger_ingest("p", "l", "j", token_provider=provider) is False
    assert "no credentials" in caplog.text


def test_a_non_2xx_response_is_logged_with_the_status(caplog):
    post, _ = post_recorder(503)
    with caplog.at_level(logging.WARNING, logger=mod.logger.name):
        assert mod.trigger_ingest(
            "p", "l", "j", token_provider=lambda: "t", http_post=post
        ) is False
    assert "503" in caplog.text


def test_no_token_means_no_run_request(caplog):
    post, calls = post_recorder()
    with caplog.at_level(logging.WARNING, logger=mod.logger.name):
        assert mod.trigger_ingest(
            "p", "l", "j", token_provider=lambda: None, http_post=post
        ) is False
    assert calls == []
    assert "no Google access token" in caplog.text


@pytest.mark.parametrize("project,job_name", [(None, "ingest"), ("", "ingest"),
                                              ("proj", ""), (None, None)])
def test_missing_configuration_is_not_triggered(project, job_name, caplog):
    calls = []

    def provider():
        calls.append("token")

    with caplog.at_level(logging.WARNING, logger=mod.logger.name):
        assert mod.trigger_ingest(
            project, "l", job_name, token_provider=provider, http_post=post_recorder()[0]
        ) is False
    assert calls == []
    assert "GCP_PROJECT" in caplog.text and "INGEST_JOB_NAME" in caplog.text


def test_the_default_post_comes_from_httpx(monkeypatch):
    post, calls = post_recorder(200)
    monkeypatch.setattr(mod.httpx, "post", post)
    assert mod.trigger_ingest("p", "l", "j", token_provider=lambda: "t") is True
    assert len(calls) == 1


def test_the_default_token_provider_is_adc(monkeypatch):
    monkeypatch.setattr(mod, "_adc_token", lambda: "adc-token")
    post, calls = post_recorder(200)
    assert mod.trigger_ingest("p", "l", "j", http_post=post) is True
    assert calls[0][1]["headers"] == {"Authorization": "Bearer adc-token"}


def test_adc_uses_the_cloud_platform_scope_and_refreshes(monkeypatch):
    seen = {}

    class Credentials:
        token = "adc-token"

        def refresh(self, transport):
            seen["transport"] = transport

    def default(scopes):
        seen["scopes"] = scopes
        return Credentials(), "proj"

    monkeypatch.setitem(sys.modules, "google.auth", SimpleNamespace(default=default))
    import google  # noqa: PLC0415 - the parent package already exists in the environment

    monkeypatch.setattr(google, "auth", sys.modules["google.auth"], raising=False)
    assert mod._adc_token() == "adc-token"
    assert seen["scopes"] == [mod.CLOUD_PLATFORM_SCOPE]
    assert isinstance(seen["transport"], mod.HttpxTransport)


def test_the_httpx_transport_returns_the_google_auth_shape(monkeypatch):
    seen = {}

    def request(method, url, *, content, headers, timeout):
        seen.update(method=method, url=url, content=content, headers=headers, timeout=timeout)
        return SimpleNamespace(status_code=200, headers={"x": "y"}, content=b"{}")

    monkeypatch.setattr(mod.httpx, "request", request)
    response = mod.HttpxTransport(timeout=3.0)(
        "https://oauth2.example/token", method="POST", body=b"grant", headers={"a": "b"}
    )
    assert seen == {
        "method": "POST", "url": "https://oauth2.example/token",
        "content": b"grant", "headers": {"a": "b"}, "timeout": 3.0,
    }
    assert (response.status, response.headers, response.data) == (200, {"x": "y"}, b"{}")
