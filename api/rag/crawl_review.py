"""Admin review queue for crawled portal documents (spec-crawler-review-queue, B4).

Pure functions over injected dependencies (``conn``, ``ObjectStore``, clock, trigger) so
every branch is testable offline; the routes only translate :class:`CandidateNotFound`.

* list/facets/detail read ``public.crawl_candidates`` with parameterised SQL only; the
  detail loads the stored HTML, converts it to plain text lines and never returns HTML.
* approve follows ``rag/upload.py``: one transaction per candidate inserts
  ``documents(status='processing', source_kind='html')`` + ``ingest_jobs(queued)`` +
  ``doc_events``, after copying the Storage object to ``documents/{doc_id}.html``. The
  crawler detail rides in ``ingest_jobs.detail``; the trigger is best-effort after commit.
* a failing candidate yields an error item, never a failed batch.
"""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Any, Literal
from uuid import UUID, uuid4

import psycopg
from psycopg.types.json import Jsonb

from rag.contracts import (
    CandidateItemError,
    CandidateResult,
    CrawlCandidateDetail,
    CrawlCandidateFacets,
    CrawlCandidateListResponse,
    CrawlCandidateSummary,
    FacetValue,
    RelationGroup,
    RelationItem,
    RelationsSummary,
)
from rag.domains import DOMAIN_LABELS
from rag.ingest.parse import MAX_FILE_BYTES
from rag.ingest.parse_html import html_to_lines
from rag.ports import ObjectStore, ObjectStoreUnavailable
from rag.source_kind import SOURCE_KIND_HTML
from rag.text import nfc
from rag.upload import DOCUMENT_PREFIX, UploadDeps

logger = logging.getLogger(__name__)

PORTAL_URL = "https://phapluat.gov.vn/legal-documents/{portal_id}"
PREVIEW_LINE_LIMIT = 200
PREVIEW_LINE_CHARS = 2000
PREVIEW_MAX_BYTES = 10 * 1024 * 1024  # larger objects are not converted for the preview
RELATION_ITEM_LIMIT = 10
DOMAINS = frozenset(value for value, _ in DOMAIN_LABELS)

Sort = Literal["issue_date_desc", "issue_date_asc", "title_asc", "created_desc"]
# Fixed fragments only: the client picks a key, never SQL text.
_ORDER_BY = {
    "issue_date_desc": "issue_date DESC NULLS LAST, candidate_id",
    "issue_date_asc": "issue_date ASC NULLS LAST, candidate_id",
    "title_asc": "title ASC, candidate_id",
    "created_desc": "created_at DESC, candidate_id",
}
# Live: a stored flag would go stale as soon as a document is approved, deleted or replaced.
_ALREADY_IN_CORPUS_SQL = (
    "EXISTS (SELECT 1 FROM public.documents d WHERE d.law_id = crawl_candidates.law_id "
    "AND d.status = 'ready' AND d.deleted_at IS NULL)"
)
_SUMMARY_NAMES = (
    "candidate_id", "portal_id", "law_id", "title", "doc_type_name", "agency_name", "issue_date",
    "effective_date", "expiry_date", "eff_status", "suggested_domain", "n_articles", "status",
    "already_in_corpus", "doc_id", "failure_code", "portal_updated_at", "reviewed_by",
    "reviewed_at", "created_at", "reject_reason",
)
_SUMMARY_COLUMNS = ", ".join(
    f"{_ALREADY_IN_CORPUS_SQL} AS already_in_corpus" if name == "already_in_corpus" else name
    for name in _SUMMARY_NAMES
)
_DETAIL_EXTRA_NAMES = (
    "portal_fields", "expected_source", "content_sha256", "relations", "content_storage_path",
)
_DETAIL_SQL = (
    f"SELECT {_SUMMARY_COLUMNS}, {', '.join(_DETAIL_EXTRA_NAMES)} "
    "FROM public.crawl_candidates WHERE candidate_id = %s"
)
_APPROVE_NAMES = (
    "candidate_id", "portal_id", "law_id", "title", "doc_type_name", "issue_date",
    "effective_date", "expiry_date", "suggested_domain", "content_storage_path",
    "content_sha256", "n_articles", "status",
)
_APPROVE_SELECT_SQL = (
    f"SELECT {', '.join(_APPROVE_NAMES)} FROM public.crawl_candidates WHERE candidate_id = %s FOR UPDATE"
)
# Statuses an admin may approve: a failed ingest is retried by approving again.
_APPROVABLE = ("pending", "failed")
# Index names of 0005_corpus_schema.sql, used to tell the unique violations apart.
_CONTENT_HASH_INDEX = "documents_live_content_hash_key"
_READY_LAW_INDEX = "documents_ready_law_id_key"
_FACET_COLUMNS = ("status", "suggested_domain", "doc_type_name", "agency_name")


class CandidateNotFound(Exception):
    """No ``crawl_candidates`` row has this id."""


@dataclass(frozen=True)
class ListQuery:
    q: str | None = None
    status: str = "pending"  # a candidate status, or "all"
    domain: str | None = None
    doc_type: str | None = None
    agency: str | None = None
    issued_from: date | None = None
    issued_to: date | None = None
    already_in_corpus: bool | None = None
    sort: Sort = "issue_date_desc"
    limit: int = 25
    offset: int = 0


# ------------------------------------------------------------------------- list


def _like_pattern(term: str) -> str:
    escaped = term.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _where(query: ListQuery) -> tuple[str, list[Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if query.q and query.q.strip():
        pattern = _like_pattern(query.q)
        clauses.append("(law_id ILIKE %s ESCAPE '\\' OR title ILIKE %s ESCAPE '\\')")
        params += [pattern, pattern]
    for column, value in (
        ("status", None if query.status == "all" else query.status),
        ("suggested_domain", query.domain),
        ("doc_type_name", query.doc_type),
        ("agency_name", query.agency),
    ):
        if value is not None:
            clauses.append(f"{column} = %s")
            params.append(value)
    if query.issued_from is not None:
        clauses.append("issue_date >= %s")
        params.append(query.issued_from)
    if query.issued_to is not None:
        clauses.append("issue_date <= %s")
        params.append(query.issued_to)
    if query.already_in_corpus is not None:
        clauses.append(f"{_ALREADY_IN_CORPUS_SQL} = %s")
        params.append(query.already_in_corpus)
    return (" WHERE " + " AND ".join(clauses)) if clauses else "", params


def _summary(row: tuple) -> CrawlCandidateSummary:
    return CrawlCandidateSummary(**dict(zip(_SUMMARY_NAMES, row, strict=True)))


def list_candidates(conn: Any, query: ListQuery) -> CrawlCandidateListResponse:
    where, params = _where(query)
    total = conn.execute(
        f"SELECT count(*) FROM public.crawl_candidates{where}", tuple(params)
    ).fetchone()[0]
    rows = conn.execute(
        f"SELECT {_SUMMARY_COLUMNS} FROM public.crawl_candidates{where} "
        f"ORDER BY {_ORDER_BY[query.sort]} LIMIT %s OFFSET %s",
        (*params, query.limit, query.offset),
    ).fetchall()
    return CrawlCandidateListResponse(
        items=[_summary(row) for row in rows],
        total=total,
        limit=query.limit,
        offset=query.offset,
    )


def get_facets(conn: Any) -> CrawlCandidateFacets:
    groups: dict[str, list[FacetValue]] = {}
    for column in _FACET_COLUMNS:  # column names come from the constant above
        rows = conn.execute(
            f"SELECT {column} AS value, count(*) FROM public.crawl_candidates "
            "GROUP BY 1 ORDER BY 2 DESC, 1"
        ).fetchall()
        groups[column] = [FacetValue(value=value, count=count) for value, count in rows]
    return CrawlCandidateFacets(**groups)


# ----------------------------------------------------------------------- detail


def _relation_groups(raw: Any) -> list[RelationGroup]:
    if not isinstance(raw, dict):
        return []
    groups = []
    for code, docs in raw.items():
        if not isinstance(docs, list):
            continue
        items = [
            RelationItem(
                id=None if d.get("id") is None else str(d["id"]),
                name=d.get("name"),
                issue_date=None if d.get("issueDate") is None else str(d["issueDate"])[:10],
            )
            for d in docs[:RELATION_ITEM_LIMIT]
            if isinstance(d, dict)
        ]
        groups.append(RelationGroup(code=str(code), count=len(docs), items=items))
    return groups


def _relations_summary(relations: Any) -> RelationsSummary:
    data = relations.get("data", relations) if isinstance(relations, dict) else {}
    if not isinstance(data, dict):
        data = {}
    return RelationsSummary(
        outgoing=_relation_groups(data.get("documentNamesByType")),
        incoming=_relation_groups(data.get("documentNamesBySource")),
    )


def get_candidate(conn: Any, store: ObjectStore, candidate_id: UUID) -> CrawlCandidateDetail:
    row = conn.execute(_DETAIL_SQL, (candidate_id,)).fetchone()
    if row is None:
        raise CandidateNotFound(str(candidate_id))
    named = dict(zip((*_SUMMARY_NAMES, *_DETAIL_EXTRA_NAMES), row, strict=True))
    base = CrawlCandidateSummary(**{name: named[name] for name in _SUMMARY_NAMES})
    portal_fields, expected_source = named["portal_fields"], named["expected_source"]
    content_sha256, relations, storage_path = (
        named["content_sha256"], named["relations"], named["content_storage_path"],
    )
    lines: list[str] = []
    available = False
    if storage_path:
        try:
            data = store.download(storage_path)
        except ObjectStoreUnavailable as exc:
            logger.warning("candidate %s preview unavailable: %s", candidate_id, exc)
        else:
            if len(data) <= PREVIEW_MAX_BYTES:
                lines = html_to_lines(data.decode("utf-8", errors="replace"))
                available = True
            else:
                logger.warning("candidate %s preview skipped: %d bytes", candidate_id, len(data))
    return CrawlCandidateDetail(
        **base.model_dump(),
        portal_fields=portal_fields if isinstance(portal_fields, list) else [],
        expected_source=expected_source,
        content_sha256=content_sha256,
        relations=_relations_summary(relations),
        source_url=PORTAL_URL.format(portal_id=base.portal_id),
        preview_lines=[line[:PREVIEW_LINE_CHARS] for line in lines[:PREVIEW_LINE_LIMIT]],
        preview_total_lines=len(lines),
        preview_available=available,
    )


# ---------------------------------------------------------------------- approve


def map_doc_type(name: str | None) -> str:
    """Portal type name -> ``documents.doc_type`` (``luat|nghi_dinh|thong_tu|other``)."""
    text = nfc(name or "").strip().casefold()
    if text.startswith("nghị định"):
        return "nghi_dinh"
    if text.startswith("thông tư"):
        return "thong_tu"
    if text in ("luật", "bộ luật"):
        return "luat"
    return "other"


class _ItemError(Exception):
    def __init__(self, code: CandidateItemError) -> None:
        super().__init__(code.value)
        self.code = code


def _fail(candidate_id: UUID, code: CandidateItemError) -> CandidateResult:
    return CandidateResult(candidate_id=candidate_id, ok=False, error_code=code)


def _validate(row: dict[str, Any], domain_override: str | None) -> str:
    """Pure checks on a locked candidate row; returns the domain to use or raises ``_ItemError``."""
    if row["status"] not in _APPROVABLE:
        raise _ItemError(CandidateItemError.not_pending)
    domain = domain_override or row["suggested_domain"]
    if domain not in DOMAINS:
        raise _ItemError(CandidateItemError.invalid_domain)
    effective, expiry = row["effective_date"], row["expiry_date"]
    if row["issue_date"] is None or effective is None or (expiry is not None and expiry < effective):
        raise _ItemError(CandidateItemError.invalid_dates)
    if not row["content_storage_path"] or not row["content_sha256"]:
        raise _ItemError(CandidateItemError.missing_content)
    return domain


def _replaced_doc_id(conn: Any, law_id: str, replace: bool) -> UUID | None:
    """Serialise on ``law_id`` and decide what the new document replaces.

    The advisory lock lives until the transaction ends, so two admins approving candidates with
    the same law number cannot both pass this check. A processing document blocks; a ready one
    needs an explicit ``replace``.
    """
    conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (law_id,))
    live = conn.execute(
        "SELECT doc_id, title_vi, status FROM public.documents "
        "WHERE law_id = %s AND deleted_at IS NULL ORDER BY uploaded_at DESC NULLS LAST, doc_id",
        (law_id,),
    ).fetchall()
    if any(status == "processing" for _, _, status in live):
        raise _ItemError(CandidateItemError.document_exists)
    ready = [doc_id for doc_id, _, status in live if status == "ready"]
    if ready and not replace:
        raise _ItemError(CandidateItemError.requires_replace)
    return ready[0] if ready else None


def _unique_violation_error(exc: psycopg.errors.UniqueViolation) -> CandidateItemError | None:
    constraint = getattr(exc.diag, "constraint_name", None)
    if constraint == _CONTENT_HASH_INDEX:
        return CandidateItemError.duplicate_content
    if constraint == _READY_LAW_INDEX:
        return CandidateItemError.document_exists
    return None


def _approve_one(
    deps: UploadDeps, candidate_id: UUID, domain_override: str | None, actor: str, replace: bool
) -> CandidateResult:
    """One candidate, one transaction; the caller turns ``_ItemError`` into an item error."""
    conn, store = deps.conn, deps.store
    fetched = conn.execute(_APPROVE_SELECT_SQL, (candidate_id,)).fetchone()
    if fetched is None:
        raise _ItemError(CandidateItemError.not_found)
    row = dict(zip(_APPROVE_NAMES, fetched, strict=True))
    domain = _validate(row, domain_override)
    law_id, storage_path, sha256 = row["law_id"], row["content_storage_path"], row["content_sha256"]
    replaces_doc_id = _replaced_doc_id(conn, law_id, replace)

    try:
        data = store.download(storage_path)
    except ObjectStoreUnavailable:
        raise _ItemError(CandidateItemError.storage_unavailable) from None
    if len(data) > MAX_FILE_BYTES:
        raise _ItemError(CandidateItemError.file_too_large)
    if hashlib.sha256(data).hexdigest() != str(sha256).lower():
        raise _ItemError(CandidateItemError.content_hash_mismatch)

    doc_id = uuid4()
    target = f"{DOCUMENT_PREFIX}/{doc_id}.html"
    try:
        store.copy(storage_path, target)
    except ObjectStoreUnavailable:
        raise _ItemError(CandidateItemError.storage_unavailable) from None

    now = deps.clock()
    now = now if now.tzinfo is not None else now.replace(tzinfo=timezone.utc)
    try:
        conn.execute(
            "INSERT INTO public.documents "
            "(doc_id, law_id, source_file, title_vi, domain, doc_type, issued_date, "
            "effective_date, expiry_date, content_hash, status, uploaded_by, uploaded_at, "
            "file_name, file_size, source_kind, source_url) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'processing', %s, %s, %s, %s, "
            "%s, %s)",
            (
                doc_id, law_id, "content.html", row["title"], domain,
                map_doc_type(row["doc_type_name"]), row["issue_date"], row["effective_date"],
                row["expiry_date"], str(sha256).lower(), actor, now, "content.html", len(data),
                SOURCE_KIND_HTML, PORTAL_URL.format(portal_id=row["portal_id"]),
            ),
        )
        detail = {
            "source": "crawler",
            "candidate_id": str(candidate_id),
            "expected_articles": row["n_articles"],
        }
        job_id = conn.execute(
            "INSERT INTO public.ingest_jobs (doc_id, state, detail, replaces_doc_id) "
            "VALUES (%s, 'queued', %s, %s) RETURNING job_id",
            (doc_id, Jsonb(detail), replaces_doc_id),
        ).fetchone()[0]
        updated = conn.execute(
            "UPDATE public.crawl_candidates SET status = 'approved', doc_id = %s, "
            "failure_code = NULL, reviewed_by = %s, reviewed_at = %s, updated_at = %s "
            "WHERE candidate_id = %s AND status IN ('pending', 'failed') RETURNING candidate_id",
            (doc_id, actor, now, now, candidate_id),
        ).fetchone()
        if updated is None:  # lost a race with another approve/reject
            raise _ItemError(CandidateItemError.not_pending)
        conn.execute(
            "INSERT INTO public.doc_events (doc_id, event_type, actor, payload) "
            "VALUES (%s, 'crawl_approve', %s, %s)",
            (doc_id, actor, Jsonb({"candidate_id": str(candidate_id), "portal_id": row["portal_id"]})),
        )
        conn.commit()
    except Exception as exc:
        conn.rollback()
        _remove_quietly(store, target)
        if isinstance(exc, _ItemError):
            raise
        if isinstance(exc, psycopg.errors.UniqueViolation):
            code = _unique_violation_error(exc)
            if code is not None:
                raise _ItemError(code) from None
        raise
    return CandidateResult(candidate_id=candidate_id, ok=True, doc_id=doc_id, job_id=job_id)


def _remove_quietly(store: ObjectStore, path: str) -> None:
    try:
        store.remove([path])
    except ObjectStoreUnavailable as exc:
        logger.warning("could not remove copied object %s: %s", path, exc)


def approve_candidates(
    deps: UploadDeps,
    candidate_ids: list[UUID],
    domain: str | None,
    *,
    actor: str,
    replace: bool = False,
) -> list[CandidateResult]:
    """Approve in request order (duplicates dropped); never raises for one bad candidate.

    An unknown ``domain`` override is rejected by the route (422) and, as a safety net, per
    item by ``_validate``.
    """
    results: list[CandidateResult] = []
    for candidate_id in dict.fromkeys(candidate_ids):
        try:
            results.append(_approve_one(deps, candidate_id, domain, actor, replace))
        except _ItemError as exc:
            deps.conn.rollback()  # release the row lock taken by FOR UPDATE
            results.append(_fail(candidate_id, exc.code))
        except Exception as exc:
            deps.conn.rollback()  # a failed statement leaves the transaction unusable
            logger.error("approve %s failed: %s: %s", candidate_id, type(exc).__name__, exc)
            results.append(_fail(candidate_id, CandidateItemError.internal))
    if deps.trigger is not None and any(r.ok for r in results):
        try:
            deps.trigger()
        except Exception as exc:  # best-effort by contract; the jobs stay queued
            logger.warning("ingest trigger failed: %s: %s", type(exc).__name__, exc)
    return results


# ----------------------------------------------------------------------- reject


def reject_candidates(
    conn: Any, candidate_ids: list[UUID], *, reason: str | None, actor: str, now: datetime
) -> list[CandidateResult]:
    """Pending -> rejected. The trimmed reason (blank -> NULL) lands in ``reject_reason``."""
    reason = (reason or "").strip() or None
    ids = list(dict.fromkeys(candidate_ids))
    try:
        rejected = {
            row[0]
            for row in conn.execute(
                "UPDATE public.crawl_candidates SET status = 'rejected', reviewed_by = %s, "
                "reviewed_at = %s, updated_at = %s, reject_reason = %s "
                "WHERE candidate_id = ANY(%s) AND status = 'pending' RETURNING candidate_id",
                (actor, now, now, reason, ids),
            ).fetchall()
        }
        others = {
            row[0]
            for row in conn.execute(
                "SELECT candidate_id FROM public.crawl_candidates WHERE candidate_id = ANY(%s)",
                (ids,),
            ).fetchall()
        }
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    if rejected:
        logger.info("rejected %d candidate(s) by %s: %s", len(rejected), actor, reason or "-")
    return [
        CandidateResult(candidate_id=i, ok=True)
        if i in rejected
        else _fail(i, CandidateItemError.not_pending if i in others else CandidateItemError.not_found)
        for i in ids
    ]
