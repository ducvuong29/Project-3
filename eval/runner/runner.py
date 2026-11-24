#!/usr/bin/env python3
"""Run a frozen eval tier through ``POST /v1/ask`` and record it (Story 4.1).

    python eval/runner/runner.py run --tier dev --rung V3 --corpus-version <frozen name>
    python eval/runner/runner.py run --tier dev --rung V3 --corpus-version <name> --resume <run_id>
    python eval/runner/runner.py run-test --tier dev|test --corpus-version <name> [--dry-run] [--resume]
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
import time
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable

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
TRANSIENT_RETRIES = 3  # extra attempts per item after a timeout, dropped connection, 429 or 5xx
BACKOFF_BASE = 2.0  # seconds; the delay doubles per retry
BACKOFF_CAP = 30.0
# Cache producers first: B_prompt fills generation (V6 reuses it), V6_shadow adds the checker,
# V3 fills retrieval for B_thr, then V0, V5a, V5b, B0.
TEST_CONFIGS = ("B_prompt", "V6", "V6_shadow", "V3", "B_thr", "V0", "V5a", "V5b", "B0")


def make_run_id(tier: str, rung: str, now: datetime | None = None) -> str:
    stamp = (now or datetime.now(timezone.utc)).strftime("%Y%m%dT%H%M%SZ")
    return f"{tier}-{rung}-{stamp}-{secrets.token_hex(4)}"


def _fail(message: str) -> None:
    print(f"runner: {' '.join(message.split())}", file=sys.stderr)


def _sleep(seconds: float) -> None:
    time.sleep(seconds)


def _backoff(attempt: int) -> float:
    return min(BACKOFF_BASE * 2**attempt, BACKOFF_CAP)


def _ask_item(client: httpx.Client, body: dict, tokens: auth.StaticToken | auth.SupabaseSession, key: str) -> list:
    """One item: a 401 forces one token refresh; a timeout, dropped connection, 429 or 5xx retries
    up to TRANSIENT_RETRIES times with exponential backoff."""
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
            delay = _backoff(attempt)
            print(f"runner: retrying in {delay:g}s after {exc}", file=sys.stderr)
            _sleep(delay)
    raise AssertionError("unreachable")


class ResumeMismatch(Exception):
    """The server's config_hash differs from the one stored when the run started."""


def execute(
    plan: Plan, run_id: str, store: Store, client: httpx.Client,
    tokens: auth.StaticToken | auth.SupabaseSession, key: str,
    *, total: int | None = None, config_hash: str | None = None, resuming: bool = False,
) -> tuple[str, str | None]:
    """Send every item; return (status, failure message). Each result row commits on its own.

    ``plan`` holds only the items still to run; ``total`` is the full plan size and ``config_hash``
    the one stored by an earlier attempt of a resumed run.
    """
    total = len(plan.items) if total is None else total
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
                if resuming:
                    raise ResumeMismatch(f"config_hash changed since the run started, at {item.question_id}")
                raise RunAborted(f"config_hash changed mid-run at {item.question_id}")
            store.insert_result(
                run_id,
                {"question_id": item.question_id, "record": record, **result_columns(record, item.stop_after)},
            )
    except ResumeMismatch as exc:
        failure = f"{errors.RESUME_MISMATCH}: {exc}"
    except EventContractError as exc:
        failure = f"{errors.RUN_FAILED}: EventContractError {exc}"
    except RunAborted as exc:
        failure = f"{errors.RUN_FAILED}: {exc}"
    except Exception as exc:  # DB or unexpected: still close the run row
        failure = f"{errors.RUN_FAILED}: {type(exc).__name__} at {current}"
    done = len(store.results(run_id))
    status = "completed" if failure is None and done == total else "failed"
    if status == "failed" and failure is None:
        failure = f"{errors.RUN_FAILED}: {done} of {total} results stored"
    return status, failure


def _plan_source_items(questions_dir: Path, plan: Plan) -> list[dict]:
    ids = {i.question_id for i in plan.items}
    name = "test.json" if plan.tier == "test" else "dev.json"
    return [i for i in load_json(questions_dir / name) if i["id"] in ids]


@dataclass(frozen=True)
class Prepared:
    """Everything the gates produced for one config; nothing has been sent or written yet."""

    plan: Plan
    corpus_version: str
    fingerprint: str
    freeze: gate.FreezeInfo
    question_set: str
    frozen_files: dict[str, str]
    scope: str
    resume_row: dict | None = None


def _check_resume(row: dict | None, run_id: str, args: argparse.Namespace, current: dict[str, Any]) -> dict:
    if row is None:
        raise GateError(errors.RESUME_MISMATCH, f"unknown run_id {run_id}")
    for field, want in (("tier", args.tier), ("rung", args.rung), ("corpus_version", args.corpus_version)):
        if row[field] != want:
            raise GateError(errors.RESUME_MISMATCH, f"{run_id} has {field}={row[field]!r}, not {want!r}")
    if row["status"] == "completed":
        code = errors.TEST_ALREADY_RUN if row["tier"] == "test" else errors.RESUME_MISMATCH
        raise GateError(code, f"{run_id} is already completed")
    drift = [f for f, now in current.items() if row[f] != now]
    if drift:
        raise GateError(errors.RESUME_MISMATCH, f"{run_id} differs from the current state in: {', '.join(drift)}")
    return row


def prepare(
    args: argparse.Namespace, *, store: Store, repo_root: Path = REPO_ROOT, runs_dir: Path = RUNS_DIR,
    manifest_path: Path | None = None, check_split: bool = True,
) -> Prepared:
    """Run every gate for one config (raises ``GateError``); sends and writes nothing."""
    stop_after = getattr(args, "stop_after", None)
    resume_id = getattr(args, "resume", None)
    retrieval_only = args.retrieval_only or args.tier == "retrieval_gate" or bool(stop_after)
    gate.check_rung(args.rung, retrieval_only=retrieval_only)
    corpus_version = gate.check_corpus_flag(args.corpus_version)
    scope = gate.check_scope(args.scope, retrieval_only=retrieval_only, sm2_override=args.sm2_override)
    freeze, question_set = gate.source_gate(repo_root, args.tier)
    frozen_files = gate.frozen_files_sha256(repo_root)
    questions_dir = repo_root / "work" / gate.QUESTIONS_REL
    plan = build_plan(
        args.tier, questions_dir=questions_dir, rung=args.rung, corpus_version=corpus_version,
        retrieval_only=retrieval_only, sm2_override=args.sm2_override,
        stage_cache=args.stage_cache, stop_after=stop_after,
    )
    manifest = gate.load_manifest(manifest_path) if manifest_path else None
    rows = store.corpus_rows(corpus_version)
    if args.tier == "test":
        if check_split:
            gate.split_gate(repo_root)
        if manifest is None:
            raise GateError(errors.CORPUS_NOT_FROZEN, "the corpus manifest is required to check the member count")
        fingerprint = gate.corpus_gate(corpus_version, rows, store.member_count(corpus_version), len(manifest))
        gate.once_only_gate(args.rung, corpus_version, store.test_runs(args.rung, corpus_version), runs_dir,
                            resuming=bool(resume_id))
    gate.validate_items(_plan_source_items(questions_dir, plan), manifest=manifest)
    if args.tier != "test":
        fingerprint = gate.corpus_fingerprint(corpus_version, rows)
    resume_row = None
    if resume_id:
        current = {"git_commit": gate.head_commit(repo_root), "question_set_sha256": question_set,
                   "corpus_fingerprint": fingerprint, "scope": scope, "sm2_override": plan.sm2_override}
        resume_row = _check_resume(store.get_run(resume_id), resume_id, args, current)
    return Prepared(plan, corpus_version, fingerprint, freeze, question_set, frozen_files, scope, resume_row)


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
    check_split: bool = True,
) -> int:
    try:
        prepared = prepare(args, store=store, repo_root=repo_root, runs_dir=runs_dir,
                           manifest_path=manifest_path, check_split=check_split)
    except GateError as exc:
        _fail(str(exc))
        return exc.exit_code
    missing = [n for n in ENV_NAMES if not environ.get(n)]
    if not auth.credentials_available(environ):
        missing.insert(0, auth.auth_names_missing())
    if missing:
        _fail("missing environment variable(s): " + ", ".join(missing))
        return errors.EXIT_USAGE

    plan = prepared.plan
    start = now or datetime.now(timezone.utc)
    price_tier = cost.run_tier(start)
    if args.tier == "test" and price_tier == "peak":
        _fail(f"{errors.PEAK_HOURS}: {args.rung} would start in the DeepSeek peak window "
              f"({start.strftime('%a %H:%M')} UTC); rerun with --resume outside it")
        return 1
    cost.peak_warning(start)
    row = prepared.resume_row
    total = len(plan.items)
    if row is None:
        run_id = make_run_id(args.tier, args.rung, start)
        store.insert_run({
            "run_id": run_id, "tier": plan.tier, "rung": plan.rung, "config_hash": "",
            "git_commit": gate.head_commit(repo_root), "corpus_version": prepared.corpus_version,
            "corpus_fingerprint": prepared.fingerprint, "question_set_sha256": prepared.question_set,
            "freeze_tag": prepared.freeze.tag, "freeze_manifest_sha256": prepared.freeze.manifest_sha256,
            "frozen_files_sha256": prepared.frozen_files, "price_tier": price_tier, "run_date": start,
            "scope": prepared.scope, "sm2_override": plan.sm2_override, "status": "running",
        })
        known_hash = None
    else:
        run_id = row["run_id"]
        stored = {r["question_id"] for r in store.results(run_id)}
        plan = replace(plan, items=tuple(i for i in plan.items if i.question_id not in stored))
        known_hash = row["config_hash"] or None
        price_tier = row.get("price_tier") or price_tier  # priced at the tier the run started in
        store.reopen_run(run_id)
    try:
        return _execute_and_close(
            plan, run_id, store, client, args.base_url, environ, runs_dir, price_tier,
            total=total, config_hash=known_hash, resuming=row is not None,
        )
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
    *, total: int, config_hash: str | None, resuming: bool,
) -> int:
    owns_client = client is None
    client = client or httpx.Client(base_url=base_url, timeout=httpx.Timeout(300.0, connect=10.0))
    try:
        tokens = auth.token_source(environ)
        status, failure = execute(
            plan, run_id, store, client, tokens, environ["EVAL_KEY"],
            total=total, config_hash=config_hash, resuming=resuming,
        )
    finally:
        if owns_client:
            client.close()
    # Cost and cache hits come from every stored row, so a resumed run totals all attempts.
    run_cost, hits = cost.aggregate((r["record"] for r in store.results(run_id)), tier=price_tier)
    store.finish_run(run_id, status, run_cost, hits)
    runs_dir.mkdir(parents=True, exist_ok=True)
    artifact = runs_dir / f"{run_id}.json"
    artifact.write_bytes(render_artifact(store.get_run(run_id), store.results(run_id)))
    if failure:
        _fail(failure)
        return 1
    print(f"runner: {run_id} {status} results={total} price_tier={price_tier} artifact={artifact.name}")
    return 0


def _config_args(args: argparse.Namespace, rung: str, resume: str | None = None) -> argparse.Namespace:
    """The fixed run-test shape: all items, Civil-Family LLM slice + unanswerable override, stage cache on."""
    return argparse.Namespace(
        tier=args.tier, rung=rung, corpus_version=args.corpus_version, retrieval_only=False,
        sm2_override=True, scope=gate.CIVIL_FAMILY, stage_cache=True, stop_after=None,
        base_url=args.base_url, resume=resume,
    )


def _check_completed(done: dict, corpus_version: str, store: Store, repo_root: Path) -> None:
    """A skipped (completed) config must have run on the current commit, question set and corpus."""
    current = {
        "git_commit": gate.head_commit(repo_root),
        "question_set_sha256": gate.question_set_sha256(repo_root),
        "corpus_fingerprint": gate.corpus_fingerprint(corpus_version, store.corpus_rows(corpus_version)),
    }
    drift = [f for f, now in current.items() if done[f] != now]
    if drift:
        raise GateError(errors.RESUME_MISMATCH,
                        f"completed run {done['run_id']} differs from the current state in: {', '.join(drift)}")


def run_test(
    args: argparse.Namespace,
    *,
    environ: dict[str, str],
    store: Store,
    client: httpx.Client | None = None,
    repo_root: Path = REPO_ROOT,
    runs_dir: Path = RUNS_DIR,
    manifest_path: Path | None = None,
    clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
) -> int:
    """All 9 configs: every gate for every config first, then the runs in cache-dependency order.

    ``--resume`` continues an earlier invocation: completed configs are skipped, an unfinished one
    is resumed under its own run_id, the rest start fresh. Without it, any existing Test row refuses.
    """
    if args.resume and args.tier != "test":
        _fail("--resume applies to run-test --tier test only; resume a single Dev run with 'run --resume <run_id>'")
        return errors.EXIT_USAGE
    action: dict[str, tuple[str, str | None]] = {}  # rung -> (fresh | resume | skip, run_id)
    try:
        if args.tier == "test":
            gate.split_gate(repo_root)
        for rung in TEST_CONFIGS:
            resume_id = None
            if args.resume:
                existing = store.test_runs(rung, args.corpus_version) if args.tier == "test" else []
                done = [r for r in existing if r["status"] == "completed"]
                if done:
                    _check_completed(done[0], args.corpus_version, store, repo_root)
                    action[rung] = ("skip", None)
                    print(f"runner: plan {rung:<11} completed, skipped")
                    continue
                if existing:
                    resume_id = existing[0]["run_id"]
            prepared = prepare(_config_args(args, rung, resume_id), store=store, repo_root=repo_root,
                               runs_dir=runs_dir, manifest_path=manifest_path, check_split=False)
            action[rung] = ("resume" if resume_id else "fresh", resume_id)
            print(f"runner: plan {rung:<11} total={len(prepared.plan.items)} llm={len(prepared.plan.llm_ids)} "
                  f"{action[rung][0]}" + (f" {resume_id}" if resume_id else ""))
    except GateError as exc:
        _fail(str(exc))
        return exc.exit_code
    if args.dry_run:
        print(f"runner: dry run, {len(TEST_CONFIGS)} config(s) gated, no request sent")
        return 0
    for rung in TEST_CONFIGS:
        kind, resume_id = action[rung]
        if kind == "skip":
            continue
        code = run(_config_args(args, rung, resume_id), environ=environ, store=store, client=client,
                   repo_root=repo_root, runs_dir=runs_dir, manifest_path=manifest_path, now=clock(),
                   check_split=False)
        if code != 0:
            return code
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
    r.add_argument("--resume", metavar="RUN_ID",
                   help="continue an unfinished run under the same run_id, skipping stored questions")
    t = sub.add_parser("run-test", help="all 9 configs, gated first, in cache-dependency order")
    t.add_argument("--tier", choices=("dev", "test"), required=True)
    t.add_argument("--corpus-version")
    t.add_argument("--dry-run", action="store_true", help="run the gates and print the plan; send nothing")
    t.add_argument("--resume", action="store_true",
                   help="skip completed configs, resume unfinished ones, start the rest (test tier)")
    t.add_argument("--base-url", default="http://127.0.0.1:8000")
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
        manifest = REPO_ROOT / "work" / "corpus" / "manifest.csv"
        if args.command == "run-test":
            return run_test(args, environ=dict(os.environ), store=store, manifest_path=manifest)
        return run(args, environ=dict(os.environ), store=store, manifest_path=manifest)
    finally:
        store.close()


if __name__ == "__main__":
    sys.exit(main())
