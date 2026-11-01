---
title: 'Story 3.1 — Model Ports, Adapters & Week-2 Model Selection'
type: 'feature'
created: '2026-11-01'
baseline_commit: '8a1f330428987be7ed24cc7f8c630c4b0ba102ec'
status: 'done'
route: 'dispatch'
review_loop_iteration: 1
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-3-context.md'
  - '{project-root}/_bmad-output/planning-artifacts/prds/prd-RAG-2026-10-14/addendum.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Only the `Embedder` port exists; the pipeline (3.3+) needs generator, checker and reranker ports, one structured-output helper, a shared article-mode scorer, and `models.yaml` pins that come from a traceable week-2 selection instead of guessed names.

**Approach:** Add three Protocol ports with Pydantic I/O, httpx-only adapters (DeepSeek stream, OpenAI Structured Outputs, rerank), `call_structured()`, a role-based `models.yaml` loader enforcing checker≠generator family, promote `eval_retrieval.py` with `retrieval_metrics()`, and `scripts/bakeoff.py` that writes the selection note/JSON and pins `models.yaml`.

## Boundaries & Constraints

**Always:** Provider SDKs and provider HTTP calls live only under `api/adapters/`; adapters use `httpx` (no SDK packages, matching `adapters/embed/openai.py`). Temperature 0. Every unavailability is one typed exception per port, never partial content/order. `call_structured` validates with Pydantic, retries once, returns `ParseFailure{stage, reason, raw}` with zero side effects. `ConfigError` subclasses `ValueError` so existing callers keep working. `load_models_config()` keeps its signature and `EmbeddingConfig` return (5 callers). Page mode is labelled "diagnostic", never Recall@k. Dev split only; frozen eval artifacts untouched.

**Never:** No pipeline/stages/`RungConfig` (3.2/3.3), no CLI report (3.3), no checker–human agreement (Epic 4), no new DB migration, no change to `work/tools/eval_retrieval.py` or its tests, no secrets in files.

**Decisions (owner, 2026-11-01):**
- Scope: one spec for the whole story (no split), accepting the ~2,300-token size.
- Keys: DeepSeek and OpenAI adapters get one opt-in live smoke test each (`DEEPSEEK_API_KEY`, `OPENAI_API_KEY`; skipped when unset). No rerank key yet: the rerank adapter is verified with `httpx.MockTransport` only; its live smoke is added when the owner supplies the key.
- Rerank provider: Jina `jina-reranker-v2-base-multilingual` only (multilingual incl. Vietnamese; cost to be confirmed with a dated `price_ref` in the selection note).
- Embedding: `text-embedding-3-large`@1024 is the selection for the embedding role (no migration, no reseed). A later embedding change is config-only in code but accepted to require a full re-embed + index rebuild (and a `halfvec` migration if the dimension changes).
- Dev trial: not run now; the note says "no Dev trial run". Trial code path and tests are still built; the trial runs once the rerank key exists.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected | Error handling |
|---|---|---|---|
| Schema-invalid once | fake port bad→good | port called 2×, parsed object | — |
| Schema-invalid twice | fake port bad→bad | `ParseFailure` with verbatim `raw`, no writes | returned, not raised |
| Checker 429 once | MockTransport 429→200 | one retry, normal result | — |
| 429/timeout twice | any adapter | `GeneratorUnavailable`/`CheckerUnavailable`/`RerankUnavailable` | no partial content |
| Stream cut mid-way | DeepSeek SSE truncated | retry once, then `GeneratorUnavailable` | buffered text discarded |
| Same family | `checker.family == generator.family` | `ConfigError` | load fails |
| Missing field | role without `family` | `ConfigError` naming the role | load fails |
| Trial candidate fails | 1 of N errors | own row with reason; others full rows; pin blocked until rerun | — |

</frozen-after-approval>

## Code Map

- `api/rag/ports.py` -- stdlib-only by design (docstring); existing `Embedder`, error classes with `code`. Do NOT add Pydantic here.
- `api/config/models.py` -- strict `embedding:` loader (`load_models_config`, unknown-key rejection) to extend.
- `api/config/models.yaml` -- only `embedding:` today; comment ties `dimension` to `db/migrations/0005_corpus_schema.sql`.
- `api/adapters/embed/openai.py` -- pattern to copy: `connect(environ, config)`, httpx client injection, `_error_message`, env-only base URL.
- `api/adapters/embed/fake.py`, `api/adapters/search_index/fake.py` -- fake pattern.
- `api/tests/test_boundary.py` -- `ALLOWED_IMPORTERS` single source map; extend, don't duplicate.
- `api/tests/test_models_config.py` -- existing loader tests to keep green.
- `work/tools/eval_retrieval.py` (+ `work/tools/tests/test_eval_retrieval.py`) -- source to promote; `evaluate`, `covers`, `mean_metrics` already implement article mode.
- `eval/tools/` (empty), `eval/README.md`, `eval/pytest.ini` (`pythonpath = ../api`), CI step `pytest -q eval/tests`.
- `tests/test_repo_layout.py:431` -- `git check-ignore` pattern for the gitignore assertion.
- `api/testing/index_fixture.py` -- DB seed only; no `FixtureSearchIndex` exists yet.

## Tasks & Acceptance

**Execution:**
- [x] `api/rag/model_ports.py` -- `Generator.generate_stream`, `Checker.check_batch`, `Reranker.rerank` Protocols; Pydantic request/result models (result carries `ttft_ms`, token usage); `GeneratorUnavailable`/`CheckerUnavailable`/`RerankUnavailable` with `code` -- ports are not wire contracts (same rule as `ports.py`), so not in `contracts.py`.
- [x] `api/rag/structured.py` -- `call_structured(port, schema, prompt, *, stage)` + `ParseFailure` dataclass.
- [x] `api/config/models.py` + `models.yaml` -- roles `embedding`, `generator`, `checker`, `reranker`, each with `provider`, `model`, `family`, `price_ref`, `selection_id`; embedding keeps its extra keys; `load_model_roles()` returns all roles; `ConfigError`; family check.
- [x] `api/adapters/llm/deepseek.py`, `api/adapters/llm/openai_checker.py`, `api/adapters/rerank/jina.py`, `api/adapters/llm/fake.py`, `api/adapters/rerank/fake.py`, `api/adapters/registry.py` -- adapters + `resolve(role, environ)` keyed by `provider`.
- [x] `api/tests/test_model_ports.py`, `test_structured.py`, `test_llm_adapters.py`, `test_rerank_adapter.py`, `test_adapter_parity.py`; extend `test_models_config.py`, `test_boundary.py` (`openai`, `deepseek`, `jina`, `httpx` → `adapters/`, plus `rag/ingest/trigger.py` for httpx if still needed) -- I/O matrix + exactly-three-ports import test.
- [x] `eval/tools/eval_retrieval.py` + `eval/tests/test_eval_retrieval.py` -- copy, add `retrieval_metrics(run, gold, k=5)` article-mode, rename pdf output label to "diagnostic"; update `eval/pytest.ini` pythonpath.
- [x] `eval/tools/fixture_index.py` -- `FixtureSearchIndex` over `work/data/fulltext_cache` + article index (BM25 in-memory) for trial runs.
- [x] `scripts/bakeoff.py` + `api/tests/test_bakeoff.py` -- writes `eval/runs/model-selection-<date>.{md,json}` (per role: model, source, one-line reason, dimension; trial rows; `models.yaml` snapshot + sha256), one-knob diff check, refuses `--pin` on incomplete report, pins `model` + `selection_id`. A trial runs BOTH arms: base and candidate each get >=30 sequential Dev queries (first query of each arm excluded from the p50 as cold start), and the trial row records one `base_p50_ms` and one `candidate_p50_ms`. `validate_trial` rejects knobs the probe does not wire. The note claims Dev-split compliance only for what the tool verifies.
- [x] `tests/test_repo_layout.py` -- `*.key`/`*.pem`/`.env*` ignored and none tracked (except `.env.example`).
- [x] `.env.example`, `eval/README.md` -- add `DEEPSEEK_API_KEY`, `DEEPSEEK_BASE_URL`, `JINA_API_KEY`; promoted tool listed.
- [x] `api/tests/test_live_smoke.py` -- opt-in DeepSeek + OpenAI checker smoke (skip without key); rerank smoke deferred until `JINA_API_KEY` exists.
- [x] `eval/runs/model-selection-2026-11-01.md` -- the actual selection note (research per role), then pin `models.yaml`.

**Acceptance Criteria:**
- Given the repo, when the boundary test runs, then no provider SDK/HTTP import exists outside `api/adapters/`.
- Given a model id changed in `models.yaml`, when the parity test runs with fake adapters, then outputs are identical and no code changed.
- Given dev qrels and a run, when `retrieval_metrics` scores article mode, then a gold `(law_id, article_id)` counts when any top-5 chunk's `article_ids` contains it, and results equal `work/tools` `evaluate` on the same inputs.
- Given a trial config set, when candidates differ in more than one field, then `bakeoff.py` exits non-zero.
- Given a completed selection, then `models.yaml` pins `model` + `selection_id` per role and the artifact holds the yaml snapshot and its hash.

## Implementation Notes

- The Dev trial has not run (owner decision: `JINA_API_KEY` pending); the note says "No Dev trial run" and re-pinning from a new note is required after the trial.
- The rerank live smoke is deferred until `JINA_API_KEY` exists; DeepSeek/OpenAI smokes are key-gated per the frozen decision.
- The registry registers exactly one connector per role (no provider switching); the bake-off's wired knobs reflect that.
- `FixtureSearchIndex` needs the local, gitignored `work/data` caches; CI tests it synthetically.
- `api/config/models.yaml` is pinned LF via `.gitattributes` so the selection record's sha256 survives Windows checkouts.

## Spec Change Log

- 2026-11-01, review loop 1 (step-04 bad_spec loopback): Trial protocol amended — review verified the implemented trial probed only the candidate arm (the one-knob base check was decorative, so the report could not compare base vs candidate), generated an unverifiable "Dev split only" note claim, and accepted knobs the probe does not wire. Amended the bakeoff task line and Design Notes to require both arms with per-arm p50, knob-wiring validation, and verified-only Dev-split claims. Known-bad state avoided: a deferred Dev trial whose evidence cannot support the selection decision it exists to justify. KEEP (must survive re-derivation): three Protocol ports with frozen Pydantic I/O and one typed `*Unavailable{code}` per port, never in `contracts.py`; strict models loader (`ConfigError` subclassing `ValueError`, case-insensitive family rule, `load_models_config` signature/`EmbeddingConfig` preserved); httpx-only adapters with retry-once structure, env-only base URLs, `connect(environ, config)` pattern and MockTransport test style; `call_structured` retry-once + `ParseFailure{stage, reason, raw}` returned-not-raised; promoted `eval_retrieval` with `retrieval_metrics(run, gold, k=5)` article mode, "pdf (diagnostic)" label, and parity with the frozen `work/tools` scorer; `FixtureSearchIndex` BM25 (k1=1.2, b=0.75) over fulltext_cache + article index with `as_chunk()` run shape; bakeoff report/pin/one-knob/trial machinery except the single-arm probe; boundary, repo-layout, live-smoke and `.env.example` additions; all four verification suites green.

## Review Triage Log

### Loop 1 (2026-11-01, step-04)

**Routing summary:** 1 `bad_spec` entry (loopback), 20 `patch` entries (moot this pass, carried), 1 `defer`, 15 rejected.

**bad_spec — loopback:**

- blind-hunter `scripts/bakeoff.py:run_trial` — `medium` — verified in the diff: `run_trial` probes only the candidate (`runner(role, candidate, queries)`); the base is validated by the one-knob check and then never measured, so the report's Base|Candidate table carries one p50 and the trial cannot confirm the choice (the note's own stated purpose). The spec's task ("trial rows") and Design Notes ("Trial p50 latency", singular) under-specified the arms. Fix requires an artifact-shape change and a spec amendment -> bad_spec.
- blind-hunter `scripts/bakeoff.py:render_note` — `low` — member: the note hardcodes "Dev split only: the Test split was not retrieved" without the tool ever verifying query provenance; folded into the same trial-protocol amendment.
- edge-case `scripts/bakeoff.py:probe_candidate` — `low` — member: `validate_trial` accepts any one-knob diff (nested-aware), but the probe reads only top-level keys (`model`, `top_n`), so an unwired knob trialled silently; folded into the same amendment.

**patch (moot this pass — carried to the post-loopback review):**

- blind-hunter+edge-case `api/adapters/llm/openai_checker.py:strict_json_schema` — `medium` — verified by running `model_json_schema()`: Pydantic emits `minimum`/`maximum` for `Field(ge/le)` and omits defaulted fields from `required`; OpenAI strict mode requires every property in `required` and forbids those keywords, so any realistic grounding schema 400s. The live smoke's all-required, unbounded schema is the one shape that passes. Smallest fix: extend the transform (all-required, strip unsupported keywords) + a bounded/optional-schema test.
- edge-case `api/adapters/llm/deepseek.py:_one` — `medium` — verified: `httpx.ResponseNotRead` subclasses `RuntimeError`, not `httpx.HTTPError`, so a 400/401 on a real streamed response escapes `_stream`'s handler and crashes instead of raising `GeneratorUnavailable` (violating the frozen "one typed exception per port"). MockTransport buffers content, which is why the existing 400 test passes. Fix: read the body before parsing on error statuses.
- verification-gap `api/adapters/llm/deepseek.py:generate_stream` — gap, pre-verified — no test covers retryable-failure-then-success (429/truncated stream on attempt 1, complete stream on attempt 2); checker and reranker have that arm. Fix: MockTransport test asserting the second attempt's text and `calls == 2`.
- verification-gap `scripts/bakeoff.py:probe_candidate` — gap, pre-verified — the default probe path (registry.build + per-role request construction + `FixtureSearchIndex.from_work`) is never executed by a test; every test injects `probe`. Fix: one test running `run_trial` without `probe`, with `registry.build` monkeypatched to fakes and a synthetic fixture index.
- edge-case+vg-other `scripts/bakeoff.py:main` — `low` — verified: `main` catches only `SelectionError`/`OSError`; `connect` raises `ValueError` for a missing key and `registry.build` raises `ConfigError`, both outside the per-query try, so a setup failure exits 1 with a traceback instead of the documented exit 2. Fix: catch `(ConfigError, ValueError)` and re-raise as `SelectionError`.
- edge-case `api/adapters/rerank/jina.py:_one` — `low` — the adapter rejects more-than-`top_n` results but accepts fewer than requested, which the port promise ("never partial order") should also reject. Fix: direct check.
- blind-hunter `eval/tools/eval_retrieval.py` docstring — `low` — the docstring examples use work/tools-era relative paths and the promoted tool has no sys.path bootstrap (unlike `bakeoff.py`), so the CLI is not runnable standalone as documented. Fix: bootstrap `api/` on sys.path and update the examples.
- blind-hunter `scripts/bakeoff.py:report_complete` — `low` — a non-empty `sha256` field counts as proof without recomputing `sha256(content)`; a mismatched report passes the `--pin` gate. Fix: recompute.
- blind-hunter `eval/runs/model-selection-2026-11-01.json` snapshot — `low` — verified: the artifact hash matches the LF text but not the raw on-disk bytes (`pin_models_yaml` writes CRLF on Windows via `Path.write_text` default newline translation), so `sha256sum` on the file disagrees with the recorded hash. Fix: write with explicit LF and hash the same bytes a verifier would read.
- blind-hunter `api/adapters/registry.py:resolve` — `low` — `load_model_roles(path)` runs before the `role in ROLE_NAMES` check, so an unknown role against a broken yaml reports the yaml error. Fix: reorder.
- blind-hunter `api/adapters/registry.py` — `low` — no invariant ties `_CONNECTORS` to `ROLE_NAMES`; a future role without a connector `KeyError`s inside `build`. Fix: parity test.
- blind-hunter `api/adapters/rerank/jina.py:_one` — `low` — descending-score order is trusted, never checked; a provider returning unsorted scores flows through. Fix: verify descending order (or sort), else `RerankUnavailable`.
- blind-hunter `api/adapters/llm/fake.py`, `api/adapters/rerank/fake.py` — `low` — `FakeReranker` ignores `top_n` and `FakeGenerator.fail` bypasses the scripted queue; pipeline tests written against fakes can pass where the live adapter errors. Fix: honor `top_n` in the fake.
- blind-hunter `scripts/bakeoff.py:validate_trial` — `low` — 30 duplicate query strings pass; the p50 of one repeated query is meaningless. Fix: reject duplicates.
- blind-hunter `tests/test_repo_layout.py:test_secret_files_are_gitignored_and_none_are_tracked` — `low` — the test never checks that `.env.example` carries no assigned values, the leak it is named for. Fix: add that assertion.
- blind-hunter `scripts/bakeoff.py:main` — `low` — `--date` is independent of `selection_id`, so `--date 2026-12-01` writes a file named 2026-12-01 containing `selection_id: model-selection-2026-11-01`. Fix: validate consistency.
- vg-other `scripts/bakeoff.py` docstring — `low` — the docstring documents exit 2 for an incomplete report, but an incomplete report without `--pin` returns 0. Fix: align docstring or behavior.
- blind-hunter `eval/tools/fixture_index.py:_article_text` — `low` — articles whose heading is not found are silently dropped (`if text:`) with no count or warning. Fix: warn.
- edge-case `eval/tools/eval_retrieval.py` normalizers — `low` — verified: `rag.text.norm_article_id` strips clause references ("Điều 5 khoản 2" -> "5") while frozen `work/tools/textutil.py` keeps "5 khoản 2"; the parity AC breaks for clause-suffixed ids and the parity test covers only plain/letter ids. Fix: pin the covered id formats in the parity test and document the divergence.
- blind-hunter spec frontmatter vs `sprint-status.yaml` — `low` — the spec said `in-review` while sprint-status said `in-progress`. Fixed by syncing sprint-status to `review` (workflow bookkeeping).

**defer:**

- blind-hunter `scripts/bakeoff.py:probe_candidate` generator probe — `maybe-false` (unverified `medium`) — whether `max_tokens=64` produces an unrepresentative trial p50 depends on the owner's intent for the trial workload, which the spec does not settle; `finish_reason == "length"` handling belongs to 3.3. Would settle: owner decision on the trial's generator workload.

**rejected:**

- blind-hunter trial-latency-only (reranker quality) — `false` — Design Notes scope the trial to latency; rerank quality validation is Story 3.5/3.6's scope, so the intent excludes it.
- blind-hunter `MIN_QUERIES` cold-start counting — `false` — ">=30 sequential queries, first query excluded" reads as 29 warm samples; the code matches the spec wording.
- blind-hunter no retry backoff — `false` — the frozen matrix mandates exactly one retry with no delay requirement; immediate retry is the plain reading and tests assert it.
- blind-hunter `call_structured` identical retry — `false` — the frozen block mandates "validates with Pydantic, retries once"; implemented exactly.
- blind-hunter checker refusal handling — `false` — a refusal maps to `CheckerUnavailable` -> `grounding_unavailable` -> the failure turn, which is the correct epic UX; no distinct refusal outcome is in scope.
- blind-hunter per-attempt `ttft_ms` — `false` — bakeoff measures wall-clock around the whole call (retries included); no consumer of `ttft_ms` exists, and the field documents the successful attempt's TTFT.
- blind-hunter promoted/frozen scorer drift — `false` — `work/tools/eval_retrieval.py` is frozen by `verify_freeze.py`; the parity AC is tested.
- blind-hunter `eval/tests` dependency on `work/` — `false` — `work/` ships in-repo and the parity AC requires comparing against it.
- blind-hunter fixture lifecycle filtering — `false` — the intent scopes the fixture to latency trial runs; in-force filtering is citation quality, later stories' concern.
- blind-hunter+verification-gap live smoke key gating — `false` — the frozen owner decision (2026-11-01) defines opt-in as key presence; CI skipping is the designed behavior, and the local stale-key failure is environmental.
- blind-hunter adapter copy-paste — `false` — the spec Code Map says "pattern to copy" from `adapters/embed/openai.py`.
- blind-hunter `price_ref` without price figures — `false` — the spec defines `price_ref` as "a short string (source URL + date)"; implemented.
- edge-case empty-document rerank in the trial — `false` — error rows + "pin blocked until rerun" is exactly the frozen matrix's specified behavior.
- blind-hunter missing `JINA_BASE_URL` — `false` — the spec task enumerates the env vars and omits it; not in scope.
- blind-hunter silent overwrite of the checked-in record — `low`, rejected — the harm is a regenerated `generated_at` on an otherwise identical record, and any real fix adds CLI surface.

### Loop 2 (2026-11-01, step-04 re-run after the bad_spec loopback)

**Routing summary:** no `bad_spec`/`intent_gap`; 24 `patch` entries dispatched to the implementation agent; 3 rejected (1 carried); 5 bookkeeping fixes applied by the orchestrator.

**Loop-1 rows re-checked (post-loopback):**

- `bad_spec` trial protocol (3 members) — resolved — the two-arm trial (same ≥30 queries per arm, first excluded per arm, `base_p50_ms` + `candidate_p50_ms`), unwired-knob rejection (`unwired_knob`), duplicate-query rejection and the provenance-scoped note wording are implemented and tested (`test_both_arms_run_and_the_first_query_is_excluded_from_each_p50`, `test_an_unwired_knob_is_rejected`, `test_duplicate_queries_are_rejected`; the note says it "cannot verify query provenance").
- Loop-1 `patch` rows resolved in the re-derivation: strict-schema transform (resolved for bounded/optional objects; residual Literal/tuple gaps re-opened below as new findings), DeepSeek `response.read()` (resolved; its guard test re-opened below), retry-then-success test, default-probe test (reranker only; the other three arms re-opened below), setup-error exit 2, Jina fewer-than-expected rejection, eval CLI bootstrap + docstring examples, `report_complete` sha recompute, explicit-LF pin writes, `resolve` role-check-first, `_CONNECTORS` parity test, descending-score check, `FakeReranker` top_n, duplicate-query rejection, secret-test assigned-values check, date/selection-id consistency, bakeoff exit-code docstring, fixture drop warning.
- Loop-1 `patch` row NOT fully resolved: normalizer divergence — the promoted docstring claims the divergence is "pinned by the parity test" but no test exercises clause-suffixed ids; re-opened below.
- Loop-1 `defer` (generator probe `max_tokens=64`): still deferred — the owner's decision on the trial workload is pending.
- Loop-1 rejected row carried: live-smoke key gating re-asserted this loop and carried `false` (frozen owner decision 2026-11-01 defines opt-in as key presence).
- Loop-1 BH-25 (spec vs sprint-status): now actually synced — `sprint-status.yaml` set to `review`.

**Loop-2 findings (patch — dispatched):**

- blind+verify `api/adapters/llm/openai_checker.py:strict_json_schema` — `medium` — verified by transform probes: a single-value `Literal` loses `const` and degrades to an unconstrained string; a tuple schema loses `items` after `prefixItems` is stripped; multi-value `Literal` (enum) survives. patch: const→enum for single literals, tuple→items (or reject unsupported shapes with a clear error) + transform tests.
- blind `scripts/bakeoff.py:report_complete` — `medium` — the `--pin` gate accepts a trial row containing only `{"status": "complete"}`; `base_p50_ms`/`candidate_p50_ms`/provider/selection_id are never checked, so a hand-edited report can pin without evidence. patch: require the evidenced fields + test.
- blind `scripts/bakeoff.py:_WIRED_KNOBS` — `low` — a `provider` knob is advertised for every role, but the registry registers one connector per role, so a provider trial fails at setup and could never be pinned. patch: drop `provider` from the wired set until a second connector exists + test.
- blind `scripts/bakeoff.py:validate_selection` — `medium` — unknown top-level keys are ignored (a `"trial"` typo silently yields a pin-able "no Dev trial run" report) and the checker≠generator family rule is not applied before the report is written. patch: reject unknown top-level and per-role keys; apply the casefolded family check + tests.
- blind `scripts/bakeoff.py:pin_models_yaml` — `low` — the whole-line rewrite drops inline trailing comments despite the "preserving all comments" docstring (the shipped file currently has none). patch: preserve a trailing `# comment` suffix + test.
- blind `scripts/bakeoff.py:run_trial` — `low` — a reranker trial rebuilds the full-corpus fixture index once per arm. patch: build once in `run_trial` and pass it to both arms.
- blind `scripts/bakeoff.py` `--trial` help — `low` — claims "(Dev split only)" although the tool cannot verify query provenance. patch: reword.
- edge `api/adapters/llm/openai_checker.py:_one` — `low` — a non-object `choices[0]` (null, string, number) raises `AttributeError` instead of `CheckerUnavailable`. patch: isinstance guard + test.
- edge `api/adapters/rerank/jina.py:_parse` — `low` — a NaN/Infinity `relevance_score` passes the type and order checks and reaches the pipeline. patch: `math.isfinite` check + test.
- blind `api/adapters/registry.py` — `low` — `path: str | object` collapses to `object`. patch: `str | Path`.
- blind `api/config/models.py:_check_strings` — `low` — unused `path` parameter. patch: remove it.
- blind+edge `eval/tests/test_eval_retrieval.py` — `low` — the docstring claims the normalizer divergence is "pinned by the parity test" but no clause-suffixed case exists. patch: add the divergence case pinning both implementations' behavior.
- edge `eval/tools/eval_retrieval.py:main` — `low` — `--bootstrap 0`/negative indexes an empty resample list (IndexError traceback). patch: validate positive + test.
- edge `eval/tools/eval_retrieval.py:read_json_or_jsonl` — `low` — a scalar top-level JSON escapes as a mid-iteration TypeError/ValueError. patch: clean `ValueError` + test.
- verify-other `eval/tools/eval_retrieval.py:load_qrels` docstring — `low` — says an evidence entry missing `law_id`/`article_id` "is ignored" but the code raises (text inherited from the frozen source). patch: correct the promoted docstring.
- verify-other `eval/tools/fixture_index.py:_article_text` — `medium` — verified against the real `work/data` tree: 831 of 4885 articles (17%) are dropped because `^\s*` consumes a preceding blank line and the following-heading search re-matches the heading itself (largest losses in core laws, e.g. `core_91-2015-QH13_bo-luat-dan-su`: 131 articles). patch: anchor `^[ \t]*` and search for the following heading after the heading line + a synthetic blank-line test.
- blind+verify `api/tests/test_adapter_parity.py:test_model_id_change_with_fakes_keeps_outputs_identical` — `medium` — the test ignores its `role` argument and builds `FakeGenerator` directly, so a changed model id never travels the loader; hardcoding the model inside any adapter would keep the whole suite green. patch: drive the changed pin through `registry.build` over MockTransport and assert the outgoing payload model for all three roles.
- blind `api/tests/test_adapter_parity.py:test_default_selection_matches_the_shipped_models_yaml` — `low` — compares model/selection_id/dimension only; `provider`/`family` can drift between `DEFAULT_SELECTION` and `models.yaml` undetected. patch: compare those too.
- verify `api/tests/test_llm_adapters.py` — gap, pre-verified — no test serves a streamed error response (`MockTransport` with `json=` preloads the body), so the `response.read()` guard is unexercised and could be deleted with the suite green. patch: add a streamed-400 test (`httpx.ByteStream`) asserting `GeneratorUnavailable` and exactly one call.
- verify `api/tests/test_bakeoff.py` — gap, pre-verified — the default probe's generator/checker/embedding arms are never executed; only the reranker branch runs under the monkeypatched build. patch: per-role `probe_candidate` tests asserting the port call (and `top_n` for the reranker).
- verify `tests/test_repo_layout.py` + `api/tests/test_bakeoff.py` — gap, pre-verified — the `models.yaml text eol=lf` attribute line and the checked-in record's sha256 are unguarded; a CRLF re-checkout breaks the recorded hash with all suites green. patch: assert the new attribute line in the layout test and recompute the hash from the checked-in `api/config/models.yaml` against the checked-in `eval/runs/model-selection-2026-11-01.json`.
- blind `tests/test_repo_layout.py` secret test — `low` — treats every `*_URL` value as a secret although `web/.env.example` documents `NEXT_PUBLIC_SUPABASE_URL` as public. patch: drop `_URL` from the secret suffixes.
- blind `api/tests/test_models_config.py:test_role_keys_are_required_on_every_role` — `low` — misnamed: it asserts unknown-key rejection (adds `batch_size`), duplicating the unknown-key test. patch: rename to match its content.
- edge `scripts/bakeoff.py:pin_models_yaml` — `low` — a pinned value containing ` #` would be silently truncated as a YAML comment. patch: yaml-quote the pinned values.

**Loop-2 findings (rejected):**

- blind `api/rag/structured.py` post-loop `assert` + `paired_bootstrap` assert — `false` — `call_structured`'s loop invariant (each iteration returns or sets `failure`; exactly two iterations) makes the `assert failure is not None` redundant but harmless under `-O`; `paired_bootstrap`'s assert only changes the exception type for inputs that `--bootstrap` validation (patched above) now rejects.
- edge `api/tests/test_boundary.py` AC1 comment — `false` — the `httpx` allowance for `rag/ingest/trigger.py` is sanctioned by the spec's own task text.
- blind live-smoke key gating — carried `false` from Loop 1 (frozen owner decision 2026-11-01).

**Bookkeeping fixes (orchestrator, this loop):**

- `sprint-status.yaml` synced to `review` (spec is `in-review`).
- Task line `eval/runs/model-selection-2026-11-XX.md` pointed at the delivered `model-selection-2026-11-01.md`.
- Loop-1 routing summary "20 rejected" corrected to "15 rejected".
- Loop-1 patch rows given per-item resolution status above.
- `## Implementation Notes` filled in.

## Design Notes

Trial: each arm (base and candidate) runs ≥30 sequential queries, first query excluded from the p50 as cold start; the report records one p50 per arm. `price_ref` is a short string (source URL + date). Model names/prices refresh after 2027-04 (addendum §B).

Pending owner action: supply `JINA_API_KEY` → add the rerank live smoke and run the one-knob Dev trial, then re-pin `models.yaml` from the new note.

## Verification

**Commands:**
- `uv run --locked --project api pytest -q api/tests` -- all pass
- `uv run --locked --project api pytest -q eval/tests` -- all pass
- `uv run --locked --with pytest==9.1.1 --with fonttools==4.63.0 python -m pytest -q tests` -- all pass
- `python scripts/eval_v2/verify_freeze.py` (from `work/`) -- frozen artifacts unchanged
