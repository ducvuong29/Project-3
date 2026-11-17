#!/usr/bin/env python3
"""Cold-start probes against a scaled-to-zero service (Story 4.3).

    python eval/latency.py --arm V5b --corpus-version <frozen name> [--repeats 3] [--wait-seconds 1200]

Each probe sleeps ``--wait-seconds`` (long enough for Cloud Run to scale to zero: pause the
Cloud Scheduler keep-alive ping first), then sends one full-pipeline request and records the
client-side time to the first ``status`` event, the wall time and the server timings. The
result is written to ``eval/runs/cold-start-<arm>-<UTC start>.json`` and is reported apart
from the warm p50/p90/p95 of ``eval/cost_latency.py``; it is never mixed into them.
``--stage-cache true`` exits 1 with ``latency_requires_cache_off``.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Mapping

EVAL_ROOT = Path(__file__).resolve().parent
if str(EVAL_ROOT) not in sys.path:
    sys.path.insert(0, str(EVAL_ROOT))

import httpx
from ask_client import stream_ask
from cost_latency import (
    FIXTURE,
    add_common_args,
    build_body,
    default_client,
    refuse_cache,
    stamp,
    write_artifact,
)
from runner import cost as run_cost
from runner import errors, gate
from runner.errors import GateError
from week4_checkpoint import (
    DEV_QUESTIONS,
    RUNS,
    TIMING_KEYS,
    _enum_value,
    _failure_reason,
    _first_event,
    _fixture_items,
    nearest_rank,
)
from prices import load_prices

SCRIPT = "latency"
DEFAULT_WAIT_SECONDS = 1200.0


def _summary(values: list[float]) -> dict:
    return {
        "values": values,
        "min": min(values) if values else None,
        "median": nearest_rank(values, 0.50),
        "max": max(values) if values else None,
    }


def probe(call, body: dict, *, clock: Callable[[], float]) -> dict:
    """One cold request: client first-status time, wall time, server timings."""
    began = clock()
    outcome = call(body)
    wall_ms = round((clock() - began) * 1000, 3)
    reason = _failure_reason(outcome)
    final = _first_event(outcome, "final")
    if reason is None and outcome.first_status_s is None:
        reason = "no status event"
    timings = None
    if final is not None and reason is None:
        timings = {key: getattr(final.usage.timings_ms, key) for key in TIMING_KEYS}
    return {
        "error": reason,
        "degraded": bool(final.degraded) if final is not None else False,
        "answer_status": _enum_value(final.answer_status) if final is not None else None,
        "first_status_ms": None if outcome.first_status_s is None else round(outcome.first_status_s * 1000, 3),
        "wall_ms": wall_ms,
        "timings_ms": timings,
    }


def main(
    argv: list[str] | None = None,
    *,
    client_factory: Callable[[str], httpx.Client] | None = None,
    environ: Mapping[str, str] | None = None,
    now: Callable[[], datetime] | None = None,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
    runs_dir: Path = RUNS,
    fixture_path: Path = FIXTURE,
    dev_path: Path = DEV_QUESTIONS,
) -> int:
    parser = argparse.ArgumentParser(prog=SCRIPT, description=__doc__.splitlines()[0])
    add_common_args(parser)
    parser.add_argument("--repeats", type=int, default=3, help="number of cold probes")
    parser.add_argument("--wait-seconds", type=float, default=DEFAULT_WAIT_SECONDS,
                        help="idle time before each probe so the service can scale to zero")
    args = parser.parse_args(argv)
    if refuse_cache(args.stage_cache):
        return 1
    if args.repeats < 1 or args.wait_seconds < 0:
        print(f"{SCRIPT}: invalid_input: --repeats must be >= 1 and --wait-seconds >= 0", file=sys.stderr)
        return errors.EXIT_USAGE
    env = os.environ if environ is None else environ
    try:
        gate.check_rung(args.arm, retrieval_only=False)
        corpus_version = gate.check_corpus_flag(args.corpus_version)
    except GateError as exc:
        print(f"{SCRIPT}: {exc.code}: {exc.message}", file=sys.stderr)
        return exc.exit_code
    jwt, eval_key = args.jwt or env.get("EVAL_JWT"), args.eval_key or env.get("EVAL_KEY")
    if not jwt or not eval_key:
        print(f"{SCRIPT}: invalid_input: EVAL_JWT and EVAL_KEY (or --jwt and --eval-key) are required",
              file=sys.stderr)
        return errors.EXIT_USAGE

    item = _fixture_items(fixture_path, dev_path)[0]
    body = build_body(item, args.arm, corpus_version)
    prices = load_prices()
    started = (now or (lambda: datetime.now(timezone.utc)))()
    probes = []
    with (client_factory or default_client)(args.base_url) as client:
        def call(request_body: dict):
            return stream_ask(client, request_body, jwt=jwt, eval_key=eval_key)

        for _ in range(args.repeats):
            sleep(args.wait_seconds)
            moment = (now or (lambda: datetime.now(timezone.utc)))()
            run_cost.peak_warning(moment, prices=prices)
            result = probe(call, body, clock=clock)
            probes.append({
                "started_at_utc": moment.astimezone(timezone.utc).isoformat(),
                "peak": run_cost.run_tier(moment, prices=prices) == "peak",
                **result,
            })
    usable = [p for p in probes if p["error"] is None]
    artifact = {
        "script": SCRIPT,
        "arm": args.arm,
        "corpus_version": corpus_version,
        "item_id": item["id"],
        "backend_url": args.base_url,
        "stage_cache": False,
        "started_at_utc": started.astimezone(timezone.utc).isoformat(),
        "wait_seconds": args.wait_seconds,
        "repeats": args.repeats,
        "cold_start": True,
        "excluded_from_percentiles": True,
        "n_probes": len(probes),
        "n_ok": len(usable),
        "first_status_ms": _summary([p["first_status_ms"] for p in usable]),
        "wall_ms": _summary([p["wall_ms"] for p in usable]),
        "probes": probes,
    }
    path = runs_dir / f"cold-start-{args.arm}-{stamp(started)}.json"
    write_artifact(path, artifact)
    print(f"{SCRIPT}: {args.arm} probes={len(probes)} ok={len(usable)} "
          f"first_status_ms={artifact['first_status_ms']['values']} artifact={path.name}")
    return 0 if usable else 1


if __name__ == "__main__":
    sys.exit(main())
