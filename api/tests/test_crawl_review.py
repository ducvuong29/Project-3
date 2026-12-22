"""Crawler review queue (B4): list/facets/detail/approve/reject service + routes, offline.

SQL is exercised against a scripted connection that records every statement; the real
statements run in ``test_crawl_review_db.py`` (needs DATABASE_URL) and the manual smoke.
"""

from __future__ import annotations

import hashlib
import uuid
from datetime import date, datetime, timezone
from typing import Any

from types import SimpleNamespace

import psycopg
import pytest
from fastapi.testclient import TestClient

from adapters.object_store.fake import FakeObjectStore
from adapters.storage_quota.fake import FakeStorageQuota
from app.deps.auth import JwtVerifier
from app.deps.services import Services, get_services
from app.main import create_app
from config.settings import load_settings
from rag import crawl_review, upload
from rag.contracts import CandidateItemError
from test_auth_guards import (
    FORBIDDEN,
    ISSUER,
    SUPABASE_URL,
    UNAUTHORIZED,
    StubKeys,
    with_role,
)

NOW = datetime(2026, 12, 23, 9, 0, tzinfo=timezone.utc)
CID = uuid.UUID("aaaaaaaa-0000-0000-0000-000000000001")
CID2 = uuid.UUID("aaaaaaaa-0000-0000-0000-000000000002")
JOB_ID = uuid.UUID("22222222-2222-2222-2222-222222222222")
HTML = "<html><body><h1>Luật X</h1><p>Điều 1. Phạm vi</p><script>evil()</script></body></html>".encode()
SHA = hashlib.sha256(HTML).hexdigest()
SRC = f"crawl/95942/{SHA}.html"


class Result:
    def __init__(self, rows: list[tuple] | None = None, rowcount: int | None = None) -> None:
        self._rows = list(rows or [])
        self.rowcount = len(self._rows) if rowcount is None else rowcount

    def fetchone(self) -> tuple | None:
        return self._rows[0] if self._rows else None

    def fetchall(self) -> list[tuple]:
        return list(self._rows)


# Column order of crawl_review._SUMMARY_COLUMNS.
def summary_row(candidate_id=CID, **over: Any) -> tuple:
    base = dict(
        candidate_id=candidate_id, portal_id="95942", law_id="91/2015/QH13",
        title="Bộ luật Dân sự", doc_type_name="Bộ luật", agency_name="Quốc hội",
        issue_date=date(2015, 11, 24), effective_date=date(2017, 1, 1), expiry_date=None,
        eff_status="Còn hiệu lực", suggested_domain="dan_su", n_articles=689,
        status="pending", already_in_corpus=False, doc_id=None, failure_code=None,
        portal_updated_at=NOW, reviewed_by=None, reviewed_at=None, created_at=NOW, reject_reason=None,
    )
    base.update(over)
    return tuple(base.values())


# Column order of crawl_review._APPROVE_COLUMNS.
def approve_row(candidate_id=CID, **over: Any) -> tuple:
    base = dict(
        candidate_id=candidate_id, portal_id="95942", law_id="91/2015/QH13",
        title="Bộ luật Dân sự", doc_type_name="Bộ luật", issue_date=date(2015, 11, 24),
        effective_date=date(2017, 1, 1), expiry_date=None, suggested_domain="dan_su",
        content_storage_path=SRC, content_sha256=SHA, n_articles=689, status="pending",
    )
    base.update(over)
    return tuple(base.values())


class UniqueViolationNamed(psycopg.errors.UniqueViolation):
    """A unique violation whose ``diag.constraint_name`` is known (psycopg fills it from the server)."""

    def __init__(self, constraint: str | None) -> None:
        super().__init__("duplicate key value")
        self._constraint = constraint

    @property
    def diag(self):  # type: ignore[override]
        return SimpleNamespace(constraint_name=self._constraint)


class CandConn:
    """Scripted psycopg connection: canned rows by statement prefix, records everything."""

    def __init__(self, rows: dict[str, list[tuple]] | None = None, *, unique_violation=False):
        self.rows = rows or {}
        self.unique_violation = unique_violation  # True, or the violated constraint's name
        self.executed: list[tuple[str, tuple]] = []
        self.commits = 0
        self.rollbacks = 0
        self.candidates: dict[uuid.UUID, tuple] = {}
        self.existing: tuple | None = None  # (doc_id, title, status) owning the law_id

    def execute(self, sql: str, params: tuple = ()) -> Result:
        statement = " ".join(sql.split())
        self.executed.append((statement, params))
        if statement.startswith("SELECT candidate_id, portal_id, law_id, title, doc_type_name, issue_date"):
            row = self.candidates.get(params[0])
            return Result([row] if row else [])
        if statement.startswith("SELECT doc_id, title_vi, status FROM public.documents WHERE law_id"):
            return Result([self.existing] if self.existing else [])
        if statement.startswith("INSERT INTO public.documents") and self.unique_violation:
            name = None if self.unique_violation is True else self.unique_violation
            raise UniqueViolationNamed(name)
        if statement.startswith("INSERT INTO public.ingest_jobs"):
            return Result([(JOB_ID,)])
        if statement.startswith("UPDATE public.crawl_candidates SET status = 'approved'"):
            return Result([(params[-1],)])
        for prefix, rows in self.rows.items():
            if statement.startswith(prefix):
                return Result(rows)
        return Result()

    def commit(self) -> None:
        self.commits += 1

    def rollback(self) -> None:
        self.rollbacks += 1

    def sql(self, prefix: str) -> list[tuple[str, tuple]]:
        return [(s, p) for s, p in self.executed if s.startswith(prefix)]


def make_deps(conn, store=None, trigger=None) -> upload.UploadDeps:
    return upload.UploadDeps(
        conn=conn,
        store=store if store is not None else FakeObjectStore(contents={SRC: HTML}),
        quota=FakeStorageQuota(),
        clock=lambda: NOW,
        trigger=trigger,
    )


def approve_conn(**over: Any) -> CandConn:
    conn = CandConn()
    conn.candidates[CID] = approve_row(**over)
    return conn


# ------------------------------------------------------------------ list / facets


def test_list_default_is_pending_newest_issue_date_first_and_parameterised():
    conn = CandConn({"SELECT count(*)": [(1,)], "SELECT candidate_id, portal_id": [summary_row()]})
    result = crawl_review.list_candidates(conn, crawl_review.ListQuery())
    assert result.total == 1 and result.limit == 25 and result.offset == 0
    assert result.items[0].law_id == "91/2015/QH13"
    sql, params = conn.sql("SELECT candidate_id")[0]
    assert "status = %s" in sql
    assert "ORDER BY issue_date DESC NULLS LAST, candidate_id" in sql
    assert "LIMIT %s OFFSET %s" in sql
    assert params == ("pending", 25, 0)
    assert "content_storage_path" not in sql  # list items carry no full-text pointer


def test_list_all_status_drops_the_status_predicate():
    conn = CandConn({"SELECT count(*)": [(0,)]})
    crawl_review.list_candidates(conn, crawl_review.ListQuery(status="all"))
    sql, params = conn.sql("SELECT candidate_id")[0]
    assert "status = %s" not in sql and " WHERE status" not in sql
    assert params == (25, 0)


def test_list_applies_every_filter_with_bound_values_only():
    conn = CandConn({"SELECT count(*)": [(0,)]})
    query = crawl_review.ListQuery(
        q="dân sự", status="rejected", domain="dan_su", doc_type="Luật", agency="Quốc hội",
        issued_from=date(2015, 1, 1), issued_to=date(2016, 1, 1), already_in_corpus=True,
        sort="title_asc", limit=10, offset=20,
    )
    crawl_review.list_candidates(conn, query)
    sql, params = conn.sql("SELECT candidate_id")[0]
    for fragment in (
        "(law_id ILIKE %s ESCAPE '\\' OR title ILIKE %s ESCAPE '\\')", "status = %s",
        "suggested_domain = %s", "doc_type_name = %s", "agency_name = %s",
        "issue_date >= %s", "issue_date <= %s",
        "d.law_id = crawl_candidates.law_id AND d.status = 'ready' AND d.deleted_at IS NULL) = %s",
        "ORDER BY title ASC",
    ):
        assert fragment in sql, fragment
    assert params == (
        "%dân sự%", "%dân sự%", "rejected", "dan_su", "Luật", "Quốc hội",
        date(2015, 1, 1), date(2016, 1, 1), True, 10, 20,
    )
    # the count query shares the same WHERE and params without paging
    count_sql, count_params = conn.sql("SELECT count(*)")[0]
    assert "LIMIT" not in count_sql and count_params == params[:-2]


def test_list_escapes_like_wildcards_in_the_search_term():
    conn = CandConn({"SELECT count(*)": [(0,)]})
    crawl_review.list_candidates(conn, crawl_review.ListQuery(q="50%_\\x"))
    _, params = conn.sql("SELECT candidate_id")[0]
    assert params[0] == "%50\\%\\_\\\\x%"


def test_list_never_interpolates_user_text_into_sql():
    conn = CandConn({"SELECT count(*)": [(0,)]})
    evil = "x'; DROP TABLE public.documents; --"
    crawl_review.list_candidates(conn, crawl_review.ListQuery(q=evil, domain=evil, agency=evil))
    for sql, _ in conn.executed:
        assert "DROP" not in sql


def test_facets_groups_each_column_with_counts():
    conn = CandConn({"SELECT status AS value": [("pending", 3), ("rejected", 1)]})
    facets = crawl_review.get_facets(conn)
    assert [(f.value, f.count) for f in facets.status] == [("pending", 3), ("rejected", 1)]
    assert len(conn.executed) == 4
    assert all("GROUP BY 1" in s for s, _ in conn.executed)


# ------------------------------------------------------------------------ detail


def detail_conn(relations: dict | None = None) -> CandConn:
    row = summary_row() + ([{"id": "x", "name": "Phân loại"}], "parsed", SHA, relations or {}, SRC)
    return CandConn({"SELECT candidate_id, portal_id": [row]})


def test_detail_returns_plain_text_preview_never_html_and_summarises_relations():
    relations = {"data": {
        "documentNamesByType": {"12": [{"id": "a", "name": "BLDS 2005", "issueDate": "2005-06-14"}]},
        "documentNamesBySource": {"3": [{"id": f"d{i}", "name": f"Văn bản {i}"} for i in range(30)]},
    }}
    detail = crawl_review.get_candidate(detail_conn(relations), make_deps(None).store, CID)
    assert detail.source_url == "https://phapluat.gov.vn/legal-documents/95942"
    assert detail.preview_lines == ["Luật X", "Điều 1. Phạm vi"]
    assert detail.preview_total_lines == 2 and detail.preview_available
    assert "<" not in "".join(detail.preview_lines)
    assert detail.relations.outgoing[0].code == "12" and detail.relations.outgoing[0].count == 1
    assert detail.relations.outgoing[0].items[0].issue_date == "2005-06-14"
    incoming = detail.relations.incoming[0]
    assert incoming.count == 30 and len(incoming.items) == crawl_review.RELATION_ITEM_LIMIT
    assert detail.content_sha256 == SHA and detail.expected_source == "parsed"
    assert not hasattr(detail, "content_storage_path")


def test_detail_survives_a_missing_object_and_caps_the_preview():
    store = FakeObjectStore()
    detail = crawl_review.get_candidate(detail_conn(), store, CID)
    assert detail.preview_available is False and detail.preview_lines == []
    big = ("<p>dòng</p>" * 1000).encode()
    store = FakeObjectStore(contents={SRC: big})
    detail = crawl_review.get_candidate(detail_conn(), store, CID)
    assert len(detail.preview_lines) == crawl_review.PREVIEW_LINE_LIMIT
    assert detail.preview_total_lines == 1000


def test_detail_unknown_candidate_raises():
    with pytest.raises(crawl_review.CandidateNotFound):
        crawl_review.get_candidate(CandConn(), FakeObjectStore(), CID)


# ----------------------------------------------------------------------- approve


def test_approve_happy_path_creates_document_job_event_copies_object_and_triggers():
    conn = approve_conn()
    store = FakeObjectStore(contents={SRC: HTML})
    triggered: list[int] = []
    deps = make_deps(conn, store, trigger=lambda: triggered.append(1))
    [result] = crawl_review.approve_candidates(deps, [CID], None, actor="admin@example.com")

    assert result.ok and result.job_id == JOB_ID and result.doc_id is not None
    assert store.copies == [(SRC, f"documents/{result.doc_id}.html")]
    assert store.contents[f"documents/{result.doc_id}.html"] == HTML

    [(insert, p)] = conn.sql("INSERT INTO public.documents")
    assert "'processing'" in insert and "html" in p  # source_kind is a bound SOURCE_KIND_HTML
    assert result.doc_id in p
    assert "https://phapluat.gov.vn/legal-documents/95942" in p
    assert "content.html" in p and len(HTML) in p and SHA in p
    assert "dan_su" in p and "luat" in p and "admin@example.com" in p
    assert date(2015, 11, 24) in p and date(2017, 1, 1) in p

    [(_, jp)] = conn.sql("INSERT INTO public.ingest_jobs")
    assert jp[1].obj == {"source": "crawler", "candidate_id": str(CID), "expected_articles": 689}
    assert jp[2] is None  # no replaces_doc_id

    [(update, up)] = conn.sql("UPDATE public.crawl_candidates SET status = 'approved'")
    assert "status IN ('pending', 'failed')" in update and result.doc_id in up and "admin@example.com" in up
    assert conn.sql("INSERT INTO public.doc_events")
    assert conn.commits == 1 and conn.rollbacks == 0
    assert triggered == [1]


def test_approve_domain_override_wins_and_is_validated_per_batch():
    conn = approve_conn()
    [result] = crawl_review.approve_candidates(make_deps(conn), [CID], "giao_thong", actor="a")
    assert result.ok
    assert "giao_thong" in conn.sql("INSERT INTO public.documents")[0][1]

    conn = approve_conn()
    [bad] = crawl_review.approve_candidates(make_deps(conn), [CID], "khong_co", actor="a")
    assert (bad.ok, bad.error_code) == (False, CandidateItemError.invalid_domain)
    assert not conn.sql("INSERT")


def test_approve_unknown_suggested_domain_is_an_item_error():
    conn = approve_conn(suggested_domain="weird")
    [bad] = crawl_review.approve_candidates(make_deps(conn), [CID], None, actor="a")
    assert bad.error_code == CandidateItemError.invalid_domain


@pytest.mark.parametrize("status", ["approved", "rejected", "ingested"])
def test_approve_only_pending_or_failed(status):
    conn = approve_conn(status=status)
    store = FakeObjectStore(contents={SRC: HTML})
    [bad] = crawl_review.approve_candidates(make_deps(conn, store), [CID], None, actor="a")
    assert (bad.ok, bad.error_code) == (False, CandidateItemError.not_pending)
    assert store.copies == [] and not conn.sql("INSERT")


def test_approve_unknown_candidate_is_not_found():
    [bad] = crawl_review.approve_candidates(make_deps(CandConn()), [CID], None, actor="a")
    assert bad.error_code == CandidateItemError.not_found


@pytest.mark.parametrize(
    "over",
    [
        {"issue_date": None},
        {"effective_date": None},
        {"effective_date": date(2020, 1, 1), "expiry_date": date(2019, 1, 1)},
    ],
)
def test_approve_bad_dates_are_item_errors_not_500s(over):
    conn = approve_conn(**over)
    [bad] = crawl_review.approve_candidates(make_deps(conn), [CID], None, actor="a")
    assert bad.error_code == CandidateItemError.invalid_dates
    assert not conn.sql("INSERT") and conn.rollbacks == 1


def test_approve_missing_content_or_hash_mismatch_or_unreachable_storage():
    conn = approve_conn(content_storage_path=None)
    [bad] = crawl_review.approve_candidates(make_deps(conn), [CID], None, actor="a")
    assert bad.error_code == CandidateItemError.missing_content

    conn = approve_conn()
    store = FakeObjectStore(contents={SRC: b"tampered"})
    [bad] = crawl_review.approve_candidates(make_deps(conn, store), [CID], None, actor="a")
    assert bad.error_code == CandidateItemError.content_hash_mismatch and store.copies == []

    conn = approve_conn()
    [bad] = crawl_review.approve_candidates(make_deps(conn, FakeObjectStore()), [CID], None, actor="a")
    assert bad.error_code == CandidateItemError.storage_unavailable


def test_approve_replaces_the_ready_document_only_when_replace_is_set():
    old = uuid.UUID("99999999-0000-0000-0000-000000000009")
    conn = approve_conn()
    conn.existing = (old, "Cũ", "ready")
    [result] = crawl_review.approve_candidates(make_deps(conn), [CID], None, actor="a", replace=True)
    assert result.ok
    [(_, jp)] = conn.sql("INSERT INTO public.ingest_jobs")
    assert jp[2] == old


def test_approve_over_a_ready_document_without_replace_requires_it():
    conn = approve_conn()
    conn.existing = (uuid.uuid4(), "Cũ", "ready")
    store = FakeObjectStore(contents={SRC: HTML})
    [bad] = crawl_review.approve_candidates(make_deps(conn, store), [CID], None, actor="a")
    assert (bad.ok, bad.error_code) == (False, CandidateItemError.requires_replace)
    assert store.copies == [] and not conn.sql("INSERT")


def test_approve_replace_is_harmless_when_nothing_is_ready():
    conn = approve_conn()
    [result] = crawl_review.approve_candidates(make_deps(conn), [CID], None, actor="a", replace=True)
    assert result.ok and conn.sql("INSERT INTO public.ingest_jobs")[0][1][2] is None


def test_approve_serialises_on_the_law_id_with_an_advisory_lock_before_checking():
    conn = approve_conn()
    crawl_review.approve_candidates(make_deps(conn), [CID], None, actor="a")
    order = [s for s, _ in conn.executed]
    lock = next(i for i, s in enumerate(order) if "pg_advisory_xact_lock(hashtext(%s))" in s)
    check = next(i for i, s in enumerate(order) if s.startswith("SELECT doc_id, title_vi, status"))
    assert lock < check
    assert conn.sql("SELECT pg_advisory_xact_lock")[0][1] == ("91/2015/QH13",)


def test_approve_accepts_a_failed_candidate_and_clears_its_failure_code():
    conn = approve_conn(status="failed")
    [result] = crawl_review.approve_candidates(make_deps(conn), [CID], None, actor="a")
    assert result.ok
    [(update, _)] = conn.sql("UPDATE public.crawl_candidates SET status = 'approved'")
    assert "failure_code = NULL" in update and "status IN ('pending', 'failed')" in update


def test_approve_equal_effective_and_expiry_dates_are_valid():
    conn = approve_conn(effective_date=date(2020, 1, 1), expiry_date=date(2020, 1, 1))
    [result] = crawl_review.approve_candidates(make_deps(conn), [CID], None, actor="a")
    assert result.ok


def test_approve_rejects_an_oversized_object_before_copying(monkeypatch):
    monkeypatch.setattr(crawl_review, "MAX_FILE_BYTES", len(HTML) - 1)
    conn = approve_conn()
    store = FakeObjectStore(contents={SRC: HTML})
    [bad] = crawl_review.approve_candidates(make_deps(conn, store), [CID], None, actor="a")
    assert bad.error_code == CandidateItemError.file_too_large and store.copies == []


def test_approve_refuses_when_the_law_exists_but_is_not_ready():
    conn = approve_conn()
    conn.existing = (uuid.uuid4(), "Đang xử lý", "processing")
    store = FakeObjectStore(contents={SRC: HTML})
    [bad] = crawl_review.approve_candidates(make_deps(conn, store), [CID], None, actor="a")
    assert bad.error_code == CandidateItemError.document_exists
    assert store.copies == [] and not conn.sql("INSERT")


@pytest.mark.parametrize(
    "constraint,code",
    [
        ("documents_live_content_hash_key", CandidateItemError.duplicate_content),
        ("documents_ready_law_id_key", CandidateItemError.document_exists),
        ("some_other_key", CandidateItemError.internal),
        (None, CandidateItemError.internal),
    ],
)
def test_approve_unique_violation_is_mapped_by_constraint_name(constraint, code):
    conn = approve_conn()
    conn.unique_violation = constraint or True
    store = FakeObjectStore(contents={SRC: HTML})
    [bad] = crawl_review.approve_candidates(make_deps(conn, store), [CID], None, actor="a")
    assert bad.error_code == code
    assert conn.rollbacks >= 1 and conn.commits == 0
    assert store.removed == [store.copies[0][1]]  # the copied object does not outlive the failed insert


def test_approve_db_failure_after_the_copy_removes_the_copied_object_and_rolls_back():
    class Boom(CandConn):
        def execute(self, sql, params=()):
            if " ".join(sql.split()).startswith("INSERT INTO public.ingest_jobs"):
                raise psycopg.OperationalError("connection lost")
            return super().execute(sql, params)

    conn = Boom()
    conn.candidates[CID] = approve_row()
    store = FakeObjectStore(contents={SRC: HTML})
    rollbacks_before = conn.rollbacks
    [bad] = crawl_review.approve_candidates(make_deps(conn, store), [CID], None, actor="a")
    assert bad.error_code == CandidateItemError.internal
    assert len(store.copies) == 1 and store.removed == [store.copies[0][1]]
    assert conn.rollbacks > rollbacks_before and conn.commits == 0


def test_a_generic_failure_rolls_back_before_the_next_candidate():
    class Boom(CandConn):
        def execute(self, sql, params=()):
            if " ".join(sql.split()).startswith("SELECT pg_advisory_xact_lock") and params == ("boom",):
                raise psycopg.OperationalError("aborted transaction")
            return super().execute(sql, params)

    conn = Boom()
    conn.candidates[CID] = approve_row(law_id="boom")
    conn.candidates[CID2] = approve_row(CID2, law_id="fine")
    results = crawl_review.approve_candidates(make_deps(conn), [CID, CID2], None, actor="a")
    assert [r.ok for r in results] == [False, True]
    assert results[0].error_code == CandidateItemError.internal and conn.rollbacks >= 1


def test_approve_one_failure_does_not_stop_the_rest_and_triggers_once():
    conn = approve_conn()
    conn.candidates[CID2] = approve_row(CID2, status="rejected")
    triggered: list[int] = []
    deps = make_deps(conn, trigger=lambda: triggered.append(1))
    results = crawl_review.approve_candidates(deps, [CID2, CID], None, actor="a")
    assert [r.candidate_id for r in results] == [CID2, CID]
    assert [r.ok for r in results] == [False, True]
    assert triggered == [1]


def test_approve_trigger_failure_is_swallowed():
    def boom():
        raise RuntimeError("down")

    [result] = crawl_review.approve_candidates(
        make_deps(approve_conn(), trigger=boom), [CID], None, actor="a"
    )
    assert result.ok


def test_approve_duplicate_ids_in_one_request_are_processed_once():
    conn = approve_conn()
    results = crawl_review.approve_candidates(make_deps(conn), [CID, CID], None, actor="a")
    assert len(results) == 1


@pytest.mark.parametrize(
    "name,code",
    [
        ("Luật", "luat"), ("Bộ luật", "luat"), ("Nghị định", "nghi_dinh"),
        ("Thông tư", "thong_tu"), ("Thông tư liên tịch", "thong_tu"),
        ("Hiến pháp", "other"), ("Quyết định", "other"), (None, "other"),
    ],
)
def test_doc_type_mapping(name, code):
    assert crawl_review.map_doc_type(name) == code


# ------------------------------------------------------------------------ reject


def test_reject_marks_pending_rows_and_reports_the_rest():
    conn = CandConn({
        "UPDATE public.crawl_candidates SET status = 'rejected'": [(CID,)],
        "SELECT candidate_id FROM public.crawl_candidates": [(CID2,)],
    })
    ghost = uuid.UUID("aaaaaaaa-0000-0000-0000-0000000000ff")
    results = crawl_review.reject_candidates(
        conn, [CID, CID2, ghost], reason="trùng", actor="admin@example.com", now=NOW
    )
    assert [(r.ok, r.error_code) for r in results] == [
        (True, None),
        (False, CandidateItemError.not_pending),
        (False, CandidateItemError.not_found),
    ]
    sql, params = conn.sql("UPDATE public.crawl_candidates")[0]
    assert "status = 'pending'" in sql and "= ANY(%s)" in sql
    assert "admin@example.com" in params and conn.commits == 1
    assert "reject_reason = %s" in sql and "trùng" in params


def test_reject_reason_is_trimmed_and_blank_becomes_null():
    for given, stored in (("  trùng  ", "trùng"), ("   ", None), (None, None)):
        conn = CandConn({"UPDATE public.crawl_candidates SET status = 'rejected'": [(CID,)]})
        crawl_review.reject_candidates(conn, [CID], reason=given, actor="a", now=NOW)
        assert stored in conn.sql("UPDATE public.crawl_candidates")[0][1]


# ------------------------------------------------------------------------ routes

BASE = "/v1/admin/crawl-candidates"


def make_client(conn=None, store=None, trigger=None) -> tuple[TestClient, CandConn, FakeObjectStore]:
    conn = conn if conn is not None else CandConn()
    store = store if store is not None else FakeObjectStore(contents={SRC: HTML})
    deps = make_deps(conn, store, trigger)
    settings = load_settings({"APP_ENV": "test", "SUPABASE_URL": SUPABASE_URL})
    app = create_app(settings)
    app.state.verifier = JwtVerifier(ISSUER, "authenticated", StubKeys())
    app.dependency_overrides[get_services] = lambda: Services(deps=deps, app_env="test")
    return TestClient(app), conn, store


def auth(role: str = "admin") -> dict[str, str]:
    return {"Authorization": f"Bearer {with_role(role)}"}


ROUTES = [
    ("get", BASE, None),
    ("get", f"{BASE}/facets", None),
    ("get", f"{BASE}/{CID}", None),
    ("post", f"{BASE}/approve", {"candidate_ids": [str(CID)]}),
    ("post", f"{BASE}/reject", {"candidate_ids": [str(CID)]}),
]


def send(client, method, path, body, headers):
    if method == "get":
        return client.get(path, headers=headers)
    return client.post(path, json=body, headers=headers)


@pytest.mark.parametrize("method,path,body", ROUTES)
def test_routes_require_a_token(method, path, body):
    client, _, _ = make_client()
    response = send(client, method, path, body, {})
    assert response.status_code == 401 and response.json() == UNAUTHORIZED


@pytest.mark.parametrize("method,path,body", ROUTES)
def test_routes_refuse_plain_users(method, path, body):
    client, _, _ = make_client()
    response = send(client, method, path, body, auth("user"))
    assert response.status_code == 403 and response.json() == FORBIDDEN


def test_list_route_returns_items_and_total_and_passes_filters():
    conn = CandConn({"SELECT count(*)": [(41,)], "SELECT candidate_id, portal_id": [summary_row()]})
    client, conn, _ = make_client(conn)
    response = client.get(
        BASE,
        params={"q": "dân sự", "domain": "dan_su", "issued_from": "2015-01-01",
                "already_in_corpus": "false", "limit": 5, "offset": 10},
        headers=auth("editor"),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 41 and body["limit"] == 5 and body["offset"] == 10
    item = body["items"][0]
    assert item["candidate_id"] == str(CID) and item["issue_date"] == "2015-11-24"
    assert "content_storage_path" not in item
    _, params = conn.sql("SELECT candidate_id")[0]
    assert params == ("%dân sự%", "%dân sự%", "pending", "dan_su", date(2015, 1, 1), False, 5, 10)


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0}, {"limit": 101}, {"offset": -1}, {"status": "weird"}, {"sort": "random"},
        {"issued_from": "yesterday"}, {"already_in_corpus": "maybe"},
    ],
)
def test_list_route_validates_query_params(params):
    client, _, _ = make_client()
    assert client.get(BASE, params=params, headers=auth()).status_code == 422


def test_facets_route_is_not_shadowed_by_the_detail_route():
    conn = CandConn({"SELECT status AS value": [("pending", 2)]})
    client, _, _ = make_client(conn)
    response = client.get(f"{BASE}/facets", headers=auth())
    assert response.status_code == 200
    assert set(response.json()) == {"status", "suggested_domain", "doc_type_name", "agency_name"}


def test_detail_route_200_and_404_envelope():
    client, _, _ = make_client(detail_conn())
    response = client.get(f"{BASE}/{CID}", headers=auth())
    assert response.status_code == 200
    body = response.json()
    assert body["preview_lines"] == ["Luật X", "Điều 1. Phạm vi"]
    assert "content_storage_path" not in body and "<h1>" not in response.text

    client, _, _ = make_client(CandConn())
    missing = client.get(f"{BASE}/{CID}", headers=auth())
    assert missing.status_code == 404
    assert missing.json()["code"] == "candidate_not_found" and "message_vi" in missing.json()


def test_detail_route_rejects_a_non_uuid_id():
    client, _, _ = make_client()
    assert client.get(f"{BASE}/not-a-uuid", headers=auth()).status_code == 422


def test_approve_route_happy_path_and_per_item_errors_still_200():
    client, conn, store = make_client(approve_conn(), trigger=lambda: None)
    conn.candidates[CID2] = approve_row(CID2, status="approved")
    response = client.post(
        f"{BASE}/approve",
        json={"candidate_ids": [str(CID), str(CID2)], "domain": "dan_su"},
        headers=auth(),
    )
    assert response.status_code == 200
    first, second = response.json()["results"]
    assert first["ok"] is True and first["job_id"] == str(JOB_ID) and first["error_code"] is None
    assert second == {"candidate_id": str(CID2), "ok": False, "doc_id": None,
                      "job_id": None, "error_code": "not_pending"}
    assert len(store.copies) == 1


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"candidate_ids": []},
        {"candidate_ids": ["nope"]},
        {"candidate_ids": [str(uuid.uuid4()) for _ in range(51)]},
        {"candidate_ids": [str(CID)], "domain": "khong_co"},
        {"candidate_ids": [str(CID)], "extra": 1},
    ],
)
def test_approve_route_validation_errors_are_422(body):
    client, conn, _ = make_client()
    assert client.post(f"{BASE}/approve", json=body, headers=auth()).status_code == 422
    assert not conn.executed


def test_reject_route():
    conn = CandConn({"UPDATE public.crawl_candidates SET status = 'rejected'": [(CID,)]})
    client, conn, _ = make_client(conn)
    response = client.post(
        f"{BASE}/reject", json={"candidate_ids": [str(CID)], "reason": "không liên quan"},
        headers=auth(),
    )
    assert response.status_code == 200
    assert response.json()["results"] == [
        {"candidate_id": str(CID), "ok": True, "doc_id": None, "job_id": None, "error_code": None}
    ]
    assert client.post(f"{BASE}/reject", json={"candidate_ids": []}, headers=auth()).status_code == 422


def test_reject_route_rejects_a_too_long_reason():
    client, conn, _ = make_client()
    body = {"candidate_ids": [str(CID)], "reason": "x" * 501}
    assert client.post(f"{BASE}/reject", json=body, headers=auth()).status_code == 422
    assert not conn.executed


def test_approve_route_unknown_domain_is_the_api_error_envelope():
    client, conn, _ = make_client()
    response = client.post(
        f"{BASE}/approve", json={"candidate_ids": [str(CID)], "domain": "khong_co"}, headers=auth()
    )
    assert response.status_code == 422
    assert response.json()["code"] == "invalid_domain" and response.json()["message_vi"]
    assert not conn.executed


def test_approve_route_passes_replace_through():
    old = uuid.UUID("99999999-0000-0000-0000-000000000009")
    conn = approve_conn()
    conn.existing = (old, "Cũ", "ready")
    client, conn, _ = make_client(conn)
    refused = client.post(f"{BASE}/approve", json={"candidate_ids": [str(CID)]}, headers=auth())
    assert refused.json()["results"][0]["error_code"] == "requires_replace"
    allowed = client.post(
        f"{BASE}/approve", json={"candidate_ids": [str(CID)], "replace": True}, headers=auth()
    )
    assert allowed.json()["results"][0]["ok"] is True


def test_summary_exposes_the_failure_code():
    row = summary_row(status="failed", failure_code="article_count_mismatch")
    conn = CandConn({"SELECT count(*)": [(1,)], "SELECT candidate_id, portal_id": [row]})
    listed = crawl_review.list_candidates(conn, crawl_review.ListQuery(status="failed"))
    assert listed.items[0].failure_code == "article_count_mismatch"


def test_already_in_corpus_is_computed_live_not_read_from_the_stored_flag():
    conn = CandConn({"SELECT count(*)": [(0,)]})
    crawl_review.list_candidates(conn, crawl_review.ListQuery())
    sql, _ = conn.sql("SELECT candidate_id")[0]
    assert "EXISTS (SELECT 1 FROM public.documents d WHERE d.law_id = crawl_candidates.law_id" in sql
    assert "AS already_in_corpus" in sql


def test_detail_does_not_convert_an_oversized_object(monkeypatch):
    monkeypatch.setattr(crawl_review, "PREVIEW_MAX_BYTES", len(HTML) - 1)
    detail = crawl_review.get_candidate(detail_conn(), make_deps(None).store, CID)
    assert detail.preview_available is False and detail.preview_lines == []
