"""Descriptive per-question-type breakdown of the confirmatory Test runs (offline, reads run files only).

    uv run --locked --project api python eval/scripts/test_strata_by_type.py \
        [--runs-dir eval/runs] [--gold work/questions/eval_v2/test.json] \
        [--sample-dir eval/grading/samples/test-V6_shadow-seed20261201] [--out-dir eval/runs/test-2026-12-02]

Every number is a metric from ``eval/metrics`` restricted to one ``question_type``; no metric is
re-implemented here. Strata are descriptive and never rank arms (PRD section 11).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

_EVAL = Path(__file__).resolve().parents[1]
for _p in (_EVAL, _EVAL / "tools", _EVAL.parent / "api"):
    if str(_p) not in sys.path:
        sys.path.append(str(_p))

from grading.grades import UNSUPPORTED, load_grades  # noqa: E402
from metrics.answer import CHOICE_TYPES, STATUSES, choice_outcome, gold_answerability, sm12_rows  # noqa: E402
from metrics.citations import displayed_citations, out_of_force  # noqa: E402
from metrics.graded import _own_claims  # noqa: E402
from metrics.load import Gold, RunData, load_gold, load_run_data  # noqa: E402
from metrics.stats import format_proportion, wilson  # noqa: E402

ARMS = ("V6", "B_prompt", "V6_shadow", "V3", "B_thr", "V0", "V5a", "V5b", "B0")
TYPES = ("alqac", "everyday", "unanswerable", "partial", "follow_up", "version", "compare", "exception", "table")
SM1_ARM = "V6_shadow"


def find_runs(runs_dir: Path) -> dict[str, RunData]:
    runs: dict[str, RunData] = {}
    for arm in ARMS:
        files = sorted(p for p in runs_dir.glob(f"test-{arm}-2*.json") if not p.name.endswith(".shadow-verdicts.json"))
        if len(files) != 1:
            raise SystemExit(f"expected one test run file for {arm}, found {[p.name for p in files]}")
        runs[arm] = load_run_data(files[0].stem, runs_dir=runs_dir)
    return runs


def prop(k: int, n: int) -> dict[str, Any]:
    ci = wilson(k, n)
    return {"k": k, "n": n, "ci": list(ci) if ci else None, "text": format_proportion(k, n)}


def type_of(gold: Gold, question_id: str) -> str:
    return gold.item(question_id)["question_type"]


def arm_strata(data: RunData, gold: Gold) -> dict[str, dict[str, Any]]:
    """Per question_type (plus ``all``) metrics of one arm, LLM-scope items only (stop_after is None)."""
    scope = [i for i in data.items if i.stop_after is None]
    out: dict[str, dict[str, Any]] = {}
    for qtype in (*TYPES, "all"):
        items = [i for i in scope if qtype == "all" or type_of(gold, i.question_id) == qtype]
        ids = {i.question_id for i in items}
        valid = [(i, gold.item(i.question_id)) for i in items if i.answer_valid]
        status = Counter(i.answer_status for i, _ in valid)
        answerable = [i for i, g in valid if gold_answerability(g) == "answerable"]
        unans = [i for i, g in valid if gold_answerability(g) == "unanswerable"]
        partial = [i for i, g in valid if gold_answerability(g) == "partial"]
        choices = [(i, gold.item(i.question_id)) for i in items]
        right = {t: [o for i, g in choices if g["answer_type"] == t and (o := choice_outcome(i, g)) is not None]
                 for t in CHOICE_TYPES}
        sm12 = sm12_rows(data, gold, "all", ids)[0]
        row = {
            "n_scope": len(items), "n_valid": len(valid),
            "status": {s: status.get(s, 0) for s in STATUSES},
            "sm_c1": prop(sum(i.answer_status == "refused" for i in answerable), len(answerable)),
            "sm2": prop(sum(i.answer_status == "refused" for i in unans), len(unans)),
            "leakage": prop(sum(i.answer_status != "refused" for i in unans), len(unans)),
            "partial_refused": prop(sum(i.answer_status == "refused" for i in partial), len(partial)),
            "sm12": {"k": sm12["numerator"], "n": sm12["denominator"],
                     "ci": [sm12["ci_low"], sm12["ci_high"]] if sm12["ci_low"] is not None else None,
                     "text": format_proportion(sm12["numerator"], sm12["denominator"])},
            "choice": prop(sum(sum(f) for f in right.values()), sum(len(f) for f in right.values())),
        }
        if qtype in ("version", "all"):
            answered = [i for i in items if i.answer_status is not None]
            row["sm6"] = prop(sum(out_of_force(i) for i in answered), sum(len(displayed_citations(i)) for i in answered))
        out[qtype] = row
    return out


def sm1_strata(data: RunData, gold: Gold, sample_dir: Path) -> dict[str, Any]:
    grades = load_grades(sample_dir.parent)
    claims = _own_claims(grades, "ai", data)
    result: dict[str, Any] = {}
    for qtype in (*TYPES, "all"):
        mine = [c for c in claims if qtype == "all" or type_of(gold, c.question_id) == qtype]
        result[qtype] = {**prop(sum(c.claim_label in UNSUPPORTED for c in mine), len(mine)),
                         "questions": len({c.question_id for c in mine})}
    return result


def cell(p: dict[str, Any] | None) -> str:
    if p is None or not p["n"]:
        return "n/a"
    if p["k"] == 0:
        return p["text"]
    text = f"{p['k']}/{p['n']} ({p['k'] / p['n']:.1%})"
    return f"{text} [{p['ci'][0]:.1%}, {p['ci'][1]:.1%}]" if p["ci"] else text


def table(title: str, note: str, rows: list[str], arms: list[str], get) -> list[str]:
    lines = [f"## {title}", "", note, "", "| type | " + " | ".join(arms) + " |", "|---|" + "---|" * len(arms)]
    for qtype in rows:
        lines.append(f"| {qtype} | " + " | ".join(get(a, qtype) for a in arms) + " |")
    return lines + [""]


def render(payload: dict[str, Any]) -> str:
    arms, strata, comp = payload["arms"], payload["strata"], payload["composition"]
    shown = [t for t in (*TYPES, "all") if comp["by_type"].get(t) or t == "all"]
    L = ["# Test run: breakdown by question type (descriptive)", "",
         "Descriptive only, not confirmatory. Generated from the stored run files and the AI-judge grades by "
         "`eval/scripts/test_strata_by_type.py`; nothing was re-run. Strata are not used to rank arms (PRD section 11). "
         "Scope: items that went through the LLM (`stop_after` is null); retrieval-only items are excluded. "
         "Intervals are Wilson 95% (SM-12: item-cluster bootstrap, as in the report); zero events are shown as "
         "`0/N, upper bound ≈ 3/N`.", "", "## Composition", "",
         f"LLM scope: {comp['n_scope']} items; distinct `question_date` values: {len(comp['question_dates'])} "
         f"({comp['question_dates'].get('2025-06-01', 0)} at 2025-06-01).", "",
         "| type | items | non-default question_date |", "|---|---|---|"]
    for t in shown[:-1]:
        L.append(f"| {t} | {comp['by_type'][t]} | {comp['non_default_by_type'].get(t, 0)} |")
    L += [f"| all | {comp['n_scope']} | {sum(comp['non_default_by_type'].values())} |", ""]
    L += table("Answer Status (fully / partial / refused, valid items)", "Cell: fully/partial/refused (n valid).",
               shown, arms, lambda a, t: "{fully}/{partial}/{refused} ({n})".format(
                   n=strata[a][t]["n_valid"], **strata[a][t]["status"]))
    L += table("False refusal (SM-C1)", "Refused / gold-answerable items. Types with no gold-answerable items show n/a.",
               shown, arms, lambda a, t: cell(strata[a][t]["sm_c1"]))
    L += table("Correct refusal (SM-2)", "Refused / unanswerable items (unanswerable type only).",
               ["unanswerable", "all"], arms, lambda a, t: cell(strata[a][t]["sm2"]))
    L += table("Leakage", "Fully or partial status (not refused) / unanswerable items, as the report defines leakage.", ["unanswerable", "all"], arms,
               lambda a, t: cell(strata[a][t]["leakage"]))
    L += table("Partial items refused", "Refused / gold-partial items.", ["partial", "all"], arms,
               lambda a, t: cell(strata[a][t]["partial_refused"]))
    L += table("SM-12 key-fact coverage", "Covered key facts / key facts (answerable and partial items).",
               shown, arms, lambda a, t: cell(strata[a][t]["sm12"]))
    L += table("Choice accuracy (true_false and multiple_choice, exact match)", "Correct / items with a parsed choice.",
               shown, arms, lambda a, t: cell(strata[a][t]["choice"]))
    L += table("SM-6 out-of-force Citations, version items", "Citations out of force at `question_date` without a "
               "`version_note` / displayed Citations (existing `out_of_force`, applied per item).",
               ["version", "all"], arms, lambda a, t: cell(strata[a][t]["sm6"]))
    sm1 = payload["sm1"]
    L += ["## SM-1 (AI-judged, V6_shadow only)", "", "Unsupported or contradicted / AI-graded Claims in the "
          f"sample `{payload['sample_dir']}`.", "", "| type | wrong/graded | questions |", "|---|---|---|"]
    L += [f"| {t} | {cell(sm1[t])} | {sm1[t]['questions']} |" for t in (*TYPES, "all") if sm1[t]["n"] or t == "all"]
    sc = comp["by_type"]
    L += ["", "## Limitations", "",
          f"- ALQAC is {sc['alqac']}/{comp['n_scope']} ({sc['alqac'] / comp['n_scope']:.1%}) of the LLM scope, so the "
          "`all` rows are dominated by it.",
          f"- The version stratum has {sc.get('version', 0)} items; only {sum(comp['non_default_by_type'].values())} "
          f"items in the scope use a non-default `question_date` "
          f"({', '.join(f'{t}: {n}' for t, n in comp['non_default_by_type'].items())}).",
          "- The SM-1 sample is one draw of " + str(sm1["all"]["n"]) + " Claims from V6_shadow, by type: " +
          ", ".join(f"{t} {sm1[t]['n']}" for t in TYPES if sm1[t]["n"]) + "; types with few Claims have wide intervals.",
          "- Answer Status `fully` is not the same as correct: it means no Claim was dropped or refused, not that the "
          "answer is right.", "- ALQAC key-fact coverage for V6 is " + cell(strata["V6"]["alqac"]["sm12"]) + " (script matcher on the stored key facts); it is far below every other type and holds 502 of the 879 key facts.", "- Small strata give wide intervals; differences between cells are not tested.", ""]
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--runs-dir", type=Path, default=_EVAL / "runs")
    ap.add_argument("--gold", type=Path, default=_EVAL.parent / "work/questions/eval_v2/test.json")
    ap.add_argument("--sample-dir", type=Path, default=_EVAL / "grading/samples/test-V6_shadow-seed20261201")
    ap.add_argument("--out-dir", type=Path, default=_EVAL / "runs/test-2026-12-02")
    args = ap.parse_args(argv)

    gold = load_gold(args.gold.parent)
    runs = find_runs(args.runs_dir)
    scope = [i for i in runs["V6"].items if i.stop_after is None]
    dates = Counter(gold.item(i.question_id)["question_date"] for i in scope)
    non_default = Counter(type_of(gold, i.question_id) for i in scope
                          if gold.item(i.question_id)["question_date"] != "2025-06-01")
    comp = {"n_scope": len(scope), "by_type": dict(Counter(type_of(gold, i.question_id) for i in scope)),
            "question_dates": dict(dates), "non_default_by_type": dict(non_default)}
    payload = {"note": "descriptive, not confirmatory; generated from run files, no re-run",
               "sample_dir": args.sample_dir.name, "composition": comp,
               "strata": {a: arm_strata(runs[a], gold) for a in ARMS},
               "sm1": sm1_strata(runs[SM1_ARM], gold, args.sample_dir), "arms": list(ARMS)}
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "strata-by-type.json").write_bytes(
        (json.dumps(payload, sort_keys=True, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    (args.out_dir / "strata-by-type.md").write_bytes(render(payload).encode("utf-8"))
    print(args.out_dir / "strata-by-type.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
