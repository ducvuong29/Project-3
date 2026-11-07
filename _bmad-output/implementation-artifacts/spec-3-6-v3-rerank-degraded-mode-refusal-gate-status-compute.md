---
title: 'Story 3.6 — V3 Rerank, Degraded Mode, Refusal Gate & status.compute'
type: 'feature'
created: '2026-11-05'
status: 'done'
baseline_commit: '18e2ed0603b35ee228a5bae176bc69b58afea239'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-3-context.md'
  - '{project-root}/_bmad-output/planning-artifacts/architecture/architecture-RAG-2026-10-16/ARCHITECTURE-SPINE.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** V3 has `rerank: true` in `rungs.yaml`, but the pipeline never calls the reranker, never cuts to `top_k`, hard-codes `degraded=False`, has no `gate` stage for `B_thr`, and computes `answer_status` inline in `emit_claims` instead of the pure `status.compute` that AD-4 requires and Story 3.8 will consume. The pinned reranker (Jina v2, CC-BY-NC, prepaid packs only) has never been measured, and its 10M free tokens are reserved for demo.

**Approach:** Two phases, as in Story 3.5.
- **Phase A (agent):**
  - Rerank each Part's first `rerank_pool_size` fused chunks with that Part's text. Union by best score, then cut to `top_k`.
  - Any rerank failure falls back to fused order with `degraded=true` (FR-23).
  - Add the AD-19 `gate` between rerank and context.
  - Move status into `api/rag/status.py`, backed by a JSON truth table.
  - Switch the pinned reranker to Qwen3-Reranker-4B on DeepInfra, through a new adapter, and remove Jina from the code.
- **Phase B (owner-run, live):** measure V3 with rerank on Dev at `stop_after=rerank` against the 3.5 V3 no-rerank run.

## Boundaries & Constraints

**Always:**
- Behavior comes from `RungConfig` fields only (`rerank`, `rerank_pool_size`, `top_k`, `refusal_gate`, `refusal_threshold`), never from the rung name.
  - `rerank=false` (B0, V0) is unchanged: no reranker call, no `top_k` cut, and the current tests stay green.
- Rerank per Part:
  - The pool is the Part's own fused hits (after hydrate drops sync faults), in fused order, up to `rerank_pool_size`.
  - The request is `RerankRequest(query=part.text, documents=[chunk.text…], top_n=len(pool))`.
  - The union across Parts keeps each chunk once, with its highest score.
  - The result is sorted and cut to exactly `min(top_k, n)` chunks; then the existing `context_token_budget` loop runs.
- Partial rerank for a Part (the port returns fewer hits than the pool):
  - The reranked hits come first, by score, and the missing pool chunks follow in fused order. The request gets `degraded=true`.
  - Union ordering uses the key (tier, score): tier 0 = reranked, tier 1 = fused fallback. A fused fallback never outranks a reranked hit.
- Rerank error, timeout, any exception, or any non-finite relevance score, in **any** Part:
  - The whole request uses the fused union (the current behavior), cut to `top_k`, with `degraded=true`.
  - Reranked and fused scores are never mixed across Parts.
  - Grounding (when on) runs unchanged.
- Gate (`refusal_gate=score_threshold` only):
  - The top score is the maximum reranked score over all Parts.
  - If `degraded` is true, the gate is skipped. `PipelineResult.gate_outcome` is `"gate_skipped_nonfinite"` when the cause was a non-finite score, and `"gate_skipped_degraded"` otherwise. A non-finite score is never compared with the threshold.
  - Below the threshold, the run ends with:
    - 0 generate and 0 ground calls;
    - one `gap{part_not_found, PIPELINE_VI["refusal"]}` per Part;
    - 0 claims;
    - `refused` from `status.compute`, with `gate_outcome="refused"`.
  - At or above the threshold, the run continues as V3 (`"passed"`).
  - With the gate off, `timings.gate == 0` and `gate_outcome=None`.
  - `refusal_gate=score_threshold` together with `rerank=false` is a `ConfigError` at load (`rag/config.py`), because the gate has no score without rerank. B_thr inherits `rerank: true`.
- `status.compute(parts, claims, gaps) -> AnswerStatus` is pure (no ports, no IO):
  - Only `part_not_found` and `claim_dropped` count as gaps.
  - A Part is answered iff it has at least one claim with `kind=answer` and no `part_not_found` gap.
  - Results:
    - `parts=[]` → refused;
    - no answered Part → refused;
    - every Part answered and no counting gap → fully;
    - anything else → partial.
  - `emit_claims`, the empty-context refusal and the gate refusal all call it. The pipeline has no other status logic.
  - The citation rule stays in the pipeline, not in `compute`. Today an answer claim covers a Part only with citations or `layout == "none"` (`pipeline.py:635-638`). `emit_claims` first emits a `part_not_found` gap for every Part without a covering claim, then calls `compute`, so the output is unchanged.
  - `claim_dropped` with every Part answered gives `partial`, per AD-4. No producer exists before 3.7, so there is no behavior change today.
- `final.degraded` and the new `PipelineResult.degraded` carry the flag.
  - `timings.rerank` and `timings.gate` are measured when those stages run.
  - `tokens` gains no rerank key (rerank tokens = 0).
  - `stop_after=rerank` stops after the `top_k` cut; its debug chunks carry `stage="rerank"` and the reranked scores.
  - `stop_after=retrieve` keeps today's output.
- DeepInfra adapter (`api/adapters/rerank/deepinfra.py`, httpx only, with the retry and validation style of today's `jina.py`):
  - The endpoint is `POST https://api.deepinfra.com/v1/inference/{model}` with `Authorization: bearer $DEEPINFRA_API_KEY`.
  - The body is `{"queries": [query], "documents": [...], "instruction": INSTRUCTION}`; one query is broadcast across all documents.
  - The response `scores` follow document order and lie in [0, 1]. The adapter sorts them into descending `RerankHit(index, relevance_score)` and applies `top_n` client-side.
  - `RerankUnavailable` covers:
    - `len(scores) != len(documents)`;
    - a non-numeric or non-finite score;
    - a 4xx response.
  - 429/5xx and transport errors retry once.
  - Usage comes from `input_tokens`.
- The instruction is a module constant, pinned by a test: `"Given a Vietnamese legal question, retrieve the provisions of Vietnamese law that answer it"`. Qwen3 recommends English instructions.
- Tests use `FakeReranker` (extended with partial, NaN and raising modes), `httpx.MockTransport` and the existing fakes. CI makes no network call and no paid call. The gate is tested only with a fixture threshold.

**Never:**
- No threshold tuning, no `tune_refusal_threshold.py` and no `B_thr`/`B_prompt` request gating (Epic 4 / 3.9).
- No grounding (3.7), no compose changes beyond the status call (3.8), no `pipeline_log` write (3.9), no xref stage, no stage cache.
- No `contracts.py` change, so `openapi.json` and `api-types.ts` stay unchanged.
- No DB migration, no frozen eval artifact, no `manifest.csv`, no `rungs.yaml` value change.
- No planning-doc edit other than the owner-approved addendum lines below.
- No local model serving (Docker, vLLM or TEI).
- No edit to past run artifacts (`model-selection-2026-11-01.*`, `hybrid-gate-*-2026-11-04.*`).
- Phase B never touches the Test split (FR-29).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected | Error handling |
|---|---|---|---|
| V3 happy | 2 Parts, pools of 50 | 2 rerank calls, each with its own Part text and `top_n=50`; `top_k`=5 chunks reach context; `degraded=false` | — |
| Shared chunk | chunk X in both Parts, scores 0.4 / 0.9 | X appears once, with score 0.9 | — |
| Partial | the port returns 30 of 50 | 30 by score, then 20 in fused order; `degraded=true` | — |
| Rerank error | `RerankUnavailable` or a timeout in Part 2 | fused union for all Parts, `top_k` cut, `degraded=true`; the stream ends with `final` | no `error` frame |
| NaN score | one relevance score is NaN | same as rerank error; with the gate on → `gate_skipped_nonfinite` | — |
| Gate below | B_thr, fixture threshold 0.5, top score 0.3 | generator/checker calls 0; one `part_not_found` gap per Part; `refused` | — |
| Gate at threshold | top score == 0.5 | continues; generate is called | — |
| Gate + degraded | B_thr, rerank error | gate skipped; generate is called | — |
| V0 | `rerank=false` | reranker calls 0; output identical to before | — |
| No key | `DEEPINFRA_API_KEY` unset | the app starts and V0 works; V3 runs degraded through `UnavailableReranker`; an error is logged once per build | — |
| DeepInfra bad body | `scores` length 49 for 50 docs, or a NaN | — | `RerankUnavailable` → degraded |
| DeepInfra 429 / 503 | first call fails, retry succeeds | normal result | the second failure → `RerankUnavailable` |

**Decisions (owner, 2026-11-05 / 2026-11-06):**
- **One spec.** The spec is long (about 6,000 tokens), and the owner accepted it without a split.
- **Reranker: Qwen3-Reranker-4B on DeepInfra** (Apache-2.0; $0.025 per 1M input tokens, pay-as-you-go).
  - It replaces Jina v2 in `models.yaml` (provider `deepinfra`, model `Qwen/Qwen3-Reranker-4B`, family `qwen`, price_ref the DeepInfra page).
  - All four roles move to `selection_id: model-selection-2026-11-06`. The other three roles keep their models.
  - The new record `eval/runs/model-selection-2026-11-06.{md,json}` is generated offline by `scripts/bakeoff.py --config <selection JSON> --date 2026-11-06`.
    - `trials: []`, so `trial_status == "no Dev trial run"`, which `report_complete` accepts (`bakeoff.py:495`). The Dev evidence is Story 3.6 Phase B.
    - The record snapshots the new `models.yaml`.
  - The basis is the public model-card numbers: MMTEB-R 72.74 vs 66.36 for 0.6B and 63.73 for Jina v2.
  - There is no 0.6B bake-off. Fallback: if Phase B fails its rule, run `Qwen/Qwen3-Reranker-0.6B` with the same rule, and the owner decides.
- **Jina is removed (owner, 2026-11-06).**
  - Delete `adapters/rerank/jina.py` and its registry entry, tests and `JINA_API_KEY`.
  - Past records (`model-selection-2026-11-01.*`) stay unchanged as history.
- **Planning-doc change approved by the owner:** in `prds/prd-RAG-2026-10-14/addendum.md`, line 12 "rerank (Cohere or Jina)" and line 125 "Bake-off: Cohere or Jina rerank" become "rerank (Qwen3-Reranker-4B via DeepInfra; selection 2026-11-06)". No other planning doc names the provider.
- **Missing key → degraded (4a).** `build_ask_services` catches a failed reranker resolve, logs it, and uses `UnavailableReranker`, which always raises `RerankUnavailable`.
- **Prices are created now:**
  - `eval/prices.yaml` has one entry per pinned model, with:
    - `input_per_1m`, plus `cached_input_per_1m` where it applies, and `output_per_1m`, all in USD;
    - DeepSeek `peak` and `off_peak` tiers, with the peak window recorded;
    - `source` and `as_of`.
  - `eval/tools/prices.py` has:
    - `load_prices(path)`, validated: a missing or negative price is an error;
    - `cost_usd(tokens, prices, *, tier)`, which prices `split_*`/`generate_*` as generator tokens at the cache-miss input price (an upper bound).
  - A test greps `api/` and `eval/` for price literals outside `prices.yaml`.
  - Rerank and embedding tokens are not in `usage.tokens`, so `cost_usd` does not price them. This is a known limitation, handed to Story 4.3.

  | Model | Tier | Cached input | Input | Output | as_of |
  |---|---|---|---|---|---|
  | deepseek-flash | peak (01–04 and 06–10 UTC, Mon–Fri) | 0.006 | 0.30 | 1.20 | 2026-11-05 |
  | deepseek-flash | off-peak | 0.003 | 0.15 | 0.60 | 2026-11-05 |
  | text-embedding-3-large | — | — | 0.13 | — | 2026-11-05 |
  | gpt-5.4-nano | — | 0.02 | 0.20 | 1.25 | 2026-11-05 |
  | Qwen/Qwen3-Reranker-4B (deepinfra.com/Qwen/Qwen3-Reranker-4B/api) | — | — | 0.025 | — | 2026-11-06 |

- **Phase B (owner-run, live, Dev only):**
  1. **Smoke:** 20 Dev items at V3 `stop_after=rerank`. Pass: 0 failed, 0 `degraded`, and rerank p95 ≤ 3,000 ms (`timings_ms.rerank`).
  2. **Full run:** all 484 Dev items, the same settings, stage cache off, and `GIT_COMMIT` set. Writes `eval/runs/hybrid-gate-v3-rerank-<date>.json`.
  3. **Compare:** pair the full run with `eval/runs/hybrid-gate-v3-2026-11-04.json` (Recall@5 0.8783, MRR 0.8189). `corpus_as_of` and the Dev source must match; `git_commit` may differ. Writes `eval/runs/rerank-gate-<date>.{json,md}`, with the paired deltas, wins/losses/ties, rerank p50/p95 and the degraded count.
  4. **Pre-registered rule:**
     - **Keep 4B** if all of these hold:
       - MRR delta ≥ 0;
       - Recall@5 delta ≥ −0.01;
       - degraded = 0;
       - rerank p95 ≤ 3,000 ms.
     - **Latency or degraded failure only** (quality held): run 0.6B under the same rule. If 0.6B passes, re-pin it with a new selection record. If it fails, the owner decides.
     - **Quality failure** (MRR or Recall@5): there is no automatic switch, because a smaller model is unlikely to do better. Record the outcome, and the owner decides whether to keep 4B or reopen the reranker choice. Changing V3 itself is out of scope.
     - The result is descriptive (V3 bundles its components) and is never tuned further.
  5. The story is `done` only after the artifacts and the selection record are committed. The final reranker is locked before any `B_thr` tuning or Test run.

</frozen-after-approval>

## Code Map

- `api/rag/pipeline.py:129` `PipelinePorts`:
  - Add a required `reranker: Reranker` field (`rag.model_ports:130`).
  - Update the constructors:
    - `app/deps/ask.py:88`;
    - `tests/test_pipeline.py` at 272, 1252, 1342, 1463, 1512, 1546, 1583, 1684 and 1734 (some are positional);
    - `test_stream_contract.py:504`;
    - `test_route_inventory.py:222`.
- `api/rag/pipeline.py:141` `PipelineResult`:
  - Add `degraded: bool = False` and `gate_outcome: str | None = None`, and set them in `finish` (`:379`).
  - `final_event` (`:416`) passes `degraded` instead of `False` (`:430`).
- `api/rag/pipeline.py:743-801`, the retrieve loop:
  - Keep each Part's ordered `found` list alongside `union`. The max-score union and the RRF fallback scoring stay.
  - Hydrate (`:804`) is unchanged.
  - The `stop_after` branch at `:830` splits: `retrieve` returns there as today, and `rerank` returns after the new stage.
- `api/rag/stages/rerank.py` (new): `rerank_parts(parts, part_hits, fetched, config, reranker) -> RerankOutcome(ranked: list[tuple[Hit, HydratedChunk]], degraded: bool, nonfinite: bool, top_score: float | None)`.
  - It is pure apart from the reranker port.
  - Reuse `RerankRequest`/`RerankHit`/`RerankUnavailable` (`rag.model_ports:97-130`).
- `api/rag/stages/gate.py` (new): `gate(config, outcome) -> Literal["off","passed","refused","gate_skipped_degraded","gate_skipped_nonfinite"]`.
- `api/rag/status.py` (new): `compute`. Replace the inline logic at `pipeline.py:633-657`, and the hard-coded `refused` at `:858-867`, with a call to it.
- `api/adapters/rerank/deepinfra.py` (new): port the structure of `jina.py`, including `_Retryable`, `_error_message`, `connect(environ, config)` and the base URL as a constructor argument for tests only. Then delete `jina.py`. In `adapters/registry.py:14,29`, `"reranker"` becomes `{"deepinfra": deepinfra.connect}`.
- Jina removal touch list:
  - `test_rerank_adapter.py`: rewrite the Jina cases for DeepInfra; keep the same coverage, adapted to the `scores` body.
  - `test_adapter_parity.py:18,31,40,47,86,136-144`: use `DeepInfraReranker` and `DEEPINFRA_API_KEY`, and swap the model id between Qwen 4B and 0.6B.
  - `test_boundary.py`:
    - drop `"jina"` from `ALLOWED_IMPORTERS` (`:41`);
    - point `:282` at `deepinfra.py`;
    - remove the `jina` lines from the synthetic scan test (`:305-315`).
  - `.env.example:58-59`: replace with `DEEPINFRA_API_KEY=`, and update the record path on `:53`.
  - `eval/README.md:18,38`.
  - `test_live_smoke.py` docstring.
  - `test_bakeoff.py:560-571`: point the checked-in-record test at `model-selection-2026-11-06.json`.
  - `scripts/bakeoff.py:592-596`: the hard-coded "until `JINA_API_KEY` exists" sentence becomes an optional top-level `trial_note` (a string) from the selection JSON, defaulting to today's text so that the 11-01 output is unchanged. Add `trial_note` to `_SELECTION_KEYS` (`:132`) and validate it as a string; today unknown keys are rejected at `:169-173`.
  - `test_boundary.py:8` docstring: drop `jina`.

  `DEFAULT_SELECTION` and the other `test_bakeoff.py` fixtures keep `jina` strings: they reproduce the historical 11-01 record, and `validate_selection` does not check providers against the registry.
- `api/adapters/rerank/fake.py`: add `partial: int | None` and `nan_at: int | None`; `fail=` keeps raising. Today it is used in `test_adapter_parity.py:186` and `test_rerank_adapter.py`.
- `api/adapters/rerank/unavailable.py` (new, a few lines): `UnavailableReranker(reason)`.
- `api/app/deps/ask.py:88`: wrap `registry.resolve("reranker", environ)` with the 4a fallback. The other roles keep failing closed.
- `api/config/models.yaml`:
  - the header comment (`:4`) and the reranker block (`:29-34`), per the decision;
  - `selection_id` on all four roles.

  `config/models.py` rejects unknown keys, so the instruction stays in the adapter.
- `test_models_config.py`:
  - `:82-86`: the reranker is `deepinfra`, with one `selection_id` of `model-selection-2026-11-06`;
  - `VALID_ROLES` (`:51-55`): move to deepinfra/Qwen;
  - update the string replaces that depend on it (`:142` `selection_id`, `:150` `family: jina`), or those rejection tests silently become no-ops.
- `api/tests/test_live_smoke.py`: add a DeepInfra rerank smoke, skipped when `DEEPINFRA_API_KEY` is absent.
- `eval/tools/week4_checkpoint.py`: `run_retrieval` (`:398`) is hard-wired to retrieve. It sends `stop_after="retrieve"` (`:425`), expects `stopped_after="retrieve"` (`:427`) and writes it into the artifact (`:457`). `_retrieve_ranked` (`:303-311`) keeps only `stage == "retrieve"` chunks, and the item rows record only `qdrant_ms` (`:448`).
  - Parametrize them by `stop_after`/stage (default `retrieve`, so 3.3/3.5 behavior and tests are unchanged).
  - Record `final.degraded` and `usage.timings_ms.rerank` per item. `final_event` carries `usage` on every stop (`pipeline.py:391-433`).
- `eval/tools/hybrid_gate.py`:
  - `run` takes `--stop-after {retrieve,rerank}` (default `retrieve`). A rerank run writes `hybrid-gate-v3-rerank-<date>.json`, records `stop_after`, the degraded count and the rerank p50/p95 from `timings_ms.rerank`, and keeps `--resume`.
  - New `compare-rerank --date --baseline <path>` for the Phase B step 3 checks.
  - The existing `compare` (`:129`) stays unchanged, including its `stop_after == "retrieve"` check.
- `api/config/rungs.yaml`: read only. V3 inherits `rerank: true` and 50/5. `B_thr` is `score_threshold`, `0.0`, `tuned=false`. The `prod` checks are at `config.py:359-381`, and B_thr is in `app/ask_gate.py:56` `BASELINE_PRESETS`.
- Existing tests:
  - `test_pipeline.py` `run_case` (`:253`, V0 by default) gains a reranker fake (default `FakeReranker`), so the V3 cases of the `stop_after` parametrization (`:808`/`:834`) get a port.
  - `:1153-1154` (`rerank`/`gate` == 0) stays true for V0.

## Tasks & Acceptance

**Execution (Phase A):**
- [x] `api/rag/status.py`, `api/tests/fixtures/status-truth-table.json` and `api/tests/test_status.py`: the pure function and its truth table. Rows:
  - `parts=[]`;
  - all answered;
  - one Part uncovered;
  - an exception-only Part;
  - `domain_limited`/`pages_unindexed` only;
  - a `claim_dropped` gap with a surviving claim;
  - an uncited answer claim with its pipeline-emitted `part_not_found` gap (not answered);
  - no claims.
- [x] `api/rag/stages/rerank.py`, `api/rag/stages/gate.py`, `test_rerank_stage.py` and `test_gate_stage.py`: pool, per-Part text, union max, `top_k`, partial tiering, error and NaN fallback, and gate outcomes.
- [x] `api/rag/pipeline.py`: wire the stages, timings, `degraded`, `gate_outcome` and the `stop_after=rerank` branch, and use `status.compute` everywhere.
- [x] `api/adapters/rerank/deepinfra.py`, `unavailable.py`, `fake.py` and `registry.py`, with `api/tests/test_rerank_adapter.py`: the matrix rows on `MockTransport`, broadcast-query body, instruction constant, sorting, `top_n` and `input_tokens` usage. Delete `jina.py`.
- [x] `api/app/deps/ask.py`: the 4a fallback, with a test that V0 works without the key and V3 reports `degraded`.
- [x] `api/config/models.yaml`, the Jina removal touch list, and `test_models_config.py`/`test_live_smoke.py`: the switch.
- [x] `eval/runs/model-selection-2026-11-06.{md,json}`: generated by `scripts/bakeoff.py` after `models.yaml` changes. This is offline, with no trial. The selection JSON's `reason` and `trial_note` cite:
  - the model-card numbers, price, license and instruction;
  - "Dev evidence: Story 3.6 Phase B (`rerank-gate-<date>.md`)".
- [x] `grep -ri jina api scripts .env.example eval/README.md eval/tools`: the only hits left are the `scripts/bakeoff.py` historical defaults and their `test_bakeoff.py` fixtures.
- [x] `_bmad-output/planning-artifacts/prds/prd-RAG-2026-10-14/addendum.md` lines 12 and 125: the approved wording only.
- [x] `eval/prices.yaml`, `eval/tools/prices.py` and `eval/tests/test_prices.py`: the decided values, loader validation, `cost_usd` per tier, a changed price changing the cost while the tokens stay the same, and no price literal outside `prices.yaml`.
- [x] `eval/tools/week4_checkpoint.py`, `eval/tools/hybrid_gate.py`, and their tests (`test_hybrid_gate.py`; the existing week-4 tests stay green): `--stop-after rerank`, the degraded and latency fields, and the `compare-rerank` checks. Mismatched `corpus_as_of` or source is `invalid_artifact`; a different `git_commit` is allowed.
- [x] `api/tests/test_pipeline.py`, `test_stream_contract.py`, `test_route_inventory.py` and `test_rung_config.py`: the constructor updates and every matrix row. Contract tests: loading with `prod` aliased to `B_thr` raises `ConfigError`, and so does `refusal_gate=score_threshold` with `rerank=false`.

**Phase B (owner):** steps 1–4 of the Phase B decision. The agent records the commands and results in Implementation Notes and commits the artifacts.

**Acceptance Criteria:**
- Given V3 with a `FakeReranker`, when the pipeline runs, then each Part's request has `query == part.text` and `len(documents) == min(rerank_pool_size, part hits)`. `final.usage.timings_ms.rerank` is recorded, and `tokens` has no rerank key.
- Given `B_thr` with `refusal_gate` set to off (a test-only config) and V3, when both run on the same fakes, then the event streams are equal apart from `request_id` and timings, and `timings.gate == 0`.
- Given the B_thr refusal, when the stream is validated by `validate_stream`, then it is valid, and the generator and checker fakes recorded 0 calls.
- Given `status.compute` with fake ports, when it runs over the truth table, then every row matches and no port records a call.
- Given the shipped `models.yaml`, when `registry.resolve("reranker", {"DEEPINFRA_API_KEY": "k"})` runs, then it returns a `DeepInfraReranker` for `Qwen/Qwen3-Reranker-4B`.
- Given the api, eval and root suites, when run, then they pass, and `git diff -- api/openapi.json web/lib/api-types.ts` is empty.
- Given Phase B, when it finishes, then `rerank-gate-<date>.md` states the rule outcome, and the artifacts are committed.

## Implementation Notes

Execution scope (owner request, 2026-11-06): implement and verify Phase A only. Phase B remains owner-run; prepare its commands without running live or paid calls. Keep the story in progress until Phase B evidence is available.

Execution scope update (owner request, 2026-11-06, later): the owner authorizes the agent to run Phase B steps 1–4 live on Dev, using the prepared commands below. Constraints:
- Be frugal with cloud rate limits: run sequentially (no extra concurrency), run the smoke first, and start the full run only if the smoke passes all its criteria. Use `--resume` after an interruption instead of restarting; never re-run a completed run.
- On any failure (smoke criterion missed, failed/degraded items, HTTP 429/5xx, missing service or credential, script error), stop and report the exact symptom. Do not retry in a loop, do not change code or thresholds to make it pass, and do not run the 0.6B fallback — that needs a new owner decision.
- Secrets: follow the AGENTS.md secret policy. Check credentials by name/presence only (`python .codex/hooks/protect_env.py --view .env`); never print, echo or log values.
- Commit only the Phase B artifacts and this spec's notes on `develop`; do not stage the owner's unrelated working-tree edits (`AGENTS.md`, `epic-3-context.md`, `sprint-status.yaml`). No push.
- Environment (owner instruction, 2026-11-06: "the agent starts the backend and prepares the environment itself"): use one launcher script in the session scratchpad directory, not in the repo. It reads the repo-root dotenv file inside its own process, merges it into a child environment, and never prints, logs or writes any value. It adds `APP_ENV=prod` and `GIT_COMMIT` from `git rev-parse HEAD`. It mints a fresh `EVAL_JWT` in memory, using the Supabase password grant with the anon key and `EVAL_EMAIL`/`EVAL_PASSWORD` as in the 3.3c notes, and does not rewrite the dotenv file. Then it either starts the backend (single uvicorn, background, `/healthz` must be ok) or runs one `hybrid_gate.py` command, and passes the child's exit code through. Re-mint the JWT before each run step. Optionally run `scripts/wake_services.py` first. The PreToolUse masker still filters all output. Stop the backend after the last step.


Phase A implementation (2026-11-06):
- Added per-Part rerank pools, best-score union, partial-result tiers, whole-request fused fallback, `top_k`, `stop_after=rerank` debug scores, stage timings and degraded/gate outcome state.
- Added the score gate and pure AD-4 `status.compute` with its JSON truth table; preserved pipeline citation coverage rules and V0/B0 behavior.
- Replaced the Jina adapter/registry/configuration with DeepInfra Qwen3-Reranker-4B, including missing-key degraded startup behavior, request/score validation and one transient retry. A typed nonfinite cause on `RerankUnavailable` preserves `gate_skipped_nonfinite` even when the adapter rejects the provider body.
- Generated the 2026-11-06 model-selection record offline from `eval/model-selection-2026-11-06.json`, using `scripts/bakeoff.py --config eval/model-selection-2026-11-06.json --date 2026-11-06`. Historical records and defaults remain intact. Updated only the two approved addendum provider references.
- Added the centralized price file, validated loader and generator-token upper-bound calculator. Rerank and embedding usage remain outside usage.tokens, as specified for Story 4.3.
- Extended the existing Dev retrieval tooling with rerank stage selection, telemetry, resumable runs, a smoke `--limit`, and offline `compare-rerank` with the registered rule. `--limit` runs are rejected by the full comparison.

Phase B commands prepared; **not run** (owner-run, live/paid, Dev only):

```powershell
# Set GIT_COMMIT on the backend to the committed source revision before starting it.
$env:GIT_COMMIT = git rev-parse HEAD
# Configure ASK_BASE_URL, EVAL_JWT, EVAL_KEY, DATABASE_URL and QDRANT_URL.
# The backend also needs DEEPINFRA_API_KEY plus its existing model/service keys.
uv run --locked --project api python eval/tools/hybrid_gate.py run --rung V3 --stop-after rerank --limit 20 --date 2026-11-06 --base-url $env:ASK_BASE_URL
# Inspect n_scored=20, n_failed=0, degraded_count=0 and rerank_latency.p95_ms <= 3000.
# Smoke writes eval/runs/hybrid-gate-v3-rerank-smoke-2026-11-06.json automatically.
# Continue only after the smoke passes; omit --limit for all 484 answerable Dev items.
uv run --locked --project api python eval/tools/hybrid_gate.py run --rung V3 --stop-after rerank --date 2026-11-06 --base-url $env:ASK_BASE_URL
# If interrupted, repeat the full command with --resume.
uv run --locked --project api python eval/tools/hybrid_gate.py compare-rerank --date 2026-11-06 --baseline eval/runs/hybrid-gate-v3-2026-11-04.json
```

The owner must inspect `rerank-gate-2026-11-06.{json,md}`, apply its rule outcome and commit Phase B artifacts. No 0.6B switch, threshold tuning or Test retrieval was performed. The story remains in progress until that evidence is available.

Phase B executed (agent, 2026-11-06/07, Dev only, live):
- Environment: scratchpad launcher (outside the repo) loaded the dotenv in-process, set `APP_ENV=prod`, minted a fresh `EVAL_JWT` per run step, and started one uvicorn backend. No value was printed or written.
- Step 1, smoke (`--limit 20`, backend `GIT_COMMIT` f236569): 20 scored, 0 failed, 0 degraded, rerank p50 2,726 ms, p95 3,480 ms. Fails the original 3,000 ms and passes the amended 4,000 ms (Spec Change Log, 2026-11-06). Not re-run.
- `compare-rerank` was changed to the amended 4,000 ms threshold and now reports the outcome under both thresholds (commit 7b62a87).
- Step 2, full run (`run --rung V3 --stop-after rerank --date 2026-11-06`, backend `GIT_COMMIT` 7b62a87): the first attempt aborted at 3/484 because the backend died (WinError 10054, then 10061): the launcher's detached console window was closed. The launcher was changed to CREATE_NO_WINDOW and the run resumed with `--resume` (date kept at 2026-11-06). It aborted again at 433/484 on HTTP 401 (JWT expiry, ~1 h); one re-mint and `--resume` finished it: 484 scored, 0 failed. Wall clock of the resumed runs about 82 min (about 4,922 s from relaunch to completion, including the idle 401 stop).
- Step 3: `compare-rerank --date 2026-11-06 --baseline eval/runs/hybrid-gate-v3-2026-11-04.json` (baseline git 4f64773, rerank git 7b62a87).

| Metric (n=484 paired) | V3 no rerank | V3 rerank | Delta | Wins/Losses/Ties |
|---|---:|---:|---:|---|
| Recall@5 | 0.8783 | 0.9413 | +0.0630 | 43 / 5 / 436 |
| MRR | 0.8189 | 0.9356 | +0.1168 | 90 / 12 / 382 |

- Degraded 0. Rerank p50 2,676 ms, p95 7,788 ms.
- Rule outcome: quality held (MRR delta >= 0, Recall@5 delta >= -0.01) and degraded = 0, but p95 fails under both thresholds. Amended (<= 4,000 ms): **try_0.6b**. Original pre-registered (<= 3,000 ms): **try_0.6b**. Per the rule, this is the latency-only branch: run `Qwen/Qwen3-Reranker-0.6B` under the same rule, then the owner decides. Not run (needs a new owner decision). The result is descriptive; V3 bundles components.
- Artifacts: `eval/runs/hybrid-gate-v3-rerank-smoke-2026-11-06.json`, `hybrid-gate-v3-rerank-2026-11-06.json`, `rerank-gate-2026-11-06.{json,md}`.

Rerank latency breakdown (orchestrator, from the per-item `rerank_ms` in the full run; descriptive, for the owner's decision):
- Distribution (nearest-rank): p50 2,676; p75 3,581; p90 5,231; p95 7,788; p99 10,384; max 16,370 ms. Items above 4,000 ms: 99/484. Items above 3,000 ms: 174/484.
- By run position, in blocks of 100 items:

  | Items | p50 (ms) | p95 (ms) |
  |---|---:|---:|
  | 0–299 | 2,547–2,601 | 4,149–4,322 |
  | 300–399 | 2,869 | 7,739 |
  | 400–483 | 4,381 | 9,493 |

- By question type:

  | Type | n | p50 (ms) | p95 (ms) |
  |---|---:|---:|---:|
  | alqac | 343 | 2,563 | 4,322 |
  | version | 24 | 4,492 | 10,384 |
  | partial | 25 | 7,474 | 10,155 |
  | table | 5 | 6,516 | 13,134 |
  | compare | 14 | 3,966 | 8,258 |
  | everyday | 38 | 3,013 | 8,805 |
  | exception | 19 | 2,941 | 9,197 |
  | follow_up | 16 | 2,376 | 6,139 |

- Reading:
  - The tail comes mostly from non-ALQAC types, which are more often multi-Part, with one rerank call per Part. Even ALQAC alone has p95 4,322 ms.
  - The late-run slowdown cannot be separated from question type, because Dev order appears grouped by type. Provider or network load over time, around 00:30–01:30 local, is also possible.
  - Not tested: whether per-Part rerank calls run sequentially, and the network RTT to DeepInfra.
- Owner options, not decided:
  - (a) run the 0.6B fallback per the rule (~$0.30 or less);
  - (b) keep 4B and accept the latency, given the large quality gain;
  - (c) first diagnose the per-Part call pattern and RTT (a code change, outside the frozen Phase B rule).

Owner decision (2026-11-07): run the 0.6B fallback per the rule (option a).
- Procedure: the same procedure as 4B. Smoke first, then the full run, then `compare-rerank` against the same V3 no-rerank baseline, all with `--date 2026-11-07` so no 2026-11-06 artifact is overwritten.
- Pinning: the reranker is pinned to `Qwen/Qwen3-Reranker-0.6B` in a commit made before the run, so the recorded `git_commit` carries the config.
- If 0.6B passes the rule, it stays pinned with a new selection record.
- If 0.6B fails, the pin reverts to 4B and the owner decides.
- Label: in `compare-rerank` output for this run, `keep_4b` means "keep the measured model (0.6B)".

Workflow state: Phase B task is not complete. The rule routes to the owner (0.6B decision), so the build workflow stops before step-04 review. The story stays `in-progress`. Code reviewed in this phase: only `7b62a87` (threshold constant and dual-threshold report, 68 tests pass), which the orchestrator inspected.

## Spec Change Log

- **2026-11-06 — Phase B latency criterion relaxed (owner decision, made after seeing the smoke).**
  - Trigger: the 20-item smoke (`eval/runs/hybrid-gate-v3-rerank-smoke-2026-11-06.json`, git `f236569`) had 0 failed and 0 degraded, but rerank p50 was 2,726 ms and p95 was 3,480 ms, above the pre-registered 3,000 ms.
  - Decision: the owner attributes the latency to network round-trips from the local backend to the cloud reranker. The owner keeps quality first and accepts rerank p95 ≤ 4,000 ms. This threshold replaces 3,000 ms in both the smoke criterion and the step-4 "Keep 4B" rule. The quality criteria (MRR delta ≥ 0, Recall@5 delta ≥ −0.01) and degraded = 0 are unchanged.
  - Transparency: this change was made post hoc. `rerank-gate-<date>.md` must report the outcome under both 3,000 ms (original) and 4,000 ms (amended).
  - Frozen block: the pre-registered rule above is left as written; this entry amends it.
  - Planning docs: no planning document carries the 3,000 ms rerank threshold, so none change. NFR-2's 3 s first-status budget is a different metric and is unaffected.
  - Context: rerank is about 5% of end-to-end latency.
- **2026-11-07 — Final reranker locked: Qwen3-Reranker-4B (owner decision).**
  - The 4B full run held quality but failed latency: p95 7,788 ms, against 4,000 ms. The rule therefore routed to 0.6B.
  - The 0.6B fallback smoke passed (p50 1,746, p95 2,878 ms). Its full run aborted at 371/484 scored, with 24 failures: 9 HTTP 401 (JWT expiry), 1 ReadTimeout and 14 `generation_failed` in the split LLM call.
  - On the 371 paired items, 4B ranked clearly better than 0.6B:

    | Metric | 0.6B − 4B | 0.6B wins / losses / ties |
    |---|---:|---|
    | MRR | −0.041 | 8 / 34 / 329 |
    | Recall@5 | −0.006 | 4 / 7 / 360 |

  - On the same items, 0.6B was faster: rerank p50 1,755 vs 2,563 ms and p95 2,850 vs 4,616 ms. This subset is 343/371 ALQAC; the 113 missing items are the harder multi-Part types.
  - Decision: the owner stops the 0.6B evaluation and keeps 4B. The reason is quality, and 4B has a complete full run. The owner accepts the 4B rerank latency as a documented exception to the latency criterion. The speed-vs-accuracy trade-off is deferred.
  - The 0.6B pin commit `0b31efa` is reverted. The 0.6B artifacts (`*-2026-11-07.json`) are committed as an aborted, descriptive run, not rule evidence.
  - The selection record stays `model-selection-2026-11-06` (4B), so no new record is needed.
  - End-to-end latency is dominated by DeepSeek thinking mode (`eval/runs/latency-diagnostic-2026-11-07.md`). That is a separate future story (see `deferred-work.md`). Generation dominates, with week-4 V0 total p50 67 s and p95 188 s. That is deferred separately (`deferred-work.md`).

## Review Triage Log

Phase A review (2026-11-06; blind hunter, edge-case hunter and verification-gap reviewer):

| Finding | Verdict | Evidence and route |
|---|---|---|
| B1: Smoke/full artifact collision | medium | Both runs currently select the same rerank filename; a later smoke can overwrite a full measurement. Patch: use a distinct smoke filename when limit is supplied. |
| B2: Paired truncated runs accepted | medium | compare_rerank checks self-reported counts only; two equally truncated artifacts pass. Patch: validate the scored IDs against the recorded, hash-verified Dev source. |
| B3: 0.6B model-specific rule outcome | false | This Phase A comparator applies the pre-registered 4B decision; a subsequent 0.6B re-pin is explicitly owner-controlled. Backend git_commit records the source/model pins; automatic model switching is outside this request. |
| B4: No automatic smoke verdict | false | The approved owner-run procedure explicitly requires inspecting failed/degraded counts and p95 before continuing. CLI success reports measurement completion; it does not claim the smoke criteria passed. |
| B5: Missing README runbook | false | The implementation notes already provide concrete smoke/full/compare commands, acceptance checks and the baseline path. A duplicate README procedure is not required for the approved Phase A deliverable. |
| B6: Resume accepts changed Dev source | medium | run_gate already lacked a source-hash resume guard before this change; it can mix old and new question text with unchanged IDs. Defer as a pre-existing resume provenance defect. |
| B7: Rerank exceptions lose diagnostics | medium | The new stage catches provider/unexpected exceptions without logging, so degraded production requests have no failure trace. Patch: log the caught exception while preserving the fused fallback response. |
| B8: Invalid result-index fallback untested | low | The duplicate/out-of-range branches exist but have no direct regression coverage. Patch: test invalid results in Part 2 after Part 1 succeeds. |
| B9: Multipart partial union untested | low | Single-Part partial tests cannot detect a shared chunk's scored occurrence losing to another Part's fallback. Patch: add the multipart tier/union case. |
| B10: Fake default scores exceed one | false | This default predates the story, and the generic RerankHit port has no upper bound. DeepInfra's normalized score contract is separately validated; existing order-only fake tests do not claim calibrated probabilities. |
| V1: Global maximum score gate unverified | medium | The reviewer demonstrated that replacing max with the last score passes the selected existing tests. Patch: add an order-sensitive multipart pipeline gate regression. |

The edge-case hunter returned no confirmed production-path defects. No intent or frozen-spec changes are needed.

Review patches completed: smoke/full artifacts are distinct; comparison verifies the canonical Dev source and complete answerable ID set; rerank exceptions retain diagnostics. Added multipart global-max gate, invalid-index, multipart partial-tier, smoke-preservation and truncated-run regressions. Covering checks: 147 passed. B6 is recorded in deferred-work.md as pre-existing work. Phase A is complete; the story remains in progress for owner-run Phase B.

Phase B review (2026-11-07; scope: code changed since the Phase A review, i.e. `d5bd7aa..HEAD` over api/eval/scripts/web, which nets to the dual-threshold `compare-rerank` change (the 0.6B pin was reverted); JSON data artifacts excluded; three Sonnet reviewers per owner's request):

| Finding | Verdict | Evidence and route |
|---|---|---|
| P1: No test at p95 exactly 4000/3000 | medium | Parametrize rows are 20/3500/4001; a `<=`→`<` change passes. Patch: rows at 4000 and 3000. |
| P2: Original-outcome oracle restates the rule | low | Nested conditional in the test mirrors the production decision. Patch (direct): explicit `expected_original` column. |
| P3: Markdown assertions check labels only | low | Swapped outcome lines would pass; JSON fields cover values. Patch (direct): assert both full outcome lines. |
| P4: JSON does not mark the amendment as post hoc | medium | Only the .md text says "amended"; a JSON consumer cannot tell. Patch: `threshold_amendment` field; regenerate the offline 2026-11-06 report. |
| P5: `operations_held` changed meaning, no version | false | No rerank-gate artifact predates this code; the only report (2026-11-06) was produced by it, and no other reader exists (repo search). |
| P6: p95 None / empty latency | false | `compare_rerank` rejects runs that do not score the complete hash-verified Dev ID set, so latency has 484 samples. |
| P7: Original rule should be primary | false | Owner decision (Change Log 2026-11-06) makes 4000 ms the operative rule; the original is reported alongside. |
| P8: Smoke criterion still 3000 in frozen text | false | The Change Log entry amends both criteria; the smoke check is a manual inspection, not code. |
| P9: Planning docs not updated | false | Grep of compass/PRD/addendum/spine finds no 3,000 ms rerank threshold (Change Log 2026-11-06). |
| P10: Closure style, long lines, date literal | low | Cosmetic; rejected (no user/developer harm, fix is restyling). |

## Design Notes

Load `qdrant-search-quality` (retrieval quality) and `python-testing-patterns` first (AGENTS.md).

**Whole-request fallback on any Part failure.** Rerank scores (0..1) and RRF scores (≈1/61) are on different scales. Mixing them across Parts would let one scale dominate the union.

**Partial results keep the reranked hits.** The provider did rank them, and the tier key keeps them ahead of the unranked remainder.

**`gate_outcome` lives on `PipelineResult` only.** Story 3.9 writes it to `pipeline_log` without a contract change.

**DeepInfra request** (verified at docs.deepinfra.com/apis/reranker, 2026-11-06). When the instruction is omitted, DeepInfra uses a default web-search instruction. That is why the adapter always sends its own.

```json
{"queries": ["<part text>"], "documents": ["<chunk 1>", "<chunk 2>"],
 "instruction": "Given a Vietnamese legal question, retrieve the provisions of Vietnamese law that answer it"}
→ {"scores": [0.91, 0.07], "input_tokens": 812}
```

**Phase B cost.** About 10–12M input tokens per 484-item run is about $0.30. The smoke run costs under $0.02.

## Verification

**Commands:**
- `uv run --locked --project api pytest -q api/tests eval/tests` — all pass
- `uv run --locked --with pytest==9.1.1 --with fonttools==4.63.0 python -m pytest -q tests` — all pass
- `git diff --stat -- api/openapi.json web/lib/api-types.ts` — empty
- `cd work && python scripts/eval_v2/verify_freeze.py` — OK

**Manual checks (Phase B):**
- `rerank-gate-<date>.md` shows n=484 paired, degraded 0, rerank p95, and the rule outcome.

Phase A verification evidence (implementation agent, 2026-11-06):
- Final focused run: **332 passed, 1 warning in 15.01s**. The warning is the existing local-Qdrant payload-index warning.
- Focused offline tests clear OPENAI_API_KEY, DEEPSEEK_API_KEY and DEEPINFRA_API_KEY in the test process. The final focused command covers pipeline, rung config, bakeoff, missing-key services, DeepInfra adapter, rerank/gate/status, parity, model configuration, import boundary, prices and week-4/hybrid tooling.
- `git diff --stat -- api/openapi.json web/lib/api-types.ts`: empty.
- `git diff --check`: passed.
- `cd work; python scripts/eval_v2/verify_freeze.py`: passed, all canonical frozen hashes OK.
- Full API/route verification in the restricted Windows sandbox stalls at `test_stream_contract.py::test_served_v1_ask_is_hidden_from_openapi_and_rejects_anonymous`. A 15-second faulthandler trace shows AnyIO blocked in asyncio Windows event-loop/self-pipe initialization, before the request runs (`.venv/stall.log`, local ignored diagnostic). The reproduction was terminated; production code was not changed for this environment issue. The parent workflow will run the full API/eval/root suites outside that sandbox.

Final parent verification after review patches (2026-11-06):
- API/eval: `uv run --locked --project api pytest -q api/tests eval/tests` — **1804 passed, 382 skipped, 2 existing warnings**. Provider keys were cleared; skipped checks require live services/credentials or are platform-gated.
- Root: `uv run --locked --with pytest==9.1.1 --with fonttools==4.63.0 python -m pytest -q tests` — **126 passed, 1 skipped**.
- Frozen-data verification passed for every canonical hash. Contract diff against baseline is empty; full baseline diff whitespace check passed.
- Windows runner setup now uses writable workspace-local temp/cache directories and a Git discovery ceiling for temp tests. Both cached and uncached uv commands pass in fresh default shells. API TestClient suites were verified outside the restricted Windows sandbox.
