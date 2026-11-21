"""Pre-registered paired comparisons between two completed runs."""

from __future__ import annotations

from typing import Any

from .answer import choice_outcome, fact_counts, fact_scope, gold_answerability
from .graded import paired_sm1
from .load import Gold, MetricsError, RunData
from .retrieval import STAGES, per_query_by_stage
from .stats import cluster_bootstrap, mcnemar, paired_bootstrap

# The registered comparison plan: (first, second); diff = second - first.
PAIRS: tuple[tuple[str, str], ...] = (
    ("V0", "V3"), ("V3", "V5a"), ("V5a", "V5b"),
    ("V0", "B0"), ("V3", "B0"), ("V5a", "B0"), ("V5b", "B0"),
    ("V5b", "B_thr"), ("V5b", "B_prompt"),
    # Sprint change 2026-11-21 (D8): V6 is the headline; V5b vs V5a above is the cost of the gate.
    ("V6", "B_prompt"), ("V6", "B_thr"), ("V6", "V5b"), ("V3", "V6"), ("V6", "B0"),
)
BASELINE_PAIRS = (
    ("V5b", "B_thr"), ("V5b", "B_prompt"),
    ("V6", "B_prompt"), ("V6", "B_thr"), ("V6", "V5b"),
)
BASELINE_METRICS = ("SM-1", "SM-2", "SM-C1", "SM-11", "SM-12")
COMPARE_KEYS = ("metric", "first", "second", "tier", "stratum", "numerator", "denominator", "value",
                "ci_low", "ci_high", "a_only", "b_only", "p_value", "n_dropped", "descriptive")

# (metric, kind, descriptive): kind decides the test.
ANSWER_METRICS = (
    ("SM-2", "binary", False), ("SM-C1", "binary", False), ("SM-11", "binary", False),
    ("SM-12", "ratio", False), ("SM-8", "binary", True), ("tf_mc_exact", "binary", True),
    ("SM-C2", "binary", True),
)


def normalize_pair(x: str, y: str) -> tuple[str, str, bool]:
    """(first, second, preregistered): arguments in either order map to the registered order."""
    if (x, y) in PAIRS:
        return x, y, True
    if (y, x) in PAIRS:
        return y, x, True
    return x, y, False


def check_paired(a: RunData, b: RunData) -> None:
    """Both runs are completed (enforced on load) and agree on everything that defines the item set."""
    for field in ("tier", "corpus_version", "question_set_sha256", "scope", "sm2_override"):
        if a.run.get(field) != b.run.get(field):
            raise MetricsError("runs_not_paired", f"{field} differs: {a.run.get(field)!r} vs {b.run.get(field)!r}")
    if {i.question_id for i in a.items} != {i.question_id for i in b.items}:
        raise MetricsError("runs_not_paired", "question ids differ")


def outcomes(data: RunData, gold: Gold) -> dict[tuple[str, str], dict[str, Any]]:
    """{(metric, stratum): {question_id: outcome}} over the items valid for that metric."""
    out: dict[tuple[str, str], dict[str, Any]] = {}

    def put(metric: str, stratum: str, qid: str, value: Any) -> None:
        out.setdefault((metric, stratum), {})[qid] = value

    valid = [(i, gold.item(i.question_id)) for i in data.items if i.answer_valid]
    for item, g in valid:
        kind, qid = gold_answerability(g), item.question_id
        if kind == "unanswerable":
            put("SM-2", "all", qid, int(item.answer_status == "refused"))
        elif kind == "answerable":
            put("SM-C1", "all", qid, int(item.answer_status == "refused"))
            put("SM-11", "all", qid, int(any(x["kind"] == "part_not_found" for x in item.record.get("gaps") or [])))
    for item, facts in fact_scope(valid):
        covered, total = fact_counts(item, facts)
        put("SM-8", "all", item.question_id, int(covered == total))
        put("SM-12", "all", item.question_id, (covered, total))
    for item in data.items:
        if item.answer_status is None:
            continue
        put("SM-C2", "all", item.question_id, int(item.answer_status == "partial"))
        outcome = choice_outcome(item, gold.item(item.question_id))
        if outcome is not None:
            put("tf_mc_exact", "all", item.question_id, int(outcome))
    stages, _ = per_query_by_stage(data, gold)
    for label, per_query in stages.items():
        for qid, scores in per_query.items():
            put("hit@5", f"all|stage={label}", qid, int(scores["hit"]))
            put("recall@5", f"all|stage={label}", qid, scores["recall"])
            put("mrr@5", f"all|stage={label}", qid, scores["mrr"])
    return out


def _row(metric: str, first: str, second: str, tier: str, stratum: str, descriptive: bool, **kw: Any) -> dict[str, Any]:
    row = dict.fromkeys(COMPARE_KEYS)
    row.update(metric=metric, first=first, second=second, tier=tier, stratum=stratum,
               descriptive=descriptive, n_dropped=0)
    row.update(kw)
    return row


def _compare_metric(metric: str, kind: str, stratum: str, mine: dict, theirs: dict, gold: Gold,
                    ctx: dict[str, Any]) -> dict[str, Any]:
    common = sorted(set(mine) & set(theirs))
    dropped = len(set(mine) | set(theirs)) - len(common)
    base = dict(ctx, metric=metric, stratum=stratum, n_dropped=dropped, denominator=len(common))
    if not common:
        return _row(**base)
    if kind == "binary":
        xs, ys = [float(mine[q]) for q in common], [float(theirs[q]) for q in common]
        test = mcnemar(xs, ys)
        if metric == "hit@5":  # retrieval: resample by Article cluster, not by item
            boot = cluster_bootstrap([y - x for x, y in zip(xs, ys)],
                                     [gold.item(q)["cluster_id"] for q in common])
            boot["diff"] = boot["mean"]
        else:
            boot = paired_bootstrap(xs, ys, 10000, 0)
        return _row(**base, numerator=test["a_only"] + test["b_only"], value=boot["diff"],
                    ci_low=boot["ci_low"], ci_high=boot["ci_high"],
                    a_only=test["a_only"], b_only=test["b_only"], p_value=test["p_value"])
    if kind == "ratio":  # facts of one item are not independent: resample items
        diffs = [theirs[q][0] - mine[q][0] for q in common]
        boot = cluster_bootstrap(diffs, common, weights=[mine[q][1] for q in common])
    else:  # per-item scores resampled by Article cluster
        diffs = [theirs[q] - mine[q] for q in common]
        boot = cluster_bootstrap(diffs, [gold.item(q)["cluster_id"] for q in common])
    return _row(**base, value=boot["mean"], ci_low=boot["ci_low"], ci_high=boot["ci_high"])


def compare_runs(a: RunData, b: RunData, gold: Gold, grades: Any = None) -> dict[str, Any]:
    """Pairing checks, pair registration, then the per-pair metric list on the item intersection."""
    check_paired(a, b)
    first, second, registered = normalize_pair(a.arm, b.arm)
    if not registered and a.tier == "test":
        raise MetricsError("pair_not_preregistered", f"({first}, {second}) on tier test")
    if (first, second) != (a.arm, b.arm):
        a, b = b, a
    tag = "" if registered else "|preregistered=false"
    ctx = {"first": first, "second": second, "tier": a.tier}
    mine, theirs = outcomes(a, gold), outcomes(b, gold)
    rows: list[dict[str, Any]] = []
    if (first, second) in BASELINE_PAIRS:
        for metric in BASELINE_METRICS:
            if metric == "SM-1":
                boot = paired_sm1(grades, a, b)
                if boot is None:  # one arm has no AI-graded Claims
                    rows.append(_row("SM-1", first, second, a.tier, "all|not_graded" + tag, False))
                else:
                    rows.append(_row("SM-1", first, second, a.tier, "all" + tag, False, denominator=boot["n"],
                                     value=boot["diff"], ci_low=boot["ci_low"], ci_high=boot["ci_high"],
                                     n_dropped=boot["n_dropped"]))
                continue
            kind = next(k for m, k, _ in ANSWER_METRICS if m == metric)
            rows.append(_compare_metric(metric, kind, "all" + tag, mine.get((metric, "all"), {}),
                                        theirs.get((metric, "all"), {}), gold,
                                        dict(ctx, descriptive=False)))
    else:
        if "B0" not in (first, second):
            for label, _ in STAGES:
                for metric, kind in (("hit@5", "binary"), ("recall@5", "cluster"), ("mrr@5", "cluster")):
                    key = (metric, f"all|stage={label}")
                    rows.append(_compare_metric(metric, kind, key[1] + tag, mine.get(key, {}),
                                                theirs.get(key, {}), gold, dict(ctx, descriptive=False)))
        for metric, kind, descriptive in ANSWER_METRICS:
            rows.append(_compare_metric(metric, kind, "all" + tag, mine.get((metric, "all"), {}),
                                        theirs.get((metric, "all"), {}), gold,
                                        dict(ctx, descriptive=descriptive)))
    return {"first": first, "second": second, "preregistered": registered, "tier": a.tier,
            "first_run_id": a.run["run_id"], "second_run_id": b.run["run_id"], "rows": rows}
