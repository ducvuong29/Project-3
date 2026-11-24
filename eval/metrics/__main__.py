"""CLI: ``python -m metrics run <run_id>``, ``compare <a> <b>``, ``report --metrics ... --out PATH`` and
``test-report --tier dev|test --runs <9 run ids>``.

Run from ``eval/``. Offline: reads ``<runs-dir>/<run_id>.json`` and the frozen question files,
writes ``<run_id>.metrics.json``, ``<first>__<second>.compare.json`` or a Markdown report. Exit 1 prints one stderr
line holding the error code (``run_not_completed``, ``runs_not_paired``, ``pair_not_preregistered``...).
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

from grading.grades import latest_agreement, load_agreement, load_grades
from prices import load_prices, peak_tier

from .answer import answer_rows, sm12_side_by_side
from .citations import citation_rows
from .compare import (BASELINE_METRICS, D8_TEST_PAIRS, HOLM_ALPHA, IDENTITY_PAIR, PRIMARY_METRIC,
                      check_paired, compare_runs, identity_check, primary_table)
from .graded import keyfact_rows, sm1_rows
from .load import QUESTIONS_DIR, REPO, RUNS_DIR, MetricsError, exclusion_lists, load_gold, load_run_data
from .parts import part_rows
from .report import (E5_ESTIMATE, LABEL_CORPUS, LABEL_EXPERIMENT, MODELS_YAML, V2_SENTENCE, check_ragas,
                     load_b1, load_json, render_report, render_test_report)
from .retrieval import retrieval_rows

GRADES_DIR = REPO / "eval" / "grading" / "samples"
B1_FILE = REPO / "eval" / "b1" / "case-study.csv"


def render(payload: dict[str, Any]) -> bytes:
    """Sorted keys, LF, UTF-8, trailing newline: byte-reproducible."""
    return (json.dumps(payload, sort_keys=True, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def build_metrics(data, gold, v5a=None, grades=None, agreement=None) -> dict[str, Any]:
    rows, lists = [], exclusion_lists(data.items)
    for more_rows, more_lists in (retrieval_rows(data, gold), answer_rows(data, gold), citation_rows(data, gold),
                                  part_rows(data, gold), sm1_rows(data, grades, agreement),
                                  keyfact_rows(data, gold, grades)):
        rows += more_rows
        lists.update(more_lists)
    if v5a is not None:
        if (v5a.arm, data.arm) != ("V5a", "V5b"):
            raise MetricsError("runs_not_paired", f"--v5a-run needs rungs (V5a, V5b), got ({v5a.arm}, {data.arm})")
        check_paired(data, v5a)
        rows += sm12_side_by_side(v5a, data, gold)
    return {"rows": rows, "lists": lists}


def _write(path: Path, payload: dict[str, Any]) -> None:
    path.write_bytes(render(payload))


def _grading(args: argparse.Namespace) -> tuple[Any, dict[str, Any] | None]:
    """Grade files and the newest agreement report; both are None when absent."""
    path = getattr(args, "agreement", None) or latest_agreement(args.runs_dir)
    return load_grades(args.grades_dir), load_agreement(path)


def run_command(args: argparse.Namespace) -> Path:
    data = load_run_data(args.run_id, runs_dir=args.runs_dir)
    v5a = load_run_data(args.v5a_run, runs_dir=args.runs_dir) if args.v5a_run else None
    grades, agreement = _grading(args)
    payload = build_metrics(data, load_gold(args.questions_dir), v5a, grades, agreement)
    out = args.runs_dir / f"{args.run_id}.metrics.json"
    _write(out, payload)
    return out


def compare_command(args: argparse.Namespace) -> Path:
    a = load_run_data(args.run_a, runs_dir=args.runs_dir)
    b = load_run_data(args.run_b, runs_dir=args.runs_dir)
    payload = compare_runs(a, b, load_gold(args.questions_dir), load_grades(args.grades_dir))
    out = args.runs_dir / f"{payload['first_run_id']}__{payload['second_run_id']}.compare.json"
    _write(out, payload)
    return out


def baselines_payload(v5b, others: dict[str, Any], gold, grades, today: str) -> dict[str, Any]:
    """Reference arm (V5b: Story 4.4b; V6: Story 4.4d) against the other arms on SM-1/SM-2/SM-C1/SM-11/SM-12.

    ``None`` arm = not run. The first argument is the reference run, whatever its arm.
    """
    if all(run is None for run in others.values()):
        return {"cheap_refusal_baselines": "not_run", "date": today, "tier": v5b.tier}
    pairs: dict[str, Any] = {}
    for arm, run in others.items():
        if run is None:
            pairs[arm] = "not_run"
            continue
        if run.arm != arm:
            raise MetricsError("runs_not_paired", f"expected a {arm} run, got {run.arm}")
        payload = compare_runs(v5b, run, gold, grades)
        pairs[arm] = {**payload, "rows": [r for r in payload["rows"] if r["metric"] in BASELINE_METRICS]}
    key = "v5b_run_id" if v5b.arm == "V5b" else "v6_run_id"
    return {"cheap_refusal_baselines": "ran", "date": today, "tier": v5b.tier,
            key: v5b.run["run_id"], "pairs": pairs}


def baselines_command(args: argparse.Namespace) -> Path:
    if args.v5b_run and not args.v6:
        raise MetricsError("runs_not_paired", "--v5b-run needs --v6")
    if bool(args.v5b) == bool(args.v6):
        raise MetricsError("runs_not_paired", "give exactly one of --v5b or --v6")
    flag, wanted = ("--v6", "V6") if args.v6 else ("--v5b", "V5b")
    v5b = load_run_data(args.v6 or args.v5b, runs_dir=args.runs_dir)
    if v5b.arm != wanted:
        raise MetricsError("runs_not_paired", f"{flag} needs a {wanted} run, got {v5b.arm}")
    others = {"B_thr": load_run_data(args.b_thr, runs_dir=args.runs_dir) if args.b_thr else None,
              "B_prompt": load_run_data(args.b_prompt, runs_dir=args.runs_dir) if args.b_prompt else None}
    if args.v6:
        others["V5b"] = load_run_data(args.v5b_run, runs_dir=args.runs_dir) if args.v5b_run else None
    today = args.date or date.today().isoformat()
    payload = baselines_payload(v5b, others, load_gold(args.questions_dir), load_grades(args.grades_dir), today)
    suffix = f"-{args.suffix}" if args.suffix else ""
    out = args.runs_dir / f"baselines-{v5b.tier}-{today}{suffix}.json"
    _write(out, payload)
    return out


def report_command(args: argparse.Namespace) -> Path:
    check_ragas(args.milestone, args.ragas_model, args.models_yaml)
    b1 = load_b1(args.b1)
    metrics, runs = [], []
    for path in args.metrics:
        payload = load_json(path)
        run_id = Path(path).name.removesuffix(".metrics.json")
        artifact = Path(args.runs_dir) / f"{run_id}.json"
        if not artifact.exists():
            raise MetricsError("run_not_found", run_id)
        run = load_json(artifact)["run"]
        runs.append(run)
        metrics.append({"arm": str(run["rung"]), **payload})
    agreement = load_agreement(args.agreement or latest_agreement(args.runs_dir))
    text = render_report(metrics, [load_json(p) for p in args.compare], runs, agreement, b1,
                         args.milestone, args.ragas_model)
    out = args.out or Path(args.runs_dir) / f"report-{date.today().isoformat()}.md"
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_bytes(text.encode("utf-8"))
    return Path(out)


D8_ARMS = ("B_prompt", "V6", "V6_shadow", "V3", "B_thr", "V0", "V5a", "V5b", "B0")


def load_report_runs(run_ids: list[str], tier: str, runs_dir: Path) -> dict:
    """The 9 completed runs of one tier keyed by arm; anything else is ``report_incomplete_runs``/``report_provenance_mismatch``."""
    if len(run_ids) != len(D8_ARMS):
        raise MetricsError("report_incomplete_runs", f"{len(run_ids)} runs given, need {len(D8_ARMS)}")
    arms: dict = {}
    for run_id in run_ids:
        try:
            data = load_run_data(run_id, runs_dir=runs_dir)
        except MetricsError as exc:
            if exc.code in ("run_not_found", "run_not_completed"):
                raise MetricsError("report_incomplete_runs", str(exc)) from exc
            raise
        if data.arm in arms:
            raise MetricsError("report_incomplete_runs", f"two runs of {data.arm}")
        arms[data.arm] = data
    missing = [a for a in D8_ARMS if a not in arms]
    if missing or set(arms) - set(D8_ARMS):
        raise MetricsError("report_incomplete_runs", f"missing arms {missing}, unexpected {sorted(set(arms) - set(D8_ARMS))}")
    runs = [d.run for d in arms.values()]
    for field in ("tier", "corpus_version", "question_set_sha256"):
        found = {r.get(field) for r in runs}
        if found != {tier} if field == "tier" else len(found) != 1:
            raise MetricsError("report_provenance_mismatch", f"{field}: {sorted(map(str, found))}")
    if tier == "test":
        for field in ("git_commit", "freeze_tag"):
            found = {r.get(field) for r in runs}
            if len(found) != 1 or None in found:
                raise MetricsError("report_provenance_mismatch", f"{field}: {sorted(map(str, found))}")
    return arms


def _price_tier(run: dict) -> str:
    if run.get("price_tier"):
        return str(run["price_tier"])
    if not run.get("run_date"):
        return "unknown"
    when = datetime.fromisoformat(str(run["run_date"]).replace("Z", "+00:00"))
    when = when.replace(tzinfo=timezone.utc) if when.tzinfo is None else when.astimezone(timezone.utc)
    return f"{peak_tier(when, load_prices())} (derived from run_date; no stored price_tier)"


def _cost_payload(arms: dict) -> dict:
    actual = sum((Decimal(str(arms[a].run.get("cost_usd") or 0)) for a in D8_ARMS), Decimal(0))
    est = {k: list(v) for k, v in E5_ESTIMATE.items()}
    est["total"] = [sum(v[0] for v in E5_ESTIMATE.values()), sum(v[1] for v in E5_ESTIMATE.values())]
    return {"estimate": est, "actual_usd": f"{actual:.6f}",
            "delta_optimized_usd": f"{actual - Decimal(str(est['total'][0])):.6f}",
            "delta_unoptimized_usd": f"{actual - Decimal(str(est['total'][1])):.6f}",
            "per_arm": [{"arm": a, "run_id": arms[a].run["run_id"], "cost_usd": f"{Decimal(str(arms[a].run.get('cost_usd') or 0)):.6f}",
                         "price_tier": _price_tier(arms[a].run),
                         "cache_hits": json.dumps(arms[a].run.get("cache_hits") or {}, sort_keys=True)} for a in D8_ARMS]}


def build_test_report(arms: dict, gold, grades, agreement, tier: str) -> dict:
    """The ``metrics.json`` payload of ``test-report``: arms, the 9 D8 pairs, Holm table, identity check, cost."""
    provenance = [{**{k: arms[a].run.get(k) for k in ("run_id", "rung", "tier", "corpus_version", "config_hash",
                                                      "git_commit", "question_set_sha256", "freeze_tag", "run_date")},
                   "price_tier": _price_tier(arms[a].run)} for a in D8_ARMS]
    metrics = {a: {**build_metrics(arms[a], gold, None, grades, agreement), "n_items": len(arms[a].items)}
               for a in D8_ARMS}
    pairs = [compare_runs(arms[x], arms[y], gold, grades, d8_view=True) for x, y in D8_TEST_PAIRS]
    return {"tier": tier, "arm_order": list(D8_ARMS),
            "labels": {"corpus": LABEL_CORPUS, "experiment": LABEL_EXPERIMENT, "corpus_v2": V2_SENTENCE},
            "provenance": provenance, "arms": metrics, "pairs": pairs,
            "primary": {"family": len(PRIMARY_METRIC), "alpha": HOLM_ALPHA, "rows": primary_table(pairs)},
            "identity": identity_check(arms[IDENTITY_PAIR[0]], arms[IDENTITY_PAIR[1]]),
            "identity_pair": list(IDENTITY_PAIR), "cost": _cost_payload(arms), "agreement": agreement}


def d8_report_command(args: argparse.Namespace) -> Path:
    arms = load_report_runs(args.runs, args.tier, args.runs_dir)
    grades, agreement = load_grades(args.grades_dir), load_agreement(args.agreement)
    payload = build_test_report(arms, load_gold(args.questions_dir), grades, agreement, args.tier)
    if not payload["identity"]["ok"]:
        print(f"warning: {IDENTITY_PAIR[0]} vs {IDENTITY_PAIR[1]} are not identical: "
              f"{payload['identity']['discordant']} discordant items", file=sys.stderr)
    day = args.date or date.today().isoformat()
    out_dir = args.out_dir or args.runs_dir / (f"test-{day}" if args.tier == "test" else f"dev-report-{day}")
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "metrics.json").write_bytes(render(payload))
    (out_dir / "report.md").write_bytes(render_test_report(payload).encode("utf-8"))
    return out_dir / "report.md"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="metrics", description=__doc__)
    parser.add_argument("--runs-dir", type=Path, default=RUNS_DIR)
    parser.add_argument("--questions-dir", type=Path, default=QUESTIONS_DIR)
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="metrics for one completed run")
    run.add_argument("run_id")
    run.add_argument("--v5a-run", help="V5a run reported side by side with this V5b run (SM-12)")
    run.add_argument("--agreement", type=Path, help="agreement-<date>.json (default: newest in --runs-dir)")
    run.add_argument("--grades-dir", type=Path, default=GRADES_DIR, help="eval/grading/samples")
    cmp = sub.add_parser("compare", help="paired comparison of two completed runs")
    cmp.add_argument("run_a")
    cmp.add_argument("run_b")
    cmp.add_argument("--grades-dir", type=Path, default=GRADES_DIR, help="eval/grading/samples (paired SM-1)")
    base = sub.add_parser("baselines", help="V5b or V6 vs B_thr / B_prompt (/ V5b) evidence (baselines-<tier>-<date>.json)")
    base.add_argument("--v5b", help="completed V5b run id (reference arm)")
    base.add_argument("--v6", help="completed V6 run id (reference arm; adds the V6 vs V5b pair via --v5b-run)")
    base.add_argument("--v5b-run", help="with --v6: completed V5b run id (omit: not_run)")
    base.add_argument("--b-thr", help="completed B_thr run id (omit: not_run)")
    base.add_argument("--b-prompt", help="completed B_prompt run id (omit: not_run)")
    base.add_argument("--date", help="YYYY-MM-DD for the file name (default: today)")
    base.add_argument("--suffix", help="appended to the file name as -<suffix> (default: none)")
    base.add_argument("--grades-dir", type=Path, default=GRADES_DIR, help="eval/grading/samples (paired SM-1)")
    rep = sub.add_parser("report", help="Markdown evidence report from stored metrics and compare files")
    rep.add_argument("--metrics", type=Path, nargs="+", required=True, help="<run_id>.metrics.json files")
    rep.add_argument("--compare", type=Path, nargs="*", default=[], help="<a>__<b>.compare.json files")
    rep.add_argument("--agreement", type=Path, help="agreement-<date>.json (default: newest in --runs-dir)")
    rep.add_argument("--b1", type=Path, default=B1_FILE, help="B1 case study (absent: b1: not_available)")
    rep.add_argument("--milestone", action="store_true", help="milestone report: guard the RAGAS model")
    rep.add_argument("--ragas-model", help="RAGAS model id; refused when it is the checker model")
    rep.add_argument("--models-yaml", type=Path, default=MODELS_YAML)
    rep.add_argument("--out", type=Path, help="default: <runs-dir>/report-<YYYY-MM-DD>.md")
    tr = sub.add_parser("test-report", help="D8 report over the 9 runs of one tier (report.md + metrics.json)")
    tr.add_argument("--tier", choices=("dev", "test"), required=True)
    tr.add_argument("--runs", nargs="+", required=True, help="the 9 completed run ids, one per config")
    tr.add_argument("--agreement", type=Path, help="agreement-<date>.json (default: none; SM-1 stays unclaimed)")
    tr.add_argument("--grades-dir", type=Path, default=GRADES_DIR, help="eval/grading/samples")
    tr.add_argument("--out-dir", type=Path, help="default: <runs-dir>/test-<date> or dev-report-<date>")
    tr.add_argument("--date", help="YYYY-MM-DD for the default out dir (default: today)")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        out = {"run": run_command, "compare": compare_command, "baselines": baselines_command, "report": report_command,
               "test-report": d8_report_command}[args.command](args)
    except MetricsError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
