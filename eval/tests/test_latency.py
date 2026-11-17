"""Story 4.3: cold-start probes, reported apart from the warm percentiles."""

from __future__ import annotations

import json

import latency
import pytest
from test_cost_latency import ENV, FRIDAY_OFF, Server, sources  # noqa: F401  (fixture re-export)


class Clock:
    """A monotonic clock that advances 0.25 s per read, so wall time is deterministic."""

    def __init__(self):
        self.t = 0.0

    def __call__(self):
        self.t += 0.25
        return self.t


def _run(server, sources, *argv, now=FRIDAY_OFF):
    sleeps = []
    code = latency.main(
        ["--arm", "V5b", "--corpus-version", "corpus-v1", *argv],
        client_factory=server.factory(), environ=ENV, now=lambda: now,
        sleep=sleeps.append, clock=Clock(), **sources,
    )
    return code, sleeps


def test_stage_cache_true_exits_1_with_the_stable_code(sources, capsys):
    server = Server([100])

    code, sleeps = _run(server, sources, "--stage-cache", "true")

    assert code == 1 and "latency_requires_cache_off" in capsys.readouterr().err
    assert server.bodies == [] and sleeps == []


def test_each_probe_waits_then_sends_one_cache_off_request(sources):
    server = Server([100, 200, 300])

    code, sleeps = _run(server, sources, "--repeats", "3", "--wait-seconds", "600")

    assert code == 0
    assert sleeps == [600.0, 600.0, 600.0]  # injected sleep: nothing really waits
    assert len(server.bodies) == 3
    assert all(b["stage_cache"] is False and b["debug"] is False and b["question_id"] == "a1" for b in server.bodies)


def test_probes_are_written_apart_with_the_cold_flag_and_wall_time(sources):
    server = Server([100])

    _run(server, sources, "--repeats", "2", "--wait-seconds", "0")

    (path,) = sources["runs_dir"].glob("cold-start-V5b-*.json")
    artifact = json.loads(path.read_text(encoding="utf-8"))
    assert path.name == "cold-start-V5b-20261113T050000Z.json"
    assert artifact["cold_start"] is True and artifact["excluded_from_percentiles"] is True
    assert artifact["n_probes"] == 2 and artifact["n_ok"] == 2 and artifact["stage_cache"] is False
    assert [p["wall_ms"] for p in artifact["probes"]] == [250.0, 250.0]
    assert "p95_ms" not in json.dumps(artifact)
    assert artifact["probes"][0]["timings_ms"]["total"] == 100


def test_a_failed_probe_is_recorded_and_excluded_from_the_summary(sources):
    server = Server([100], fail_calls={0})

    code, _ = _run(server, sources, "--repeats", "2", "--wait-seconds", "0")

    (path,) = sources["runs_dir"].glob("cold-start-V5b-*.json")
    artifact = json.loads(path.read_text(encoding="utf-8"))
    assert code == 0 and artifact["n_ok"] == 1
    assert artifact["probes"][0]["error"] is not None
    assert len(artifact["first_status_ms"]["values"]) == 1


def test_all_probes_failing_exits_1(sources):
    server = Server([100], fail_calls={0, 1})

    code, _ = _run(server, sources, "--repeats", "2", "--wait-seconds", "0")

    assert code == 1


@pytest.mark.parametrize("argv", [["--repeats", "0"], ["--wait-seconds", "-1"]])
def test_bad_numbers_are_a_usage_error(sources, argv):
    server = Server([100])

    code, _ = _run(server, sources, *argv)

    assert code == 2 and server.bodies == []
