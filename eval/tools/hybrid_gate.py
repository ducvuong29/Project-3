#!/usr/bin/env python3
"""Descriptive paired V3/V0 Dev retrieval gate through POST /v1/ask.

``run`` pays for split calls; pause for the owner before each rung. ``compare``
is offline. Exit codes: 0 success, 2 precondition/input, 4 unavailable (including a
run aborted after 10 consecutive failed items).
"""
from __future__ import annotations

import os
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
             resume: bool = False) -> dict:
    items = [item for item in week4._read_list(dev_path) if item.get("split") == "dev"]
    gold, _ = load_qrels(dev_path, split="dev", mode="article")
    path = runs_dir / f"hybrid-gate-{rung.lower()}-{date}.json"
    provenance = {}
    previous, requested = None, items
    if resume:
        previous = week4._load_artifact(path)
        for key, expected in (("rung", rung), ("date", date), ("collection", COLLECTIONS[rung]),
                              ("backend_url", backend_url)):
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
        mode="article", run_name=f"hybrid-gate-{rung.lower()}", rung=rung, include_per_query=True,
        max_consecutive_failures=MAX_CONSECUTIVE_FAILURES)
    if resume:
        artifact = _merge_sitting(previous, artifact, items)
    values = [row["qdrant_ms"] for row in artifact["items"] if row["qdrant_ms"] is not None]
    artifact.update({"scope": "all", "index_size": size,
        "query_latency": {"n": len(values), "p50_ms": week4.nearest_rank(values, .5),
                          "p95_ms": week4.nearest_rank(values, .95), "note": LATENCY_NOTE},
        "bundle_disclaimer": BUNDLE_DISCLAIMER, "registered_defaults": REGISTERED_DEFAULTS,
        "source": {"path": dev_path.relative_to(week4.REPO_ROOT).as_posix()
                   if dev_path.is_relative_to(week4.REPO_ROOT) else str(dev_path),
                   "git_blob_sha1": week4.git_blob_sha1(dev_path)}})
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
    report = sub.add_parser("compare")
    report.add_argument("--date", default=Date.today().isoformat())
    env = os.environ if environ is None else environ
    index = None
    try:
        args = parser.parse_args(argv)
        date = week4._check_date(args.date)
        if args.command == "compare":
            compare(date=date)
            print(f"hybrid_gate: wrote hybrid-gate-{date}.{{json,md}}")
            return 0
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
