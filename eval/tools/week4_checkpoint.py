"""Week-4 checkpoint: article-mode scoring runs over the served ``/v1/ask`` stream.

Subcommands (Story 3.3c):

* ``make-fixtures`` -- write the deterministic Dev id lists and the no-diacritics slice.
* ``gate`` -- score V0 ``stop_after=retrieve`` debug chunks over all 527 Dev items.
* ``nodiacritics`` -- the same retrieval-only run over the self-written no-diacritics slice.
* ``dev20`` -- 20 Civil-Family Dev items end to end (full V0).
* ``latency`` -- 30 sequential full V0 requests with one warm-up excluded.
* ``report`` -- render the markdown checkpoint from the four JSON artifacts.

Scoring reuses ``eval_retrieval``; this tool never imports ``rag.pipeline`` or
``rag.stages``. It talks to the backend only over HTTP with a JWT and ``X-Eval-Key``.
Percentiles use the nearest-rank method (``ceil(p*n)``), stated in the latency artifact.

Usage (from the repository root)::

    uv run --locked --project api python eval/tools/week4_checkpoint.py make-fixtures
    uv run --locked --project api python eval/tools/week4_checkpoint.py gate --jwt "$EVAL_JWT"
    ...
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date as Date
from pathlib import Path
from typing import Any

import httpx

from ask_client import AskOutcome, stream_ask
from eval_retrieval import (
    MODE_LABELS,
    evaluate,
    load_qrels,
    mean_metrics,
    retrieval_metrics,
)
from rag.ports import parse_collection_name
from rag.text import strip_diacritics

SCRIPT = "week4_checkpoint"
LABEL = "descriptive"
K = 5
CF_DOMAINS = ("dan_su", "hon_nhan_gia_dinh")
TIMING_KEYS = (
    "lang_check",
    "split",
    "tokenize",
    "embed",
    "qdrant",
    "hydrate",
    "xref",
    "rerank",
    "gate",
    "context",
    "generate_ttft",
    "generate",
    "ground",
    "compose",
    "total",
    "time_to_first_status_ms",
)
SLOW_FIRST_STATUS_S = 3.0
PERCENTILE_METHOD = "nearest-rank ceil(p*n)"
DEVIATION = (
    "owner-approved deviation: a local backend against the single cloud "
    "Supabase/Qdrant project, not the deployed service"
)
REBUILD_COMMAND = (
    "uv run --locked --project api python scripts/rebuild_index.py "
    "--version live --layout fixed --tokenizer word"
)
DROP_COMMAND = (
    "uv run --locked --project api python scripts/drop_collection.py "
    "--version live --layout fixed --tokenizer word"
)

EVAL_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = EVAL_ROOT.parent
DEV_QUESTIONS = REPO_ROOT / "work" / "questions" / "eval_v2" / "dev.json"
FIXTURES = EVAL_ROOT / "fixtures"
RUNS = EVAL_ROOT / "runs"


class _CliError(Exception):
    """A precondition or input problem with the CLI exit code 2."""

    def __init__(self, code: str, message: str, exit_code: int = 2) -> None:
        super().__init__(message)
        self.code = code
        self.exit_code = exit_code


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise _CliError("invalid_input", message)


# --------------------------------------------------------------------------- #
# Files and deterministic selection
# --------------------------------------------------------------------------- #
def _read_json(path: str | Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def _read_list(path: str | Path) -> list[dict]:
    data = _read_json(path)
    if not isinstance(data, list):
        raise _CliError("invalid_input", f"{path}: expected a JSON list")
    return [item for item in data if isinstance(item, dict)]


def _write_json(path: str | Path, payload: Any) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def git_blob_sha1(path: str | Path) -> str:
    """Git's blob id using canonical LF content (the frozen-data convention)."""
    data = Path(path).read_bytes().replace(b"\r\n", b"\n")
    header = f"blob {len(data)}\0".encode("ascii")
    return hashlib.sha1(header + data).hexdigest()


def _item_id(item: Mapping[str, Any]) -> str:
    value = item.get("id")
    if value in (None, ""):
        raise _CliError("invalid_input", "an item has no id")
    return str(value)


def selection_order(items: Sequence[Mapping[str, Any]]) -> list[dict]:
    """Civil-Family answerable Dev items, id-sorted, round-robin across question_type."""
    eligible = [
        dict(item)
        for item in items
        if item.get("domain") in CF_DOMAINS and item.get("evidence")
    ]
    buckets: dict[str, list[dict]] = {}
    for item in sorted(eligible, key=_item_id):
        buckets.setdefault(str(item.get("question_type") or ""), []).append(item)
    keys = sorted(buckets)
    order: list[dict] = []
    while any(buckets[key] for key in keys):
        for key in keys:
            if buckets[key]:
                order.append(buckets[key].pop(0))
    return order


def _selection_doc(ids: list[str], source: Mapping[str, Any], rule: str) -> dict:
    return {
        "selection_rule": rule,
        "source": dict(source),
        "count": len(ids),
        "ids": ids,
    }


def _strip_part_text(part: Mapping[str, Any]) -> dict:
    """Copy a multi-part item, stripping diacritics from its text fields only."""
    copy = dict(part)
    for key in ("text", "answer"):
        value = copy.get(key)
        if isinstance(value, str):
            copy[key] = strip_diacritics(value)
    key_facts = copy.get("key_facts")
    if isinstance(key_facts, list):
        copy["key_facts"] = [
            strip_diacritics(value) if isinstance(value, str) else value
            for value in key_facts
        ]
    return copy


def make_fixtures(
    *, fixtures_dir: str | Path | None = None, dev_path: str | Path | None = None
) -> list[Path]:
    """Write ``dev20.json``, ``dev_nodiacritics.json`` and ``latency30.json``."""
    fixtures_dir = FIXTURES if fixtures_dir is None else Path(fixtures_dir)
    dev_path = DEV_QUESTIONS if dev_path is None else Path(dev_path)
    items = _read_list(dev_path)
    dev_items = [item for item in items if item.get("split") == "dev"]
    order = selection_order(dev_items)
    if len(order) < 30:
        raise _CliError(
            "invalid_input",
            f"need 30 answerable Civil-Family Dev items, found {len(order)}",
        )
    source = {
        "path": dev_path.relative_to(REPO_ROOT).as_posix()
        if dev_path.is_relative_to(REPO_ROOT)
        else str(dev_path),
        "git_blob_sha1": git_blob_sha1(dev_path),
    }
    rule_20 = (
        "Civil-Family answerable Dev items sorted by id, round-robin across "
        "question_type; first 20"
    )
    rule_30 = (
        "Civil-Family answerable Dev items sorted by id, round-robin across "
        "question_type; first 30 (not the dev20 slice)"
    )
    dev20 = _selection_doc([_item_id(item) for item in order[:20]], source, rule_20)
    latency = _selection_doc([_item_id(item) for item in order[:30]], source, rule_30)

    nodiacritics = []
    for item in sorted(items, key=_item_id):
        if item.get("source") != "self_written" or item.get("split") != "dev":
            continue
        original_id = _item_id(item)
        question = item.get("question")
        if not isinstance(question, str):
            raise _CliError("invalid_input", f"item {original_id} has no question text")
        row = {
            "id": f"{original_id}-nd",
            "source_id": original_id,
            "question": strip_diacritics(question),
            "question_type": item.get("question_type"),
            "domain": item.get("domain"),
            "source": "self_written",
            "question_date": item.get("question_date"),
            "evidence": item.get("evidence") or [],
        }
        parts = item.get("parts")
        if isinstance(parts, list):
            row["parts"] = [
                _strip_part_text(part) if isinstance(part, dict) else part
                for part in parts
            ]
        nodiacritics.append(row)

    paths = [
        fixtures_dir / "dev20.json",
        fixtures_dir / "dev_nodiacritics.json",
        fixtures_dir / "latency30.json",
    ]
    _write_json(paths[0], dev20)
    _write_json(paths[1], nodiacritics)
    _write_json(paths[2], latency)
    return paths


# --------------------------------------------------------------------------- #
# Request/response helpers
# --------------------------------------------------------------------------- #
def _body(item: Mapping[str, Any], *, debug: bool, stop_after: str | None = None, rung: str = "V0") -> dict:
    body: dict[str, Any] = {
        "question": item["question"],
        "rung": rung,
        "debug": debug,
        "stage_cache": False,
    }
    if item.get("question_date"):
        body["question_date"] = item["question_date"]
    if stop_after is not None:
        body["stop_after"] = stop_after
    return body


def _first_event(outcome: AskOutcome, kind: str):
    return next((event.root for event in outcome.events if event.root.type == kind), None)


def _enum_value(value: Any) -> Any:
    return getattr(value, "value", value)


def _failure_reason(
    outcome: AskOutcome, *, stopped_after: str | None = None, require_debug: bool = False
) -> str | None:
    if outcome.error:
        return outcome.error
    if not outcome.events:
        return "empty stream"
    terminal = outcome.events[-1].root
    if terminal.type == "error":
        return f"error event: {_enum_value(terminal.code)}"
    if terminal.type != "final":
        return f"terminal event: {terminal.type}"
    if stopped_after is not None:
        actual = _enum_value(terminal.stopped_after)
        if actual != stopped_after:
            return f"stopped_after={actual!r} (expected {stopped_after!r})"
    if require_debug and _first_event(outcome, "debug") is None:
        return "missing debug event"
    return None


def _retrieve_ranked(outcome: AskOutcome, stage: str = "retrieve") -> list[dict]:
    """Run-line chunks at ``stage='retrieve'``, ranked by ``rank``."""
    debug = _first_event(outcome, "debug")
    if debug is None:
        return []
    chunks = sorted(
        (chunk for chunk in debug.chunks if chunk.stage == stage),
        key=lambda chunk: chunk.rank,
    )
    return [
        {
            "law_id": chunk.law_id,
            "article_ids": list(chunk.article_ids),
            "file": chunk.file,
            "start_page": chunk.start_page,
            "end_page": chunk.end_page,
            "stage": chunk.stage,
        }
        for chunk in chunks
    ]


def _llm_tokens(final: Any) -> int:
    if final is None:
        return 0
    return sum(int(value) for value in final.usage.tokens.values())


def _provenance(
    outcomes: Sequence[AskOutcome], *, backend_url: str, collection: str
) -> dict:
    meta = next(
        (
            event.root
            for outcome in outcomes
            for event in outcome.events
            if event.root.type == "meta"
        ),
        None,
    )
    final = next(
        (
            event.root
            for outcome in outcomes
            for event in outcome.events
            if event.root.type == "final"
        ),
        None,
    )
    return {
        "rung": "V0",
        "config_hash": meta.config_hash if meta is not None else None,
        "git_commit": meta.git_commit if meta is not None else None,
        "collection": collection,
        "corpus_as_of": final.corpus_as_of.isoformat() if final is not None else None,
        "backend_url": backend_url,
        "stage_cache": False,
    }


# --------------------------------------------------------------------------- #
# Scoring
# --------------------------------------------------------------------------- #
def _per_query(run: dict[str, list], gold: dict[str, list], mode: str) -> dict:
    if mode == "article":
        return retrieval_metrics(run, gold, K)
    if mode == "pdf":
        return evaluate(run, gold, K, "pdf")
    raise _CliError("invalid_input", f"unknown scoring mode {mode!r}")


def _score_block(
    run: dict[str, list],
    gold: dict[str, list],
    qid_types: Mapping[str, str],
    mode: str,
) -> dict:
    per_query = _per_query(run, gold, mode)
    by_type: dict[str, dict] = {}
    for question_type in sorted(set(qid_types.values())):
        subset = {
            qid: metrics
            for qid, metrics in per_query.items()
            if qid_types.get(qid) == question_type
        }
        by_type[question_type] = {"n": len(subset), **mean_metrics(subset)}
    return {
        "overall": {"n": len(per_query), **mean_metrics(per_query)},
        "by_question_type": by_type,
    }


# --------------------------------------------------------------------------- #
# Retrieval-only runs (gate and no-diacritics)
# --------------------------------------------------------------------------- #
def run_retrieval(
    *,
    call: Callable[[dict], AskOutcome],
    items: Sequence[Mapping[str, Any]],
    gold: Mapping[str, list],
    out_path: str | Path | None,
    backend_url: str,
    collection: str,
    date: str,
    mode: str,
    run_name: str,
    rung: str = "V0",
    include_per_query: bool = False,
    max_consecutive_failures: int | None = None,
    stop_after: str = "retrieve",
) -> dict:
    run: dict[str, list] = {}
    failed: list[dict] = []
    outcomes: list[AskOutcome] = []
    item_rows: list[dict] = []
    qid_types: dict[str, str] = {}
    aborted: str | None = None
    streak = 0

    for item in items:
        qid = _item_id(item)
        if qid not in gold:
            continue
        outcome = call(_body(item, debug=True, stop_after=stop_after, rung=rung))
        outcomes.append(outcome)
        reason = _failure_reason(outcome, stopped_after=stop_after, require_debug=True)
        if reason is not None:
            failed.append({"id": qid, "reason": reason})
            streak += 1
            if max_consecutive_failures is not None and streak >= max_consecutive_failures:
                aborted = f"{max_consecutive_failures} consecutive failures"
                break
            continue
        streak = 0
        final = _first_event(outcome, "final")
        run[qid] = _retrieve_ranked(outcome, stop_after)
        qid_types[qid] = str(item.get("question_type") or "unknown")
        item_rows.append(
            {
                "id": qid,
                "question_type": qid_types[qid],
                "llm_tokens": _llm_tokens(final),
                "stopped_after": _enum_value(final.stopped_after),
                "degraded": final.degraded,
                "rerank_ms": final.usage.timings_ms.rerank,
            }
        )
        if include_per_query:
            item_rows[-1]["qdrant_ms"] = final.usage.timings_ms.qdrant

    block = _score_block(run, {qid: gold[qid] for qid in run}, qid_types, mode)
    artifact = {
        "label": LABEL,
        "run": run_name,
        "date": date,
        "k": K,
        "mode": MODE_LABELS[mode],
        "stop_after": stop_after,
        "debug": True,
        **_provenance(outcomes, backend_url=backend_url, collection=collection),
        "n_dev_items": len(items),
        "n_items": sum(1 for item in items if _item_id(item) in gold),
        "n_unanswerable": sum(1 for item in items if _item_id(item) not in gold),
        "n_scored": len(run),
        "n_failed": len(failed),
        "failed": failed,
        "items": item_rows,
        "llm_tokens_total": sum(row["llm_tokens"] for row in item_rows),
        "metrics": {MODE_LABELS[mode]: block},
    }
    if include_per_query:
        artifact["per_query"] = _per_query(run, {qid: gold[qid] for qid in run}, mode)
    artifact["rung"] = rung
    if max_consecutive_failures is not None:
        artifact["aborted"] = aborted
    if out_path is not None:
        _write_json(out_path, artifact)
    return artifact


def run_gate(
    *,
    call: Callable[[dict], AskOutcome],
    out_path: str | Path,
    backend_url: str,
    collection: str,
    date: str,
    mode: str = "article",
    dev_path: str | Path | None = None,
    split: str | None = "dev",
) -> dict:
    dev_path = DEV_QUESTIONS if dev_path is None else Path(dev_path)
    items = [
        item
        for item in _read_list(dev_path)
        if split is None or item.get("split") == split
    ]
    gold, _ = load_qrels(dev_path, split=split, mode=mode)
    return run_retrieval(
        call=call,
        items=items,
        gold=gold,
        out_path=out_path,
        backend_url=backend_url,
        collection=collection,
        date=date,
        mode=mode,
        run_name="dev527-v0",
    )


def run_nodiacritics(
    *,
    call: Callable[[dict], AskOutcome],
    out_path: str | Path,
    backend_url: str,
    collection: str,
    date: str,
    fixture_path: str | Path | None = None,
) -> dict:
    fixture_path = FIXTURES / "dev_nodiacritics.json" if fixture_path is None else Path(fixture_path)
    items = _read_list(fixture_path)
    gold, _ = load_qrels(fixture_path, split=None, mode="article")
    artifact = run_retrieval(
        call=call,
        items=items,
        gold=gold,
        out_path=out_path,
        backend_url=backend_url,
        collection=collection,
        date=date,
        mode="article",
        run_name="dev-nodiacritics-v0",
    )
    try:
        source_fixture = fixture_path.relative_to(EVAL_ROOT).as_posix()
    except ValueError:  # a fixture outside the eval tree (tests, ad-hoc runs)
        source_fixture = str(fixture_path)
    artifact["source_fixture"] = source_fixture
    artifact["scope"] = "self-written Dev items, diacritics stripped"
    _write_json(out_path, artifact)
    return artifact


# --------------------------------------------------------------------------- #
# LLM runs
# --------------------------------------------------------------------------- #
def _fixture_items(
    fixture_path: str | Path, dev_path: str | Path
) -> list[dict]:
    fixture = _read_json(fixture_path)
    if not isinstance(fixture, dict) or not isinstance(fixture.get("ids"), list):
        raise _CliError("invalid_fixture", f"{fixture_path}: expected an object with an ids list")
    ids = [str(value) for value in fixture["ids"]]
    by_id = {_item_id(item): item for item in _read_list(dev_path)}
    missing = [qid for qid in ids if qid not in by_id]
    if missing:
        raise _CliError(
            "invalid_fixture",
            f"{fixture_path}: ids not in {dev_path}: {', '.join(missing[:5])}",
        )
    return [by_id[qid] for qid in ids]


def run_dev20(
    *,
    call: Callable[[dict], AskOutcome],
    out_path: str | Path,
    backend_url: str,
    collection: str,
    date: str,
    fixture_path: str | Path | None = None,
    dev_path: str | Path | None = None,
) -> dict:
    fixture_path = FIXTURES / "dev20.json" if fixture_path is None else Path(fixture_path)
    dev_path = DEV_QUESTIONS if dev_path is None else Path(dev_path)
    items = _fixture_items(fixture_path, dev_path)
    gold_all, _ = load_qrels(dev_path, split="dev", mode="article")

    run: dict[str, list] = {}
    failed: list[dict] = []
    outcomes: list[AskOutcome] = []
    rows: list[dict] = []
    qid_types: dict[str, str] = {}
    status_counts: Counter[str] = Counter()

    for item in items:
        qid = _item_id(item)
        outcome = call(_body(item, debug=True))
        outcomes.append(outcome)
        reason = _failure_reason(outcome, require_debug=True)
        if reason is not None:
            failed.append({"id": qid, "reason": reason})
            continue
        final = _first_event(outcome, "final")
        answer_status = _enum_value(final.answer_status)
        status_counts[str(answer_status) if answer_status is not None else "none"] += 1
        rows.append(
            {
                "id": qid,
                "question_type": str(item.get("question_type") or "unknown"),
                "answer_status": answer_status,
                "degraded": bool(final.degraded),
                "stopped_after": _enum_value(final.stopped_after),
                "tokens": dict(final.usage.tokens),
                "llm_tokens": _llm_tokens(final),
            }
        )
        if qid in gold_all:
            run[qid] = _retrieve_ranked(outcome)
            qid_types[qid] = str(item.get("question_type") or "unknown")

    block = _score_block(
        run, {qid: gold_all[qid] for qid in run}, qid_types, "article"
    )
    artifact = {
        "label": LABEL,
        "run": "dev20",
        "date": date,
        "k": K,
        "scope": "civil_family",
        "domains": list(CF_DOMAINS),
        "debug": True,
        **_provenance(outcomes, backend_url=backend_url, collection=collection),
        "n_items": len(items),
        "n_scored": len(rows),
        "n_failed": len(failed),
        "failed": failed,
        "answer_status_counts": dict(sorted(status_counts.items())),
        "items": rows,
        "llm_tokens_total": sum(row["llm_tokens"] for row in rows),
        "metrics": {"article": block},
    }
    _write_json(out_path, artifact)
    return artifact


@dataclass(frozen=True)
class LatencySample:
    id: str
    first_status_s: float | None
    timings_ms: Mapping[str, int | None] | None
    degraded: bool = False
    error: str | None = None


def nearest_rank(values: Sequence[float], p: float) -> float | None:
    """Nearest-rank percentile: the value at 1-based rank ``ceil(p*n)``."""
    if not values:
        return None
    if not 0 < p <= 1:
        raise ValueError("p must be in (0, 1]")
    ordered = sorted(values)
    rank = math.ceil(p * len(ordered))
    return ordered[min(max(rank, 1), len(ordered)) - 1]


def aggregate_latency(samples: Sequence[LatencySample]) -> dict:
    """Nearest-rank p50/p95 over successful, non-degraded requests."""
    usable = [
        sample
        for sample in samples
        if sample.error is None
        and not sample.degraded
        and sample.timings_ms is not None
    ]
    timing_stats: dict[str, dict] = {}
    for key in TIMING_KEYS:
        values = [
            int(sample.timings_ms[key])
            for sample in usable
            if sample.timings_ms is not None
            and sample.timings_ms.get(key) is not None
        ]
        timing_stats[key] = {
            "n": len(values),
            "p50_ms": nearest_rank(values, 0.50),
            "p95_ms": nearest_rank(values, 0.95),
        }
    client_values = [
        round(sample.first_status_s * 1000, 3)
        for sample in usable
        if sample.first_status_s is not None
    ]
    slow_ids = [
        sample.id
        for sample in samples
        if sample.first_status_s is not None
        and sample.first_status_s >= SLOW_FIRST_STATUS_S
    ]
    return {
        "p50_p95": timing_stats,
        "client_first_status_ms": {
            "n": len(client_values),
            "p50_ms": nearest_rank(client_values, 0.50),
            "p95_ms": nearest_rank(client_values, 0.95),
            "max_ms": max(client_values) if client_values else None,
        },
        "n_failed": sum(1 for sample in samples if sample.error is not None),
        "n_degraded": sum(
            1 for sample in samples if sample.error is None and sample.degraded
        ),
        "n_usable": len(usable),
        "slow_ids": slow_ids,
    }


def run_latency(
    *,
    call: Callable[[dict], AskOutcome],
    out_path: str | Path,
    backend_url: str,
    collection: str,
    date: str,
    fixture_path: str | Path | None = None,
    dev_path: str | Path | None = None,
) -> dict:
    fixture_path = FIXTURES / "latency30.json" if fixture_path is None else Path(fixture_path)
    dev_path = DEV_QUESTIONS if dev_path is None else Path(dev_path)
    items = _fixture_items(fixture_path, dev_path)
    if not items:
        raise _CliError("invalid_fixture", f"{fixture_path}: no items")

    warm_up = call(_body(items[0], debug=False))
    samples: list[LatencySample] = []
    outcomes: list[AskOutcome] = [warm_up]
    requests: list[dict] = []

    for item in items:
        qid = _item_id(item)
        outcome = call(_body(item, debug=False))
        outcomes.append(outcome)
        reason = _failure_reason(outcome)
        final = _first_event(outcome, "final")
        first_status_s = outcome.first_status_s
        if reason is None and first_status_s is None:
            reason = "no status event"
        degraded = False
        answer_status = None
        timings: dict[str, int | None] | None = None
        if reason is None and final is not None:
            degraded = bool(final.degraded)
            answer_status = _enum_value(final.answer_status)
            timings = {
                key: getattr(final.usage.timings_ms, key) for key in TIMING_KEYS
            }
        samples.append(
            LatencySample(
                id=qid,
                first_status_s=first_status_s,
                timings_ms=timings,
                degraded=degraded,
                error=reason,
            )
        )
        requests.append(
            {
                "id": qid,
                "first_status_ms": (
                    None if first_status_s is None else round(first_status_s * 1000, 3)
                ),
                "degraded": degraded,
                "answer_status": answer_status,
                "error": reason,
            }
        )

    aggregation = aggregate_latency(samples)
    artifact = {
        "label": LABEL,
        "run": "week4-latency",
        "date": date,
        "k": K,
        **_provenance(outcomes, backend_url=backend_url, collection=collection),
        "n_requests": len(samples),
        "n_warmup_excluded": 1,
        "cold_start_excluded": True,
        "warm_up": {
            "id": _item_id(items[0]),
            "first_status_ms": (
                None
                if warm_up.first_status_s is None
                else round(warm_up.first_status_s * 1000, 3)
            ),
            "error": _failure_reason(warm_up),
        },
        "threshold_ms": int(SLOW_FIRST_STATUS_S * 1000),
        "percentile_method": PERCENTILE_METHOD,
        "deviation": DEVIATION,
        "failed": [
            {"id": sample.id, "reason": sample.error}
            for sample in samples
            if sample.error is not None
        ],
        "degraded_ids": [
            sample.id
            for sample in samples
            if sample.error is None and sample.degraded
        ],
        "requests": requests,
        **aggregation,
    }
    _write_json(out_path, artifact)
    return artifact


# --------------------------------------------------------------------------- #
# Report
# --------------------------------------------------------------------------- #
def _num(value: Any, digits: int = 4) -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)


def _metrics_table(block: Mapping[str, Any]) -> list[str]:
    lines = [
        "| Split | n | recall | mrr | hit | ndcg |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    overall = block["overall"]
    lines.append(
        f"| overall | {overall['n']} | {_num(overall['recall'])} | "
        f"{_num(overall['mrr'])} | {_num(overall['hit'])} | {_num(overall['ndcg'])} |"
    )
    for name, row in block["by_question_type"].items():
        lines.append(
            f"| {name} | {row['n']} | {_num(row['recall'])} | {_num(row['mrr'])} | "
            f"{_num(row['hit'])} | {_num(row['ndcg'])} |"
        )
    return lines


def _provenance_row(run: str, artifact: Mapping[str, Any]) -> str:
    return (
        f"| {run} | {artifact.get('rung')} | {artifact.get('config_hash') or '—'} | "
        f"{artifact.get('git_commit') or '—'} | {artifact.get('collection') or '—'} | "
        f"{artifact.get('corpus_as_of') or '—'} | {artifact.get('backend_url') or '—'} | "
        f"{_num(artifact.get('stage_cache'))} | {artifact.get('n_items', artifact.get('n_requests', '—'))} | "
        f"{artifact.get('n_scored', artifact.get('n_usable', '—'))} | "
        f"{artifact.get('n_failed', '—')} |"
    )


def _load_artifact(path: Path) -> dict:
    if not path.exists():
        raise _CliError(
            "missing_artifact",
            f"{path} is missing; run the steps before report and pass --date",
        )
    artifact = _read_json(path)
    if not isinstance(artifact, dict) or artifact.get("label") != LABEL:
        raise _CliError("invalid_artifact", f"{path}: not a {LABEL!r} artifact")
    return artifact


def write_report(
    *,
    date: str,
    runs_dir: str | Path | None = None,
    build_exit: int | None = None,
    drop_exit: int | None = None,
) -> Path:
    runs_dir = RUNS if runs_dir is None else Path(runs_dir)
    gate = _load_artifact(runs_dir / f"dev527-v0-{date}.json")
    nodiacritics = _load_artifact(runs_dir / f"dev-nodiacritics-v0-{date}.json")
    dev20 = _load_artifact(runs_dir / f"dev20-{date}.json")
    latency = _load_artifact(runs_dir / f"week4-latency-{date}.json")

    gate_label = gate["mode"]
    gate_block = gate["metrics"][gate_label]
    nd_label = nodiacritics["mode"]
    nd_block = nodiacritics["metrics"][nd_label]

    lines = [
        f"# Week-4 checkpoint — {date}",
        "",
        "**Label:** `descriptive`.",
        "",
        "No SM-4 gate at week 4 (checkpoint descriptive).",
        "",
        "## Provenance",
        "",
        "| Run | Rung | config_hash | git_commit | Collection | corpus_as_of | Backend | stage_cache | Items | Scored | Failed |",
        "|---|---|---|---|---|---|---|---:|---:|---:|---:|",
        _provenance_row("dev527-v0", gate),
        _provenance_row("dev-nodiacritics-v0", nodiacritics),
        _provenance_row("dev20", dev20),
        _provenance_row("week4-latency", latency),
        "",
        f"## Dev-527 gate ({gate_label})",
        "",
        f"Mode `{gate_label}` at k={gate['k']}; "
        f"{gate['n_unanswerable']} unanswerable items skipped; "
        f"{gate['n_failed']} failed.",
        "",
    ]
    if gate_label == MODE_LABELS["pdf"]:
        lines += ["Page mode is diagnostic only and is never reported as Recall@k.", ""]
    lines += _metrics_table(gate_block)
    lines += [
        "",
        f"Gate LLM tokens (split call on every item): `{gate['llm_tokens_total']}`.",
        "",
        f"## No-diacritics slice ({nd_label})",
        "",
        f"{nodiacritics['n_unanswerable']} unanswerable items skipped; "
        f"{nodiacritics['n_failed']} failed.",
        "",
    ]
    lines += _metrics_table(nd_block)
    lines += [
        "",
        f"## Dev-20 end-to-end (Civil-Family)",
        "",
        f"Items: {dev20['n_items']}; scored: {dev20['n_scored']}; "
        f"failed: {dev20['n_failed']}; LLM tokens: `{dev20['llm_tokens_total']}`.",
        "",
        "| answer_status | count |",
        "|---|---:|",
    ]
    for status, count in dev20["answer_status_counts"].items():
        lines.append(f"| {status} | {count} |")
    lines += ["", *_metrics_table(dev20["metrics"]["article"]), ""]
    lines += [
        "## Latency (NFR-2)",
        "",
        f"{latency['n_requests']} sequential V0 requests; "
        f"{latency['n_warmup_excluded']} warm-up excluded; "
        f"usable: {latency['n_usable']}; failed: {latency['n_failed']}; "
        f"degraded: {latency['n_degraded']}.",
        "",
        f"Percentiles: {latency['percentile_method']}. "
        f"Failed and degraded requests are excluded from the percentiles.",
        "",
        "| Timing key | p50 (ms) | p95 (ms) | n |",
        "|---|---:|---:|---:|",
    ]
    for key, row in latency["p50_p95"].items():
        lines.append(
            f"| {key} | {_num(row['p50_ms'], 1)} | {_num(row['p95_ms'], 1)} | {row['n']} |"
        )
    client = latency["client_first_status_ms"]
    lines += [
        f"| client first status | {_num(client['p50_ms'], 1)} | "
        f"{_num(client['p95_ms'], 1)} | {client['n']} |",
        "",
        f"First-status threshold: `{latency['threshold_ms']}` ms; "
        f"slow ids: {latency['slow_ids'] or 'none'}.",
        "",
        f"**Deviation:** {latency['deviation']}.",
        "",
        "## Collection lifecycle",
        "",
        "| Step | Command | Exit code |",
        "|---|---|---:|",
        f"| Rebuild fixed | `{REBUILD_COMMAND}` | "
        f"{'not recorded' if build_exit is None else build_exit} |",
        f"| Drop fixed | `{DROP_COMMAND}` | "
        f"{'not recorded' if drop_exit is None else drop_exit} |",
        "",
        "## Notes",
        "",
        "- The gate makes V0's split call on every item; token totals are recorded per item and summed. 0-LLM retrieval-only runs arrive with Story 4.3's stage cache.",
        "- Recall counts distinct gold `(law_id, article_id)` pairs; duplicate chunks covering the same Article count once.",
        "- nDCG is chunk-level: one chunk that covers several gold Articles earns one gain, so it is not comparable across chunk granularities.",
        "",
    ]
    out_path = runs_dir / f"week4-report-{date}.md"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(lines))
    return out_path


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def _add_http_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--jwt", help="Supabase user JWT (default: EVAL_JWT)")
    parser.add_argument("--eval-key", help="X-Eval-Key value (default: EVAL_KEY)")
    parser.add_argument("--collection", default="live__fixed__word")
    parser.add_argument("--date", default=Date.today().isoformat())


def _default_client(base_url: str) -> httpx.Client:
    return httpx.Client(
        base_url=base_url, timeout=httpx.Timeout(300.0, connect=10.0)
    )


def _check_date(value: str) -> str:
    try:
        return Date.fromisoformat(value).isoformat()
    except ValueError as exc:
        raise _CliError("invalid_input", f"invalid --date {value!r}") from exc


def _check_collection(value: str) -> str:
    try:
        parsed = parse_collection_name(value, "prod")
    except ValueError as exc:
        raise _CliError("invalid_input", str(exc)) from exc
    if parsed.layout != "fixed":
        raise _CliError("invalid_input", f"eval runs require the fixed layout, not {parsed.layout!r}")
    return value


def main(
    argv: list[str] | None = None,
    *,
    client_factory: Callable[[str], httpx.Client] | None = None,
    environ: Mapping[str, str] | None = None,
) -> int:
    parser = _Parser(prog=SCRIPT, description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("make-fixtures", help="write eval/fixtures/{dev20,dev_nodiacritics,latency100}.json")

    gate = sub.add_parser("gate", help="score V0 retrieve debug chunks over Dev-527")
    _add_http_args(gate)
    gate.add_argument("--mode", choices=("article", "pdf"), default="article")

    nodiacritics = sub.add_parser("nodiacritics", help="score the self-written no-diacritics slice")
    _add_http_args(nodiacritics)

    dev20 = sub.add_parser("dev20", help="20 Civil-Family Dev items end to end")
    _add_http_args(dev20)

    latency = sub.add_parser("latency", help="100 sequential V0 requests, one warm-up excluded")
    _add_http_args(latency)
    latency.add_argument("--tag", help="insert a tag into the artifact name (week4-latency-<tag>-<date>)")

    report = sub.add_parser("report", help="write week4-report-<date>.md")
    report.add_argument("--date", default=Date.today().isoformat())
    report.add_argument("--build-exit", type=int)
    report.add_argument("--drop-exit", type=int)

    env = os.environ if environ is None else environ
    try:
        args = parser.parse_args(argv)
        if args.command == "make-fixtures":
            for path in make_fixtures():
                print(f"{SCRIPT}: wrote {path}")
            return 0

        date = _check_date(args.date)
        if args.command == "report":
            path = write_report(
                date=date,
                build_exit=args.build_exit,
                drop_exit=args.drop_exit,
            )
            print(f"{SCRIPT}: wrote {path}")
            return 0

        collection = _check_collection(args.collection)
        jwt = args.jwt or env.get("EVAL_JWT")
        eval_key = args.eval_key or env.get("EVAL_KEY")
        if not jwt:
            raise _CliError("invalid_input", "EVAL_JWT or --jwt is required")
        if not eval_key:
            raise _CliError("invalid_input", "EVAL_KEY or --eval-key is required")
        factory = client_factory or _default_client
        with factory(args.base_url) as client:
            def call(body: dict) -> AskOutcome:
                return stream_ask(client, body, jwt=jwt, eval_key=eval_key)

            if args.command == "gate":
                artifact = run_gate(
                    call=call,
                    out_path=RUNS / f"dev527-v0-{date}.json",
                    backend_url=args.base_url,
                    collection=collection,
                    date=date,
                    mode=args.mode,
                )
                label = artifact["mode"]
                block = artifact["metrics"][label]
                overall = block["overall"]
                print(
                    f"{SCRIPT}: gate mode={label} n={artifact['n_items']} "
                    f"scored={artifact['n_scored']} failed={artifact['n_failed']} "
                    f"unanswerable={artifact['n_unanswerable']}"
                )
                print(
                    f"{SCRIPT}: {label} recall={_num(overall['recall'])} "
                    f"mrr={_num(overall['mrr'])} hit={_num(overall['hit'])} "
                    f"ndcg={_num(overall['ndcg'])}"
                )
                return 0
            if args.command == "nodiacritics":
                artifact = run_nodiacritics(
                    call=call,
                    out_path=RUNS / f"dev-nodiacritics-v0-{date}.json",
                    backend_url=args.base_url,
                    collection=collection,
                    date=date,
                )
                print(
                    f"{SCRIPT}: nodiacritics n={artifact['n_items']} "
                    f"scored={artifact['n_scored']} failed={artifact['n_failed']}"
                )
                return 0
            if args.command == "dev20":
                artifact = run_dev20(
                    call=call,
                    out_path=RUNS / f"dev20-{date}.json",
                    backend_url=args.base_url,
                    collection=collection,
                    date=date,
                )
                print(
                    f"{SCRIPT}: dev20 n={artifact['n_items']} "
                    f"scored={artifact['n_scored']} failed={artifact['n_failed']} "
                    f"llm_tokens={artifact['llm_tokens_total']}"
                )
                return 0
            if args.command == "latency":
                artifact = run_latency(
                    call=call,
                    out_path=RUNS / (
                        f"week4-latency-{args.tag}-{date}.json" if args.tag
                        else f"week4-latency-{date}.json"
                    ),
                    backend_url=args.base_url,
                    collection=collection,
                    date=date,
                )
                print(
                    f"{SCRIPT}: latency n={artifact['n_requests']} "
                    f"usable={artifact['n_usable']} failed={artifact['n_failed']} "
                    f"degraded={artifact['n_degraded']} "
                    f"slow={artifact['slow_ids'] or 'none'}"
                )
                return 1 if artifact["slow_ids"] else 0
        raise _CliError("invalid_input", f"unknown command {args.command!r}")
    except _CliError as exc:
        print(f"{SCRIPT}: {exc.code}: {exc}", file=sys.stderr)
        return exc.exit_code
    except Exception as exc:  # noqa: BLE001 - one line and a stable exit code
        print(f"{SCRIPT}: error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 4


if __name__ == "__main__":
    sys.exit(main())
