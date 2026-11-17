---
title: 'Story 4.3: Stage Cache, Cost Control & Per-Arm Latency'
type: 'feature'
created: '2026-11-17'
status: 'done'
baseline_commit: '1a5d43d9f70cf815cfa6b4397f6bbc97254cccce'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-4-context.md'
  - '{project-root}/_bmad-output/planning-artifacts/architecture/architecture-RAG-2026-10-16/ARCHITECTURE-SPINE.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `StageCache` (`api/rag/stage_cache.py`) is a pass-through that only reports zero hits, so re-running a Rung re-pays every stage. `cost_usd` prices a peak-tier, cache-miss upper bound that ignores embed and rerank, and there are no per-arm percentile or cold-start scripts or peak-hour warning.

**Approach:** Make the stage cache real behind the one existing `cache.run` seam, with AD-16 prefix-chain keys and a Supabase `stage_cache` table. Add tier-aware, per-stage `cost_usd` from `eval/prices.yaml`, a peak-hour warning in the runner, and `eval/cost_latency.py` / `eval/latency.py`, which refuse `stage_cache=true`.

**Decisions (owner, 2026-11-17):**
- Retrieval legs follow "A-obs". The product retrieval path is unchanged: one fused Qdrant `query_points` call. Its result is cached as an extra stage row, `retrieve`. Only eval-privileged requests with `stage_cache=true` or `debug=true` also run two single-leg queries, dense top-100 and sparse top-100. These are observation data only. They are cached as `retrieve_dense` and `retrieve_sparse`, and with `debug` they are emitted as debug stages `dense` and `sparse`, which closes the 4.2a deferral. They never feed rerank. A full item therefore writes 8 rows, not the 7 listed in the epics AC. This is a deliberate AC deviation, and the epics text is updated only with owner approval.
- No prod cache in 4.3. The cache stays eval-only per AD-16.

## Boundaries & Constraints

**Always:**
- The cache is honoured only for an `X-Eval-Key` request with `stage_cache=true` on a named frozen corpus. Otherwise the store is never read or written and `cache_hits={}`.
- Cached stages: `split, embed, retrieve, retrieve_dense, retrieve_sparse, rerank, generate, ground`. `gate` has a key but no row: it is a pure function of the cached rerank score.
- The prod request path makes exactly one Qdrant query per Part, the same as today. Leg queries run only under eval privilege.
- `stage_cache=true` and `false` give identical events except `usage` (answer, verdict, citation, order).
- Only successful results are cached. `ParseFailure`, exceptions and degraded rerank are never stored.
- A hit adds no tokens, calls no provider and is reported as `cache_hits[stage]=1`.
- A store read or write failure is a miss and a log line. It never changes the response.
- Keys are SHA-256 hex over canonical JSON. Upstream prefix hashes chain into downstream ones.
- Prices come only from `eval/prices.yaml`. Token counts do not depend on prices.
- Latency and cost-latency scripts always run `stage_cache=false`.

**Never:**
- Never use the global `config_hash` in a key.
- Never cache for `prod` or admin requests, or on `corpus_version=live`.
- Never read `stage_cache` in a prod request.
- Never edit applied migrations, frozen eval files or `work/corpus/manifest.csv`.
- No TTL job, cache admin UI, rewrite or history key (Story 5.1 owns it) and no price scraping.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Full run, cold | eval key, `stage_cache=true`, V5b, frozen corpus | 8 rows written; `cache_hits` all 0 | N/A |
| Replay | same item and config again | `cache_hits` = 8; 0 provider calls; 0 Qdrant queries | N/A |
| Gate-only change | only `refusal_threshold` differs | split to rerank and generate hit; only the gate is recomputed | N/A |
| Fusion-only change | only `rrf_k` differs | split, embed and both legs hit; `retrieve` and everything downstream miss | N/A |
| Date change | other `question_date` | split and embed hit; `retrieve`, legs, rerank, generate, ground miss | N/A |
| Prod request | no eval key, any flags | one fused Qdrant query per Part, no leg queries, no store access | N/A |
| ParseFailure / degraded | split parse failure, rerank degraded | no row written | next run recomputes |
| Same id, different question text | stored input hash differs | miss, no overwrite, log `stage_cache_input_mismatch` | N/A |
| Missing `question_id` | eval `stage_cache=true`, no id | standard 422 | N/A |
| Store unavailable | DB error on read or write | miss; pipeline continues | warning log |
| Latency with cache | `--stage-cache true` | exit 1, stderr `latency_requires_cache_off` | N/A |

</frozen-after-approval>

## Code Map

- `api/adapters/search_index/qdrant.py:213` -- the fused `query_points` call (dense and sparse prefetch, RRF inside Qdrant). Keep it as the product path, unchanged. Add a single-leg search method on the `SearchIndex` port and adapter for the eval-only observation legs.

- `api/rag/stage_cache.py` -- pass-through `StageCache.run(stage, call)`; becomes keyed store-backed cache. Keep the `run` call shape.
- `api/rag/pipeline.py` -- 11 `cache.run` call sites. Labels today: `split_parts`, one `retrieve` for tokenize/embed/search, plus `hydrate`, `context`, `compose`, `lang_check`, `gate`. `PipelineEnv` lacks a corpus fingerprint and `AskInput` lacks a question id. Tokens are counted at lines ~640-1040.
- `api/rag/stages/{rerank,gate,ground}.py` -- `rerank_parts` drops `RerankResult.usage`. `gate` is a pure function. `ground()` mixes the checker call with mode selection (needs a seam so the verdicts are cacheable).
- `api/rag/config.py`, `api/rag/prompts.py` -- `RungConfig` fields, `config_hash`; `prompt_sha256(name)` gives per-prompt hashes (`prompt_set_hash` is too coarse).
- `api/app/ask_gate.py`, `api/rag/contracts.py` (`AskRequest`), `api/app/deps/ask.py` (`build_env`, `_named_version` fingerprint, `services.conn` autocommit) -- eval-only field plumbing and the store connection.
- `api/db/migrations/0012_eval_runs_results.sql` -- RLS deny-by-default template. Next number is 0013. Guards: `api/tests/test_migrations.py:46`, `tests/test_repo_layout.py:204`.
- `eval/runner/{plan,cost,runner}.py` -- `build_plan` hardcodes `stage_cache:false` and sends no id. `cost.aggregate` is peak-only. `run()` has an injectable `now`.
- `eval/tools/prices.py`, `eval/prices.yaml` -- exist already (4.1). The loader and `cost_usd` hardcode split/generate/ground and omit embed and rerank.
- `eval/tools/week4_checkpoint.py` -- `nearest_rank`, `aggregate_latency`, `LatencySample`, `TIMING_KEYS`. Reuse, do not fork or edit. `eval/tools/ask_client.py` -- `stream_ask`. `eval/fixtures/latency30.json` -- 30 ids.
- `api/tests/test_pipeline.py:2138`, `api/tests/test_stream_contract.py:1415` -- assert the old all-zero `cache_hits` keys; update.

## Tasks & Acceptance

**Execution:**
- [x] Before coding, invoke skills `supabase-postgres-best-practices` (migration), `python-testing-patterns` (tests) and, for retrieval legs, `qdrant-search-quality` (AGENTS.md rule).
- [x] `api/db/migrations/0013_stage_cache.sql` -- `stage_cache(key text PK CHECK 64 lowercase hex, stage text NOT NULL, payload jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now())`; RLS enabled, `REVOKE ALL ... FROM anon, authenticated`, no policy; no extra index. Update the migration lists in `api/tests/test_migrations.py` and `tests/test_repo_layout.py`, and add a schema/RLS test.
- [x] `api/rag/stage_keys.py` -- pure `prefix_hashes(config, prompts_dir) -> dict[stage, hex]` chained per Design Notes, and `stage_key(stage, prefix, question_id, fingerprint, question_date|None)`. Test: every `RungConfig` field is classified, so a new field fails until classified.
- [x] `eval/fixtures/cache/key.golden.json` -- inputs plus pinned hex keys for each stage and the AC deltas. Written once by a tiny generator script, then reviewed by hand.
- [x] `api/rag/stage_cache.py` -- `StageStore` protocol with a Postgres impl (`SELECT`; `INSERT ... ON CONFLICT (key) DO NOTHING`) and an in-memory spy for tests. `StageCache.run(stage, call, *, payload_codec=None)` returns the hit or runs and stores. `hits` holds only cacheable stages (0 or 1). Disabled means no store access.
- [x] `api/rag/contracts.py`, `api/app/ask_gate.py`, `api/openapi.json` -- additive eval-only `question_id`, honoured only for the eval privilege and required when `stage_cache=true`. Regenerate the contract with `scripts/export_openapi.py`. No `SCHEMA_VERSION` bump, same as `conversation_id`.
- [x] `api/rag/pipeline.py`, `api/app/deps/ask.py` -- `PipelineEnv.corpus_fingerprint` (None on live disables the cache). Rename the labels to the eight row names. Split the retrieve block into `embed` and `retrieve` (the unchanged fused call). Under eval privilege with `stage_cache` or `debug`, add the `retrieve_dense` and `retrieve_sparse` observation legs (top-100, through the new single-leg port method). Their output goes only to the cache and the debug event, never to rerank. Skip token counting on hits. Add `embed_prompt` and `rerank_prompt` token keys (embed estimated with `ports.counter`, rerank from `RerankResult.usage`). Wire the store into `AskServices`.
- [x] `api/rag/stages/ground.py`, `rerank.py` -- extract the checker call into a verdicts function (cached payload = raw verdicts) and keep `ground()` behaviour unchanged. `RerankOutcome` carries rerank usage.
- [x] `eval/prices.yaml`, `eval/tools/prices.py` -- add structured `peak_windows_utc` and `peak_days`. Per-stage price lookup by model id from `api/config/models.yaml`; a missing price is an error. `cost_usd(usage, prices, tier)` returns a per-stage breakdown whose sum is the total.
- [x] `eval/runner/{plan,cost,runner}.py` -- send `question_id`; `--stage-cache` flag (default off); tier chosen from the run start time; `peak_warning(now)` writes to stderr. Update `eval/fixtures/runner/request-dev.json`.
- [x] `eval/cost_latency.py` -- per-arm sequential run (`--arm`, `--stage-cache`, N>=30 from `latency30.json`), p50/p90/p95 via the reused helpers, excluding failed and degraded requests, per-request cost; artifact in `eval/runs/`; records UTC start and a peak flag.
- [x] `eval/latency.py` -- cold-start probes (`--repeats`, `--wait-seconds`, injectable sleep and clock) reported apart from the percentiles. Same `--stage-cache` guard as `cost_latency.py`.
- [x] Tests (`api/tests/test_stage_cache.py`, `api/tests/test_stage_keys.py`, `api/integration_tests/test_stage_cache_dev.py`, `eval/tests/test_cost_latency.py`, `eval/tests/test_latency.py`, `eval/tests/test_prices.py`, `eval/tests/test_runner_plan.py`) -- cover every AC below and the I/O matrix; provider fakes count calls.

**Acceptance Criteria:**
- Given migration 0013 applied, when inspected, then `stage_cache(key, stage, payload, created_at)` exists with `key` as PK and RLS enabled with no policy.
- Given the golden inputs, when keys are computed, then they equal the hex in `key.golden.json`.
- Given one generation-prompt field changed, then the retrieval keys are unchanged and the generate key changes.
- Given `refusal_threshold` changed, then only the gate key changes.
- Given two `question_date` values, then the split key is equal and the retrieve keys differ.
- Given a full V5b item on an eval request with `stage_cache=true`, then the table holds exactly the eight stage rows (`split, embed, retrieve, retrieve_dense, retrieve_sparse, rerank, generate, ground`; owner AC deviation 2026-11-17).
- Given a prod request, when it runs, then the search-index fake receives exactly one fused query per Part and no single-leg query.
- Given an eval request with `debug=true`, then the debug event carries `dense` and `sparse` stage lists, and the rerank input equals the fused list of the same request with `debug=false`.
- Given a prod request with `stage_cache=true`, then `cache_hits` is empty and the store spy saw 0 reads.
- Given an eval re-run with the same item and config, then `cache_hits` equals the number of cached stages and the fake providers got 0 calls.
- Given split cached and `stop_after=retrieve`, then generate and checker tokens are 0.
- Given split not cached and a retrieval-only item, then there is exactly one split call and one `stage=split` row.
- Given V5a cached, when V5b runs on the same item, then generator and checker get 0 calls and the verdicts are identical.
- Given the same item with `stage_cache` false then true, then answer, verdict and citation are identical.
- Given `stage_cache=true`, when `eval/latency.py` or `eval/cost_latency.py` runs, then exit 1 and stderr has `latency_requires_cache_off`.
- Given a usage fixture and `prices.yaml`, then `cost_usd` matches the fixture, and changing one price changes cost while tokens stay equal.
- Given a run with cached stages, then `cost_usd` is the sum of per-stage costs and cached stages cost 0.
- Given an injectable clock, then 02:00 UTC Friday warns on stderr, and 05:00 UTC Friday and 02:00 UTC Saturday do not.

## Implementation Notes

## Spec Change Log

## Review Triage Log

Pass 1 (2026-11-18). Layers: blind-hunter (BH), edge-case-hunter (EC), verification-gap (VG).

| # | Finding | Verdict | Evidence | Route |
|---|---------|---------|----------|-------|
| VG1 | `build_ask_services` stage_store and `build_env` corpus_fingerprint wiring is not pinned by any test | medium | Gap pre-verified: every cache test injects the store and fingerprint by hand. Dropping either line silently disables the cache on real requests. | patch |
| VG2 | `test_prices` +07:00 row is labelled `off_peak` and then overridden to `peak` in the test body | low | Confirmed at `eval/tests/test_prices.py:116-122`. A direct correction: label the row `peak` and drop the branch. | patch |
| VG3 | Postgres store test uses one conditional assert | low | Cosmetic, and the test runs and passes. | reject |
| VG4 / BH6 | `Hit.payload` is now optional and nothing enforces that the ask path leaves it unread | low | Grep finds no ask-path reader. No caller is named that would break. | reject |
| BH1 | `rfc8785` dependency is undeclared | false | Pinned at `api/pyproject.toml:20` (`rfc8785==0.1.4`). | reject |
| BH2 / EC2 | Key building or `_stage_cache()` can raise and abort the request | false | `_stage_cache` activates only when question_id and fingerprint are set. `question_date` is always resolved by the gate. `KEY_STAGES` covers every stage passed to `run`. | reject |
| BH3 / EC3 | `PAYLOAD_VERSION` is never checked on read, so a stale row is never repaired | low | Real, but needs a payload-shape change without a version bump, which is rare. The fix adds a guard and a replace path. | reject |
| EC4 | A store that fails mid-run leaves a partly written item | low | A later run simply fills in the misses. Rare. | reject |
| BH4 | Observation legs run whenever `debug` is set, and the runner always sends `debug` | false | This is the owner decision "A-obs" in the frozen intent (`stage_cache` or `debug`). Latency scripts send `debug=false`. | reject |
| BH5 | Migration has no stage CHECK, TTL or purge runbook | false | Frozen boundary: no TTL job, primary key only. | reject |
| BH7 | Cold-start probe has no evidence that the instance really started cold | low | A measurement-quality enhancement, not a defect in the specified behaviour. | reject |
| BH8 | Cost uses one price tier per run and ignores cached input prices | false | Design Notes specify the tier at run start, and the price file is the only source of prices. | reject |
| BH9 / EC5 | `PEAK_MESSAGE` names the peak windows as the off-peak hours | medium | Confirmed at `eval/runner/cost.py:13-16`. The operator is told the wrong hours. | patch |
| BH10 | Private `week4_checkpoint` helpers are imported; `s in usable` is O(n²) | low | n is about 30, and the spec says to reuse those helpers. | reject |
| BH11 | A transport error aborts the latency run | false | `stream_ask` catches `httpx.HTTPError` and returns an error `AskOutcome` (`eval/tools/ask_client.py:162`). | reject |
| BH12 | `question_id` has no OpenAPI description, and the 422 echoes the request body | low | The echo matches standard Pydantic `missing` errors, and only eval-key callers can trigger it. | reject |
| BH13 | Renaming the `split_parts` hit key breaks consumers | false | The rename is required by the spec, and the old key was always 0 (a pass-through). | reject |
| BH14 | Golden key variants are thin, and there is no concurrent-writer test | low | Covered by `test_every_consumed_field_moves_its_stages...`. `ON CONFLICT DO NOTHING` is atomic. | reject |
| EC1 | A non-eval caller with a blank or over-long `question_id` gets a 422 | low | Same as every other eval-only field, which is validated before privilege is checked. | reject |
| EC6 | `all_requests_total` omits the cost of failed requests | low | Failed requests carry little or no LLM spend. | reject |
| EC7 | Warm-up failure is not inspected | low | The timed requests then fail and are reported as failures. | reject |
| EC8 | Artifact is overwritten when two runs start in the same UTC second | low | Unrealistic for sequential manual runs. | reject |
| EC9 | `args.stage_cache` raises AttributeError for other callers of `runner.run` | false | No other caller of `runner.run` exists in `eval`, `api` or `scripts`. | reject |

## Design Notes

**Prefix chain** (each hash = SHA-256 of canonical JSON of its own fields plus upstream hashes; `D` = date, in the key from the leg stages on, not for split or embed):
- `split`: generator id and thinking, `split` prompt hash, `features.split_parts`.
- `embed`: split prefix, embedding model and query prefix.
- `retrieve_dense` (observation): embed prefix, layout, `features.version_select`, fixed leg depth 100; `D`.
- `retrieve_sparse` (observation): split prefix (not embed), tokenizer, sparse mode, layout, `version_select`, fixed leg depth 100; `D`.
- `retrieve` (product fused list): embed prefix, tokenizer, sparse mode, layout, `retrieve_top_k`, `version_select`, `fusion`, `rrf_k`; `D`.
- `rerank`: `retrieve` prefix (not the legs), `rerank_pool_size`, `top_k`, `rerank`, reranker id.
- `gate`: rerank prefix, `refusal_gate`, `refusal_threshold`. It is not an upstream of generate.
- `generate`: rerank prefix, `context_token_budget`, `abstain_prompt`, `features.exceptions_prompt`, hashes of consumed generation prompts, generator id.
- `ground`: generate prefix, checker id, `ground` prompt hash, plus a content hash of (drafts, ordered context chunk ids). `grounding` mode is excluded, so V5b replays V5a and mode selection runs after the lookup.

Key = `sha256(json{v:1, stage, prefix, question_id, corpus_fingerprint, question_date|null})`. Each payload carries `input_sha256` of NFC question, history and domain, used for the mismatch guard. Payloads are small: legs and rerank store `(chunk_id, score)` only (hydrate re-fetches), roughly 10 KB per item, so no TTL.

Cost: `cost_usd = sum(stage tokens x model price)` with embed at the embedding price, rerank at the rerank price, DeepSeek at the tier of the run start (`[start, end)` UTC windows, Mon-Fri). Cached stages contribute no tokens, so they cost 0. Embed tokens are a counter estimate because the `Embedder` port reports no usage (cost is negligible at 0.01 USD per 1M tokens).

Forward-compat: Story 5.1 adds the rewrite hash to the prefix and a history hash to the key, and updates `key.golden.json` and the eight-row assertion in one PR.

Offline RRF sweeps (AD-16) read the two saved leg rows and fuse them locally inside an eval tool. That tool is not part of this story, and it never runs in the request path.

## Verification

**Commands:**
- `cd /f/RAG/api && PYTHONUTF8=1 python -m pytest -q tests/test_stage_cache.py tests/test_stage_keys.py tests/test_pipeline.py tests/test_ask_gate.py tests/test_stream_contract.py tests/test_migrations.py` -- expected: pass
- `cd /f/RAG/eval && PYTHONUTF8=1 python -m pytest -q` -- expected: pass
- `cd /f/RAG && PYTHONUTF8=1 python -m pytest -q tests` -- expected: pass (layout guard sees 0013)
- `PYTHONUTF8=1 python scripts/export_openapi.py && python scripts/check_contract.py --base origin/develop` -- expected: exit 0 (additive field)
- `PYTHONUTF8=1 python -m pytest -q api/tests/test_migrations.py api/tests/test_migrations_guard.py` -- expected: pass offline. `scripts/migrate.py` has no dry-run flag, so applying 0013 to dev is an owner action.

**Manual checks (if no CLI):**
- Run `api/integration_tests/test_stage_cache_dev.py` against the dev DB after the owner applies 0013. Expect 8 rows after a V5b item and 0 provider calls on replay.
