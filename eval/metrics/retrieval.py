"""Per-stage hit@5 (Wilson), Recall@5 and MRR@5 (cluster-bootstrap CI)."""

from __future__ import annotations

from typing import Any

from eval_retrieval import filter_run_stage

from .load import Gold, RunData
from .stats import cluster_bootstrap, make_row, proportion_row, retrieval_metrics

K = 5
# (report label, debug stage name). dense and sparse legs are Story 4.3.
STAGES = (("fused", "retrieve"), ("rerank", "rerank"), ("context", "context"))
ALWAYS_MISSING = ("dense", "sparse")


def _stage_rows(arm: str, tier: str, stratum: str, label: str, per_query: dict[str, dict[str, float]],
                clusters: dict[str, Any], descriptive: bool) -> list[dict[str, Any]]:
    qids = sorted(per_query)
    tag = f"{stratum}|stage={label}"
    hits = sum(int(per_query[q]["hit"]) for q in qids)
    rows = [proportion_row("hit@5", arm, tier, tag, hits, len(qids), descriptive)]
    for metric, key in (("recall@5", "recall"), ("mrr@5", "mrr")):
        values = [per_query[q][key] for q in qids]
        if not values:
            rows.append(make_row(metric, arm, tier, tag, None, 0, None, None, descriptive))
            continue
        boot = cluster_bootstrap(values, [clusters[q] for q in qids])
        rows.append(make_row(metric, arm, tier, tag, sum(values), len(values), boot["mean"],
                             (boot["ci_low"], boot["ci_high"]), descriptive))
    return rows


def per_query_by_stage(data: RunData, gold: Gold) -> tuple[dict[str, dict[str, dict[str, float]]], dict[str, Any]]:
    """{stage label: {qid: per-query metrics}} over items with gold evidence that carry the stage."""
    stage_missing: dict[str, Any] = {name: "all" for name in ALWAYS_MISSING}
    all_chunks = {
        item.question_id: item.record.get("debug_chunks") or []
        for item in data.items if item.question_id in gold.units
    }
    result: dict[str, dict[str, dict[str, float]]] = {}
    for label, stage in STAGES:
        carrying = sorted(q for q, chunks in all_chunks.items()
                          if any(c.get("stage") == stage for c in chunks))
        stage_missing[label] = sorted(set(all_chunks) - set(carrying))
        result[label] = {}
        if carrying:
            filtered = filter_run_stage({q: all_chunks[q] for q in carrying}, stage)
            ranked = {q: sorted(chunks, key=lambda c: c["rank"]) for q, chunks in filtered.items()}
            result[label] = retrieval_metrics(ranked, {q: gold.units[q] for q in carrying}, K)
    return result, stage_missing


def retrieval_rows(data: RunData, gold: Gold) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Rows per stage (all items, then per ``question_type`` as descriptive) plus ``stage_missing``."""
    rows: list[dict[str, Any]] = []
    stages, stage_missing = per_query_by_stage(data, gold)
    for label, _ in STAGES:
        per_query = stages[label]
        clusters = {q: gold.item(q)["cluster_id"] for q in per_query}
        rows += _stage_rows(data.arm, data.tier, "all", label, per_query, clusters, False)
        by_type: dict[str, dict[str, dict[str, float]]] = {}
        for qid, metrics in per_query.items():
            by_type.setdefault(gold.item(qid)["question_type"], {})[qid] = metrics
        for qtype in sorted(by_type):
            rows += _stage_rows(data.arm, data.tier, f"type={qtype}", label, by_type[qtype], clusters, True)
    for name in ALWAYS_MISSING:
        for metric in ("hit@5", "recall@5", "mrr@5"):
            rows.append(make_row(metric, data.arm, data.tier, f"all|stage={name}|stage_missing",
                                 None, None, None, None, True))
    return rows, {"stage_missing": stage_missing}
