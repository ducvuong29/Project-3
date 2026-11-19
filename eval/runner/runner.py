#!/usr/bin/env python3
"""Run a frozen eval tier through ``POST /v1/ask`` and record it (Story 4.1).

    python eval/runner/runner.py run --tier dev --rung V3 --corpus-version <frozen name>
    python eval/runner/runner.py replay <run_id>

Credentials come from the environment only: ``EVAL_KEY``, ``DATABASE_URL`` and either ``EVAL_JWT``
or ``EVAL_EMAIL`` + ``EVAL_PASSWORD`` + ``SUPABASE_URL`` + ``SUPABASE_ANON_KEY`` (logs in and refreshes).
Exit codes: 0 success, 1 a gate refused or the run failed, 2 bad usage or environment.
"""

from __future__ import annotations

import argparse
import os
import secrets
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

if __name__ == "__main__":  # script run: make the ``runner`` package win over this file
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx

from runner import auth, cost, errors, gate
from runner.client import Transient, Unauthorized, ask
from runner.errors import EventContractError, GateError, RunAborted
from runner.plan import TIERS, Plan, build_plan, load_json
from runner.record import build_record, result_columns
from runner.store import PgStore, Store, render_artifact

REPO_ROOT = gate.REPO_ROOT
RUNS_DIR = REPO_ROOT / "eval" / "runs"
ENV_NAMES = ("EVAL_KEY", "DATABASE_URL")
TRANSIENT_RETRIES = 2  # extra attempts per item after a timeout or dropped connection


def make_run_id(tier: str, rung: str, now: datetime | None = None) -> str:
    stamp = (now or datetime.now(timezone.utc)).strftime("%Y%m%dT%H%M%SZ")
    return f"{tier}-{rung}-{stamp}-{secrets.token_hex(4)}"


def _fail(message: str) -> None:
    print(f"runner: {' '.join(message.split())}", file=sys.stderr)


def _ask_item(client: httpx.Client, body: dict, tokens: auth.StaticToken | auth.SupabaseSession, key: str) -> list:
    """One item: a 401 forces one token refresh; a timeout/dropped connection retries up to TRANSIENT_RETRIES."""
    for attempt in range(TRANSIENT_RETRIES + 1):
        try:
            try:
                return ask(client, body, jwt=tokens.token(), eval_key=key)
            except Unauthorized:
                if not tokens.refreshable:
                    raise
                return ask(client, body, jwt=tokens.force_refresh(), eval_key=key)  # one refresh only
        except Transient as exc:
            if attempt == TRANSIENT_RETRIES:
                raise
            print(f"runner: retrying after {exc}", file=sys.stderr)
    raise AssertionError("unreachable")


def execute(
    plan: Plan, run_id: str, store: Store, client: httpx.Client,
    tokens: auth.StaticToken | auth.SupabaseSession, key: str
) -> tuple[str, str | None]:
    """Send every item; return (status, failure message). Each result row commits on its own."""
    config_hash: str | None = None
    failure: str | None = None
    current = ""
    try:
        for item in plan.items:
            current = item.question_id
            events = _ask_item(client, item.body, tokens, key)
            record = build_record(events, history_sent=item.history_sent, history_missing=item.history_missing)
            seen = record["meta"]["config_hash"]
            if config_hash is None:
                config_hash = seen
                store.set_config_hash(run_id, seen)
            elif seen != config_hash:
                raise RunAborted(f"config_hash changed mid-run at {item.question_id}")
            store.insert_result(
                run_id,
                {"question_id": item.question_id, "record": record, **result_columns(record, item.stop_after)},
            )
    except EventContractError as exc:
        failure = f"{errors.RUN_FAILED}: EventContractError {exc}"
    except RunAborted as exc:
        failure = f"{errors.RUN_FAILED}: {exc}"
    except Exception as exc:  # DB or unexpected: still close the run row
        failure = f"{errors.RUN_FAILED}: {type(exc).__name__} at {current}"
    done = len(store.results(run_id))
    status = "completed" if failure is None and done == len(plan.items) else "failed"
    if status == "failed" and failure is None:
        failure = f"{errors.RUN_FAILED}: {done} of {len(plan.items)} results stored"
    return status, failure


def _plan_source_items(questions_dir: Path, plan: Plan) -> list[dict]:
    ids = {i.question_id for i in plan.items}
    name = "test.json" if plan.tier == "test" else "dev.json"
    return [i for i in load_json(questions_dir / name) if i["id"] in ids]


def run(
    args: argparse.Namespace,
    *,
    environ: dict[str, str],
    store: Store,
    client: httpx.Client | None = None,
    repo_root: Path = REPO_ROOT,
    runs_dir: Path = RUNS_DIR,
    manifest_path: Path | None = None,
    now: datetime | None = None,
) -> int:
    try:
        stop_after = getattr(args, "stop_after", None)
        retrieval_only = args.retrieval_only or args.tier == "retrieval_gate" or bool(stop_after)
        gate.check_rung(args.rung, retrieval_only=retrieval_only)
        corpus_version = gate.check_corpus_flag(args.corpus_version)
        scope = gate.check_scope(args.scope, retrieval_only=retrieval_only, sm2_override=args.sm2_override)
        freeze, question_set = gate.source_gate(repo_root, args.tier)
        questions_dir = repo_root / "work" / gate.QUESTIONS_REL
        plan = build_plan(
            args.tier, questions_dir=questions_dir, rung=args.rung, corpus_version=corpus_version,
            retrieval_only=retrieval_only, sm2_override=args.sm2_override,
            stage_cache=args.stage_cache, stop_after=stop_after,
        )
        manifest = gate.load_manifest(manifest_path) if manifest_path else None
        gate.validate_items(_plan_source_items(questions_dir, plan), manifest=manifest)
        fingerprint = gate.corpus_fingerprint(corpus_version, store.corpus_rows(corpus_version))
    except GateError as exc:
        _fail(str(exc))
        return exc.exit_code
    missing = [n for n in ENV_NAMES if not environ.get(n)]
    if not auth.credentials_available(environ):
        missing.insert(0, auth.auth_names_missing())
    if missing:
        _fail("missing environment variable(s): " + ", ".join(missing))
        return errors.EXIT_USAGE

    start = now or datetime.now(timezone.utc)
    cost.peak_warning(start)
    price_tier = cost.run_tier(start)
    run_id = make_run_id(args.tier, args.rung, start)
    store.insert_run({
        "run_id": run_id, "tier": plan.tier, "rung": plan.rung, "config_hash": "",
        "git_commit": gate.head_commit(repo_root), "corpus_version": corpus_version,
        "corpus_fingerprint": fingerprint, "question_set_sha256": question_set,
        "freeze_tag": freeze.tag, "freeze_manifest_sha256": freeze.manifest_sha256,
        "scope": scope, "sm2_override": plan.sm2_override, "status": "running",
    })
    try:
        return _execute_and_close(plan, run_id, store, client, args.base_url, environ, runs_dir, price_tier)
    except BaseException:
        # Interrupt, or a failure after the run row exists: never leave it 'running'.
        try:
            store.finish_run(run_id, "failed", Decimal(0), {})
        except Exception:
            pass
        raise


def _execute_and_close(
    plan: Plan, run_id: str, store: Store, client: httpx.Client | None, base_url: str,
    environ: dict[str, str], runs_dir: Path, price_tier: str,
) -> int:
    owns_client = client is None
    client = client or httpx.Client(base_url=base_url, timeout=httpx.Timeout(300.0, connect=10.0))
    try:
        tokens = auth.token_source(environ)
        status, failure = execute(plan, run_id, store, client, tokens, environ["EVAL_KEY"])
    finally:
        if owns_client:
            client.close()
    total, hits = cost.aggregate((r["record"] for r in store.results(run_id)), tier=price_tier)
    store.finish_run(run_id, status, total, hits)
    runs_dir.mkdir(parents=True, exist_ok=True)
    artifact = runs_dir / f"{run_id}.json"
    artifact.write_bytes(render_artifact(store.get_run(run_id), store.results(run_id)))
    if failure:
        _fail(failure)
        return 1
    print(f"runner: {run_id} {status} results={len(plan.items)} artifact={artifact.name}")
    return 0


def replay(run_id: str, *, store: Store, runs_dir: Path = RUNS_DIR) -> int:
    run_row = store.get_run(run_id)
    if run_row is None:
        _fail(f"unknown run_id {run_id}")
        return errors.EXIT_USAGE
    path = runs_dir / f"{run_id}.json"
    rendered = render_artifact(run_row, store.results(run_id))
    if not path.is_file() or path.read_bytes() != rendered:
        _fail(f"replay mismatch: {path.name} differs from the stored rows")
        return 1
    print(f"runner: replay {run_id} byte-identical")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    r = sub.add_parser("run")
    r.add_argument("--tier", choices=TIERS, required=True)
    r.add_argument("--rung", required=True)
    r.add_argument("--corpus-version")
    r.add_argument("--retrieval-only", action="store_true")
    r.add_argument("--sm2-override", action="store_true")
    r.add_argument("--scope", choices=("civil_family", "all"), default="civil_family")
    r.add_argument("--stage-cache", action="store_true",
                   help="reuse and fill the eval stage cache (default off; never for latency runs)")
    r.add_argument("--stop-after", choices=("rerank",),
                   help="retrieval-only run cut after rerank, recording the gate score (threshold tuning)")
    r.add_argument("--base-url", default="http://127.0.0.1:8000")
    p = sub.add_parser("replay")
    p.add_argument("run_id")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    dsn = os.environ.get("DATABASE_URL")
    if not dsn:
        _fail("missing environment variable(s): DATABASE_URL")
        return errors.EXIT_USAGE
    store = PgStore(dsn)
    try:
        if args.command == "replay":
            return replay(args.run_id, store=store)
        return run(args, environ=dict(os.environ), store=store,
                   manifest_path=REPO_ROOT / "work" / "corpus" / "manifest.csv")
    finally:
        store.close()


if __name__ == "__main__":
    sys.exit(main())
