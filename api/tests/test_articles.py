"""Story 3.12a: ``GET /v1/articles/{chunk_id}``, ``locate_clause`` and the signed PDF URL."""

from __future__ import annotations

import json
import logging
import unicodedata
from datetime import date, datetime, timezone
from pathlib import Path
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from adapters.object_store.fake import FakeObjectStore
from adapters.storage_quota.fake import FakeStorageQuota
from app.deps.services import Services, get_services
from app.main import create_app
from config.settings import load_settings
from rag import articles, upload
from rag.contracts import ArticleResponse, ClauseSpan
from rag.ports import ObjectStoreUnavailable

CHUNK_ID = UUID("11111111-1111-4111-8111-111111111111")
DOC_ID = UUID("22222222-2222-4222-8222-222222222222")
TITLE = "Việc trông nom, chăm sóc, nuôi dưỡng, giáo dục con sau khi ly hôn"
# Shaped like stored chunks.text: the chunker joins the source lines with single spaces.
TEXT = (
    f"Điều 81. {TITLE} "
    "1. Sau khi ly hôn, cha mẹ vẫn có quyền, nghĩa vụ trông nom, chăm sóc, nuôi dưỡng, "
    "giáo dục con theo quy định của Luật này, Bộ luật dân sự ban hành năm 2014. Chính phủ "
    "quy định chi tiết. "
    "2. Vợ, chồng thỏa thuận về người trực tiếp nuôi con; nếu con từ đủ 07 tuổi trở lên "
    "thì phải xem xét nguyện vọng của con. "
    "3. Con dưới 36 tháng tuổi được giao cho mẹ trực tiếp nuôi."
)
NOW = datetime(2026, 6, 1, 5, 0, tzinfo=timezone.utc)
FIXTURES = json.loads((Path(__file__).parent / "fixtures" / "clause-span.json").read_text("utf-8"))


class _Result:
    def __init__(self, row: tuple | None) -> None:
        self._row = row

    def fetchone(self) -> tuple | None:
        return self._row


class _Conn:
    def __init__(self, row: tuple | None) -> None:
        self.row = row
        self.executed: list[tuple[str, tuple]] = []

    def execute(self, sql: str, params: tuple = ()) -> _Result:
        self.executed.append((" ".join(sql.split()), params))
        return _Result(self.row)


def make_row(
    *,
    text: str = TEXT,
    article_ids: list[str] | None = None,
    effective_date: date = date(2015, 1, 1),
    expiry_date: date | None = None,
    start_page: int = 24,
    source_kind: str = "pdf",
    source_url: str | None = None,
) -> tuple:
    return (
        CHUNK_ID, DOC_ID, article_ids or ["81"], TITLE, text, start_page,
        "52/2014/QH13", "Luật Hôn nhân và gia đình", effective_date, expiry_date,
        source_kind, source_url,
    )


def client_for(
    row: tuple | None, *, store: FakeObjectStore | None = None, now: datetime = NOW
) -> tuple[TestClient, _Conn, FakeObjectStore]:
    conn, store = _Conn(row), store or FakeObjectStore()
    deps = upload.UploadDeps(conn=conn, store=store, quota=FakeStorageQuota(), clock=lambda: now)
    app = create_app(load_settings({"APP_ENV": "test"}))
    app.dependency_overrides[get_services] = lambda: Services(deps=deps)
    return TestClient(app), conn, store


# ---------------------------------------------------------------- locate_clause

def locate(clause: str | None, text: str = TEXT, ids: tuple[str, ...] = ("81",)):
    return articles.locate_clause(text, clause, ids, TITLE)


def test_locates_a_middle_clause_between_its_start_and_the_next_start():
    assert locate("k2") == ClauseSpan(
        clause_id="k2", start_char=TEXT.index("2. Vợ"), end_char=TEXT.index("3. Con")
    )


def test_the_first_clause_starts_right_after_the_heading_and_skips_wrapped_numbers():
    span = locate("k1")
    assert span is not None
    assert span.start_char == TEXT.index("1. Sau khi")
    assert span.end_char == TEXT.index("2. Vợ")  # "năm 2014. Chính" and "07 tuổi" are not starts


def test_the_last_clause_ends_at_the_end_of_the_text():
    span = locate("k3")
    assert span is not None and span.end_char == len(TEXT)


@pytest.mark.parametrize("clause", [None, "abc", "3", "k0", "k5"])
def test_bad_or_absent_clause_has_no_span(clause):
    assert locate(clause) is None


def test_khoan_word_form_is_normalized():
    assert locate("Khoản 2") == locate("k2")


def test_nfd_khoan_word_form_is_normalized():
    assert locate(unicodedata.normalize("NFD", "khoản 2")) == locate("k2")


def test_a_mid_article_chunk_has_no_span():
    assert locate("k2", text=TEXT[TEXT.index("2. Vợ"):]) is None


def test_a_different_article_prefix_is_not_the_heading():
    assert locate("k2", ids=("8",)) is None


def test_a_merged_chunk_has_no_span():
    assert locate("k1", ids=("81", "82")) is None


def test_a_repeated_start_number_is_ambiguous():
    assert locate("k2", text=TEXT + " Sửa đổi như sau: 2. Nội dung trích dẫn.") is None


def test_two_following_starts_are_ambiguous():
    assert locate("k2", text=TEXT + " Khác: 3. Lặp lại.") is None


def test_without_a_matching_title_the_first_clause_is_not_guessed():
    assert articles.locate_clause(TEXT, "k1", ["81"], None) is None


# ---------------------------------------------------------------- clause-span fixture

@pytest.mark.parametrize("case", FIXTURES, ids=lambda c: c["name"])
def test_clause_span_fixture_validity(case):
    fields = {k: case[k] for k in ("clause_id", "start_char", "end_char")}
    if case["name"] == "out_of_range":
        # The model alone cannot know the text length; the route checks it.
        assert ClauseSpan(**fields).end_char > len(case["text"])
    elif case["valid"]:
        assert ClauseSpan(**fields).end_char <= len(case["text"])
    else:
        with pytest.raises(ValidationError):
            ClauseSpan(**fields)


def test_route_drops_an_out_of_range_span_and_logs_it(monkeypatch, caplog):
    bad = next(c for c in FIXTURES if c["name"] == "out_of_range")
    monkeypatch.setattr(
        articles, "locate_clause",
        lambda *a, **k: ClauseSpan(
            clause_id=bad["clause_id"], start_char=bad["start_char"], end_char=bad["end_char"]
        ),
    )
    client, _, _ = client_for(make_row(text=bad["text"]))
    with caplog.at_level(logging.WARNING):
        body = client.get(f"/v1/articles/{CHUNK_ID}?clause=k3").json()
    assert body["clause_span"] is None
    assert "article.clause_span_invalid" in caplog.text


# ---------------------------------------------------------------- the route

def test_happy_path_returns_the_contract_without_a_token():
    client, conn, store = client_for(make_row())
    response = client.get(f"/v1/articles/{CHUNK_ID}", params={"clause": "k2"})
    assert response.status_code == 200
    body = response.json()
    assert set(body) == set(ArticleResponse.model_fields)
    assert body["clause_span"] == {
        "clause_id": "k2",
        "start_char": TEXT.index("2. Vợ"),
        "end_char": TEXT.index("3. Con"),
    }
    assert body["effective_status"] == "in_force"
    assert body["doc_number"] == body["law_id"] == "52/2014/QH13"
    assert body["article_ids"] == ["81"]
    assert body["text"] == unicodedata.normalize("NFC", TEXT)
    assert body["pdf_url"].endswith("#page=24")
    assert store.signed_downloads == [(f"documents/{DOC_ID}.pdf", 300)]
    assert body["source_kind"] == "pdf" and body["source_url"] is None
    assert "d.deleted_at IS NULL" in conn.executed[0][0]
    assert "d.source_kind" in conn.executed[0][0] and "d.source_url" in conn.executed[0][0]


def test_html_document_returns_the_official_page_and_signs_no_pdf():
    url = "https://vbpl.vn/van-ban/52-2014-qh13"
    client, _, store = client_for(make_row(source_kind="html", source_url=url))
    response = client.get(f"/v1/articles/{CHUNK_ID}")
    assert response.status_code == 200
    body = response.json()
    assert body["source_kind"] == "html" and body["source_url"] == url
    assert body["pdf_url"] is None
    assert store.signed_downloads == []


def test_no_clause_param_gives_a_null_span():
    client, _, _ = client_for(make_row())
    assert client.get(f"/v1/articles/{CHUNK_ID}").json()["clause_span"] is None


def test_bad_clause_value_is_not_an_error():
    client, _, _ = client_for(make_row())
    response = client.get(f"/v1/articles/{CHUNK_ID}?clause=abc")
    assert response.status_code == 200 and response.json()["clause_span"] is None


def test_merged_chunk_returns_both_ids_and_no_span():
    client, _, _ = client_for(make_row(article_ids=["81", "82"]))
    body = client.get(f"/v1/articles/{CHUNK_ID}?clause=k1").json()
    assert body["article_ids"] == ["81", "82"] and body["clause_span"] is None


def test_expired_document_is_served_as_replaced_repealed_with_a_pdf():
    client, _, _ = client_for(make_row(expiry_date=date(2025, 12, 31)))
    body = client.get(f"/v1/articles/{CHUNK_ID}").json()
    assert body["effective_status"] == "replaced_repealed" and body["pdf_url"]


def test_not_yet_in_force():
    client, _, _ = client_for(make_row(effective_date=date(2030, 1, 1)))
    assert client.get(f"/v1/articles/{CHUNK_ID}").json()["effective_status"] == "not_yet_in_force"


def test_status_uses_the_ict_day_not_the_utc_day():
    # 17:00Z on 06-30 is already 07-01 in Ho Chi Minh City.
    client, _, _ = client_for(
        make_row(expiry_date=date(2026, 6, 30)), now=datetime(2026, 6, 30, 17, 0, tzinfo=timezone.utc)
    )
    assert client.get(f"/v1/articles/{CHUNK_ID}").json()["effective_status"] == "replaced_repealed"


def test_missing_tombstoned_or_processing_chunk_is_a_404_with_the_ux_copy():
    # The SQL filters deleted/processing documents, so each of those states is "no row".
    client, _, _ = client_for(None)
    response = client.get(f"/v1/articles/{CHUNK_ID}")
    assert response.status_code == 404
    assert response.json() == {
        "code": "article_not_found", "message_vi": "Tài liệu đã bị xóa.", "retryable": False
    }


def test_the_article_query_excludes_deleted_and_processing_documents():
    assert "d.deleted_at IS NULL" in articles._SQL
    assert "d.status <> 'processing'" in articles._SQL


def test_malformed_id_is_a_422():
    client, _, _ = client_for(make_row())
    assert client.get("/v1/articles/xyz").status_code == 422


def test_store_failure_is_a_retryable_503_with_no_article_body(caplog):
    class Down(FakeObjectStore):
        def signed_download_url(self, path, *, expires_seconds):
            raise ObjectStoreUnavailable("down https://x/?token=SECRET")

    client, _, _ = client_for(make_row(), store=Down())
    with caplog.at_level(logging.WARNING):
        response = client.get(f"/v1/articles/{CHUNK_ID}")
    assert f"article.pdf_sign_failed chunk_id={CHUNK_ID} error=ObjectStoreUnavailable" in caplog.text
    assert "SECRET" not in caplog.text
    assert response.status_code == 503
    assert response.json()["code"] == "internal" and response.json()["retryable"] is True
    assert "text" not in response.json()


def test_article_response_forbids_extra_fields_and_closes_the_status_enum():
    schema = ArticleResponse.model_json_schema()
    assert schema["additionalProperties"] is False
    assert set(schema["$defs"]["EffectiveStatus"]["enum"]) == {
        "not_yet_in_force", "in_force", "replaced_repealed"
    }
