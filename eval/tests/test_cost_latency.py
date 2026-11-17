"""Story 4.3: per-arm sequential latency percentiles and per-request cost."""

from __future__ import annotations

import json
from datetime import datetime, timezone

import cost_latency
import httpx
import pytest
from conftest import FIXTURES
from prices import cost_usd, load_model_ids, load_prices, total_cost

FRIDAY_PEAK = datetime(2026, 11, 13, 2, 0, tzinfo=timezone.utc)  # Friday 02:00 UTC
FRIDAY_OFF = datetime(2026, 11, 13, 5, 0, tzinfo=timezone.utc)
FULL = (FIXTURES / "full_answer.sse").read_text(encoding="utf-8")
ENV = {"EVAL_JWT": "jwt", "EVAL_KEY": "key"}
TOKENS = {"split_prompt": 1000, "split_completion": 100, "embed_prompt": 500, "rerank_prompt": 2000,
          "generate_prompt": 4000, "generate_completion": 300, "ground_prompt": 3000, "ground_completion": 200}


class Server:
    """A fake /v1/ask: call k answers with total timing ``totals[k]`` (call 0 is the warm-up)."""

    def __init__(self, totals, *, tokens=None, fail_calls=(), degraded_calls=()):
        self.totals, self.tokens = list(totals), tokens or {}
        self.fail_calls, self.degraded_calls = set(fail_calls), set(degraded_calls)
        self.bodies = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        call = len(self.bodies)
        self.bodies.append(json.loads(request.content))
        if call in self.fail_calls:
            return httpx.Response(500, json={"code": "boom"})
        text = FULL.replace('"total": 1200', f'"total": {self.totals[min(call, len(self.totals) - 1)]}')
        text = text.replace('"tokens": {}', f'"tokens": {json.dumps(self.tokens)}')
        if call in self.degraded_calls:
            text = text.replace('"degraded": false', '"degraded": true')
        return httpx.Response(200, content=text.encode("utf-8"), headers={"content-type": "text/event-stream"})

    def factory(self):
        return lambda base_url: httpx.Client(transport=httpx.MockTransport(self), base_url="http://ask.test")


@pytest.fixture()
def sources(tmp_path):
    ids = ["a1", "a2", "a3"]
    dev = [{"id": i, "question": f"Câu hỏi {i}?", "question_date": "2025-06-01"} for i in ids]
    (tmp_path / "dev.json").write_text(json.dumps(dev), encoding="utf-8")
    (tmp_path / "ids.json").write_text(json.dumps({"ids": ids}), encoding="utf-8")
    return {"fixture_path": tmp_path / "ids.json", "dev_path": tmp_path / "dev.json", "runs_dir": tmp_path / "runs"}


def _run(server, sources, *argv, now=FRIDAY_OFF):
    return cost_latency.main(
        ["--arm", "V5b", "--corpus-version", "corpus-v1", *argv],
        client_factory=server.factory(), environ=ENV, now=lambda: now, **sources,
    )


def _artifact(sources):
    (path,) = sources["runs_dir"].glob("cost-latency-V5b-*.json")
    return path, json.loads(path.read_text(encoding="utf-8"))


def test_stage_cache_true_exits_1_with_the_stable_code_and_sends_nothing(sources, capsys):
    server = Server([100])

    code = _run(server, sources, "--stage-cache", "true")

    assert code == 1
    assert "latency_requires_cache_off" in capsys.readouterr().err
    assert server.bodies == [] and not sources["runs_dir"].exists()


def test_fewer_than_30_requests_is_a_usage_error(sources, capsys):
    server = Server([100])

    assert _run(server, sources, "--n", "29") == 2
    assert "n_below_minimum" in capsys.readouterr().err and server.bodies == []


def test_requests_are_sequential_full_pipeline_with_the_cache_off(sources):
    server = Server([100])

    assert _run(server, sources) == 0

    assert len(server.bodies) == 31  # one warm-up plus 30
    for body in server.bodies:
        assert body["stage_cache"] is False and body["debug"] is False
        assert body["rung"] == "V5b" and body["corpus_version"] == "corpus-v1"
        assert "stop_after" not in body and body["question_id"] in {"a1", "a2", "a3"}


def test_percentiles_are_nearest_rank_over_the_30_requests_without_the_warm_up(sources):
    totals = [999999] + [100 * k for k in range(30, 0, -1)]  # warm-up first, then 3000 down to 100
    server = Server(totals)

    _run(server, sources)

    path, artifact = _artifact(sources)
    total = artifact["timings_ms"]["total"]
    assert (total["n"], total["p50_ms"], total["p90_ms"], total["p95_ms"]) == (30, 1500, 2700, 2900)
    assert artifact["n_requests"] == 30 and artifact["n_warmup_excluded"] == 1
    assert artifact["cold_start_excluded"] is True and artifact["stage_cache"] is False
    assert path.name == "cost-latency-V5b-20261113T050000Z.json"


def test_failed_and_degraded_requests_are_excluded_from_the_percentiles(sources):
    totals = [1] + [100 * k for k in range(1, 31)]
    server = Server(totals, fail_calls={1}, degraded_calls={2})  # calls 1 and 2 are the first two real ones

    _run(server, sources)

    _, artifact = _artifact(sources)
    assert (artifact["n_usable"], artifact["n_failed"], artifact["n_degraded"]) == (28, 1, 1)
    assert artifact["timings_ms"]["total"]["n"] == 28
    assert artifact["timings_ms"]["total"]["p50_ms"] == 1600  # 300..3000 step 100: the ceil(.5*28)=14th is 1600
    assert len(artifact["failed"]) == 1 and artifact["degraded_ids"] == ["a2"]


def test_each_request_carries_its_cost_and_the_sum_matches_the_price_file(sources):
    server = Server([100], tokens=TOKENS)

    _run(server, sources)

    _, artifact = _artifact(sources)
    prices, models = load_prices(), load_model_ids()
    expected = total_cost(cost_usd(TOKENS, prices, "off_peak", models))
    first = artifact["requests"][0]["cost"]
    assert first["total_usd"] == pytest.approx(expected, abs=1e-6)
    assert sum(first["stages_usd"].values()) == pytest.approx(first["total_usd"], abs=1e-5)
    assert set(first["stages_usd"]) == {"split", "embed", "rerank", "generate", "ground"}
    assert artifact["cost_usd"]["per_request_mean"] == pytest.approx(expected, abs=1e-6)
    assert artifact["price_tier"] == "off_peak"


def test_a_peak_start_is_flagged_priced_at_peak_and_warns(sources, capsys):
    server = Server([100], tokens=TOKENS)

    _run(server, sources, now=FRIDAY_PEAK)

    _, artifact = _artifact(sources)
    assert artifact["peak"] is True and artifact["price_tier"] == "peak"
    assert artifact["started_at_utc"] == "2026-11-13T02:00:00+00:00"
    assert "peak hours" in capsys.readouterr().err
    expected = total_cost(cost_usd(TOKENS, load_prices(), "peak", load_model_ids()))
    assert artifact["requests"][0]["cost"]["total_usd"] == pytest.approx(expected, abs=1e-6)


def test_an_off_peak_start_has_no_peak_flag_and_no_warning(sources, capsys):
    _run(Server([100]), sources, now=FRIDAY_OFF)

    _, artifact = _artifact(sources)
    assert artifact["peak"] is False
    assert "peak hours" not in capsys.readouterr().err


def test_a_reserved_corpus_name_or_unknown_arm_is_refused_before_any_request(sources, capsys):
    server = Server([100])

    code = cost_latency.main(["--arm", "V5b", "--corpus-version", "live"], client_factory=server.factory(),
                             environ=ENV, **sources)
    assert code == 1 and "eval_requires_frozen_corpus" in capsys.readouterr().err
    code = cost_latency.main(["--arm", "V9", "--corpus-version", "corpus-v1"], client_factory=server.factory(),
                             environ=ENV, **sources)
    assert code == 1 and "rung_not_supported" in capsys.readouterr().err
    assert server.bodies == []
