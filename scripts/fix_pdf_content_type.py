#!/usr/bin/env python3
"""One-off: re-upload the seeded corpus PDFs so Storage serves them as application/pdf.

    uv run --project api python scripts/fix_pdf_content_type.py [--pdf-dir work/raw/pdfs]
        [--dry-run]

``seed_corpus`` uploaded ``documents/<doc_id>.pdf`` without a content type, so Storage served
them as text/plain. This reads ``doc_id``, ``source_file`` and ``content_hash`` of every live
document, and for each one whose ``source_file`` exists in ``--pdf-dir`` checks the local file's
sha256 against ``content_hash`` (a mismatch is reported and never uploaded) and re-uploads it
through ``SupabaseObjectStore.put`` (upsert, same path, content type from the extension). It
then requests a signed URL (ranged GET of one byte) and confirms ``Content-Type`` is
``application/pdf``. Documents whose source file is not in ``--pdf-dir`` (admin uploads, which
already carry application/pdf) are skipped and listed. Only Storage objects are written: no
database row, chunk, embedding or Qdrant point is touched. Re-runs are idempotent.

Exit codes: 0 all fixed (or dry run clean), 1 one or more documents mismatched or failed
(upload or verification), 2 invalid input or precondition, 4 unavailable (database, Storage).
Errors: one stderr line ``fix_pdf_content_type: <code>: <message>``. Signed URLs are never
printed.

Environment: DATABASE_URL, SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY, STORAGE_BUCKET (default
rag-corpus-store).
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import sys
from collections.abc import Callable, Mapping
from contextlib import AbstractContextManager
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))

import httpx  # noqa: E402
import psycopg  # noqa: E402

from adapters.object_store.supabase import connect as connect_store  # noqa: E402
from rag.ports import ObjectStoreUnavailable  # noqa: E402

SCRIPT = "fix_pdf_content_type"
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PDF_DIR = ROOT / "work" / "raw" / "pdfs"
EXPECTED_TYPE = "application/pdf"
SIGNED_URL_SECONDS = 120

_SELECT_DOCUMENTS = (
    "SELECT doc_id, source_file, content_hash FROM public.documents "
    "WHERE deleted_at IS NULL AND source_file IS NOT NULL ORDER BY source_file"
)
_TOKEN = re.compile(r"token=[^&\s'\"]+", re.IGNORECASE)


class FixError(Exception):
    def __init__(self, code: str, message: str, exit_code: int = 2) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.exit_code = exit_code


def _describe(exc: BaseException) -> str:
    """One line, with any signed-URL token removed."""
    message = _TOKEN.sub("token=<redacted>", " ".join(str(exc).split()))
    return f"{type(exc).__name__}: {message}" if message else type(exc).__name__


@dataclass(frozen=True)
class DocRow:
    doc_id: str
    source_file: str
    content_hash: str


@dataclass(frozen=True)
class Outcome:
    row: DocRow
    status: str  # "fixed" | "dry_run" | "skipped" | "mismatched" | "failed"
    detail: str = ""


def probe_content_type(signed_url: str) -> str:
    """Ranged GET of one byte; returns the served Content-Type (media type only)."""
    response = httpx.get(signed_url, headers={"Range": "bytes=0-0"}, timeout=30)
    if response.status_code not in (200, 206):
        raise ObjectStoreUnavailable(f"probe returned HTTP {response.status_code}")
    return response.headers.get("content-type", "").split(";")[0].strip().lower()


def fix_documents(
    rows: list[DocRow],
    pdf_dir: Path,
    store,
    *,
    dry_run: bool,
    probe: Callable[[str], str] = probe_content_type,
) -> list[Outcome]:
    """Re-upload and verify each document; one document's failure never stops the others."""
    outcomes: list[Outcome] = []
    for row in rows:
        path = pdf_dir / row.source_file
        if Path(row.source_file).name != row.source_file or not path.is_file():
            outcomes.append(Outcome(row, "skipped", "source file not in pdf-dir"))
            continue
        try:
            data = path.read_bytes()
            if hashlib.sha256(data).hexdigest() != row.content_hash:
                outcomes.append(Outcome(row, "mismatched", "local sha256 != stored content_hash"))
                continue
            if dry_run:
                outcomes.append(Outcome(row, "dry_run", "would upload"))
                continue
            object_path = f"documents/{row.doc_id}.pdf"
            store.put(object_path, data)
            url = store.signed_download_url(object_path, expires_seconds=SIGNED_URL_SECONDS)
            served = probe(url)
            if served != EXPECTED_TYPE:
                outcomes.append(Outcome(row, "failed", f"served Content-Type is {served!r}"))
            else:
                outcomes.append(Outcome(row, "fixed"))
        except Exception as exc:  # noqa: BLE001 - report and continue with the next document
            outcomes.append(Outcome(row, "failed", _describe(exc)))
    return outcomes


def _read_rows(dsn: str, open_db) -> list[DocRow]:
    with open_db(dsn) as conn:
        fetched = conn.execute(_SELECT_DOCUMENTS).fetchall()
        conn.commit()
    return [DocRow(str(d), s, h) for d, s, h in fetched]


def _summary(outcomes: list[Outcome]) -> dict[str, int]:
    counts = {"fixed": 0, "dry_run": 0, "skipped": 0, "mismatched": 0, "failed": 0}
    for outcome in outcomes:
        counts[outcome.status] += 1
    return counts


def main(
    argv: list[str] | None = None,
    environ: Mapping[str, str] | None = None,
    *,
    open_db: Callable[[str], AbstractContextManager[psycopg.Connection]] | None = None,
    make_store: Callable[[str, str, str], object] | None = None,
    probe: Callable[[str], str] = probe_content_type,
) -> int:
    parser = argparse.ArgumentParser(prog=SCRIPT, description=__doc__.splitlines()[0])
    parser.add_argument("--pdf-dir", default=str(DEFAULT_PDF_DIR))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    env = os.environ if environ is None else environ

    try:
        pdf_dir = Path(args.pdf_dir)
        if not pdf_dir.is_dir():
            raise FixError("pdf_dir_missing", f"PDF directory not found: {pdf_dir}")
        values = {}
        for name in ("DATABASE_URL", "SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY"):
            values[name] = (env.get(name) or "").strip()
            if not values[name]:
                raise FixError("missing_env", f"{name} is not set")
        bucket = (env.get("STORAGE_BUCKET") or "").strip() or "rag-corpus-store"
    except FixError as exc:
        print(f"{SCRIPT}: {exc.code}: {exc.message}", file=sys.stderr)
        return exc.exit_code

    open_db = open_db or psycopg.connect
    make_store = make_store or connect_store
    try:
        store = make_store(values["SUPABASE_URL"], values["SUPABASE_SERVICE_ROLE_KEY"], bucket)
        rows = _read_rows(values["DATABASE_URL"], open_db)
    except psycopg.OperationalError as exc:
        print(f"{SCRIPT}: database_unavailable: {_describe(exc)}", file=sys.stderr)
        return 4
    except Exception as exc:  # noqa: BLE001 - one line and one exit code
        print(f"{SCRIPT}: unavailable: {_describe(exc)}", file=sys.stderr)
        return 4

    outcomes = fix_documents(rows, pdf_dir, store, dry_run=args.dry_run, probe=probe)
    for outcome in outcomes:
        if outcome.status == "dry_run":
            print(f"would upload documents/{outcome.row.doc_id}.pdf  <- {outcome.row.source_file}")
        elif outcome.status != "fixed":
            print(f"{outcome.status}: {outcome.row.source_file} ({outcome.row.doc_id}) {outcome.detail}")
    counts = _summary(outcomes)
    print(
        f"{SCRIPT}: {'dry-run ' if args.dry_run else ''}documents={len(outcomes)} "
        + " ".join(f"{k}={v}" for k, v in counts.items())
    )
    return 1 if counts["mismatched"] or counts["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
