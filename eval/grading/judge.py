"""Story 4.5: AI-judge workflow. The judge is a clean-context Claude Code subagent; no API call here.

    python eval/grading/judge.py prepare <sample_id> [--batch-size 25] [--out-dir DIR]
    python eval/grading/judge.py ingest <sample_id> --model <id> [--family F] [--in-dir DIR]

``prepare`` writes blind-only batch files (``batch-NNN.csv``, the blind columns). Each subagent gets
``rubric.md`` plus one batch and writes ``batch-NNN.out.csv`` (``claim_id,claim_label,citation_label,note``).
``ingest`` merges them into ``grades/ai_judge__<model>.csv`` after checking that the judge family differs
from the generator and checker families in ``api/config/models.yaml``.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import sys
from pathlib import Path

import yaml

_EVAL = Path(__file__).resolve().parents[1]
for _p in (_EVAL, _EVAL / "tools"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from grading.grades import CITATION_LABELS, CLAIM_LABELS, load_grades  # noqa: E402
from grading.sample import BLIND_COLUMNS, SAMPLES_DIR  # noqa: E402
from metrics.report import MODELS_YAML  # noqa: E402
from metrics.load import MetricsError  # noqa: E402

RUBRIC = Path(__file__).resolve().parent / "rubric.md"
OUT_COLUMNS = ("claim_id", "claim_label", "citation_label", "note")
GRADE_OUT = ("claim_id", "grader_id", "claim_label", "citation_label", "note", "model_id", "rubric_hash")
FAMILY_PREFIXES = {"claude": "anthropic", "deepseek": "deepseek", "gemma": "google", "gemini": "google",
                   "google/": "google", "qwen": "qwen", "gpt": "openai"}


def rubric_hash(path: Path = RUBRIC) -> str:
    """SHA-256 of the rubric with LF line endings."""
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def model_family(model: str, family: str | None = None) -> str:
    if family:
        return family
    for prefix, name in FAMILY_PREFIXES.items():
        if model.lower().startswith(prefix):
            return name
    raise MetricsError("judge_family_unknown", f"{model}: pass --family")


def check_family(model: str, family: str | None, models_yaml: Path = MODELS_YAML) -> str:
    """Raise ``judge_family_conflict`` when the judge shares a family with the generator or the checker."""
    fam = model_family(model, family)
    cfg = yaml.safe_load(Path(models_yaml).read_text(encoding="utf-8"))
    clash = [role for role in ("generator", "checker") if cfg[role]["family"] == fam]
    if clash:
        raise MetricsError("judge_family_conflict", f"{model} family {fam} equals the {'/'.join(clash)} family")
    return fam


def _read(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def prepare(sample_id: str, batch_size: int = 25, out_dir: Path | None = None,
            samples_dir: Path = SAMPLES_DIR) -> list[Path]:
    """Split ``blind.csv`` into batch files (blind columns only)."""
    rows = _read(Path(samples_dir) / sample_id / "blind.csv")
    out = Path(out_dir) if out_dir else Path(samples_dir) / sample_id / "judge"
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for start in range(0, len(rows), batch_size):
        path = out / f"batch-{start // batch_size + 1:03d}.csv"
        with path.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=BLIND_COLUMNS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows[start:start + batch_size])
        paths.append(path)
    return paths


def ingest(sample_id: str, model: str, family: str | None = None, in_dir: Path | None = None,
           samples_dir: Path = SAMPLES_DIR, models_yaml: Path = MODELS_YAML) -> Path:
    """Merge subagent outputs into ``grades/ai_judge__<model>.csv`` and validate it with ``load_grades``."""
    check_family(model, family, models_yaml)
    base = Path(samples_dir) / sample_id
    expected = [r["claim_id"] for r in _read(base / "blind.csv")]
    src = Path(in_dir) if in_dir else base / "judge"
    merged: dict[str, dict[str, str]] = {}
    for path in sorted(src.glob("batch-*.out.csv")):
        for row in _read(path):
            claim = (row.get("claim_id") or "").strip()
            if claim in merged:
                raise MetricsError("duplicate_claim_id", claim)
            if claim not in expected:
                raise MetricsError("bad_grade_file", f"claim_id={claim} is not in blind.csv ({path.name})")
            merged[claim] = {k: (row.get(k) or "").strip() for k in OUT_COLUMNS}
    missing = [c for c in expected if c not in merged]
    if missing:
        raise MetricsError("judge_output_incomplete", f"{len(missing)} missing, first claim_id={missing[0]}")
    for claim, row in merged.items():
        if row["claim_label"] not in CLAIM_LABELS or row["citation_label"] not in CITATION_LABELS:
            raise MetricsError("bad_grade_label", f"claim_id={claim}: {row['claim_label']!r}/{row['citation_label']!r}")
    grader = f"ai_judge:{model}"
    digest = rubric_hash()
    path = base / "grades" / f"ai_judge__{model.replace(':', '__').replace('/', '_')}.csv"
    path.parent.mkdir(exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=GRADE_OUT, lineterminator="\n")
        writer.writeheader()
        for claim in expected:
            row = merged[claim]
            writer.writerow({"claim_id": claim, "grader_id": grader, "claim_label": row["claim_label"],
                             "citation_label": row["citation_label"], "note": row["note"],
                             "model_id": model, "rubric_hash": digest})
    try:
        load_grades(Path(samples_dir))
    except MetricsError:
        path.unlink()
        raise
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="judge")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("sample_id")
    p.add_argument("--batch-size", type=int, default=25)
    p.add_argument("--out-dir", type=Path)
    i = sub.add_parser("ingest")
    i.add_argument("sample_id")
    i.add_argument("--model", required=True)
    i.add_argument("--family")
    i.add_argument("--in-dir", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "prepare":
            paths = prepare(args.sample_id, args.batch_size, args.out_dir)
            print(f"{len(paths)} batches in {paths[0].parent}" if paths else "no rows")
        else:
            print(ingest(args.sample_id, args.model, args.family, args.in_dir))
    except MetricsError as err:
        print(f"error: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
