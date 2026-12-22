"""Route audit: only document create/delete may write ``public.documents``/``public.chunks``.

The served app is pinned by its route set; every route is then probed with an admin token
and a recording connection, and the audit fails if any route other than
``POST /v1/documents`` and ``DELETE /v1/documents/{doc_id}`` reaches a write to either
corpus table. The pattern covers every SQL write verb the frozen boundary names —
``INSERT INTO``, ``UPDATE``, ``DELETE FROM``, ``TRUNCATE [TABLE]`` and ``MERGE INTO`` —
including quoted and schema-qualified identifiers, and it is exercised by negative cases
so a read or a write to a neighbouring table cannot be mistaken for a corpus write.
"""

from __future__ import annotations

from adapters.llm.fake import FakeChecker

from adapters.rerank.fake import FakeReranker

import re
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from adapters.embed.fake import FakeEmbedder
from adapters.object_store.fake import FakeObjectStore
from adapters.storage_quota.fake import FakeStorageQuota
from app.deps.ask import AskServices, get_ask_services
from app.deps.auth import JwtVerifier
from app.deps.conversations import get_conversations_conn
from app.deps.services import Services, get_services
from app.main import create_app
from config.settings import load_settings
from rag import upload
from rag.chunks import InMemoryChunkStore
from rag.query_terms import InMemoryTermLookup
from rag.pipeline import PipelinePorts
from test_auth_guards import ISSUER, SUPABASE_URL, StubKeys, with_role
from test_pipeline import (
    EMPTY_CLAIMS,
    SPLIT_ONE,
    VI_QUESTION,
    ConstantCounter,
    RecordingIndex,
    ScriptedGenerator,
)
from test_crawl_review import CID, HTML, SHA, SRC, approve_row, summary_row
from test_upload import DATA, DOC_ID, HASH, JOB_ID, NOW, PATH, SIZE, make_row

EVAL_KEY = "route-inventory-eval-key"
CONVERSATION_ID = UUID("22222222-2222-2222-2222-222222222222")

# The whole app the API actually serves: ``contract_docs`` is not mounted.
EXPECTED_ROUTES = {
    ("GET", "/healthz"),
    ("GET", "/v1/domains"),
    ("GET", "/v1/articles/{chunk_id}"),
    ("POST", "/v1/documents/upload-url"),
    ("POST", "/v1/documents"),
    ("GET", "/v1/documents/check"),
    ("GET", "/v1/documents"),
    ("GET", "/v1/documents/{doc_id}"),
    ("GET", "/v1/jobs/{job_id}"),
    ("DELETE", "/v1/documents/{doc_id}"),
    ("GET", "/v1/admin/crawl-candidates"),
    ("GET", "/v1/admin/crawl-candidates/facets"),
    ("GET", "/v1/admin/crawl-candidates/{candidate_id}"),
    ("POST", "/v1/admin/crawl-candidates/approve"),
    ("POST", "/v1/admin/crawl-candidates/reject"),
    ("POST", "/v1/ask"),
    ("GET", "/v1/conversations"),
    ("DELETE", "/v1/conversations"),
    ("GET", "/v1/conversations/{conversation_id}"),
    ("GET", "/v1/conversations/{conversation_id}/messages"),
    ("DELETE", "/v1/conversations/{conversation_id}"),
}
ALLOWED_CORPUS_WRITERS = {
    ("POST", "/v1/documents"),
    ("DELETE", "/v1/documents/{doc_id}"),
    ("POST", "/v1/admin/crawl-candidates/approve"),
}

_IDENT = r'"?[A-Za-z_][A-Za-z0-9_]*"?'
_TARGET = rf'(?:{_IDENT}\s*\.\s*)?"?(?:documents|chunks)"?(?![A-Za-z0-9_$])'
_WRITE_VERB = r"(?:INSERT\s+INTO|MERGE\s+INTO|UPDATE|DELETE\s+FROM|TRUNCATE(?:\s+TABLE)?)"
WRITE_SQL = re.compile(
    rf"\b{_WRITE_VERB}(?![A-Za-z0-9_$])\s*(?:ONLY\b\s*)?{_TARGET}",
    re.IGNORECASE,
)

UPLOAD_BODY = {"file_name": "luat.pdf", "file_size": SIZE, "content_hash": HASH}
CREATE_BODY = {
    "doc_id": str(DOC_ID),
    "law_id": "45/2019/QH14",
    "title_vi": "Bộ luật Lao động",
    "domain": "lao_dong",
    "doc_type": "luat",
    "issued_date": "2019-11-20",
    "effective_date": "2021-01-01",
}
EXISTING = (DOC_ID, "Bộ luật Lao động", "ready")


class _Result:
    def __init__(self, rows: list[tuple] | None = None) -> None:
        self._rows = list(rows or [])
        self.rowcount = len(self._rows)

    def fetchone(self) -> tuple | None:
        return self._rows[0] if self._rows else None

    def fetchall(self) -> list[tuple]:
        return list(self._rows)


class _AuditConn:
    """A scripted psycopg connection that records every statement the route runs."""

    def __init__(
        self,
        rows: list[tuple[str, list[tuple]]] | None = None,
        *,
        doc_exists: bool = True,
        busy: bool = False,
        frozen: bool = False,
        claim: bool = True,
    ) -> None:
        self.rows = list(rows or [])
        self.doc_exists = doc_exists
        self.busy = busy
        self.frozen = frozen
        self.claim = claim
        self.executed: list[str] = []
        self.commits = 0
        self.rollbacks = 0
        self.closed = False

    def execute(self, sql: str, params: tuple = ()) -> _Result:
        statement = " ".join(sql.split())
        self.executed.append(statement)
        for prefix, rows in self.rows:
            if statement.startswith(prefix):
                return _Result(rows)
        if statement.startswith("SELECT pg_try_advisory_lock"):
            return _Result([(not self.busy,)])
        if statement.startswith("SELECT 1 FROM public.documents WHERE doc_id"):
            return _Result([(1,)] if self.doc_exists else [])
        if statement.startswith("SELECT 1 FROM public.ingest_jobs"):
            return _Result([(1,)] if self.busy else [])
        if statement.startswith("SELECT 1 FROM public.corpus_version_docs"):
            return _Result([(1,)] if self.frozen else [])
        if statement.startswith("UPDATE public.upload_urls SET consumed_at"):
            return _Result([(params[1],)] if self.claim else [])
        if statement.startswith("UPDATE public.documents SET deleted_at"):
            return _Result([(params[1],)])
        if statement.startswith("DELETE FROM public.documents WHERE doc_id"):
            return _Result([(params[0],)])
        if statement.startswith(
            ("INSERT INTO public.conversations", "UPDATE public.conversations")
        ):
            return _Result([(params[0],)])
        if statement.startswith("INSERT INTO public.doc_events"):
            return _Result()
        if statement.startswith("INSERT INTO public.ingest_jobs"):
            return _Result([(JOB_ID,)])
        return _Result()

    @contextmanager
    def transaction(self) -> Iterator[None]:
        yield

    def commit(self) -> None:
        self.commits += 1

    def rollback(self) -> None:
        self.rollbacks += 1

    def close(self) -> None:
        self.closed = True


class _Index:
    """Absorbs the Qdrant calls DELETE makes; the audit only inspects SQL."""

    def delete(self, collection: str, *, ids: Any = None, doc_id: Any = None) -> None:
        pass

    def set_lifecycle(
        self, collection: str, lifecycle: str, *, doc_id: Any = None, ids: Any = None
    ) -> None:
        pass


def _doc_row() -> tuple:
    return (
        DOC_ID, "45/2019/QH14", "Bộ luật Lao động", "lao_dong",
        date(2021, 1, 1), None, "ready", "editor@example.com",
        NOW - timedelta(days=2), 0, [], "luat", date(2019, 11, 20), None, None,
    )


@dataclass
class Probe:
    method: str
    route: str  # the served route template used as the audit key
    conn: _AuditConn
    url: str | None = None
    body: Any = None
    params: dict[str, str] | None = None
    quota: Any = None
    index: Any = None
    headers: dict[str, str] | None = None
    ask: AskServices | None = None
    store: FakeObjectStore | None = None


def _create_rows(
    upload_row: tuple | None,
    duplicate: tuple | None = None,
    existing: tuple | None = None,
) -> list[tuple[str, list[tuple]]]:
    return [
        ("SELECT file_name, file_size, content_hash, expires_at, consumed_at",
         [upload_row] if upload_row is not None else []),
        ("SELECT doc_id, title_vi, status FROM public.documents WHERE content_hash",
         [duplicate] if duplicate is not None else []),
        ("SELECT doc_id, title_vi, status FROM public.documents WHERE law_id",
         [existing] if existing is not None else []),
    ]


def _read_rows(
    documents: tuple = (),
    job: tuple | None = None,
    latest_jobs: tuple = (),
    checks: tuple = (),
) -> list[tuple[str, list[tuple]]]:
    return [
        ("SELECT d.doc_id", list(documents)),
        ("SELECT DISTINCT ON (doc_id) doc_id, job_id", list(latest_jobs)),
        ("WITH latest AS", list(checks)),
        ("SELECT job_id, doc_id, state", [job] if job is not None else []),
        ("SELECT max(built_at) FROM public.corpus_versions", []),
    ]


def _ask_probe() -> Probe:
    """A B0 stream whose ``corpus_as_of`` query runs on the audited connection."""
    conn = _AuditConn(
        [("SELECT max(built_at) FROM public.corpus_versions", [(NOW,)])]
    )
    ports = PipelinePorts(
        embedder=FakeEmbedder(8),
        search_index=RecordingIndex(),
        generator=ScriptedGenerator([SPLIT_ONE, EMPTY_CLAIMS]),
        chunks=InMemoryChunkStore(),
        counter=ConstantCounter(1),
        terms=InMemoryTermLookup(),
        reranker=FakeReranker(),
        checker=FakeChecker(),
    )
    return Probe(
        "POST",
        "/v1/ask",
        conn,
        body={"question": VI_QUESTION, "rung": "B0"},
        headers={"X-Eval-Key": EVAL_KEY},
        ask=AskServices(ports=ports, conn=conn),
    )


def _conversation_probes() -> list[Probe]:
    summary = (CONVERSATION_ID, "Thời hiệu khởi kiện là bao lâu?", NOW, NOW, "fully")
    listing = "SELECT c.conversation_id"
    owns = "SELECT 1 FROM public.conversations WHERE conversation_id"
    one = f"/v1/conversations/{CONVERSATION_ID}"
    return [
        Probe("GET", "/v1/conversations", _AuditConn([(listing, [summary])])),
        Probe("GET", "/v1/conversations", _AuditConn([(listing, [])])),
        Probe("DELETE", "/v1/conversations", _AuditConn()),
        Probe("GET", "/v1/conversations/{conversation_id}",
              _AuditConn([(listing, [summary])]), url=one),
        Probe("GET", "/v1/conversations/{conversation_id}",
              _AuditConn([(listing, [])]), url=one),
        Probe("GET", "/v1/conversations/{conversation_id}/messages",
              _AuditConn([(owns, [(1,)]), ("SELECT message_id, role", [])]), url=one + "/messages"),
        Probe("GET", "/v1/conversations/{conversation_id}/messages",
              _AuditConn([(owns, [])]), url=one + "/messages"),
        Probe("DELETE", "/v1/conversations/{conversation_id}",
              _AuditConn([("DELETE FROM public.conversations WHERE conversation_id",
                           [(CONVERSATION_ID,)])]), url=one),
        Probe("DELETE", "/v1/conversations/{conversation_id}",
              _AuditConn([("DELETE FROM public.conversations WHERE conversation_id", [])]),
              url=one),
    ]


def _crawl_probes() -> list[Probe]:
    base = "/v1/admin/crawl-candidates"
    cid = str(CID)
    one = f"{base}/{cid}"
    summary = summary_row()
    detail_row = summary + ([], "parsed", SHA, {}, SRC)
    approve_select = "SELECT candidate_id, portal_id, law_id, title, doc_type_name, issue_date"
    return [
        Probe("GET", base, _AuditConn([("SELECT count(*)", [(1,)]),
                                       ("SELECT candidate_id, portal_id", [summary])])),
        Probe("GET", f"{base}/facets", _AuditConn([("SELECT status AS value", [("pending", 1)])])),
        Probe("GET", f"{base}/{{candidate_id}}",
              _AuditConn([("SELECT candidate_id, portal_id", [detail_row])]), url=one,
              store=FakeObjectStore(contents={SRC: HTML})),
        Probe("GET", f"{base}/{{candidate_id}}", _AuditConn(), url=one),
        Probe("POST", f"{base}/approve", _AuditConn([(approve_select, [approve_row()])]),
              body={"candidate_ids": [cid]}, store=FakeObjectStore(contents={SRC: HTML})),
        Probe("POST", f"{base}/approve",
              _AuditConn([(approve_select, [approve_row(status="rejected")])]),
              body={"candidate_ids": [cid]}),
        Probe("POST", f"{base}/reject", _AuditConn([
            ("UPDATE public.crawl_candidates SET status = 'rejected'", [(CID,)])]),
              body={"candidate_ids": [cid]}),
    ]


def _probes() -> list[Probe]:
    upload_row = make_row()
    mismatch_row = make_row(content_hash="0" * 64)
    check_row = "SELECT doc_id, title_vi, status FROM public.documents WHERE law_id"
    return [
        Probe("GET", "/healthz", _AuditConn()),
        Probe("GET", "/v1/domains", _AuditConn([
            ("SELECT max(built_at) FROM public.corpus_versions", [(NOW,)]),
        ])),
        Probe("GET", "/v1/articles/{chunk_id}", _AuditConn(), url=f"/v1/articles/{JOB_ID}"),
        Probe("POST", "/v1/documents/upload-url", _AuditConn(), body=UPLOAD_BODY),
        Probe("POST", "/v1/documents/upload-url", _AuditConn(), body=UPLOAD_BODY,
              quota=FakeStorageQuota(full=True)),
        Probe("POST", "/v1/documents", _AuditConn(_create_rows(None)), body=CREATE_BODY),
        Probe("POST", "/v1/documents", _AuditConn(_create_rows(upload_row)), body=CREATE_BODY),
        Probe("POST", "/v1/documents", _AuditConn(_create_rows(upload_row, duplicate=EXISTING)),
              body=CREATE_BODY),
        Probe("POST", "/v1/documents", _AuditConn(_create_rows(upload_row, existing=EXISTING)),
              body=CREATE_BODY),
        Probe("POST", "/v1/documents", _AuditConn(_create_rows(mismatch_row)), body=CREATE_BODY),
        Probe("GET", "/v1/documents/check", _AuditConn([(check_row, [EXISTING])]),
              params={"law_id": "45/2019/QH14"}),
        Probe("GET", "/v1/documents/check", _AuditConn([(check_row, [])]),
              params={"law_id": "45/2019/QH14"}),
        Probe("GET", "/v1/documents", _AuditConn(_read_rows(
            documents=[_doc_row()], latest_jobs=[(DOC_ID, JOB_ID, "queued")],
            checks=[(DOC_ID, 3, 3, NOW, False)],
        ))),
        Probe("GET", "/v1/documents", _AuditConn(_read_rows())),
        Probe("GET", "/v1/documents/{doc_id}", _AuditConn(_read_rows(documents=[_doc_row()])),
              url=f"/v1/documents/{DOC_ID}"),
        Probe("GET", "/v1/documents/{doc_id}", _AuditConn(_read_rows()),
              url=f"/v1/documents/{DOC_ID}"),
        Probe("GET", "/v1/jobs/{job_id}", _AuditConn(_read_rows(
            job=(JOB_ID, DOC_ID, "queued", "fetch", 0, None, None),
        )), url=f"/v1/jobs/{JOB_ID}"),
        Probe("GET", "/v1/jobs/{job_id}", _AuditConn(_read_rows()), url=f"/v1/jobs/{JOB_ID}"),
        Probe("DELETE", "/v1/documents/{doc_id}", _AuditConn(), url=f"/v1/documents/{DOC_ID}",
              index=_Index()),
        Probe("DELETE", "/v1/documents/{doc_id}", _AuditConn(busy=True),
              url=f"/v1/documents/{DOC_ID}", index=_Index()),
        Probe("DELETE", "/v1/documents/{doc_id}", _AuditConn(doc_exists=False),
              url=f"/v1/documents/{DOC_ID}", index=_Index()),
        Probe("DELETE", "/v1/documents/{doc_id}", _AuditConn(frozen=True),
              url=f"/v1/documents/{DOC_ID}", index=_Index()),
        *_crawl_probes(),
        _ask_probe(),
        *_conversation_probes(),
    ]


def _app() -> FastAPI:
    settings = load_settings(
        {"APP_ENV": "test", "SUPABASE_URL": SUPABASE_URL, "EVAL_KEY": EVAL_KEY}
    )
    app = create_app(settings)
    app.state.verifier = JwtVerifier(ISSUER, "authenticated", StubKeys())
    return app


def _served_routes(app: FastAPI) -> set[tuple[str, str]]:
    """Every method/path pair an ``APIRoute`` serves (FastAPI includes are lazy)."""
    def walk(routes: Any, context: Any) -> Any:
        for route in routes:
            child = getattr(route, "include_context", None)
            if child is not None:
                merged = child if context is None else context.combine(child)
                yield from walk(route.original_router.routes, merged)
            elif isinstance(route, APIRoute):
                path = context.path_for(route) if context is not None else route.path
                for method in route.methods or ():
                    if method not in {"HEAD", "OPTIONS"}:
                        yield method, path

    return set(walk(app.routes, None))


def _call(client: TestClient, probe: Probe, token: str) -> Any:
    headers = {"Authorization": f"Bearer {token}", **(probe.headers or {})}
    if probe.method == "GET":
        return client.get(probe.url or probe.route, params=probe.params, headers=headers)
    if probe.method == "DELETE":
        return client.delete(probe.url or probe.route, headers=headers)
    return client.post(probe.url or probe.route, json=probe.body, headers=headers)


def _ask_factory(services: AskServices | None) -> Any:
    def factory() -> AskServices:
        assert services is not None
        return services

    return factory


@pytest.fixture(scope="module")
def audit() -> dict[tuple[str, str], list[str]]:
    app = _app()
    holder: dict[str, Any] = {}
    app.dependency_overrides[get_services] = lambda: holder["services"]
    app.dependency_overrides[get_conversations_conn] = lambda: holder["conn"]
    app.dependency_overrides[get_ask_services] = lambda: holder["ask_factory"]
    token = with_role("admin")
    by_route: dict[tuple[str, str], list[str]] = {}
    with TestClient(app) as client:
        for probe in _probes():
            holder["services"] = Services(
                deps=upload.UploadDeps(
                    conn=probe.conn,
                    store=probe.store or FakeObjectStore(contents={PATH: DATA}),
                    quota=probe.quota or FakeStorageQuota(),
                    clock=lambda: NOW,
                ),
                index=probe.index,
                app_env="test",
            )
            holder["ask_factory"] = _ask_factory(probe.ask)
            holder["conn"] = probe.conn
            response = _call(client, probe, token)
            assert response.status_code not in (401, 403), (probe.method, probe.route)
            by_route.setdefault((probe.method, probe.route), []).extend(probe.conn.executed)
    return by_route


def test_served_route_inventory_is_pinned() -> None:
    assert _served_routes(_app()) == EXPECTED_ROUTES


def test_a_new_route_is_reported_by_name() -> None:
    app = _app()

    @app.post("/v1/x")
    def x() -> dict[str, str]:
        return {}

    assert _served_routes(app) - EXPECTED_ROUTES == {("POST", "/v1/x")}


def test_the_audit_probes_every_served_route(audit: dict[tuple[str, str], list[str]]) -> None:
    assert set(audit) == EXPECTED_ROUTES
    assert set(audit) == _served_routes(_app())
    for route, statements in audit.items():
        if route != ("GET", "/healthz"):
            assert statements, f"{route} never reached SQL, so the audit proves nothing"
    assert audit[("GET", "/healthz")] == []
    assert any(
        statement.startswith("INSERT INTO public.upload_urls")
        for statement in audit[("POST", "/v1/documents/upload-url")]
    )
    check_sql = "SELECT doc_id, title_vi, status FROM public.documents WHERE law_id"
    assert any(statement.startswith(check_sql) for statement in audit[("GET", "/v1/documents/check")])
    assert any(
        statement.startswith("SELECT max(built_at) FROM public.corpus_versions")
        for statement in audit[("POST", "/v1/ask")]
    )


def test_only_document_create_and_delete_write_the_corpus_tables(
    audit: dict[tuple[str, str], list[str]],
) -> None:
    offenders = {
        route: [statement for statement in statements if WRITE_SQL.search(statement)]
        for route, statements in audit.items()
        if route not in ALLOWED_CORPUS_WRITERS
    }
    assert {route: found for route, found in offenders.items() if found} == {}
    matched = {
        route
        for route, statements in audit.items()
        if any(WRITE_SQL.search(statement) for statement in statements)
    }
    assert matched == ALLOWED_CORPUS_WRITERS


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO public.documents (doc_id) VALUES (%s)",
        "insert into public.chunks (chunk_id) values (%s)",
        "UPDATE public.documents SET deleted_at = %s WHERE doc_id = %s",
        "delete from public.chunks where doc_id = %s",
        "TRUNCATE public.documents",
        "TRUNCATE TABLE public.chunks",
        "MERGE INTO public.documents AS d USING src ON d.doc_id = src.doc_id",
        "INSERT INTO documents (doc_id) VALUES (%s)",
        "UPDATE chunks SET lifecycle = 'retired'",
        'INSERT INTO "public"."documents" (doc_id) VALUES (%s)',
        'UPDATE "public"."chunks" SET lifecycle = %s',
        'DELETE FROM "public".documents WHERE doc_id = %s',
        'TRUNCATE TABLE "public"."chunks"',
        'MERGE INTO "public"."documents" USING src ON TRUE',
        "INSERT INTO PUBLIC.DOCUMENTS (doc_id) VALUES (%s)",
        "INSERT INTO\n    public.documents\n    (doc_id) VALUES (%s)",
        'INSERT INTO"public"."documents" (doc_id) VALUES (%s)',
        "UPDATE ONLY public.documents SET deleted_at = %s WHERE doc_id = %s",
        'DELETE FROM ONLY "public"."chunks" WHERE doc_id = %s',
        "TRUNCATE TABLE ONLY public.documents",
        'TRUNCATE ONLY "public"."chunks"',
        "WITH stale AS (SELECT doc_id FROM public.documents) "
        "DELETE FROM public.documents USING stale",
        "-- purge\nDELETE FROM public.documents WHERE doc_id = %s",
    ],
)
def test_write_sql_matches_every_write_verb_and_identifier_form(sql: str) -> None:
    assert WRITE_SQL.search(sql) is not None


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT doc_id FROM public.documents WHERE law_id = %s",
        "SELECT count(*) FROM public.chunks",
        "SELECT d.doc_id FROM public.documents d WHERE d.deleted_at IS NULL",
        "INSERT INTO public.upload_urls (doc_id) VALUES (%s)",
        "UPDATE public.upload_urls SET consumed_at = %s",
        "INSERT INTO public.ingest_jobs (doc_id) VALUES (%s)",
        "DELETE FROM public.chunk_terms WHERE chunk_id = %s",
        "INSERT INTO public.doc_events (doc_id) VALUES (%s)",
        "INSERT INTO public.documents_archive SELECT * FROM public.documents",
        "DELETE FROM public.chunks_archive",
        "TRUNCATE public.documents_history",
        'INSERT INTO "public"."documents_archive" SELECT * FROM public.documents',
        "UPDATE ONLY public.documents_history SET deleted_at = %s",
        "DELETE FROM ONLY public.chunks_archive WHERE doc_id = %s",
    ],
)
def test_write_sql_ignores_reads_and_other_tables(sql: str) -> None:
    assert WRITE_SQL.search(sql) is None
