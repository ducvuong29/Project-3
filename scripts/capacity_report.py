#!/usr/bin/env python3
"""Measure week-6 capacity against the pinned free-tier limits (read-only).

Usage: ``python scripts/capacity_report.py [--capture reports/qdrant-console-capture.json]
[--output reports/capacity-week6.md] [--corpus-version NAME] [--owner-decision TEXT]``.

Reads the prod database (``DATABASE_URL``) and, when ``dev__``/``test__`` collections exist,
the dev database (``DEV_DATABASE_URL``); enumerates the shared Qdrant cluster with a raw
``GET /collections``; compares every allowed collection's expected and actual point counts
(payload diffs for live/dev/test); and writes a markdown report plus one JSON summary.

Environment: ``APP_ENV=prod``, ``DATABASE_URL``, ``QDRANT_URL``, optional ``QDRANT_API_KEY``,
``DEV_DATABASE_URL`` when dev/test collections exist.

Exit codes: 0 PASS, 1 FAIL, 2 invalid input/precondition, 4 unavailable. Failures at 2/4
print one stderr line ``capacity_report: <code>: <message>``; 0/1 print one JSON object.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, NoReturn

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))

from adapters.search_index.qdrant import QdrantIndex, connect as connect_qdrant  # noqa: E402
from rag import index_sync  # noqa: E402
from rag.ingest.expectations import ArticleCount, load_expectations  # noqa: E402
from rag.ingest.stages import SEED_LAYOUTS  # noqa: E402
from rag.ports import (  # noqa: E402
    LIVE_VERSION,
    NON_PROD_VERSIONS,
    SearchIndexUnavailable,
    collection_name,
    parse_collection_name,
)

SCRIPT = "capacity_report"
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CAPTURE = "reports/qdrant-console-capture.json"
DEFAULT_OUTPUT = "reports/capacity-week6.md"
DEFAULT_TIMEOUT_S = 10.0

EXIT_PASS, EXIT_FAIL, EXIT_PRECONDITION, EXIT_UNAVAILABLE = 0, 1, 2, 4

DB_LIMIT_BYTES = 500 * 1024 * 1024
RAM_LIMIT_BYTES = 1024 * 1024 * 1024
DISK_LIMIT_BYTES = 4 * 1024 * 1024 * 1024
CAPTURE_MAX_AGE = timedelta(hours=24)

PINNED_DOCUMENTS = 49
PINNED_EXPECTED_ARTICLES = 4887
PINNED_ACTUAL_ARTICLES = 4885
PINNED_EXCEPTIONS = ("33/2005/QH11", "283/2026/NĐ-CP")
PINNED_DIMENSION = 1024  # migrations/0005 halfvec dimension; 3072 = 3 x this
PROJECTED_DIMENSION = 3072

# --------------------------------------------------------------------------- #
# Pinned read-only SQL (Design Notes)
# --------------------------------------------------------------------------- #
SQL_DATABASE_SIZE = "SELECT pg_database_size(current_database())"
SQL_TABLE_SIZES = (
    "SELECT c.oid::regclass AS relation, pg_total_relation_size(c.oid) AS total, "
    "pg_relation_size(c.oid) AS heap, "
    "pg_total_relation_size(c.oid) - pg_table_size(c.oid) AS indexes, "
    "pg_table_size(c.oid) - pg_relation_size(c.oid) AS toast_fsm_vm, "
    "COALESCE(pg_total_relation_size(NULLIF(c.reltoastrelid, 0)), 0) AS toast "
    "FROM pg_class c "
    "WHERE c.oid IN ('public.chunks'::regclass, 'public.chunk_terms'::regclass, "
    "'public.vocab'::regclass)"
)
SQL_CHUNK_TEXT_BYTES = "SELECT COALESCE(sum(pg_column_size(text)), 0) FROM public.chunks"
SQL_CHUNK_DENSE_BYTES = "SELECT COALESCE(sum(pg_column_size(dense)), 0) FROM public.chunks"
SQL_CHUNK_TERM_BYTES = "SELECT COALESCE(sum(pg_column_size(counts)), 0) FROM public.chunk_terms"
SQL_VOCAB_TERM_BYTES = "SELECT COALESCE(sum(pg_column_size(term)), 0) FROM public.vocab"
SQL_FROZEN_CHUNKS = (
    "SELECT count(*) FROM public.chunks c "
    "JOIN public.corpus_version_docs m ON m.doc_id = c.doc_id "
    "WHERE m.name = %s AND c.layout = %s"
)
SQL_FROZEN_VERSIONS = (
    "SELECT name, layout, tokenizer, fingerprint, frozen_at "
    "FROM public.corpus_versions ORDER BY name, layout, tokenizer"
)
SQL_QUIET_WINDOW = (
    "SELECT job_id, state FROM public.ingest_jobs "
    "WHERE state IN ('queued', 'running') ORDER BY created_at, job_id"
)


class _ArgumentParser(argparse.ArgumentParser):
    """Argparse usage errors obey the one-line error and exit-code contract."""

    def error(self, message: str) -> NoReturn:
        raise index_sync.SyncError("invalid_input", message)


# --------------------------------------------------------------------------- #
# Data
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Capture:
    captured_at: datetime
    ram_used_bytes: int
    disk_used_bytes: int
    source: str


@dataclass(frozen=True)
class AreaRow:
    name: str
    used_bytes: int
    limit_bytes: int
    status: str

    @property
    def headroom_pct(self) -> float:
        return round((self.limit_bytes - self.used_bytes) / self.limit_bytes * 100, 1)

    def to_json(self) -> dict:
        return {
            "name": self.name,
            "used_bytes": self.used_bytes,
            "limit_bytes": self.limit_bytes,
            "headroom_pct": self.headroom_pct,
            "status": self.status,
        }


@dataclass(frozen=True)
class TableSize:
    relation: str
    total: int
    heap: int
    indexes: int
    toast_fsm_vm: int
    toast: int

    def to_json(self) -> dict:
        return {
            "relation": self.relation,
            "total_bytes": self.total,
            "heap_bytes": self.heap,
            "index_bytes": self.indexes,
            "toast_fsm_vm_bytes": self.toast_fsm_vm,
            "toast_bytes": self.toast,
        }


@dataclass(frozen=True)
class DatabaseMeasurement:
    database_bytes: int
    tables: tuple[TableSize, ...]
    three_table_bytes: int
    text_bytes: int
    dense_bytes: int
    term_bytes: int
    vocab_bytes: int

    @property
    def projected_bytes(self) -> int:
        return PROJECTED_DIMENSION // PINNED_DIMENSION * self.dense_bytes


@dataclass(frozen=True)
class CollectionRow:
    collection: str
    kind: str
    version: str | None
    layout: str | None
    tokenizer: str | None
    expected: int | None
    actual: int | None
    status: str
    detail: str | None = None
    diff: dict | None = None

    def to_json(self) -> dict:
        return {
            "collection": self.collection,
            "kind": self.kind,
            "version": self.version,
            "layout": self.layout,
            "tokenizer": self.tokenizer,
            "expected": self.expected,
            "actual": self.actual,
            "status": self.status,
            "detail": self.detail,
            "diff": self.diff,
        }


@dataclass(frozen=True)
class FrozenVersion:
    name: str
    fingerprint: str
    frozen_at: datetime


@dataclass
class Report:
    generated_at: datetime
    git_head: str
    qdrant_url: str
    capture: Capture
    counts: Mapping[str, ArticleCount]
    corpus_version: str
    fingerprint: str
    frozen_at: datetime
    database: DatabaseMeasurement
    db_rows: list[AreaRow]
    qdrant_rows: list[AreaRow]
    collections: list[CollectionRow]
    owner_decision: str | None

    @property
    def capture_age(self) -> timedelta:
        return self.generated_at - self.capture.captured_at

    @property
    def passed(self) -> bool:
        return (
            all(row.status == "PASS" for row in self.db_rows)
            and all(row.status == "PASS" for row in self.qdrant_rows)
            and all(row.status != "FAIL" for row in self.collections)
        )

    def to_json(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "passed": self.passed,
            "articles": {
                "documents": len(self.counts),
                "expected": sum(count.expected for count in self.counts.values()),
                "actual": sum(count.actual for count in self.counts.values()),
                "exceptions": [
                    {
                        "law_id": law_id,
                        "expected": count.expected,
                        "actual": count.actual,
                        "exception_reason": count.exception_reason,
                    }
                    for law_id, count in sorted(self.counts.items())
                    if count.exception_reason is not None
                ],
            },
            "db": {
                "passed": all(row.status == "PASS" for row in self.db_rows),
                "limit_bytes": DB_LIMIT_BYTES,
                "rows": [row.to_json() for row in self.db_rows],
                "tables": [table.to_json() for table in self.database.tables],
                "logical": {
                    "chunks_text_bytes": self.database.text_bytes,
                    "chunks_dense_bytes": self.database.dense_bytes,
                    "chunk_terms_counts_bytes": self.database.term_bytes,
                    "vocab_term_bytes": self.database.vocab_bytes,
                },
                "projected_3072_dense_bytes": self.database.projected_bytes,
            },
            "qdrant": {
                "passed": all(row.status == "PASS" for row in self.qdrant_rows),
                "rows": [row.to_json() for row in self.qdrant_rows],
                "capture": {
                    "captured_at": _iso_z(self.capture.captured_at),
                    "ram_used_bytes": self.capture.ram_used_bytes,
                    "disk_used_bytes": self.capture.disk_used_bytes,
                    "source": self.capture.source,
                },
            },
            "collections": [row.to_json() for row in self.collections],
            "provenance": {
                "generated_at": _iso_z(self.generated_at),
                "git_head": self.git_head,
                "qdrant_url": self.qdrant_url,
                "corpus_version": self.corpus_version,
                "frozen_at": _iso_z(self.frozen_at),
                "fingerprint": self.fingerprint,
                "fingerprint_note": "recorded, not re-verified",
                "capture_timestamp": _iso_z(self.capture.captured_at),
                "capture_age_seconds": int(self.capture_age.total_seconds()),
                "capture_source": self.capture.source,
            },
        }
        if not self.passed:
            payload["owner_decision"] = self.owner_decision
        return payload

    def to_markdown(self) -> str:
        return "\n".join(self._markdown_lines()) + "\n"

    def _markdown_lines(self) -> list[str]:
        expected_total = sum(count.expected for count in self.counts.values())
        actual_total = sum(count.actual for count in self.counts.values())
        exceptions = sorted(
            (law_id, count)
            for law_id, count in self.counts.items()
            if count.exception_reason is not None
        )
        db_table_row = self.db_rows[0]
        db_size_row = self.db_rows[1]
        ram_row, disk_row = self.qdrant_rows
        lines = [
            "# Capacity report — week 6",
            "",
            f"- Generated (UTC): `{_iso_z(self.generated_at)}`",
            f"- Result: **{'PASS' if self.passed else 'FAIL'}**",
            "",
            "## Article counts",
            "",
            "Read from the frozen `corpus/expectations/article_counts.csv` via "
            "`rag.ingest.expectations.load_expectations`; never counted from chunk rows.",
            "",
            f"- Documents: {len(self.counts)}",
            f"- Expected total: {expected_total:,}",
            f"- Actual total: {actual_total:,}",
            f"- Difference (actual - expected): {actual_total - expected_total:+,}",
            "",
            "| law_id | expected | actual | exception_reason |",
            "|---|---|---|---|",
        ]
        for law_id, count in exceptions:
            lines.append(
                f"| `{_md(law_id)}` | {count.expected} | {count.actual} | "
                f"{_md(count.exception_reason or '')} |"
            )
        lines += [
            "",
            f"Pinned counts: {PINNED_DOCUMENTS} Documents, "
            f"{PINNED_EXPECTED_ARTICLES:,} expected, {PINNED_ACTUAL_ARTICLES:,} actual, "
            f"exceptions `{'`, `'.join(PINNED_EXCEPTIONS)}`.",
            "",
            "## Supabase database",
            "",
            f"Limit: {_human(DB_LIMIT_BYTES)} ({DB_LIMIT_BYTES:,} B). PASS requires both the "
            "AC2 three-table sum and `pg_database_size` to be within the limit.",
            "",
            "| measure | used | limit | headroom | status |",
            "|---|---|---|---|---|",
            f"| {db_table_row.name} | {_human(db_table_row.used_bytes)} "
            f"({db_table_row.used_bytes:,} B) | {_human(DB_LIMIT_BYTES)} ({DB_LIMIT_BYTES:,} B) "
            f"| {db_table_row.headroom_pct:.1f}% | {db_table_row.status} |",
            f"| {db_size_row.name} | {_human(db_size_row.used_bytes)} "
            f"({db_size_row.used_bytes:,} B) | {_human(DB_LIMIT_BYTES)} ({DB_LIMIT_BYTES:,} B) "
            f"| {db_size_row.headroom_pct:.1f}% | {db_size_row.status} |",
            "",
            "### Physical tables (additive: total = heap + indexes + toast_fsm_vm; "
            "toast is inside toast_fsm_vm)",
            "",
            "| relation | total | heap | indexes | toast_fsm_vm | toast |",
            "|---|---|---|---|---|---|",
        ]
        for table in self.database.tables:
            lines.append(
                f"| `{_md(str(table.relation))}` | {table.total:,} | {table.heap:,} | "
                f"{table.indexes:,} | {table.toast_fsm_vm:,} | {table.toast:,} |"
            )
        lines += [
            "",
            "### Logical column sums (not additive; no residual)",
            "",
            "| measure | bytes |",
            "|---|---|",
            f"| `chunks.text` | {self.database.text_bytes:,} |",
            f"| `chunks.dense` ({PINNED_DIMENSION}-dim pinned) | {self.database.dense_bytes:,} |",
            f"| `chunk_terms.counts` | {self.database.term_bytes:,} |",
            f"| `vocab.term` | {self.database.vocab_bytes:,} |",
            "",
            "### 3072-dim projection (estimate)",
            "",
            f"`{PROJECTED_DIMENSION // PINNED_DIMENSION} × chunks.dense` = "
            f"{_human(self.database.projected_bytes)} ({self.database.projected_bytes:,} B) — "
            f"the bake-off projects {PROJECTED_DIMENSION} dims from the pinned "
            f"{PINNED_DIMENSION}; this is an estimate, not a measurement.",
            "",
            "## Qdrant cluster",
            "",
            "Cluster-wide console capture: one cluster hosts every version, so all collections "
            "share this headroom.",
            "",
            "| measure | used | limit | headroom | status |",
            "|---|---|---|---|---|",
            f"| {ram_row.name} | {_human(ram_row.used_bytes)} ({ram_row.used_bytes:,} B) "
            f"| {_human(RAM_LIMIT_BYTES)} ({RAM_LIMIT_BYTES:,} B) "
            f"| {ram_row.headroom_pct:.1f}% | {ram_row.status} |",
            f"| {disk_row.name} | {_human(disk_row.used_bytes)} ({disk_row.used_bytes:,} B) "
            f"| {_human(DISK_LIMIT_BYTES)} ({DISK_LIMIT_BYTES:,} B) "
            f"| {disk_row.headroom_pct:.1f}% | {disk_row.status} |",
            "",
            f"Capture: `{_iso_z(self.capture.captured_at)}` from "
            f"`{_md(self.capture.source)}`.",
            "",
            "## Collections",
            "",
            "| collection | kind | expected | actual | status | detail |",
            "|---|---|---|---|---|---|",
        ]
        for row in self.collections:
            expected = "-" if row.expected is None else f"{row.expected:,}"
            actual = "-" if row.actual is None else f"{row.actual:,}"
            lines.append(
                f"| `{_md(row.collection)}` | {row.kind} | {expected} | {actual} | "
                f"{row.status} | {_md(row.detail or '')} |"
            )
        lines += [
            "",
            "## Parity",
            "",
            "Ids, payload fields and counts only (Supabase is the source; rebuilds derive "
            "vectors deterministically, so dense/sparse bytes are not compared). Frozen "
            "collections are gated by member count; live/dev/test also run `diff`. Frozen "
            "expected counts are the current `chunks` joined to `corpus_version_docs`, so a "
            "frozen FAIL means the collection no longer matches that member count; it is not "
            "index drift (no diff runs for frozen collections).",
            "",
            "| collection | missing in index | missing in Supabase | payload mismatches | "
            "count delta | status |",
            "|---|---|---|---|---|---|",
        ]
        parity_rows = [
            row for row in self.collections if row.kind in (LIVE_VERSION, *NON_PROD_VERSIONS)
        ]
        for row in parity_rows:
            if row.diff is None:
                lines.append(f"| `{_md(row.collection)}` | - | - | - | - | {row.status} |")
            else:
                lines.append(
                    f"| `{_md(row.collection)}` | {row.diff['missing_in_index']} | "
                    f"{row.diff['missing_in_supabase']} | {row.diff['payload_mismatches']} | "
                    f"{row.diff['count_delta']} | {row.status} |"
                )
        lines += [
            "",
            "## Provenance",
            "",
            f"- Generated (UTC): `{_iso_z(self.generated_at)}`",
            f"- Git HEAD: `{self.git_head}`",
            f"- Qdrant endpoint: `{_md(self.qdrant_url)}`",
            f"- Corpus version: `{_md(self.corpus_version)}` "
            f"(frozen at `{_iso_z(self.frozen_at)}`)",
            f"- Fingerprint (recorded, not re-verified): `{self.fingerprint}`",
            f"- Capture timestamp: `{_iso_z(self.capture.captured_at)}` "
            f"(age {self.capture_age.total_seconds() / 3600:.1f} h at generation)",
            f"- Capture source: `{_md(self.capture.source)}`",
            f"- Limits: database {_human(DB_LIMIT_BYTES)}; Qdrant RAM {_human(RAM_LIMIT_BYTES)}; "
            f"disk {_human(DISK_LIMIT_BYTES)}",
        ]
        if not self.passed:
            lines.append(f"- Owner decision: `{_md(self.owner_decision or 'pending')}`")
        lines += [
            "",
            "## Mốc dữ liệu",
            "",
            f"- Thời điểm đo (UTC): `{_iso_z(self.generated_at)}`",
            f"- Commit: `{self.git_head}`",
            f"- Corpus: {len(self.counts)} tài liệu; {actual_total:,} điều thực tế / "
            f"{expected_total:,} kỳ vọng (ngoại lệ: "
            f"{', '.join(f'`{law_id}`' for law_id, _ in exceptions)})",
            f"- Supabase: ba bảng {self.database.three_table_bytes:,} B / {DB_LIMIT_BYTES:,} B; "
            f"toàn database {self.database.database_bytes:,} B / {DB_LIMIT_BYTES:,} B",
            f"- Qdrant: RAM {self.capture.ram_used_bytes:,} B / {RAM_LIMIT_BYTES:,} B; "
            f"đĩa {self.capture.disk_used_bytes:,} B / {DISK_LIMIT_BYTES:,} B "
            f"(capture {_iso_z(self.capture.captured_at)})",
            f"- Collection: {sum(1 for row in self.collections if row.status == 'PASS')} PASS, "
            f"{sum(1 for row in self.collections if row.status == 'FAIL')} FAIL, "
            f"{sum(1 for row in self.collections if row.status == 'ABSENT')} vắng mặt",
            f"- Corpus version: `{_md(self.corpus_version)}` "
            f"(fingerprint `{self.fingerprint}`)",
            f"- Kết quả: **{'PASS' if self.passed else 'FAIL'}**",
        ]
        return lines


# --------------------------------------------------------------------------- #
# Environment, capture and expectations
# --------------------------------------------------------------------------- #
def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _iso_z(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _git_head() -> str:
    try:
        result = subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    return result.stdout.strip() if result.returncode == 0 else "unknown"


def _read_capture(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except OSError as exc:
        raise index_sync.SyncError(
            "invalid_capture", f"cannot read capture {path!r}: {exc}"
        ) from exc
    except UnicodeDecodeError as exc:
        raise index_sync.SyncError(
            "invalid_capture", f"capture {path!r} is not valid UTF-8: {exc}"
        ) from exc
    except json.JSONDecodeError as exc:
        raise index_sync.SyncError(
            "invalid_capture", f"capture {path!r} is not valid JSON: {exc}"
        ) from exc
    if not isinstance(data, dict):
        raise index_sync.SyncError("invalid_capture", f"capture {path!r} must be a JSON object")
    return data


def _capture_bytes(data: Mapping[str, Any], name: str) -> int:
    value = data.get(name)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise index_sync.SyncError(
            "invalid_capture", f"capture field {name!r} must be a non-negative integer"
        )
    return value


def _parse_captured_at(raw: Any) -> datetime:
    if not isinstance(raw, str) or not raw.strip():
        raise index_sync.SyncError(
            "invalid_capture", "capture field 'captured_at' must be an ISO-8601 timestamp"
        )
    text = raw.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        moment = datetime.fromisoformat(text)
    except ValueError as exc:
        raise index_sync.SyncError(
            "invalid_capture", f"capture field 'captured_at' is not ISO-8601: {raw!r}"
        ) from exc
    if moment.tzinfo is None:
        raise index_sync.SyncError(
            "invalid_capture", "capture field 'captured_at' must include a timezone"
        )
    return moment.astimezone(timezone.utc)


def _validate_capture(data: Mapping[str, Any], now: datetime) -> Capture:
    captured_at = _parse_captured_at(data.get("captured_at"))
    source = data.get("source")
    if not isinstance(source, str) or not source.strip():
        raise index_sync.SyncError(
            "invalid_capture", "capture field 'source' must be a non-empty string"
        )
    capture = Capture(
        captured_at=captured_at,
        ram_used_bytes=_capture_bytes(data, "ram_used_bytes"),
        disk_used_bytes=_capture_bytes(data, "disk_used_bytes"),
        source=source.strip(),
    )
    age = now - capture.captured_at
    if age < timedelta(0):
        raise index_sync.SyncError(
            "invalid_capture",
            f"capture timestamp {_iso_z(capture.captured_at)} is in the future",
        )
    if age > CAPTURE_MAX_AGE:
        raise index_sync.SyncError(
            "capture_stale",
            f"capture is {age.total_seconds() / 3600:.1f} h old; the limit is 24 h",
        )
    return capture


def _load_counts() -> Mapping[str, ArticleCount]:
    try:
        counts = load_expectations()
    except ValueError as exc:
        raise index_sync.SyncError(
            "csv_mismatch", f"cannot load the article-count expectations: {' '.join(str(exc).split())}"
        ) from exc
    problems = []
    if len(counts) != PINNED_DOCUMENTS:
        problems.append(f"{len(counts)} rows, expected {PINNED_DOCUMENTS}")
    expected_total = sum(count.expected for count in counts.values())
    actual_total = sum(count.actual for count in counts.values())
    if expected_total != PINNED_EXPECTED_ARTICLES:
        problems.append(f"{expected_total:,} expected Articles, pinned {PINNED_EXPECTED_ARTICLES:,}")
    if actual_total != PINNED_ACTUAL_ARTICLES:
        problems.append(f"{actual_total:,} actual Articles, pinned {PINNED_ACTUAL_ARTICLES:,}")
    exceptions = {law_id for law_id, count in counts.items() if count.exception_reason}
    if exceptions != set(PINNED_EXCEPTIONS):
        problems.append(
            "exceptions are " + (", ".join(sorted(exceptions)) or "none")
            + f", pinned {', '.join(PINNED_EXCEPTIONS)}"
        )
    for law_id, count in counts.items():
        if count.actual != count.expected and not count.exception_reason:
            problems.append(
                f"{law_id} has actual != expected without an exception_reason"
            )
    if problems:
        raise index_sync.SyncError(
            "csv_mismatch", "article-count expectations no longer match the pin: " + "; ".join(problems)
        )
    return counts


# --------------------------------------------------------------------------- #
# Frozen versions and collection naming
# --------------------------------------------------------------------------- #
def _frozen_versions(rows: Sequence[Sequence[Any]]) -> dict[str, FrozenVersion]:
    """Fully frozen names: one row per SEED_LAYOUTS pair, all with frozen_at and a fingerprint."""
    grouped: dict[str, dict[tuple[str, str], tuple[str | None, datetime | None]]] = defaultdict(dict)
    for name, layout, tokenizer, fingerprint, frozen_at in rows:
        if name in (LIVE_VERSION, *NON_PROD_VERSIONS):
            continue
        grouped[name][(layout, tokenizer)] = (fingerprint, frozen_at)
    qualified: dict[str, FrozenVersion] = {}
    for name, pairs in grouped.items():
        if not all(pair in pairs for pair in SEED_LAYOUTS):
            continue
        if any(pairs[pair][1] is None or not pairs[pair][0] for pair in SEED_LAYOUTS):
            continue
        fingerprints = {pairs[pair][0] for pair in SEED_LAYOUTS}
        if len(fingerprints) != 1:
            continue
        qualified[name] = FrozenVersion(
            name=name,
            fingerprint=fingerprints.pop(),
            frozen_at=max(pairs[pair][1] for pair in SEED_LAYOUTS),  # type: ignore[type-var]
        )
    return qualified


def _select_version(
    qualified: Mapping[str, FrozenVersion], requested: str | None
) -> FrozenVersion:
    if requested is not None:
        version = qualified.get(requested)
        if version is None:
            raise index_sync.SyncError(
                "invalid_version",
                f"corpus version {requested!r} is not fully frozen (one corpus_versions row "
                "per SEED_LAYOUTS pair with frozen_at and a fingerprint)",
            )
        return version
    if not qualified:
        raise index_sync.SyncError(
            "frozen_version_missing", "no fully frozen corpus version exists"
        )
    return max(qualified.values(), key=lambda version: (version.frozen_at, version.name))


def _version_collections(version: str) -> tuple[str, ...]:
    """One collection per SEED_LAYOUTS pair, validated with the prod name grammar."""
    names = []
    for layout, tokenizer in SEED_LAYOUTS:
        name = collection_name(version, layout, tokenizer)
        parse_collection_name(name, "prod")
        names.append(name)
    return tuple(names)


def _classify_listed(
    name: str, qualified: Mapping[str, FrozenVersion]
) -> tuple[tuple[str, str, str] | None, str | None]:
    """``(version, layout, tokenizer)`` for an allowed collection, else the failure reason."""
    try:
        parsed = parse_collection_name(name, "prod")
    except ValueError as exc:
        return None, str(exc)
    pair = (parsed.layout, parsed.tokenizer)
    if pair not in SEED_LAYOUTS:
        return None, f"pair {parsed.layout}/{parsed.tokenizer} is not a SEED_LAYOUTS pair"
    if parsed.version not in (LIVE_VERSION, *NON_PROD_VERSIONS) and parsed.version not in qualified:
        return None, (
            f"version {parsed.version!r} is neither live/dev/test nor a fully frozen "
            "corpus version"
        )
    return (parsed.version, parsed.layout, parsed.tokenizer), None


# --------------------------------------------------------------------------- #
# Measurement
# --------------------------------------------------------------------------- #
def _area_row(name: str, used: int, limit: int) -> AreaRow:
    return AreaRow(name=name, used_bytes=used, limit_bytes=limit, status="PASS" if used <= limit else "FAIL")


def _measure_database(conn: Any) -> DatabaseMeasurement:
    (database_bytes,) = conn.execute(SQL_DATABASE_SIZE).fetchone()
    tables = sorted(
        (TableSize(*row) for row in conn.execute(SQL_TABLE_SIZES).fetchall()),
        key=lambda table: str(table.relation),
    )
    relations = {str(table.relation).removeprefix("public.") for table in tables}
    if relations != {"chunks", "chunk_terms", "vocab"}:
        raise index_sync.SyncError(
            "table_set_mismatch",
            "the AC2 table-size query returned "
            + (", ".join(sorted(relations)) or "no relations")
            + "; expected chunks, chunk_terms, vocab",
        )
    return DatabaseMeasurement(
        database_bytes=int(database_bytes),
        tables=tuple(tables),
        three_table_bytes=sum(table.total for table in tables),
        text_bytes=int(conn.execute(SQL_CHUNK_TEXT_BYTES).fetchone()[0]),
        dense_bytes=int(conn.execute(SQL_CHUNK_DENSE_BYTES).fetchone()[0]),
        term_bytes=int(conn.execute(SQL_CHUNK_TERM_BYTES).fetchone()[0]),
        vocab_bytes=int(conn.execute(SQL_VOCAB_TERM_BYTES).fetchone()[0]),
    )


def _frozen_count(conn: Any, version: str, layout: str) -> int:
    row = conn.execute(SQL_FROZEN_CHUNKS, (version, layout)).fetchone()
    return int(row[0])


def _quiet_window(conn: Any) -> None:
    processing = index_sync.processing_doc_ids(conn)
    if processing:
        raise index_sync.SyncError(
            "processing_docs",
            f"{len(processing)} document(s) are still processing on prod",
        )
    jobs = conn.execute(SQL_QUIET_WINDOW).fetchall()
    if jobs:
        sample = ", ".join(f"{state} job {job_id}" for job_id, state in jobs[:5])
        more = "" if len(jobs) <= 5 else f", and {len(jobs) - 5} more"
        raise index_sync.SyncError(
            "quiet_window",
            f"quiet window violated: {len(jobs)} ingest job(s) queued or running ({sample}{more})",
        )


def _diff_summary(diff: index_sync.SyncDiff) -> dict:
    return {
        "missing_in_index": len(diff.missing_in_index),
        "missing_in_supabase": len(diff.missing_in_supabase),
        "payload_mismatches": len(diff.payload_mismatches),
        "count_delta": diff.count_delta,
    }


def _gate_count(expected: int, actual: int) -> str:
    return "PASS" if expected == actual else "FAIL"


def _gate_detail(expected: int, actual: int, diff: dict | None) -> str | None:
    parts = []
    if expected != actual:
        parts.append(f"expected {expected}, actual {actual}")
    if diff:
        if diff["missing_in_index"]:
            parts.append(f"{diff['missing_in_index']} missing in index")
        if diff["missing_in_supabase"]:
            parts.append(f"{diff['missing_in_supabase']} missing in Supabase")
        if diff["payload_mismatches"]:
            parts.append(f"{diff['payload_mismatches']} payload mismatch(es)")
    return "; ".join(parts) or None


def _measure(
    prod_conn: Any,
    index: Any,
    allowed: Mapping[str, tuple[str, str, str]],
    existing: set[str],
    selected: FrozenVersion,
    capture: Capture,
) -> tuple[DatabaseMeasurement, list[AreaRow], list[AreaRow], list[CollectionRow]]:
    live_required = _version_collections(LIVE_VERSION)
    frozen_required = _version_collections(selected.name)
    required = live_required + frozen_required
    missing = sorted(set(required) - existing)
    if missing:
        raise index_sync.SyncError(
            "missing_collection", "required collection(s) missing: " + ", ".join(missing)
        )

    database = _measure_database(prod_conn)
    db_rows = [
        _area_row(
            "AC2 three-table sum (chunks + chunk_terms + vocab)",
            database.three_table_bytes,
            DB_LIMIT_BYTES,
        ),
        _area_row("Whole database (pg_database_size)", database.database_bytes, DB_LIMIT_BYTES),
    ]
    qdrant_rows = [
        _area_row("RAM", capture.ram_used_bytes, RAM_LIMIT_BYTES),
        _area_row("disk", capture.disk_used_bytes, DISK_LIMIT_BYTES),
    ]

    live_expected: dict[str, dict] = {}
    for layout, tokenizer in SEED_LAYOUTS:
        name = collection_name(LIVE_VERSION, layout, tokenizer)
        expected = index_sync.expected_points(prod_conn, layout)
        if not expected:
            raise index_sync.SyncError(
                "empty_expected", f"required collection {name!r} has zero expected points"
            )
        live_expected[name] = expected

    frozen_expected: dict[str, int] = {}
    for layout, tokenizer in SEED_LAYOUTS:
        name = collection_name(selected.name, layout, tokenizer)
        count = _frozen_count(prod_conn, selected.name, layout)
        if count == 0:
            raise index_sync.SyncError(
                "empty_expected", f"required collection {name!r} has zero expected points"
            )
        frozen_expected[name] = count

    rows: list[CollectionRow] = []

    # live: expected points, exact count and a payload diff.
    for layout, tokenizer in SEED_LAYOUTS:
        name = collection_name(LIVE_VERSION, layout, tokenizer)
        expected = len(live_expected[name])
        actual = index.count(name)
        diff = _diff_summary(index_sync.diff(prod_conn, index, name, layout))
        status = "PASS" if expected == actual and not any(
            diff[key] for key in ("missing_in_index", "missing_in_supabase", "payload_mismatches")
        ) else "FAIL"
        rows.append(
            CollectionRow(
                collection=name,
                kind=LIVE_VERSION,
                version=LIVE_VERSION,
                layout=layout,
                tokenizer=tokenizer,
                expected=expected,
                actual=actual,
                status=status,
                detail=_gate_detail(expected, actual, diff),
                diff=diff,
            )
        )

    # frozen: member-owned chunks; no diff because a rebuild is deterministic.
    for layout, tokenizer in SEED_LAYOUTS:
        name = collection_name(selected.name, layout, tokenizer)
        expected = frozen_expected[name]
        actual = index.count(name)
        rows.append(
            CollectionRow(
                collection=name,
                kind="frozen",
                version=selected.name,
                layout=layout,
                tokenizer=tokenizer,
                expected=expected,
                actual=actual,
                status=_gate_count(expected, actual),
                detail=_gate_detail(expected, actual, None),
            )
        )
    # Every other frozen collection found is gated the same way.
    for name in sorted(allowed):
        version, layout, tokenizer = allowed[name]
        if version == LIVE_VERSION or version in NON_PROD_VERSIONS or version == selected.name:
            continue
        expected = _frozen_count(prod_conn, version, layout)
        actual = index.count(name)
        rows.append(
            CollectionRow(
                collection=name,
                kind="frozen",
                version=version,
                layout=layout,
                tokenizer=tokenizer,
                expected=expected,
                actual=actual,
                status=_gate_count(expected, actual),
                detail=_gate_detail(expected, actual, None),
            )
        )

    return database, db_rows, qdrant_rows, rows


def _dev_rows(
    dev_conn: Any, index: Any, present: Sequence[str], allowed: Mapping[str, tuple[str, str, str]]
) -> list[CollectionRow]:
    rows = []
    for name in present:
        version, layout, tokenizer = allowed[name]
        expected = len(index_sync.expected_points(dev_conn, layout))
        actual = index.count(name)
        diff = _diff_summary(index_sync.diff(dev_conn, index, name, layout))
        status = "PASS" if expected == actual and not any(
            diff[key] for key in ("missing_in_index", "missing_in_supabase", "payload_mismatches")
        ) else "FAIL"
        rows.append(
            CollectionRow(
                collection=name,
                kind=version,
                version=version,
                layout=layout,
                tokenizer=tokenizer,
                expected=expected,
                actual=actual,
                status=status,
                detail=_gate_detail(expected, actual, diff),
                diff=diff,
            )
        )
    return rows


def _absent_rows(present: Sequence[str]) -> list[CollectionRow]:
    """Report every allowed dev/test pair that has no collection; absence never fails."""
    present_names = set(present)
    rows = []
    for version in NON_PROD_VERSIONS:
        for layout, tokenizer in SEED_LAYOUTS:
            name = collection_name(version, layout, tokenizer)
            if name in present_names:
                continue
            rows.append(
                CollectionRow(
                    collection=name,
                    kind=version,
                    version=version,
                    layout=layout,
                    tokenizer=tokenizer,
                    expected=None,
                    actual=None,
                    status="ABSENT",
                    detail="collection not present",
                )
            )
    return rows


# --------------------------------------------------------------------------- #
# Default seams
# --------------------------------------------------------------------------- #
def _default_index(url: str, api_key: str | None) -> QdrantIndex:
    return QdrantIndex(connect_qdrant(url, api_key))


def _list_collections(url: str, api_key: str | None, timeout: float = DEFAULT_TIMEOUT_S) -> list[str]:
    """Raw ``GET {QDRANT_URL}/collections`` like ``scripts/wake_services.py``."""
    request = urllib.request.Request(
        url.rstrip("/") + "/collections",
        headers={"api-key": api_key} if api_key else {},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise SearchIndexUnavailable(
            f"Qdrant answered HTTP {exc.code} for GET /collections"
        ) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise SearchIndexUnavailable(f"cannot reach Qdrant at {url!r}: {exc}") from exc
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SearchIndexUnavailable(f"Qdrant /collections response is not JSON: {exc}") from exc
    result = payload.get("result") if isinstance(payload, dict) else None
    entries = result.get("collections") if isinstance(result, dict) else None
    if not isinstance(entries, list):
        raise SearchIndexUnavailable("Qdrant /collections response has no result.collections list")
    names = []
    for entry in entries:
        name = entry.get("name") if isinstance(entry, dict) else None
        if not isinstance(name, str) or not name:
            raise SearchIndexUnavailable(
                "Qdrant /collections response has a collection without a name"
            )
        names.append(name)
    return sorted(set(names))


def _write_report(path: str | Path, text: str) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with open(target, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


# --------------------------------------------------------------------------- #
# Formatting helpers
# --------------------------------------------------------------------------- #
def _human(value: int) -> str:
    units = ("B", "KiB", "MiB", "GiB", "TiB")
    size = float(value)
    index = 0
    while size >= 1024 and index < len(units) - 1:
        size /= 1024
        index += 1
    return f"{int(value)} B" if index == 0 else f"{size:.1f} {units[index]}"


def _md(value: Any) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


# --------------------------------------------------------------------------- #
# Entrypoint
# --------------------------------------------------------------------------- #
def main(
    argv: list[str] | None = None,
    environ: Mapping[str, str] | None = None,
    *,
    make_index: Callable[[str, str | None], Any] | None = None,
    open_db: Callable[[str], AbstractContextManager[Any]] | None = None,
    list_collections: Callable[[str, str | None], Sequence[str]] | None = None,
    capture_reader: Callable[[str], Mapping[str, Any]] | None = None,
    now: Callable[[], datetime] | None = None,
) -> int:
    parser = _ArgumentParser(prog=SCRIPT, description=__doc__.splitlines()[0])
    parser.add_argument("--capture", default=DEFAULT_CAPTURE)
    parser.add_argument("--output", default=DEFAULT_OUTPUT)
    parser.add_argument("--corpus-version")
    parser.add_argument(
        "--owner-decision",
        help="recorded in the report and JSON when the measurement FAILs",
    )
    try:
        args = parser.parse_args(argv)
    except index_sync.SyncError as exc:
        return _fail(exc)
    env = os.environ if environ is None else environ
    moment = (now or _utcnow)()

    try:
        if (env.get("APP_ENV") or "").strip().lower() != "prod":
            raise index_sync.SyncError(
                "invalid_input",
                f"APP_ENV must be 'prod', got {env.get('APP_ENV')!r}",
            )
        prod_dsn = index_sync.require_env(env, "DATABASE_URL")
        qdrant_url = index_sync.require_env(env, "QDRANT_URL")
        qdrant_key = env.get("QDRANT_API_KEY") or None
        counts = _load_counts()
        capture = _validate_capture((capture_reader or _read_capture)(args.capture), moment)
    except index_sync.SyncError as exc:
        return _fail(exc)

    open_db = open_db or index_sync.open_readonly

    try:
        index = (make_index or _default_index)(qdrant_url, qdrant_key)
        listing = sorted(set((list_collections or _list_collections)(qdrant_url, qdrant_key)))
        with open_db(prod_dsn) as prod_conn:
            _quiet_window(prod_conn)
            qualified = _frozen_versions(prod_conn.execute(SQL_FROZEN_VERSIONS).fetchall())
            selected = _select_version(qualified, args.corpus_version)
            classified = {name: _classify_listed(name, qualified) for name in listing}
            allowed = {
                name: parsed for name, (parsed, _reason) in classified.items() if parsed is not None
            }
            out_of_set = {
                name: reason
                for name, (parsed, reason) in classified.items()
                if parsed is None
            }
            present_dev_test = sorted(
                name
                for name, (version, _layout, _tokenizer) in allowed.items()
                if version in NON_PROD_VERSIONS
            )
            database, db_rows, qdrant_rows, collections = _measure(
                prod_conn, index, allowed, set(listing), selected, capture
            )
            for name in sorted(out_of_set):
                collections.append(
                    CollectionRow(
                        collection=name,
                        kind="out_of_set",
                        version=None,
                        layout=None,
                        tokenizer=None,
                        expected=None,
                        actual=None,
                        status="FAIL",
                        detail=out_of_set[name],
                    )
                )
            if present_dev_test:
                dev_dsn = index_sync.require_env(env, "DEV_DATABASE_URL")
                with open_db(dev_dsn) as dev_conn:
                    collections += _dev_rows(dev_conn, index, present_dev_test, allowed)

        collections += _absent_rows(present_dev_test)

        report = Report(
            generated_at=moment,
            git_head=_git_head(),
            qdrant_url=qdrant_url,
            capture=capture,
            counts=counts,
            corpus_version=selected.name,
            fingerprint=selected.fingerprint,
            frozen_at=selected.frozen_at,
            database=database,
            db_rows=db_rows,
            qdrant_rows=qdrant_rows,
            collections=collections,
            owner_decision=(args.owner_decision or "").strip() or "pending",
        )
        _write_report(args.output, report.to_markdown())
    except Exception as exc:  # noqa: BLE001 - every failure becomes one line and an exit code
        exit_code, code, message = index_sync.classify(exc)
        print(f"{SCRIPT}: {code}: {message}", file=sys.stderr)
        return exit_code

    print(json.dumps(report.to_json(), ensure_ascii=False, indent=2))
    return EXIT_PASS if report.passed else EXIT_FAIL


def _fail(exc: index_sync.SyncError) -> int:
    print(f"{SCRIPT}: {exc.code}: {' '.join(str(exc).split())}", file=sys.stderr)
    return exc.exit_code


if __name__ == "__main__":
    sys.exit(main())
