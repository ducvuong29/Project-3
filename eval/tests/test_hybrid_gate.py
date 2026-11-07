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


# --- run --resume -----------------------------------------------------------
def resume_setup(tmp_path, n=14):
    evidence = [{"law_id": "91/2015/QH13", "article_id": "429", "file": "a.pdf",
                 "start_page": 10, "end_page": 11}]
    return _write(tmp_path / "dev.json", [_dev_item(f"q{i}", f"Câu {i}", evidence=evidence)
                                          for i in range(n)])


def sitting(tmp_path, dev, *, fail=lambda n, qid: False, resume=False, git_commit="a" * 40):
    """One run_gate call; responses depend only on the question (odd ids miss), `fail` injects 500s."""
    seen = []
    def handler(request):
        body = json.loads(request.content)
        qid = "q" + body["question"].split()[-1]
        seen.append(qid)
        if fail(len(seen), qid):
            return httpx.Response(500, json={"error": "internal"})
        odd = int(qid[1:]) % 2
        chunk = _chunk(1, law_id="15/2015/QH13", article_ids=("1",)) if odd else _chunk(1)
        events = _stop_after_events([chunk])
        events[0]["rung"] = "V3"
        events[0]["git_commit"] = git_commit
        events[-1]["usage"]["timings_ms"]["qdrant"] = int(qid[1:]) + 1
        return httpx.Response(200, text=_sse(events), headers={"content-type": "text/event-stream"})
    with httpx.Client(transport=httpx.MockTransport(handler), base_url="http://ask.test") as client:
        artifact = hybrid.run_gate(rung="V3", date=DATE, backend_url="http://ask.test",
            call=lambda body: stream_ask(client, body, jwt="jwt", eval_key="key"),
            size={"points": 1, "sparse_nonzeros": 1}, runs_dir=tmp_path, dev_path=dev, resume=resume)
    return artifact, seen


def test_resume_requests_only_unscored_ids_and_matches_an_uninterrupted_run(tmp_path):
    dev = resume_setup(tmp_path)
    (tmp_path / "full").mkdir()
    full, _ = sitting(tmp_path / "full", dev)
    first, seen1 = sitting(tmp_path, dev, fail=lambda n, qid: n > 3)
    assert first["aborted"] == "10 consecutive failures" and first["n_scored"] == 3 and len(seen1) == 13
    merged, seen2 = sitting(tmp_path, dev, resume=True)
    assert seen2 == [f"q{i}" for i in range(3, 14)]  # 10 failed + q13 never requested
    assert merged["aborted"] is None and merged["n_failed"] == 0 and merged["sittings"] == 2
    assert {k: v for k, v in merged.items() if k != "sittings"} == full
    assert json.loads((tmp_path / f"hybrid-gate-v3-{DATE}.json").read_text(encoding="utf-8")) == merged


def test_resume_never_resends_scored_ids_and_keeps_ids_that_fail_again(tmp_path):
    dev = resume_setup(tmp_path, n=6)
    sitting(tmp_path, dev, fail=lambda n, qid: qid in ("q1", "q4"))
    second, seen = sitting(tmp_path, dev, resume=True, fail=lambda n, qid: qid == "q4")
    assert seen == ["q1", "q4"]
    assert second["failed"] == [{"id": "q4", "reason": second["failed"][0]["reason"]}]
    assert second["n_scored"] == 5 and second["n_failed"] == 1
    third, seen = sitting(tmp_path, dev, resume=True)
    assert seen == ["q4"] and third["failed"] == [] and third["sittings"] == 3
    assert len(third["items"]) == len(third["per_query"]) == 6
    _, seen = sitting(tmp_path, dev, resume=True)
    assert seen == []


def test_resume_with_different_git_commit_is_refused_without_writing(tmp_path):
    dev = resume_setup(tmp_path, n=4)
    sitting(tmp_path, dev, fail=lambda n, qid: qid == "q3")
    path = tmp_path / f"hybrid-gate-v3-{DATE}.json"
    before = path.read_bytes()
    with pytest.raises(week4._CliError, match="git_commit") as exc:
        sitting(tmp_path, dev, resume=True, git_commit="b" * 40)
    assert exc.value.exit_code == 2 and path.read_bytes() == before


def test_resume_without_an_existing_artifact_exits_two(tmp_path, monkeypatch):
    dev = resume_setup(tmp_path, n=2)
    with pytest.raises(week4._CliError, match="missing") as exc:
        sitting(tmp_path, dev, resume=True)
    assert exc.value.exit_code == 2
    env = {"EVAL_JWT": "jwt", "EVAL_KEY": "key", "DATABASE_URL": "db", "QDRANT_URL": "q"}
    real = hybrid.run_gate
    monkeypatch.setattr(hybrid, "run_gate", lambda **kw: real(**kw, runs_dir=tmp_path, dev_path=dev))
    monkeypatch.setattr(hybrid, "index_size", lambda *a: {"points": 1, "sparse_nonzeros": 1})
    assert hybrid.main(["run", "--rung", "V3", "--date", DATE, "--resume"], environ=env,
        client_factory=lambda url: httpx.Client(), make_index=lambda url, key: Mock(),
        open_db=lambda dsn: MagicMock()) == 2


def test_resumed_sitting_also_aborts_after_ten_consecutive_failures(tmp_path):
    dev = resume_setup(tmp_path, n=14)
    sitting(tmp_path, dev, fail=lambda n, qid: n > 1)
    second, seen = sitting(tmp_path, dev, resume=True, fail=lambda n, qid: True)
    assert len(seen) == 10 and second["aborted"] == "10 consecutive failures"
    assert second["n_scored"] == 1 and second["n_failed"] == 10


def run_rerank(tmp_path, *, degraded=False, latency=20, resume=False, limit=None, tag=None):
    dev = _three_items(tmp_path / "dev.json")
    seen = []
    def handler(request):
        body = json.loads(request.content)
        seen.append(body)
        chunks = [_chunk(1, law_id="91/2015/QH13" if body["question"] == "Câu hỏi một" else "15/2015/QH13",
                         article_ids=("429",) if body["question"] == "Câu hỏi một" else ("1",))]
        for chunk in chunks:
            chunk["stage"] = "rerank"
        events = _stop_after_events(chunks)
        events[0].update(rung="V3", git_commit="b" * 40)
        events[-1].update(stopped_after="rerank", degraded=degraded)
        events[-1]["usage"]["timings_ms"]["rerank"] = latency
        return httpx.Response(200, text=_sse(events), headers={"content-type": "text/event-stream"})
    with httpx.Client(transport=httpx.MockTransport(handler), base_url="http://ask.test") as client:
        artifact = hybrid.run_gate(rung="V3", date=DATE, backend_url="http://ask.test",
            call=lambda body: stream_ask(client, body, jwt="jwt", eval_key="key"),
            size={"points": 20, "sparse_nonzeros": 100}, runs_dir=tmp_path, dev_path=dev,
            stop_after="rerank", resume=resume, limit=limit, tag=tag)
    return artifact, seen


def test_rerank_run_stage_telemetry_resume_and_smoke_limit(tmp_path):
    artifact, seen = run_rerank(tmp_path, degraded=True, latency=40)
    assert all(body["stop_after"] == "rerank" for body in seen)
    assert artifact["stop_after"] == "rerank" and artifact["degraded_count"] == 2
    assert artifact["rerank_latency"] == {"n": 2, "p50_ms": 40, "p95_ms": 40}
    assert artifact["per_query"]["q1"]["mrr"] == 1
    resumed, seen = run_rerank(tmp_path, resume=True)
    assert seen == [] and resumed["degraded_count"] == 2
    full_path = tmp_path / f"hybrid-gate-v3-rerank-{DATE}.json"
    full_bytes = full_path.read_bytes()
    smoke, seen = run_rerank(tmp_path, limit=1)
    assert len(seen) == 1 and smoke["n_items"] == 1
    smoke_path = tmp_path / f"hybrid-gate-v3-rerank-smoke-{DATE}.json"
    assert json.loads(smoke_path.read_text()) == smoke
    assert full_path.read_bytes() == full_bytes
    resumed_smoke, seen = run_rerank(tmp_path, limit=1, resume=True)
    assert seen == [] and resumed_smoke["n_scored"] == 1
    assert full_path.read_bytes() == full_bytes


@pytest.mark.parametrize("degraded,latency,quality,outcome,expected_original", [
    (False, 20, True, "keep_4b", "keep_4b"),
    (False, 3000, True, "keep_4b", "keep_4b"),
    (False, 3001, True, "keep_4b", "try_0.6b"),
    (False, 3500, True, "keep_4b", "try_0.6b"),
    (False, 4000, True, "keep_4b", "try_0.6b"),
    (False, 4001, True, "try_0.6b", "try_0.6b"),
    (True, 20, True, "try_0.6b", "try_0.6b"),
    (False, 20, False, "owner_decision_quality", "owner_decision_quality"),
])
def test_compare_rerank_registered_rule_and_different_commit_allowed(
        tmp_path, degraded, latency, quality, outcome, expected_original):
    run_rung(tmp_path, "V3")
    after, _ = run_rerank(tmp_path, degraded=degraded, latency=latency)
    if not quality:
        after["per_query"]["q1"]["mrr"] = 0
        week4._write_json(tmp_path / f"hybrid-gate-v3-rerank-{DATE}.json", after)
    report = hybrid.compare_rerank(date=DATE, baseline=tmp_path / f"hybrid-gate-v3-{DATE}.json", runs_dir=tmp_path)
    assert report["paired"]["n"] == 2 and report["rule_outcome"] == outcome
    assert report["git_commits"]["baseline"] != report["git_commits"]["rerank"]
    assert report["rerank_p95_threshold_ms"] == 4000
    assert report["threshold_amendment"] == {"date": "2026-11-06", "post_hoc": True, "source": "spec Change Log"}
    assert report["original_pre_registered"]["rerank_p95_threshold_ms"] == 3000
    assert report["original_pre_registered"]["rule_outcome"] == expected_original
    md = (tmp_path / f"rerank-gate-{DATE}.md").read_text(encoding="utf-8")
    assert f"Rule outcome (amended 2026-11-06, p95 <= 4000 ms): **{outcome}**" in md
    assert f"Rule outcome (original pre-registered, p95 <= 3000 ms): **{expected_original}**" in md


@pytest.mark.parametrize("key,value", [("source", {"path": "wrong"}), ("corpus_as_of", "wrong"),
    ("stop_after", "retrieve"), ("stage_cache", True), ("limit", 20), ("n_failed", 1),
    ("git_commit", "unknown"), ("items", []), ("per_query", {})])
def test_compare_rerank_rejects_invalid_artifacts(tmp_path, key, value):
    run_rung(tmp_path, "V3")
    after, _ = run_rerank(tmp_path)
    after[key] = value
    week4._write_json(tmp_path / f"hybrid-gate-v3-rerank-{DATE}.json", after)
    with pytest.raises(week4._CliError) as caught:
        hybrid.compare_rerank(date=DATE, baseline=tmp_path / f"hybrid-gate-v3-{DATE}.json", runs_dir=tmp_path)
    assert caught.value.code == "invalid_artifact"


def test_compare_rerank_cli_routes_offline(monkeypatch):
    calls = []
    monkeypatch.setattr(hybrid, "compare_rerank", lambda **kwargs: calls.append(kwargs))
    assert hybrid.main(["compare-rerank", "--date", DATE, "--baseline", "before.json"], environ={}) == 0
    assert calls[0]["baseline"].name == "before.json"



def test_compare_rerank_rejects_identically_truncated_runs(tmp_path):
    before, _ = run_rung(tmp_path, "V3")
    after, _ = run_rerank(tmp_path)
    for artifact, name in ((before, f"hybrid-gate-v3-{DATE}.json"),
                           (after, f"hybrid-gate-v3-rerank-{DATE}.json")):
        artifact["per_query"] = {"q1": artifact["per_query"]["q1"]}
        artifact["items"] = [row for row in artifact["items"] if row["id"] == "q1"]
        artifact["n_items"] = artifact["n_scored"] = 1
        week4._write_json(tmp_path / name, artifact)
    with pytest.raises(week4._CliError, match="complete Dev item set") as caught:
        hybrid.compare_rerank(date=DATE, baseline=tmp_path / f"hybrid-gate-v3-{DATE}.json", runs_dir=tmp_path)
    assert caught.value.code == "invalid_artifact"


@pytest.mark.parametrize("bad_source", ["missing", "hash"])
def test_compare_rerank_verifies_recorded_dev_source(tmp_path, bad_source):
    before, _ = run_rung(tmp_path, "V3")
    after, _ = run_rerank(tmp_path)
    for artifact, name in ((before, f"hybrid-gate-v3-{DATE}.json"),
                           (after, f"hybrid-gate-v3-rerank-{DATE}.json")):
        if bad_source == "missing":
            artifact["source"]["path"] = "missing-dev.json"
        else:
            artifact["source"]["git_blob_sha1"] = "0" * 40
        week4._write_json(tmp_path / name, artifact)
    with pytest.raises(week4._CliError, match="invalid Dev source") as caught:
        hybrid.compare_rerank(date=DATE, baseline=tmp_path / f"hybrid-gate-v3-{DATE}.json", runs_dir=tmp_path)
    assert caught.value.code == "invalid_artifact"


def test_compare_rerank_accepts_canonical_lf_hash_for_crlf_dev_source(tmp_path):
    run_rung(tmp_path, "V3")
    run_rerank(tmp_path)
    path = tmp_path / "dev.json"
    path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    report = hybrid.compare_rerank(date=DATE, baseline=tmp_path / f"hybrid-gate-v3-{DATE}.json", runs_dir=tmp_path)
    assert report["paired"]["n"] == 2


def test_tag_names_the_rerank_artifact_and_never_touches_the_untagged_one(tmp_path):
    run_rerank(tmp_path)
    plain = tmp_path / f"hybrid-gate-v3-rerank-{DATE}.json"
    plain_bytes = plain.read_bytes()
    tagged, _ = run_rerank(tmp_path, tag="nothink")
    assert tagged["tag"] == "nothink"
    assert json.loads((tmp_path / f"hybrid-gate-v3-rerank-nothink-{DATE}.json").read_text()) == tagged
    run_rerank(tmp_path, tag="nothink", limit=1)
    assert (tmp_path / f"hybrid-gate-v3-rerank-nothink-smoke-{DATE}.json").exists()
    assert plain.read_bytes() == plain_bytes
    resumed, seen = run_rerank(tmp_path, tag="nothink", resume=True)
    assert seen == [] and resumed["tag"] == "nothink"


@pytest.mark.parametrize("tag", ["", "Nothink", "no think", "-x", "a/b"])
def test_invalid_tag_is_rejected(tmp_path, tag):
    with pytest.raises(week4._CliError) as caught:
        run_rerank(tmp_path, tag=tag)
    assert caught.value.code == "invalid_input"


def paired_runs(tmp_path, *, degraded=False, mrr_drop=0.0, recall_drop=0.0):
    run_rerank(tmp_path)
    candidate, _ = run_rerank(tmp_path, tag="nothink", degraded=degraded)
    candidate["per_query"]["q1"]["mrr"] -= mrr_drop
    candidate["per_query"]["q1"]["recall"] -= recall_drop
    week4._write_json(tmp_path / f"hybrid-gate-v3-rerank-nothink-{DATE}.json", candidate)
    return (tmp_path / f"hybrid-gate-v3-rerank-{DATE}.json",
            tmp_path / f"hybrid-gate-v3-rerank-nothink-{DATE}.json")


@pytest.mark.parametrize("degraded,mrr_drop,outcome", [
    (False, 0.0, "accepted"),
    (False, 0.018, "accepted"),  # mean delta -0.009 is inside the -0.01 tolerance
    (False, 0.05, "owner_decision_quality"),  # mean delta -0.025
    (True, 0.0, "owner_decision_quality"),
])
def test_compare_paired_applies_the_acceptance_rule(tmp_path, degraded, mrr_drop, outcome):
    baseline, candidate = paired_runs(tmp_path, degraded=degraded, mrr_drop=mrr_drop)
    report = hybrid.compare_paired(baseline=baseline, candidate=candidate, name="thinking-off", runs_dir=tmp_path)
    assert report["paired"]["n"] == 2 and report["outcome"] == outcome
    assert report["paired"]["mrr"]["mean_delta"] == pytest.approx(-mrr_drop / 2)
    assert set(report["telemetry"]["candidate"]) == {"rerank_ms", "llm_tokens", "degraded_count"}
    assert report["telemetry"]["candidate"]["llm_tokens"]["p95"] is not None
    assert json.loads((tmp_path / "thinking-off.json").read_text(encoding="utf-8")) == report
    md = (tmp_path / "thinking-off.md").read_text(encoding="utf-8")
    assert "Paired n=2" in md and f"Outcome: **{outcome}**" in md
    assert "keep_4b" not in md and "try_0.6b" not in md


@pytest.mark.parametrize("recall_drop,outcome", [
    (0.018, "accepted"),  # mean delta -0.009 is inside the -0.01 tolerance
    (0.05, "owner_decision_quality"),  # mean delta -0.025, mrr unchanged
])
def test_compare_paired_recall_clause(tmp_path, recall_drop, outcome):
    baseline, candidate = paired_runs(tmp_path, recall_drop=recall_drop)
    report = hybrid.compare_paired(baseline=baseline, candidate=candidate, name="thinking-off", runs_dir=tmp_path)
    assert report["paired"]["recall"]["mean_delta"] == pytest.approx(-recall_drop / 2)
    assert report["paired"]["mrr"]["mean_delta"] == 0
    assert report["outcome"] == outcome


@pytest.mark.parametrize("target", ["candidate", "baseline"])
@pytest.mark.parametrize("key,value", [("stop_after", "retrieve"), ("n_failed", 1), ("limit", 20),
    ("source", {"path": "wrong"}), ("git_commit", "unknown"), ("per_query", {}),
    ("stage_cache", True), ("debug", False), ("scope", "subset"), ("aborted", "10 consecutive failures"),
    ("mode", "document"), ("k", 10), ("collection", "other"), ("corpus_as_of", "wrong")])
def test_compare_paired_rejects_invalid_artifacts(tmp_path, key, value, target):
    baseline, candidate = paired_runs(tmp_path)
    path = candidate if target == "candidate" else baseline
    artifact = json.loads(path.read_text(encoding="utf-8"))
    artifact[key] = value
    week4._write_json(path, artifact)
    with pytest.raises(week4._CliError) as caught:
        hybrid.compare_paired(baseline=baseline, candidate=candidate, name="thinking-off", runs_dir=tmp_path)
    assert caught.value.code == "invalid_artifact"


def test_compare_paired_cli_routes_offline(monkeypatch):
    calls = []
    monkeypatch.setattr(hybrid, "compare_paired", lambda **kwargs: calls.append(kwargs))
    assert hybrid.main(["compare-paired", "--baseline", "a.json", "--candidate", "b.json",
                        "--name", "x-1"], environ={}) == 0
    assert (calls[0]["baseline"].name, calls[0]["candidate"].name, calls[0]["name"]) == ("a.json", "b.json", "x-1")
