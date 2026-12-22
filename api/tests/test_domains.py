"""Story 2.6b: the domain registry and the public ``GET /v1/domains`` route."""

from __future__ import annotations

import csv
from datetime import date, datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from adapters.object_store.fake import FakeObjectStore
from adapters.storage_quota.fake import FakeStorageQuota
from app.deps.services import Services, get_services
from app.main import create_app
from config.settings import load_settings
from rag import domains, upload
from rag.contracts import DomainOption

EXPECTED_DOMAINS = [
    ("dan_su", "Dân sự"),
    ("hon_nhan_gia_dinh", "Hôn nhân và gia đình"),
    ("hinh_su", "Hình sự"),
    ("lao_dong", "Lao động"),
    ("an_ninh_mang", "An ninh mạng"),
    ("ma_tuy", "Ma túy"),
    ("vien_chuc", "Viên chức"),
    ("cu_tru", "Cư trú"),
    ("giao_duc", "Giáo dục"),
    ("dien_anh", "Điện ảnh"),
    ("du_lich", "Du lịch"),
    ("trong_tai", "Trọng tài"),
    ("giao_thong", "Giao thông"),
    ("khac", "Khác"),
]


class Result:
    def __init__(self, row: tuple | None) -> None:
        self._row = row

    def fetchone(self) -> tuple | None:
        return self._row


class FakeConn:
    def __init__(self, built_at: datetime | None) -> None:
        self.built_at = built_at
        self.executed: list[str] = []

    def execute(self, sql: str, params: tuple = ()) -> Result:
        self.executed.append(" ".join(sql.split()))
        return Result(None if self.built_at is None else (self.built_at,))


def make_client(conn: FakeConn) -> TestClient:
    deps = upload.UploadDeps(
        conn=conn,
        store=FakeObjectStore(),
        quota=FakeStorageQuota(),
        clock=lambda: datetime(2025, 6, 1, 12, 0, tzinfo=timezone.utc),
    )
    app = create_app(load_settings({"APP_ENV": "test"}))
    app.dependency_overrides[get_services] = lambda: Services(deps=deps)
    return TestClient(app)


def test_registry_has_exactly_the_fourteen_pinned_values_and_labels():
    assert list(domains.DOMAIN_LABELS) == EXPECTED_DOMAINS
    assert len(domains.DOMAIN_LABELS) == 14


def test_registry_keys_match_the_promoted_manifest_domains():
    manifest = Path(__file__).resolve().parents[2] / "corpus" / "manifest.csv"
    with open(manifest, newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    # The frozen manifest predates giao_thong (migration 0016); it is the only registry-only value.
    assert {row["domain"] for row in rows} == {
        value for value, _label in domains.DOMAIN_LABELS
    } - {"giao_thong"}


def test_list_domains_returns_the_registry_in_order():
    options = domains.list_domains()
    assert all(isinstance(option, DomainOption) for option in options)
    assert [(option.value, option.label) for option in options] == EXPECTED_DOMAINS


def test_corpus_as_of_is_the_ict_date_of_the_latest_live_build():
    # 2025-05-31 18:30 UTC is 2025-06-01 01:30 in Ho Chi Minh City.
    conn = FakeConn(datetime(2025, 5, 31, 18, 30, tzinfo=timezone.utc))
    assert domains.corpus_as_of(conn) == date(2025, 6, 1)
    assert "max(built_at)" in conn.executed[0]
    assert "name = 'live'" in conn.executed[0]


def test_corpus_as_of_is_none_before_the_seed():
    assert domains.corpus_as_of(FakeConn(None)) is None


def test_get_domains_is_public_and_returns_the_shape_without_a_token():
    client = make_client(FakeConn(datetime(2025, 5, 31, 18, 30, tzinfo=timezone.utc)))
    response = client.get("/v1/domains")
    assert response.status_code == 200
    assert response.json() == {
        "domains": [{"value": value, "label": label} for value, label in EXPECTED_DOMAINS],
        "corpus_as_of": "2025-06-01",
    }


def test_get_domains_reports_null_before_the_seed():
    response = make_client(FakeConn(None)).get("/v1/domains")
    assert response.status_code == 200
    assert response.json()["corpus_as_of"] is None
