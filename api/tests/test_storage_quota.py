"""The Supabase storage-usage probe and its tolerant parser (offline, fake HTTP)."""

from __future__ import annotations

import httpx
import pytest

from adapters.storage_quota import supabase as mod
from adapters.storage_quota.fake import FakeStorageQuota
from adapters.storage_quota.supabase import SupabaseStorageQuota, storage_bytes
from rag.ports import StorageQuotaUnavailable


class Response:
    def __init__(self, payload=None, status_code: int = 200) -> None:
        self.status_code = status_code
        self._payload = payload

    def json(self):
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


def quota(payload, calls=None, status_code=200) -> SupabaseStorageQuota:
    def get(url, *, headers, timeout):
        if calls is not None:
            calls.append((url, headers, timeout))
        return Response(payload, status_code)

    return SupabaseStorageQuota("abcdefghijklmnop", "token", http_get=get)


@pytest.mark.parametrize(
    "host,expected",
    [
        ("https://abcdefghijklmnop.supabase.co", "abcdefghijklmnop"),
        ("https://abcdefghijklmnop.supabase.co/", "abcdefghijklmnop"),
        ("http://localhost:54321", None),
        ("http://127.0.0.1:54321", None),
    ],
)
def test_project_ref(host, expected):
    assert mod.project_ref(host) == expected


def test_full_when_usage_reaches_the_limit():
    payload = {"storageSize": {"usage": 1_000, "limit": 1_000}}
    assert quota(payload).is_full() is True
    assert quota({"storageSize": {"usage": 999, "limit": 1_000}}).is_full() is False


@pytest.mark.parametrize(
    "payload,expected",
    [
        ({"storageSize": {"value": "100", "limit": "100"}}, (100.0, 100.0)),
        ({"usage": {"storage_size": {"used": 5, "capacity": 5}}}, (5.0, 5.0)),
        ([{"storage": {"size": 5, "limit": 5}}], (5.0, 5.0)),
    ],
)
def test_tolerant_parser_accepts_known_shapes(payload, expected):
    assert storage_bytes(payload) == expected


def test_unknown_shapes_are_not_full():
    for payload in ({}, {"other": 1}, {"storageSize": {}}, {"storageSize": {"usage": 1}}):
        assert quota(payload).is_full() is False
    assert quota({"storageSize": {"usage": "1.2 GB", "limit": 10}}).is_full() is False


def test_probe_calls_the_management_api_with_the_token():
    calls = []
    quota({"storageSize": {"usage": 0, "limit": 1}}, calls).is_full()
    url, headers, timeout = calls[0]
    assert url == "https://api.supabase.com/v1/projects/abcdefghijklmnop/usage"
    assert headers == {"Authorization": "Bearer token"}
    assert timeout == mod.PROBE_TIMEOUT_SECONDS


@pytest.mark.parametrize(
    "response",
    [
        Response({}, status_code=404),
        Response(ValueError("not json")),
    ],
)
def test_bad_responses_raise_unavailable(response):
    adapter = SupabaseStorageQuota("ref", "token", http_get=lambda *a, **k: response)
    with pytest.raises(StorageQuotaUnavailable):
        adapter.is_full()


def test_network_errors_raise_unavailable():
    def get(*args, **kwargs):
        raise httpx.ConnectError("refused")

    with pytest.raises(StorageQuotaUnavailable):
        SupabaseStorageQuota("ref", "token", http_get=get).is_full()


@pytest.mark.parametrize("ref,token", [(None, "token"), ("ref", "")])
def test_missing_configuration_raises_unavailable(ref, token):
    with pytest.raises(StorageQuotaUnavailable):
        SupabaseStorageQuota(ref, token).is_full()


def test_fake_quota_reports_full_or_raises():
    assert FakeStorageQuota(full=True).is_full() is True
    fake = FakeStorageQuota(error=RuntimeError("down"))
    with pytest.raises(StorageQuotaUnavailable):
        fake.is_full()
    assert fake.calls == 1
