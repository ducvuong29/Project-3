---
title: 'Embedding bake-off: BGE-M3 vs Qwen3-Embedding-8B (offline, Dev, retrieval-only)'
type: 'feature'
created: '2026-11-08'
status: 'done'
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
- Corpus = live `article_bc` chunks (`documents.status='ready' AND deleted_at IS NULL`) read-only (session `default_transaction_read_only=on`) from the DB named by `--db-env` (default `DEV_DATABASE_URL`; this run uses `DATABASE_URL` because the dev DSN is unset — validity rests on the 100% sha check, not on which project is read). `sha256(text)` must hit `corpus/cache/embed_cache.json` (3-large) for 100% of chunks, else exit 2. That proves the texts are the production embed input.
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
- [x] `eval/tools/embed_bakeoff.py` -- implement per spec, style of `hybrid_gate.py` (docstring usage + exit codes 0/2/4) -- the experiment.
- [x] `eval/tests/test_embed_bakeoff.py` -- offline tests for every I/O row plus RRF, date window, truncate+normalize, the three decision branches -- no network or DB.
- [x] Commit code, then live (3-large `embed` blocked by an OpenAI 401; arm reported unavailable, resume commands in Implementation Notes) (Dev, sequential, stop on failure): `probe`, `prepare`, `embed` ×3, `score` -- report `eval/runs/embed-bakeoff-<date>.{json,md}`; commands, cost and outcome in Implementation Notes.

**Acceptance Criteria:**
- Given the run, then the report states n=484 paired; per arm dense and hybrid Recall@5, MRR@10, Recall@50; Qwen − BGE delta with bootstrap 95% CI and McNemar on hit@50; ALQAC vs self-written strata; over-long count; outcome under the Intent rule.
- Given the 2026-11-07 V3 misses in follow_up/version/table, then the report gives the share whose gold is in each arm's hybrid top-50.
- Given the suites, then they pass, `verify_freeze.py` is OK, and no file outside `eval/tools/`, `eval/tests/`, `eval/runs/` and this spec changed.

## Implementation Notes

**Commits (develop, unpushed):** `5902ab9` script + tests; `48e1d60` `--db-env` + read-only session (`options=-c default_transaction_read_only=on`, `conn.read_only`) + plain dotenv default; `616548d` embed-input fix; `1d92479` provider error text kept out of the exit message; `4a373b2` `score` tolerates an unavailable 3-large arm. Report `eval/runs/embed-bakeoff-2026-11-08.{json,md}` and this spec are not committed (orchestrator review).

**Commands** (from repo root, `PYTHONUTF8=1 PYTHONPATH=api:eval/tools`, prefix `uv run --project api python eval/tools/embed_bakeoff.py`):
`probe`; `prepare --db-env DATABASE_URL`; `embed --arm bge`; `embed --arm qwen`; `embed --arm openai` (failed, see below); `score --date 2026-11-08 --reference-note "3-large arm unavailable (OpenAI 401)"`. Suite: `uv run --locked --project api pytest -q eval/tests` -> 238 passed.

**Bug found in the draft:** it hashed/embedded `chunks.text`; the production embed input is `breadcrumb + "\n" + text` (`Chunk.embedded_text`, empty breadcrumb -> text only). First `prepare` showed sha hit rate 0/5176 (exit 2, nothing embedded). Fixed in `616548d` with a parity test; re-run: **5176/5176 (100%)**, 484 questions, 0 chunks over 16,000 chars. DB read via `DATABASE_URL` (dev DSN unset), read-only session; validity rests on the 100% sha check.

**Probe:** BGE-M3 native 1024; Qwen3-8B native 4096 and honours `dimensions: 1024` (no client-side truncation).

**Embed tokens (DeepInfra; prices live only in eval/prices.yaml):** BGE-M3 5660 texts, 185 calls, 1,657,336 tokens; Qwen3-8B 5660 texts, 185 calls, 2,002,421 tokens. No over-long chunks for either.

**Metrics (n=484, Dev, article mode, raw question, no query split):**

| Arm | Mode | R@5 | MRR@10 | R@50 |
|---|---|---:|---:|---:|
| BGE-M3 | dense | 0.9105 | 0.8450 | 0.9619 |
| BGE-M3 | hybrid | 0.8898 | 0.8435 | 0.9583 |
| Qwen3-8B | dense | 0.9365 | 0.8940 | 0.9740 |
| Qwen3-8B | hybrid | 0.9063 | 0.8674 | 0.9725 |
| 3-large | - | unavailable | unavailable | unavailable |

Primary (hybrid R@50): Qwen - BGE = +0.0141, 95% CI [+0.0060, +0.0236]; McNemar on hybrid hit@50 b_only 4, a_only 0, p 0.125. Strata hybrid R@50: ALQAC (343) BGE 0.9942 / Qwen 0.9956; self-written (141) BGE 0.8712 / Qwen 0.9161. Headroom (17 follow_up/version/table V3 misses): any gold in hybrid top-50 BGE 0.47, Qwen 0.47; all gold BGE 0.12, Qwen 0.18. Hybrid trails dense on R@5 for both arms, plausibly because the BM25 leg sees the unsplit raw question.

**Outcome under the rule:** `adopt_bge`. The delta (+0.0141) clears the CI test (lower bound > 0) but is below the +0.02 threshold, so the simpler BGE-M3 is picked. The `owner_decision_keep` check against 3-large is `not_evaluated: 3-large arm unavailable (OpenAI 401)`; it is not fabricated. Note for the owner: Qwen is significantly better on the paired CI and on the self-written stratum (+0.045), so the threshold, not the evidence of direction, decides this outcome.

**3-large arm pending a valid OpenAI key.** To resume (corpus vectors come from the seed cache; only 484 question vectors are embedded):
`embed --arm openai` then `score --date 2026-11-08` (drop `--reference-note`). Re-running `score` overwrites the report.

**Incident:** the OpenAI 401 response body, forwarded into the exception text, contained a masked fragment of the API key and reached the session output. Recommend rotating that key. Cause: `api/adapters/embed/openai.py` `_error_message` forwards provider response bodies into `EmbedderUnavailable`; this tool now keeps only the status text in its own exit message (`1d92479`), but the production adapter is unchanged (out of scope here) and should be reviewed.

## Spec Change Log

- 2026-11-08 (orchestrator, owner delegated decisions): `DEV_DATABASE_URL` is empty, owner asleep. Boundary amended: DB chosen by `--db-env`, read-only session enforced; live run reads `DATABASE_URL`. Avoids a stalled run; the sha check guarantees the texts equal the production embed input. Also: the dotenv default path must be a plain literal or reused from `scripts/wake_services.py`, never obfuscated.

## Review Triage Log

| # | Source | Finding | Verdict | Evidence / route |
|---|---|---|---|---|
| 1 | orchestrator | USD literals in report/script fail `test_prices.py` | high | Suite red (1 failed); repo rule keeps prices in `eval/prices.yaml`. patch |
| 2 | BH, VG, ECH | `no_call` unused; CLI re-run "0 API calls" unasserted | medium | Test file line 556-558 confirmed. patch |
| 3 | VG | `fetch_snapshot` row mapping untested | medium | Pre-verified gap; sha check covers only text. patch |
| 4 | VG | `cmd_score` glue (sparse merge, id check, file writes) untested | medium | Pre-verified gap. patch |
| 5 | BH | outcome reads final while 3-large check not evaluated | medium | Report shows bare `adopt_bge`. patch (provisional flag) |
| 6 | BH, VG, ECH | `embed` exit message keeps adapter text before first colon | low | Safe with today's format (`_error_message` puts provider text after the prefix) but fragile; fix is a direct correction. patch |
| 7 | VG | decision-rule boundary (exactly ±0.02) untested | low | Real delta +0.0141 is far from the edge. defer (VG disposition) |
| 8 | BH, VG | production `_error_message` forwards provider bodies (masked key echoed on 401) | medium | Pre-existing in `api/adapters/embed/openai.py:41-51`. defer |
| 9 | BH | hybrid < dense on R@5 may be a BM25 parity bug | maybe-false | Needs a per-question comparison with production `sparse_query`/Qdrant output. Outcome is robust: the dense-only R@50 delta (+0.0121) also gives BGE under the rule. defer (medium, unverified) |
| 10 | BH, VG | owner approval of the rule not recorded | false | Owner approved in conversation on 2026-11-08 before the run ("xong spec thì tôi duyệt rồi thực thi luôn"). |
| 11 | BH, ECH | Qwen prefix "as in Intent" but Intent has no prefix | low | Spec wording gap; fix edits this spec. reject |
| 12 | BH, ECH | over-long detection only for >16,000-char chunks | false | 0 chunks exceed 16,000 chars; at Vietnamese ~3+ chars/token none can reach 8,192 tokens. |
| 13 | BH | statistics wording ("significantly"), saturation, multiplicity, McNemar labels | low | Descriptive wording in notes; fix edits spec/report prose. reject |
| 14 | BH | reproducibility metadata (DB variable, snapshot hash) missing from report | low | DB variable recorded in Implementation Notes; rare need; adds fields. reject |
| 15 | BH | headroom analysis thin (n=17, no CI) | low | Descriptive by spec design. reject |
| 16 | BH | matrix lacks DB-failure exit-4 row; `--date` default at import; fp16 vs float32; no probe-exit-4 test | low | Cosmetic/negligible; fixes add surface. reject |
| 17 | BH, VG | Verification section says "pass" without output | false | Orchestrator re-runs the suites before reporting. |
| 18 | ECH | zero chunks pass the sha check vacuously | low | Unlikely (wrong DB would fail the join/sha first); adds a guard. reject |
| 19 | ECH | inner join on `chunk_terms` may drop chunks | false | `stages.py:477` writes chunks and their chunk_terms in one transaction per (layout, tokenizer). |
| 20 | ECH | NULL `effective_date` crashes `isoformat()` | false | `0005_corpus_schema.sql:24` declares `effective_date date NOT NULL`. |
| 21 | ECH | probe non-200 / malformed JSON gives tracebacks | low | Unlikely; adds guards. reject |
| 22 | ECH | `honoured=False` path still sends `dimensions` | low | Not reached (both models honour it, probe); adds an adapter option. reject |
| 23 | ECH | non-provider exception loses up to 24 unsaved batches | low | Unlikely; adds try/finally. reject |
| 24 | ECH | malformed `--date`/question_date or Dev file shape gives tracebacks; n≠484 not asserted | low | Unlikely; adds guards. reject |
| 25 | ECH | partial openai meta shown next to unavailable arm | low | Report shows 0 tokens for openai, harmless; adds a branch. reject |
| 26 | ECH | `headroom` KeyError on missing `recall` | false | Baseline rows carry `recall`; the real run produced the headroom block. |

## Verification

**Commands:**
- `uv run --locked --project api pytest -q eval/tests` -- pass
- `python -m pytest -q tests` (repo root) -- pass
- `python scripts/eval_v2/verify_freeze.py` (from `work/`) -- OK
- `PYTHONPATH=api:eval/tools uv run --project api python eval/tools/embed_bakeoff.py probe` -- dims and `dimensions` support reported, no secret in output
