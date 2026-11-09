"""Story 3.3c: week-4 checkpoint runs, fixtures, percentiles and report.

The gate tests serve generated SSE over ``httpx.MockTransport``; the latency
tests inject ``AskOutcome`` objects directly. No network and no model call.
"""

from __future__ import annotations

import ast
import json
import unicodedata
import uuid
from pathlib import Path

import httpx
import pytest
from rag.contracts import SCHEMA_VERSION, AskEvent, validate_stream
from rag.text import strip_diacritics

import ask_client
import week4_checkpoint as week4

EVAL = Path(__file__).resolve().parents[1]
NOW = "2026-10-01T00:00:00Z"
REQ = "00000000-0000-4000-8000-000000000001"


# --------------------------------------------------------------------------- #
# Event builders
# --------------------------------------------------------------------------- #
def _event(kind: str, seq: int, **fields) -> dict:
    return {
        "schema_version": SCHEMA_VERSION,
        "request_id": REQ,
        "seq": seq,
        "type": kind,
        **fields,
    }


def _usage(tokens: dict | None = None, timings: dict | None = None) -> dict:
    return {
        "timings_ms": timings or {"total": 100, "time_to_first_status_ms": 10},
        "tokens": tokens or {},
        "parse_failures": {},
        "cache_hits": {},
    }


def _chunk(
    rank: int,
    *,
    law_id: str = "91/2015/QH13",
    article_ids: tuple[str, ...] = ("429",),
    file: str = "a.pdf",
    page: int = 10,
) -> dict:
    return {
        "chunk_id": str(uuid.UUID(int=rank)),
        "file": file,
        "law_id": law_id,
        "article_ids": list(article_ids),
        "start_page": page,
        "end_page": page,
        "rank": rank,
        "score": 0.9,
        "stage": "retrieve",
    }


def _meta() -> dict:
    return _event(
        "meta",
        1,
        rung="V0",
        config_hash="cfg-test",
        git_commit="abc123",
        corpus_version="live",
        corpus_as_of=NOW,
        question_date="2025-06-01",
        question_date_source="request",
        observe_only=False,
    )


def _final(
    *,
    answer_status: str | None,
    stopped_after: str | None = None,
    tokens=None,
    timings=None,
    degraded=False,
) -> dict:
    return _event(
        "final",
        5,
        answer_status=answer_status,
        trust_summary={"emoji": "✅", "label": "Đầy đủ", "text": "Câu trả lời đầy đủ."},
        suggestions=[],
        message_vi=None,
        status_counts=None,
        interpretation=None,
        documents_searched=None,
        corpus_as_of=NOW,
        degraded=degraded,
        usage=_usage(tokens, timings),
        stopped_after=stopped_after,
        eval=None,
    )


def _stop_after_events(chunks: list[dict], *, tokens: dict | None = None) -> list[dict]:
    return [
        _meta(),
        _event("status", 2, step="retrieve"),
        _event("retrieved", 3, articles=[]),
        _event("debug", 4, chunks=chunks),
        _final(answer_status=None, stopped_after="retrieve", tokens=tokens),
    ]


def _full_events(
    *,
    answer_status: str = "fully",
    tokens: dict | None = None,
    timings: dict | None = None,
    chunks: list[dict] | None = None,
    debug: bool = True,
    degraded: bool = False,
) -> list[dict]:
    events = [
        _meta(),
        _event("status", 2, step="retrieve"),
        _event("retrieved", 3, articles=[]),
    ]
    seq = 4
    if debug:
        events.append(_event("debug", seq, chunks=chunks or [_chunk(1)]))
        seq += 1
    events.append(
        _event(
            "final",
            seq,
            answer_status=answer_status,
            trust_summary={"emoji": "✅", "label": "Đầy đủ", "text": "Câu trả lời đầy đủ."},
            suggestions=[],
            message_vi=None,
            status_counts=None,
            interpretation=None,
            documents_searched=None,
            corpus_as_of=NOW,
            degraded=degraded,
            usage=_usage(tokens, timings),
            stopped_after=None,
            eval=None,
        )
    )
    return events


def _error_events() -> list[dict]:
    return [
        _meta(),
        _event(
            "error",
            2,
            code="generation_failed",
            message_vi="Sinh câu trả lời thất bại.",
            retryable=True,
        ),
    ]


def _outcome(
    events: list[dict], *, first_status_s: float | None = 0.05
) -> ask_client.AskOutcome:
    validate_stream(events)
    return ask_client.AskOutcome(
        events=[AskEvent.model_validate(event) for event in events],
        http_status=200,
        error=None,
        first_status_s=first_status_s,
    )


def _sse(events: list[dict]) -> str:
    return "".join(
        f"event: {event['type']}\ndata: {json.dumps(event, ensure_ascii=False)}\n\n"
        for event in events
    )


# --------------------------------------------------------------------------- #
# Fake app and dev files
# --------------------------------------------------------------------------- #
def _ask_handler(
    chunks_by_question: dict[str, list[dict]],
    *,
    seen: list[dict] | None = None,
    bad_grammar: set[str] | None = None,
    http_500: set[str] | None = None,
):
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        if seen is not None:
            seen.append(body)
        question = body["question"]
        if http_500 and question in http_500:
            return httpx.Response(
                500,
                json={"code": "internal", "message_vi": "Lỗi.", "retryable": False},
            )
        if bad_grammar and question in bad_grammar:
            return httpx.Response(
                200,
                text=_sse([_meta()]),
                headers={"content-type": "text/event-stream"},
            )
        events = _stop_after_events(
            chunks_by_question.get(question, []),
            tokens={"split_prompt": 5, "split_completion": 3},
        )
        return httpx.Response(
            200,
            text=_sse(events),
            headers={"content-type": "text/event-stream"},
        )

    return handler


def _client(handler) -> httpx.Client:
    return httpx.Client(
        transport=httpx.MockTransport(handler), base_url="http://ask.test"
    )


def _call(client: httpx.Client):
    def call(body: dict) -> ask_client.AskOutcome:
        return ask_client.stream_ask(client, body, jwt="jwt", eval_key="key")

    return call


def _dev_item(
    qid: str,
    question: str,
    *,
    question_type: str = "alqac",
    domain: str = "dan_su",
    evidence: list[dict] | None = None,
    source: str = "alqac_2022_training",
) -> dict:
    return {
        "id": qid,
        "question": question,
        "question_type": question_type,
        "domain": domain,
        "source": source,
        "split": "dev",
        "question_date": "2025-06-01",
        "evidence": evidence or [],
    }


def _write(path: Path, payload) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return path


def _three_items(path: Path) -> Path:
    evidence1 = {
        "law_id": "91/2015/QH13",
        "article_id": "429",
        "file": "a.pdf",
        "start_page": 10,
        "end_page": 11,
    }
    evidence2 = {
        "law_id": "15/2015/QH13",
        "article_id": "1",
        "file": "b.pdf",
        "start_page": 3,
        "end_page": 3,
    }
    items = [
        _dev_item("q1", "Câu hỏi một", evidence=[evidence1]),
        _dev_item(
            "q2",
            "Câu hỏi hai",
            question_type="everyday",
            domain="hon_nhan_gia_dinh",
            evidence=[evidence2],
        ),
        _dev_item("q3", "Câu hỏi ba", evidence=[]),
    ]
    return _write(path, items)


def _fixture_items(tmp_path: Path, ids: list[str]) -> Path:
    return _write(tmp_path / "fixture.json", {"ids": ids})


def _has_key(value, key: str) -> bool:
    if isinstance(value, dict):
        return key in value or any(_has_key(item, key) for item in value.values())
    if isinstance(value, list):
        return any(_has_key(item, key) for item in value)
    return False


def test_request_rung_defaults_to_v0_and_can_be_overridden():
    item = {"question": "Câu hỏi", "question_date": "2025-06-01"}
    assert week4._body(item, debug=True)["rung"] == "V0"
    assert week4._body(item, debug=True, rung="V3")["rung"] == "V3"


def _has_diacritics(value: str) -> bool:
    return (
        "đ" in value
        or "Đ" in value
        or any(
            unicodedata.combining(char)
            for char in unicodedata.normalize("NFD", value)
        )
    )


def _stripped_text_values(row: dict) -> list[str]:
    values = [row["question"]]
    for part in row.get("parts", []):
        for key in ("text", "answer"):
            value = part.get(key)
            if isinstance(value, str):
                values.append(value)
        key_facts = part.get("key_facts")
        if isinstance(key_facts, list):
            values.extend(value for value in key_facts if isinstance(value, str))
    return values


# --------------------------------------------------------------------------- #
# Fixtures
# --------------------------------------------------------------------------- #
def test_make_fixtures_is_deterministic_and_dev20_has_no_question_text(tmp_path):
    paths_a = week4.make_fixtures(fixtures_dir=tmp_path / "first")
    paths_b = week4.make_fixtures(fixtures_dir=tmp_path / "second")
    assert [path.name for path in paths_a] == [
        "dev20.json",
        "dev_nodiacritics.json",
        "latency30.json",
    ]
    for left, right in zip(paths_a, paths_b):
        assert left.read_bytes() == right.read_bytes()
        assert b"\r\n" not in left.read_bytes()

    dev20 = json.loads(paths_a[0].read_text(encoding="utf-8"))
    latency = json.loads(paths_a[2].read_text(encoding="utf-8"))
    assert dev20["count"] == 20
    assert latency["count"] == 30
    assert dev20["ids"] == latency["ids"][:20]
    assert not _has_key(dev20, "question")
    assert not _has_key(latency, "question")
    assert dev20["source"]["path"] == "work/questions/eval_v2/dev.json"
    assert dev20["source"]["git_blob_sha1"] == week4.git_blob_sha1(
        week4.DEV_QUESTIONS
    )


def test_nodiacritics_fixture_is_self_written_only(tmp_path):
    paths = week4.make_fixtures(fixtures_dir=tmp_path)
    (fixtures_path,) = [path for path in paths if path.name == "dev_nodiacritics.json"]
    rows = json.loads(fixtures_path.read_text(encoding="utf-8"))
    dev = json.loads(week4.DEV_QUESTIONS.read_text(encoding="utf-8"))
    by_id = {str(item["id"]): item for item in dev}
    self_written = {
        str(item["id"]) for item in dev if item.get("source") == "self_written"
    }
    assert len(rows) == len(self_written) == 185
    assert {row["source_id"] for row in rows} == self_written
    for row in rows:
        assert row["id"] == f"{row['source_id']}-nd"
        original = by_id[row["source_id"]]
        assert original["source"] == "self_written"
        assert row["question"] == strip_diacritics(original["question"])
        assert row["evidence"] == (original.get("evidence") or [])
        for value in _stripped_text_values(row):
            assert not _has_diacritics(value), (row["id"], value)
        if "parts" in original:
            assert [part["part_id"] for part in row["parts"]] == [
                part["part_id"] for part in original["parts"]
            ]
            assert [part["answerable"] for part in row["parts"]] == [
                part["answerable"] for part in original["parts"]
            ]
            assert [part.get("evidence") for part in row["parts"]] == [
                part.get("evidence") for part in original["parts"]
            ]
            assert [part.get("context_evidence") for part in row["parts"]] == [
                part.get("context_evidence") for part in original["parts"]
            ]
    assert len([row for row in rows if "parts" in row]) == 25


def test_selection_order_is_id_sorted_round_robin():
    dev = json.loads(week4.DEV_QUESTIONS.read_text(encoding="utf-8"))
    order = week4.selection_order(dev)
    assert len(order) == 215
    assert all(
        item["domain"] in week4.CF_DOMAINS and item["evidence"] for item in order
    )
    types = [item["question_type"] for item in order]
    assert types[:7] == sorted(set(types))
    assert types[7] == types[0]
    for question_type in set(types):
        ids = [
            str(item["id"]) for item in order if item["question_type"] == question_type
        ]
        assert ids == sorted(ids)
    assert [week4._item_id(item) for item in order] == [
        week4._item_id(item)
        for item in week4.selection_order(list(reversed(dev)))
    ]


def test_git_blob_sha1_uses_canonical_lf(tmp_path):
    path = tmp_path / "blob.txt"
    path.write_bytes(b"hello\n")
    assert week4.git_blob_sha1(path) == "ce013625030ba8dba906f756967f9e9ca394464a"
    path.write_bytes(b"hello\r\n")
    assert week4.git_blob_sha1(path) == "ce013625030ba8dba906f756967f9e9ca394464a"


# --------------------------------------------------------------------------- #
# Gate
# --------------------------------------------------------------------------- #
def test_gate_scores_debug_chunks_with_the_shared_scorer(tmp_path):
    dev = _three_items(tmp_path / "dev.json")
    seen: list[dict] = []
    chunks = {
        "Câu hỏi một": [
            _chunk(1, article_ids=("429",)),
            _chunk(2, article_ids=("429",)),
        ],
        "Câu hỏi hai": [
            _chunk(
                1, law_id="99/2000/QH10", article_ids=("999",), file="c.pdf", page=1
            ),
            _chunk(
                2, law_id="15/2015/QH13", article_ids=("1",), file="b.pdf", page=3
            ),
        ],
    }
    handler = _ask_handler(chunks, seen=seen)
    out_path = tmp_path / "dev527-v0-2026-11-02.json"
    with _client(handler) as client:
        artifact = week4.run_gate(
            call=_call(client),
            out_path=out_path,
            backend_url="http://ask.test",
            collection="live__fixed__word",
            date="2026-11-02",
            dev_path=dev,
        )

    assert [body["question"] for body in seen] == ["Câu hỏi một", "Câu hỏi hai"]
    assert all(body["rung"] == "V0" for body in seen)
    assert all(body["stop_after"] == "retrieve" for body in seen)
    assert all(body["debug"] is True for body in seen)
    assert all(body["stage_cache"] is False for body in seen)
    assert all(body["question_date"] == "2025-06-01" for body in seen)

    assert artifact["label"] == "descriptive"
    assert artifact["run"] == "dev527-v0"
    assert artifact["rung"] == "V0"
    assert artifact["config_hash"] == "cfg-test"
    assert artifact["git_commit"] == "abc123"
    assert artifact["corpus_as_of"].startswith("2026-10-01T00:00:00")
    assert artifact["collection"] == "live__fixed__word"
    assert artifact["backend_url"] == "http://ask.test"
    assert artifact["stage_cache"] is False
    assert artifact["n_items"] == 2
    assert artifact["n_unanswerable"] == 1
    assert artifact["n_scored"] == 2
    assert artifact["n_failed"] == 0
    assert artifact["llm_tokens_total"] == 16
    assert all(row["stopped_after"] == "retrieve" for row in artifact["items"])

    overall = artifact["metrics"]["article"]["overall"]
    assert overall["n"] == 2
    assert overall["recall"] == pytest.approx(1.0)
    assert overall["mrr"] == pytest.approx(0.75)
    assert overall["hit"] == pytest.approx(1.0)
    by_type = artifact["metrics"]["article"]["by_question_type"]
    assert by_type["alqac"]["recall"] == pytest.approx(1.0)
    assert by_type["alqac"]["mrr"] == pytest.approx(1.0)
    assert by_type["everyday"]["recall"] == pytest.approx(1.0)
    assert by_type["everyday"]["mrr"] == pytest.approx(0.5)

    expected_run = {
        "q1": [
            {
                "law_id": "91/2015/QH13",
                "article_ids": ["429"],
                "file": "a.pdf",
                "start_page": 10,
                "end_page": 10,
                "stage": "retrieve",
            },
            {
                "law_id": "91/2015/QH13",
                "article_ids": ["429"],
                "file": "a.pdf",
                "start_page": 10,
                "end_page": 10,
                "stage": "retrieve",
            },
        ],
        "q2": [
            {
                "law_id": "99/2000/QH10",
                "article_ids": ["999"],
                "file": "c.pdf",
                "start_page": 1,
                "end_page": 1,
                "stage": "retrieve",
            },
            {
                "law_id": "15/2015/QH13",
                "article_ids": ["1"],
                "file": "b.pdf",
                "start_page": 3,
                "end_page": 3,
                "stage": "retrieve",
            },
        ],
    }
    expected_gold = {
        "q1": [{"law_id": "91/2015/QH13", "article_id": "429"}],
        "q2": [{"law_id": "15/2015/QH13", "article_id": "1"}],
    }
    expected = week4.mean_metrics(
        week4.retrieval_metrics(expected_run, expected_gold, week4.K)
    )
    assert overall["recall"] == pytest.approx(expected["recall"])
    assert overall["mrr"] == pytest.approx(expected["mrr"])
    assert overall["hit"] == pytest.approx(expected["hit"])
    assert overall["ndcg"] == pytest.approx(expected["ndcg"])

    assert json.loads(out_path.read_text(encoding="utf-8")) == artifact


def test_retrieve_ranked_keeps_duplicates_and_sort_order():
    events = _stop_after_events(
        [
            _chunk(2, article_ids=("429",)),
            _chunk(1, article_ids=("429",)),
        ]
    )
    ranked = week4._retrieve_ranked(_outcome(events))
    assert [row["article_ids"] for row in ranked] == [["429"], ["429"]]
    assert [row["file"] for row in ranked] == ["a.pdf", "a.pdf"]


def test_gate_pdf_mode_is_labelled_diagnostic(tmp_path, monkeypatch, capsys):
    dev = _three_items(tmp_path / "dev.json")
    chunks = {
        "Câu hỏi một": [_chunk(1, article_ids=("429",), page=10)],
        "Câu hỏi hai": [
            _chunk(1, law_id="99/2000/QH10", article_ids=("999",), file="c.pdf", page=1),
            _chunk(2, law_id="15/2015/QH13", article_ids=("1",), file="b.pdf", page=3),
        ],
    }
    handler = _ask_handler(chunks)
    runs = tmp_path / "runs"
    monkeypatch.setattr(week4, "RUNS", runs)
    monkeypatch.setattr(week4, "DEV_QUESTIONS", dev)
    factory = lambda base_url: httpx.Client(  # noqa: E731
        transport=httpx.MockTransport(handler), base_url=base_url
    )
    code = week4.main(
        [
            "gate",
            "--mode",
            "pdf",
            "--base-url",
            "http://ask.test",
            "--jwt",
            "jwt",
            "--eval-key",
            "key",
            "--date",
            "2026-11-02",
        ],
        client_factory=factory,
    )
    assert code == 0
    stdout = capsys.readouterr().out
    assert "mode=pdf (diagnostic)" in stdout
    assert "recall@" not in stdout

    artifact = json.loads(
        (runs / "dev527-v0-2026-11-02.json").read_text(encoding="utf-8")
    )
    assert artifact["mode"] == "pdf (diagnostic)"
    assert set(artifact["metrics"]) == {"pdf (diagnostic)"}
    assert "article" not in artifact["metrics"]
    assert not _has_key(artifact, "recall@")


def test_bad_stream_and_http_error_are_failed_items_and_the_run_continues(tmp_path):
    items = [
        _dev_item(
            "q1",
            "Câu hỏi một",
            evidence=[
                {
                    "law_id": "91/2015/QH13",
                    "article_id": "429",
                    "file": "a.pdf",
                    "start_page": 10,
                    "end_page": 11,
                }
            ],
        ),
        _dev_item(
            "q2",
            "Câu hỏi hai",
            evidence=[
                {
                    "law_id": "15/2015/QH13",
                    "article_id": "1",
                    "file": "b.pdf",
                    "start_page": 3,
                    "end_page": 3,
                }
            ],
        ),
        _dev_item(
            "q3",
            "Câu hỏi ba",
            evidence=[
                {
                    "law_id": "15/2015/QH13",
                    "article_id": "2",
                    "file": "b.pdf",
                    "start_page": 4,
                    "end_page": 4,
                }
            ],
        ),
    ]
    dev = _write(tmp_path / "dev.json", items)
    seen: list[dict] = []
    chunks = {"Câu hỏi một": [_chunk(1, article_ids=("429",))]}
    handler = _ask_handler(
        chunks,
        seen=seen,
        bad_grammar={"Câu hỏi hai"},
        http_500={"Câu hỏi ba"},
    )
    with _client(handler) as client:
        artifact = week4.run_gate(
            call=_call(client),
            out_path=tmp_path / "out.json",
            backend_url="http://ask.test",
            collection="live__fixed__word",
            date="2026-11-02",
            dev_path=dev,
        )
    assert [body["question"] for body in seen] == [
        "Câu hỏi một",
        "Câu hỏi hai",
        "Câu hỏi ba",
    ]
    assert artifact["n_items"] == 3
    assert artifact["n_scored"] == 1
    assert artifact["n_failed"] == 2
    reasons = {row["id"]: row["reason"] for row in artifact["failed"]}
    assert "exactly one terminal" in reasons["q2"]
    assert reasons["q3"] == "http 500: internal"
    assert artifact["metrics"]["article"]["overall"]["n"] == 1
    assert artifact["metrics"]["article"]["overall"]["recall"] == pytest.approx(1.0)


def test_gate_requires_jwt_and_eval_key(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(week4, "RUNS", tmp_path)
    assert week4.main(["gate", "--eval-key", "key"], environ={}) == 2
    assert "EVAL_JWT" in capsys.readouterr().err
    assert week4.main(["gate", "--jwt", "jwt"], environ={}) == 2
    assert "EVAL_KEY" in capsys.readouterr().err


def test_gate_rejects_a_non_fixed_collection_before_the_network(tmp_path, monkeypatch):
    monkeypatch.setattr(week4, "RUNS", tmp_path)
    code = week4.main(
        [
            "gate",
            "--jwt",
            "jwt",
            "--eval-key",
            "key",
            "--collection",
            "live__article__word",
        ],
        environ={},
    )
    assert code == 2


# --------------------------------------------------------------------------- #
# No-diacritics and dev20 runs
# --------------------------------------------------------------------------- #
def test_nodiacritics_run_uses_the_stripped_fixture(tmp_path):
    fixture = _write(
        tmp_path / "dev_nodiacritics.json",
        [
            {
                "id": "self-1-nd",
                "source_id": "self-1",
                "question": "cau hoi khong dau",
                "question_type": "alqac",
                "domain": "dan_su",
                "source": "self_written",
                "question_date": "2025-06-01",
                "evidence": [
                    {
                        "law_id": "91/2015/QH13",
                        "article_id": "429",
                        "file": "a.pdf",
                        "start_page": 10,
                        "end_page": 10,
                    }
                ],
            }
        ],
    )
    seen: list[dict] = []

    def call(body: dict) -> ask_client.AskOutcome:
        seen.append(body)
        return _outcome(
            _stop_after_events(
                [_chunk(1, article_ids=("429",))],
                tokens={"split_prompt": 5, "split_completion": 3},
            )
        )

    artifact = week4.run_nodiacritics(
        call=call,
        out_path=tmp_path / "nd.json",
        backend_url="http://ask.test",
        collection="live__fixed__word",
        date="2026-11-02",
        fixture_path=fixture,
    )
    assert seen[0]["question"] == "cau hoi khong dau"
    assert all(body["question_date"] == "2025-06-01" for body in seen)
    assert artifact["run"] == "dev-nodiacritics-v0"
    assert artifact["source_fixture"].endswith("dev_nodiacritics.json")
    assert artifact["scope"] == "self-written Dev items, diacritics stripped"
    assert artifact["n_items"] == 1
    assert artifact["n_scored"] == 1
    assert artifact["n_failed"] == 0
    assert artifact["metrics"]["article"]["overall"]["recall"] == pytest.approx(1.0)


def test_dev20_records_statuses_tokens_and_end_to_end_scores(tmp_path):
    evidence1 = {
        "law_id": "91/2015/QH13",
        "article_id": "429",
        "file": "a.pdf",
        "start_page": 10,
        "end_page": 10,
    }
    evidence2 = {
        "law_id": "15/2015/QH13",
        "article_id": "1",
        "file": "b.pdf",
        "start_page": 3,
        "end_page": 3,
    }
    dev = _write(
        tmp_path / "dev.json",
        [
            _dev_item("q1", "Câu hỏi một", evidence=[evidence1]),
            _dev_item("q2", "Câu hỏi hai", evidence=[evidence2]),
        ],
    )
    fixture = _fixture_items(tmp_path, ["q1", "q2"])
    seen: list[dict] = []

    def call(body: dict) -> ask_client.AskOutcome:
        seen.append(body)
        if body["question"] == "Câu hỏi hai":
            return _outcome(_error_events(), first_status_s=None)
        return _outcome(
            _full_events(
                tokens={"split_prompt": 5, "split_completion": 3},
                chunks=[_chunk(1, article_ids=("429",))],
            )
        )

    artifact = week4.run_dev20(
        call=call,
        out_path=tmp_path / "dev20.json",
        backend_url="http://ask.test",
        collection="live__fixed__word",
        date="2026-11-02",
        fixture_path=fixture,
        dev_path=dev,
    )
    assert all(body["debug"] is True for body in seen)
    assert all(body["stage_cache"] is False for body in seen)
    assert all("stop_after" not in body for body in seen)
    assert all(body["question_date"] == "2025-06-01" for body in seen)
    assert artifact["n_items"] == 2
    assert artifact["n_scored"] == 1
    assert artifact["n_failed"] == 1
    assert artifact["failed"][0]["id"] == "q2"
    assert artifact["failed"][0]["reason"] == "error event: generation_failed"
    assert artifact["answer_status_counts"] == {"fully": 1}
    assert artifact["llm_tokens_total"] == 8
    assert artifact["items"][0]["tokens"] == {"split_prompt": 5, "split_completion": 3}
    assert artifact["metrics"]["article"]["overall"]["recall"] == pytest.approx(1.0)


# --------------------------------------------------------------------------- #
# Latency
# --------------------------------------------------------------------------- #
def test_nearest_rank_uses_ceil_p_n():
    assert week4.nearest_rank([], 0.5) is None
    assert week4.nearest_rank([10, 20, 30], 0.50) == 20
    assert week4.nearest_rank([10, 20, 30], 0.95) == 30
    values = list(range(1, 101))
    assert week4.nearest_rank(values, 0.50) == 50
    assert week4.nearest_rank(values, 0.95) == 95
    with pytest.raises(ValueError):
        week4.nearest_rank([1], 0)


def test_aggregate_latency_percentiles_and_exclusions():
    samples = [
        week4.LatencySample(
            id=f"q{i:03d}",
            first_status_s=i / 1000,
            timings_ms={key: i for key in week4.TIMING_KEYS},
        )
        for i in range(1, 31)
    ]
    aggregate = week4.aggregate_latency(samples)
    assert set(aggregate["p50_p95"]) == set(week4.TIMING_KEYS)
    for key in week4.TIMING_KEYS:
        assert aggregate["p50_p95"][key] == {"n": 30, "p50_ms": 15, "p95_ms": 29}
    assert aggregate["client_first_status_ms"] == {
        "n": 30,
        "p50_ms": 15.0,
        "p95_ms": 29.0,
        "max_ms": 30.0,
    }
    assert aggregate["n_usable"] == 30
    assert aggregate["n_failed"] == 0
    assert aggregate["n_degraded"] == 0
    assert aggregate["slow_ids"] == []

    mixed = week4.aggregate_latency(
        [
            week4.LatencySample(
                id="ok",
                first_status_s=0.1,
                timings_ms={key: 10 for key in week4.TIMING_KEYS},
            ),
            week4.LatencySample(
                id="slow-degraded",
                first_status_s=3.5,
                timings_ms={key: 1000 for key in week4.TIMING_KEYS},
                degraded=True,
            ),
            week4.LatencySample(
                id="failed",
                first_status_s=4.0,
                timings_ms=None,
                error="http 500: internal",
            ),
        ]
    )
    assert mixed["n_usable"] == 1
    assert mixed["n_degraded"] == 1
    assert mixed["n_failed"] == 1
    assert mixed["p50_p95"]["total"] == {"n": 1, "p50_ms": 10, "p95_ms": 10}
    assert mixed["client_first_status_ms"] == {
        "n": 1,
        "p50_ms": 100.0,
        "p95_ms": 100.0,
        "max_ms": 100.0,
    }
    assert mixed["slow_ids"] == ["slow-degraded", "failed"]


def _latency_items(tmp_path: Path, count: int) -> tuple[Path, Path]:
    items = [
        _dev_item(f"q{i:03d}", f"Câu hỏi {i}", evidence=[])
        for i in range(1, count + 1)
    ]
    dev = _write(tmp_path / "dev.json", items)
    fixture = _fixture_items(tmp_path, [item["id"] for item in items])
    return dev, fixture


def test_run_latency_writes_all_timing_keys_and_excludes_the_warm_up(tmp_path):
    dev, fixture = _latency_items(tmp_path, 30)
    seen: list[dict] = []

    def call(body: dict) -> ask_client.AskOutcome:
        seen.append(body)
        index = int(body["question"].rsplit(" ", 1)[-1])
        timings = {key: index for key in week4.TIMING_KEYS}
        return _outcome(
            _full_events(timings=timings, debug=False), first_status_s=index / 1000
        )

    artifact = week4.run_latency(
        call=call,
        out_path=tmp_path / "week4-latency-2026-11-02.json",
        backend_url="http://ask.test",
        collection="live__fixed__word",
        date="2026-11-02",
        fixture_path=fixture,
        dev_path=dev,
    )
    assert len(seen) == 31
    assert all(body["debug"] is False for body in seen)
    assert all(body["stage_cache"] is False for body in seen)
    assert all(body["rung"] == "V0" for body in seen)
    assert all("stop_after" not in body for body in seen)
    assert all(body["question_date"] == "2025-06-01" for body in seen)
    assert artifact["n_requests"] == 30
    assert artifact["n_warmup_excluded"] == 1
    assert artifact["cold_start_excluded"] is True
    assert artifact["stage_cache"] is False
    assert artifact["threshold_ms"] == 3000
    assert artifact["percentile_method"] == week4.PERCENTILE_METHOD
    assert artifact["deviation"] == week4.DEVIATION
    assert artifact["n_usable"] == 30
    assert artifact["n_failed"] == 0
    assert artifact["n_degraded"] == 0
    assert artifact["slow_ids"] == []
    assert set(artifact["p50_p95"]) == set(week4.TIMING_KEYS)
    for row in artifact["p50_p95"].values():
        assert row == {"n": 30, "p50_ms": 15, "p95_ms": 29}
    assert artifact["client_first_status_ms"]["p50_ms"] == 15.0
    assert artifact["client_first_status_ms"]["p95_ms"] == 29.0


def test_run_latency_excludes_failed_and_degraded_requests(tmp_path):
    dev, fixture = _latency_items(tmp_path, 3)

    def call(body: dict) -> ask_client.AskOutcome:
        index = int(body["question"].rsplit(" ", 1)[-1])
        if index == 2:
            return ask_client.AskOutcome(
                events=[],
                http_status=503,
                error="http 503: unavailable",
                first_status_s=None,
            )
        timings = {key: index for key in week4.TIMING_KEYS}
        return _outcome(
            _full_events(timings=timings, debug=False, degraded=index == 3),
            first_status_s=index / 10,
        )

    artifact = week4.run_latency(
        call=call,
        out_path=tmp_path / "latency.json",
        backend_url="http://ask.test",
        collection="live__fixed__word",
        date="2026-11-02",
        fixture_path=fixture,
        dev_path=dev,
    )
    assert artifact["n_requests"] == 3
    assert artifact["n_usable"] == 1
    assert artifact["n_failed"] == 1
    assert artifact["n_degraded"] == 1
    assert artifact["failed"] == [{"id": "q002", "reason": "http 503: unavailable"}]
    assert artifact["degraded_ids"] == ["q003"]
    assert artifact["p50_p95"]["total"]["n"] == 1
    assert artifact["slow_ids"] == []


def test_latency_cli_exits_one_on_a_slow_first_status(tmp_path, monkeypatch):
    dev, _ = _latency_items(tmp_path, 2)
    fixture = _write(tmp_path / "latency30.json", {"ids": ["q001", "q002"]})
    runs = tmp_path / "runs"
    monkeypatch.setattr(week4, "RUNS", runs)
    monkeypatch.setattr(week4, "FIXTURES", tmp_path)
    monkeypatch.setattr(week4, "DEV_QUESTIONS", dev)

    def fake_stream_ask(client, body, *, jwt, eval_key):
        index = int(body["question"].rsplit(" ", 1)[-1])
        return _outcome(
            _full_events(debug=False),
            first_status_s=3.1 if index == 1 else 0.01,
        )

    monkeypatch.setattr(week4, "stream_ask", fake_stream_ask)
    factory = lambda base_url: httpx.Client(  # noqa: E731
        transport=httpx.MockTransport(lambda request: httpx.Response(200)),
        base_url=base_url,
    )
    code = week4.main(
        [
            "latency",
            "--jwt",
            "jwt",
            "--eval-key",
            "key",
            "--date",
            "2026-11-02",
        ],
        client_factory=factory,
    )
    assert code == 1
    artifact_path = runs / "week4-latency-2026-11-02.json"
    assert artifact_path.exists()
    artifact = json.loads(artifact_path.read_text(encoding="utf-8"))
    assert artifact["slow_ids"] == ["q001"]


# --------------------------------------------------------------------------- #
# Report
# --------------------------------------------------------------------------- #
def _metrics_block(n: int = 2) -> dict:
    return {
        "overall": {"n": n, "recall": 1.0, "mrr": 0.75, "hit": 1.0, "ndcg": 0.5},
        "by_question_type": {
            "alqac": {"n": n, "recall": 1.0, "mrr": 0.75, "hit": 1.0, "ndcg": 0.5}
        },
    }


def _artifact_base(run: str) -> dict:
    return {
        "label": "descriptive",
        "run": run,
        "date": "2026-11-02",
        "rung": "V0",
        "config_hash": "cfg-test",
        "git_commit": "abc123",
        "collection": "live__fixed__word",
        "corpus_as_of": "2026-10-01T00:00:00+00:00",
        "backend_url": "http://ask.test",
        "stage_cache": False,
    }


def _write_report_artifacts(runs: Path) -> None:
    gate = {
        **_artifact_base("dev527-v0"),
        "k": 5,
        "mode": "article",
        "n_items": 527,
        "n_unanswerable": 43,
        "n_scored": 484,
        "n_failed": 0,
        "llm_tokens_total": 1234,
        "metrics": {"article": _metrics_block()},
    }
    nd = {
        **_artifact_base("dev-nodiacritics-v0"),
        "k": 5,
        "mode": "article",
        "n_items": 185,
        "n_unanswerable": 0,
        "n_scored": 185,
        "n_failed": 0,
        "metrics": {"article": _metrics_block()},
    }
    dev20 = {
        **_artifact_base("dev20"),
        "k": 5,
        "n_items": 20,
        "n_scored": 20,
        "n_failed": 0,
        "llm_tokens_total": 100,
        "answer_status_counts": {"fully": 15, "partial": 5},
        "metrics": {"article": _metrics_block(20)},
    }
    latency = {
        **_artifact_base("week4-latency"),
        "k": 5,
        "n_requests": 100,
        "n_warmup_excluded": 1,
        "n_usable": 100,
        "n_failed": 0,
        "n_degraded": 0,
        "percentile_method": week4.PERCENTILE_METHOD,
        "threshold_ms": 3000,
        "slow_ids": [],
        "deviation": week4.DEVIATION,
        "p50_p95": {
            key: {"n": 100, "p50_ms": 10.0, "p95_ms": 20.0}
            for key in week4.TIMING_KEYS
        },
        "client_first_status_ms": {
            "n": 100,
            "p50_ms": 5.0,
            "p95_ms": 8.0,
            "max_ms": 9.0,
        },
    }
    for name, artifact in [
        ("dev527-v0-2026-11-02.json", gate),
        ("dev-nodiacritics-v0-2026-11-02.json", nd),
        ("dev20-2026-11-02.json", dev20),
        ("week4-latency-2026-11-02.json", latency),
    ]:
        _write(runs / name, artifact)


def test_report_renders_every_section_and_exit_codes(tmp_path):
    runs = tmp_path / "runs"
    _write_report_artifacts(runs)
    path = week4.write_report(
        date="2026-11-02", runs_dir=runs, build_exit=0, drop_exit=0
    )
    text = path.read_text(encoding="utf-8")
    assert "No SM-4 gate at week 4 (checkpoint descriptive)." in text
    assert "**Label:** `descriptive`." in text
    assert "cfg-test" in text
    assert "| fully | 15 |" in text
    assert "| partial | 5 |" in text
    assert f"| Rebuild fixed | `{week4.REBUILD_COMMAND}` | 0 |" in text
    assert f"| Drop fixed | `{week4.DROP_COMMAND}` | 0 |" in text
    for key in week4.TIMING_KEYS:
        assert f"| {key} | 10.0 | 20.0 | 100 |" in text
    assert "| client first status | 5.0 | 8.0 | 100 |" in text
    assert "slow ids: none" in text
    assert week4.DEVIATION in text
    assert "nDCG is chunk-level" in text


def test_report_refuses_a_missing_artifact(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(week4, "RUNS", tmp_path / "empty")
    assert week4.main(["report", "--date", "2026-11-02"]) == 2
    assert "missing_artifact" in capsys.readouterr().err


# --------------------------------------------------------------------------- #
# Import boundary
# --------------------------------------------------------------------------- #
_BANNED_MODULES = ("rag.pipeline", "rag.stages")


def _banned_module(name: str) -> bool:
    return any(
        name == banned or name.startswith(f"{banned}.")
        for banned in _BANNED_MODULES
    )


def _import_offenders(root: Path) -> list[str]:
    offenders: list[str] = []
    for path in sorted(root.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                module = node.module or ""
                if _banned_module(module):
                    offenders.append(f"{path}:{node.lineno}: from {module}")
                elif module == "rag":
                    for alias in node.names:
                        if alias.name in {"pipeline", "stages"}:
                            offenders.append(
                                f"{path}:{node.lineno}: from rag import {alias.name}"
                            )
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    if _banned_module(alias.name):
                        offenders.append(f"{path}:{node.lineno}: import {alias.name}")
            elif isinstance(node, ast.Call):
                is_import_module = (
                    isinstance(node.func, ast.Attribute)
                    and node.func.attr == "import_module"
                ) or (
                    isinstance(node.func, ast.Name)
                    and node.func.id == "import_module"
                )
                if not is_import_module or not node.args:
                    continue
                argument = node.args[0]
                if isinstance(argument, ast.Constant) and isinstance(
                    argument.value, str
                ):
                    if _banned_module(argument.value):
                        offenders.append(
                            f"{path}:{node.lineno}: import_module({argument.value!r})"
                        )
    return offenders


def test_eval_tree_never_imports_pipeline_or_stages():
    assert _import_offenders(EVAL) == []


def test_import_boundary_detects_every_import_form(tmp_path):
    source = "\n".join(
        [
            "from rag import pipeline",
            "from rag import stages as stage_module",
            "import rag.pipeline.x",
            "import rag.stages",
            "import importlib",
            "importlib.import_module('rag.pipeline')",
            "from importlib import import_module",
            "import_module('rag.stages.deep')",
        ]
    )
    (tmp_path / "offender.py").write_text(source, encoding="utf-8")
    assert len(_import_offenders(tmp_path)) == 6


def test_latency_tag_names_the_artifact(tmp_path, monkeypatch):
    dev, _ = _latency_items(tmp_path, 2)
    _write(tmp_path / "latency30.json", {"ids": ["q001", "q002"]})
    runs = tmp_path / "runs"
    monkeypatch.setattr(week4, "RUNS", runs)
    monkeypatch.setattr(week4, "FIXTURES", tmp_path)
    monkeypatch.setattr(week4, "DEV_QUESTIONS", dev)
    monkeypatch.setattr(week4, "stream_ask", lambda client, body, *, jwt, eval_key: _outcome(
        _full_events(debug=False), first_status_s=0.01))
    factory = lambda base_url: httpx.Client(  # noqa: E731
        transport=httpx.MockTransport(lambda request: httpx.Response(200)), base_url=base_url)
    code = week4.main(["latency", "--jwt", "jwt", "--eval-key", "key", "--date", "2026-11-02",
                       "--tag", "nothink"], client_factory=factory)
    assert code == 0
    assert (runs / "week4-latency-nothink-2026-11-02.json").exists()
    assert not (runs / "week4-latency-2026-11-02.json").exists()
