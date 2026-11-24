"""Story 4.6a: Test-tier gates, bounded retry, ``--resume`` and the 9-config ``run-test`` plan."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone

import pytest
from conftest import ENVIRON, MANIFEST, FakeServer, make_repo
from runner import errors, gate, runner
from runner.client import ServerBusy, Transient
from runner.errors import RunAborted
from runner.store import render_artifact

ORIGINAL_SPLIT_GATE = gate.split_gate  # the autouse fixture replaces it for tmp-repo tests

OFF_PEAK = datetime(2026, 11, 21, 12, 0, tzinfo=timezone.utc)  # Saturday noon UTC
PEAK = datetime(2026, 11, 13, 2, 0, tzinfo=timezone.utc)  # Friday 02:00 UTC
FROZEN = datetime(2026, 11, 1, tzinfo=timezone.utc)


def _args(**kw):
    base = dict(tier="test", rung="V3", corpus_version="corpus-v1", retrieval_only=False, sm2_override=True,
                scope="civil_family", base_url="http://ask.test", stage_cache=True, stop_after=None, resume=None)
    return argparse.Namespace(**{**base, **kw})


def _run(repo, store, server, capsys, tmp_path, **kw):
    now = kw.pop("now", OFF_PEAK)
    code = runner.run(_args(**kw), environ=ENVIRON, store=store, client=server.client(),
                      repo_root=repo, runs_dir=tmp_path / "runs", now=now, manifest_path=MANIFEST)
    return code, capsys.readouterr()


def _run_test(repo, store, server, capsys, tmp_path, *, clock=lambda: OFF_PEAK, **kw):
    base = dict(tier="test", corpus_version="corpus-v1", dry_run=False, resume=False, base_url="http://ask.test")
    code = runner.run_test(argparse.Namespace(**{**base, **kw}), environ=ENVIRON, store=store,
                           client=server.client(), repo_root=repo, runs_dir=tmp_path / "runs", clock=clock,
                           manifest_path=MANIFEST)
    return code, capsys.readouterr()


@pytest.fixture()
def test_repo(tmp_path):
    return make_repo(tmp_path / "r", tag=True)


@pytest.fixture()
def test_store(store):
    return store


def _refused(code_name, repo, store, server, capsys, tmp_path, **kw):
    code, out = _run(repo, store, server, capsys, tmp_path, **kw)
    assert code == 1 and code_name in out.err
    assert server.bodies == [] and store.runs == {}


def _seed_run(store, run_id, status, *, rung="V3", tier="test", **extra):
    store.insert_run({"run_id": run_id, "tier": tier, "rung": rung, "config_hash": "cfg0", "git_commit": "x",
                      "corpus_version": "corpus-v1", "corpus_fingerprint": "fp-1", "question_set_sha256": "q",
                      "scope": "civil_family", "status": status} | extra)


# --- matrix: gates ---------------------------------------------------------------------------


def test_missing_tag_refuses_before_any_call(tmp_path, test_store, server, capsys):
    repo = make_repo(tmp_path / "r")
    _refused("freeze_gate_missing", repo, test_store, server, capsys, tmp_path)


def test_unfrozen_corpus_is_corpus_not_frozen_for_test(test_repo, test_store, server, capsys, tmp_path):
    test_store.corpus["corpus-v1"] = [{"fingerprint": "fp-1", "frozen_at": None}]
    _refused("corpus_not_frozen", test_repo, test_store, server, capsys, tmp_path)


def test_unfrozen_corpus_keeps_the_old_code_for_dev(repo, store, server, capsys, tmp_path):
    store.corpus["corpus-v1"] = [{"fingerprint": "fp-1", "frozen_at": None}]
    _refused("eval_requires_frozen_corpus", repo, store, server, capsys, tmp_path, tier="dev")


def test_member_count_must_equal_the_manifest_row_count(test_repo, test_store, server, capsys, tmp_path):
    manifest = tmp_path / "manifest.csv"
    manifest.write_text("law_id,effective_date,expiry_date\nA/1,2020-01-01,\nB/2,2020-01-01,\n", encoding="utf-8")
    test_store.members["corpus-v1"] = 3

    code = runner.run(_args(), environ=ENVIRON, store=test_store, client=server.client(), repo_root=test_repo,
                      runs_dir=tmp_path / "runs", manifest_path=manifest, now=OFF_PEAK)

    assert code == 1 and server.bodies == [] and test_store.runs == {}
    assert "corpus_not_frozen" in capsys.readouterr().err


def test_test_tier_requires_the_manifest(test_repo, test_store, server, capsys, tmp_path):
    code = runner.run(_args(), environ=ENVIRON, store=test_store, client=server.client(), repo_root=test_repo,
                      runs_dir=tmp_path / "runs", now=OFF_PEAK)

    assert code == 1 and server.bodies == [] and test_store.runs == {}
    assert "corpus_not_frozen" in capsys.readouterr().err


def test_split_check_failure_refuses(monkeypatch, tmp_path):
    script = tmp_path / "verify_split.py"
    script.write_text("print('FAIL gold Articles shared: 1 violations')\nraise SystemExit(1)\n", encoding="utf-8")
    monkeypatch.setattr(gate, "VERIFY_SPLIT", script)
    (tmp_path / "work").mkdir()

    with pytest.raises(errors.GateError) as exc:
        ORIGINAL_SPLIT_GATE(tmp_path)

    assert exc.value.code == "split_check_failed" and "gold Articles shared" in exc.value.message


def test_split_check_passes_when_the_script_exits_zero(monkeypatch, tmp_path):
    script = tmp_path / "verify_split.py"
    script.write_text("raise SystemExit(0)\n", encoding="utf-8")
    monkeypatch.setattr(gate, "VERIFY_SPLIT", script)
    (tmp_path / "work").mkdir()

    ORIGINAL_SPLIT_GATE(tmp_path)


def test_split_check_runs_before_any_call(test_repo, test_store, server, capsys, tmp_path, monkeypatch):
    def leak(repo_root):
        raise errors.GateError(errors.SPLIT_CHECK_FAILED, "leak")

    monkeypatch.setattr(gate, "split_gate", leak)
    _refused("split_check_failed", test_repo, test_store, server, capsys, tmp_path)


def test_verify_dates_failure_refuses_with_the_existing_code(tmp_path, store, server, capsys):
    def stale(items):
        items[0]["question_date"] = "1990-01-01"

    repo = make_repo(tmp_path / "r", dev_edit=stale)
    manifest = gate.REPO_ROOT / "work" / "corpus" / "manifest.csv"

    code = runner.run(_args(tier="dev", sm2_override=False), environ=ENVIRON, store=store, client=server.client(),
                      repo_root=repo, runs_dir=tmp_path / "runs", manifest_path=manifest, now=OFF_PEAK)

    assert code == 1 and server.bodies == [] and "invalid_item" in capsys.readouterr().err


# --- once-only -------------------------------------------------------------------------------


def test_completed_test_run_refuses_a_second_one(test_repo, test_store, server, capsys, tmp_path):
    _seed_run(test_store, "test-V3-old", "completed")
    runs_before = dict(test_store.runs)

    code, out = _run(test_repo, test_store, server, capsys, tmp_path)

    assert code == 1 and "test_already_run" in out.err and server.bodies == []
    assert test_store.runs == runs_before


def test_completed_run_file_refuses_even_without_a_database_row(test_repo, test_store, server, capsys, tmp_path):
    runs = tmp_path / "runs"
    runs.mkdir()
    (runs / "test-V3-20261201T000000Z-ab.json").write_text(
        json.dumps({"run": {"status": "completed", "rung": "V3", "corpus_version": "corpus-v1"}}), encoding="utf-8")

    _refused("test_already_run", test_repo, test_store, server, capsys, tmp_path)


@pytest.mark.parametrize("status", ["running", "failed"])
def test_unfinished_test_run_cannot_be_restarted_fresh(test_repo, test_store, server, capsys, tmp_path, status):
    _seed_run(test_store, "test-V3-old", status)

    code, out = _run(test_repo, test_store, server, capsys, tmp_path)

    assert code == 1 and "test_run_incomplete" in out.err and server.bodies == []
    assert list(test_store.runs) == ["test-V3-old"]


def test_other_rungs_and_dev_runs_are_not_blocked(test_repo, test_store, server, capsys, tmp_path):
    _seed_run(test_store, "test-V6-old", "completed", rung="V6")
    _seed_run(test_store, "dev-V3-old", "completed", tier="dev")

    code, _ = _run(test_repo, test_store, server, capsys, tmp_path)

    assert code == 0


# --- frozen file hashes ----------------------------------------------------------------------


def test_every_run_stores_the_six_frozen_file_hashes(repo, store, server, capsys, tmp_path):
    code, _ = _run(repo, store, server, capsys, tmp_path, tier="dev", sm2_override=False)

    (run,) = store.runs.values()
    root = repo / "work" / "questions" / "eval_v2"
    expected = {f"questions/eval_v2/{n}": hashlib.sha256((root / n).read_bytes()).hexdigest()
                for n in ("master.json", "dev.json", "test.json", "smoke.json", "split_manifest.json",
                          "FREEZE.sha256")}
    assert code == 0 and run["frozen_files_sha256"] == expected and len(expected) == 6
    artifact = json.loads((tmp_path / "runs" / f"{run['run_id']}.json").read_text(encoding="utf-8"))
    assert artifact["run"]["frozen_files_sha256"] == expected


def test_artifact_of_an_older_run_without_the_hashes_renders_unchanged(store, repo, server, capsys, tmp_path):
    _run(repo, store, server, capsys, tmp_path, tier="dev")
    (run_id, run), = store.runs.items()
    run = {**run, "frozen_files_sha256": None}

    assert "frozen_files_sha256" not in json.loads(render_artifact(run, store.results(run_id)))["run"]


# --- retry -----------------------------------------------------------------------------------


@pytest.mark.parametrize("status", [429, 500, 503])
def test_one_transient_status_then_200_stores_the_item_once(repo, store, capsys, tmp_path, status):
    server = FakeServer(fail_on_call=2, status=status)

    code, out = _run(repo, store, server, capsys, tmp_path, tier="dev", sm2_override=False)

    (run_id,) = store.runs
    assert code == 0 and len(store.rows[run_id]) == 5 and len(server.bodies) == 6
    assert "retrying" in out.err


def test_retry_backoff_doubles_and_gives_up_after_three_retries(repo, store, capsys, tmp_path, monkeypatch):
    slept = []
    monkeypatch.setattr(runner, "_sleep", slept.append)
    server = FakeServer(fail_from_call=1, status=503)

    code, out = _run(repo, store, server, capsys, tmp_path, tier="dev", sm2_override=False)

    (run_id, run), = store.runs.items()
    assert code == 1 and run["status"] == "failed" and store.rows[run_id] == []
    assert len(server.bodies) == 4 and slept == [2.0, 4.0, 8.0]
    assert "http 503" in out.err


@pytest.mark.parametrize("status,expected", [(429, ServerBusy), (503, ServerBusy), (400, RunAborted)])
def test_ask_classifies_429_and_5xx_as_transient_and_other_statuses_as_not(status, expected):
    import httpx

    from runner.client import ask

    client = httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(status, json={})),
                          base_url="http://ask.test")

    with pytest.raises(expected) as exc:
        ask(client, {"question": "q"}, jwt="j", eval_key="k")

    assert isinstance(exc.value, Transient) is (expected is ServerBusy)


# --- resume ----------------------------------------------------------------------------------


def _abort_after(repo, store, capsys, tmp_path, n, **kw):
    """A run whose server fails for good after ``n`` answered items."""
    code, _ = _run(repo, store, FakeServer(fail_from_call=n + 1, status=503), capsys, tmp_path, **kw)
    (run_id,) = store.runs
    assert code == 1 and store.runs[run_id]["status"] == "failed" and len(store.rows[run_id]) == n
    return run_id


def test_resume_finishes_an_aborted_test_run_with_one_row_per_question_and_the_same_run_id(
    test_repo, test_store, server, capsys, tmp_path
):
    run_id = _abort_after(test_repo, test_store, capsys, tmp_path, 3)
    stored_before = {r["question_id"] for r in test_store.rows[run_id]}

    code, _ = _run(test_repo, test_store, server, capsys, tmp_path, resume=run_id)

    ids = [r["question_id"] for r in test_store.rows[run_id]]
    assert code == 0 and list(test_store.runs) == [run_id] and test_store.runs[run_id]["status"] == "completed"
    assert len(ids) == 5 and len(set(ids)) == 5 and stored_before < set(ids)
    assert len(server.bodies) == 2  # only the missing questions are asked
    assert {json.loads(b)["question_id"] for b in server.bodies}.isdisjoint(stored_before)
    artifact = (tmp_path / "runs" / f"{run_id}.json").read_bytes()
    assert artifact == render_artifact(test_store.get_run(run_id), test_store.results(run_id))
    assert len(json.loads(artifact)["results"]) == 5


def test_resume_recomputes_cost_and_cache_hits_from_all_rows(
    test_repo, test_store, server, capsys, tmp_path, monkeypatch
):
    from decimal import Decimal

    from runner import cost

    run_id = _abort_after(test_repo, test_store, capsys, tmp_path, 3)
    seen = []

    def spy(records, **kwargs):
        records = list(records)
        seen.append(len(records))
        return Decimal("1.250000"), {"split": len(records)}

    monkeypatch.setattr(cost, "aggregate", spy)

    _run(test_repo, test_store, server, capsys, tmp_path, resume=run_id)

    assert seen == [5]  # all stored rows, not just the 2 asked after the resume
    assert test_store.runs[run_id]["cost_usd"] == Decimal("1.250000")
    assert test_store.runs[run_id]["cache_hits"] == {"split": 5}


def test_resume_after_a_new_commit_is_refused(test_repo, test_store, server, capsys, tmp_path):
    from conftest import commit_all

    run_id = _abort_after(test_repo, test_store, capsys, tmp_path, 3)
    (test_repo / "note.txt").write_text("x")
    commit_all(test_repo)
    # a freeze tag still sits on the lineage; only the commit moved
    server_after = FakeServer()

    code, out = _run(test_repo, test_store, server_after, capsys, tmp_path, resume=run_id)

    assert code == 1 and "resume_mismatch" in out.err and "git_commit" in out.err and server_after.bodies == []
    assert test_store.runs[run_id]["status"] == "failed" and len(test_store.rows[run_id]) == 3


def test_resume_with_a_changed_config_hash_is_refused_before_storing(repo, store, server, capsys, tmp_path):
    from types import SimpleNamespace

    from runner import auth

    _run(repo, store, server, capsys, tmp_path, tier="dev", sm2_override=False)
    (run_id,) = store.runs
    store.rows[run_id].clear()
    plan = SimpleNamespace(items=runner.build_plan(
        "dev", questions_dir=repo / "work" / "questions" / "eval_v2", rung="V3", corpus_version="corpus-v1").items[:1])

    status, failure = runner.execute(plan, run_id, store, FakeServer().client(), auth.StaticToken("j"), "k",
                                     total=5, config_hash="some-other-hash", resuming=True)

    assert status == "failed" and failure.startswith("resume_mismatch") and store.rows[run_id] == []


def test_resume_of_an_unknown_or_completed_run_is_refused(test_repo, test_store, server, capsys, tmp_path):
    _refused("resume_mismatch", test_repo, test_store, server, capsys, tmp_path, resume="nope")


def test_resume_of_a_completed_test_run_is_test_already_run(test_repo, test_store, server, capsys, tmp_path):
    _seed_run(test_store, "test-V3-old", "completed")
    code, out = _run(test_repo, test_store, server, capsys, tmp_path, resume="test-V3-old")
    assert code == 1 and "test_already_run" in out.err and server.bodies == []


def test_resume_for_a_different_rung_is_refused(test_repo, test_store, server, capsys, tmp_path):
    _seed_run(test_store, "test-V6-old", "failed", rung="V6")
    code, out = _run(test_repo, test_store, server, capsys, tmp_path, resume="test-V6-old")
    assert code == 1 and "resume_mismatch" in out.err and server.bodies == []


def test_single_test_run_in_the_peak_window_is_refused_before_any_write(
    test_repo, test_store, server, capsys, tmp_path
):
    code, out = _run(test_repo, test_store, server, capsys, tmp_path, now=PEAK)

    assert code == 1 and "peak_hours" in out.err and server.bodies == [] and test_store.runs == {}


def test_a_dev_run_in_the_peak_window_only_warns_and_stores_the_tier(repo, store, server, capsys, tmp_path):
    code, out = _run(repo, store, server, capsys, tmp_path, tier="dev", sm2_override=False, now=PEAK)

    (run,) = store.runs.values()
    assert code == 0 and "peak hours" in out.err and run["price_tier"] == "peak"


def test_resume_prices_all_rows_at_the_stored_tier(repo, store, capsys, tmp_path, monkeypatch):
    from decimal import Decimal

    from runner import cost

    _run(repo, store, FakeServer(fail_from_call=3, status=503), capsys, tmp_path,
         tier="dev", sm2_override=False, now=PEAK)
    (run_id,) = store.runs
    tiers = []
    monkeypatch.setattr(cost, "aggregate", lambda records, tier, **kw: tiers.append(tier) or (Decimal("0"), {}))

    code, _ = _run(repo, store, FakeServer(), capsys, tmp_path, tier="dev", sm2_override=False, resume=run_id)

    assert code == 0 and tiers == ["peak"] and store.runs[run_id]["price_tier"] == "peak"


def test_resume_with_a_different_sm2_override_is_refused(test_repo, test_store, server, capsys, tmp_path):
    run_id = _abort_after(test_repo, test_store, capsys, tmp_path, 3)

    code, out = _run(test_repo, test_store, server, capsys, tmp_path, resume=run_id, sm2_override=False)

    assert code == 1 and server.bodies == [] and test_store.runs[run_id]["status"] == "failed"
    assert "resume_mismatch" in out.err and "sm2_override" in out.err


def test_resume_with_a_different_scope_is_refused(repo, store, server, capsys, tmp_path):
    run_id = _abort_after(repo, store, capsys, tmp_path, 3, tier="dev", sm2_override=True)

    code, out = _run(repo, store, server, capsys, tmp_path, tier="dev", resume=run_id, sm2_override=True, scope="all")

    assert code == 1 and server.bodies == [] and "resume_mismatch" in out.err and "scope" in out.err


# --- run-test --------------------------------------------------------------------------------


def _rungs(server):
    return [json.loads(b)["rung"] for b in server.bodies]


def test_dry_run_lists_the_nine_configs_in_order_with_counts_and_calls_nothing(
    test_repo, test_store, server, capsys, tmp_path
):
    code, out = _run_test(test_repo, test_store, server, capsys, tmp_path, dry_run=True)

    plan = [ln.split() for ln in out.out.splitlines() if ln.startswith("runner: plan")]
    assert code == 0 and server.bodies == [] and test_store.runs == {}
    assert [p[2] for p in plan] == list(runner.TEST_CONFIGS) == [
        "B_prompt", "V6", "V6_shadow", "V3", "B_thr", "V0", "V5a", "V5b", "B0"]
    assert all(p[3] == "total=5" and p[4] == "llm=4" for p in plan)  # the tiny repo: 3 civil-family + 1 unanswerable


def test_run_test_runs_all_nine_configs_in_order_with_stage_cache(test_repo, test_store, server, capsys, tmp_path):
    code, _ = _run_test(test_repo, test_store, server, capsys, tmp_path)

    order = list(dict.fromkeys(_rungs(server)))
    bodies = [json.loads(b) for b in server.bodies]
    assert code == 0 and order == list(runner.TEST_CONFIGS) and len(bodies) == 9 * 5
    assert all(b["stage_cache"] is True and b["debug"] is True for b in bodies)
    assert sum("stop_after" not in b for b in bodies) == 9 * 4
    assert {r["status"] for r in test_store.runs.values()} == {"completed"}


def test_run_test_gates_every_config_before_the_first_call(test_repo, test_store, server, capsys, tmp_path):
    _seed_run(test_store, "test-B0-old", "completed", rung="B0")  # the LAST config is already done

    code, out = _run_test(test_repo, test_store, server, capsys, tmp_path)

    assert code == 1 and "test_already_run" in out.err and server.bodies == []
    assert list(test_store.runs) == ["test-B0-old"]


def test_run_test_resume_refuses_a_completed_config_from_another_commit(
    test_repo, test_store, server, capsys, tmp_path
):
    _seed_run(test_store, "test-B_prompt-old", "completed", rung="B_prompt", git_commit="old-commit",
              question_set_sha256="q", corpus_fingerprint="fp-1")

    code, out = _run_test(test_repo, test_store, server, capsys, tmp_path, resume=True)

    assert code == 1 and "resume_mismatch" in out.err and "git_commit" in out.err and server.bodies == []


def test_run_test_resume_is_refused_on_dev(repo, store, server, capsys, tmp_path):
    code, out = _run_test(repo, store, server, capsys, tmp_path, tier="dev", resume=True)

    assert code == 2 and "--resume" in out.err and server.bodies == [] and store.runs == {}


def test_run_test_without_resume_refuses_an_unfinished_config(test_repo, test_store, server, capsys, tmp_path):
    _seed_run(test_store, "test-V3-old", "failed")

    code, out = _run_test(test_repo, test_store, server, capsys, tmp_path)

    assert code == 1 and "test_run_incomplete" in out.err and server.bodies == []


def test_peak_window_stops_before_the_next_config_and_resume_continues(
    test_repo, test_store, server, capsys, tmp_path
):
    times = iter([OFF_PEAK, OFF_PEAK, PEAK])  # third config would start in the peak window

    code, out = _run_test(test_repo, test_store, server, capsys, tmp_path, clock=lambda: next(times))

    assert code == 1 and "peak_hours" in out.err and "V6_shadow" in out.err
    assert list(dict.fromkeys(_rungs(server))) == ["B_prompt", "V6"]
    assert sorted(r["rung"] for r in test_store.runs.values() if r["status"] == "completed") == ["B_prompt", "V6"]

    code, out = _run_test(test_repo, test_store, server, capsys, tmp_path, resume=True)

    assert code == 0
    assert list(dict.fromkeys(_rungs(server)[10:])) == list(runner.TEST_CONFIGS[2:])
    assert len(test_store.runs) == 9 and {r["status"] for r in test_store.runs.values()} == {"completed"}


def test_run_test_resume_continues_an_aborted_config_under_its_run_id(
    test_repo, test_store, capsys, tmp_path
):
    flaky = FakeServer(fail_from_call=8, status=503)  # B_prompt (5 items) done, V6 stops after 2

    code, _ = _run_test(test_repo, test_store, flaky, capsys, tmp_path)
    v6 = next(r["run_id"] for r in test_store.runs.values() if r["rung"] == "V6")
    assert code == 1 and test_store.runs[v6]["status"] == "failed" and len(test_store.rows[v6]) == 2

    server = FakeServer()
    code, _ = _run_test(test_repo, test_store, server, capsys, tmp_path, resume=True)

    assert code == 0 and len(test_store.rows[v6]) == 5 and len(test_store.runs) == 9
    assert len(server.bodies) == 3 + 7 * 5  # V6 remainder, then the 7 other configs
    assert len({r["run_id"] for r in test_store.runs.values() if r["rung"] == "V6"}) == 1


def test_run_test_on_dev_never_creates_a_test_row_and_skips_the_peak_rule(
    repo, store, server, capsys, tmp_path
):
    code, _ = _run_test(repo, store, server, capsys, tmp_path, tier="dev", clock=lambda: PEAK)

    assert code == 0 and {r["tier"] for r in store.runs.values()} == {"dev"} and len(store.runs) == 9


def test_run_test_cli_requires_a_tier(capsys):
    with pytest.raises(SystemExit):
        runner.build_parser().parse_args(["run-test", "--corpus-version", "v1.0"])


def test_split_gate_script_is_the_real_one():
    assert gate.VERIFY_SPLIT.is_file()
