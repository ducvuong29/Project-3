"""Story 4.5: judge workflow (prepare batches, ingest, family guard)."""

from __future__ import annotations

import csv
import hashlib
from pathlib import Path

import pytest
from grading import judge
from grading.grades import load_grades
from grading.sample import BLIND_COLUMNS, KEY_COLUMNS
from metrics.load import MetricsError

SAMPLE = "V6_shadow-seed1"
N = 7
MODELS = """generator: {family: deepseek}
checker: {family: google}
"""


def write(path: Path, header, rows) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


@pytest.fixture
def env(tmp_path):
    root = tmp_path / "samples"
    ids = [f"q{n}:c1" for n in range(N)]
    base = root / SAMPLE
    write(base / "blind.csv", BLIND_COLUMNS,
          [(f"S{n:04d}", c, c.split(":")[0], "p1", "text", "ch", "article", "", "", "", "") for n, c in enumerate(ids, 1)])
    write(base / "key.csv", KEY_COLUMNS, [(SAMPLE, c, c.split(":")[0], "V6_shadow", "grounded", "run", "c1", "fully") for c in ids])
    yaml_path = tmp_path / "models.yaml"
    yaml_path.write_text(MODELS, encoding="utf-8")
    return root, ids, yaml_path, tmp_path / "out"


def outputs(out: Path, ids, size=3, label="supported", skip=()):
    out.mkdir(exist_ok=True)
    rows = [(c, label, "correct", "") for c in ids if c not in skip]
    for k in range(0, len(rows), size):
        write(out / f"batch-{k // size + 1:03d}.out.csv", judge.OUT_COLUMNS, rows[k:k + size])


def test_prepare_writes_blind_only_batches(env):
    root, ids, _, out = env
    paths = judge.prepare(SAMPLE, 3, out, root)
    assert [p.name for p in paths] == ["batch-001.csv", "batch-002.csv", "batch-003.csv"]
    rows = [r for p in paths for r in csv.DictReader(p.open(encoding="utf-8-sig"))]
    assert [r["claim_id"] for r in rows] == ids
    for path in paths:
        raw = path.read_bytes()
        assert next(csv.reader(path.open(encoding="utf-8-sig"))) == list(BLIND_COLUMNS)
        assert b"V6_shadow" not in raw and b"runtime_verdict" not in raw and b"fully" not in raw


def test_ingest_writes_one_grade_file_with_model_and_rubric_hash(env):
    root, ids, yaml_path, out = env
    outputs(out, ids)
    path = judge.ingest(SAMPLE, "claude-opus-5-5", in_dir=out, samples_dir=root, models_yaml=yaml_path)
    assert path.name == "ai_judge__claude-opus-5-5.csv"
    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    assert [r["claim_id"] for r in rows] == ids
    assert {r["grader_id"] for r in rows} == {"ai_judge:claude-opus-5-5"} and {r["model_id"] for r in rows} == {"claude-opus-5-5"}
    assert {r["rubric_hash"] for r in rows} == {hashlib.sha256(judge.RUBRIC.read_bytes().replace(b"\r\n", b"\n")).hexdigest()}
    assert len(load_grades(root).claims("ai")) == N


@pytest.mark.parametrize("model", ["deepseek-flash", "google/gemma-4-31B-it-turbo"])
def test_a_judge_from_the_generator_or_checker_family_exits_1(env, model):
    root, ids, yaml_path, out = env
    outputs(out, ids)
    with pytest.raises(MetricsError) as err:
        judge.ingest(SAMPLE, model, in_dir=out, samples_dir=root, models_yaml=yaml_path)
    assert err.value.code == "judge_family_conflict"
    assert not list((root / SAMPLE / "grades").glob("*.csv")) if (root / SAMPLE / "grades").exists() else True


def test_the_real_models_yaml_accepts_claude_and_refuses_the_pinned_generator():
    assert judge.check_family("claude-opus-5-5", None) == "anthropic"
    with pytest.raises(MetricsError):
        judge.check_family("deepseek-flash", None)


def test_missing_and_bad_outputs_exit_1_and_write_nothing(env):
    root, ids, yaml_path, out = env
    outputs(out, ids, skip=(ids[3],))
    with pytest.raises(MetricsError) as err:
        judge.ingest(SAMPLE, "m-x", "anthropic", out, root, yaml_path)
    assert err.value.code == "judge_output_incomplete" and ids[3] in str(err.value)
    outputs(out, ids, label="maybe")
    with pytest.raises(MetricsError) as err:
        judge.ingest(SAMPLE, "m-x", "anthropic", out, root, yaml_path)
    assert err.value.code == "bad_grade_label" and "claim_id=" in str(err.value)
    assert not (root / SAMPLE / "grades").exists()


def test_a_claim_judged_twice_or_not_in_the_sample_exits_1(env):
    root, ids, yaml_path, out = env
    outputs(out, ids)
    write(out / "batch-009.out.csv", judge.OUT_COLUMNS, [(ids[0], "supported", "correct", "")])
    with pytest.raises(MetricsError) as err:
        judge.ingest(SAMPLE, "m-x", "anthropic", out, root, yaml_path)
    assert err.value.code == "duplicate_claim_id"
    (out / "batch-009.out.csv").unlink()
    write(out / "batch-009.out.csv", judge.OUT_COLUMNS, [("zz:c9", "supported", "correct", "")])
    with pytest.raises(MetricsError) as err:
        judge.ingest(SAMPLE, "m-x", "anthropic", out, root, yaml_path)
    assert err.value.code == "bad_grade_file"


def test_the_cli_reports_the_family_conflict(env, capsys):
    assert judge.main(["ingest", SAMPLE, "--model", "deepseek-flash"]) == 1
    assert "judge_family_conflict" in capsys.readouterr().err
