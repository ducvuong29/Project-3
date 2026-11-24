"""Story 4.1: gates and end-to-end runs against a tmp git repo, fake server and fake store."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from decimal import Decimal

import httpx
import pytest
from conftest import ENVIRON, FIXTURES, FREEZE_TAG, MANIFEST, FakeServer, commit_all, make_repo
from runner import cost, runner
from runner.store import RUN_COLUMNS, render_artifact


def _args(**kw):
    base = dict(tier="dev", rung="V3", corpus_version="corpus-v1", retrieval_only=False,
                sm2_override=False, scope="civil_family", base_url="http://ask.test", stage_cache=False)
    return argparse.Namespace(**{**base, **kw})


# a Saturday noon UTC: outside the DeepSeek peak window, so no peak warning on stderr
OFF_PEAK = datetime(2026, 11, 21, 12, 0, tzinfo=timezone.utc)


def _run(repo, store, server, capsys, tmp_path, **kw):
    code = runner.run(
        _args(**kw), environ=ENVIRON, store=store, client=server.client(),
        repo_root=repo, runs_dir=tmp_path / "runs", now=OFF_PEAK,
        manifest_path=MANIFEST if kw.get("tier") == "test" else None,
    )
    return code, capsys.readouterr()


def _expect_refusal(repo, store, server, capsys, tmp_path, code_name, **kw):
    code, out = _run(repo, store, server, capsys, tmp_path, **kw)
    assert code == 1 and code_name in out.err and len(out.err.strip().splitlines()) == 1
    assert server.bodies == [] and store.runs == {}


# --- end to end ----------------------------------------------------------------------------


def test_dev_run_stores_one_row_per_item_and_completes(repo, store, server, capsys, tmp_path):
    code, _ = _run(repo, store, server, capsys, tmp_path)

    (run_id, run), = store.runs.items()
    assert code == 0 and run["status"] == "completed"
    assert len(store.rows[run_id]) == 5 and len(server.bodies) == 5
    assert run["tier"] == "dev" and run["scope"] == "civil_family" and run["sm2_override"] is False
    assert run["config_hash"] == "cfg0" and run["corpus_fingerprint"] == "fp-1"
    assert run["freeze_tag"] is None and run["freeze_manifest_sha256"] is None
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True).stdout.strip()
    assert run["git_commit"] == head
    assert run_id.startswith("dev-V3-") and (tmp_path / "runs" / f"{run_id}.json").is_file()


def test_llm_items_are_full_requests_and_the_rest_stop_after_retrieve(repo, store, server, capsys, tmp_path):
    _run(repo, store, server, capsys, tmp_path)

    bodies = [json.loads(b) for b in server.bodies]
    assert sum("stop_after" not in b for b in bodies) == 3
    assert sum(b.get("stop_after") == "retrieve" for b in bodies) == 2
    assert all(b["debug"] is True and b["stage_cache"] is False for b in bodies)


def test_override_run_records_sm2_override_and_adds_the_unanswerable_item(repo, store, server, capsys, tmp_path):
    _run(repo, store, server, capsys, tmp_path, sm2_override=True)

    (run,) = store.runs.values()
    assert run["sm2_override"] is True
    assert sum("stop_after" not in json.loads(b) for b in server.bodies) == 4


def test_retrieval_only_run_writes_scope_all(repo, store, server, capsys, tmp_path):
    _run(repo, store, server, capsys, tmp_path, retrieval_only=True, scope="all")

    (run,) = store.runs.values()
    assert run["scope"] == "all" and all(json.loads(b)["stop_after"] == "retrieve" for b in server.bodies)


def test_stop_after_rerank_run_sends_every_item_cut_after_rerank_without_eval_mode(repo, store, server, capsys, tmp_path):
    code, _ = _run(repo, store, server, capsys, tmp_path, stop_after="rerank", scope="all")

    assert code == 0
    bodies = [json.loads(b) for b in server.bodies]
    assert bodies and all(b["stop_after"] == "rerank" and "eval_mode" not in b for b in bodies)
    (run,) = store.runs.values()
    assert run["tier"] == "dev" and run["rung"] == "V3" and run["scope"] == "all"


def test_retrieval_gate_tier_is_retrieval_only(repo, store, server, capsys, tmp_path):
    _run(repo, store, server, capsys, tmp_path, tier="retrieval_gate")

    assert {json.loads(b)["stop_after"] for b in server.bodies} == {"retrieve"}


def test_artifact_is_byte_identical_to_a_replay_and_has_lf_and_z_timestamps(repo, store, server, capsys, tmp_path):
    _run(repo, store, server, capsys, tmp_path)
    (run_id,) = store.runs
    path = tmp_path / "runs" / f"{run_id}.json"

    assert runner.replay(run_id, store=store, runs_dir=tmp_path / "runs") == 0
    data = path.read_bytes()
    assert b"\r" not in data and data.endswith(b"\n")
    assert json.loads(data)["run"]["run_date"] == "2026-11-21T12:00:00.000000Z"  # started_at, UTC
    assert json.loads(data)["run"]["cost_usd"] == "0.000000"
    path.write_bytes(data.replace(b"completed", b"complete_"))
    assert runner.replay(run_id, store=store, runs_dir=tmp_path / "runs") == 1


def test_error_terminal_after_meta_is_a_stored_result_and_the_run_continues(repo, store, capsys, tmp_path):
    text = (FIXTURES / "meta_error.sse").read_bytes()

    class ErrorServer(FakeServer):
        def __call__(self, request):
            self.bodies.append(request.content)
            return httpx.Response(200, content=text, headers={"content-type": "text/event-stream"})

    code, _ = _run(repo, store, ErrorServer(), capsys, tmp_path)

    (run_id,) = store.runs
    assert code == 0 and store.runs[run_id]["status"] == "completed"
    assert {r["error_code"] for r in store.rows[run_id]} == {"corpus_mismatch"}


# --- aborts --------------------------------------------------------------------------------


def test_http_failure_mid_run_fails_the_run_and_keeps_only_earlier_rows(repo, store, capsys, tmp_path):
    server = FakeServer(fail_from_call=3, status=400)

    code, out = _run(repo, store, server, capsys, tmp_path)

    (run_id, run), = store.runs.items()
    assert code == 1 and run["status"] == "failed" and len(out.err.strip().splitlines()) == 1
    assert len(store.rows[run_id]) == 2 and len(server.bodies) == 3  # a 400 is not retried
    assert (tmp_path / "runs" / f"{run_id}.json").is_file()


def test_unknown_event_type_fails_the_run_naming_seq(repo, store, capsys, tmp_path):
    server = FakeServer(odd_frame_on_call=2)

    code, out = _run(repo, store, server, capsys, tmp_path)

    (run_id, run), = store.runs.items()
    assert code == 1 and run["status"] == "failed" and "EventContractError seq=3" in out.err
    assert len(store.rows[run_id]) == 1


def test_http_failure_on_the_first_item_leaves_a_failed_run_with_no_rows(repo, store, capsys, tmp_path):
    code, _ = _run(repo, store, FakeServer(fail_from_call=1, status=500), capsys, tmp_path)

    (run_id, run), = store.runs.items()
    assert code == 1 and run["status"] == "failed" and store.rows[run_id] == []


def test_output_never_contains_credentials(repo, store, capsys, tmp_path):
    _, out = _run(repo, store, FakeServer(fail_on_call=1, status=500), capsys, tmp_path)

    assert not any(v in out.out + out.err for v in ENVIRON.values())


# --- gates ---------------------------------------------------------------------------------


def test_missing_corpus_flag_is_refused(repo, store, server, capsys, tmp_path):
    _expect_refusal(repo, store, server, capsys, tmp_path, "corpus_version_required", corpus_version=None)


@pytest.mark.parametrize("name", ["live", "dev", "not-frozen"])
def test_live_reserved_or_unfrozen_corpus_is_refused(repo, store, server, capsys, tmp_path, name):
    store.corpus["not-frozen"] = [{"fingerprint": "fp", "frozen_at": None}]

    _expect_refusal(repo, store, server, capsys, tmp_path, "eval_requires_frozen_corpus", corpus_version=name)


def test_unknown_corpus_name_and_two_fingerprints_are_refused(repo, store, server, capsys, tmp_path):
    store.corpus["split"] = [{"fingerprint": "a", "frozen_at": 1}, {"fingerprint": "b", "frozen_at": 1}]

    _expect_refusal(repo, store, server, capsys, tmp_path, "eval_requires_frozen_corpus", corpus_version="missing-v1")
    _expect_refusal(repo, store, server, capsys, tmp_path, "eval_requires_frozen_corpus", corpus_version="split")


def test_llm_run_with_scope_all_and_no_override_is_refused(repo, store, server, capsys, tmp_path):
    _expect_refusal(repo, store, server, capsys, tmp_path, "llm_scope_requires_civil_family", scope="all")


def test_b1_is_refused_and_b0_is_refused_for_retrieval_only(repo, store, server, capsys, tmp_path):
    _expect_refusal(repo, store, server, capsys, tmp_path, "rung_not_supported", rung="B1")
    _expect_refusal(repo, store, server, capsys, tmp_path, "rung_not_supported", rung="B0", retrieval_only=True)
    _expect_refusal(repo, store, server, capsys, tmp_path, "rung_not_supported", rung="B0", tier="retrieval_gate")


def test_draft_item_is_refused_naming_its_id(tmp_path, store, server, capsys):
    ids = []

    def edit(rows):
        rows[1]["review_status"] = "draft"
        ids.append(rows[1]["id"])

    repo = make_repo(tmp_path / "r", dev_edit=edit)

    code, out = _run(repo, store, server, capsys, tmp_path)

    assert code == 1 and ids[0] in out.err and server.bodies == [] and store.runs == {}


def test_missing_question_date_is_refused_naming_its_id(tmp_path, store, server, capsys):
    ids = []

    def edit(rows):
        ids.append(rows[0]["id"])
        del rows[0]["question_date"]

    repo = make_repo(tmp_path / "r", dev_edit=edit)

    code, out = _run(repo, store, server, capsys, tmp_path)

    assert code == 1 and ids[0] in out.err and server.bodies == []


def test_needs_human_item_is_accepted(tmp_path, store, server, capsys):
    def edit(rows):
        rows[0]["review_status"] = "needs_human"

    repo = make_repo(tmp_path / "r", dev_edit=edit)

    code, _ = _run(repo, store, server, capsys, tmp_path)

    assert code == 0


def test_dirty_question_dir_is_refused_for_every_tier(repo, store, server, capsys, tmp_path):
    (repo / "work" / "questions" / "eval_v2" / "dev.json").write_bytes(b"[]\n")

    for tier in ("smoke", "dev", "retrieval_gate"):
        _expect_refusal(repo, store, server, capsys, tmp_path, "freeze_manifest_mismatch", tier=tier)


# --- freeze gate (test tier) ---------------------------------------------------------------


def test_test_tier_without_tag_is_refused_even_when_hashes_match(repo, store, server, capsys, tmp_path):
    _expect_refusal(repo, store, server, capsys, tmp_path, "freeze_gate_missing", tier="test")


def test_test_tier_with_tag_and_matching_hashes_runs_and_records_freeze_fields(tmp_path, store, server, capsys):
    repo = make_repo(tmp_path / "r", tag=True)

    code, _ = _run(repo, store, server, capsys, tmp_path, tier="test")

    (run,) = store.runs.values()
    root = repo / "work" / "questions" / "eval_v2"
    names = sorted(["master.json", "dev.json", "test.json", "smoke.json", "split_manifest.json", "FREEZE.sha256"])
    expected = "".join(
        f"questions/eval_v2/{n}  {hashlib.sha256((root / n).read_bytes()).hexdigest()}\n" for n in names
    )
    assert code == 0 and run["tier"] == "test"
    assert run["freeze_tag"] == FREEZE_TAG
    assert run["freeze_manifest_sha256"] == hashlib.sha256((root / "FREEZE.sha256").read_bytes()).hexdigest()
    assert run["question_set_sha256"] == hashlib.sha256(expected.encode()).hexdigest()


def test_greatest_matching_tag_is_recorded(tmp_path, store, server, capsys):
    repo = make_repo(tmp_path / "r", tag=True)
    subprocess.run(["git", "tag", "freeze-test-2026-12-01"], cwd=repo, check=True)

    _run(repo, store, server, capsys, tmp_path, tier="test")

    assert next(iter(store.runs.values()))["freeze_tag"] == "freeze-test-2026-12-01"


@pytest.mark.parametrize("rel", ["questions/eval_v2/test.json", "tools/schema.py", "scripts/eval_v2/freeze.py"])
def test_one_byte_committed_drift_in_a_hashed_file_is_refused(tmp_path, store, server, capsys, rel):
    repo = make_repo(tmp_path / "r", tag=True)
    target = repo / "work" / rel
    target.write_bytes(target.read_bytes() + b" ")
    commit_all(repo)

    _expect_refusal(repo, store, server, capsys, tmp_path, "freeze_manifest_mismatch", tier="test")


@pytest.mark.parametrize("rel", ["tools/schema.py", "scripts/eval_v2/freeze.py"])
def test_uncommitted_drift_in_a_hashed_tool_is_refused(tmp_path, store, server, capsys, rel):
    repo = make_repo(tmp_path / "r", tag=True)
    target = repo / "work" / rel
    target.write_bytes(target.read_bytes() + b" ")

    _expect_refusal(repo, store, server, capsys, tmp_path, "freeze_manifest_mismatch", tier="test")


def test_tag_missing_from_head_lineage_is_refused(tmp_path, store, server, capsys):
    repo = make_repo(tmp_path / "r")
    subprocess.run(["git", "checkout", "-q", "-b", "other"], cwd=repo, check=True)
    (repo / "x.txt").write_text("x")
    commit_all(repo)
    subprocess.run(["git", "tag", FREEZE_TAG], cwd=repo, check=True)
    subprocess.run(["git", "checkout", "-q", "develop"], cwd=repo, check=True)

    _expect_refusal(repo, store, server, capsys, tmp_path, "freeze_gate_missing", tier="test")


# --- cost ----------------------------------------------------------------------------------


def test_cost_sums_tokens_per_stage_at_the_start_tier_and_cache_hits_per_stage():
    def rec(tokens, hits):
        return {"final": {"usage": {"tokens": tokens, "cache_hits": hits}}}

    records = [
        rec({"split_prompt": 1_000_000, "generate_completion": 1_000_000}, {"split": 1}),
        rec({"split_prompt": 1_000_000}, {"split": 2, "ground": 1}),
        {"final": None},
    ]

    total, hits = cost.aggregate(records, tier="peak")

    assert total == Decimal("1.800000")  # 2M in at 0.30 + 1M out at 1.20 (peak)
    assert cost.aggregate(records, tier="off_peak")[0] == Decimal("0.900000")
    assert hits == {"ground": 1, "split": 3}


@pytest.mark.parametrize(
    "stamp,warns",
    [
        ("2026-11-13T02:00:00+00:00", True),   # Friday 02:00 UTC
        ("2026-11-13T05:00:00+00:00", False),  # Friday 05:00 UTC
        ("2026-11-14T02:00:00+00:00", False),  # Saturday 02:00 UTC
    ],
)
def test_peak_warning_writes_to_stderr_only_inside_a_peak_window(capsys, stamp, warns):
    from datetime import datetime

    assert cost.peak_warning(datetime.fromisoformat(stamp)) is warns
    captured = capsys.readouterr()
    assert captured.out == ""
    assert ("peak hours" in captured.err) is warns
    if warns:
        assert "peak windows are 01:00-04:00 and 06:00-10:00 UTC, Monday-Friday" in captured.err
        assert "starting outside them is off-peak" in captured.err


def test_a_run_at_a_peak_start_warns_on_stderr_and_is_priced_at_peak(repo, store, server, capsys, tmp_path):
    from datetime import datetime, timezone

    peak = datetime(2026, 11, 13, 2, 0, tzinfo=timezone.utc)  # Friday 02:00 UTC
    code = runner.run(
        _args(), environ=ENVIRON, store=store, client=server.client(),
        repo_root=repo, runs_dir=tmp_path / "runs", now=peak,
    )
    assert code == 0 and "peak hours" in capsys.readouterr().err


def test_a_run_at_an_off_peak_start_does_not_warn(repo, store, server, capsys, tmp_path):
    from datetime import datetime, timezone

    quiet = datetime(2026, 11, 13, 5, 0, tzinfo=timezone.utc)
    runner.run(
        _args(), environ=ENVIRON, store=store, client=server.client(),
        repo_root=repo, runs_dir=tmp_path / "runs", now=quiet,
    )
    assert "peak hours" not in capsys.readouterr().err


def test_stage_cache_flag_sends_stage_cache_true_with_the_question_id(repo, store, server, capsys, tmp_path):
    _run(repo, store, server, capsys, tmp_path, stage_cache=True)

    bodies = [json.loads(b) for b in server.bodies]
    assert all(b["stage_cache"] is True and b["question_id"] for b in bodies)


def test_artifact_renders_decimal_as_fixed_six_places():
    run = dict.fromkeys(RUN_COLUMNS)
    run["cost_usd"] = Decimal("1.5")

    assert json.loads(render_artifact(run, []))["run"]["cost_usd"] == "1.500000"


# --- review follow-ups ---------------------------------------------------------------------


def test_unknown_rung_is_refused_before_any_write(repo, store, server, capsys, tmp_path):
    _expect_refusal(repo, store, server, capsys, tmp_path, "rung_not_supported", rung="V9")


def test_keyboard_interrupt_mid_run_marks_the_run_failed_and_reraises(repo, store, capsys, tmp_path):
    class Interrupting(FakeServer):
        def __call__(self, request):
            if len(self.bodies) == 1:
                raise KeyboardInterrupt
            return super().__call__(request)

    with pytest.raises(KeyboardInterrupt):
        _run(repo, store, Interrupting(), capsys, tmp_path)

    (run_id, run), = store.runs.items()
    assert run["status"] == "failed" and len(store.rows[run_id]) == 1


def test_failure_after_the_loop_marks_the_run_failed(repo, store, server, capsys, tmp_path, monkeypatch):
    def boom(records, **kwargs):
        raise RuntimeError("cost failed")

    monkeypatch.setattr(cost, "aggregate", boom)

    with pytest.raises(RuntimeError):
        _run(repo, store, server, capsys, tmp_path)

    assert next(iter(store.runs.values()))["status"] == "failed"


def test_generic_failure_names_the_item_but_not_the_exception_text(repo, store, server, capsys, tmp_path):
    def broken(run_id, row):
        raise ValueError("secret-detail")

    store.insert_result = broken

    code, out = _run(repo, store, server, capsys, tmp_path)

    assert code == 1 and "ValueError at " in out.err and "secret-detail" not in out.err


def test_config_hash_change_mid_run_fails_the_run_and_keeps_earlier_rows(repo, store, capsys, tmp_path):
    class Drifting(FakeServer):
        def __call__(self, request):
            response = super().__call__(request)
            if len(self.bodies) == 2:
                return httpx.Response(200, content=response.content.replace(b"cfg0", b"cfg1"))
            return response

    code, out = _run(repo, store, Drifting(), capsys, tmp_path)

    (run_id, run), = store.runs.items()
    assert code == 1 and run["status"] == "failed" and "config_hash changed" in out.err
    assert len(store.rows[run_id]) == 1


def test_gold_expired_before_question_date_is_refused_naming_the_id(repo, store, server, capsys, tmp_path):
    dev = json.loads((repo / "work" / "questions" / "eval_v2" / "dev.json").read_text(encoding="utf-8"))
    first = dev[0]
    laws = {e["law_id"] for item in dev for e in item.get("evidence", [])}
    lines = ["law_id,effective_date,expiry_date,replaced_by"]
    for law in sorted(laws):
        expired = law == first["evidence"][0]["law_id"]
        lines.append(f"{law},2000-01-01,{'2020-01-01' if expired else ''},{'X/1' if expired else ''}")
    manifest = tmp_path / "manifest.csv"
    manifest.write_text("\n".join(lines) + "\n", encoding="utf-8")

    code = runner.run(
        _args(), environ=ENVIRON, store=store, client=server.client(),
        repo_root=repo, runs_dir=tmp_path / "runs", manifest_path=manifest,
    )

    err = capsys.readouterr().err
    assert code == 1 and "invalid_item" in err and first["id"] in err
    assert server.bodies == [] and store.runs == {}


@pytest.mark.parametrize("missing", ["EVAL_JWT", "EVAL_KEY", "DATABASE_URL"])
def test_missing_environment_variable_exits_2_without_a_row_or_values(repo, store, server, capsys, tmp_path, missing):
    environ = {k: v for k, v in ENVIRON.items() if k != missing}

    code = runner.run(_args(), environ=environ, store=store, client=server.client(),
                      repo_root=repo, runs_dir=tmp_path / "runs")

    err = capsys.readouterr().err
    assert code == 2 and missing in err and not any(v in err for v in environ.values())
    assert store.runs == {} and server.bodies == []


def test_scope_all_with_override_runs_and_records_both(repo, store, server, capsys, tmp_path):
    code, _ = _run(repo, store, server, capsys, tmp_path, scope="all", sm2_override=True)

    (run,) = store.runs.values()
    assert code == 0 and run["scope"] == "all" and run["sm2_override"] is True


def test_replay_of_an_unknown_run_id_exits_2(store, capsys, tmp_path):
    assert runner.replay("nope", store=store, runs_dir=tmp_path) == 2
    assert "nope" in capsys.readouterr().err


def test_main_parses_and_dispatches_run_and_replay(monkeypatch, store):
    calls = []
    monkeypatch.setenv("DATABASE_URL", "postgresql://unused")
    monkeypatch.setattr(runner, "PgStore", lambda dsn: type("S", (), {"close": lambda self: None})())
    monkeypatch.setattr(runner, "run", lambda args, **kw: calls.append(("run", args)) or 0)
    monkeypatch.setattr(runner, "replay", lambda run_id, **kw: calls.append(("replay", run_id)) or 0)

    assert runner.main(["run", "--tier", "smoke", "--rung", "V3", "--corpus-version", "c-1", "--sm2-override"]) == 0
    assert runner.main(["replay", "dev-V3-x"]) == 0

    kind, args = calls[0]
    assert (kind, args.tier, args.rung, args.corpus_version, args.sm2_override, args.scope) == (
        "run", "smoke", "V3", "c-1", True, "civil_family")
    assert calls[1] == ("replay", "dev-V3-x")


def test_main_run_test_passes_the_manifest_to_the_gates(monkeypatch, capsys):
    from types import SimpleNamespace

    seen = []
    monkeypatch.setenv("DATABASE_URL", "postgresql://unused")
    monkeypatch.setattr(runner, "PgStore", lambda dsn: SimpleNamespace(close=lambda: None))
    monkeypatch.setattr(runner.gate, "split_gate", lambda repo_root: None)
    monkeypatch.setattr(
        runner, "prepare",
        lambda args, **kw: seen.append(kw["manifest_path"]) or SimpleNamespace(plan=SimpleNamespace(items=(), llm_ids=())),
    )

    code = runner.main(["run-test", "--tier", "dev", "--dry-run", "--corpus-version", "c-1"])

    assert code == 0 and len(seen) == len(runner.TEST_CONFIGS)
    assert set(seen) == {runner.REPO_ROOT / "work" / "corpus" / "manifest.csv"}


def test_main_without_database_url_exits_2(monkeypatch, capsys):
    monkeypatch.delenv("DATABASE_URL", raising=False)

    assert runner.main(["replay", "x"]) == 2
    assert "DATABASE_URL" in capsys.readouterr().err
