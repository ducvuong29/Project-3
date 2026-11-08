---
title: 'Story 3.7 — Grounding Check & V5a Observe'
type: 'feature'
created: '2026-11-08'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '0ebdb7c635a90e2f70f91a490ea816471e8b8837'
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-3-context.md'
  - '{project-root}/_bmad-output/planning-artifacts/architecture/architecture-RAG-2026-10-16/ARCHITECTURE-SPINE.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** V5a/V5b (and `prod`, an alias of V5b) carry `grounding: observe|enforce` in `rungs.yaml`, but the pipeline has no `ground` stage and no checker port: every claim leaves as `verdict=unchecked` with generator-hint citations. `prod` therefore breaks AD-2 ("never a claim whose verdict != grounded"), and V5a cannot measure the checker.

**Approach:** Add a `ground` stage between `generate` and `compose`: one batch `call_structured` to the checker (OpenAI, different family) over all resolved draft claims and the full context. Map the result per `config.grounding`: `off` = today's pass-through, `observe` = emit every draft with its real verdict and checker citations, `enforce` = return grounded and dropped lists (compose stays minimal until 3.8). Add the offline-provable V5a/V3 draft-identity check and the `eval/tools/diff_v5a_v3.py` script.

## Boundaries & Constraints

**Always:**
- Behavior comes from `config.grounding` only, never from the rung name.
- Exactly one checker batch per ask (adapter's one transient retry + `call_structured`'s one parse retry are the only repeats). The payload is: the `ground` prompt, every context chunk as a document block, and the question block holding JSON `{"claims":[{"claim_id","part_id","kind","text"}]}` for every resolved draft (after `_resolve_claims` dedupe and unknown-part drop, so `claim_id` = the emitted `c{n}`).
- Zero resolved drafts → 0 checker calls, `ground` tokens 0, `timings.ground` 0.
- Checker output schema (`pipeline_schemas.GroundOutput`): `verdicts[{claim_id, verdict, support_chunk_ids: list[str], clause: str|null}]`. Validation (inside `call_structured`, via a Pydantic validation context carrying the expected claim ids) rejects a missing, extra or duplicate `claim_id`. A partial batch is therefore a `ParseFailure` after one retry; there is no default verdict.
- Support ids not in the context (or not UUIDs) are dropped; the count goes to `PipelineResult.support_out_of_context` (3.9 logs it). A claim keeps only valid support ids.
- `CheckerUnavailable` (after the adapter's retry), any other checker exception, or a `ParseFailure` → terminal `error{code: grounding_unavailable, retryable: true}`, zero claims emitted, no verdict recorded on `PipelineResult`; `ParseFailure` sets `parse_failures["ground"] = 1`.
- `call_structured` returns the provider usage (mirroring `generate_structured`): tokens `ground_prompt`/`ground_completion` summed over attempts, always present in `tokens` (0 when not run). `timings.ground` measures the stage. `status(Step.check)` is emitted before the checker call.
- `observe`: every resolved draft is emitted with the checker's verdict; citations come only from valid support ids (with `clause`), generator hints are discarded. `meta.observe_only = (config.grounding == "observe")`. Coverage and `status.compute` use the existing rule (an answer claim covers its Part only with ≥1 citation), now applied to checker citations.
- `enforce`: the stage returns `grounded` (verdict grounded and ≥1 valid support id) and `dropped` (claim id + reason: `unsupported` | `contradicted` | `no_support`). Until 3.8, compose emits only the grounded claims, with checker citations, uncovered Parts get the existing `part_not_found` gap, and no `claim_dropped` gap is produced (3.8 owns it). `PipelineResult.dropped_by_ground` carries the dropped list.
- `off`: unchanged pass-through (`verdict=unchecked`, `source=generator`); existing tests stay green.
- Every ground result row keeps its draft's `part_id`.
- `diff_v5a_v3.py` talks to `/v1/ask` over HTTP only (via `eval/tools/ask_client.py`), never imports `rag.pipeline`.
- `eval/tools/prices.py` `cost_usd` prices `ground_*` tokens at the `gpt-5.4-nano` rates from `prices.yaml`.
- Tests use fakes and `httpx.MockTransport`; CI makes no network or paid call.

**Never:**
- No `claim_dropped` gap, trust summary, suggestions or Answer Status changes beyond the call above (3.8); no `pipeline_log` (3.9); no stage cache (Epic 4).
- No DB migration, no `rungs.yaml`/`models.yaml` value change, no frozen eval artifact, no planning-doc edit.
- No per-claim checker calls; no fallback verdict on failure; a `ParseFailure` is never recorded as `unsupported`.
- No Test-split use.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected | Error handling |
|---|---|---|---|
| V5a happy | 3 drafts, checker: grounded/unsupported/grounded | 1 checker call; 3 claims, real verdicts, citations from support ids; `observe_only=true` | — |
| V5b happy | same | 2 claims emitted; `dropped_by_ground=[c2 unsupported]` | — |
| Out-of-context id | support = [ctx id, foreign uuid] | citation only for ctx id; `support_out_of_context=1` | — |
| Grounded, all ids foreign | enforce | dropped as `no_support` | — |
| Partial batch | 3 drafts, 2 verdicts, twice | 2 checker calls; `parse_failures.ground=1`; 0 claims | `error grounding_unavailable` |
| Bad schema then good | first raw invalid, second valid | normal result, `parse_failures` has no `ground` | — |
| Checker down | `CheckerUnavailable` | 0 claims | `error grounding_unavailable`, retryable |
| No drafts | generator returns `claims: []` | checker calls 0, ground tokens 0 | — |
| V3 (`off`) | any | checker calls 0, output identical to before | — |

## Owner Decisions (2026-11-08)

- OQ1 A: Add `contradicted` to `Verdict`, regenerate the OpenAPI/TypeScript contract, and bump the ground prompt to version 2 to distinguish direct contradiction from missing support.
- OQ2 A: Prove V3/V5a draft identity offline with identical fake drafts. Ship the HTTP-only Dev20 diff script; the owner runs it live later. Report differing drafts as `draft_nondeterminism`, not a checker failure; compare verdict/support/observe metadata only for text-matched claims.
- Keep the full cohesive specification despite exceeding the workflow token target.

</frozen-after-approval>

## Code Map

- `api/rag/pipeline.py`:
  - `PipelinePorts` (`:132`): add required `checker: Checker`. Update constructors in `app/deps/ask.py:88`, `tests/test_pipeline.py` (`run_case` `:253` and the other direct constructions), `test_stream_contract.py`, `test_route_inventory.py`.
  - `PipelineResult` (`:146`): add `support_out_of_context: int = 0`, `dropped_by_ground: list[...] = []`, `verdicts: dict[str, str] = {}` (claim_id → verdict, empty on failure/off).
  - `_TOKEN_KEYS` (`:95`): add `ground_prompt`, `ground_completion`; update the key-set assertion at `test_pipeline.py:1205`.
  - `meta` (`:457`): `observe_only` from config.
  - `_Emitter.claim` (`:197`) hard-codes `Verdict.unchecked`: take `verdict` as a parameter.
  - `emit_claims` (`:627`): split resolve (drafts → resolved + `c{n}` ids) from emit; insert `ground` between them for `observe`/`enforce`; `_citation` (`:257`) gains a `clause` and a `source` argument (checker citations use `CitationSource.checker`).
  - Both generate→emit call sites (closed book `:683`, retrieval `:925`). Closed book (B0) has `grounding=off`; no ground there.
- `api/rag/stages/ground.py` (new): `ground(resolved, context, checker, *, mode) -> GroundOutcome(results: list[ClaimResult], grounded, dropped, support_out_of_context, usage, parse_failure: bool)`; raises/returns a failure the pipeline maps to `grounding_unavailable`. Pure apart from the checker port. Follow `stages/rerank.py` style.
- `api/rag/structured.py` `call_structured` (`:96`): return `StructuredGeneration` (value, `ttft_ms=0`, usage summed) or `ParseFailure` with usage; add keyword `context: Mapping | None` passed to `model_validate_json(..., context=...)` in `_parse_with_retry`. Update `test_structured.py` and `test_live_smoke.py:45`.
- `api/rag/pipeline_schemas.py`: `GroundVerdict`, `GroundOutput` with an after-validator that reads `info.context["claim_ids"]` when present.
- `api/rag/contracts.py` `Verdict` (`:112`): add `contradicted` (owner decision OQ1 A) (then regenerate `api/openapi.json`, `web/lib/api-types.ts` in the same change; check `scripts/check_contract.py`).
- `api/prompts/ground.md`: version 2 (owner decision OQ1 A); the config-hash test `test_config_hash.py:135` covers the hash change.
- `api/app/deps/ask.py:88`: `checker=registry.resolve("checker", environ)` — fails closed (500 `internal`) like generator; no degraded mode for the checker.
- `api/adapters/llm/fake.py` `FakeChecker`: already queues raws and `fail=`; add optional `usage` per response.
- `eval/tools/diff_v5a_v3.py` (new) + `eval/tests/test_diff_v5a_v3.py`: reuse `ask_client.py` and the CLI/date/`--base-url` conventions of `hybrid_gate.py`; read ids from `eval/fixtures/dev20.json` (exists since 3.3c; reuse, do not regenerate) and questions from the hash-verified Dev source it names.
- `eval/tools/prices.py:46` `cost_usd` + `eval/tests/test_prices.py`.
- Read only: `api/config/rungs.yaml` (V5a observe `:81`, V5b enforce `:92`, `prod` alias `:146`), `api/rag/status.py`, `adapters/llm/openai_checker.py` (strict schema; nullable `clause` is fine).

### Investigation Refinements

- Preserve resolved `cN` claim IDs through enforce filtering; never renumber surviving claims.
- Use dataclass `field(default_factory=list/dict)` for new result containers.
- Reuse `PromptDocument` and the existing prompt builder for checker documents/question blocks.
- `_citation` cannot build citations for chunks without `article_ids`. Cover this edge in tests; enforce must treat a claim with no usable supporting citations as `no_support` rather than emit a citationless claim.
- Start compose timing after the ground stage so checker latency belongs only to `timings.ground`.
- The Dev20 fixture loader does not itself verify the source hash: explicitly verify its recorded `git_blob_sha1` before loading questions. Persist IDs and diagnostic metadata only; never publish ALQAC question text.
- Regenerate contracts with `scripts/export_openapi.py` and `npm run gen:types` in `web/`; inspect the generated diff for only the additive verdict change.
- Readiness assessment: no unresolved intent gaps; no migration, live provider call, deploy, or irreversible operation. Footprint is the mapped Python API/eval code and tests, the ground prompt, and two generated contract files.

## Tasks & Acceptance

**Execution:**
- [x] `api/rag/structured.py`, `api/tests/test_structured.py`, `api/tests/test_live_smoke.py` -- usage-returning `call_structured` with validation context -- tokens must be recorded.
- [x] `api/rag/pipeline_schemas.py` -- `GroundOutput` with exact-claim-id validation -- partial batch → ParseFailure.
- [x] `api/rag/stages/ground.py`, `api/tests/test_ground_stage.py` -- payload, id filtering, observe/enforce mapping, drop reasons -- core logic, unit-tested without the pipeline.
- [x] `api/rag/pipeline.py`, `api/adapters/llm/fake.py`, `api/app/deps/ask.py` -- wire the stage, checker port, `Step.check`, verdicts, `observe_only`, tokens, timings, result fields -- end-to-end behavior.
- [x] `api/tests/test_pipeline.py`, `test_stream_contract.py`, `test_route_inventory.py` -- every matrix row; `validate_stream` passes on each; V3 vs V5a with the same fake drafts gives identical claim text/order/part_id/kind -- offline proof of the draft-identity invariant.
- [x] Add `contradicted` and update the prompt/contract: `api/rag/contracts.py`, `api/prompts/ground.md`, `api/openapi.json`, `web/lib/api-types.ts`.
- [x] `eval/tools/diff_v5a_v3.py`, `eval/tests/test_diff_v5a_v3.py` -- owner decision OQ2 A, tested on `httpx.MockTransport` streams.
- [x] `eval/tools/prices.py`, `eval/tests/test_prices.py` -- price ground tokens.

**Acceptance Criteria:**
- Given V5a with fakes, when the stream is validated, then `meta.observe_only` is true, every resolved draft appears as a claim with the checker's verdict, and the checker fake recorded exactly 1 request whose prompt contains every claim id and every context chunk id.
- Given V5b (or `prod`) with any checker answer, when the stream runs, then no emitted claim has `verdict != grounded` and every citation has `source=checker`.
- Given V0/V3/B_thr/B_prompt, when run, then checker calls are 0 and the existing tests pass unchanged apart from the new zero token keys.
- Given the api, eval and root suites, when run, then they pass; the contract diff contains only the additive `Verdict.contradicted` change.

## Implementation Notes

- Implemented the checker batch schema/stage, mode-based pipeline wiring, usage accounting, prompt v2 and additive verdict contract, HTTP Dev20 diff tool and checker token pricing.
- No live provider call was made. The live diff remains owner-run as approved.
- Full API/eval verification outside the Windows sandbox: 1947 passed, 383 skipped (63.81s). Root suite: 126 passed, 1 skipped (18.38s). The final expanded grounding-stream file separately passed all 15 tests (1.46s).
- Sandbox-only TestClient hangs were isolated to Windows asyncio local socket creation; rerunning outside the sandbox completed. Two broad-suite test compatibility failures (probe stub missing usage, prompt version expectation) were fixed; all call_structured callers were audited.
- Matrix audit: observe/enforce happy paths -> test_mode_controls_grounding_and_stable_ids; foreign ID -> test_foreign_support_is_counted_and_only_context_citation_is_emitted; all-foreign -> test_enforce_all_foreign_grounded_support_drops_claim_as_no_support; partial/checker down -> test_checker_failure_is_terminal_without_claims_or_verdicts; invalid then valid -> test_bad_schema_then_good_records_retry_usage_without_parse_failure; zero drafts -> test_empty_drafts_skip_checker_timing_and_tokens; off -> test_v3_and_v5a_same_drafts_have_identical_text_order_part_kind plus test_off_presets_never_call_checker. Every covering test ran and passed, using the stream-validating harness.
- verify_freeze.py and export_openapi.py --check passed; generated contract diff contains only contradicted; git diff --check passed.

- Review completed with three independent reviewers; all 13 findings were individually triaged above. Six patch groups were implemented and verified; no finding was deferred. Low-risk rejected findings remain documented with rationale.
- Post-review final verification: API/eval 1962 passed, 383 skipped (65.43s); root 126 passed, 1 skipped (16.58s); freeze verified unchanged; git diff --check clean. Contract export check passed and the generated contract delta remains only contradicted.
- Review patches assert complete checker payloads, actual V5 presets/prod alias and the real adapter schema over MockTransport. The paired diff rejects mixed revisions, preserves bounded HTTP diagnostics and refuses existing output before HTTP.

## Spec Change Log

## Review Triage Log

| Finding | Verdict | Evidence and route |
|---|---|---|
| Blind 1: non-grounded supports affect observe coverage | false | Observe intentionally emits every real verdict with valid checker supports; the frozen rule explicitly retains citation-based coverage. Enforce independently requires grounded. Clearing supports would change the approved observe semantics. Rejected. |
| Blind 2: usage lost if a parse retry is unavailable | low | _parse_with_retry propagates provider exceptions before returning prior attempts; known usage on this rare compound failure is lost. No claim/verdict escapes and the nano-cost discrepancy is negligible; rejected because fixing exception accounting adds branches/state beyond a direct correction. |
| Blind 3: closed-book custom enforce config bypass | low | RungConfig can represent the combination, but no served preset has layout=none with grounding enabled; B0 is off and the request gate accepts registered presets, not arbitrary config bodies. Future custom configuration would require support, but no current caller reaches it. Rejected as unlikely in normal use and requiring new branching/refactoring. |
| Blind 4: one clause copied to multiple chunks | false | The checker response contract assigns clause per claim; the prompt requires null unless support is confined to one clause. Multiple chunks can legitimately span that same clause. A chunk-count-based suppression would discard valid attribution; no demonstrated invalid attribution follows solely from this code. Rejected. |
| Blind 5: paired revision mismatch undetected | low | compare_outcomes stores both git_commit fields but does not compare them, so a deployment between calls is accepted. Patch: compare revisions and classify mismatches as incomparable. |
| Blind 6: request failure diagnostics collapse | low | Non-final/error outcomes discard AskOutcome.http_status, losing safe distinctions among HTTP failures and malformed 200 streams. Patch: retain numeric/null status separately from bounded error codes. |
| Blind 7: same-date report overwrite | medium | main writes the same date-derived path without checking existence, so a second run destroys the first experiment report. Patch: refuse an existing destination before HTTP calls. |
| Blind 8: actual V5 presets not exercised | low | Pipeline tests override V3 grounding; load_rungs validates prod alias but no new stream test runs the actual V5a/V5b/prod configs. Patch with preset-based stream cases. |
| Blind 9: actual GroundOutput adapter boundary not exercised | low | test_llm_adapters covers generic strict schemas, but not this new nested verdict schema and nullable clause through call_structured. Patch with a MockTransport case. |
| Edge 1: missing checker key blocks off requests | low | build_ask_services intentionally treats checker construction like required generator construction and returns misconfigured before streaming. This is the approved fail-closed configuration behavior, with no paid checker call for off rungs. Reject partial-configuration fallback: unlikely during normally configured service use and requires new lazy/fallback machinery. |
| Edge 2: non-grounded supports affect observe coverage | false | Same verified semantics as Blind 1: citation-based observe coverage is explicitly preserved; enforce filters by grounded separately. Rejected. |
| Edge 3: usage lost on unavailable parse retry | low | Same verified compound-failure accounting issue as Blind 2, in the shared existing retry helper. Rejected under the low-finding complexity rule; display safety and terminal error behavior remain correct. |
| Verification gap 1: payload content not asserted | medium | Pre-verified gap: queued FakeChecker tests would pass if claim/evidence text were empty because they assert IDs only. Patch test with distinct texts and parsed JSON/document-block assertions. |

## Design Notes

Load `python-testing-patterns` first (AGENTS.md). `claude-api` does not apply (the checker is OpenAI).

**Why validation context, not a per-call dynamic schema:** the strict OpenAI schema stays static (cache-friendly, testable), while the exact-id rule still runs inside `call_structured`'s retry loop, so a partial batch gets its one retry and then becomes `ParseFailure`, as the AC and AD-17 require.

**Why enforce emits grounded claims now:** `prod` aliases V5b; leaving pass-through until 3.8 would ship unchecked claims on the product path (AD-2). The minimal emit here is the safety floor; 3.8 adds gaps and copy.

Payload example (question block):
```json
{"claims": [{"claim_id": "c1", "part_id": "p1", "kind": "answer", "text": "Người lao động được nghỉ 12 ngày phép năm."}]}
```

## Verification

**Commands:**
- `uv run --locked --project api pytest -q api/tests eval/tests` -- all pass
- `uv run --locked --with pytest==9.1.1 --with fonttools==4.63.0 python -m pytest -q tests` -- all pass
- `git diff --stat -- api/openapi.json web/lib/api-types.ts` -- only the additive `Verdict.contradicted` change
- `cd work && python scripts/eval_v2/verify_freeze.py` -- OK
