#!/usr/bin/env python3
"""Build the SSE fixtures in ``eval/tests/fixtures`` from the contract models.

    PYTHONPATH=api uv run --project api python eval/scripts/make_fixture.py [--check]

Fixtures are never hand-edited: they are rendered from ``rag.contracts`` so a
schema change (and a ``SCHEMA_VERSION`` bump) regenerates them. Deterministic:
fixed ids, no timestamps, LF endings.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, date, datetime
from pathlib import Path
from uuid import UUID

from rag.contracts import (
    SCHEMA_VERSION,
    AnswerStatus,
    AskEventClaim,
    AskEventClarify,
    AskEventDebug,
    AskEventError,
    AskEventFinal,
    AskEventGap,
    AskEventMeta,
    AskEventParts,
    AskEventRetrieved,
    AskEventStatus,
    Citation,
    DebugChunk,
    ErrorCode,
    GapKind,
    Part,
    QuestionDateSource,
    RetrievedArticle,
    Rung,
    StatusCounts,
    Step,
    StopAfter,
    Timings,
    TrustSummary,
    Usage,
    Verdict,
)
from rag.messages_vi import PIPELINE_VI

FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures"
REQUEST_ID = UUID("00000000-0000-4000-8000-000000000001")
CONVERSATION_ID = UUID("00000000-0000-4000-8000-000000000002")
CHUNK_ID = UUID("00000000-0000-4000-8000-0000000000c1")
DOC_ID = UUID("00000000-0000-4000-8000-0000000000d1")
CORPUS_AS_OF = datetime(2026, 10, 1, tzinfo=UTC)


def _envelope(seq: int) -> dict:
    return {"schema_version": SCHEMA_VERSION, "request_id": REQUEST_ID, "seq": seq}


def _meta(seq: int, rung: Rung) -> AskEventMeta:
    return AskEventMeta(
        **_envelope(seq),
        rung=rung,
        config_hash="cfg0",
        git_commit="nogit:0",
        corpus_version="live",
        corpus_as_of=CORPUS_AS_OF,
        question_date=date(2025, 6, 1),
        question_date_source=QuestionDateSource.today,
        observe_only=False,
        conversation_id=CONVERSATION_ID,
    )


def _usage() -> Usage:
    return Usage(timings_ms=Timings(total=1200, time_to_first_status_ms=40))


def _trust(emoji: str, label: str, text: str) -> TrustSummary:
    return TrustSummary(emoji=emoji, label=label, text=text)


def build_streams() -> dict[str, list]:
    citation = Citation(
        chunk_id=CHUNK_ID,
        doc_id=DOC_ID,
        law_id="91/2015/QH13",
        article_id="429",
        doc_number="91/2015/QH13",
        effective_date=date(2017, 1, 1),
        display="Điều 429 Bộ luật Dân sự 2015",
    )
    retrieved = RetrievedArticle(
        chunk_id=CHUNK_ID,
        law_id="91/2015/QH13",
        article_id="429",
        title="Thời hiệu khởi kiện",
        doc_number="91/2015/QH13",
    )
    full = [
        _meta(1, Rung.prod),
        AskEventStatus(**_envelope(2), step=Step.split),
        AskEventParts(**_envelope(3), parts=[Part(part_id="p1", text="Thời hiệu khởi kiện là bao lâu?")]),
        AskEventStatus(**_envelope(4), step=Step.retrieve),
        AskEventRetrieved(**_envelope(5), articles=[retrieved]),
        AskEventStatus(**_envelope(6), step=Step.check),
        AskEventClaim(
            **_envelope(7),
            claim_id="c1",
            part_id="p1",
            text="Thời hiệu khởi kiện là ba năm.",
            verdict=Verdict.grounded,
            citations=[citation],
        ),
        AskEventGap(
            **_envelope(8),
            part_id="p1",
            kind=GapKind.domain_limited,
            text="Không tìm thấy quy định trong các văn bản đã tra cứu",
        ),
        AskEventFinal(
            **_envelope(9),
            answer_status=AnswerStatus.fully,
            trust_summary=_trust("✅", "Đủ căn cứ", "Mọi nội dung đều có căn cứ."),
            suggestions=[],
            status_counts=StatusCounts(
                articles_checked=1,
                claims_checked=1,
                segments_retrieved=1,
                docs_retrieved=1,
            ),
            documents_searched=["Bộ luật Dân sự 2015"],
            corpus_as_of=CORPUS_AS_OF,
            degraded=False,
            usage=_usage(),
        ),
    ]
    stopped = [
        _meta(1, Rung.V3),
        AskEventStatus(**_envelope(2), step=Step.retrieve),
        AskEventRetrieved(**_envelope(3), articles=[retrieved]),
        AskEventDebug(
            **_envelope(4),
            chunks=[
                DebugChunk(
                    chunk_id=CHUNK_ID,
                    file="bo_luat_dan_su_2015.pdf",
                    law_id="91/2015/QH13",
                    article_ids=["429"],
                    start_page=120,
                    end_page=121,
                    rank=1,
                    score=0.83,
                    stage="retrieve",
                )
            ],
        ),
        AskEventFinal(
            **_envelope(5),
            answer_status=None,
            trust_summary=_trust("⚠️", "Một phần", "Chạy dừng sau bước truy hồi."),
            suggestions=[],
            corpus_as_of=CORPUS_AS_OF,
            degraded=False,
            usage=_usage(),
            stopped_after=StopAfter.retrieve,
        ),
    ]
    # One stream cannot hold all 10 event types (exactly one terminal), so the runner
    # record golden uses this stream: ``full`` plus a ``debug`` event before ``final``.
    full_debug = [
        *full[:-1],
        AskEventDebug(**_envelope(9), chunks=stopped[3].chunks, rerank_top_score=0.75),
        full[-1].model_copy(update={"seq": 10}),
    ]
    clarify = [
        _meta(1, Rung.prod),
        AskEventStatus(**_envelope(2), step=Step.split),
        AskEventClarify(**_envelope(3), question_vi="Bạn muốn hỏi về lĩnh vực nào?"),
    ]
    error = [
        _meta(1, Rung.prod),
        AskEventError(
            **_envelope(2),
            code=ErrorCode.corpus_mismatch,
            message_vi=PIPELINE_VI["corpus_mismatch"],
            retryable=False,
        ),
    ]
    return {
        "full_answer": full,
        "full_answer_debug": full_debug,
        "stop_after_retrieve": stopped,
        "clarify": clarify,
        "meta_error": error,
    }


def to_sse(events: list) -> str:
    chunks = []
    for event in events:
        data = json.dumps(event.model_dump(mode="json"), ensure_ascii=False)
        chunks.append(f"event: {event.type}\ndata: {data}\n\n")
    return "".join(chunks)


def render_all() -> dict[str, str]:
    return {f"{name}.sse": to_sse(events) for name, events in build_streams().items()}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="exit 1 if a fixture is stale")
    args = parser.parse_args(argv)
    stale = []
    for filename, text in render_all().items():
        path = FIXTURES / filename
        if args.check:
            if not path.is_file() or path.read_bytes() != text.encode("utf-8"):
                stale.append(filename)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")
    if stale:
        print("stale fixtures: " + ", ".join(stale), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
