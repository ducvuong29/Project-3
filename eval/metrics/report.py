"""Markdown evidence report from stored ``*.metrics.json`` / ``*.compare.json`` files (offline).

Also holds the RAGAS guard and the B1 case-study loader. No RAGAS dependency and no model call: the
report always states ``ragas: moved_to_thesis_phase`` (slip #7, owner decision 2026-11-16).
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import yaml

from .load import REPO, MetricsError
from .stats import format_proportion

MODELS_YAML = REPO / "api" / "config" / "models.yaml"
B1_COLUMNS = ("question_id", "asked_on", "assistant", "answer_summary", "screenshot", "note")
B1_RANGE = (20, 30)
PROVENANCE = ("run_id", "rung", "tier", "corpus_version", "config_hash", "git_commit", "question_set_sha256")
MAX_LISTED = 20


# --- guards and optional inputs -------------------------------------------------------------

def check_ragas(milestone: bool, ragas_model: str | None, models_yaml: Path = MODELS_YAML) -> None:
    """With ``--milestone``, the RAGAS model must not be the Grounding Check (checker) model."""
    if not (milestone and ragas_model):
        return
    checker = yaml.safe_load(Path(models_yaml).read_text(encoding="utf-8"))["checker"]["model"]
    if ragas_model == checker:
        raise MetricsError("ragas_model_is_checker", ragas_model)


def load_b1(path: Path | None) -> list[dict[str, str]] | None:
    """B1 manual case study: 20-30 rows, every screenshot present under the file's folder; None if absent."""
    if path is None or not Path(path).is_file():
        return None
    base = Path(path).resolve().parent
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if tuple(reader.fieldnames or ()) != B1_COLUMNS:
            raise MetricsError("b1_bad_columns", f"expected {','.join(B1_COLUMNS)}")
        rows = [{k: (v or "").strip() for k, v in row.items()} for row in reader]
    if not B1_RANGE[0] <= len(rows) <= B1_RANGE[1]:
        raise MetricsError("b1_count_out_of_range", f"{len(rows)} rows, need {B1_RANGE[0]}-{B1_RANGE[1]}")
    for row in rows:
        shot = (base / row["screenshot"]).resolve()
        if not row["screenshot"] or not shot.is_file() or base not in shot.parents:
            raise MetricsError("b1_screenshot_missing", f"{row['question_id']}: {row['screenshot']!r}")
    return rows


# --- rendering ------------------------------------------------------------------------------

def _cell(text: Any) -> str:
    return str(text).replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def _table(header: list[str], rows: list[list[Any]]) -> list[str]:
    lines = ["| " + " | ".join(header) + " |", "|" + "|".join(["---"] * len(header)) + "|"]
    lines += ["| " + " | ".join(_cell(c) for c in row) + " |" for row in rows]
    return lines + [""]


def _pct(x: float | None) -> str:
    return "" if x is None else f"{x * 100:.1f}%"


def _is_count(row: dict[str, Any]) -> bool:
    """A proportion row (integer k over N); means, medians and ratios of scores are not."""
    num = row["numerator"]
    return isinstance(num, int) and not isinstance(num, bool) and row["denominator"] is not None \
        and not row["metric"].startswith("SM-C3")


def _value(row: dict[str, Any]) -> tuple[str, str]:
    """(count text, value text). Proportion rows print ``k/N`` via ``format_proportion``."""
    value = row["value"]
    if _is_count(row):
        return format_proportion(row["numerator"], row["denominator"]), _pct(value)
    den = row["denominator"]
    return ("" if den is None else f"n={den}"), "" if value is None else f"{value:.3f}"


def _ci(low: float | None, high: float | None, ratio: bool = True) -> str:
    if low is None or high is None:
        return ""
    return f"[{_pct(low)}, {_pct(high)}]" if ratio else f"[{low:.3f}, {high:.3f}]"


def _metric_table(rows: list[dict[str, Any]]) -> list[str]:
    body = []
    for r in rows:
        count, value = _value(r)
        body.append([r["metric"], r["arm"], r["stratum"], count, value,
                     _ci(r["ci_low"], r["ci_high"], _is_count(r)), "descriptive" if r["descriptive"] else ""])
    return _table(["metric", "arm", "stratum", "k/N", "value", "95% CI", "note"], body)


def _pick(rows: list[dict[str, Any]], *metrics: str, prefix: bool = False) -> list[dict[str, Any]]:
    return [r for r in rows if r["metric"] in metrics or (prefix and r["metric"].startswith(metrics))]


def _listed(ids: list[str]) -> str:
    shown = ", ".join(ids[:MAX_LISTED]) + (f", … (+{len(ids) - MAX_LISTED})" if len(ids) > MAX_LISTED else "")
    return f"{len(ids)}" + (f" ({shown})" if ids else "")


def _plain(value: Any) -> str:
    return str(value).lower() if isinstance(value, bool) else str(value)


def _grading_section(metrics: list[dict[str, Any]], agreement: dict[str, Any] | None) -> list[str]:
    out = ["## Grading", ""]
    if agreement is None:
        out += ["ai_judge: not_available; sm1_claimable=false (no `agreement-<date>.json`).", ""]
    else:
        out += [f"- {k}={_plain(agreement[k])}" for k in sorted(agreement)
                if not isinstance(agreement[k], (dict, list))]
        out.append("")
    graded = [(m["arm"], m["lists"]["sm1"]) for m in metrics if m["lists"].get("sm1")]
    for arm, info in graded:
        out.append(f"- {arm}: AI-judged, human-calibrated on {info['human_graded_claims']} Claims; "
                   f"ai_graded_claims={info['ai_graded_claims']}; "
                   f"human_graded_claims={info['human_graded_claims']} (counted apart, never summed); "
                   f"sm1_claimable={str(info['sm1_claimable']).lower()}; claimed={str(info['claimed']).lower()}")
    if not graded:
        out.append("No graded Claims: sm1: not_graded.")
    return out + [""]


def _compare_section(compares: list[dict[str, Any]]) -> list[str]:
    out = ["## Paired comparisons", ""]
    if not compares:
        return out + ["No `*.compare.json` supplied.", ""]
    for c in compares:
        out += [f"### {c['first']} vs {c['second']} ({c['tier']}, preregistered={str(c['preregistered']).lower()}; "
                f"runs {c['first_run_id']}, {c['second_run_id']})", ""]
        body = []
        for r in c["rows"]:
            den = r["denominator"]
            body.append([r["metric"], r["stratum"], "" if den is None else den,
                         "" if r["value"] is None else f"{r['value']:+.3f}",
                         _ci(r["ci_low"], r["ci_high"], False),
                         "" if r["a_only"] is None else f"{r['a_only']}/{r['b_only']}",
                         "" if r["p_value"] is None else f"{r['p_value']:.4f}",
                         r["n_dropped"], "descriptive" if r["descriptive"] else ""])
        out += _table(["metric", "stratum", "n", "diff (second - first)", "95% CI", "a_only/b_only",
                       "p", "n_dropped", "note"], body)
    return out


def _b1_section(b1: list[dict[str, str]] | None) -> list[str]:
    if b1 is None:
        return ["## B1 manual case study", "", "b1: not_available", ""]
    body = [[r["question_id"], r["asked_on"], r["assistant"], r["answer_summary"], r["screenshot"], r["note"]]
            for r in b1]
    return (["## B1 manual case study", "", f"Descriptive only ({len(b1)} questions); no metric and no paired row.", ""]
            + _table(["question_id", "asked_on", "assistant", "answer_summary", "screenshot", "note"], body))


def _exclusions(metrics: list[dict[str, Any]]) -> list[str]:
    out = ["## Exclusions", ""]
    for m in metrics:
        lists, arm = m["lists"], m["arm"]
        out.append(f"- {arm} retrieval_only: {_listed(lists.get('retrieval_only', []))}")
        for kind in ("parse_failures", "errors", "stage_missing"):
            value = lists.get(kind)
            if isinstance(value, dict):
                out += [f"- {arm} {kind} / {key}: {_listed(ids)}" for key, ids in sorted(value.items())
                        if isinstance(ids, list)]
        for kind in ("choice_missing", "exception_fact_unmapped", "sm11_part_unmapped"):
            if lists.get(kind):
                out.append(f"- {arm} {kind}: {_listed(lists[kind])}")
    return out


def render_report(metrics: list[dict[str, Any]], compares: list[dict[str, Any]], runs: list[dict[str, Any]],
                  agreement: dict[str, Any] | None, b1: list[dict[str, str]] | None,
                  milestone: bool = False, ragas_model: str | None = None) -> str:
    """``metrics`` items are ``{"arm", "rows", "lists"}``; the output has no clock or path in it."""
    rows = [r for m in metrics for r in m["rows"]]
    out = ["# Evidence report", "", "## Provenance", ""]
    out += _table(list(PROVENANCE), [[run.get(k, "") for k in PROVENANCE] for run in runs])

    out += ["## Retrieval per stage", ""]
    out += _metric_table(_pick(rows, "hit@5", "recall@5", "mrr@5"))

    out += ["## Answer status (3x3 matrix, refusals, TF/MC)", ""]
    out += _metric_table(_pick(rows, "matrix", "SM-2", "leakage", "SM-C1", "partial_refused", "tf_mc_exact",
                               "SM-C2", "SM-C3", prefix=True))

    out += ["## SM-1 (unsupported Claim rate)", ""]
    sm1 = _pick(rows, "SM-1")
    if sm1:
        out += _metric_table(sm1)
        for m in metrics:
            info = m["lists"].get("sm1")
            if info:
                out.append(f"- {m['arm']}: claimed={str(info['claimed']).lower()}; "
                           f"parse-failure items excluded: {_listed(info['parse_failure_items'])}")
        out.append("")
    else:
        out += ["sm1: not_graded", ""]

    out += ["## Key facts (SM-8, SM-12)", ""]
    out += _metric_table([r for r in _pick(rows, "SM-8", "SM-12", "keyfact_disagreements", "keyfact_human_resolved")
                          if not r["stratum"].endswith("intersection")])
    if not any(r["stratum"].endswith("|judge") for r in rows):
        out += ["keyfact_judge: not_available (script rows only)", ""]

    out += ["## Citations, SM-6, SM-7", ""]
    out += _metric_table(_pick(rows, "citation_precision", "citation_recall", "SM-6",
                               "citations_hitting_distractor", "SM-7"))

    out += ["## Parts (SM-10, SM-11, SM-12)", ""]
    out += _metric_table([r for r in rows if r["metric"].startswith(("SM-10", "SM-11"))
                          or (r["metric"] == "SM-12" and r["stratum"].endswith("intersection"))])
    align = [(m["arm"], a) for m in metrics for a in m["lists"].get("sm10_alignment") or []]
    if align:
        out += ["SM-10 alignment (descriptive; for the human check):", ""]
        out += _table(["arm", "question_id", "gold_part_id", "system_part_id", "overlap", "candidates"],
                      [[arm, a["question_id"], a["gold_part_id"], a["system_part_id"] or "unmapped",
                        f"{a['overlap']:.2f}", a["candidates"]] for arm, a in align])

    out += _compare_section(compares)
    out += _grading_section(metrics, agreement)

    out += ["## RAGAS", "", "ragas: moved_to_thesis_phase", ""]
    if milestone and ragas_model:
        out += [f"Milestone guard checked model `{ragas_model}`: it is not the Grounding Check model.", ""]

    out += _b1_section(b1)
    out += _exclusions(metrics)
    return "\n".join(out).rstrip("\n") + "\n"


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))
