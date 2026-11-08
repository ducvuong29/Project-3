"""Story 3.1: ``scripts/bakeoff.py`` — report writing, two-arm trials, pin gate.

The script lives outside the API package, so it is loaded by path. Trials are driven by an
injected probe in most tests; one test exercises the default probe path with a fake registry
connector and a synthetic fixture index.
"""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import statistics
import sys
from pathlib import Path

import pytest

from config.models import ROLE_NAMES, load_model_roles

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "bakeoff.py"
MODELS = ROOT / "api" / "config" / "models.yaml"


@pytest.fixture(scope="module")
def cli():
    name = "bakeoff_under_test"
    spec = importlib.util.spec_from_file_location(name, SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _selection(cli, trials=None) -> dict:
    selection = copy.deepcopy(cli.DEFAULT_SELECTION)
    selection["trials"] = trials or []
    return selection


def _trial(
    model_a: str = "jina-reranker-v2-base-multilingual",
    model_b: str = "jina-reranker-v3",
    **overrides,
) -> dict:
    trial = {
        "role": "reranker",
        "base": {"provider": "jina", "model": model_a},
        "candidate": {"provider": "jina", "model": model_b},
        "queries": [f"câu hỏi dev {i}" for i in range(30)],
    }
    trial.update(overrides)
    return trial


def _write_config(tmp_path, selection) -> Path:
    path = tmp_path / "selection.json"
    path.write_text(json.dumps(selection, ensure_ascii=False), encoding="utf-8")
    return path


def test_default_selection_matches_the_historical_models_yaml(cli, tmp_path) -> None:
    cli.validate_selection(cli.DEFAULT_SELECTION)
    historical = json.loads((ROOT / "eval/runs/model-selection-2026-11-01.json").read_text(encoding="utf-8"))
    path = tmp_path / "models.yaml"
    path.write_text(historical["models_yaml"]["content"], encoding="utf-8")
    roles = load_model_roles(path)
    for role in ROLE_NAMES:
        entry = cli.DEFAULT_SELECTION["roles"][role]
        assert getattr(roles, role).model == entry["model"]
        assert getattr(roles, role).provider == entry["provider"]
        assert getattr(roles, role).family == entry["family"]
        assert getattr(roles, role).selection_id == cli.DEFAULT_SELECTION["selection_id"]
    assert cli.DEFAULT_SELECTION["roles"]["embedding"]["dimension"] == 1024
    assert (
        cli.DEFAULT_SELECTION["roles"]["checker"]["family"]
        != cli.DEFAULT_SELECTION["roles"]["generator"]["family"]
    )


def test_report_writes_markdown_and_json_with_the_yaml_snapshot(cli, tmp_path, capsys) -> None:
    runs = tmp_path / "runs"
    rc = cli.main(["--out-dir", str(runs), "--date", "2026-11-01"])
    assert rc == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["complete"] is True
    assert summary["pinned"] is False
    report_path = runs / "model-selection-2026-11-01.json"
    note_path = runs / "model-selection-2026-11-01.md"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    note = note_path.read_text(encoding="utf-8")
    assert report["selection_id"] == "model-selection-2026-11-01"
    assert report["trial_status"] == "no Dev trial run"
    assert set(report["roles"]) == set(ROLE_NAMES)
    for entry in report["roles"].values():
        assert entry["model"]
        assert entry["source"].startswith("http")
        assert entry["reason"]
    assert report["roles"]["embedding"]["dimension"] == 1024
    assert report["roles"]["generator"]["dimension"] is None
    text = MODELS.read_text(encoding="utf-8")
    assert report["models_yaml"]["content"] == text
    assert report["models_yaml"]["sha256"] == hashlib.sha256(text.encode("utf-8")).hexdigest()
    assert report["models_yaml"]["path"] == "api/config/models.yaml"
    assert "No Dev trial run" in note
    assert report["models_yaml"]["sha256"] in note
    assert "# Model pins" in note
    assert "Test split was not retrieved" not in note
    assert "cannot verify query provenance" in note


def test_both_arms_run_and_the_first_query_is_excluded_from_each_p50(cli) -> None:
    trial = _trial()
    seen: list[tuple[str, int]] = []

    def probe(role, config, queries, *, environ=None):
        seen.append((config["model"], len(queries)))
        offset = 10 if config["model"] == "jina-reranker-v2-base-multilingual" else 100
        return [
            {
                "query_index": index,
                "query": query,
                "latency_ms": 5000.0 if index == 0 else float(offset + index),
            }
            for index, query in enumerate(queries)
        ]

    row = cli.run_trial(trial, probe=probe)
    assert row["status"] == "complete"
    assert seen == [
        ("jina-reranker-v2-base-multilingual", 30),
        ("jina-reranker-v3", 30),
    ]
    base_warm = [float(10 + index) for index in range(1, 30)]
    candidate_warm = [float(100 + index) for index in range(1, 30)]
    assert row["base_p50_ms"] == round(statistics.median(base_warm), 1)
    assert row["candidate_p50_ms"] == round(statistics.median(candidate_warm), 1)
    assert row["base_p50_ms"] != row["candidate_p50_ms"]
    assert row["knob"] == ["model"]
    assert len(row["base_rows"]) == 30
    assert len(row["candidate_rows"]) == 30
    note = cli.render_note(
        cli.build_report(_selection(cli, [trial]), [row], MODELS.read_text(encoding="utf-8"), MODELS)
    )
    assert "| Base p50 ms | Candidate p50 ms |" in note
    assert str(row["base_p50_ms"]) in note
    assert str(row["candidate_p50_ms"]) in note


def test_a_failed_query_in_the_candidate_arm_keeps_its_row_and_blocks_the_report(cli) -> None:
    trial = _trial()

    def probe(role, config, queries, *, environ=None):
        rows = [
            {"query_index": index, "query": query, "latency_ms": 20.0}
            for index, query in enumerate(queries)
        ]
        if config["model"] == "jina-reranker-v3":
            rows[3] = {
                "query_index": 3,
                "query": queries[3],
                "error": "provider timeout",
            }
        return rows

    row = cli.run_trial(trial, probe=probe)
    assert row["status"] == "incomplete"
    assert row["candidate_rows"][3]["error"] == "provider timeout"
    assert len(row["candidate_rows"]) == 30
    assert row["reason"].startswith("candidate: 1 of 30 queries failed")
    report = cli.build_report(
        _selection(cli, [trial]), [row], MODELS.read_text(encoding="utf-8"), MODELS
    )
    assert report["trial_status"] == "incomplete"
    assert report["complete"] is False
    assert "rerun before pinning" in cli.render_note(report)


def test_a_trial_under_30_queries_is_incomplete(cli) -> None:
    trial = _trial()
    trial["queries"] = trial["queries"][:29]
    row = cli.run_trial(trial, probe=lambda *args, **kwargs: pytest.fail("must not run"))
    assert row["status"] == "incomplete"
    assert "at least 30 sequential Dev queries" in row["reason"]


def test_candidates_differing_in_more_than_one_field_exit_non_zero(cli, tmp_path, capsys) -> None:
    trial = _trial()
    trial["candidate"]["top_n"] = 10
    config = _write_config(tmp_path, _selection(cli, [trial]))
    rc = cli.main(["--config", str(config), "--out-dir", str(tmp_path / "runs"), "--trial"])
    assert rc == 2
    error = capsys.readouterr().err
    assert "bakeoff: one_knob:" in error
    assert "differ in 2 fields" in error
    assert not (tmp_path / "runs" / "model-selection-2026-11-01.json").exists()


def test_one_changed_field_is_a_valid_trial(cli) -> None:
    cli.validate_trial(_trial())
    with pytest.raises(cli.SelectionError, match="exactly one knob"):
        cli.validate_trial(_trial(model_a="same", model_b="same"))


def test_an_unwired_knob_is_rejected(cli) -> None:
    trial = _trial(model_a="same", model_b="same")
    trial["candidate"]["family"] = "other"
    with pytest.raises(cli.SelectionError, match="not wired") as caught:
        cli.validate_trial(trial)
    assert caught.value.code == "unwired_knob"
    provider = _trial(model_a="same", model_b="same")
    provider["candidate"]["provider"] = "openai"
    with pytest.raises(cli.SelectionError, match="not wired") as caught:
        cli.validate_trial(provider)
    assert caught.value.code == "unwired_knob"
    nested = _trial(model_a="same", model_b="same")
    nested["candidate"]["params"] = {"top_n": 10}
    with pytest.raises(cli.SelectionError, match="params.top_n"):
        cli.validate_trial(nested)


def test_selection_rejects_unknown_top_level_and_role_keys(cli) -> None:
    selection = _selection(cli)
    selection["trial"] = []
    with pytest.raises(cli.SelectionError, match="unknown top-level key"):
        cli.validate_selection(selection)

    selection = _selection(cli)
    selection["roles"]["generator"]["dimension"] = 1024
    with pytest.raises(cli.SelectionError, match="roles.generator has unknown key"):
        cli.validate_selection(selection)


def test_selection_rejects_the_same_checker_and_generator_family(cli) -> None:
    selection = _selection(cli)
    selection["roles"]["checker"]["family"] = "DEEPSEEK"
    with pytest.raises(cli.SelectionError, match="must differ") as caught:
        cli.validate_selection(selection)
    assert caught.value.code == "invalid_selection"


def test_duplicate_queries_are_rejected(cli) -> None:
    trial = _trial()
    trial["queries"][1] = trial["queries"][0]
    with pytest.raises(cli.SelectionError, match="must be unique") as caught:
        cli.validate_trial(trial)
    assert caught.value.code == "duplicate_queries"


def test_trial_specs_that_were_not_run_block_pin(cli, tmp_path, capsys) -> None:
    config = _write_config(tmp_path, _selection(cli, [_trial()]))
    models = tmp_path / "models.yaml"
    models.write_text(MODELS.read_text(encoding="utf-8"), encoding="utf-8")
    rc = cli.main(
        [
            "--config",
            str(config),
            "--out-dir",
            str(tmp_path / "runs"),
            "--models-path",
            str(models),
            "--pin",
        ]
    )
    assert rc == 2
    assert "refusing --pin" in capsys.readouterr().err
    report = json.loads(
        (tmp_path / "runs" / "model-selection-2026-11-01.json").read_text(encoding="utf-8")
    )
    assert report["trial_status"] == "incomplete"
    assert report["trials"][0]["status"] == "not run"


def test_an_incomplete_trial_blocks_pin_at_the_cli(cli, tmp_path, capsys) -> None:
    trial = _trial()
    trial["queries"] = trial["queries"][:29]
    config = _write_config(tmp_path, _selection(cli, [trial]))
    models = tmp_path / "models.yaml"
    models.write_text(MODELS.read_text(encoding="utf-8"), encoding="utf-8")
    original = models.read_text(encoding="utf-8")
    rc = cli.main(
        [
            "--config",
            str(config),
            "--out-dir",
            str(tmp_path / "runs"),
            "--models-path",
            str(models),
            "--trial",
            "--pin",
        ]
    )
    assert rc == 2
    assert "refusing --pin" in capsys.readouterr().err
    assert models.read_text(encoding="utf-8") == original


def test_pin_rewrites_model_and_selection_id_and_keeps_comments(cli, tmp_path, capsys) -> None:
    models = tmp_path / "models.yaml"
    stale = MODELS.read_text(encoding="utf-8")
    stale = stale.replace("model: deepseek-flash", "model: old-generator")
    stale = stale.replace("model: Qwen/Qwen3-235B-A22B-Instruct-2507", "model: old-checker")
    stale = stale.replace(
        "selection_id: model-selection-2026-11-01", "selection_id: old-selection"
    )
    models.write_text(stale, encoding="utf-8")
    runs = tmp_path / "runs"
    rc = cli.main(["--out-dir", str(runs), "--models-path", str(models), "--pin"])
    assert rc == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["pinned"] is True
    pinned = models.read_text(encoding="utf-8")
    assert "model: deepseek-flash" in pinned
    assert "model: gpt-5.4-nano" in pinned
    assert pinned.count("selection_id: model-selection-2026-11-01") == 4
    assert "# Model pins" in pinned and "halfvec(N)" in pinned
    assert b"\r\n" not in models.read_bytes()
    roles = load_model_roles(models)
    assert roles.generator.model == "deepseek-flash"
    assert roles.checker.model == "gpt-5.4-nano"
    assert {getattr(roles, role).selection_id for role in ROLE_NAMES} == {
        "model-selection-2026-11-01"
    }
    report = json.loads(
        (runs / "model-selection-2026-11-01.json").read_text(encoding="utf-8")
    )
    assert report["models_yaml"]["content"] == pinned
    assert report["models_yaml"]["sha256"] == hashlib.sha256(pinned.encode("utf-8")).hexdigest()
    assert report["complete"] is True


def test_pin_preserves_inline_comments_and_quotes_hash_values(cli, tmp_path) -> None:
    models = tmp_path / "models.yaml"
    stale = MODELS.read_text(encoding="utf-8").replace(
        "  model: deepseek-flash", "  model: old-generator  # keep me"
    )
    models.write_text(stale, encoding="utf-8")
    roles = copy.deepcopy(cli.DEFAULT_SELECTION["roles"])
    roles["generator"]["model"] = "weird # model"
    cli.pin_models_yaml(models, roles, "model-selection-2026-11-01")
    pinned = models.read_text(encoding="utf-8")
    assert '  model: "weird # model"  # keep me' in pinned
    assert load_model_roles(models).generator.model == "weird # model"
    cli.pin_models_yaml(models, roles, "model-selection-2026-11-01")
    assert '"weird # model"  # keep me' in models.read_text(encoding="utf-8")


def test_pin_refuses_a_models_file_with_a_missing_role(cli, tmp_path) -> None:
    source = MODELS.read_text(encoding="utf-8")
    start = source.index("checker:")
    end = source.index("reranker:")
    broken = tmp_path / "models.yaml"
    broken.write_text(source[:start] + source[end:], encoding="utf-8")
    with pytest.raises(cli.SelectionError, match="checker.model"):
        cli.pin_models_yaml(
            broken,
            cli.DEFAULT_SELECTION["roles"],
            "model-selection-2026-11-01",
        )
    assert broken.read_text(encoding="utf-8") == source[:start] + source[end:]
    assert not (tmp_path / "models.yaml.tmp").exists()


def test_diff_knobs_is_nested_aware(cli) -> None:
    base = {"provider": "jina", "model": "a", "params": {"top_n": 5}}
    assert cli.diff_knobs({**base, "model": "b"}, base) == ["model"]
    assert cli.diff_knobs(
        {**base, "model": "b", "params": {"top_n": 10}}, base
    ) == ["model", "params.top_n"]


def test_report_complete_recomputes_the_snapshot_hash(cli) -> None:
    report = cli.build_report(
        _selection(cli), [], "yaml", MODELS, generated_at="2026-11-01T00:00:00+00:00"
    )
    assert report["complete"] is True
    report["models_yaml"]["sha256"] = "0" * 64
    assert cli.report_complete(report) is False
    report = cli.build_report(
        _selection(cli), [], "yaml", MODELS, generated_at="2026-11-01T00:00:00+00:00"
    )
    report["models_yaml"]["content"] = "tampered"
    assert cli.report_complete(report) is False


def test_report_complete_requires_two_arm_evidence(cli) -> None:
    def probe(role, config, queries, *, environ=None):
        return [
            {"query_index": index, "query": query, "latency_ms": 20.0}
            for index, query in enumerate(queries)
        ]

    row = cli.run_trial(_trial(), probe=probe)
    report = cli.build_report(
        _selection(cli, [_trial()]), [row], "yaml", MODELS
    )
    assert report["complete"] is True

    report["trials"] = [{"status": "complete"}]
    assert cli.report_complete(report) is False
    report["trials"] = [{**row, "base_p50_ms": None}]
    assert cli.report_complete(report) is False


def test_date_must_match_the_selection_id(cli, tmp_path, capsys) -> None:
    rc = cli.main(["--date", "2026-12-01", "--out-dir", str(tmp_path / "runs")])
    assert rc == 2
    error = capsys.readouterr().err
    assert "embeds 2026-11-01" in error
    assert "does not match the report date 2026-12-01" in error
    assert not (tmp_path / "runs" / "model-selection-2026-12-01.json").exists()


def test_a_setup_value_error_exits_2_instead_of_crashing(cli, tmp_path, capsys, monkeypatch) -> None:
    trial = _trial()
    config = _write_config(tmp_path, _selection(cli, [trial]))

    def boom(*args, **kwargs):
        raise ValueError("JINA_API_KEY is not set")

    monkeypatch.setattr(cli.registry, "build", boom)
    rc = cli.main(
        ["--config", str(config), "--out-dir", str(tmp_path / "runs"), "--trial"]
    )
    assert rc == 2
    assert "bakeoff: invalid_config:" in capsys.readouterr().err
    assert not (tmp_path / "runs" / "model-selection-2026-11-01.json").exists()


def test_the_default_probe_runs_both_arms_and_builds_the_index_once(cli, monkeypatch) -> None:
    built: list[str] = []
    requests = []
    from_work_calls = 0

    class Adapter:
        def rerank(self, request):
            requests.append(request)
            return object()

    class Hit:
        text = "một điều luật"

    class Index:
        def search(self, query, k):
            return [Hit()]

    def from_work(*args, **kwargs):
        nonlocal from_work_calls
        from_work_calls += 1
        return Index()

    def build(role, config, environ, **kwargs):
        built.append(config.model)
        return Adapter()

    monkeypatch.setattr(cli.registry, "build", build)
    monkeypatch.setattr(cli.FixtureSearchIndex, "from_work", from_work)
    row = cli.run_trial(_trial())
    assert row["status"] == "complete"
    assert built == [
        "jina-reranker-v2-base-multilingual",
        "jina-reranker-v3",
    ]
    assert from_work_calls == 1
    assert {request.top_n for request in requests} == {5}
    assert row["base_p50_ms"] is not None
    assert row["candidate_p50_ms"] is not None
    assert len(row["base_rows"]) == len(row["candidate_rows"]) == 30
    assert all("latency_ms" in row_ for row_ in row["base_rows"] + row["candidate_rows"])


def _stub_probe_adapter(calls: list):
    from rag.model_ports import StructuredResponse

    class Adapter:
        def generate_stream(self, request):
            calls.append(("generate_stream", request))
            return object()

        def check_batch(self, request):
            calls.append(("check_batch", request))
            return StructuredResponse(raw='{"verdict": "ok"}')

        def embed(self, texts):
            calls.append(("embed", texts))
            return []

    return Adapter()


def test_probe_candidate_drives_the_generator_port(cli, monkeypatch) -> None:
    calls: list = []
    built: list = []
    adapter = _stub_probe_adapter(calls)

    def build(role, config, environ, **kwargs):
        built.append((role, config.model, environ))
        return adapter

    monkeypatch.setattr(cli.registry, "build", build)
    environment = {"DEEPSEEK_API_KEY": "key"}
    rows = cli.probe_candidate(
        "generator",
        {"provider": "deepseek", "model": "deepseek-flash"},
        ["câu một", "câu hai"],
        environ=environment,
    )
    assert built == [("generator", "deepseek-flash", environment)]
    assert [call[0] for call in calls] == ["generate_stream", "generate_stream"]
    first = calls[0][1]
    assert first.messages[0].content == "câu một"
    assert first.max_tokens == 64
    assert [row["query_index"] for row in rows] == [0, 1]
    assert all(isinstance(row["latency_ms"], float) for row in rows)


def test_probe_candidate_drives_the_checker_port(cli, monkeypatch) -> None:
    calls: list = []
    monkeypatch.setattr(
        cli.registry, "build", lambda *args, **kwargs: _stub_probe_adapter(calls)
    )
    rows = cli.probe_candidate(
        "checker",
        {"provider": "openai", "model": "gpt-5.4-nano"},
        ["câu hỏi kiểm tra"],
    )
    assert [call[0] for call in calls] == ["check_batch"]
    request = calls[0][1]
    assert request.schema_name == "_ProbeVerdict"
    assert '"verdict": "ok"' in request.prompt
    assert "câu hỏi kiểm tra" in request.prompt
    assert len(rows) == 1 and isinstance(rows[0]["latency_ms"], float)


def test_probe_candidate_drives_the_embedding_port(cli, monkeypatch) -> None:
    calls: list = []
    seen: dict = {}
    adapter = _stub_probe_adapter(calls)

    def build(role, config, environ, **kwargs):
        seen["role"] = role
        seen["embedding_params"] = kwargs.get("embedding_params")
        return adapter

    monkeypatch.setattr(cli.registry, "build", build)
    rows = cli.probe_candidate(
        "embedding",
        {"provider": "openai", "model": "text-embedding-3-large"},
        ["câu một", "câu hai"],
    )
    assert seen["role"] == "embedding"
    assert seen["embedding_params"].dimension == 1024
    assert [call[0] for call in calls] == ["embed", "embed"]
    assert calls[0][1] == ["câu một"]
    assert calls[1][1] == ["câu hai"]
    assert [row["query_index"] for row in rows] == [0, 1]
    assert all(isinstance(row["latency_ms"], float) for row in rows)


def test_checked_in_record_matches_the_checked_in_models_yaml(cli) -> None:
    record = json.loads(
        (ROOT / "eval" / "runs" / "model-selection-2026-11-09.json").read_text(
            encoding="utf-8"
        )
    )
    text = MODELS.read_text(encoding="utf-8")
    assert record["models_yaml"]["path"] == "api/config/models.yaml"
    assert record["models_yaml"]["content"] == text
    assert record["models_yaml"]["sha256"] == hashlib.sha256(
        text.encode("utf-8")
    ).hexdigest()
    assert cli.report_complete(record) is True
