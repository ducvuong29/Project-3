---
title: 'Embedding bake-off: BGE-M3 vs Qwen3-Embedding-8B (offline, Dev, retrieval-only)'
type: 'feature'
created: '2026-11-08'
status: 'in-progress'
route: 'dispatch'
baseline_commit: '0e060b3e8c02af439c62d8a8f02eaa744f5ea471'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The embedding role is pinned to `text-embedding-3-large`@1024 without the OQ-2 bake-off that addendum §B promised (Qwen3-Embedding-8B vs BGE-M3, 3-large as reference). Public evidence conflicts:
- MMTEB retrieval (vendor-reported): Qwen3-8B 70.88, 3-large 59.27, BGE-M3 54.60.
- ViRE (EACL 2026), Vietnamese legal, dense-only MRR@10: ALQAC BGE-M3 94.14, Qwen3-0.6B 90.44, 3-large 90.13; Zalo BGE-M3 88.52, Qwen3-0.6B 87.48, 3-large 87.10. Qwen3-8B was not measured.

Both candidates are on DeepInfra (the reranker's provider) at about $0.01/1M tokens and fit `halfvec(1024)` without a migration.

**Approach:** One offline script embeds the production V3 chunk texts and the 484 answerable Dev questions with each candidate. It runs exact (brute-force) cosine search in memory and scores article-mode retrieval against the Dev qrels. 3-large is a free reference arm, read from the existing seed embed cache. No Qdrant, no Supabase writes, no reranker, no LLM. Total API cost is estimated below $0.5.

**Headroom note (measured, 2026-11-07, `hybrid-gate-v3-rerank-nothink-2026-11-07.json`):** the current V3 pipeline (3-large + BM25 + RRF + 4B rerank) already reaches Recall@5 0.947 and MRR 0.933 on the same 484 items (ALQAC 0.978). Misses concentrate in `follow_up` (0.73), `version` (0.74) and `table` (0.40), which are probably not embedding-limited. The bake-off reports whether each arm puts those golds into the top-50 pool, so this is settled by data.

**Proposed decision rule (owner to approve before the run):**
- Primary metric: hybrid (dense + BM25, RRF k=60) article-mode **Recall@50**, which is the candidate pool fed to the reranker (`rerank_pool_size: 50`). n=484 paired.
- Pick **Qwen3-8B** iff the mean delta (Qwen − BGE) ≥ +0.02 **and** the paired-bootstrap 95% CI lower bound is > 0. Otherwise pick **BGE-M3**, the simpler model: no query instruction, native 1024 dims, smaller.
- If the picked model's primary metric is ≥ 0.02 below 3-large, the outcome is `owner_decision_keep`: the recommendation is to keep 3-large.
- Secondary metrics are descriptive only: dense-only Recall@5, MRR@10 and Recall@50, plus per-stratum results (ALQAC 343 vs self-written 141).

</frozen-after-approval>
## Boundaries & Constraints

**Always:**
- Dev only: `load_qrels("work/questions/eval_v2/dev.json", mode="article")`, unanswerable skipped, n=484.
- Corpus = live `article_bc` chunks (`documents.status='ready' AND deleted_at IS NULL`) read-only from the Dev DB. `sha256(text)` must hit `corpus/cache/embed_cache.json` (3-large) for 100% of chunks, else exit 2. That proves the texts are the production embed input.
- Mirror V3 retrieval: per-leg top 100 (`retrieve_top_k`), RRF k=60, pool 50, question-date window via `rag.effective.effective_status_at` (in force only). BM25 docs via `document_vector` from `chunk_terms` + `corpus_versions` k1/b/avgdl; query via `sparse_query` with `InMemoryTermLookup` built from `vocab` and df over the live chunks.
- Exact cosine on L2-normalized 1024-dim vectors. Qwen3: send `dimensions: 1024` if honoured (probe), else truncate then normalize. Qwen3 query prefix as in Intent; no prefix for documents, BGE-M3 or 3-large.
- Candidate vectors cached with `EmbedCache` under `corpus/cache/bakeoff/` (gitignored); a re-run makes no API call for cached texts.
- Keys (`DEEPINFRA_API_KEY`, `OPENAI_API_KEY`, `DEV_DATABASE_URL`) are consumed in-process only: environment first, else `scripts/wake_services.load_env_file` on the repo dotenv. Names only in any output, error or artifact.

**Never:** no change to `models.yaml`, the `Embedder` port, production adapter behaviour (a backwards-compatible opt-out of `dimensions` is allowed if the probe needs it), Qdrant, Supabase writes, migrations, planning docs, frozen eval artifacts or the Test split; no reranker or LLM calls; no query split (raw questions; paired comparison stays fair, absolute numbers are not V3's).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Normal run | caches empty | embeds corpus + questions per arm, writes report | N/A |
| Re-run | caches full | 0 API calls, identical metrics | N/A |
| Text drift | a chunk sha misses the 3-large cache | — | exit 2 with count + first chunk_id |
| Over-long chunk | chunk > 8,192 tokens | counted in report; provider truncation accepted | N/A |
| `dimensions` unsupported | provider rejects/ignores it | truncate + normalize, recorded in report | N/A |
| Provider failure | timeout/5xx after retries | cache kept | exit 4; re-run resumes |
| Missing key | variable unset | — | exit 2 naming the variable only |

## Code Map

- `eval/tools/embed_bakeoff.py` -- NEW. Subcommands `probe`, `prepare`, `embed --arm {bge,qwen,openai}`, `score`. An unreviewed draft (~37 KB) already exists from an aborted run: verify it line by line against this spec, keep what conforms, fix the rest.
- `api/adapters/embed/openai.py:54` -- `OpenAIEmbedder(config, api_key, *, base_url=...)`; always sends `dimensions` (`:76-81`), normalizes when `config.normalize`; no batching (caller loops `batch_size`). DeepInfra base URL `https://api.deepinfra.com/v1/openai`; models `BAAI/bge-m3`, `Qwen/Qwen3-Embedding-8B`.
- `api/config/models.py:30` -- `EmbeddingConfig(provider, model, dimension, normalize, batch_size)`, constructed directly.
- `api/rag/ingest/stages.py:318,401` -- `EmbedCache.load/get/put/save`, `_text_key`.
- `api/rag/ingest/sparse.py:29-` -- `Bm25Params`, `document_vector`, `query_vector`, `idf`; `api/rag/query_terms.py:74,95` -- `InMemoryTermLookup`, `sparse_query`; `api/rag/text.py:90` -- `tokenize`.
- `api/rag/effective.py:33` -- `effective_status_at` (expiry inclusive).
- `api/db/migrations/0005_corpus_schema.sql` -- `documents`, `chunks`, `vocab`, `chunk_terms(chunk_id, tokenizer, dl, counts)`, `corpus_versions`.
- `eval/tools/eval_retrieval.py` -- `load_qrels`, `retrieval_metrics(run, gold, k)` (run = `{qid: [chunk dicts with law_id, article_ids]}`), `mean_metrics`, `paired_bootstrap`, `mcnemar`.
- `eval/runs/hybrid-gate-v3-rerank-nothink-2026-11-07.json` -- `per_query` for the follow_up/version/table miss analysis.

## Tasks & Acceptance

**Execution:**
- [ ] `eval/tools/embed_bakeoff.py` -- implement per spec, style of `hybrid_gate.py` (docstring usage + exit codes 0/2/4) -- the experiment.
- [ ] `eval/tests/test_embed_bakeoff.py` -- offline tests for every I/O row plus RRF, date window, truncate+normalize, the three decision branches -- no network or DB.
- [ ] Commit code, then live (Dev, sequential, stop on failure): `probe`, `prepare`, `embed` ×3, `score` -- report `eval/runs/embed-bakeoff-<date>.{json,md}`; commands, cost and outcome in Implementation Notes.

**Acceptance Criteria:**
- Given the run, then the report states n=484 paired; per arm dense and hybrid Recall@5, MRR@10, Recall@50; Qwen − BGE delta with bootstrap 95% CI and McNemar on hit@50; ALQAC vs self-written strata; over-long count; outcome under the Intent rule.
- Given the 2026-11-07 V3 misses in follow_up/version/table, then the report gives the share whose gold is in each arm's hybrid top-50.
- Given the suites, then they pass, `verify_freeze.py` is OK, and no file outside `eval/tools/`, `eval/tests/`, `eval/runs/` and this spec changed.

## Implementation Notes

## Spec Change Log

## Review Triage Log

## Verification

**Commands:**
- `uv run --locked --project api pytest -q eval/tests` -- pass
- `python -m pytest -q tests` (repo root) -- pass
- `python scripts/eval_v2/verify_freeze.py` (from `work/`) -- OK
- `PYTHONPATH=api:eval/tools uv run --project api python eval/tools/embed_bakeoff.py probe` -- dims and `dimensions` support reported, no secret in output
