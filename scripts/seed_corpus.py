#!/usr/bin/env python3
"""Seed the 49-document corpus into Supabase and Qdrant through the ingest stages.

    uv run --project api python scripts/seed_corpus.py --pdf-dir work/raw/pdfs
        [--manifest corpus/manifest.csv] [--cache-file corpus/cache/embed_cache.json]
        [--report reports/seed_corpus.md]

Reads the promoted ``corpus/manifest.csv``, preflights it before any write (header, 22 cells
per row, required fields, ISO dates, the 13 domains, unique normalized ``law_id`` and file,
readable PDFs, and an exact ``law_id`` <-> frozen-expectations cross-check), seeds the 13
domains idempotently, then ingests every PDF in-process through ``worker.run_job`` with
``SEED_LAYOUTS`` (the ``(layout, tokenizer)`` chunk sets, one per seed pair; only
``live__article_bc__word`` is indexed). Afterwards it recomputes ``avgdl`` for the ``live``
``corpus_versions`` rows and writes ``reports/seed_corpus.md``.

Re-runs converge: a ``ready`` document is skipped, a ``processing`` document resumes its
job (its stale lease is force-expired first), a missing document is re-inserted, and the
embedding-config-keyed cache on disk keeps re-embeds at zero.

Exit codes: 0 done, 1 one or more documents failed or the avgdl post-pass found fewer
than the ``SEED_LAYOUTS`` ``(layout, tokenizer)`` pairs, 2 invalid input or precondition, 4 unavailable
before any write (adapter construction, database connection, or the single-text embed
probe). An embeddings/network outage while a document is running fails that document
after its cleanup (exit 1), not the whole run with exit 4. Errors: one stderr line
``seed_corpus: <code>: <message>``.

Environment: DATABASE_URL, QDRANT_URL, QDRANT_API_KEY (optional), SUPABASE_URL,
SUPABASE_SERVICE_ROLE_KEY, STORAGE_BUCKET (default rag-corpus-store), the embedding provider's key from
models.yaml (DEEPINFRA_API_KEY for deepinfra, OPENAI_API_KEY for openai; OPENAI_BASE_URL
optional for openai), APP_ENV=prod.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import os
import re
import subprocess
import sys
import unicodedata
from collections.abc import Callable, Mapping
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))

import psycopg  # noqa: E402
import pymupdf  # noqa: E402

from adapters import registry  # noqa: E402
from adapters.object_store.supabase import connect as connect_store  # noqa: E402
from adapters.search_index.qdrant import QdrantIndex, connect as connect_qdrant  # noqa: E402
from config.ingest import IngestConfig, load_ingest_config  # noqa: E402
from config.models import EmbeddingConfig, load_models_config  # noqa: E402
from rag.domains import DOMAIN_LABELS  # noqa: E402
from rag.ingest import worker  # noqa: E402
from rag.ingest.chunk import ChunkConfig, load_chunk_config  # noqa: E402
from rag.ingest.expectations import ArticleCount, load_expectations  # noqa: E402
from rag.ingest.stages import SEED_LAYOUTS, EmbedCache  # noqa: E402
from rag.ports import (  # noqa: E402
    PRODUCTION_COLLECTION,
    EmbedderUnavailable,
    ObjectStoreUnavailable,
    SearchIndexUnavailable,
    parse_collection_name,
)

SCRIPT = "seed_corpus"
ROOT = Path(__file__).resolve().parents[1]
OPERATOR_EMAIL = "operator@rag.local"
DEFAULT_MANIFEST = ROOT / "corpus" / "manifest.csv"
DEFAULT_CACHE = ROOT / "corpus" / "cache" / "embed_cache.json"
DEFAULT_REPORT = ROOT / "reports" / "seed_corpus.md"
APP_ENV = "prod"
_PROBE_TEXT = "seed_corpus availability probe"

# The manifest's 22 columns, in order. Only the columns in _READ_COLUMNS are ever read:
# ``role`` and ``effective_status`` are kept in the file but deliberately not consumed.
COLUMNS = (
    "file",
    "law_id",
    "title_vi",
    "doc_type",
    "role",
    "issued_date",
    "effective_date",
    "source_url",
    "downloaded_at",
    "pages",
    "has_text_layer",
    "n_table_pages",
    "notes",
    "url_kind",
    "scan_risk",
    "table_note",
    "amended_by",
    "est_pages",
    "domain",
    "effective_status",
    "expiry_date",
    "replaced_by",
)
_READ_COLUMNS = (
    "file",
    "law_id",
    "title_vi",
    "doc_type",
    "issued_date",
    "effective_date",
    "domain",
    "expiry_date",
    "replaced_by",
)

DOMAINS = tuple(value for value, _label in DOMAIN_LABELS)

# The six scanned documents; they pass the text-layer gate with their existing layer.
SCANNED_FILES = (
    "guid_53-2022",
    "guid_105-2021",
    "guid_75-2022",
    "guid_326-2016",
    "dist_74-2024",
    "dist_28-2026",
)

_LAW_ID_LOOKALIKES = str.maketrans({"Ð": "Đ", "ð": "đ"})

_SEED_CLAIM = """
UPDATE public.ingest_jobs SET
    state = 'running',
    stage = 'fetch',
    heartbeat_at = now(),
    lease_expires_at = now() + make_interval(secs => %s),
    attempts = attempts + 1,
    updated_at = now()
WHERE job_id = %s AND (state = 'queued' OR (state = 'running' AND lease_expires_at < now()))
RETURNING job_id, doc_id, attempts, test_questions, replaces_doc_id, succeeds_law_id,
          succeeds_expiry_date
"""


# --------------------------------------------------------------------------- #
# Errors
# --------------------------------------------------------------------------- #
class SeedError(Exception):
    """A preflight/input/precondition failure that exits with ``exit_code`` (default 2)."""

    def __init__(self, code: str, message: str, exit_code: int = 2) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.exit_code = exit_code


def _describe(exc: BaseException) -> str:
    message = " ".join(str(exc).split())
    return f"{type(exc).__name__}: {message}" if message else type(exc).__name__


def _classify(exc: BaseException) -> tuple[int, str, str]:
    """Map an exception to ``(exit_code, code, message)``."""
    if isinstance(exc, SeedError):
        return exc.exit_code, exc.code, exc.message
    if isinstance(exc, EmbedderUnavailable):
        return 4, exc.code, _describe(exc)
    if isinstance(exc, SearchIndexUnavailable):
        return 4, exc.code, _describe(exc)
    if isinstance(exc, ObjectStoreUnavailable):
        return 4, exc.code, _describe(exc)
    if isinstance(exc, psycopg.OperationalError):
        return 4, "database_unavailable", _describe(exc)
    return 4, "internal_error", _describe(exc)


# --------------------------------------------------------------------------- #
# Input
# --------------------------------------------------------------------------- #
def _norm_law_id(value: str) -> str:
    """Canonical document number, mirroring the frozen tooling (NFC, no whitespace, upper)."""
    text = unicodedata.normalize("NFC", str(value)).translate(_LAW_ID_LOOKALIKES)
    text = text.replace(" ", " ").replace("​", "")
    return re.sub(r"\s+", "", text.strip().upper())


@dataclass(frozen=True)
class SeedRow:
    """One manifest row's product-relevant metadata plus its resolved PDF path."""

    file: str
    law_id: str
    title_vi: str
    doc_type: str
    issued_date: date
    effective_date: date
    domain: str
    expiry_date: date | None
    replaced_by: str | None
    pdf_path: Path


def _parse_date(value: str, column: str, line: int) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise SeedError(
            "manifest_date",
            f"manifest row {line}: {column} must be an ISO date, got {value!r}",
        ) from exc


def _check_pdf(path: Path, line: int) -> None:
    if not path.is_file():
        raise SeedError("pdf_missing", f"manifest row {line}: PDF not found: {path}")
    try:
        document = pymupdf.open(path)
        try:
            # A lazy page tree can raise here, not only in open().
            page_count = document.page_count
        finally:
            document.close()
    except Exception as exc:  # pymupdf raises its own exception types
        raise SeedError(
            "pdf_unreadable", f"manifest row {line}: cannot read PDF {path}: {exc}"
        ) from exc
    if page_count <= 0:
        raise SeedError("pdf_empty", f"manifest row {line}: PDF has no pages: {path}")


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def preflight(
    manifest_path: str | Path,
    pdf_dir: str | Path,
    expectations: Mapping[str, ArticleCount] | None = None,
) -> tuple[list[SeedRow], dict[str, ArticleCount]]:
    """Validate the manifest and PDFs; raise :class:`SeedError` before any write.

    Returns the rows in manifest order and the expectations mapping re-keyed by normalized
    ``law_id`` so ``run_verify`` finds every document.
    """
    if expectations is None:
        try:
            expectations = load_expectations()
        except ValueError as exc:
            raise SeedError("expectations_invalid", str(exc)) from exc
    normalized_expectations: dict[str, ArticleCount] = {}
    for key, count in expectations.items():
        normalized_key = _norm_law_id(key)
        if not normalized_key:
            raise SeedError("expectations_law_id", f"expectations row has an empty law_id: {key!r}")
        if normalized_key in normalized_expectations:
            raise SeedError(
                "expectations_duplicate",
                f"two expectations rows normalize to law_id {normalized_key!r}",
            )
        normalized_expectations[normalized_key] = count

    path = Path(manifest_path)
    if not path.is_file():
        raise SeedError("manifest_missing", f"manifest not found: {path}")
    directory = Path(pdf_dir)
    if not directory.is_dir():
        raise SeedError("pdf_dir_missing", f"PDF directory not found: {directory}")
    try:
        with open(path, newline="", encoding="utf-8-sig") as handle:
            reader = csv.reader(handle)
            header = next(reader, None)
            if header is None:
                raise SeedError("manifest_empty", f"manifest is empty: {path}")
            if tuple(header) != COLUMNS:
                raise SeedError(
                    "manifest_header",
                    f"manifest header {header!r}; expected {list(COLUMNS)!r}",
                )
            raw_rows = list(reader)
    except csv.Error as exc:
        raise SeedError("manifest_invalid", f"cannot parse manifest {path}: {exc}") from exc
    except (OSError, UnicodeDecodeError) as exc:
        raise SeedError("manifest_unreadable", f"cannot read manifest {path}: {exc}") from exc
    if not raw_rows:
        raise SeedError("manifest_empty", f"manifest has no data rows: {path}")

    index = {name: position for position, name in enumerate(COLUMNS)}
    rows: list[SeedRow] = []
    law_ids: dict[str, str] = {}
    files: dict[str, int] = {}
    hashes: dict[str, int] = {}
    for line, raw in enumerate(raw_rows, start=2):
        if len(raw) != len(COLUMNS):
            raise SeedError(
                "manifest_columns",
                f"manifest row {line}: expected {len(COLUMNS)} columns, got {len(raw)}",
            )
        values = {name: raw[index[name]].strip() for name in _READ_COLUMNS}
        if not values["file"]:
            raise SeedError("manifest_field", f"manifest row {line}: empty file")
        if Path(values["file"]).name != values["file"]:
            raise SeedError(
                "manifest_file_path",
                f"manifest row {line}: file {values['file']!r} must be a bare filename "
                "inside --pdf-dir",
            )
        if not values["law_id"]:
            raise SeedError("manifest_field", f"manifest row {line}: empty law_id")
        for column in ("title_vi", "doc_type", "domain"):
            if not values[column]:
                raise SeedError(
                    "manifest_field", f"manifest row {line}: empty {column}"
                )
        law_id = _norm_law_id(values["law_id"])
        if not law_id:
            raise SeedError("manifest_field", f"manifest row {line}: empty law_id")
        issued_date = _parse_date(values["issued_date"], "issued_date", line)
        effective_date = _parse_date(values["effective_date"], "effective_date", line)
        expiry_date = (
            _parse_date(values["expiry_date"], "expiry_date", line)
            if values["expiry_date"]
            else None
        )
        if expiry_date is not None and expiry_date < effective_date:
            raise SeedError(
                "manifest_date",
                f"manifest row {line}: expiry_date {expiry_date} is before effective_date "
                f"{effective_date}",
            )
        if values["domain"] not in DOMAINS:
            raise SeedError(
                "manifest_domain",
                f"manifest row {line}: domain {values['domain']!r} is not one of "
                f"{', '.join(DOMAINS)}",
            )
        if law_id in law_ids:
            raise SeedError(
                "duplicate_law_id",
                f"manifest rows {files[law_ids[law_id]]} and {line} both normalize to "
                f"law_id {law_id!r}",
            )
        if values["file"] in files:
            raise SeedError(
                "duplicate_file",
                f"manifest rows {files[values['file']]} and {line} repeat file "
                f"{values['file']!r}",
            )
        pdf_path = directory / values["file"]
        _check_pdf(pdf_path, line)
        digest = _file_sha256(pdf_path)
        if digest in hashes:
            raise SeedError(
                "duplicate_content",
                f"manifest rows {hashes[digest]} and {line} point at PDFs with identical "
                "content; the documents content_hash index would reject the second",
            )
        hashes[digest] = line
        law_ids[law_id] = values["file"]
        files[values["file"]] = line
        rows.append(
            SeedRow(
                file=values["file"],
                law_id=law_id,
                title_vi=values["title_vi"],
                doc_type=values["doc_type"],
                issued_date=issued_date,
                effective_date=effective_date,
                domain=values["domain"],
                expiry_date=expiry_date,
                replaced_by=values["replaced_by"] or None,
                pdf_path=pdf_path,
            )
        )

    manifest_ids = set(law_ids)
    expectation_ids = set(normalized_expectations)
    missing = sorted(manifest_ids - expectation_ids)
    extra = sorted(expectation_ids - manifest_ids)
    if missing or extra:
        details = []
        if missing:
            details.append(f"missing from expectations: {', '.join(missing)}")
        if extra:
            details.append(f"not in the manifest: {', '.join(extra)}")
        raise SeedError(
            "expectations_mismatch",
            "manifest and expectations law_ids differ (" + "; ".join(details) + ")",
        )
    return rows, normalized_expectations


def _require_env(env: Mapping[str, str], name: str) -> str:
    value = (env.get(name) or "").strip()
    if not value:
        raise SeedError("missing_env", f"{name} is not set")
    return value


_EMBEDDING_KEY_VARS = {"deepinfra": "DEEPINFRA_API_KEY", "openai": "OPENAI_API_KEY"}


def _check_env(env: Mapping[str, str]) -> dict[str, object]:
    if (env.get("APP_ENV") or "").strip().lower() != APP_ENV:
        raise SeedError(
            "app_env",
            f"APP_ENV must be {APP_ENV!r} so the seed may write {PRODUCTION_COLLECTION}",
        )
    return {
        "dsn": _require_env(env, "DATABASE_URL"),
        "qdrant_url": _require_env(env, "QDRANT_URL"),
        "qdrant_key": (env.get("QDRANT_API_KEY") or "").strip() or None,
        "supabase_url": _require_env(env, "SUPABASE_URL"),
        "service_key": _require_env(env, "SUPABASE_SERVICE_ROLE_KEY"),
        "bucket": (env.get("STORAGE_BUCKET") or "").strip() or "rag-corpus-store",
        "embedder_key": _require_env(
            env, _EMBEDDING_KEY_VARS.get(load_models_config().provider, "OPENAI_API_KEY")
        ),
    }


# --------------------------------------------------------------------------- #
# Database writes
# --------------------------------------------------------------------------- #
def _check_existing_law_ids(conn: psycopg.Connection, rows: list[SeedRow]) -> None:
    """Refuse a row that reuses a ready ``law_id`` under another source file."""
    ready = {
        law_id: source_file
        for law_id, source_file in conn.execute(
            "SELECT law_id, source_file FROM public.documents "
            "WHERE status = 'ready' AND deleted_at IS NULL"
        ).fetchall()
    }
    conn.commit()
    for row in rows:
        other = ready.get(row.law_id)
        if other is not None and other != row.file:
            raise SeedError(
                "law_id_conflict",
                f"law_id {row.law_id!r} is already ready as {other!r}; manifest row "
                f"{row.file!r} would violate the unique ready law_id",
            )


def seed_domains(conn: psycopg.Connection) -> None:
    """Insert the 14 domain names; a re-run inserts nothing and raises nothing."""
    conn.cursor().executemany(
        "INSERT INTO public.domains (name) VALUES (%s) ON CONFLICT (name) DO NOTHING",
        [(name,) for name in DOMAINS],
    )
    conn.commit()


@dataclass(frozen=True)
class DocOutcome:
    """What happened to one manifest row in this run."""

    row: SeedRow
    status: str  # "skipped" (already ready) | "done" | "failed"
    doc_id: UUID | None = None
    detail: str | None = None


def _find_document(conn: psycopg.Connection, source_file: str) -> tuple[UUID, str] | None:
    row = conn.execute(
        "SELECT doc_id, status FROM public.documents "
        "WHERE source_file = %s AND deleted_at IS NULL "
        "ORDER BY uploaded_at DESC, doc_id DESC LIMIT 1",
        (source_file,),
    ).fetchone()
    conn.commit()
    return (row[0], row[1]) if row is not None else None


def _insert_document(conn: psycopg.Connection, row: SeedRow, content_hash: str) -> UUID:
    doc_id = uuid4()
    conn.execute(
        "INSERT INTO public.documents (doc_id, law_id, source_file, title_vi, domain, "
        "doc_type, issued_date, effective_date, expiry_date, replaced_by, content_hash, "
        "status, uploaded_by) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'processing', %s)",
        (
            doc_id,
            row.law_id,
            row.file,
            row.title_vi,
            row.domain,
            row.doc_type,
            row.issued_date,
            row.effective_date,
            row.expiry_date,
            row.replaced_by,
            content_hash,
            OPERATOR_EMAIL,
        ),
    )
    conn.commit()
    return doc_id


def _ensure_job(conn: psycopg.Connection, doc_id: UUID) -> UUID:
    row = conn.execute(
        "SELECT job_id FROM public.ingest_jobs "
        "WHERE doc_id = %s AND state IN ('queued', 'running') "
        "ORDER BY created_at DESC, job_id DESC LIMIT 1",
        (doc_id,),
    ).fetchone()
    if row is not None:
        conn.commit()
        return row[0]
    job_id = uuid4()
    conn.execute(
        "INSERT INTO public.ingest_jobs (job_id, doc_id, state) VALUES (%s, %s, 'queued')",
        (job_id, doc_id),
    )
    conn.commit()
    return job_id


def _claim_job(conn: psycopg.Connection, job_id: UUID, lease_seconds: int) -> worker.Job | None:
    """Force-expire this job's stale lease, then write the worker's claim shape and read it."""
    conn.execute(
        "UPDATE public.ingest_jobs SET lease_expires_at = now() - interval '1 second' "
        "WHERE job_id = %s AND state = 'running'",
        (job_id,),
    )
    row = conn.execute(_SEED_CLAIM, (lease_seconds, job_id)).fetchone()
    conn.commit()
    return worker.Job(*row) if row is not None else None


def _job_state(conn: psycopg.Connection, job_id: UUID) -> tuple[str, str | None, object]:
    row = conn.execute(
        "SELECT state, failure_code, detail FROM public.ingest_jobs WHERE job_id = %s",
        (job_id,),
    ).fetchone()
    conn.commit()
    if row is None:
        return "missing", None, None
    return row[0], row[1], row[2]


def _failure_note(state: str, code: str | None, detail: object) -> str:
    note = code or state
    if isinstance(detail, dict) and detail.get("reason"):
        note = f"{note}: {detail['reason']}"
    return note


def _seed_one(
    conn: psycopg.Connection,
    dsn: str,
    deps: worker.WorkerDeps,
    row: SeedRow,
) -> DocOutcome:
    existing = _find_document(conn, row.file)
    if existing is not None and existing[1] == "ready":
        return DocOutcome(row=row, status="skipped", doc_id=existing[0])
    if existing is not None and existing[1] != "processing":
        return DocOutcome(
            row=row,
            status="failed",
            doc_id=existing[0],
            detail=f"existing document status is {existing[1]!r}",
        )

    pdf_bytes = row.pdf_path.read_bytes()
    if existing is None:
        doc_id = _insert_document(conn, row, hashlib.sha256(pdf_bytes).hexdigest())
    else:
        doc_id = existing[0]
    deps.store.put(f"documents/{doc_id}.pdf", pdf_bytes)

    job_id = _ensure_job(conn, doc_id)
    job = _claim_job(conn, job_id, deps.ingest_config.lease_seconds)
    if job is None:
        return DocOutcome(
            row=row,
            status="failed",
            doc_id=doc_id,
            detail=f"job {job_id} is not claimable (state is neither queued nor stale-running)",
        )
    worker.run_job(job, dsn, deps, PRODUCTION_COLLECTION, APP_ENV)
    state, code, detail = _job_state(conn, job_id)
    if state == "done":
        return DocOutcome(row=row, status="done", doc_id=doc_id)
    return DocOutcome(
        row=row,
        status="failed",
        doc_id=doc_id,
        detail=_failure_note(state, code, detail),
    )


def _seed_all(
    conn: psycopg.Connection,
    dsn: str,
    deps: worker.WorkerDeps,
    rows: list[SeedRow],
    cache: EmbedCache,
    cache_file: str | Path,
    models: EmbeddingConfig,
) -> list[DocOutcome]:
    outcomes: list[DocOutcome] = []
    for row in rows:
        outcome: DocOutcome | None = None
        try:
            outcome = _seed_one(conn, dsn, deps, row)
        finally:
            # Persist new vectors even when the document (or an infrastructure call) failed;
            # a skipped document adds none, so it does not rewrite the cache.
            if outcome is None or outcome.status != "skipped":
                cache.save(
                    cache_file,
                    provider=models.provider,
                    model=models.model,
                    dimension=models.dimension,
                )
        outcomes.append(outcome)
    return outcomes


def _avgdl(conn: psycopg.Connection, layout: str, tokenizer: str) -> float | None:
    row = conn.execute(
        "SELECT avg(t.dl) FROM public.chunk_terms t "
        "JOIN public.chunks c ON c.chunk_id = t.chunk_id "
        "JOIN public.documents d ON d.doc_id = c.doc_id "
        "WHERE c.layout = %s AND t.tokenizer = %s "
        "AND d.status = 'ready' AND d.deleted_at IS NULL",
        (layout, tokenizer),
    ).fetchone()
    conn.commit()
    value = row[0] if row else None
    return float(value) if value is not None else None


def update_avgdl(conn: psycopg.Connection) -> dict[tuple[str, str], float]:
    """Write one ``live`` corpus_versions row per built pair with the true mean ``dl``.

    ``run_index`` only fills avgdl while it is 0 and only for the indexed target, so after
    ingestion the target row holds a partial value and the other three rows are missing.
    This upsert overwrites avgdl unconditionally (bypassing the fill-once guard) and is
    idempotent on a re-run.
    """
    values: dict[tuple[str, str], float] = {}
    for layout, tokenizer in SEED_LAYOUTS:
        avgdl = _avgdl(conn, layout, tokenizer)
        if avgdl is None:
            continue
        conn.execute(
            "INSERT INTO public.corpus_versions (name, layout, tokenizer, k1, b, avgdl) "
            "VALUES ('live', %s, %s, 1.2, 0.75, %s) "
            "ON CONFLICT (name, layout, tokenizer) DO UPDATE SET "
            "avgdl = EXCLUDED.avgdl, k1 = EXCLUDED.k1, b = EXCLUDED.b",
            (layout, tokenizer, avgdl),
        )
        values[(layout, tokenizer)] = avgdl
    conn.commit()
    return values


def _article_check(conn: psycopg.Connection, doc_id: UUID | None) -> dict | None:
    if doc_id is None:
        return None
    row = conn.execute(
        "SELECT payload FROM public.doc_events "
        "WHERE doc_id = %s AND event_type = 'article_count_check' "
        "ORDER BY event_id DESC LIMIT 1",
        (doc_id,),
    ).fetchone()
    conn.commit()
    return row[0] if row is not None else None


# --------------------------------------------------------------------------- #
# Report
# --------------------------------------------------------------------------- #
def _git_commit() -> str:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    return result.stdout.strip() if result.returncode == 0 else "unknown"


def _render_report(
    *,
    manifest_path: str | Path,
    pdf_dir: str | Path,
    models: EmbeddingConfig,
    outcomes: list[DocOutcome],
    checks: Mapping[str, dict | None],
    expectations: Mapping[str, ArticleCount],
    avgdl: Mapping[tuple[str, str], float],
    generated_at: datetime,
) -> str:
    ready = sum(1 for outcome in outcomes if outcome.status in ("done", "skipped"))
    failed = sum(1 for outcome in outcomes if outcome.status == "failed")
    actual_total = sum(
        int(checks[outcome.row.file]["actual"])
        for outcome in outcomes
        if checks.get(outcome.row.file) is not None
        and "actual" in checks[outcome.row.file]
    )
    expected_total = sum(count.expected for count in expectations.values())
    with_counts = sum(1 for outcome in outcomes if checks.get(outcome.row.file) is not None)

    lines = [
        "# Seed corpus report",
        "",
        f"- Generated (UTC): {generated_at.strftime('%Y-%m-%dT%H:%M:%SZ')}",
        f"- Actor: `{OPERATOR_EMAIL}`",
        f"- Manifest: `{manifest_path}`",
        f"- PDF directory: `{pdf_dir}`",
        f"- Indexed collection: `{PRODUCTION_COLLECTION}`",
        f"- Embedder: `{models.provider}` / `{models.model}` / {models.dimension} dimensions",
        f"- Documents in the manifest: {len(outcomes)}",
        f"- Documents ready: {ready}",
        f"- Documents failed: {failed}",
        f"- Domains seeded: {len(DOMAINS)} (13 legal domains + `khac`)",
        f"- Article counts (actual / expected): {actual_total:,} / {expected_total:,} "
        f"across {with_counts}/{len(outcomes)} documents with an article-count check",
        "",
        "## Article-count exceptions",
        "",
        "Read from the frozen `corpus/expectations/article_counts.csv`.",
        "",
        "| law_id | actual | expected | exception_reason |",
        "|---|---|---|---|",
    ]
    exceptions = sorted(
        (law_id, count)
        for law_id, count in expectations.items()
        if count.exception_reason is not None
    )
    if exceptions:
        for law_id, count in exceptions:
            lines.append(
                f"| `{law_id}` | {count.actual} | {count.expected} | {count.exception_reason} |"
            )
    else:
        lines.append("| - | - | - | none |")

    lines += [
        "",
        "## Documents",
        "",
        "| # | source_file | law_id | domain | status | actual | expected | note |",
        "|---|---|---|---|---|---|---|---|",
    ]
    status_label = {"done": "ready", "skipped": "ready (skipped)", "failed": "failed"}
    for number, outcome in enumerate(outcomes, start=1):
        payload = checks.get(outcome.row.file)
        actual = payload.get("actual") if payload is not None else None
        count = expectations.get(outcome.row.law_id)
        expected = count.expected if count is not None else None
        note = outcome.detail or ("already ready; skipped" if outcome.status == "skipped" else "")
        lines.append(
            f"| {number} | `{outcome.row.file}` | `{outcome.row.law_id}` | "
            f"{outcome.row.domain} | {status_label.get(outcome.status, outcome.status)} | "
            f"{actual if actual is not None else '-'} | "
            f"{expected if expected is not None else '-'} | {note} |"
        )

    by_file = {outcome.row.file: outcome for outcome in outcomes}
    scanned_rows: list[str] = []
    all_scanned_pass = True
    for prefix in SCANNED_FILES:
        match = next(
            (outcome for name, outcome in by_file.items() if name.startswith(prefix)), None
        )
        if match is None:
            scanned_rows.append(f"| `{prefix}...` | not in manifest | false |")
            all_scanned_pass = False
            continue
        gate = "pass" if match.status in ("done", "skipped") else "failed"
        all_scanned_pass = all_scanned_pass and gate == "pass"
        scanned_rows.append(f"| `{match.row.file}` | {gate} | false |")
    scanned_summary = (
        "No OCR is implemented; all six documents pass the text-layer gate with their "
        "existing layer, so `ocr_used=false`."
        if all_scanned_pass
        else "No OCR is implemented; `ocr_used=false` for every scanned document. See the "
        "status column for a scanned document that failed or is missing."
    )
    lines += [
        "",
        "## Scanned documents",
        "",
        scanned_summary,
        "",
        "| source_file | status | ocr_used |",
        "|---|---|---|",
        *scanned_rows,
    ]

    lines += [
        "",
        "## avgdl (live corpus_versions)",
        "",
        "| layout | tokenizer | avgdl |",
        "|---|---|---|",
    ]
    for layout, tokenizer in SEED_LAYOUTS:
        value = avgdl.get((layout, tokenizer))
        lines.append(
            f"| {layout} | {tokenizer} | {value:.6f} |" if value is not None else f"| {layout} | {tokenizer} | not built |"
        )

    if failed:
        lines += ["", "## Failures", ""]
        for outcome in outcomes:
            if outcome.status == "failed":
                lines.append(f"- `{outcome.row.file}` (`{outcome.row.law_id}`): {outcome.detail}")

    lines += [
        "",
        "## Mốc dữ liệu",
        "",
        f"- Thời điểm seed (UTC): {generated_at.strftime('%Y-%m-%dT%H:%M:%SZ')}",
        f"- Commit: `{_git_commit()}`",
        f"- Kho: {ready}/{len(outcomes)} tài liệu sẵn sàng, {len(DOMAINS)} lĩnh vực",
        f"- Điều thực tế / kỳ vọng: {actual_total:,} / {expected_total:,}",
        f"- `corpus_versions` live: {len(avgdl)}/{len(SEED_LAYOUTS)} cặp (layout, tokenizer), k1=1.2, b=0.75",
        f"- Collection: `{PRODUCTION_COLLECTION}`",
        "",
    ]
    return "\n".join(lines)


def _collect_checks(
    conn: psycopg.Connection, outcomes: list[DocOutcome]
) -> dict[str, dict | None]:
    """The latest article-count payload per source file (absent after a failed document)."""
    return {
        outcome.row.file: _article_check(conn, outcome.doc_id) for outcome in outcomes
    }


def _write_report(path: str | Path, text: str) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


# --------------------------------------------------------------------------- #
# Entrypoint
# --------------------------------------------------------------------------- #
def main(
    argv: list[str] | None = None,
    environ: Mapping[str, str] | None = None,
    *,
    open_db: Callable[[str], AbstractContextManager[psycopg.Connection]] | None = None,
    make_index: Callable[[str, str | None], object] | None = None,
    make_store: Callable[[str, str, str], object] | None = None,
    make_embedder: Callable[[Mapping[str, str], EmbeddingConfig], object] | None = None,
    expectations: Mapping[str, ArticleCount] | None = None,
    cache: EmbedCache | None = None,
) -> int:
    parser = argparse.ArgumentParser(prog=SCRIPT, description=__doc__.splitlines()[0])
    parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    parser.add_argument("--pdf-dir", required=True)
    parser.add_argument("--cache-file", default=str(DEFAULT_CACHE))
    parser.add_argument("--report", default=str(DEFAULT_REPORT))
    args = parser.parse_args(argv)
    env = os.environ if environ is None else environ

    try:
        rows, expected = preflight(args.manifest, args.pdf_dir, expectations)
        settings = _check_env(env)
        models = load_models_config()
        chunk_config: ChunkConfig = load_chunk_config()
        ingest_config: IngestConfig = load_ingest_config()
        entry = parse_collection_name(PRODUCTION_COLLECTION, APP_ENV)
        worker._validate_layouts(SEED_LAYOUTS, entry)
    except SeedError as exc:
        print(f"{SCRIPT}: {exc.code}: {exc.message}", file=sys.stderr)
        return exc.exit_code
    except (ValueError, OSError) as exc:
        print(f"{SCRIPT}: invalid_config: {' '.join(str(exc).split())}", file=sys.stderr)
        return 2

    open_db = open_db or psycopg.connect
    make_index = make_index or (lambda url, key: QdrantIndex(connect_qdrant(url, key)))
    make_store = make_store or (
        lambda url, key, bucket: connect_store(url, key, bucket)
    )
    make_embedder = make_embedder or (lambda source, config: registry.resolve("embedding", source))

    try:
        index = make_index(settings["qdrant_url"], settings["qdrant_key"])
        store = make_store(
            settings["supabase_url"], settings["service_key"], settings["bucket"]
        )
        embedder = make_embedder(env, models)
        # A revoked key or wrong model must fail before the first write, not per document.
        embedder.embed([_PROBE_TEXT])
        embed_cache = (
            EmbedCache.load(
                args.cache_file,
                provider=models.provider,
                model=models.model,
                dimension=models.dimension,
            )
            if cache is None
            else cache
        )
        deps = worker.WorkerDeps(
            embedder=embedder,
            index=index,
            store=store,
            embed_cache=embed_cache,
            open_db=open_db,
            layouts=SEED_LAYOUTS,
            index_target=PRODUCTION_COLLECTION,
            chunk_config=chunk_config,
            ingest_config=ingest_config,
            models_config=models,
            expectations=expected,
        )
        with open_db(settings["dsn"]) as conn:
            _check_existing_law_ids(conn, rows)
            seed_domains(conn)
            outcomes = _seed_all(
                conn,
                settings["dsn"],
                deps,
                rows,
                embed_cache,
                args.cache_file,
                models,
            )
            avgdl: dict[tuple[str, str], float] = {}
            avgdl_incomplete = False
            if not any(outcome.status == "failed" for outcome in outcomes):
                avgdl = update_avgdl(conn)
                avgdl_incomplete = len(avgdl) < len(SEED_LAYOUTS)
            checks = _collect_checks(conn, outcomes)
        generated_at = datetime.now(timezone.utc)
        report = _render_report(
            manifest_path=args.manifest,
            pdf_dir=args.pdf_dir,
            models=models,
            outcomes=outcomes,
            checks=checks,
            expectations=expected,
            avgdl=avgdl,
            generated_at=generated_at,
        )
        _write_report(args.report, report)
    except Exception as exc:  # noqa: BLE001 - one line and one exit code per failure
        exit_code, code, message = _classify(exc)
        print(f"{SCRIPT}: {code}: {message}", file=sys.stderr)
        return exit_code

    failed = sum(1 for outcome in outcomes if outcome.status == "failed")
    if failed:
        print(
            f"{SCRIPT}: {failed} document(s) failed; see {args.report}",
            file=sys.stderr,
        )
        return 1
    if avgdl_incomplete:
        print(
            f"{SCRIPT}: avgdl_incomplete: only {len(avgdl)}/{len(SEED_LAYOUTS)} live "
            "(layout, tokenizer) pairs have chunks",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
