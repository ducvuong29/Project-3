#!/usr/bin/env python3
"""Read-only Qdrant/bm25s rank validation; no model calls or index writes.

Exit codes: 0 pass, 1 below criterion (report written), 2 precondition,
4 unavailable. ``make-fixture`` is offline and writes only an id fixture.
"""
from __future__ import annotations

import math
import os
import sys
from collections import deque
from collections.abc import Mapping, Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "api"))
sys.path.insert(0, str(ROOT / "eval" / "tools"))

from adapters.search_index.qdrant import QdrantIndex, connect
from rag.index_sync import open_readonly
from rag.ingest.sparse import Bm25Params
from rag.ports import SearchFilter, SearchQuery, parse_collection_name
from rag.query_terms import PostgresTermLookup, sparse_query
from week4_checkpoint import (
    DEV_QUESTIONS, FIXTURES, RUNS, REPO_ROOT, _CliError, _Parser, _check_date,
    _item_id, _read_json, _read_list, _selection_doc, _write_json, git_blob_sha1,
)

CRITERION = (
    "per query = share of positions 1–10 holding the same chunk id in Qdrant and bm25s; "
    "overall = mean over scored queries; pass iff overall ≥ 0.95. "
    "Diff rows flag positions whose bm25s scores tie within 1e-6 relative, "
    "but ties still count as disagreement."
)
FIXTURE = FIXTURES / "bm25-queries.json"
PARAMS_SQL = (
    "SELECT k1, b, avgdl FROM public.corpus_versions "
    "WHERE name = %s AND layout = %s AND tokenizer = %s"
)
CHUNKS_SQL = (
    "SELECT c.chunk_id, t.dl, t.counts FROM public.chunks c "
    "JOIN public.documents d ON d.doc_id = c.doc_id "
    "JOIN public.chunk_terms t ON t.chunk_id = c.chunk_id AND t.tokenizer = %s "
    "WHERE c.layout = %s AND d.status = 'ready' AND d.deleted_at IS NULL "
    "ORDER BY c.chunk_id"
)


def make_fixture(*, dev_path: Path = DEV_QUESTIONS, out_path: Path = FIXTURE) -> Path:
    buckets: dict[str, deque] = {}
    for item in sorted(_read_list(dev_path), key=_item_id):
        if item.get("split") == "dev":
            buckets.setdefault(str(item.get("question_type") or ""), deque()).append(item)
    order = []
    while any(buckets.values()):
        for key in sorted(buckets):
            if buckets[key]:
                order.append(_item_id(buckets[key].popleft()))
    ids = order[:100]
    if len(ids) != 100 or len(set(ids)) != 100:
        raise _CliError("invalid_input", "need at least 100 distinct Dev ids")
    source = {
        "path": dev_path.relative_to(REPO_ROOT).as_posix() if dev_path.is_relative_to(REPO_ROOT) else str(dev_path),
        "git_blob_sha1": git_blob_sha1(dev_path),
    }
    _write_json(out_path, _selection_doc(ids, source,
        "All Dev items sorted by id, round-robin across question_type; first 100"))
    return out_path


def fixture_items(fixture_path: Path, dev_path: Path) -> list[dict]:
    fixture = _read_json(fixture_path)
    ids = fixture.get("ids", [])
    if len(ids) != 100 or len(set(ids)) != 100:
        raise _CliError("invalid_fixture", "expected exactly 100 distinct ids")
    if fixture.get("source", {}).get("git_blob_sha1") != git_blob_sha1(dev_path):
        raise _CliError("invalid_fixture", "Dev source blob SHA does not match fixture")
    dev = {_item_id(item): item for item in _read_list(dev_path) if item.get("split") == "dev"}
    if any(qid not in dev for qid in ids):
        raise _CliError("invalid_fixture", "fixture ids must all belong to Dev")
    return [dev[qid] for qid in ids]


def load_corpus(conn, collection: str):
    target = parse_collection_name(collection, "prod")
    row = conn.execute(PARAMS_SQL, (target.version, target.layout, target.tokenizer)).fetchone()
    if row is None:
        raise _CliError("precondition", "missing corpus_versions parameters")
    params = Bm25Params(*(float(value) for value in row))
    if params.avgdl <= 0:
        raise _CliError("precondition", "stored avgdl must be positive")
    rows = conn.execute(CHUNKS_SQL, (target.tokenizer, target.layout)).fetchall()
    return target, params, rows


def validate(
    *, conn, index, collection: str, date: str, items: Sequence[Mapping],
    out_path: Path, lookup=None,
) -> dict:
    """The injected ports permit an offline run with real bm25s and local Qdrant."""
    import bm25s
    from bm25s.tokenization import Tokenized

    target, params, rows = load_corpus(conn, collection)
    total = index.count(collection)
    ready = index.count(collection, SearchFilter())
    if total != ready or total != len(rows):
        raise _CliError("precondition", f"all={total}, ready={ready}, chunk rows={len(rows)} must match")
    if len(rows) < 10 or len({str(row[0]) for row in rows}) != len(rows):
        raise _CliError("precondition", "need at least 10 distinct chunk rows for top-10")

    chunk_ids, corpus = [], []
    for chunk_id, dl, counts in rows:
        tokens = []
        for term, count in counts.items():
            if not isinstance(count, int) or isinstance(count, bool) or count <= 0 or int(term) < 0:
                raise _CliError("precondition", "chunk_terms counts must be positive integer frequencies")
            tokens.extend([int(term)] * count)
        if len(tokens) != dl:
            raise _CliError("precondition", "chunk_terms dl must equal the sum of counts")
        chunk_ids.append(str(chunk_id))
        corpus.append(tokens)
    recomputed_avgdl = sum(map(len, corpus)) / len(corpus)
    if recomputed_avgdl <= 0:
        raise _CliError("precondition", "corpus has no terms")
    vectors = sparse_query([item["question"] for item in items], target.tokenizer,
                           lookup if lookup is not None else PostgresTermLookup(conn), collection)
    # Preserve the actual append-only term ids, including gaps. bm25s requires
    # its matrix width to cover every id, so unused slots have zero frequency.
    max_id = max(term for tokens in corpus for term in tokens)
    max_id = max(max_id, max((term for vec in vectors if vec for term in vec.indices), default=0))
    vocab = {str(term): term for term in range(max_id + 1)}
    reference = bm25s.BM25(k1=params.k1, b=params.b, method="lucene")
    reference.index(Tokenized(corpus, vocab), create_empty_token=False, show_progress=False)
    per_query, diffs = [], []
    by_id = {chunk_id: pos for pos, chunk_id in enumerate(chunk_ids)}
    for item, vector in zip(items, vectors, strict=True):
        qid = _item_id(item)
        if vector is None:
            per_query.append({"id": qid, "agreement": None, "skipped_oov": True})
            continue
        hits = index.search(SearchQuery(collection=collection, sparse_vec=vector,
                                        fusion="none", filter=SearchFilter(), limit=10, limit_per_leg=10))
        result, scores = reference.retrieve(Tokenized([list(vector.indices)], vocab), k=10,
                                            show_progress=False)
        expected = [chunk_ids[int(pos)] for pos in result[0]]
        expected_scores = [float(score) for score in scores[0]]
        actual = [str(hit.chunk_id) for hit in hits]
        matching_positions = sum(pos < len(actual) and actual[pos] == expected[pos] for pos in range(10))
        agreement = matching_positions / 10
        row = {"id": qid, "agreement": agreement, "matching_positions": matching_positions, "skipped_oov": False}
        per_query.append(row)
        if agreement < 1:
            all_scores = reference.get_scores_from_ids(list(vector.indices))
            positions = []
            for pos in range(10):
                got = actual[pos] if pos < len(actual) else None
                if got == expected[pos]:
                    continue
                got_score = float(all_scores[by_id[got]]) if got in by_id else None
                positions.append({"position": pos + 1,
                    "bm25s_score_tie": got_score is not None and math.isclose(
                        got_score, expected_scores[pos], rel_tol=1e-6, abs_tol=0.0)})
            diffs.append({"id": qid, "qdrant_ids": actual,
                "qdrant_scores": [float(hit.score) for hit in hits],
                "bm25s_ids": expected, "bm25s_scores": expected_scores,
                "positions": positions})
    scored = [row for row in per_query if row["agreement"] is not None]
    # Equal top-10 denominators let us calculate the mean from integer counts,
    # avoiding accumulated roundoff at the registered 0.95 boundary.
    overall = sum(row["matching_positions"] for row in scored) / (10 * len(scored)) if scored else None
    report = {
        "run": "bm25-validate", "date": date, "collection": collection,
        "criterion": CRITERION, "k": 10, "bm25s_version": bm25s.__version__, "method": "lucene",
        "k1": params.k1, "b": params.b, "stored_avgdl": params.avgdl,
        "recomputed_avgdl": recomputed_avgdl, "n_chunks": len(rows),
        "count_all": total, "count_ready": ready, "n_queries": len(items),
        "n_scored": len(scored), "n_skipped_oov": len(items) - len(scored),
        "overall_agreement": overall, "pass": overall is not None and overall >= 0.95,
        "per_query": per_query, "diffs": diffs,
        "notes": "No domain/date filter; lifecycle=ready only. Query vector = unique term ids weighted by Lucene IDF from Supabase ready-chunk statistics (same vector as the pipeline); the collection has no modifier. Missing top-10 positions disagree; ties are not forgiven. bm25s recomputes avgdl; stored avgdl can drift.",
    }
    _write_json(out_path, report)
    return report


def main(argv=None, *, environ=None, make_index=None, open_db=None) -> int:
    parser = _Parser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("make-fixture")
    run = sub.add_parser("validate")
    run.add_argument("--collection", required=True)
    run.add_argument("--date", required=True)
    env = os.environ if environ is None else environ
    index = None
    try:
        args = parser.parse_args(argv)
        if args.command == "make-fixture":
            print(f"validate_bm25: wrote {make_fixture()}")
            return 0
        date = _check_date(args.date)
        try:
            parse_collection_name(args.collection, "prod")
        except ValueError as exc:
            raise _CliError("invalid_input", str(exc)) from exc
        items = fixture_items(FIXTURE, DEV_QUESTIONS)
        for name in ("DATABASE_URL", "QDRANT_URL"):
            if not env.get(name):
                raise _CliError("invalid_input", f"{name} is required")
        index = (make_index or (lambda url, key: QdrantIndex(connect(url, key))))(
            env["QDRANT_URL"], env.get("QDRANT_API_KEY"))
        path = RUNS / f"bm25-validate-{date}.json"
        with (open_db or open_readonly)(env["DATABASE_URL"]) as conn:
            report = validate(conn=conn, index=index, collection=args.collection, date=date,
                              items=items, out_path=path)
        print(f"validate_bm25: wrote {path}; agreement={report['overall_agreement']}; pass={report['pass']}")
        return 0 if report["pass"] else 1
    except _CliError as exc:
        print(f"validate_bm25: {exc.code}: {exc}", file=sys.stderr)
        return exc.exit_code
    except Exception as exc:
        print(f"validate_bm25: unavailable: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 4
    finally:
        if index is not None:
            index._client.close()


if __name__ == "__main__":
    sys.exit(main())
