#!/usr/bin/env python3
"""Offline embedding bake-off: BGE-M3 vs Qwen3-Embedding-8B, 3-large as reference (Dev only).

Spec: ``_bmad-output/implementation-artifacts/spec-embedding-bakeoff-bge-qwen.md``. Embeds the
production V3 chunk texts (read-only from the Dev DB) and the answerable Dev questions with each
candidate, runs exact cosine search plus the production BM25 leg and RRF in memory, and scores
article-mode retrieval. No Qdrant, no Supabase writes, no reranker, no LLM.

    python eval/tools/embed_bakeoff.py probe                 # one short text per candidate
    python eval/tools/embed_bakeoff.py prepare               # DB read + sha256 check, no embedding
    python eval/tools/embed_bakeoff.py embed --arm bge       # then qwen, then openai (queries only)
    python eval/tools/embed_bakeoff.py score --date 2026-11-08

Keys (``DEEPINFRA_API_KEY``, ``OPENAI_API_KEY``, ``DEV_DATABASE_URL``) come from the process
environment, falling back to the repo-root dotenv file read inside the process; values are never
printed. Caches live under ``corpus/cache/bakeoff/`` (gitignored); a re-run costs nothing.

Exit codes: 0 success, 2 precondition/input (including a missing key, named by variable only),
4 provider unavailable (partial cache kept; re-run resumes).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import subprocess
import sys
import time
from collections import defaultdict
from datetime import date as Date
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
for _path in (_REPO_ROOT / "api", _REPO_ROOT / "scripts"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import httpx

from adapters.embed.openai import OpenAIEmbedder
from config.models import EmbeddingConfig
from eval_retrieval import load_qrels, mcnemar, paired_bootstrap, retrieval_metrics
from rag.effective import EffectiveStatus, effective_status_at
from rag.ingest.sparse import Bm25Params, document_vector
from rag.ingest.stages import EmbedCache, _text_key
from rag.ports import EmbedderUnavailable

EXIT_OK, EXIT_PRECONDITION, EXIT_UNAVAILABLE = 0, 2, 4

DIMENSION = 1024
DEEPINFRA_BASE_URL = "https://api.deepinfra.com/v1/openai"
OPENAI_BASE_URL = "https://api.openai.com/v1"
QWEN_QUERY_PREFIX = (
    "Instruct: Given a Vietnamese legal question, retrieve the law articles that answer it\nQuery:"
)
# arm -> (provider, model id, key variable, base url, context limit in tokens, query prefix)
ARMS = {
    "bge": ("deepinfra", "BAAI/bge-m3", "DEEPINFRA_API_KEY", DEEPINFRA_BASE_URL, 8192, ""),
    "qwen": ("deepinfra", "Qwen/Qwen3-Embedding-8B", "DEEPINFRA_API_KEY", DEEPINFRA_BASE_URL,
             32768, QWEN_QUERY_PREFIX),
    "openai": ("openai", "text-embedding-3-large", "OPENAI_API_KEY", OPENAI_BASE_URL, 8191, ""),
}
CANDIDATES = ("bge", "qwen")
REFERENCE = "openai"

LAYOUT, TOKENIZER, SNAPSHOT_VERSION = "article_bc", "word", "live"
COLLECTION = f"{SNAPSHOT_VERSION}__{LAYOUT}__{TOKENIZER}"
RRF_K = 60            # rungs.yaml rrf_k
LEG_LIMIT = 100       # rungs.yaml retrieve_top_k (limit_per_leg)
POOL = 50             # rungs.yaml rerank_pool_size
DEV_QUESTIONS = _REPO_ROOT / "work" / "questions" / "eval_v2" / "dev.json"
SEED_CACHE = _REPO_ROOT / "corpus" / "cache" / "embed_cache.json"
CACHE_DIR = _REPO_ROOT / "corpus" / "cache" / "bakeoff"
RUNS = _REPO_ROOT / "eval" / "runs"
BASELINE_RUN = RUNS / "hybrid-gate-v3-rerank-nothink-2026-11-07.json"
HEADROOM_TYPES = ("follow_up", "version", "table")
DEFAULT_ENV_FILE = _REPO_ROOT / ".env"
DEFAULT_DB_ENV = "DEV_DATABASE_URL"
READ_ONLY_OPTIONS = "-c default_transaction_read_only=on"

# Decision rule (frozen in the spec).
QWEN_MIN_DELTA = 0.02
REFERENCE_TOLERANCE = 0.02
EPS = 1e-9

BATCH_TEXTS, BATCH_CHARS = 32, 60_000
SUSPECT_CHARS = 16_000     # such chunks are embedded alone so their token usage is measured
SAVE_EVERY_BATCHES = 25
RETRIES = 3
PRICE_PER_M_TOKENS = {"bge": 0.01, "qwen": 0.01}  # spec estimate, USD; descriptive only


class CliError(Exception):
    def __init__(self, message: str, exit_code: int = EXIT_PRECONDITION) -> None:
        super().__init__(message)
        self.exit_code = exit_code


# --------------------------------------------------------------------------- #
# Secrets: names only
# --------------------------------------------------------------------------- #
def resolve_key(name: str, environ: dict, env_file: Path | None) -> str:
    """Return the key value for in-process use; raise naming the variable only when missing."""
    value = (environ.get(name) or "").strip()
    if not value and env_file is not None and Path(env_file).is_file():
        import wake_services  # scripts/wake_services.py: the repo's dotenv helper

        value = (wake_services.load_env_file(Path(env_file)).get(name) or "").strip()
    if not value:
        raise CliError(f"{name} is not set")
    return value


# --------------------------------------------------------------------------- #
# Vector helpers
# --------------------------------------------------------------------------- #
def truncate_normalize(vector, dim: int = DIMENSION) -> list[float]:
    """First ``dim`` coordinates, L2-normalised (Matryoshka truncation when ``dimensions`` is ignored)."""
    head = [float(v) for v in vector[:dim]]
    if len(head) != dim:
        raise ValueError(f"vector has {len(vector)} dimension(s), need at least {dim}")
    norm = math.sqrt(sum(v * v for v in head))
    return head if norm == 0.0 else [v / norm for v in head]


def query_text(arm: str, question: str) -> str:
    return ARMS[arm][5] + question


# --------------------------------------------------------------------------- #
# Embedding with a resumable cache
# --------------------------------------------------------------------------- #
class Meter:
    """Token usage captured from DeepInfra/OpenAI responses by an httpx response hook."""

    def __init__(self) -> None:
        self.total = 0
        self.calls = 0
        self.last = 0

    def hook(self, response: httpx.Response) -> None:
        response.read()
        try:
            usage = response.json().get("usage") or {}
            self.last = int(usage.get("prompt_tokens") or usage.get("total_tokens") or 0)
        except (ValueError, AttributeError, TypeError):
            self.last = 0
        self.total += self.last
        self.calls += 1


def make_embedder(arm: str, key: str, meter: Meter, dim: int = DIMENSION) -> OpenAIEmbedder:
    provider, model, _var, base_url, _limit, _prefix = ARMS[arm]
    config = EmbeddingConfig(provider=provider, model=model, dimension=dim, normalize=True, batch_size=BATCH_TEXTS)
    client = httpx.Client(timeout=120.0, event_hooks={"response": [meter.hook]})
    return OpenAIEmbedder(config, key, base_url=base_url, client=client)


def _batches(texts: list[str]):
    batch, chars = [], 0
    for text in texts:
        if len(text) > SUSPECT_CHARS:
            if batch:
                yield batch
                batch, chars = [], 0
            yield [text]
            continue
        if batch and (len(batch) >= BATCH_TEXTS or chars + len(text) > BATCH_CHARS):
            yield batch
            batch, chars = [], 0
        batch.append(text)
        chars += len(text)
    if batch:
        yield batch


def embed_missing(texts, cache: EmbedCache, embedder, *, meter: Meter | None = None, dim: int = DIMENSION,
                  save=None, sleep=time.sleep, long_tokens: dict | None = None) -> dict:
    """Embed the texts whose sha256 is not cached; vectors are truncated+normalised to ``dim``.

    ``save`` is called periodically and on provider failure so a re-run resumes. A solo (suspect-long)
    text records its token usage in ``long_tokens[key]``. Returns call/embedded counts; raises
    :class:`EmbedderUnavailable` after the retries.
    """
    pending: dict[str, str] = {}
    for text in texts:
        key = _text_key(text)
        if cache.get(key) is None:
            pending.setdefault(key, text)
    stats = {"embedded": 0, "calls": 0}
    done_batches = 0
    for batch in _batches(list(pending.values())):
        for attempt in range(RETRIES):
            try:
                vectors = embedder.embed(batch)
                break
            except EmbedderUnavailable:
                if attempt == RETRIES - 1:
                    if save:
                        save()
                    raise
                sleep(2 ** attempt)
        stats["calls"] += 1
        for text, vector in zip(batch, vectors):
            key = _text_key(text)
            cache.put(key, truncate_normalize(vector, dim) if len(vector) != dim else vector)
            if long_tokens is not None and meter is not None and len(batch) == 1 and len(text) > SUSPECT_CHARS:
                long_tokens[key] = meter.last
        stats["embedded"] += len(batch)
        done_batches += 1
        if save and done_batches % SAVE_EVERY_BATCHES == 0:
            save()
    if save and stats["calls"]:
        save()
    return stats


# --------------------------------------------------------------------------- #
# Corpus snapshot (prepare)
# --------------------------------------------------------------------------- #
def check_seed_hits(chunks: list[dict], seed: EmbedCache) -> int:
    """Every chunk text must hit the 3-large seed cache; else exit 2 with the count and first chunk_id."""
    misses = [c for c in chunks if seed.get(_text_key(c["text"])) is None]
    if misses:
        raise CliError(f"text drift: {len(misses)} of {len(chunks)} chunk text(s) miss the 3-large cache; "
                       f"first chunk_id {misses[0]['chunk_id']}")
    return len(chunks)


def suspect_long_ids(chunks: list[dict]) -> list[str]:
    return [c["chunk_id"] for c in chunks if len(c["text"]) > SUSPECT_CHARS]


_CHUNK_SQL = (
    "SELECT c.chunk_id::text, d.law_id, c.article_ids, d.effective_date, d.expiry_date, c.text, "
    "t.dl, t.counts, c.breadcrumb FROM public.chunks c JOIN public.documents d ON d.doc_id = c.doc_id "
    "JOIN public.chunk_terms t ON t.chunk_id = c.chunk_id AND t.tokenizer = %s "
    "WHERE c.layout = %s AND d.status = 'ready' AND d.deleted_at IS NULL ORDER BY d.law_id, c.ordinal, c.chunk_id"
)
_BM25_SQL = "SELECT k1, b, avgdl FROM public.corpus_versions WHERE name = %s AND layout = %s AND tokenizer = %s"


def load_questions(dev_path: Path = DEV_QUESTIONS) -> tuple[list[dict], dict]:
    """Answerable Dev items (id, question, type, question_date) plus article-mode gold."""
    gold, _ = load_qrels(dev_path, mode="article")
    items = json.loads(Path(dev_path).read_text(encoding="utf-8"))
    items = items if isinstance(items, list) else next(v for v in items.values() if isinstance(v, list))
    rows = []
    for item in items:
        qid = str(item.get("id"))
        if qid in gold:
            if not item.get("question_date"):
                raise CliError(f"{qid}: blank question_date")
            rows.append({"id": qid, "question": item["question"], "question_type": item.get("question_type"),
                         "question_date": item["question_date"]})
    return rows, gold


_VOCAB_SQL = "SELECT term, term_id FROM public.vocab WHERE tokenizer = %s"


def attach_sparse(questions: list[dict], vocab: dict[str, int], chunks: list[dict]) -> None:
    """Production sparse query per question, from an in-memory lookup: ``vocab`` plus df/N over the live chunks."""
    from rag.query_terms import InMemoryTermLookup, TermStats, sparse_query

    df: dict[int, int] = defaultdict(int)
    for c in chunks:
        for term_id in c["counts"]:
            df[int(term_id)] += 1
    lookup = InMemoryTermLookup({TOKENIZER: vocab}, {COLLECTION: TermStats(len(chunks), dict(df))})
    for q in questions:
        vec = sparse_query([q["question"]], TOKENIZER, lookup, COLLECTION)[0]
        q["sparse"] = None if vec is None else {"indices": list(vec.indices), "values": list(vec.values)}


def embedded_text(breadcrumb: str, text: str) -> str:
    """The production embed input (rag.ingest.chunk.Chunk.embedded_text): breadcrumb, newline, text."""
    return f"{breadcrumb}\n{text}" if breadcrumb else text


def fetch_snapshot(conn, questions: list[dict]) -> dict:
    """Read-only DB pull: chunk rows, stored BM25 params, vocab and each question's production sparse query."""
    chunks = [{"chunk_id": r[0], "law_id": r[1], "article_ids": list(r[2]), "effective_date": r[3].isoformat(),
               "expiry_date": r[4].isoformat() if r[4] else None, "text": embedded_text(r[8], r[5]), "dl": r[6],
               "counts": r[7]}
              for r in conn.execute(_CHUNK_SQL, (TOKENIZER, LAYOUT)).fetchall()]
    row = conn.execute(_BM25_SQL, (SNAPSHOT_VERSION, LAYOUT, TOKENIZER)).fetchone()
    if row is None or not row[2]:
        raise CliError("corpus_versions has no live article_bc/word row with avgdl > 0")
    vocab = dict(conn.execute(_VOCAB_SQL, (TOKENIZER,)).fetchall())
    attach_sparse(questions, vocab, chunks)
    return {"bm25": {"k1": row[0], "b": row[1], "avgdl": row[2]}, "chunks": chunks, "questions": questions}


# --------------------------------------------------------------------------- #
# Retrieval: window, dense, BM25, RRF
# --------------------------------------------------------------------------- #
def window_mask(chunks: list[dict], question_date: str):
    """Boolean numpy mask of chunks in force at ``question_date`` (AD-18, effective.py)."""
    import numpy as np

    day, memo = Date.fromisoformat(question_date), {}
    out = np.zeros(len(chunks), dtype=bool)
    for i, c in enumerate(chunks):
        key = (c["effective_date"], c["expiry_date"])
        if key not in memo:
            memo[key] = effective_status_at(
                Date.fromisoformat(key[0]), Date.fromisoformat(key[1]) if key[1] else None, day
            ) == EffectiveStatus.in_force
        out[i] = memo[key]
    return out


def dense_rank(qvec, matrix, mask, limit: int) -> list[int]:
    """Exact cosine (vectors are unit-norm) over masked rows; ties broken by row order."""
    import numpy as np

    scores = np.where(mask, matrix @ np.asarray(qvec, dtype=np.float32), -np.inf)
    order = np.lexsort((np.arange(len(scores)), -scores))[:limit]
    return [int(i) for i in order if np.isfinite(scores[i])]


def build_postings(chunks: list[dict], bm25: dict) -> dict[int, list[tuple[int, float]]]:
    params = Bm25Params(float(bm25["k1"]), float(bm25["b"]), float(bm25["avgdl"]))
    postings: dict[int, list[tuple[int, float]]] = defaultdict(list)
    for i, c in enumerate(chunks):
        counts = {int(t): tf for t, tf in c["counts"].items()}
        for term, weight in document_vector(counts, c["dl"], params).items():
            postings[term].append((i, weight))
    return postings


def sparse_rank(sparse: dict | None, postings, mask, limit: int) -> list[int]:
    if not sparse:
        return []
    scores: dict[int, float] = defaultdict(float)
    for term, qw in zip(sparse["indices"], sparse["values"]):
        for i, w in postings.get(int(term), ()):
            if mask[i]:
                scores[i] += qw * w
    ranked = sorted(((s, i) for i, s in scores.items() if s > 0), key=lambda p: (-p[0], p[1]))
    return [i for _, i in ranked[:limit]]


def rrf_fuse(rank_lists: list[list[int]], k: int = RRF_K, limit: int = POOL) -> list[int]:
    """Reciprocal rank fusion, score = sum 1/(k + rank) with 1-based ranks; ties by lower row index."""
    scores: dict[int, float] = defaultdict(float)
    for ranked in rank_lists:
        for rank, i in enumerate(ranked, start=1):
            scores[i] += 1.0 / (k + rank)
    return [i for i, _ in sorted(scores.items(), key=lambda p: (-p[1], p[0]))[:limit]]


def retrieve_arm(chunks, matrix, qvecs: dict, questions: list[dict], postings) -> dict:
    """Per question: dense top-50 and hybrid (dense100 + BM25-100 -> RRF) top-50, as row indices."""
    masks: dict[str, object] = {}
    out = {"dense": {}, "hybrid": {}}
    for q in questions:
        mask = masks.setdefault(q["question_date"], window_mask(chunks, q["question_date"]))
        dense = dense_rank(qvecs[q["id"]], matrix, mask, LEG_LIMIT)
        out["dense"][q["id"]] = dense[:POOL]
        out["hybrid"][q["id"]] = rrf_fuse([dense, sparse_rank(q.get("sparse"), postings, mask, LEG_LIMIT)])
    return out


# --------------------------------------------------------------------------- #
# Scoring and decision
# --------------------------------------------------------------------------- #
def as_run(rankings: dict[str, list[int]], chunks: list[dict]) -> dict[str, list[dict]]:
    return {qid: [{"law_id": chunks[i]["law_id"], "article_ids": chunks[i]["article_ids"]} for i in idx]
            for qid, idx in rankings.items()}


def score_ranking(run: dict, gold: dict) -> dict:
    """Per-query metrics: Recall@5, MRR@10, Recall@50 and hit@50."""
    at5, at10, at50 = (retrieval_metrics(run, gold, k=k) for k in (5, 10, 50))
    return {qid: {"recall5": at5[qid]["recall"], "mrr10": at10[qid]["mrr"],
                  "recall50": at50[qid]["recall"], "hit50": at50[qid]["hit"]} for qid in gold}


def mean_of(per_query: dict, ids=None) -> dict:
    ids = list(per_query) if ids is None else [i for i in ids if i in per_query]
    n = len(ids)
    return {"n": n, **{m: (sum(per_query[i][m] for i in ids) / n if n else 0.0)
                       for m in ("recall5", "mrr10", "recall50")}}


def decide(qwen: list[float], bge: list[float], reference: list[float] | None, *, seed: int = 0,
           reference_note: str = "3-large arm unavailable") -> dict:
    """Frozen rule: Qwen iff mean delta >= +0.02 and the paired-bootstrap 95% CI lower bound > 0, else BGE;
    ``owner_decision_keep`` when the pick trails the 3-large reference by >= 0.02. Inputs are per-query Recall@50."""
    boot = paired_bootstrap(bge, qwen, seed=seed)   # diff = mean(qwen) - mean(bge)
    picked = "qwen" if boot["diff"] >= QWEN_MIN_DELTA - EPS and boot["ci_low"] > 0 else "bge"
    values = {"qwen": sum(qwen) / len(qwen), "bge": sum(bge) / len(bge)}
    result = {"picked": picked, "delta_qwen_minus_bge": boot, "primary": dict(values), "reference_primary": None,
              "picked_minus_reference": None, "outcome": f"adopt_{picked}"}
    if not reference:
        result["reference_check"] = f"not_evaluated: {reference_note}"
    else:
        ref = sum(reference) / len(reference)
        gap = values[picked] - ref
        result.update({"reference_primary": ref, "picked_minus_reference": gap})
        if gap <= -REFERENCE_TOLERANCE + EPS:
            result["outcome"] = "owner_decision_keep"
    return result


def headroom(baseline: dict, scored: dict[str, dict], types: dict[str, str]) -> dict:
    """Share of the V3 run's follow_up/version/table misses (recall < 1 at 5) whose gold is in each arm's hybrid top-50."""
    missed = sorted(qid for qid, m in baseline["per_query"].items()
                    if types.get(qid) in HEADROOM_TYPES and m["recall"] < 1 and qid in next(iter(scored.values())))
    out = {"ids": missed, "n": len(missed), "by_type": {t: sum(types[q] == t for q in missed) for t in HEADROOM_TYPES},
           "arms": {}}
    for arm, per_query in scored.items():
        n = len(missed)
        out["arms"][arm] = {
            "any_gold_in_top50": (sum(per_query[q]["hit50"] for q in missed) / n) if n else None,
            "all_gold_in_top50": (sum(per_query[q]["recall50"] >= 1 for q in missed) / n) if n else None}
    return out


# --------------------------------------------------------------------------- #
# Cache files
# --------------------------------------------------------------------------- #
def arm_cache_path(cache_dir: Path, arm: str) -> Path:
    return cache_dir / f"embed-{arm}.json"


def load_arm_cache(cache_dir: Path, arm: str) -> EmbedCache:
    provider, model = ARMS[arm][:2]
    return EmbedCache.load(arm_cache_path(cache_dir, arm), provider=provider, model=model, dimension=DIMENSION)


def save_arm_cache(cache: EmbedCache, cache_dir: Path, arm: str) -> None:
    provider, model = ARMS[arm][:2]
    cache.save(arm_cache_path(cache_dir, arm), provider=provider, model=model, dimension=DIMENSION)


def read_json(path: Path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise CliError(f"{path} is missing or unreadable; run the earlier step first") from None


def write_json(path: Path, payload) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def load_seed_cache(path: Path = SEED_CACHE) -> EmbedCache:
    provider, model = ARMS[REFERENCE][:2]
    cache = EmbedCache.load(path, provider=provider, model=model, dimension=DIMENSION)
    if not len(cache):
        raise CliError(f"{path}: 3-large seed cache missing, empty or under a different embedding config")
    return cache


# --------------------------------------------------------------------------- #
# Subcommands
# --------------------------------------------------------------------------- #
def cmd_probe(args, env, env_file, http_post=None) -> dict:
    """One short text per candidate (BGE-M3, Qwen3), with and without ``dimensions``; no secret leaves the process."""
    text = "Điều 5 quy định về thời hạn."
    result = {}
    post = http_post or (lambda url, body, key: httpx.post(
        url, json=body, headers={"Authorization": f"Bearer {key}"}, timeout=60.0))
    for arm in CANDIDATES:
        _prov, model, var, base_url, _limit, _prefix = ARMS[arm]
        key = resolve_key(var, env, env_file)
        row = {"model": model, "attempts": {}}
        for label, extra in (("no_dimensions", {}), ("dimensions_1024", {"dimensions": DIMENSION})):
            body = {"model": model, "input": [query_text(arm, text)], "encoding_format": "float", **extra}
            try:
                response = post(f"{base_url}/embeddings", body, key)
            except httpx.HTTPError as exc:
                raise CliError(f"probe {arm}: {type(exc).__name__}", EXIT_UNAVAILABLE) from None
            attempt = {"status": response.status_code}
            if response.status_code == 200:
                data = response.json()
                attempt["dims"] = len(data["data"][0]["embedding"])
                attempt["prompt_tokens"] = (data.get("usage") or {}).get("prompt_tokens")
            row["attempts"][label] = attempt
        native = row["attempts"]["no_dimensions"].get("dims")
        honoured = row["attempts"]["dimensions_1024"].get("dims") == DIMENSION
        row.update({"native_dim": native, "dimensions_honoured": honoured})
        result[arm] = row
    write_json(args.cache_dir / "probe.json", result)
    for arm, row in result.items():
        print(f"probe {arm}: native_dim={row['native_dim']} dimensions_honoured={row['dimensions_honoured']} "
              f"tokens={row['attempts']['dimensions_1024'].get('prompt_tokens')}")
    return result


def connect_read_only(dsn: str, connect=None):
    """Open the DB session read-only at the server (startup option) and in the driver, so a write is impossible."""
    if connect is None:
        import psycopg

        connect = psycopg.connect
    conn = connect(dsn, options=READ_ONLY_OPTIONS)
    conn.read_only = True
    return conn


def cmd_prepare(args, env, env_file, open_db=None) -> dict:
    questions, _gold = load_questions(args.dev)
    seed = load_seed_cache(args.seed_cache)
    dsn = resolve_key(args.db_env, env, env_file)
    try:
        conn = (open_db or connect_read_only)(dsn)
        try:
            snapshot = fetch_snapshot(conn, questions)
        finally:
            conn.close()
    except CliError:
        raise
    except Exception as exc:  # psycopg messages can echo connection details: class name only
        raise CliError(f"database read failed: {type(exc).__name__}", EXIT_UNAVAILABLE) from None
    hits = check_seed_hits(snapshot["chunks"], seed)
    snapshot["suspect_long_chunk_ids"] = suspect_long_ids(snapshot["chunks"])
    snapshot["sha_hits"] = hits
    write_json(args.cache_dir / "prepare.json", snapshot)
    print(f"prepare: {len(snapshot['chunks'])} chunks, sha hit rate {hits}/{len(snapshot['chunks'])}, "
          f"{len(questions)} questions, suspect-long chunks {len(snapshot['suspect_long_chunk_ids'])}")
    return snapshot


def read_snapshot(cache_dir: Path) -> dict:
    return read_json(cache_dir / "prepare.json")


def read_probe(cache_dir: Path) -> dict:
    return read_json(cache_dir / "probe.json")


def cmd_embed(args, env, env_file, embedder_factory=None, sleep=time.sleep) -> dict:
    arm = args.arm
    snapshot = read_snapshot(args.cache_dir)
    key = resolve_key(ARMS[arm][2], env, env_file)
    if arm == REFERENCE:  # 3-large honours `dimensions` natively (production setting)
        honoured, wire_dim = True, DIMENSION
    else:
        probe = read_probe(args.cache_dir)[arm]
        honoured = probe["dimensions_honoured"]
        wire_dim = DIMENSION if honoured else int(probe["native_dim"])
    meter = Meter()
    embedder = (embedder_factory or make_embedder)(arm, key, meter, wire_dim)
    cache = load_arm_cache(args.cache_dir, arm)
    meta_path = args.cache_dir / f"embed-{arm}.meta.json"
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        meta = {"tokens": 0, "calls": 0, "long_tokens": {}}
    long_tokens: dict = meta["long_tokens"]
    texts = [query_text(arm, q["question"]) for q in snapshot["questions"]]
    if arm != REFERENCE:
        texts = [c["text"] for c in snapshot["chunks"]] + texts
    save = lambda: save_arm_cache(cache, args.cache_dir, arm)
    failure = None
    try:
        stats = embed_missing(texts, cache, embedder, meter=meter, dim=DIMENSION, save=save, sleep=sleep,
                              long_tokens=long_tokens)
    except EmbedderUnavailable as exc:
        failure, stats = exc, {"embedded": 0, "calls": 0}
    limit = ARMS[arm][4]
    by_key = {_text_key(c["text"]): c["chunk_id"] for c in snapshot["chunks"]}
    meta.update({"arm": arm, "model": ARMS[arm][1], "tokens": meta["tokens"] + meter.total,
                 "calls": meta["calls"] + meter.calls, "dimensions_honoured": honoured, "wire_dim": wire_dim,
                 "truncated_client_side": not honoured, "context_limit_tokens": limit,
                 "overlong_chunk_ids": sorted(by_key[k] for k, t in long_tokens.items() if t >= limit and k in by_key)})
    write_json(meta_path, meta)
    if failure is not None:
        raise CliError(f"provider unavailable after {RETRIES} attempts ({str(failure).split(':')[0]}); partial cache kept, re-run resumes",
                       EXIT_UNAVAILABLE)
    print(f"embed {arm}: {stats['embedded']} text(s) in {stats['calls']} call(s), cache {len(cache)} vector(s), "
          f"overlong {len(meta['overlong_chunk_ids'])}")
    return stats


def _matrix(chunks, arm: str, vector_cache: EmbedCache):
    import numpy as np

    rows = []
    for c in chunks:
        vec = vector_cache.get(_text_key(c["text"]))
        if vec is None:
            raise CliError(f"{arm}: missing corpus vector for chunk_id {c['chunk_id']}; run embed --arm {arm}")
        rows.append(vec)
    m = np.asarray(rows, dtype=np.float32)
    norms = np.linalg.norm(m, axis=1, keepdims=True)
    return m / np.where(norms == 0, 1, norms)


def _query_vectors(questions, arm: str, cache: EmbedCache) -> dict:
    out = {}
    for q in questions:
        vec = cache.get(_text_key(query_text(arm, q["question"])))
        if vec is None:
            raise CliError(f"{arm}: missing query vector for {q['id']}; run embed --arm {arm}")
        out[q["id"]] = vec
    return out


def compute_arms(snapshot: dict, load_cache, load_seed, gold: dict) -> dict:
    """Score every arm; ``load_cache(arm)`` / ``load_seed()`` are called one arm at a time to bound memory."""
    chunks, questions = snapshot["chunks"], snapshot["questions"]
    postings = build_postings(chunks, snapshot["bm25"])
    arms = {}
    for arm in (*CANDIDATES, REFERENCE):
        cache = load_cache(arm)
        try:
            qvecs = _query_vectors(questions, arm, cache)
        except CliError as exc:
            if arm != REFERENCE:
                raise
            arms[arm] = {"unavailable": str(exc)}  # the reference arm is optional; candidates are not
            continue
        matrix = _matrix(chunks, arm, load_seed() if arm == REFERENCE else cache)
        ranked = retrieve_arm(chunks, matrix, qvecs, questions, postings)
        arms[arm] = {mode: score_ranking(as_run(r, chunks), gold) for mode, r in ranked.items()}
        del cache, matrix
    return arms


def build_report(arms: dict, questions: list[dict], gold: dict, snapshot: dict, metas: dict, probe: dict,
                 baseline: dict | None, date: str, *, seed: int = 0, reference_note: str | None = None) -> dict:
    ids = [q["id"] for q in questions]
    types = {q["id"]: q["question_type"] for q in questions}
    strata = {"alqac": [i for i in ids if types[i] == "alqac"], "self_written": [i for i in ids if types[i] != "alqac"]}
    live = {arm: v for arm, v in arms.items() if "unavailable" not in v}
    primary = {arm: [live[arm]["hybrid"][i]["recall50"] for i in ids] for arm in live}
    decision = decide(primary["qwen"], primary["bge"], primary.get(REFERENCE), seed=seed,
                      reference_note=reference_note or "3-large arm unavailable")
    hits = {arm: [live[arm]["hybrid"][i]["hit50"] for i in ids] for arm in live}
    report = {
        "label": "embedding-bakeoff", "date": date, "git_commit": _git_head(), "n": len(ids),
        "n_chunks": len(snapshot["chunks"]), "bm25": snapshot["bm25"],
        "rule": {"primary": "hybrid Recall@50 (RRF k=60, legs top-100), article mode", "qwen_min_delta": QWEN_MIN_DELTA,
                 "reference_tolerance": REFERENCE_TOLERANCE},
        "note": "Every arm embeds the raw question (no LLM split); absolute numbers are not V3 numbers.",
        "arms": {arm: {mode: {"overall": mean_of(arms[arm][mode]),
                              **{name: mean_of(arms[arm][mode], members) for name, members in strata.items()}}
                       for mode in ("dense", "hybrid")} if arm in live else dict(arms[arm]) for arm in arms},
        "decision": decision,
        "mcnemar_hit50_hybrid_bge_vs_qwen": mcnemar(hits["bge"], hits["qwen"]),
        "paired_secondary": {
            f"{m}_{mode}": paired_bootstrap([arms["bge"][mode][i][m] for i in ids], [arms["qwen"][mode][i][m] for i in ids],
                                            seed=seed) for mode in ("dense", "hybrid") for m in ("recall5", "mrr10", "recall50")},
        "overlong": {arm: {"limit_tokens": meta.get("context_limit_tokens"), "count": len(meta.get("overlong_chunk_ids", [])),
                           "chunk_ids": meta.get("overlong_chunk_ids", [])} for arm, meta in metas.items()},
        "suspect_long_chunks": len(snapshot.get("suspect_long_chunk_ids", [])),
        "dimensions": {arm: {"native_dim": p.get("native_dim"), "honoured": p.get("dimensions_honoured")} for arm, p in probe.items()},
        "cost": {arm: {"tokens": meta.get("tokens"), "est_usd": (meta.get("tokens") or 0) / 1e6 * PRICE_PER_M_TOKENS.get(arm, 0.0)}
                 for arm, meta in metas.items()},
    }
    if baseline is not None:
        report["headroom"] = headroom(baseline, {a: live[a]["hybrid"] for a in live}, types)
    return report


def _git_head() -> str | None:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=_REPO_ROOT, capture_output=True, text=True,
                              timeout=10).stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def _fmt(x) -> str:
    return "n/a" if x is None else f"{x:.4f}"


def render_markdown(report: dict) -> str:
    d, lines = report["decision"], []
    lines += [f"# Embedding bake-off: BGE-M3 vs Qwen3-Embedding-8B, 3-large reference - {report['date']}", "",
              f"n = {report['n']} answerable Dev questions, paired; {report['n_chunks']} article_bc chunks; "
              f"git {report['git_commit']}. {report['note']}", "",
              f"Outcome: **{d['outcome']}** (picked {d['picked']}). Rule: {report['rule']['primary']}; Qwen iff delta >= "
              f"+{QWEN_MIN_DELTA} and the bootstrap 95% CI lower bound > 0; keep 3-large if the pick trails it by >= "
              f"{REFERENCE_TOLERANCE}.", "",
              "| Arm | Mode | Stratum | n | Recall@5 | MRR@10 | Recall@50 |", "|---|---|---|---:|---:|---:|---:|"]
    for arm, modes in report["arms"].items():
        if "unavailable" in modes:
            lines.append(f"| {arm} | unavailable | {modes['unavailable']} | | | | |")
            continue
        for mode, strata in modes.items():
            for name, m in strata.items():
                lines.append(f"| {arm} | {mode} | {name} | {m['n']} | {_fmt(m['recall5'])} | {_fmt(m['mrr10'])} | {_fmt(m['recall50'])} |")
    b = d["delta_qwen_minus_bge"]
    lines += ["", f"Primary (hybrid Recall@50): qwen {_fmt(d['primary']['qwen'])}, bge {_fmt(d['primary']['bge'])}, "
              f"3-large {_fmt(d['reference_primary'])}. Qwen - BGE delta {b['diff']:+.4f}, 95% CI [{b['ci_low']:+.4f}, "
              f"{b['ci_high']:+.4f}], p {b['p_value']:.4f}. Picked minus 3-large: {_fmt(d['picked_minus_reference'])}. "
              f"3-large check: {d.get('reference_check', 'evaluated')}.",
              f"McNemar on hybrid hit@50 (BGE vs Qwen): {report['mcnemar_hit50_hybrid_bge_vs_qwen']}", "",
              "| Qwen - BGE | Delta | CI low | CI high | p |", "|---|---:|---:|---:|---:|"]
    for name, r in report["paired_secondary"].items():
        lines.append(f"| {name} | {r['diff']:+.4f} | {r['ci_low']:+.4f} | {r['ci_high']:+.4f} | {r['p_value']:.4f} |")
    lines += ["", "Over-long chunks (token usage of chunks embedded alone, at or above the model context):"]
    for arm, o in report["overlong"].items():
        lines.append(f"- {arm}: {o['count']} over {o['limit_tokens']} tokens {o['chunk_ids']}")
    lines.append(f"- chunks flagged for solo measurement (> {SUSPECT_CHARS} chars): {report['suspect_long_chunks']}")
    lines += ["", "Dimensions: " + "; ".join(f"{a}: native {v['native_dim']}, `dimensions` honoured {v['honoured']}"
                                             for a, v in report["dimensions"].items()),
              "Cost: " + "; ".join(f"{a}: {v['tokens']} tokens (~${v['est_usd']:.3f})" for a, v in report["cost"].items())]
    h = report.get("headroom")
    if h:
        lines += ["", f"Headroom: follow_up/version/table misses (recall@5 < 1) of the 2026-11-07 V3 run, n = {h['n']} "
                  f"{h['by_type']}. Share with gold in the arm's hybrid top-50:", "",
                  "| Arm | Any gold in top-50 | All gold in top-50 |", "|---|---:|---:|"]
        for arm, v in h["arms"].items():
            lines.append(f"| {arm} | {_fmt(v['any_gold_in_top50'])} | {_fmt(v['all_gold_in_top50'])} |")
    return "\n".join(lines) + "\n"


def cmd_score(args, env, env_file) -> dict:
    snapshot = read_snapshot(args.cache_dir)
    questions, gold = load_questions(args.dev)
    if [q["id"] for q in questions] != [q["id"] for q in snapshot["questions"]]:
        raise CliError("prepare snapshot and Dev questions differ; re-run prepare")
    for q, s in zip(questions, snapshot["questions"]):
        q["sparse"] = s.get("sparse")
    snapshot["questions"] = questions
    arms = compute_arms(snapshot, lambda arm: load_arm_cache(args.cache_dir, arm),
                        lambda: load_seed_cache(args.seed_cache), gold)
    metas = {}
    for arm in (*CANDIDATES, REFERENCE):
        meta_path = args.cache_dir / f"embed-{arm}.meta.json"
        if arm == REFERENCE and not meta_path.is_file():
            continue
        metas[arm] = read_json(meta_path)
    baseline = read_json(args.baseline) if args.baseline.is_file() else None
    report = build_report(arms, questions, gold, snapshot, metas, read_probe(args.cache_dir), baseline, args.date,
                          reference_note=args.reference_note)
    write_json(args.runs_dir / f"embed-bakeoff-{args.date}.json", report)
    (args.runs_dir / f"embed-bakeoff-{args.date}.md").write_text(render_markdown(report), encoding="utf-8", newline="\n")
    print(f"score: outcome {report['decision']['outcome']} (picked {report['decision']['picked']}); "
          f"wrote embed-bakeoff-{args.date}.{{json,md}}")
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cache-dir", type=Path, default=CACHE_DIR)
    parser.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    parser.add_argument("--dev", type=Path, default=DEV_QUESTIONS)
    parser.add_argument("--seed-cache", type=Path, default=SEED_CACHE)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("probe")
    prepare = sub.add_parser("prepare")
    prepare.add_argument("--db-env", default=DEFAULT_DB_ENV, metavar="NAME",
                         help="name of the variable holding the DB DSN (default %(default)s)")
    embed = sub.add_parser("embed")
    embed.add_argument("--arm", choices=tuple(ARMS), required=True)
    score = sub.add_parser("score")
    score.add_argument("--date", default=Date.today().isoformat())
    score.add_argument("--baseline", type=Path, default=BASELINE_RUN)
    score.add_argument("--reference-note", default=None, help="why the 3-large arm is unavailable, if it is")
    score.add_argument("--runs-dir", type=Path, default=RUNS)
    return parser


def main(argv=None, *, environ=None, embedder_factory=None, open_db=None, http_post=None, sleep=time.sleep) -> int:
    env = dict(os.environ if environ is None else environ)
    try:
        args = build_parser().parse_args(argv)
        if args.command == "score":
            Date.fromisoformat(args.date)
        if args.command == "probe":
            cmd_probe(args, env, args.env_file, http_post)
        elif args.command == "prepare":
            cmd_prepare(args, env, args.env_file, open_db)
        elif args.command == "embed":
            cmd_embed(args, env, args.env_file, embedder_factory, sleep)
        else:
            cmd_score(args, env, args.env_file)
    except CliError as exc:
        print(f"embed_bakeoff: {exc}", file=sys.stderr)
        return exc.exit_code
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
