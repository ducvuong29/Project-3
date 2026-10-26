"""Gate + parse stage: cause mapping, pass-through codes, pages_without_text (AC 5-7)."""

from __future__ import annotations

import hashlib

import pytest

from rag.ingest import stages
from rag.ingest.parse import (
    FILE_TOO_LARGE,
    FILE_TOO_LARGE_REASON,
    NO_ARTICLES_FOUND,
    NO_TEXT_LAYER,
    NO_TEXT_LAYER_REASON,
    IngestFailure,
)
from rag.ingest.stages import PARSE_ERROR, run_parse

from test_worker_smoke import (  # noqa: F401 - fixtures
    chunks,
    conn,
    document_exists,
    document_row,
    index,
    job_row,
    make_mixed_pdf_bytes,
    make_pdf_bytes,
    point_count,
    public_schema,
    run_worker,
    world,
    write_pdf_lines,
)

CORRUPT = b"%PDF-1.7\nthis is not a real pdf body\n"


def no_articles_pdf() -> bytes:
    lines = ["QUỐC HỘI", "Luật số: 99/2024/QH15", "LUẬT THỬ NGHIỆM KHÔNG ĐIỀU"]
    lines += [
        f"{i}. Nội dung quy định chi tiết số {i} của văn bản thử nghiệm này."
        for i in range(1, 12)
    ]
    return write_pdf_lines(lines)


def test_a_corrupt_pdf_is_parse_error_with_the_pinned_cause(conn, world) -> None:
    doc_id = world.document(content_hash=hashlib.sha256(CORRUPT).hexdigest())

    with pytest.raises(IngestFailure) as info:
        run_parse(conn, doc_id, CORRUPT)

    failure = info.value
    assert failure.failure_code == PARSE_ERROR
    assert failure.detail["cause"] == "unreadable"
    assert failure.detail["parse_failure_code"] == NO_ARTICLES_FOUND
    doc = document_row(doc_id)
    assert (doc["pages_unindexed"], doc["pages_unindexed_pages"]) == (0, [])


def test_a_pdf_without_articles_keeps_no_articles_found(conn, world) -> None:
    data = no_articles_pdf()
    doc_id = world.document(content_hash=hashlib.sha256(data).hexdigest())

    with pytest.raises(IngestFailure) as info:
        run_parse(conn, doc_id, data)

    assert info.value.failure_code == NO_ARTICLES_FOUND
    assert info.value.detail["cause"] == "no_headings"
    assert "parse_failure_code" not in info.value.detail


@pytest.mark.parametrize(
    ("code", "reason"), [(FILE_TOO_LARGE, FILE_TOO_LARGE_REASON), (NO_TEXT_LAYER, NO_TEXT_LAYER_REASON)]
)
def test_gate_codes_pass_through_unchanged(conn, world, monkeypatch, code, reason) -> None:
    doc_id = world.document(content_hash="b" * 64)
    raised = IngestFailure(code, reason, {"cause": "gate-fixture", "text_pages": 0})

    def fake_parse(path):
        raise raised

    monkeypatch.setattr(stages, "parse_pdf", fake_parse)
    with pytest.raises(IngestFailure) as info:
        run_parse(conn, doc_id, b"not inspected")
    assert info.value is raised
    assert info.value.failure_code == code
    assert "parse_failure_code" not in info.value.detail


def test_two_pages_without_a_text_layer_are_recorded_exactly(conn, world) -> None:
    data = make_mixed_pdf_bytes()
    doc_id = world.document(content_hash=hashlib.sha256(data).hexdigest())

    result = run_parse(conn, doc_id, data)

    assert result.pages_without_text == [19, 20]
    doc = document_row(doc_id)
    assert doc["pages_unindexed"] == 2
    assert doc["pages_unindexed_pages"] == [19, 20]


def test_a_failed_parse_leaves_the_recorded_pages_untouched(conn, world) -> None:
    doc_id = world.document(content_hash=hashlib.sha256(CORRUPT).hexdigest())
    conn.execute(
        "UPDATE public.documents SET pages_unindexed = 3, pages_unindexed_pages = %s WHERE doc_id = %s",
        ([7, 8, 9], doc_id),
    )

    with pytest.raises(IngestFailure):
        run_parse(conn, doc_id, CORRUPT)

    doc = document_row(doc_id)
    assert (doc["pages_unindexed"], doc["pages_unindexed_pages"]) == (3, [7, 8, 9])


def test_a_worker_level_scan_without_text_records_the_gate_stage(index, world, tmp_path) -> None:
    from fixtures.make_synthetic_pdfs import make_scanned_pdf

    path = tmp_path / "scanned.pdf"
    make_scanned_pdf(path, n_pages=2)
    data = path.read_bytes()
    doc_id = world.document(pdf=data)
    job_id = world.job(doc_id)

    assert run_worker(doc_id, data, index=index) == 0

    row = job_row(job_id)
    assert (row["state"], row["stage"], row["failure_code"]) == ("failed", "gate", NO_TEXT_LAYER)
    assert row["detail"]["text_pages"] == 0 and row["detail"]["non_blank_pages"] == 2
    assert chunks(doc_id) == []
    assert point_count(index) == 0
    # Cleanup removes the failed document, leaving only the failed job row.
    assert not document_exists(doc_id)


def test_a_worker_level_corrupt_pdf_records_the_parse_stage(index, world) -> None:
    doc_id = world.document(pdf=CORRUPT)
    job_id = world.job(doc_id)

    assert run_worker(doc_id, CORRUPT, index=index) == 0

    row = job_row(job_id)
    assert (row["state"], row["stage"], row["failure_code"]) == ("failed", "parse", PARSE_ERROR)
    assert row["detail"]["cause"] == "unreadable"
    assert chunks(doc_id) == []


def test_a_healthy_parse_records_the_successful_path(conn, world) -> None:
    data = make_pdf_bytes("parse-ok")
    doc_id = world.document(content_hash=hashlib.sha256(data).hexdigest())
    result = run_parse(conn, doc_id, data)
    assert [article.article_id for article in result.index.articles] == ["1", "2"]
    assert result.pages_without_text == []
