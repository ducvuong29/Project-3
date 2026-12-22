"""Story 4.1 against dev: eval_runs/eval_results schema, RLS, a synthetic run and replay.

No model or HTTP call: the rows are synthetic and carry the fixture record. Everything this
module inserts is removed in ``finally`` (``eval_results`` cascades from ``eval_runs``).
"""

from __future__ import annotations

import sys
import uuid
from collections.abc import Iterator
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

import psycopg
import pytest
from psycopg import errors
from psycopg.types.json import Jsonb

from conftest import DevEnv

_EVAL = Path(__file__).resolve().parents[2] / "eval"
for _p in (_EVAL, _EVAL / "tools"):
    if str(_p) not in sys.path:
        sys.path.append(str(_p))

from ask_client import parse_sse_text  # noqa: E402
from runner import runner  # noqa: E402
from runner.client import parse_frames  # noqa: E402
from runner.record import build_record, result_columns  # noqa: E402
from runner.store import PgStore, render_artifact  # noqa: E402

FIXTURE = _EVAL / "tests" / "fixtures" / "full_answer.sse"
RESULT_COUNT = 25  # enough to exercise the join and grouping; the 527-row size is not the contract


@pytest.fixture()
def conn(dev_env: DevEnv) -> Iterator[psycopg.Connection]:
    with psycopg.connect(dev_env.database_url, autocommit=True) as c:
        yield c


@pytest.fixture()
def synthetic_run(dev_env: DevEnv, conn: psycopg.Connection) -> Iterator[tuple[str, list[uuid.UUID]]]:
    """A finished dev run with RESULT_COUNT results joined to as many synthetic pipeline_log rows."""
    run_id = f"it-{uuid.uuid4().hex[:12]}"
    frames = parse_sse_text(FIXTURE.read_text(encoding="utf-8"))
    events = parse_frames(frames)
    request_ids = [uuid.uuid4() for _ in range(RESULT_COUNT)]
    store = PgStore(dev_env.database_url)
    try:
        store.insert_run({
            "run_id": run_id, "tier": "dev", "rung": "V3", "config_hash": "cfg0", "git_commit": "it0",
            "corpus_version": "it-corpus", "corpus_fingerprint": "fp", "question_set_sha256": "q" * 64,
            "scope": "civil_family", "sm2_override": False, "status": "running",
        })
        rows = []
        for n, request_id in enumerate(request_ids):
            record = build_record(events, history_sent=(), history_missing=False)
            record["request_id"] = str(request_id)
            rows.append({"question_id": f"q{n:04d}", "record": record, **result_columns(record, None)})
        store.insert_results(run_id, rows)  # one round trip: dev is a remote DB
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO public.pipeline_log (request_id, conversation_id, question, rung, config_hash, "
                "git_commit, corpus_version, corpus_as_of, question_date, question_date_source, degraded, "
                "observe_only, split_fallback, usage, schema_version) "
                "VALUES (%s, %s, 'q', 'V3', 'cfg0', 'it0', 'it-corpus', %s, %s, 'today', false, false, false, %s, 4)",
                [
                    (request_id, uuid.uuid4(), datetime(2026, 11, 1, tzinfo=timezone.utc), date(2025, 6, 1),
                     Jsonb({"parse_failures": {}}))
                    for request_id in request_ids
                ],
            )
        store.finish_run(run_id, "completed", Decimal("0"), {})
        yield run_id, request_ids
    finally:
        store.close()
        conn.execute("DELETE FROM public.pipeline_log WHERE request_id = ANY(%s)", (request_ids,))
        conn.execute("DELETE FROM public.eval_runs WHERE run_id = %s", (run_id,))


def test_tables_unique_index_and_no_request_id_fk(conn: psycopg.Connection) -> None:
    definitions = [
        r[0] for r in conn.execute(
            "SELECT indexdef FROM pg_indexes WHERE schemaname = 'public' AND tablename = 'eval_results'"
        ).fetchall()
    ]
    assert any("UNIQUE" in d and "(run_id, question_id)" in d for d in definitions)
    assert any("(request_id)" in d for d in definitions)
    fks = conn.execute(
        "SELECT confrelid::regclass::text FROM pg_constraint "
        "WHERE conrelid = 'public.eval_results'::regclass AND contype = 'f'"
    ).fetchall()
    assert fks == [("eval_runs",)]


@pytest.mark.parametrize("table", ["eval_runs", "eval_results"])
@pytest.mark.parametrize("role", ["anon", "authenticated"])
def test_client_roles_are_denied(conn: psycopg.Connection, table: str, role: str) -> None:
    conn.execute(f"SET ROLE {role}")
    try:
        with pytest.raises(errors.InsufficientPrivilege):
            conn.execute(f"SELECT * FROM public.{table}")
    finally:
        conn.execute("RESET ROLE")


def test_a_finished_run_has_one_run_row_and_all_complete_result_rows(
    conn: psycopg.Connection, synthetic_run: tuple[str, list[uuid.UUID]]
) -> None:
    run_id, _ = synthetic_run

    run = conn.execute(
        "SELECT tier, rung, config_hash, git_commit, corpus_version, corpus_fingerprint, question_set_sha256, "
        "run_date IS NOT NULL, scope, sm2_override, cost_usd, cache_hits, status "
        "FROM public.eval_runs WHERE run_id = %s", (run_id,),
    ).fetchall()
    rows = conn.execute(
        "SELECT count(*), count(DISTINCT question_id), bool_and(request_id IS NOT NULL AND degraded IS NOT NULL "
        "AND parse_failures IS NOT NULL AND record IS NOT NULL) FROM public.eval_results WHERE run_id = %s",
        (run_id,),
    ).fetchone()

    assert len(run) == 1 and run[0][0] == "dev" and run[0][-1] == "completed"
    assert rows == (RESULT_COUNT, RESULT_COUNT, True)


def test_each_result_matches_exactly_one_pipeline_log_row_with_equal_parse_failures(
    conn: psycopg.Connection, synthetic_run: tuple[str, list[uuid.UUID]]
) -> None:
    run_id, _ = synthetic_run

    joined = conn.execute(
        "SELECT r.question_id, count(l.request_id), bool_and(r.parse_failures = l.usage -> 'parse_failures') "
        "FROM public.eval_results r LEFT JOIN public.pipeline_log l ON l.request_id = r.request_id "
        "WHERE r.run_id = %s GROUP BY r.question_id", (run_id,),
    ).fetchall()

    assert len(joined) == RESULT_COUNT
    assert {(count, equal) for _, count, equal in joined} == {(1, True)}


def test_replay_regenerates_the_artifact_byte_for_byte(
    dev_env: DevEnv, tmp_path: Path, synthetic_run: tuple[str, list[uuid.UUID]]
) -> None:
    run_id, _ = synthetic_run
    store = PgStore(dev_env.database_url)
    try:
        (tmp_path / f"{run_id}.json").write_bytes(render_artifact(store.get_run(run_id), store.results(run_id)))

        assert runner.replay(run_id, store=store, runs_dir=tmp_path) == 0
        assert len(store.results(run_id)) == RESULT_COUNT
    finally:
        store.close()


def test_pgstore_story_46a_queries_round_trip(dev_env: DevEnv, conn: psycopg.Connection) -> None:
    """member_count, test_runs, reopen_run and the frozen_files_sha256 / price_tier columns on real SQL."""
    run_id = f"it-{uuid.uuid4().hex[:12]}"
    version = f"it-corpus-{uuid.uuid4().hex[:8]}"  # the Test-once index makes (rung, version) unique per run
    hashes = {f"questions/eval_v2/{n}": "a" * 64 for n in ("master.json", "dev.json")}
    store = PgStore(dev_env.database_url)
    try:
        store.insert_run({
            "run_id": run_id, "tier": "test", "rung": "V3", "config_hash": "", "git_commit": "it0",
            "corpus_version": version, "corpus_fingerprint": "fp", "question_set_sha256": "q" * 64,
            "scope": "civil_family", "sm2_override": True, "status": "running",
            "frozen_files_sha256": hashes, "price_tier": "off_peak",
            "run_date": datetime(2026, 11, 24, 12, 0, tzinfo=timezone.utc),
        })

        run = store.get_run(run_id)
        assert run["frozen_files_sha256"] == hashes and run["price_tier"] == "off_peak"
        assert render_artifact(run, []).decode().count('"price_tier": "off_peak"') == 1

        assert store.test_runs("V3", version) == [{
            "run_id": run_id, "status": "running", "git_commit": "it0",
            "question_set_sha256": "q" * 64, "corpus_fingerprint": "fp",
        }]
        assert store.test_runs("V6", version) == [] and store.test_runs("V3", "other") == []

        store.finish_run(run_id, "failed", Decimal("0"), {})
        assert store.get_run(run_id)["status"] == "failed"
        store.reopen_run(run_id)
        assert store.get_run(run_id)["status"] == "running"

        with pytest.raises(errors.UniqueViolation):  # a second Test row for the same (rung, version)
            store.insert_run({
                "run_id": f"{run_id}-b", "tier": "test", "rung": "V3", "config_hash": "", "git_commit": "it0",
                "corpus_version": version, "corpus_fingerprint": "fp", "question_set_sha256": "q" * 64,
                "scope": "civil_family", "status": "running",
            })
        with pytest.raises(errors.CheckViolation):
            conn.execute("UPDATE public.eval_runs SET price_tier = 'weekend' WHERE run_id = %s", (run_id,))

        assert store.member_count(version) == 0
        known = conn.execute("SELECT name, count(*) FROM public.corpus_version_docs GROUP BY name LIMIT 1").fetchone()
        if known is not None:
            assert store.member_count(known[0]) == known[1]
    finally:
        store.close()
        conn.execute("DELETE FROM public.eval_runs WHERE run_id = ANY(%s)", ([run_id, f"{run_id}-b"],))
