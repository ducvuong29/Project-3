"""Paired hybrid gate uses HTTP, existing scoring, and descriptive deltas only."""
import json
from unittest.mock import MagicMock, Mock

import httpx
import pytest

import hybrid_gate as hybrid
import week4_checkpoint as week4
from ask_client import stream_ask
from test_week4_checkpoint import _chunk, _dev_item, _sse, _stop_after_events, _three_items, _write

DATE = "2026-11-04"


def run_rung(tmp_path, rung, *, mutate_response=None):
    dev = _three_items(tmp_path / "dev.json")
    seen = []
    def handler(request):
        assert request.method == "POST" and request.url.path == "/v1/ask"
        assert request.headers["X-Eval-Key"] == "key"
        body = json.loads(request.content)
        seen.append(body)
        # q1: V0 misses, V3 hits at rank 1. q2: both hit at rank 1.
        if body["question"] == "Câu hỏi một":
            chunks = [_chunk(1)] if rung == "V3" else []
        else:
            chunks = [_chunk(1, law_id="15/2015/QH13", article_ids=("1",))]
        events = _stop_after_events(chunks)
        events[0]["rung"] = rung
        events[0]["git_commit"] = "a" * 40
        events[-1]["usage"]["timings_ms"]["qdrant"] = 10 if len(seen) == 1 else 20
        if mutate_response is not None:
            mutate_response(events, len(seen))
        return httpx.Response(200, text=_sse(events), headers={"content-type": "text/event-stream"})
    with httpx.Client(transport=httpx.MockTransport(handler), base_url="http://ask.test") as client:
        artifact = hybrid.run_gate(rung=rung, date=DATE, backend_url="http://ask.test",
            call=lambda body: stream_ask(client, body, jwt="jwt", eval_key="key"),
            size={"points": 20 if rung == "V3" else 30, "sparse_nonzeros": 100},
            runs_dir=tmp_path, dev_path=dev)
    return artifact, seen


@pytest.mark.parametrize("rung", ["V0", "V3"])
def test_rung_request_and_per_query_metrics_latency_are_recorded(tmp_path, rung):
    artifact, seen = run_rung(tmp_path, rung)
    assert len(seen) == 2
    assert all(body == {"question": body["question"], "question_date": "2025-06-01",
        "rung": rung, "debug": True, "stage_cache": False, "stop_after": "retrieve"} for body in seen)
    assert artifact["scope"] == "all" and artifact["collection"] == hybrid.COLLECTIONS[rung]
    assert artifact["rung"] == rung and artifact["n_unanswerable"] == 1
    assert artifact["query_latency"] == {"n": 2, "p50_ms": 10, "p95_ms": 20, "note": hybrid.LATENCY_NOTE}
    assert artifact["per_query"]["q1"]["recall"] == (1 if rung == "V3" else 0)
    assert artifact["per_query"]["q2"]["mrr"] == 1
    assert artifact["bundle_disclaimer"] == hybrid.BUNDLE_DISCLAIMER


def test_compare_writes_both_rungs_metrics_sizes_latency_and_shared_deltas(tmp_path):
    run_rung(tmp_path, "V0")
    run_rung(tmp_path, "V3")
    report = hybrid.compare(date=DATE, runs_dir=tmp_path)
    assert report["paired"]["ids"] == ["q1", "q2"]
    for metric in ("recall", "mrr"):
        assert report["paired"][metric] == {"mean_delta": .5, "wins": 1, "losses": 0, "ties": 1}
    assert report["rungs"]["V3"]["metrics"]["article"]["overall"]["recall"] == 1
    assert report["rungs"]["V0"]["metrics"]["article"]["overall"]["mrr"] == .5
    assert json.loads((tmp_path / f"hybrid-gate-{DATE}.json").read_text(encoding="utf-8")) == report
    text = (tmp_path / f"hybrid-gate-{DATE}.md").read_text(encoding="utf-8")
    assert hybrid.BUNDLE_DISCLAIMER in text and hybrid.LATENCY_NOTE in text
    assert "| V0 | 2 | 0 | 0.5000 | 0.5000 | 30 | 100 | 10 | 20 |" in text
    assert "| V3 | 2 | 0 | 1.0000 | 1.0000 | 20 | 100 | 10 | 20 |" in text


def test_compare_pairs_only_shared_ids_and_counts_losses(tmp_path):
    v0, _ = run_rung(tmp_path, "V0")
    v3, _ = run_rung(tmp_path, "V3")
    v0["per_query"]["extra"] = {"recall": 1, "mrr": 1}
    v3["per_query"]["q2"]["recall"] = 0
    v3["per_query"]["q2"]["mrr"] = 0
    week4._write_json(tmp_path / f"hybrid-gate-v0-{DATE}.json", v0)
    week4._write_json(tmp_path / f"hybrid-gate-v3-{DATE}.json", v3)
    paired = hybrid.compare(date=DATE, runs_dir=tmp_path)["paired"]
    assert paired["n"] == 2 and paired["v0_only_ids"] == ["extra"]
    assert paired["recall"] == {"mean_delta": 0, "wins": 1, "losses": 1, "ties": 0}


@pytest.mark.parametrize("key,value", [("git_commit", "unknown"), ("stage_cache", True),
    ("scope", "civil_family"), ("date", "2020-01-01"), ("collection", "wrong"), ("mode", "pdf (diagnostic)")])
def test_compare_rejects_incompatible_or_unknown_provenance(tmp_path, key, value):
    run_rung(tmp_path, "V0")
    artifact, _ = run_rung(tmp_path, "V3")
    artifact[key] = value
    week4._write_json(tmp_path / f"hybrid-gate-v3-{DATE}.json", artifact)
    with pytest.raises(week4._CliError):
        hybrid.compare(date=DATE, runs_dir=tmp_path)


@pytest.mark.parametrize("key,value", [("git_commit", "b" * 40),
    ("config_hash", "different-config"), ("corpus_version", "different-version"),
    ("corpus_as_of", "2026-11-01T00:00:00Z")])
def test_run_rejects_backend_provenance_changes_between_successful_responses(tmp_path, key, value):
    def mutate(events, request_number):
        if request_number == 2:
            events[-1 if key == "corpus_as_of" else 0][key] = value
    with pytest.raises(week4._CliError, match=key):
        run_rung(tmp_path, "V3", mutate_response=mutate)
    assert not (tmp_path / f"hybrid-gate-v3-{DATE}.json").exists()


@pytest.mark.parametrize("key,value", [("git_commit", "b" * 40),
    ("corpus_as_of", "2026-11-01T00:00:00+00:00")])
def test_compare_rejects_different_implementation_or_corpus_dates_before_writing(tmp_path, key, value):
    run_rung(tmp_path, "V0")
    artifact, _ = run_rung(tmp_path, "V3")
    artifact[key] = value
    week4._write_json(tmp_path / f"hybrid-gate-v3-{DATE}.json", artifact)
    with pytest.raises(week4._CliError, match=key):
        hybrid.compare(date=DATE, runs_dir=tmp_path)
    assert not (tmp_path / f"hybrid-gate-{DATE}.json").exists()


def test_index_size_is_select_only_and_uses_the_rung_layout():
    conn, index = Mock(), Mock()
    conn.execute.return_value.fetchall.return_value = [({"7": 2, "3": 1},), ({"7": 1},)]
    index.count.return_value = 2
    assert hybrid.index_size(conn, index, hybrid.COLLECTIONS["V3"]) == {"points": 2, "sparse_nonzeros": 3}
    sql, params = conn.execute.call_args.args
    assert sql.startswith("SELECT ") and params == ("article_bc", "word")
    index.count.assert_called_once_with("live__article_bc__word")
    assert not conn.commit.called


def test_cli_compare_is_offline_and_invalid_input_is_two(monkeypatch):
    compare = Mock()
    monkeypatch.setattr(hybrid, "compare", compare)
    assert hybrid.main(["compare", "--date", DATE], environ={}) == 0
    compare.assert_called_once_with(date=DATE)
    assert hybrid.main(["run", "--rung", "V3", "--date", DATE], environ={}) == 2
    assert hybrid.main(["run", "--rung", "V2"], environ={}) == 2


def run_with_failures(tmp_path, fail_flags):
    evidence = [{"law_id": "91/2015/QH13", "article_id": "429", "file": "a.pdf",
                 "start_page": 10, "end_page": 11}]
    dev = _write(tmp_path / "dev.json", [_dev_item(f"q{i}", f"Câu {i}", evidence=evidence)
                                         for i in range(len(fail_flags))])
    seen = []
    def handler(request):
        flag = fail_flags[len(seen)]
        seen.append(json.loads(request.content))
        if flag:
            return httpx.Response(500, json={"error": "internal"})
        events = _stop_after_events([_chunk(1)])
        events[0]["rung"] = "V3"
        return httpx.Response(200, text=_sse(events), headers={"content-type": "text/event-stream"})
    client = httpx.Client(transport=httpx.MockTransport(handler), base_url="http://ask.test")
    return client, dev, seen


def test_run_aborts_after_ten_consecutive_failures_and_writes_the_artifact(tmp_path):
    client, dev, seen = run_with_failures(tmp_path, [True] * 12)
    with client:
        artifact = hybrid.run_gate(rung="V3", date=DATE, backend_url="http://ask.test",
            call=lambda body: stream_ask(client, body, jwt="jwt", eval_key="key"),
            size={"points": 1, "sparse_nonzeros": 1}, runs_dir=tmp_path, dev_path=dev)
    assert len(seen) == 10
    assert artifact["aborted"] == "10 consecutive failures" and artifact["n_failed"] == 10
    written = json.loads((tmp_path / f"hybrid-gate-v3-{DATE}.json").read_text(encoding="utf-8"))
    assert written["aborted"] == "10 consecutive failures" and len(written["failed"]) == 10


def test_nine_failures_then_a_success_does_not_abort(tmp_path):
    client, dev, seen = run_with_failures(tmp_path, [True] * 9 + [False])
    with client:
        artifact = hybrid.run_gate(rung="V3", date=DATE, backend_url="http://ask.test",
            call=lambda body: stream_ask(client, body, jwt="jwt", eval_key="key"),
            size={"points": 1, "sparse_nonzeros": 1}, runs_dir=tmp_path, dev_path=dev)
    assert len(seen) == 10 and artifact["aborted"] is None
    assert artifact["n_failed"] == 9 and artifact["n_scored"] == 1


def test_cli_run_exits_four_when_aborted_and_zero_otherwise(tmp_path, monkeypatch):
    env = {"EVAL_JWT": "jwt", "EVAL_KEY": "key", "DATABASE_URL": "db", "QDRANT_URL": "q"}
    codes = []
    for flags in ([True] * 12, [True] * 9 + [False]):
        client, dev, seen = run_with_failures(tmp_path, flags)
        real = hybrid.run_gate
        monkeypatch.setattr(hybrid, "run_gate",
            lambda **kw: real(**kw, runs_dir=tmp_path, dev_path=dev))
        monkeypatch.setattr(hybrid, "index_size", lambda *a: {"points": 1, "sparse_nonzeros": 1})
        codes.append((hybrid.main(["run", "--rung", "V3", "--date", DATE], environ=env,
            client_factory=lambda url: client, make_index=lambda url, key: Mock(),
            open_db=lambda dsn: MagicMock()), len(seen)))
        monkeypatch.undo()
    assert codes == [(4, 10), (0, 10)]
