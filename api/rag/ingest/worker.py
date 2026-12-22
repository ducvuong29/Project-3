"""Ingest worker: claim one queued job, run the pinned stages, record the outcome.

One row per invocation (Cloud Run Job semantics). The claim is one ``FOR UPDATE SKIP LOCKED``
statement that commits before the job runs, so two workers never take the same row, and a
killed worker's row becomes reclaimable once its lease expires. A heartbeat thread refreshes
``heartbeat_at``/``lease_expires_at`` on its own connection, so a stage's transaction cannot
block it.

The heartbeat and every later row write carry the ``attempts`` value the claim returned and
filter on it: a zombie worker whose lease expired can never renew or overwrite the row a new
owner claimed. Deterministic stage failures end the job ``failed`` with a failure code;
unexpected infrastructure errors propagate to :func:`main`, which exits non-zero and leaves
the row ``running`` for lease reclaim.
"""
from __future__ import annotations

import argparse
import os
import sys
import threading
from collections.abc import Callable, Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass, field, replace
from datetime import date
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb

from config.ingest import IngestConfig, load_ingest_config
from config.models import EmbeddingConfig, load_models_config
from config.settings import load_settings
from rag.ingest.chunk import ChunkConfig, load_chunk_config
from rag.ingest.expectations import ArticleCount, load_expectations
from rag.ingest.parse import FILE_TOO_LARGE, NO_ARTICLES_FOUND, NO_TEXT_LAYER, IngestFailure
from rag.ingest.stages import (
    ARTICLE_COUNT_MISMATCH,
    CHUNK_FAILED,
    CONTENT_HASH_MISMATCH,
    DEFAULT_LAYOUTS,
    DOCUMENT_NOT_FOUND,
    EMBED_FAILED,
    EXPECTATION_MISSING,
    INDEX_FAILED,
    OBJECT_STORE_UNAVAILABLE,
    PARSE_ERROR,
    PERSIST_FAILED,
    READY_FAILED,
    REPLACEMENT_TARGET_INVALID,
    SEARCH_INDEX_UNAVAILABLE,
    TOKENIZE_FAILED,
    VERIFY_FAILED,
    EmbedCache,
    LayoutSpec,
    distinct_layouts,
    load_document,
    mark_candidate,
    run_chunk,
    run_cleanup,
    run_embed,
    run_fetch,
    run_index,
    run_parse,
    run_persist,
    run_ready,
    run_tokenize,
    run_verify,
)
from rag.ports import (
    LAYOUTS,
    PRODUCTION_COLLECTION,
    TOKENIZERS,
    CollectionName,
    Embedder,
    ObjectStore,
    SearchIndex,
    collection_name,
    parse_collection_name,
)

STAGES = (
    "fetch",
    "gate",
    "parse",
    "chunk",
    "tokenize",
    "embed",
    "persist",
    "index",
    "verify",
    "ready",
)

# The 2.3a percentages are frozen; do not derive them from len(STAGES).
_PROGRESS = {
    "fetch": 0,
    "gate": 12,
    "parse": 25,
    "chunk": 37,
    "tokenize": 50,
    "embed": 62,
    "persist": 75,
    "index": 87,
    "verify": 90,
    "ready": 100,
}

_GATE_CODES = frozenset({FILE_TOO_LARGE, NO_TEXT_LAYER})
_PARSE_CODES = frozenset({PARSE_ERROR, NO_ARTICLES_FOUND})
_FETCH_CODES = frozenset({CONTENT_HASH_MISMATCH, OBJECT_STORE_UNAVAILABLE, DOCUMENT_NOT_FOUND})
_VERIFY_CODES = frozenset(
    {EXPECTATION_MISSING, ARTICLE_COUNT_MISMATCH, SEARCH_INDEX_UNAVAILABLE, VERIFY_FAILED}
)
_READY_CODES = frozenset({READY_FAILED, REPLACEMENT_TARGET_INVALID})

_CLAIM = """
UPDATE public.ingest_jobs SET
    state = 'running',
    stage = 'fetch',
    heartbeat_at = now(),
    lease_expires_at = now() + make_interval(secs => %s),
    attempts = attempts + 1,
    updated_at = now()
WHERE job_id = (
    SELECT job_id FROM public.ingest_jobs
    WHERE state = 'queued' OR (state = 'running' AND lease_expires_at < now())
    ORDER BY created_at, job_id
    LIMIT 1
    FOR UPDATE SKIP LOCKED
)
RETURNING job_id, doc_id, attempts, test_questions, replaces_doc_id, succeeds_law_id,
          succeeds_expiry_date, detail
"""

_HEARTBEAT = """
UPDATE public.ingest_jobs
SET heartbeat_at = now(), lease_expires_at = now() + make_interval(secs => %s), updated_at = now()
WHERE job_id = %s AND state = 'running' AND attempts = %s
"""

_MARK_FIELDS = frozenset({"state", "stage", "failure_code", "detail", "progress"})

OpenDB = Callable[[str], AbstractContextManager[psycopg.Connection]]


# --------------------------------------------------------------------------- #
# Data
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class WorkerDeps:
    """The adapters and configuration one worker invocation uses (all injectable for tests)."""

    embedder: Embedder
    index: SearchIndex
    store: ObjectStore
    embed_cache: EmbedCache
    open_db: OpenDB = psycopg.connect
    layouts: tuple[LayoutSpec, ...] = DEFAULT_LAYOUTS
    index_target: str | None = None
    chunk_config: ChunkConfig = field(default_factory=load_chunk_config)
    ingest_config: IngestConfig = field(default_factory=load_ingest_config)
    models_config: EmbeddingConfig = field(default_factory=load_models_config)
    expectations: Mapping[str, ArticleCount] | None = None


@dataclass(frozen=True)
class Job:
    job_id: UUID
    doc_id: UUID
    attempts: int
    test_questions: list = field(default_factory=list)
    replaces_doc_id: UUID | None = None
    succeeds_law_id: str | None = None
    succeeds_expiry_date: date | None = None
    # ``ingest_jobs.detail`` as claimed. The crawler approve endpoint stores
    # ``{"source": "crawler", "candidate_id": ..., "expected_articles": n}``; stage progress
    # never writes ``detail`` (only the terminal failed mark does), and it is read here at claim
    # time, before any stage runs.
    detail: dict | None = None

    @property
    def expected_articles(self) -> int | None:
        """``expected_articles`` of a crawler job, or None (uploads, absent or invalid)."""
        value = self.detail.get("expected_articles") if isinstance(self.detail, dict) else None
        if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
            return value
        return None


# --------------------------------------------------------------------------- #
# Claim and heartbeat
# --------------------------------------------------------------------------- #
def claim_next(conn: psycopg.Connection, lease_seconds: int) -> Job | None:
    """Claim the oldest queued or stale-running row; commit before returning."""
    row = conn.execute(_CLAIM, (lease_seconds,)).fetchone()
    conn.commit()
    return Job(*row) if row is not None else None


class Heartbeat(threading.Thread):
    """Refresh the lease on its own connection so a stage's transaction cannot block it."""

    def __init__(
        self,
        open_db: OpenDB,
        dsn: str,
        job_id: UUID,
        heartbeat_seconds: float,
        lease_seconds: int,
        attempts: int,
    ) -> None:
        super().__init__(name=f"ingest-heartbeat-{job_id}", daemon=True)
        self._open_db = open_db
        self._dsn = dsn
        self._job_id = job_id
        self._period = float(heartbeat_seconds)
        self._lease = lease_seconds
        self._attempts = attempts
        self._stop_event = threading.Event()
        self.last_error: str | None = None

    def beat(self) -> None:
        """One short transaction; a failed beat is remembered, never fatal to the job."""
        try:
            with self._open_db(self._dsn) as conn:
                conn.execute(_HEARTBEAT, (self._lease, self._job_id, self._attempts))
                conn.commit()
        except Exception as exc:
            self.last_error = f"{type(exc).__name__}: {' '.join(str(exc).split())}"
            print(f"heartbeat: {self.last_error}", file=sys.stderr)

    def run(self) -> None:
        while not self._stop_event.wait(self._period):
            self.beat()

    def stop(self) -> None:
        self._stop_event.set()
        self.join(timeout=5.0)


# --------------------------------------------------------------------------- #
# Row writes
# --------------------------------------------------------------------------- #
def _progress(stage: str) -> int:
    """Percentage of completed stages before ``stage`` starts (explicit 10-entry table)."""
    try:
        return _PROGRESS[stage]
    except KeyError:
        raise ValueError(f"unknown ingest stage {stage!r}") from None


def _failure_stage(code: str, detail: Mapping[str, object] | None = None) -> str:
    if code == DOCUMENT_NOT_FOUND:
        stage = (detail or {}).get("stage")
        return stage if stage in ("fetch", "verify", "ready") else "fetch"
    if code in _GATE_CODES:
        return "gate"
    if code in _PARSE_CODES:
        return "parse"
    if code in _FETCH_CODES:
        return "fetch"
    if code == EMBED_FAILED:
        return "embed"
    if code == CHUNK_FAILED:
        return "chunk"
    if code == TOKENIZE_FAILED:
        return "tokenize"
    if code == PERSIST_FAILED:
        return "persist"
    if code == INDEX_FAILED:
        return "index"
    if code in _VERIFY_CODES:
        return "verify"
    if code in _READY_CODES:
        return "ready"
    raise ValueError(f"unknown ingest failure code {code!r}")


def _mark(
    conn: psycopg.Connection,
    job_id: UUID,
    fields: Mapping[str, object],
    attempts: int,
    events: Sequence[dict] = (),
    candidate_status: tuple[UUID, str] | tuple[UUID, str, str | None] | None = None,
) -> bool:
    """Update job fields (same-attempts row only) and commit; append new ``chunk_merge`` events.

    ``candidate_status=(doc_id, status)`` moves the crawl candidate of that document in the same
    transaction (a no-op for upload-sourced documents).
    """
    unknown = sorted(set(fields) - _MARK_FIELDS)
    if unknown:
        raise ValueError(f"unknown ingest_jobs field(s): {', '.join(unknown)}")
    assignments = [f"{name} = %s" for name in fields]
    assignments.append("updated_at = now()")
    sql = (
        "UPDATE public.ingest_jobs SET "
        + ", ".join(assignments)
        + " WHERE job_id = %s AND attempts = %s AND state = 'running'"
    )
    values = [*fields.values(), job_id, attempts]
    try:
        cur = conn.execute(sql, values)
        if cur.rowcount == 0:
            conn.rollback()
            return False
        for payload in events:
            conn.execute(
                "INSERT INTO public.doc_events (doc_id, event_type, actor, payload) "
                "SELECT %s, 'chunk_merge', 'system', %s "
                "WHERE NOT EXISTS (SELECT 1 FROM public.doc_events "
                "WHERE doc_id = %s AND event_type = 'chunk_merge' AND payload->>'chunk_id' = %s)",
                (
                    UUID(payload["doc_id"]),
                    Jsonb(payload),
                    UUID(payload["doc_id"]),
                    payload["chunk_id"],
                ),
            )
        if candidate_status is not None:
            mark_candidate(conn, *candidate_status)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    return True


# --------------------------------------------------------------------------- #
# Job execution
# --------------------------------------------------------------------------- #
def run_job(
    job: Job,
    dsn: str,
    deps: WorkerDeps,
    target: str,
    app_env: str,
) -> None:
    """Run every stage once, from ``fetch`` to ``ready``, recording done/failed on the row.

    Unexpected exceptions (database, index or store infrastructure) are not turned into a
    failed job: cleanup runs best-effort, then the error propagates to the entrypoint, which
    exits non-zero and leaves the row running until the lease expires and another worker
    reclaims it. A handled failure cleans up BEFORE the terminal mark, so a crash mid-cleanup
    leaves a reclaimable row instead of a failed row with orphaned data.
    """
    expectations = deps.expectations
    if expectations is None:
        # Resolved before the heartbeat starts so a bad artifact cannot leak a live thread.
        expectations = load_expectations()
    heartbeat = Heartbeat(
        deps.open_db,
        dsn,
        job.job_id,
        deps.ingest_config.heartbeat_seconds,
        deps.ingest_config.lease_seconds,
        job.attempts,
    )
    heartbeat.start()
    layouts = distinct_layouts(deps.layouts)
    try:
        with deps.open_db(dsn) as conn:
            _mark(conn, job.job_id, {"stage": "fetch", "progress": _progress("fetch")}, job.attempts)
            document = load_document(conn, job.doc_id)
            data = run_fetch(deps.store, document)
            parsed = run_parse(conn, job.doc_id, data, document.source_kind)
            _mark(conn, job.job_id, {"stage": "gate", "progress": _progress("gate")}, job.attempts)
            _mark(conn, job.job_id, {"stage": "parse", "progress": _progress("parse")}, job.attempts)
            chunks_by_layout = run_chunk(document, parsed.index, layouts, deps.chunk_config)
            _mark(conn, job.job_id, {"stage": "chunk", "progress": _progress("chunk")}, job.attempts)
            terms = run_tokenize(conn, chunks_by_layout, deps.layouts)
            _mark(
                conn, job.job_id, {"stage": "tokenize", "progress": _progress("tokenize")}, job.attempts
            )
            chunks = [piece for layout in layouts for piece in chunks_by_layout[layout]]
            dense = run_embed(
                chunks, deps.embedder, deps.embed_cache, deps.models_config.batch_size
            )
            _mark(conn, job.job_id, {"stage": "embed", "progress": _progress("embed")}, job.attempts)
            run_persist(conn, chunks, terms, dense)
            _mark(conn, job.job_id, {"stage": "persist", "progress": _progress("persist")}, job.attempts)
            entry = parse_collection_name(target, app_env)
            target_chunks = [piece for piece in chunks if piece.layout == entry.layout]
            target_ids = {piece.chunk_id for piece in target_chunks}
            target_terms = [
                row
                for row in terms
                if row.tokenizer == entry.tokenizer and row.chunk_id in target_ids
            ]
            run_index(
                conn,
                deps.index,
                target,
                app_env,
                document,
                target_chunks,
                target_terms,
                dense,
                deps.embedder.dimension,
            )
            _mark(conn, job.job_id, {"stage": "index", "progress": _progress("index")}, job.attempts)
            _mark(conn, job.job_id, {"stage": "verify", "progress": _progress("verify")}, job.attempts)
            run_verify(
                conn,
                deps.index,
                deps.embedder,
                deps.embed_cache,
                target,
                document,
                parsed.index,
                expectations,
                job.test_questions,
                succeeds_law_id=job.succeeds_law_id,
                succeeds_expiry_date=job.succeeds_expiry_date,
                query_prefix=deps.models_config.query_prefix,
                expected_articles=job.expected_articles,
            )
            run_ready(
                conn,
                deps.index,
                target,
                document,
                replaces_doc_id=job.replaces_doc_id,
                succeeds_law_id=job.succeeds_law_id,
                succeeds_expiry_date=job.succeeds_expiry_date,
            )
            events = [
                {
                    "doc_id": str(document.doc_id),
                    "layout": piece.layout,
                    "chunk_id": str(piece.chunk_id),
                    "merge_record": piece.merge_record,
                }
                for piece in chunks
                if piece.merge_record is not None
            ]
            _mark(
                conn,
                job.job_id,
                {"state": "done", "stage": "ready", "progress": 100},
                job.attempts,
                events,
                (job.doc_id, "ingested"),
            )
    except IngestFailure as failure:
        run_cleanup(
            deps.open_db, dsn, job.job_id, job.attempts, deps.index, deps.store, target,
            failure_code=failure.failure_code,
        )
        with deps.open_db(dsn) as conn:
            _mark(
                conn,
                job.job_id,
                {
                    "state": "failed",
                    "stage": _failure_stage(failure.failure_code, failure.detail),
                    "failure_code": failure.failure_code,
                    "detail": Jsonb({"reason": failure.reason, **failure.detail}),
                },
                job.attempts,
                candidate_status=(job.doc_id, "failed", failure.failure_code),
            )
    except Exception:
        run_cleanup(
            deps.open_db, dsn, job.job_id, job.attempts, deps.index, deps.store, target
        )
        raise
    finally:
        heartbeat.stop()


# --------------------------------------------------------------------------- #
# Entrypoint
# --------------------------------------------------------------------------- #
def _production_collection(app_env: str) -> str:
    if app_env == "prod":
        return PRODUCTION_COLLECTION
    return collection_name(app_env, "article_bc", "word")


def _validate_layouts(layouts: Sequence[LayoutSpec], entry: CollectionName) -> None:
    seen: set[LayoutSpec] = set()
    for layout, tokenizer in layouts:
        if layout not in LAYOUTS:
            raise ValueError(
                f"unknown layout {layout!r}; expected one of {', '.join(LAYOUTS)}"
            )
        if tokenizer not in TOKENIZERS:
            raise ValueError(
                f"unknown tokenizer {tokenizer!r}; expected one of {', '.join(TOKENIZERS)}"
            )
        if (layout, tokenizer) in seen:
            raise ValueError(
                f"duplicate layout/tokenizer pair ({layout!r}, {tokenizer!r}) in the layout list"
            )
        seen.add((layout, tokenizer))
    if entry.layout not in distinct_layouts(layouts):
        raise ValueError(
            f"index target layout {entry.layout!r} is not in the layout list"
        )
    if (entry.layout, entry.tokenizer) not in set(layouts):
        raise ValueError(
            f"index target tokenizer {entry.tokenizer!r} is not in the layout list "
            f"for layout {entry.layout!r}"
        )


def _build(
    factory: Callable[[Mapping[str, str]], WorkerDeps] | None, source: Mapping[str, str]
) -> WorkerDeps:
    if factory is None:
        raise RuntimeError("no deps factory; run `python -m app.ingest_deps` or inject WorkerDeps")  # noqa: E501
    return factory(source)


def main(
    argv: Sequence[str] | None = None,
    environ: Mapping[str, str] | None = None,
    deps: WorkerDeps | None = None,
    deps_factory: Callable[[Mapping[str, str]], WorkerDeps] | None = None,
) -> int:
    """Claim and run at most one row; 0 also covers an empty queue."""
    parser = argparse.ArgumentParser(
        prog="python -m rag.ingest.worker",
        description="Claim one queued ingest job and run the ingest stages.",
    )
    parser.parse_args(argv)
    env = os.environ if environ is None else environ
    dsn = env.get("DATABASE_URL")
    if not dsn:
        print("DATABASE_URL is not set", file=sys.stderr)
        return 1
    try:
        settings = load_settings(env)
        active = deps if deps is not None else _build(deps_factory, env)
        target = active.index_target or _production_collection(settings.app_env)
        settings.validate_collection(target)
        entry = parse_collection_name(target, settings.app_env)
        _validate_layouts(active.layouts, entry)
        if active.expectations is None:
            active = replace(active, expectations=load_expectations())
    except Exception as exc:
        print(f"worker: {type(exc).__name__}: {' '.join(str(exc).split())}", file=sys.stderr)
        return 1
    try:
        with active.open_db(dsn) as conn:
            job = claim_next(conn, active.ingest_config.lease_seconds)
        if job is None:
            return 0
        run_job(job, dsn, active, target, settings.app_env)
    except Exception as exc:
        print(f"worker: {type(exc).__name__}: {' '.join(str(exc).split())}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
