#!/usr/bin/env python3
"""Descriptive paired V3/V0 Dev retrieval gate through POST /v1/ask.

``run`` pays for split calls; pause for the owner before each rung. ``compare``
is offline. Exit codes: 0 success, 2 precondition/input, 4 unavailable (including a
run aborted after 10 consecutive failed items).
"""
from __future__ import annotations

import os
import math
import re
import sys
from datetime import date as Date
from pathlib import Path

import psycopg

from ask_client import stream_ask
from eval_retrieval import load_qrels
import week4_checkpoint as week4

COLLECTIONS = {"V0": "live__fixed__word", "V3": "live__article_bc__word"}
BUNDLE_DISCLAIMER = (
    "V3 bundles article_bc chunking, breadcrumb, BM25 sparse leg, RRF, word segmentation "
    "and the date window; no gain is attributed to any single component. Segmentation is "
    "not isolated (V2_syl removed 2026-10-30); rerank is not measured at stop_after=retrieve. "
    "Paired deltas are descriptive only: no significance test and no SM-4 gate."
)
LATENCY_NOTE = "final.usage.timings_ms.qdrant includes the Story 3.4 collection existence check; nearest-rank ceil(p*n)."
REGISTERED_DEFAULTS = {"k1": 1.2, "b": 0.75, "rrf_k": 60}
MAX_CONSECUTIVE_FAILURES = 10
TAG_PATTERN = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
PAIRED_TOLERANCE = .01  # owner decision 2026-11-07: a delta of -0.01 or worse is a clear drop


def index_size(conn, index, collection: str) -> dict:
    layout = collection.split("__")[1]
    rows = conn.execute(
        "SELECT t.counts FROM public.chunk_terms t JOIN public.chunks c ON c.chunk_id = t.chunk_id "
        "JOIN public.documents d ON d.doc_id = c.doc_id "
        "WHERE c.layout = %s AND t.tokenizer = %s AND d.status = 'ready' AND d.deleted_at IS NULL",
        (layout, "word"),
    ).fetchall()
    return {"points": index.count(collection),
            "sparse_nonzeros": sum(sum(value > 0 for value in row[0].values()) for row in rows)}


def _merge_sitting(previous: dict, sitting: dict, items: list) -> dict:
    """Fold a resumed sitting into the existing artifact; metrics use the shared scorer's means."""
    order = {week4._item_id(item): n for n, item in enumerate(items)}
    by_id = lambda rows: sorted(rows, key=lambda row: order[row["id"]])
    rows = by_id(previous["items"] + sitting["items"])
    per_query = {qid: {**previous["per_query"], **sitting["per_query"]}[qid]
                 for qid in sorted(order, key=order.get)
                 if qid in previous["per_query"] or qid in sitting["per_query"]}
    types = {row["id"]: row["question_type"] for row in rows}
    retried = {row["id"] for row in sitting["failed"]} | set(sitting["per_query"])
    failed = [row for row in previous["failed"] if row["id"] not in retried] + sitting["failed"]
    by_type = {name: {"n": len(subset), **week4.mean_metrics(subset)} for name in sorted(set(types.values()))
               for subset in [{qid: m for qid, m in per_query.items() if types[qid] == name}]}
    merged = {**previous, "n_scored": len(per_query), "n_failed": len(failed), "failed": failed,
        "items": rows, "per_query": per_query,
        "llm_tokens_total": sum(row["llm_tokens"] for row in rows),
        "metrics": {week4.MODE_LABELS["article"]: {
            "overall": {"n": len(per_query), **week4.mean_metrics(per_query)}, "by_question_type": by_type}},
        "aborted": sitting["aborted"], "sittings": previous.get("sittings", 1) + 1}
    for key in ("git_commit", "config_hash", "corpus_as_of"):
        if merged.get(key) is None:
            merged[key] = sitting.get(key)
    return merged


def run_gate(*, rung: str, call, date: str, backend_url: str, size: dict,
             runs_dir: Path = week4.RUNS, dev_path: Path = week4.DEV_QUESTIONS,
             resume: bool = False, stop_after: str = "retrieve", limit: int | None = None,
             tag: str | None = None) -> dict:
    items = [item for item in week4._read_list(dev_path) if item.get("split") == "dev"]
    gold, _ = load_qrels(dev_path, split="dev", mode="article")
    suffix = "-rerank" if stop_after == "rerank" else ""
    if stop_after == "rerank" and rung != "V3":
        raise week4._CliError("invalid_input", "rerank gate runs require V3")
    if tag is not None:
        if not TAG_PATTERN.fullmatch(tag):
            raise week4._CliError("invalid_input", "--tag must be lowercase letters, digits and hyphens")
        suffix += f"-{tag}"
    if limit is not None:
        items = [item for item in items if week4._item_id(item) in gold][:limit]
        suffix += "-smoke"
    path = runs_dir / f"hybrid-gate-{rung.lower()}{suffix}-{date}.json"
    provenance = {}
    previous, requested = None, items
    if resume:
        previous = week4._load_artifact(path)
        for key, expected in (("rung", rung), ("date", date), ("collection", COLLECTIONS[rung]),
                              ("backend_url", backend_url), ("stop_after", stop_after), ("limit", limit)):
            if previous.get(key) != expected:
                raise week4._CliError("precondition", f"{path}: {key} differs from this resume")
        if "per_query" not in previous:
            raise week4._CliError("invalid_artifact", f"{path}: not a hybrid-gate run")
        provenance.update({key: previous[key] for key in ("git_commit", "config_hash", "corpus_as_of")
                           if previous.get(key) is not None})
        requested = [item for item in items if week4._item_id(item) not in previous["per_query"]]

    def checked_call(body):
        outcome = call(body)
        meta = week4._first_event(outcome, "meta")
        if meta is not None and week4._enum_value(meta.rung) != rung:
            raise week4._CliError("precondition", "backend returned a different rung")
        final = week4._first_event(outcome, "final")
        available = {}
        if meta is not None:
            available.update({key: getattr(meta, key) for key in
                              ("git_commit", "config_hash", "corpus_version")})
        if final is not None:
            available["corpus_as_of"] = final.corpus_as_of.isoformat()
        for key, value in available.items():
            if value is None:
                continue
            if key in provenance and provenance[key] != value:
                raise week4._CliError("precondition", f"backend {key} changed during the rung run")
            provenance[key] = value
        return outcome

    artifact = week4.run_retrieval(call=checked_call, items=requested, gold=gold,
        out_path=None if resume else path, backend_url=backend_url, collection=COLLECTIONS[rung], date=date,
        mode="article", run_name=f"hybrid-gate-{rung.lower()}{suffix}", rung=rung, include_per_query=True,
        stop_after=stop_after,
        max_consecutive_failures=MAX_CONSECUTIVE_FAILURES)
    if resume:
        artifact = _merge_sitting(previous, artifact, items)
    values = [row["qdrant_ms"] for row in artifact["items"] if row["qdrant_ms"] is not None]
    artifact.update({"scope": "all", "index_size": size,
        "query_latency": {"n": len(values), "p50_ms": week4.nearest_rank(values, .5),
                          "p95_ms": week4.nearest_rank(values, .95), "note": LATENCY_NOTE},
        "bundle_disclaimer": BUNDLE_DISCLAIMER, "registered_defaults": REGISTERED_DEFAULTS,
        "limit": limit, "tag": tag,
        "source": {"path": dev_path.relative_to(week4.REPO_ROOT).as_posix()
                   if dev_path.is_relative_to(week4.REPO_ROOT) else str(dev_path),
                   "git_blob_sha1": week4.git_blob_sha1(dev_path)}})
    if stop_after == "rerank":
        latency = [row["rerank_ms"] for row in artifact["items"] if row.get("rerank_ms") is not None]
        artifact["degraded_count"] = sum(bool(row.get("degraded")) for row in artifact["items"])
        artifact["rerank_latency"] = {
            "n": len(latency), "p50_ms": week4.nearest_rank(latency, .5),
            "p95_ms": week4.nearest_rank(latency, .95),
        }
        artifact["bundle_disclaimer"] = BUNDLE_DISCLAIMER.replace(
            "rerank is not measured at stop_after=retrieve", "rerank is measured at stop_after=rerank")
    week4._write_json(path, artifact)
    return artifact


def compare(*, date: str, runs_dir: Path = week4.RUNS) -> dict:
    runs = {}
    for rung in COLLECTIONS:
        path = runs_dir / f"hybrid-gate-{rung.lower()}-{date}.json"
        artifact = week4._load_artifact(path)
        if (artifact.get("date") != date or artifact.get("rung") != rung
            or artifact.get("collection") != COLLECTIONS[rung]
            or artifact.get("mode") != "article" or artifact.get("k") != 5
            or artifact.get("stop_after") != "retrieve" or artifact.get("stage_cache") is not False
            or artifact.get("debug") is not True or artifact.get("scope") != "all"):
            raise week4._CliError("invalid_artifact", f"{path}: incompatible retrieval run")
        if not re.fullmatch(r"[0-9a-fA-F]{40}(?:[0-9a-fA-F]{24})?", artifact.get("git_commit") or ""):
            raise week4._CliError("invalid_artifact", f"{path}: set GIT_COMMIT on the backend and re-run")
        runs[rung] = artifact
    if runs["V0"].get("source") != runs["V3"].get("source"):
        raise week4._CliError("invalid_artifact", "rungs used different Dev sources")
    for key in ("git_commit", "corpus_as_of"):
        if runs["V0"].get(key) != runs["V3"].get(key):
            raise week4._CliError("invalid_artifact", f"rungs used different {key}")
    a, b = (runs[rung]["per_query"] for rung in ("V0", "V3"))
    shared = sorted(a.keys() & b.keys())
    paired = {}
    for metric in ("recall", "mrr"):
        deltas = [b[qid][metric] - a[qid][metric] for qid in shared]
        paired[metric] = {
            "mean_delta": sum(deltas) / len(deltas) if deltas else None,
            "wins": sum(delta > 0 for delta in deltas),
            "losses": sum(delta < 0 for delta in deltas),
            "ties": sum(delta == 0 for delta in deltas),
        }
    report = {"label": "descriptive", "date": date, "k": 5, "scope": "all",
        "rungs": runs, "paired": {"n": len(shared), "ids": shared, **paired,
            "v0_only_ids": sorted(a.keys() - b.keys()), "v3_only_ids": sorted(b.keys() - a.keys())},
        "bundle_disclaimer": BUNDLE_DISCLAIMER, "latency_note": LATENCY_NOTE,
        "registered_defaults": REGISTERED_DEFAULTS}
    week4._write_json(runs_dir / f"hybrid-gate-{date}.json", report)
    lines = [f"# Hybrid gate — {date}", "", BUNDLE_DISCLAIMER, "",
        "Article-mode retrieval_metrics, k=5, scope=all; stage_cache=false.", "",
        "Registered defaults: k1=1.2, b=0.75, rrf_k=60; no tuning.", "",
        "| Rung | Scored | Failed | Recall@5 | MRR | Points | Sparse non-zeros | Qdrant p50 ms | Qdrant p95 ms |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for rung, artifact in runs.items():
        metrics = artifact["metrics"]["article"]["overall"]
        size, latency = artifact["index_size"], artifact["query_latency"]
        lines.append(f"| {rung} | {artifact['n_scored']} | {artifact['n_failed']} | "
            f"{metrics['recall']:.4f} | {metrics['mrr']:.4f} | {size['points']} | "
            f"{size['sparse_nonzeros']} | {latency['p50_ms']} | {latency['p95_ms']} |")
    lines += ["", LATENCY_NOTE, "", f"Paired shared scored ids: {len(shared)}; deltas are V3 minus V0.", "",
        "| Metric | Mean delta | Wins | Losses | Ties |", "|---|---:|---:|---:|---:|"]
    for metric, row in paired.items():
        lines.append(f"| {metric} | {row['mean_delta']} | {row['wins']} | {row['losses']} | {row['ties']} |")
    lines += ["", "| Rung | git_commit | config_hash | Collection | corpus_as_of |",
        "|---|---|---|---|---|"]
    for rung, artifact in runs.items():
        lines.append(f"| {rung} | {artifact['git_commit']} | {artifact['config_hash']} | "
                     f"{artifact['collection']} | {artifact['corpus_as_of']} |")
    lines += ["", f"Unpaired V0 ids: {report['paired']['v0_only_ids']}",
              f"Unpaired V3 ids: {report['paired']['v3_only_ids']}", ""]
    (runs_dir / f"hybrid-gate-{date}.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    return report



RERANK_P95_ORIGINAL_MS = 3000
RERANK_P95_AMENDED_MS = 4000  # owner amendment 2026-11-06 (post hoc, see spec Change Log)


def compare_rerank(*, date: str, baseline: Path, runs_dir: Path = week4.RUNS) -> dict:
    """Apply the pre-registered rule to paired, complete V3 Dev runs."""
    before = week4._load_artifact(baseline)
    after = week4._load_artifact(runs_dir / f"hybrid-gate-v3-rerank-{date}.json")
    for artifact, stage in ((before, "retrieve"), (after, "rerank")):
        if (artifact.get("rung") != "V3" or artifact.get("collection") != COLLECTIONS["V3"]
            or artifact.get("mode") != "article" or artifact.get("k") != 5
            or artifact.get("stop_after") != stage or artifact.get("stage_cache") is not False
            or artifact.get("debug") is not True or artifact.get("scope") != "all"
            or artifact.get("n_failed") != 0 or artifact.get("aborted")
            or artifact.get("limit") is not None):
            raise week4._CliError("invalid_artifact", "incompatible or incomplete V3 Dev run")
        if not re.fullmatch(r"[0-9a-fA-F]{40}(?:[0-9a-fA-F]{24})?", artifact.get("git_commit") or ""):
            raise week4._CliError("invalid_artifact", "set GIT_COMMIT on the backend")
    for key in ("source", "corpus_as_of"):
        if not before.get(key) or before.get(key) != after.get(key):
            raise week4._CliError("invalid_artifact", f"runs used different {key}")
    source = before["source"]
    try:
        source_path = Path(source["path"])
        if not source_path.is_absolute():
            source_path = week4.REPO_ROOT / source_path
        source_path = source_path.resolve()
        if week4.git_blob_sha1(source_path) != source["git_blob_sha1"]:
            raise ValueError("Dev source blob hash differs from the recorded hash")
        gold, _ = load_qrels(source_path, split="dev", mode="article")
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise week4._CliError("invalid_artifact", f"invalid Dev source: {exc}") from exc
    expected_ids = set(gold)
    a, b = before.get("per_query", {}), after.get("per_query", {})
    if (not expected_ids or set(a) != expected_ids or set(b) != expected_ids
        or len(b) != after.get("n_items") or len(a) != before.get("n_items")):
        raise week4._CliError("invalid_artifact", "runs must score the same complete Dev item set")
    ids = sorted(a)
    paired = {"n": len(ids), "ids": ids}
    for metric in ("recall", "mrr"):
        deltas = [b[qid][metric] - a[qid][metric] for qid in ids]
        paired[metric] = {"mean_delta": sum(deltas) / len(deltas),
            "wins": sum(value > 0 for value in deltas), "losses": sum(value < 0 for value in deltas),
            "ties": sum(value == 0 for value in deltas)}
    rows = after.get("items", [])
    if len(rows) != len(ids) or {row.get("id") for row in rows} != set(ids):
        raise week4._CliError("invalid_artifact", "missing rerank item telemetry")
    if any(not isinstance(row.get("degraded"), bool) or not isinstance(row.get("rerank_ms"), (int, float))
           or not math.isfinite(row["rerank_ms"]) or row["rerank_ms"] < 0 for row in rows):
        raise week4._CliError("invalid_artifact", "invalid rerank item telemetry")
    latency = [row["rerank_ms"] for row in rows]
    p50, p95 = week4.nearest_rank(latency, .5), week4.nearest_rank(latency, .95)
    degraded = sum(row["degraded"] for row in rows)
    quality = paired["mrr"]["mean_delta"] >= 0 and paired["recall"]["mean_delta"] >= -.01
    def decide(limit_ms):
        ops = degraded == 0 and p95 <= limit_ms
        return ops, "keep_4b" if quality and ops else "try_0.6b" if quality else "owner_decision_quality"
    operations, outcome = decide(RERANK_P95_AMENDED_MS)
    operations_original, outcome_original = decide(RERANK_P95_ORIGINAL_MS)
    report = {"label": "descriptive", "date": date, "paired": paired,
        "baseline": str(baseline), "source": after["source"], "corpus_as_of": after["corpus_as_of"],
        "git_commits": {"baseline": before["git_commit"], "rerank": after["git_commit"]},
        "rerank_latency": {"n": len(latency), "p50_ms": p50, "p95_ms": p95},
        "degraded_count": degraded, "quality_held": quality, "operations_held": operations,
        "rule_outcome": outcome, "rerank_p95_threshold_ms": RERANK_P95_AMENDED_MS,
        "threshold_amendment": {"date": "2026-11-06", "post_hoc": True, "source": "spec Change Log"},
        "original_pre_registered": {"rerank_p95_threshold_ms": RERANK_P95_ORIGINAL_MS,
            "operations_held": operations_original, "rule_outcome": outcome_original}, "bundle_disclaimer": after.get("bundle_disclaimer")}
    week4._write_json(runs_dir / f"rerank-gate-{date}.json", report)
    lines = [f"# Rerank gate — {date}", "", "Descriptive paired V3 rerank minus V3 no-rerank Dev comparison.",
        "V3 bundles multiple components; no gain is attributed to any single component.", "",
        "Rule: MRR delta >= 0; Recall@5 delta >= -0.01; degraded = 0; rerank p95 <= "
        f"{RERANK_P95_AMENDED_MS} ms (amended 2026-11-06; original pre-registered: {RERANK_P95_ORIGINAL_MS} ms).",
        "Latency or degraded failure only: run 0.6B under the same rule; quality failure: owner decides.", "",
        f"Paired n={len(ids)}; degraded={degraded}; rerank p50={p50} ms; p95={p95} ms.",
        f"Rule outcome (amended 2026-11-06, p95 <= {RERANK_P95_AMENDED_MS} ms): **{outcome}**",
        f"Rule outcome (original pre-registered, p95 <= {RERANK_P95_ORIGINAL_MS} ms): **{outcome_original}**", "", "| Metric | Mean delta | Wins | Losses | Ties |",
        "|---|---:|---:|---:|---:|"]
    for metric in ("recall", "mrr"):
        row = paired[metric]
        lines.append(f"| {metric} | {row['mean_delta']} | {row['wins']} | {row['losses']} | {row['ties']} |")
    (runs_dir / f"rerank-gate-{date}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report


def compare_paired(*, baseline: Path, candidate: Path, name: str, runs_dir: Path = week4.RUNS) -> dict:
    """Paired Dev comparison of two complete V3 rerank runs under the thinking-off acceptance rule."""
    if not TAG_PATTERN.fullmatch(name):
        raise week4._CliError("invalid_input", "--name must be lowercase letters, digits and hyphens")
    before, after = week4._load_artifact(baseline), week4._load_artifact(candidate)
    for artifact in (before, after):
        if (artifact.get("rung") != "V3" or artifact.get("collection") != COLLECTIONS["V3"]
            or artifact.get("mode") != "article" or artifact.get("k") != 5
            or artifact.get("stop_after") != "rerank" or artifact.get("stage_cache") is not False
            or artifact.get("debug") is not True or artifact.get("scope") != "all"
            or artifact.get("n_failed") != 0 or artifact.get("aborted")
            or artifact.get("limit") is not None):
            raise week4._CliError("invalid_artifact", "incompatible or incomplete V3 rerank Dev run")
        if not re.fullmatch(r"[0-9a-fA-F]{40}(?:[0-9a-fA-F]{24})?", artifact.get("git_commit") or ""):
            raise week4._CliError("invalid_artifact", "set GIT_COMMIT on the backend")
    for key in ("source", "corpus_as_of"):
        if not before.get(key) or before.get(key) != after.get(key):
            raise week4._CliError("invalid_artifact", f"runs used different {key}")
    source = before["source"]
    try:
        source_path = Path(source["path"])
        if not source_path.is_absolute():
            source_path = week4.REPO_ROOT / source_path
        source_path = source_path.resolve()
        if week4.git_blob_sha1(source_path) != source["git_blob_sha1"]:
            raise ValueError("Dev source blob hash differs from the recorded hash")
        gold, _ = load_qrels(source_path, split="dev", mode="article")
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise week4._CliError("invalid_artifact", f"invalid Dev source: {exc}") from exc
    expected_ids = set(gold)
    a, b = before.get("per_query", {}), after.get("per_query", {})
    if (not expected_ids or set(a) != expected_ids or set(b) != expected_ids
        or len(b) != after.get("n_items") or len(a) != before.get("n_items")):
        raise week4._CliError("invalid_artifact", "runs must score the same complete Dev item set")
    ids = sorted(a)
    paired = {"n": len(ids), "ids": ids}
    for metric in ("recall", "mrr"):
        deltas = [b[qid][metric] - a[qid][metric] for qid in ids]
        paired[metric] = {"mean_delta": sum(deltas) / len(deltas),
            "wins": sum(value > 0 for value in deltas), "losses": sum(value < 0 for value in deltas),
            "ties": sum(value == 0 for value in deltas)}
    telemetry = {}
    for label, artifact in (("baseline", before), ("candidate", after)):
        rows = artifact.get("items", [])
        if len(rows) != len(ids) or {row.get("id") for row in rows} != set(ids):
            raise week4._CliError("invalid_artifact", f"missing {label} item telemetry")
        if any(not isinstance(row.get("degraded"), bool)
               or not isinstance(row.get("rerank_ms"), (int, float)) or not math.isfinite(row["rerank_ms"])
               or row["rerank_ms"] < 0 or isinstance(row.get("llm_tokens"), bool)
               or not isinstance(row.get("llm_tokens"), int) for row in rows):
            raise week4._CliError("invalid_artifact", f"invalid {label} item telemetry")
        rerank, tokens = [row["rerank_ms"] for row in rows], [row["llm_tokens"] for row in rows]
        telemetry[label] = {
            "rerank_ms": {"p50": week4.nearest_rank(rerank, .5), "p95": week4.nearest_rank(rerank, .95)},
            "llm_tokens": {"p50": week4.nearest_rank(tokens, .5), "p95": week4.nearest_rank(tokens, .95),
                           "total": sum(tokens)},
            "degraded_count": sum(row["degraded"] for row in rows)}
    quality = (paired["mrr"]["mean_delta"] >= -PAIRED_TOLERANCE
               and paired["recall"]["mean_delta"] >= -PAIRED_TOLERANCE)
    clean = after["n_failed"] == 0 and telemetry["candidate"]["degraded_count"] == 0
    outcome = "accepted" if quality and clean else "owner_decision_quality"
    report = {"label": "descriptive", "name": name, "paired": paired,
        "baseline": str(baseline), "candidate": str(candidate), "source": after["source"],
        "corpus_as_of": after["corpus_as_of"],
        "git_commits": {"baseline": before["git_commit"], "candidate": after["git_commit"]},
        "config_hashes": {"baseline": before.get("config_hash"), "candidate": after.get("config_hash")},
        "telemetry": telemetry, "tolerance": PAIRED_TOLERANCE, "quality_held": quality,
        "failed_and_degraded_free": clean, "outcome": outcome,
        "bundle_disclaimer": after.get("bundle_disclaimer")}
    week4._write_json(runs_dir / f"{name}.json", report)
    lines = [f"# {name}", "", "Descriptive paired candidate minus baseline V3 rerank Dev comparison.", "",
        f"Rule: MRR and Recall@5 mean delta >= -{PAIRED_TOLERANCE}; 0 failed and 0 degraded candidate items.", "",
        f"Paired n={len(ids)}; candidate failed={after['n_failed']}; "
        f"candidate degraded={telemetry['candidate']['degraded_count']}.",
        f"Outcome: **{outcome}**", "", "| Metric | Mean delta | Wins | Losses | Ties |",
        "|---|---:|---:|---:|---:|"]
    for metric in ("recall", "mrr"):
        row = paired[metric]
        lines.append(f"| {metric} | {row['mean_delta']} | {row['wins']} | {row['losses']} | {row['ties']} |")
    lines += ["", "| Run | rerank_ms p50 | rerank_ms p95 | llm_tokens p50 | llm_tokens p95 | llm_tokens total |",
        "|---|---:|---:|---:|---:|---:|"]
    for label in ("baseline", "candidate"):
        t = telemetry[label]
        lines.append(f"| {label} | {t['rerank_ms']['p50']} | {t['rerank_ms']['p95']} | "
                     f"{t['llm_tokens']['p50']} | {t['llm_tokens']['p95']} | {t['llm_tokens']['total']} |")
    lines += ["", "| Run | git_commit | config_hash |", "|---|---|---|"]
    for label, artifact in (("baseline", before), ("candidate", after)):
        lines.append(f"| {label} | {artifact['git_commit']} | {artifact.get('config_hash')} |")
    (runs_dir / f"{name}.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return report


def main(argv=None, *, environ=None, client_factory=None, make_index=None, open_db=None):
    parser = week4._Parser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run")
    run.add_argument("--rung", choices=tuple(COLLECTIONS), required=True)
    run.add_argument("--date", default=Date.today().isoformat())
    run.add_argument("--base-url", default="http://127.0.0.1:8000")
    run.add_argument("--jwt")
    run.add_argument("--eval-key")
    run.add_argument("--resume", action="store_true",
                     help="request only items not yet scored in the existing artifact")
    run.add_argument("--stop-after", choices=("retrieve", "rerank"), default="retrieve")
    run.add_argument("--limit", type=int, help="limit answerable Dev items for the smoke run")
    run.add_argument("--tag", help="insert a tag into the artifact name (hybrid-gate-v3-rerank-<tag>-<date>)")
    paired_report = sub.add_parser("compare-paired")
    paired_report.add_argument("--baseline", type=Path, required=True)
    paired_report.add_argument("--candidate", type=Path, required=True)
    paired_report.add_argument("--name", required=True)
    rerank_report = sub.add_parser("compare-rerank")
    rerank_report.add_argument("--date", default=Date.today().isoformat())
    rerank_report.add_argument("--baseline", type=Path, required=True)
    report = sub.add_parser("compare")
    report.add_argument("--date", default=Date.today().isoformat())
    env = os.environ if environ is None else environ
    index = None
    try:
        args = parser.parse_args(argv)
        if args.command == "compare-paired":
            compare_paired(baseline=args.baseline, candidate=args.candidate, name=args.name)
            print(f"hybrid_gate: wrote {args.name}.{{json,md}}")
            return 0
        date = week4._check_date(args.date)
        if args.command == "compare-rerank":
            compare_rerank(date=date, baseline=args.baseline)
            print(f"hybrid_gate: wrote rerank-gate-{date}.{{json,md}}")
            return 0
        if args.command == "compare":
            compare(date=date)
            print(f"hybrid_gate: wrote hybrid-gate-{date}.{{json,md}}")
            return 0
        if args.limit is not None and args.limit <= 0:
            raise week4._CliError("invalid_input", "--limit must be positive")
        jwt, key = args.jwt or env.get("EVAL_JWT"), args.eval_key or env.get("EVAL_KEY")
        if not jwt or not key or not env.get("DATABASE_URL") or not env.get("QDRANT_URL"):
            raise week4._CliError("invalid_input", "EVAL_JWT, EVAL_KEY, DATABASE_URL and QDRANT_URL are required")
        from adapters.search_index.qdrant import QdrantIndex, connect
        index = (make_index or (lambda url, key: QdrantIndex(connect(url, key))))(
            env["QDRANT_URL"], env.get("QDRANT_API_KEY"))
        if open_db is None:
            def open_db(dsn):
                conn = psycopg.connect(dsn)
                conn.read_only = True
                conn.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
                return conn
        with open_db(env["DATABASE_URL"]) as conn:
            size = index_size(conn, index, COLLECTIONS[args.rung])
        with (client_factory or week4._default_client)(args.base_url) as client:
            artifact = run_gate(rung=args.rung, date=date, backend_url=args.base_url, size=size, resume=args.resume,
                stop_after=args.stop_after, limit=args.limit, tag=args.tag,
                call=lambda body: stream_ask(client, body, jwt=jwt, eval_key=key))
        print(f"hybrid_gate: {args.rung} scored={artifact['n_scored']} failed={artifact['n_failed']}")
        if artifact["aborted"]:
            print(f"hybrid_gate: unavailable: aborted after {artifact['aborted']}", file=sys.stderr)
            return 4
        return 0
    except week4._CliError as exc:
        print(f"hybrid_gate: {exc.code}: {exc}", file=sys.stderr)
        return exc.exit_code
    except Exception as exc:
        print(f"hybrid_gate: unavailable: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 4
    finally:
        if index is not None:
            index._client.close()


if __name__ == "__main__":
    sys.exit(main())
