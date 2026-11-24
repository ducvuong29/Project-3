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
TEST_PROVENANCE = (*PROVENANCE, "freeze_tag", "run_date", "price_tier")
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


# --- Test report (Story 4.6b) -----------------------------------------------------------------

LABEL_CORPUS = "corpus v1"
LABEL_EXPERIMENT = "project3-confirmatory"
V2_SENTENCE = ("The corpus v2 experiment is a separate thesis-phase experiment, not a re-run of this "
               "confirmatory run.")
# Addendum section E5 rows F and BL (USD, optimized / unoptimized). Pre-V6 figures, quoted, never recomputed.
E5_ESTIMATE = {"F": (5.6, 9.7), "BL": (0.7, 1.3)}
METRIC_LABELS = {"recall@5": "SM-4 (article Recall@5)", "citation_precision": "SM-5 (citation precision)"}
STATUS_ORDER = ("answerable", "unanswerable", "partial")


def _status(row: dict[str, Any]) -> str:
    return "descriptive" if row["descriptive"] else "exploratory"


def _exploratory_table(rows: list[dict[str, Any]]) -> list[str]:
    """Per-arm metric rows: every one is exploratory (descriptive for strata); only the primary table is not."""
    body = []
    for r in rows:
        count, value = _value(r)
        body.append([METRIC_LABELS.get(r["metric"], r["metric"]), r["arm"], r["stratum"], count, value,
                     _ci(r["ci_low"], r["ci_high"], _is_count(r)), _status(r)])
    return _table(["metric", "arm", "stratum", "k/N", "value", "95% CI", "status"], body)


def _matrix_tables(arms: list[tuple[str, dict[str, Any]]]) -> list[str]:
    out: list[str] = []
    for arm, m in arms:
        cells = {r["stratum"]: r for r in m["rows"] if r["metric"] == "matrix"}
        body = []
        for gold in STATUS_ORDER:
            row = [gold]
            for status in ("fully", "partial", "refused"):
                cell = cells.get(f"gold={gold}|status={status}")
                row.append("" if cell is None else format_proportion(cell["numerator"], cell["denominator"]))
            body.append(row)
        out += [f"**{arm}** (rows: gold answerability; columns: Answer Status; descriptive)", ""]
        out += _table(["gold / status", "fully", "partial", "refused"], body)
    return out


def _pair_table(payloads: list[dict[str, Any]], primary: dict[tuple[str, str], str],
                identity: tuple[str, str]) -> list[str]:
    out: list[str] = []
    for c in payloads:
        pair = (c["first"], c["second"])
        out += [f"### {c['first']} vs {c['second']} (runs {c['first_run_id']}, {c['second_run_id']})", ""]
        body = []
        for r in c["rows"]:
            status = ("primary (Holm)" if primary.get(pair) == r["metric"]
                      else "identity check" if pair == identity else "exploratory")
            if r["stratum"].endswith("not_graded"):
                body.append([r["metric"], "not_graded", "", "", "", "", "", status])
                continue
            den = r["denominator"]
            body.append([r["metric"], "" if den is None else den,
                         "" if r["value"] is None else f"{r['value']:+.3f}",
                         _ci(r["ci_low"], r["ci_high"], False),
                         "" if r["a_only"] is None else f"{r['a_only']}/{r['b_only']}",
                         "" if r["p_value"] is None else f"{r['p_value']:.4f}", r["n_dropped"], status])
        out += _table(["metric", "n", "diff (second - first)", "95% CI", "a_only/b_only", "p", "n_dropped",
                       "status"], body)
    return out


def _fmt_usd(x: Any) -> str:
    return f"{float(x):.2f}"


def _cost_section(cost: dict[str, Any], tier: str) -> list[str]:
    out = ["## Cost: estimate vs actual", ""]
    if tier != "test":
        out += ["Dev rehearsal: this section is a format check only (warm stage cache; cost is not comparable "
                "to the Test estimate).", ""]
    est = cost["estimate"]
    out += ["Estimate: addendum section E5 rows F (Test, once) and BL (B-thr, B-prompt), quoted. These are pre-V6 "
            "figures (computed for 11 LLM configurations and a per-answer checker call) and are not recomputed.", ""]
    out += _table(["item", "optimized (USD)", "unoptimized (USD)"],
                  [["E5 row F", _fmt_usd(est["F"][0]), _fmt_usd(est["F"][1])],
                   ["E5 row BL", _fmt_usd(est["BL"][0]), _fmt_usd(est["BL"][1])],
                   ["estimate (F + BL)", _fmt_usd(est["total"][0]), _fmt_usd(est["total"][1])],
                   ["actual (sum of cost_usd, 9 runs)", cost["actual_usd"], cost["actual_usd"]],
                   ["delta (actual - estimate)", f"{float(cost['delta_optimized_usd']):+.2f}",
                    f"{float(cost['delta_unoptimized_usd']):+.2f}"]])
    out += _table(["arm", "run_id", "cost_usd", "price_tier", "cache_hits"],
                  [[r["arm"], r["run_id"], r["cost_usd"], r["price_tier"], r["cache_hits"]] for r in cost["per_arm"]])
    return out


def render_test_report(payload: dict[str, Any]) -> str:
    """Markdown of the confirmatory (or Dev rehearsal) report from ``test-report``'s ``metrics.json`` payload."""
    tier = payload["tier"]
    arms = [(a, payload["arms"][a]) for a in payload["arm_order"]]
    rows = [r for _, m in arms for r in m["rows"]]
    agreement = payload["agreement"]
    title = "Confirmatory Test report" if tier == "test" else "Dev rehearsal report (format check)"
    out = [f"# {title}", "",
           f"- Labels: `{LABEL_CORPUS}`, `{LABEL_EXPERIMENT}`"
           + ("" if tier == "test" else " (Dev rehearsal: not a confirmatory result)"),
           f"- tier: {tier}", f"- {V2_SENTENCE}",
           "- Statistics: CIs are unadjusted 95%; Holm applies to the p-values of the primary table only; "
           "every other metric and comparison is exploratory and strata are descriptive.", ""]

    out += ["## Provenance", ""]
    out += _table(list(TEST_PROVENANCE), [["null" if r.get(k) is None else r[k] for k in TEST_PROVENANCE]
                                          for r in payload["provenance"]])
    peak = [r["rung"] for r in payload["provenance"] if str(r["price_tier"]).startswith("peak")]
    out += [f"Peak price tier: {', '.join(peak) if peak else 'none'}. `run_date` is the run's `started_at` (UTC).", ""]

    prim = payload["primary"]
    out += [f"## Primary metric per D8 pair (Holm, family of {prim['family']}, alpha={prim['alpha']})", ""]
    body = [[f"{r['first']} vs {r['second']}", r["metric"], r["n"],
             "" if r["value"] is None else f"{r['value']:+.3f}", _ci(r["ci_low"], r["ci_high"], False),
             "" if r["a_only"] is None else f"{r['a_only']}/{r['b_only']}",
             "" if r["p_value"] is None else f"{r['p_value']:.4f}", f"{r['holm_p']:.4f}",
             "reject" if r["reject"] else "no"] for r in prim["rows"]]
    out += _table(["pair (diff = second - first)", "primary metric", "n", "diff", "95% CI (unadjusted)",
                   "a_only/b_only", "p (raw)", "p (Holm)", "H0 at 0.05"], body)
    ident = payload["identity"]
    out += ["### Identity check (outside Holm)", "",
            f"{ident['first']} vs {ident['second']}: {ident['discordant']} discordant items of {ident['n']} "
            f"(same `config_hash` by construction; expected 0)."
            + ("" if ident["ok"] else f" WARNING: not identical: {_listed(ident['question_ids'])}"), ""]

    out += ["## D8 pairs on SM-1, SM-2, SM-C1, SM-11, SM-12", "",
            "SM-1 is `not_graded` where an arm has no AI-graded Claims.", ""]
    out += _pair_table(payload["pairs"], {(m["first"], m["second"]): m["metric"] for m in payload["primary"]["rows"]},
                       tuple(payload["identity_pair"]))

    out += ["## SM-1 (error rate of shown Claims)", "",
            "SM-1 is graded on the V6_shadow run; its records equal V6's except meta (verified on Dev in Story "
            "4.4d), so it stands for V6.", ""]
    sm1 = _pick(rows, "SM-1")
    if sm1:
        out += _exploratory_table(sm1)
        for arm, m in arms:
            info = m["lists"].get("sm1")
            if info:
                out.append(f"- {arm}: AI-judged, human-calibrated on {info['human_graded_claims']} Claims; "
                           f"n={info['ai_graded_claims']}; sm1_claimable={str(info['sm1_claimable']).lower()}; "
                           f"claimed={str(info['claimed']).lower()}"
                           + ("; human calibration pending" if not info["human_graded_claims"] else ""))
        out.append("")
    else:
        out += ["sm1: not_graded (no AI-graded Claims for any arm); sm1_claimable=false; "
                "human calibration pending.", ""]

    out += ["## SM-2 (correct refusal of unanswerable items) and leakage", ""]
    out += _exploratory_table(_pick(rows, "SM-2", "leakage"))
    out += ["## 3x3 refusal matrix", ""] + _matrix_tables(arms)
    out += ["## SM-C1 (false refusal of answerable items)", ""] + _exploratory_table(_pick(rows, "SM-C1"))
    out += ["## SM-4, SM-5, SM-6", ""]
    out += _exploratory_table([r for r in rows if r["metric"] == "recall@5" and r["stratum"].startswith("all|stage=")
                               and not r["stratum"].endswith("stage_missing")]
                              + _pick(rows, "citation_precision", "SM-6"))
    out += ["## SM-12 (key-fact coverage)", ""]
    out += _exploratory_table([r for r in _pick(rows, "SM-12") if r["stratum"] == "all"])

    out += ["## Parse failures", "",
            "Listed per stage and arm; these items are excluded from SM-1, SM-2 and SM-C1 (never counted as "
            "unsupported).", ""]
    for arm, m in arms:
        parse = m["lists"].get("parse_failures") or {}
        bad = {q for ids in parse.values() for q in ids}
        out.append(f"- {arm}: {len(bad)}/{m['n_items']} items with a parse failure"
                   + "".join(f"; {stage}: {_listed(ids)}" for stage, ids in sorted(parse.items())))
    out.append("")

    out += _cost_section(payload["cost"], tier)
    out += _grading_section([{"arm": a, **m} for a, m in arms], agreement)
    out += _exclusions([{"arm": a, **m} for a, m in arms])
    return "\n".join(out).rstrip("\n") + "\n"
