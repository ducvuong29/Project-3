"""Story 4.5: human-AI and human-checker agreement, and the ``sm1_claimable`` decision.

    python eval/grading/agreement.py run <sample_id> [--checker-human-file F]

Writes ``eval/runs/agreement-<date>.json`` first, then ``<sample>/disagreements.csv``. AI labels are the
only SM-1 labels: human labels are used here for calibration only and are never merged into them.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

_EVAL = Path(__file__).resolve().parents[1]
for _p in (_EVAL, _EVAL / "tools"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from grading.grades import UNSUPPORTED, load_grades  # noqa: E402
from grading.sample import SAMPLES_DIR  # noqa: E402
from metrics.load import RUNS_DIR, MetricsError  # noqa: E402
from metrics.stats import percentile_ci  # noqa: E402

KAPPA_THRESHOLD = 0.6
MIN_AI_CLAIMS = 400
MIN_CALIBRATION = 100
RESAMPLES = 5000
CHECKER_FLAGS = ("unsupported", "contradicted")


def _kappa(counts: Counter) -> float | None:
    """Cohen's kappa of a Counter of (label_a, label_b); None when chance agreement is 1."""
    n = sum(counts.values())
    if not n:
        return None
    a, b = Counter(), Counter()
    for (x, y), c in counts.items():
        a[x] += c
        b[y] += c
    po = sum(c for (x, y), c in counts.items() if x == y) / n
    pe = sum(a[k] * b[k] for k in a) / (n * n)
    return None if pe == 1 else (po - pe) / (1 - pe)


def kappa_ci(pairs: list[tuple[str, str, str]], seed: int = 0) -> dict[str, Any]:
    """Kappa of ``(label_a, label_b, cluster)`` triples with a seeded percentile bootstrap by cluster."""
    total = Counter((a, b) for a, b, _ in pairs)
    out: dict[str, Any] = {"value": _kappa(total), "n": len(pairs), "ci_low": None, "ci_high": None}
    clusters: dict[str, Counter] = {}
    for a, b, q in pairs:
        clusters.setdefault(q, Counter())[(a, b)] += 1
    if len(clusters) < 2:
        return out
    cells = [clusters[q] for q in sorted(clusters)]
    rng, draws = random.Random(seed), []
    for _ in range(RESAMPLES):
        agg: Counter = Counter()
        for k in rng.choices(range(len(cells)), k=len(cells)):
            agg.update(cells[k])
        value = _kappa(agg)
        if value is not None:
            draws.append(value)
    if draws:
        out["ci_low"], out["ci_high"] = percentile_ci(draws)
    return out


def _wrong(label: str) -> bool:
    return label in UNSUPPORTED


def _rate(k: int, n: int) -> float | None:
    return k / n if n else None


def _flat(prefix: str, ci: dict[str, Any]) -> dict[str, Any]:
    return {prefix: ci["value"], f"{prefix}_ci_low": ci["ci_low"], f"{prefix}_ci_high": ci["ci_high"],
            f"{prefix}_n": ci["n"]}


def compute(sample_id: str, samples_dir: Path = SAMPLES_DIR, checker_human_file: Path | None = None,
            today: str | None = None) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """The agreement report and the disagreement rows (no file is written)."""
    if checker_human_file is not None and Path(checker_human_file).is_file():
        raise MetricsError("checker_human_file_unsupported",
                           "the week-2 150-Claim file format is not specified; omit --checker-human-file")
    grades = load_grades(Path(samples_dir))
    if grades is None:
        raise MetricsError("bad_grade_file", f"no samples under {samples_dir}")
    key = {c: row for (s, c), row in grades.key.items() if s == sample_id}
    if not key:
        raise MetricsError("bad_grade_file", f"{sample_id}: no key.csv")
    ai = {c: g for (s, c), g in grades.labels["ai"].items() if s == sample_id}
    human = {c: g for (s, c), g in grades.labels["human"].items() if s == sample_id}
    paired = sorted(set(ai) & set(human))
    ai_available = bool(ai)

    def question(claim: str) -> str:
        return key[claim]["question_id"]

    four = [(ai[c]["claim_label"], human[c]["claim_label"], question(c)) for c in paired]
    binary = [(str(_wrong(a)), str(_wrong(h)), q) for a, h, q in four]
    k_bin, k_four = kappa_ci(binary), kappa_ci(four)
    false_pass = sum(not _wrong(a) and _wrong(h) for a, h, _ in four)
    false_fail = sum(_wrong(a) and not _wrong(h) for a, h, _ in four)
    human_wrong = sum(_wrong(h) for _, h, _ in four)
    calibrated = k_bin["value"] is not None and k_bin["value"] >= KAPPA_THRESHOLD
    claimable = ai_available and len(ai) >= MIN_AI_CLAIMS and len(paired) >= MIN_CALIBRATION and calibrated

    report: dict[str, Any] = {
        "date": today or date.today().isoformat(), "sample_id": sample_id,
        "run_id": next(iter(key.values())).get("run_id", ""),
        "ai_judge": "available" if ai_available else "not_available",
        "ai_graded_claims": len(ai), "human_graded_claims": len(human), "calibration_n": len(paired),
        "kappa_threshold": KAPPA_THRESHOLD, "min_ai_claims": MIN_AI_CLAIMS, "min_calibration": MIN_CALIBRATION,
        **_flat("kappa_binary", k_bin), **_flat("kappa_4class", k_four),
        "percent_agreement_binary": _rate(sum(a == b for a, b, _ in binary), len(binary)),
        "percent_agreement_4class": _rate(sum(a == b for a, b, _ in four), len(four)),
        "false_pass": false_pass, "false_pass_denominator": human_wrong,
        "false_pass_rate": _rate(false_pass, human_wrong),
        "false_fail": false_fail, "false_fail_denominator": len(four) - human_wrong,
        "false_fail_rate": _rate(false_fail, len(four) - human_wrong),
        "judge_calibrated": calibrated, "sm1_claimable": claimable,
        "checker_human": "not_available", "checker_human_source": "calibration_sample",
    }
    report.update(_checker(key, human))

    rows = []
    for claim, (a, h, _) in zip(paired, four):
        if a != h:
            direction = ("false_pass" if not _wrong(a) and _wrong(h) else
                         "false_fail" if _wrong(a) and not _wrong(h) else "other")
            rows.append({"claim_id": claim, "question_id": question(claim),
                         "answer_status": key[claim].get("answer_status", ""), "ai_label": a, "human_label": h,
                         "direction": direction, "runtime_verdict": key[claim].get("runtime_verdict", "")})
    return report, rows


def _checker(key: dict[str, dict[str, str]], human: dict[str, dict[str, str]]) -> dict[str, Any]:
    """Human-checker agreement on the owner's calibration Claims (``runtime_verdict`` = shadow verdict)."""
    scored = [(c, h) for c, h in sorted(human.items()) if key[c].get("runtime_verdict")]
    out: dict[str, Any] = {"checker_calibration_claims": len(scored),
                           "checker_missing_verdict": len(human) - len(scored)}
    if not scored:
        return out
    pairs = [(str(key[c]["runtime_verdict"] in CHECKER_FLAGS), str(_wrong(h["claim_label"])), key[c]["question_id"])
             for c, h in scored]
    wrong = [p for p in pairs if p[1] == "True"]
    right = [p for p in pairs if p[1] == "False"]
    caught = sum(p[0] == "True" for p in wrong)
    flagged = sum(p[0] == "True" for p in right)
    out.update({"checker_catch_rate": _rate(caught, len(wrong)), "checker_catch_caught": caught,
                "checker_catch_denominator": len(wrong),
                "checker_false_flag_rate": _rate(flagged, len(right)), "checker_false_flag_count": flagged,
                "checker_false_flag_denominator": len(right), **_flat("checker_kappa", kappa_ci(pairs))})
    return out


def run(sample_id: str, samples_dir: Path = SAMPLES_DIR, runs_dir: Path = RUNS_DIR,
        checker_human_file: Path | None = None, today: str | None = None) -> tuple[Path, dict[str, Any]]:
    report, rows = compute(sample_id, samples_dir, checker_human_file, today)
    path = Path(runs_dir) / f"agreement-{report['date']}.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (Path(samples_dir) / sample_id / "disagreements.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, lineterminator="\n", fieldnames=(
            "claim_id", "question_id", "answer_status", "ai_label", "human_label", "direction", "runtime_verdict"))
        writer.writeheader()
        writer.writerows(rows)
    return path, report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="agreement")
    sub = parser.add_subparsers(dest="command", required=True)
    r = sub.add_parser("run")
    r.add_argument("sample_id")
    r.add_argument("--checker-human-file", type=Path)
    args = parser.parse_args(argv)
    try:
        path, report = run(args.sample_id, checker_human_file=args.checker_human_file)
    except MetricsError as err:
        print(f"error: {err}", file=sys.stderr)
        return 1
    print(path)
    for k, v in report.items():
        print(f"{k}={v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
