#!/usr/bin/env python3
"""Per-arm latency percentiles and per-request cost over sequential requests (Story 4.3).

    python eval/cost_latency.py --arm V5b --corpus-version <frozen name> [--n 30]

Runs N >= 30 full-pipeline requests one after another against the deployed backend, one
warm-up first (excluded), and writes ``eval/runs/cost-latency-<arm>-<UTC start>.json`` with
nearest-rank p50/p90/p95 per stage timing, per-request cost and the UTC start time with a
peak-hours flag. Failed and degraded requests are counted but excluded from the percentiles;
cold start is measured apart by ``eval/latency.py``. The stage cache is always off:
``--stage-cache true`` exits 1 with ``latency_requires_cache_off``.

Credentials come from the environment: ``EVAL_JWT`` and ``EVAL_KEY`` (or ``--jwt`` and
``--eval-key``). Exit codes: 0 done, 1 a gate refused or no request was usable, 2 bad usage.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping

EVAL_ROOT = Path(__file__).resolve().parent
for _path in (EVAL_ROOT, EVAL_ROOT / "tools", EVAL_ROOT.parent / "api"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import httpx
from ask_client import AskOutcome, stream_ask
from prices import cost_usd, load_model_ids, load_prices, total_cost
from runner import cost as run_cost
from runner import errors, gate
from runner.errors import GateError
from week4_checkpoint import (
    DEV_QUESTIONS,
    FIXTURES,
    PERCENTILE_METHOD,
    RUNS,
    TIMING_KEYS,
    LatencySample,
    _enum_value,
    _failure_reason,
    _first_event,
    _fixture_items,
    aggregate_latency,
    nearest_rank,
)

SCRIPT = "cost_latency"
MIN_REQUESTS = 30
FIXTURE = FIXTURES / "latency30.json"
PERCENTILES = (("p50_ms", 0.50), ("p90_ms", 0.90), ("p95_ms", 0.95))


def stamp(moment: datetime) -> str:
    return moment.strftime("%Y%m%dT%H%M%SZ")


def build_body(item: Mapping[str, Any], arm: str, corpus_version: str) -> dict[str, Any]:
    """A full-pipeline request with the cache off; ``debug`` is off so the legs never run."""
    body: dict[str, Any] = {
        "question": item["question"],
        "rung": arm,
        "corpus_version": corpus_version,
        "debug": False,
        "stage_cache": False,
        "question_id": item["id"],
    }
    if item.get("question_date"):
        body["question_date"] = item["question_date"]
    return body


def add_common_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--arm", required=True, help="a rung preset name, e.g. V3, V5b, B0, B_thr")
    parser.add_argument("--corpus-version", help="a frozen corpus version name")
    parser.add_argument("--stage-cache", choices=("true", "false"), default="false",
                        help="must stay false: latency is measured with the cache off")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--jwt", help="Supabase user JWT (default: EVAL_JWT)")
    parser.add_argument("--eval-key", help="X-Eval-Key value (default: EVAL_KEY)")


def refuse_cache(stage_cache: str) -> bool:
    """Print ``latency_requires_cache_off`` and return True when the cache was requested."""
    if stage_cache == "true":
        print(f"{SCRIPT}: {errors.LATENCY_REQUIRES_CACHE_OFF}: latency is measured with stage_cache=false",
              file=sys.stderr)
        return True
    return False


def default_client(base_url: str) -> httpx.Client:
    return httpx.Client(base_url=base_url, timeout=httpx.Timeout(300.0, connect=10.0))


def _stats(values: list[float]) -> dict[str, Any]:
    return {"n": len(values), **{name: nearest_rank(values, p) for name, p in PERCENTILES}}


def _ms(seconds: float | None) -> float | None:
    return None if seconds is None else round(seconds * 1000, 3)


def summarize(
    outcome: AskOutcome, item_id: str, prices: dict, tier: str, models: dict
) -> tuple[LatencySample, dict]:
    """One request: the latency sample plus the per-request record (with its cost)."""
    reason = _failure_reason(outcome)
    final = _first_event(outcome, "final")
    if reason is None and outcome.first_status_s is None:
        reason = "no status event"
    degraded, answer_status, timings, cost = False, None, None, None
    if final is not None and reason is None:
        degraded = bool(final.degraded)
        answer_status = _enum_value(final.answer_status)
        timings = {key: getattr(final.usage.timings_ms, key) for key in TIMING_KEYS}
        breakdown = cost_usd(dict(final.usage.tokens), prices, tier, models)
        cost = {"total_usd": round(total_cost(breakdown), 6),
                "stages_usd": {stage: round(usd, 6) for stage, usd in breakdown.items()}}
    sample = LatencySample(id=item_id, first_status_s=outcome.first_status_s, timings_ms=timings,
                           degraded=degraded, error=reason)
    record = {
        "id": item_id, "error": reason, "degraded": degraded, "answer_status": answer_status,
        "first_status_ms": _ms(outcome.first_status_s), "cost": cost,
    }
    return sample, record


def run_arm(
    *,
    call: Callable[[dict], AskOutcome],
    arm: str,
    corpus_version: str,
    items: list[dict],
    n: int,
    started: datetime,
    base_url: str,
    prices: dict,
    models: dict,
) -> dict:
    tier = run_cost.run_tier(started, prices=prices)
    plan = [items[index % len(items)] for index in range(n)]
    warm_up = call(build_body(plan[0], arm, corpus_version))
    outcomes = [warm_up]
    samples: list[LatencySample] = []
    requests: list[dict] = []
    for item in plan:
        outcome = call(build_body(item, arm, corpus_version))
        outcomes.append(outcome)
        sample, record = summarize(outcome, item["id"], prices, tier, models)
        samples.append(sample)
        requests.append(record)

    usable = [s for s in samples if s.error is None and not s.degraded and s.timings_ms is not None]
    counts = aggregate_latency(samples)
    timings = {
        key: _stats([int(s.timings_ms[key]) for s in usable if s.timings_ms.get(key) is not None])
        for key in TIMING_KEYS
    }
    client_first = [round(s.first_status_s * 1000, 3) for s in usable if s.first_status_s is not None]
    paid = [r["cost"]["total_usd"] for r in requests if r["cost"] is not None]
    usable_costs = [r["cost"]["total_usd"] for r, s in zip(requests, samples)
                    if r["cost"] is not None and s in usable]
    meta = next((e.root for o in outcomes for e in o.events if e.root.type == "meta"), None)
    return {
        "script": SCRIPT,
        "arm": arm,
        "corpus_version": corpus_version,
        "config_hash": meta.config_hash if meta is not None else None,
        "git_commit": meta.git_commit if meta is not None else None,
        "backend_url": base_url,
        "stage_cache": False,
        "started_at_utc": started.astimezone(timezone.utc).isoformat(),
        "peak": tier == "peak",
        "price_tier": tier,
        "percentile_method": PERCENTILE_METHOD,
        "n_requests": len(samples),
        "n_warmup_excluded": 1,
        "cold_start_excluded": True,
        "n_usable": counts["n_usable"],
        "n_failed": counts["n_failed"],
        "n_degraded": counts["n_degraded"],
        "timings_ms": timings,
        "client_first_status_ms": _stats(client_first),
        "cost_usd": {
            "per_request_mean": round(sum(usable_costs) / len(usable_costs), 6) if usable_costs else None,
            "usable_total": round(sum(usable_costs), 6),
            "all_requests_total": round(sum(paid), 6),
        },
        "failed": [{"id": s.id, "reason": s.error} for s in samples if s.error is not None],
        "degraded_ids": [s.id for s in samples if s.error is None and s.degraded],
        "requests": requests,
    }


def write_artifact(path: Path, artifact: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(artifact, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def _fail(code: str, message: str) -> None:
    print(f"{SCRIPT}: {code}: {message}", file=sys.stderr)


def main(
    argv: list[str] | None = None,
    *,
    client_factory: Callable[[str], httpx.Client] | None = None,
    environ: Mapping[str, str] | None = None,
    now: Callable[[], datetime] | None = None,
    runs_dir: Path = RUNS,
    fixture_path: Path = FIXTURE,
    dev_path: Path = DEV_QUESTIONS,
) -> int:
    parser = argparse.ArgumentParser(prog=SCRIPT, description=__doc__.splitlines()[0])
    add_common_args(parser)
    parser.add_argument("--n", type=int, default=MIN_REQUESTS, help=f"sequential requests, at least {MIN_REQUESTS}")
    args = parser.parse_args(argv)
    if refuse_cache(args.stage_cache):
        return 1
    if args.n < MIN_REQUESTS:
        _fail("n_below_minimum", f"--n must be at least {MIN_REQUESTS}")
        return errors.EXIT_USAGE
    env = os.environ if environ is None else environ
    try:
        gate.check_rung(args.arm, retrieval_only=False)
        corpus_version = gate.check_corpus_flag(args.corpus_version)
    except GateError as exc:
        _fail(exc.code, exc.message)
        return exc.exit_code
    jwt, eval_key = args.jwt or env.get("EVAL_JWT"), args.eval_key or env.get("EVAL_KEY")
    if not jwt or not eval_key:
        _fail("invalid_input", "EVAL_JWT and EVAL_KEY (or --jwt and --eval-key) are required")
        return errors.EXIT_USAGE

    items = _fixture_items(fixture_path, dev_path)
    prices, models = load_prices(), load_model_ids()
    started = (now or (lambda: datetime.now(timezone.utc)))()
    run_cost.peak_warning(started, prices=prices)
    with (client_factory or default_client)(args.base_url) as client:
        artifact = run_arm(
            call=lambda body: stream_ask(client, body, jwt=jwt, eval_key=eval_key),
            arm=args.arm, corpus_version=corpus_version, items=items, n=args.n,
            started=started, base_url=args.base_url, prices=prices, models=models,
        )
    path = runs_dir / f"cost-latency-{args.arm}-{stamp(started)}.json"
    write_artifact(path, artifact)
    total = artifact["timings_ms"]["total"]
    print(f"{SCRIPT}: {args.arm} n={artifact['n_requests']} usable={artifact['n_usable']} "
          f"failed={artifact['n_failed']} degraded={artifact['n_degraded']} "
          f"total p50={total['p50_ms']} p90={total['p90_ms']} p95={total['p95_ms']} ms "
          f"peak={artifact['peak']} artifact={path.name}")
    return 0 if artifact["n_usable"] else 1


if __name__ == "__main__":
    sys.exit(main())
