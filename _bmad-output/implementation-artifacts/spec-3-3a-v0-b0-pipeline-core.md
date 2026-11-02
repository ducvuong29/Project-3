---
title: 'Story 3.3a — V0/B0 Pipeline Core'
type: 'feature'
created: '2026-11-02'
status: 'done'
baseline_commit: 68db69796c27c3e70c3522dc9e89072418090651
route: 'dispatch'
review_loop_iteration: 1
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-3-context.md'
  - '{project-root}/_bmad-output/planning-artifacts/architecture/architecture-RAG-2026-10-16/ARCHITECTURE-SPINE.md'
---

<!-- Story 3.3 split 2026-11-02 (owner): 3.3a pipeline core (this file), 3.3b eval-only SSE route + grammar test, 3.3c scorer + week-4 checkpoint. See deferred-work.md. -->

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** No ask pipeline exists: V0 and B0 cannot run from question to claims, so no Rung can be measured and later Rungs have nothing to add stages to.

**Approach:** Add `api/rag/pipeline.py`, one pipeline driven by a `ResolvedAsk` + frozen `RungConfig`. It runs `lang_check → split_parts → retrieve → hydrate → context → generate → compose → emit` (skipped stages per flags) and yields contract event models plus a `PipelineResult` that 3.3b streams and 3.9 logs. Everything is tested with fake ports.

## Boundaries & Constraints

**Always:**
- Spine AD-1/4/7/17 and the "Ask Pipeline per Rung" section are binding.
- Ports are injected: Embedder, SearchIndex, Generator, `ChunkStore` (new) and `TokenCounter` (new). `rag/` never imports `app/` or provider SDKs.
- Every structured LLM output goes through validate-and-retry-once. On a `ParseFailure`:
  - split → one Part `p1` = the whole question, `split_fallback=true`
  - generate → terminal `error{generation_failed}` with zero claims
- Empty usable context (no hits, all dropped, or budget 0) → 0 generate-stage calls (split still runs when `split_parts` is on). Each Part gets exactly one `gap{part_not_found, text=REFUSAL_VI}` and the run ends `final{answer_status=refused}`.
- The draft never leaves the process. Claims carry `verdict=unchecked` and `Citation.source=generator`. Citations come only from `cited_chunk_ids` that are in the built context; other ids are dropped.
- Retrieval reads exactly `{index_version}__{layout}__{tokenizer}` (V0 → `live__fixed__word` in prod).
- Timings: all 15 AD-17 keys plus `time_to_first_status_ms`, from an injectable monotonic clock, 0 for skipped stages.
- `stop_after=retrieve` ends with `final{answer_status:null, stopped_after:"retrieve"}`.
- `debug=true` yields exactly one `debug` event before the terminal.
- Port outage: an exception raised by an Embedder, SearchIndex or ChunkStore call ends the run with `error{internal, retryable=true, message_vi=<fixed text>}`. No claims; debug (if on) is emitted right before it. An exception from a Generator call → `error{generation_failed}`. Catch only at port call sites and only Exception (never BaseException). The exception text never goes into `message_vi`. `PipelineResult` records the error code and the failed stage. No retry in the pipeline.
- Every event sequence passes `contracts.validate_stream`.
- Backend copy goes in `messages_vi.py`. Any contract change regenerates `openapi.json` and `api-types.ts`.

**Never:**
- No HTTP route, SSE serialization, `X-Eval-Key` or auth (3.3b).
- No scorer or checkpoint runs (3.3c).
- No rerank, xref, gate, ground, `status.compute`, date window or domain filter (3.4–3.8).
- No `pipeline_log` write (3.9) and no DB migration.
- No edits to frozen eval artifacts or planning docs.

**Decisions (owner, 2026-11-02):**
- B0 uses a new closed-book prompt `api/prompts/claims_closed_book.md`. The generator gets the question directly, with no documents and no citations. When `layout=none`, the prompt set is `{split, claims_closed_book}`: `claims_closed_book` replaces `claims`, and `exceptions` is not consumed because the closed-book prompt also emits `kind=exception`. The 3.2b prompt-set rule is extended accordingly, so B0's `prompt_set_hash` changes.
- Story 3.3 is split three ways (see the header comment).
- B0 keeps `exceptions_prompt: true` in `rungs.yaml`; for `layout=none` the closed-book prompt covers exception claims. Only B0's `description` in `rungs.yaml` is reworded. Spine and epic are unchanged.
- `split_fallback` is carried on the `parts` event (additive `split_fallback: bool = False`; `SCHEMA_VERSION` stays 2) and in `PipelineResult`, not on `meta`, because `meta` is emitted before split runs. When `split_parts` is off, no `parts` event is emitted. The epic AC wording "meta.split_fallback" needs an owner-approved one-line edit (recorded in deferred-work).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected | Error handling |
|---|---|---|---|
| Non-Vietnamese | "What is the inheritance law?" | `meta`, then `final{answer_status:null, message_vi:"Hệ thống hiện chỉ trả lời câu hỏi bằng tiếng Việt."}`; generator and checker 0 calls | — |
| No diacritics | "nguoi lao dong duoc nghi phep bao nhieu ngay" | accepted, pipeline continues | — |
| Multi-part | split returns p1, p2 | `parts` event; every claim's `part_id` ∈ {p1, p2} | — |
| Split broken twice | invalid JSON ×2 | one Part `p1`, `split_fallback=true` | — |
| Union | same chunk hit by 2 Parts | one entry, max score | — |
| Sync fault | hit with no `chunks` row | hit dropped, `sync_faults` lists its id | — |
| Budget skip | chunk 1 > remaining budget, chunk 2 fits | chunk 1 skipped, chunk 2 added, `context_overflow=true` | — |
| Budget 0 / zero hits | — | 0 generate-stage calls (split still runs when `split_parts` is on); one `part_not_found` gap per Part; `refused` | — |
| Generate broken twice | invalid JSON ×2 | `error{generation_failed}`, no claim | — |
| B0 | `rung=B0` | no retrieve/hydrate/context; claims have `citations=[]` | — |
| stop_after retrieve | V0, `debug`, `stop_after=retrieve` | `retrieved`, `debug`, then `final{answer_status:null, stopped_after:"retrieve"}`; generator 0 calls | — |
| Port outage | embedder/index/store raises mid-retrieve | `error{internal, retryable=true}`; generator 0 calls; stream passes `validate_stream` | — |

</frozen-after-approval>

## Code Map

- `api/app/ask_gate.py:72` `ResolvedAsk` -- pipeline input; do not change. It has no config hash or commit, and `question_date=None` for non-eval callers, hence `PipelineEnv`.
- `api/rag/config.py:76` `RungConfig`; `config_hash()` :425.
- `api/rag/prompts.py:32,34,37,138` -- add `claims_closed_book` to `PROMPT_NAMES` and `PROMPT_ORDER`, add `<part`/`</part>` to `_DELIMITERS`, and add the `layout=none` rule to `rung_prompt_names`.
- `api/rag/domains.py:40` `corpus_as_of(conn) -> date | None` -- 3.3b's source for `PipelineEnv.corpus_as_of` (the date at 00:00 Asia/Ho_Chi_Minh, as an aware datetime).
- `api/rag/contracts.py:474-560` -- event models.
  - `Timings` is at :427 (fields are `int | None`).
  - `DebugChunk` :459 needs file, law_id, article_ids, pages, rank, score, stage. `Citation` :396 needs doc_id, effective_date, display.
  - `validate_stream` (:604) is the oracle.
  - Add `split_fallback: bool = False` to `AskEventParts` (additive, `SCHEMA_VERSION` stays 2).
  - `RetrievedArticle.doc_number` = `documents.law_id`, which is the số hiệu.
- `api/rag/structured.py:37` -- `call_structured` takes only a `Checker`. Extract the retry loop and add a `Generator` variant that also returns ttft and usage. Keep the `call_structured` signature.
- `api/rag/model_ports.py:120` `Generator.generate_stream` -- buffered; `GenerateResult.ttft_ms`.
- `api/rag/ports.py`:
  - collection grammar :35-74
  - `SearchQuery` :183 (`fusion="none"`, `limit=retrieve_top_k`)
  - `Hit` :206 (payload has `law_id`, `article_ids`, no text)
- `api/rag/prompts.py:220` `build()` -- add an optional escaped `<part id="…">` block list. claims, exceptions and closed-book read Parts, so bump those prompts to `version: 2` with a one-line part_id rule.
- `api/prompts/README.md` -- record the closed-book prompt and its sources.
- `api/db/migrations/0005_corpus_schema.sql:16,55` -- tables for the hydrate join; `HydratedChunk` carries all of these columns:
  - `chunks`: chunk_id, doc_id, text, article_ids, article_title, start_page, end_page
  - `documents`: doc_id, law_id, title_vi, source_file, effective_date
- `api/rag/index_sync.py` -- psycopg read idiom for `PostgresChunkStore`.
- `api/rag/messages_vi.py:12` -- `MESSAGES_VI` is keyed by `ApiErrorCode`; pipeline copy goes in a separate mapping.
- `api/adapters/llm/fake.py:16,43` -- counting `FakeGenerator`/`FakeChecker`.
- `api/adapters/search_index/fake.py:18` -- in-memory Qdrant.
- `api/pyproject.toml` + root `uv.lock` (exact `==` pins, CI `--locked`) -- add `tokenizers`.
- Pins to update:
  - `api/tests/test_rung_config.py:302-304` -- B0 prompt set `["claims"]`
  - `api/tests/test_prompts.py:49-53` -- every prompt is version 1
  - `test_config_hash.py` is unaffected (synthetic golden).

## Tasks & Acceptance

**Execution:**
- [x] `api/rag/structured.py` -- shared retry loop + `generate_structured(...)`.
- [x] `api/rag/pipeline_schemas.py` -- pydantic models (`extra="forbid"`, NFC strings) for the LLM outputs: `SplitOutput{parts: 1..5 × {part_id, text}}` (split.md), `ClaimsOutput{claims: [{part_id, kind, text, cited_chunk_ids}]}` (claims.md, exceptions.md, claims_closed_book.md).
- [x] `api/rag/contracts.py` + contract regen -- `AskEventParts.split_fallback`.
- [x] `api/rag/messages_vi.py` -- add a separate `PIPELINE_VI` mapping with:
  - `non_vietnamese` (the exact text in the matrix)
  - `refusal` = "Không tìm thấy quy định trong các văn bản đã tra cứu"
  - the `generation_failed` message
  - trust summaries ✅ "Đủ căn cứ", ⚠️ "Một phần", ❌ "Không đủ căn cứ"; B0 (closed book, no documents) finals use a separate summary that does not claim document grounding (provisional wording; 3.11 owns final copy)
  - one neutral summary for null-status finals (provisional; 3.11 owns the wording)
- [x] `api/rag/lang.py`, `scripts/build_vi_syllables.py`, `api/rag/data/vi_syllables_ascii.txt` -- `is_vietnamese(text)` plus the committed list builder.
- [x] `api/pyproject.toml`, `uv.lock`, `api/rag/tokens.py`, `api/rag/data/deepseek_tokenizer.json` -- `tokenizers` pin; `TokenCounter` protocol plus a DeepSeek counter. Record the tokenizer's source repo, revision and SHA-256 in the module docstring.
- [x] `api/rag/chunks.py` -- `ChunkStore` protocol, `HydratedChunk`, `PostgresChunkStore`, `InMemoryChunkStore`.
- [x] `api/rag/citations.py` -- minimal `format_citation()` → `"Điều {article_id}, {title_vi} ({law_id})"` (3.8 refines it).
- [x] `api/rag/prompts.py`, `api/prompts/claims_closed_book.md`, `api/prompts/{claims,exceptions}.md` (v2), `api/prompts/README.md`, `api/config/rungs.yaml` (B0 description only), `api/rag/config.py:274` -- `PROMPT_ORDER` becomes `("claims", "claims_closed_book", "split", …)` (other rungs' hashes unchanged); `rung_prompt_names` gains a keyword `layout` (callers `config.py:274`, `test_prompts.py:179`); README prompt-set prose (:22-23) updated; registry tuples and delimiters, the `layout=none` prompt-set rule, `<part>` blocks, the B0 prompt.
- [x] `api/rag/pipeline.py` -- `PipelineEnv`, `PipelinePorts`, `run_pipeline(ask, ports, env, *, clock) -> Iterator[event]` plus a final `PipelineResult` with these fields:
  - parts, split_fallback
  - hits, sync_faults
  - context chunk ids, context_overflow
  - timings, tokens, parse_failures
  - error code and failed stage (set when the run ends on an error)
- [x] `api/tests/test_pipeline.py`, `test_lang.py`, `test_tokens.py`, `test_chunks.py`, plus the updated `test_rung_config.py`/`test_prompts.py` -- the matrix and the ACs, including a parametrized outage test where Embedder, SearchIndex and ChunkStore each raise mid-retrieve.

**Acceptance Criteria:**
- Given V0 with fakes, when run, then the recorded stage order is `lang_check, split_parts, retrieve, hydrate, context, generate, compose, emit` and the only searched collection is `<version>__fixed__word`.
- Given B0, when run, then the stage order lacks retrieve/hydrate/context and the generator prompt contains no `<document>` block.
- Given word vs syllable fixture counters on the same chunks, when the context is built, then the chunk sets differ and neither exceeds the budget.
- Given any run (including non-Vietnamese and `stop_after`), then all 16 timing fields are non-null ints, skipped stages are 0, `time_to_first_status_ms` is 0 when no `status` was emitted, and `generate_ttft` equals the fake stream's ttft.
- Given `context_token_budget=0`, when V0 runs, then the generator records 0 generate-stage calls (split still runs) and the stream ends `refused` with one `part_not_found` gap per Part.
- Given 3.3c's needs, when V0 runs with `stop_after=retrieve, debug=true`, then each `DebugChunk` has `file=source_file`, `law_id`, `article_ids`, pages, 1-based `rank`, `score`, `stage="retrieve"`.
- Given the 527 Dev questions, then `is_vietnamese` accepts at least 99% (failures listed in the test output) and a fixture of 10 English sentences is fully rejected.
- Given `PipelineResult`, then `split_fallback`, the split Parts, `sync_faults` and `context_overflow` are present for 3.9.
- Given the root and api suites, then they pass and the contract regen shows no diff.

## Design Notes

Skills to load first (AGENTS.md): `python-testing-patterns`, and `qdrant-search-quality` for the retrieve stage.

**Env and meta.** 3.3b builds `PipelineEnv`; tests pass plain values. It holds `config_hash`, `git_commit`, `today` (Asia/Ho_Chi_Minh), `corpus_as_of` (aware datetime) and `index_version` (`live|dev|test`).
- `meta.question_date` = `ask.question_date or env.today`
- `meta.corpus_version` = `ask.corpus_version or "live"`
- `observe_only=false`; `final.degraded=false`

**Events.** Order: `meta`, `status{split}`, `parts`, `status{retrieve}`, `retrieved`, `status{generate}`, `claim…`/`gap…`, `[debug]`, terminal.
- `status{split}` is emitted only when `split_parts` is on.
- `time_to_first_status_ms` = start → the first `status` yield.
- Under `stop_after=retrieve`, hydrate still runs (`debug`/`retrieved` need its fields); context and generate are skipped.
- Claims are yielded only after every generator call has succeeded.
- A citation's `article_id` is the chunk's first `article_id`.

**Per-path streams.**
- B0 emits no `status{retrieve}` and no `retrieved`.
- Empty context (zero hits or budget 0): `retrieved{articles:[]}`, then no `status{generate}`, then the gaps, then `final{refused}`.
- Non-Vietnamese: `meta`, then `final` only.
- `debug=true`: exactly one `debug` immediately before every terminal (including `error` and the non-Vietnamese final). Its chunks are the hydrated retrieve hits, or `[]` when retrieve did not run.
- `stop_after`:
  - `retrieve` and `rerank` end after hydrate. V0/B0 have no rerank, so `rerank` behaves like `retrieve`.
  - `context` ends after context is built.
  - On B0, any `stop_after` ends right after split.
  - In every case `final.stopped_after` echoes the requested value and the generator records 0 generate-stage calls.
- `error{generation_failed}` has `retryable=true` and `message_vi` = `PIPELINE_VI["generation_failed"]`.

**Claims validation.** A claim whose `part_id` is not one of the split Parts is dropped and counted in `PipelineResult.dropped_claims`; this is not a parse failure. The `claims` call keeps the `kind` the model returns.

**Corpus and retrieve.**
- Only `env.index_version` picks the collection.
- 3.3a serves `corpus_version="live"` only. Any other value ends the run before split with `error{corpus_mismatch, retryable=false}`; serving frozen versions belongs to 3.9.
- Embed all Part texts in one `Embedder.embed` call (`embed` timing).
- Then one `SearchQuery` per Part (`dense_vec`, `sparse_vec=None`, `fusion="none"`, `limit=limit_per_leg=retrieve_top_k`, default filter), summed into the `qdrant` timing. `tokenize` = 0 for V0.
- Pages and `file` come from hydrate, never from the payload.

**Outages.** Port call sites catch `Exception` only (never `BaseException`). An Embedder/SearchIndex/ChunkStore exception ends the run with `error{internal, retryable=true}`; `message_vi` is the fixed catalog text `MESSAGES_VI[ApiErrorCode.internal]` ("Hệ thống đang gặp sự cố. Thử lại sau.") — the exception text never reaches an event. A Generator exception ends with `error{generation_failed}`. `PipelineResult.error_code`/`failed_stage` record the terminal. No retry inside the pipeline.

**Clock and usage.**
- The clock is `Callable[[], float]` in seconds (default `time.perf_counter`); ms = `int(round(...))`, and the same rounding applies to `ttft_ms`.
- `usage.tokens` keys are `{split,generate}_{prompt,completion}`.
- `usage.parse_failures[stage]` counts terminal `ParseFailure`s only.

**Test data.**
- The 527-Dev `lang_check` test reads the git-tracked `work/questions/eval_v2/dev.json`, resolved from `__file__`.
- `vi_syllables_ascii.txt` is the committed artifact (sorted, unique, asserted). Its builder needs the gitignored fulltext cache and is not run in CI.
- `PostgresChunkStore`: a real-DB test seeds `documents` and `chunks` inside a rolled-back transaction and is skipped without `DATABASE_URL` (the `api/tests` CI job provides it).
- Contract regen writes `api/openapi.json` and `web/lib/api-types.ts`.

**lang_check** (no LLM). A question is Vietnamese if either rule holds:
- it contains any Vietnamese-only letter or tone mark, or
- at least 60% of its alphabetic tokens (and at least 2 of them) are in `api/rag/data/vi_syllables_ascii.txt`.

The syllable list is built once by a committed script from the diacritic-stripped fulltext-cache vocabulary. "What is the inheritance law" matches 1 of 5 tokens and is rejected.

**Generation.** When `exceptions_prompt` is on (V0), make two sequential generator calls: `claims` then `exceptions`.
- Force `kind=exception` on every claim from the second call.
- Drop exact duplicates on (part_id, NFC text).
- Either call failing twice → `generation_failed`.
- `generate_ttft` = the first call's ttft; `generate` = the total of both calls.

**Claims and status.** Claim ids are server-assigned `c1…` (prompts README). Interim answer status:
- every Part has at least one `kind=answer` claim → `fully`; on retrieved rungs (`layout != none`) the claim must also carry at least one context citation (B0's closed-book claims carry `citations=[]` by design and still cover a Part)
- some Parts → `partial`, with a `part_not_found` gap for each uncovered Part
- none → `refused`
A Part covered only by `kind=exception` claims counts as uncovered on every rung (AD-4: `kind=exception` never answers a Part). On retrieved rungs, a citation-less claim also counts as uncovered (V0 claims need document support).

3.6 replaces this with `status.compute`.

**Token counting.** `TokenCounter` counts over the rendered document block. The production counter is the public DeepSeek-V3 `tokenizer.json`, loaded through `tokenizers`, vendored and pinned by SHA-256. It only approximates `deepseek-flash`, which has no public tokenizer under that name. The budget only needs consistent counting across V0 and V3, not provider-exact counts.

**Ranking.** Union rank is max score descending, ties by `chunk_id`. A `retrieved` entry = one per context chunk, using the first `article_id` and `article_title or title_vi`.


## Verification

**Commands:**
- `uv run --locked --project api pytest -q api/tests` -- all pass
- `uv run --locked --project api pytest -q eval/tests` -- all pass
- `uv run --locked --with pytest==9.1.1 --with fonttools==4.63.0 python -m pytest -q tests` -- all pass
- contract regen -- no diff

## Review Triage Log

- blind-hunter: medium — `emit_claims` marks a Part covered for any resolved claim regardless of `kind`, so a Part whose only claim is `kind=exception` ends `fully`; verified in code (`pipeline.py` covered-set) and by the reviewer's probe; AD-4/prompts README require `kind=exception` never to answer a Part.
- blind-hunter: medium — the same coverage logic counts a claim with zero citations as answered, so an uncited V0 claim yields `fully` with "Mọi phần của câu hỏi đều có căn cứ trong văn bản đã tra cứu".
- blind-hunter: medium — `trust_summary` is status-only; B0 (closed book, no documents) finals get the document-grounding summary text, which is false for parametric answers.
- blind-hunter: low — `is_vietnamese` accepts accented Latin-script input (mark rule) and short collisions ("o u", "la the"); this follows the frozen two-rule heuristic as written. Rejected: unlikely in everyday use; a fix would change the frozen-approved heuristic (owner decision).
- blind-hunter: low — `claims.md`/`exceptions.md` untrusted-data rules do not name part blocks (closed-book does); structural escaping still applies.
- blind-hunter: low — prompts README claims the `build()` test covers part-block injection; the test injects only documents and the question.
- blind-hunter: low — the budget-0 matrix case is unreachable via a valid config (`context_token_budget` is `PositiveInt`); tests bypass validation; pipeline behavior for 0 is correct. Rejected: the fix is an AC reword (spec edit, barred) and the code is correct.
- blind-hunter: medium — embedder/search-index/chunk-store outages propagate after `meta`/`status` have been yielded, leaving no terminal event and violating the frozen "Every event sequence passes `contracts.validate_stream`" rule; the frozen block specifies no outage terminals.
- blind-hunter: low — `generate_structured`'s valid-on-second-attempt path and the pipeline's `GeneratorUnavailable` branches are untested.
- blind-hunter: medium — the new byte-sensitive data files (`vi_syllables_ascii.txt`, `deepseek_tokenizer.json`) have no `.gitattributes` `eol=lf` pin; with `core.autocrlf=true` a fresh Windows checkout breaks the lang test and the tokenizer SHA-256 pin.
- blind-hunter: low — spec Pins prose drift (closed-book "bump to v2" wording; `test_config_hash.py` "unaffected"). Rejected: fix is a spec edit (barred).
- blind-hunter: low — `test_lang` enforces 100% Dev acceptance (dead `>= 0.99` assert) while the AC allows 99% with failures listed.
- blind-hunter: low — the syllable list has no SHA-256/count pin; the builder docstring's "the"-example contradicts the committed list.
- blind-hunter: low — `zip(parts, vectors)` without `strict=True` silently searches a subset; `_retrieved_articles` indexes `article_ids[0]` unguarded.
- blind-hunter: low — unsupported rungs (V3+) run silently as dense-only while `meta.rung` labels them; no caller exists today. Rejected: unlikely until a later story makes other rungs reachable; a guard needs an owner decision on code/route (that story owns rung availability).
- blind-hunter: low — `PipelineEnv` accepts a naive `corpus_as_of`; final-event construction then fails after generation.
- blind-hunter: low — `SplitOutput` permits duplicate `part_id` values, making the `parts` event ambiguous.
- edge-case-hunter: medium — same defect as the blind-hunter outage row: Embedder/SearchIndex/ChunkStore unavailability mid-retrieve ends the stream without a terminal.
- edge-case-hunter: low — same defect as the empty-`article_ids` row (`article_ids[0]` IndexError).
- edge-case-hunter: low — same defect as the short-vectors row (missing `strict=True`).
- edge-case-hunter: low — same defect as the duplicate-`part_id` row.
- edge-case-hunter: low — same defect as the naive-`corpus_as_of` row.
- edge-case-hunter: false — "V3–V5 hashes change despite the spec": the parenthetical "(other rungs' hashes unchanged)" refers to the `PROMPT_ORDER` insertion; the claims/exceptions v2 bump is mandated by the same task line and its hash consequence is documented in the prompts README.
- verification-gap: low (patch) — no test asserts the `final.trust_summary` mapping; pre-verified gap (changing the mapping leaves the suite green).
- verification-gap: low (patch) — no test observes which prompt file the pipeline loads for V0/B0; pre-verified gap.
- verification-gap: low (patch) — the pipeline's `GeneratorUnavailable` catch branches are unreachable in tests; pre-verified gap.
- verification-gap: low (patch) — the zero-covered-parts `refused` branch is untested; pre-verified gap.
- verification-gap: low (patch) — `env.index_version` never selects `dev`/`test` collections in any test; pre-verified gap.
- verification-gap: low (patch) — part-block escaping is claimed by the README but never exercised; pre-verified gap.
- verification-gap: low (patch) — citations to budget-dropped (non-context) chunks are untested; pre-verified gap.

### Review loop 2 (2026-11-02, review_loop_iteration 1)

- blind-hunter: false — V0 `stop_after` still makes the split generator call; the owner-blessed reading says split runs ("0 generate-stage calls"), and AD-16's stage cache (3.3c) is what makes retrieval-only runs make 0 LLM calls.
- blind-hunter: false — `stage_cache` is ignored by the pipeline; it is 3.3c scope (spec Never + AD-16), so ignoring it now is the spec'd handoff.
- blind-hunter: false — `load_prompt`/`build`/`is_vietnamese` raise with no terminal; the frozen outage bullet scopes catches to port call sites and names Embedder/SearchIndex/ChunkStore (+Generator); prompt/syllable-file failures are packaging errors the SHA pins and tests catch loudly.
- blind-hunter: carried — claims/exceptions untrusted-data rules do not name part blocks (loop-1 row 5); code unchanged.
- blind-hunter: carried — `is_vietnamese` accepts homograph-dense English sentences ("The cat sat on the mat."); same frozen heuristic as loop-1 row 4 (low, rejected). Stronger examples noted for the owner: the design-note heuristic may deserve an owner pass.
- blind-hunter: carried — the English fixture avoids the homograph sentences; same claim family as loop-1 row 4.
- blind-hunter: low — `scripts/build_vi_syllables.py` copies the Vietnamese-marks constant from `api/rag/text.py`; a change to the runtime marks silently desynchronizes the generator.
- blind-hunter: low — the builder prints the digest but not the follow-up pin edits (`SYLLABLE_SHA256` + count in `test_lang.py`), so a regen leaves the suite red without guidance.
- blind-hunter: low — the closed-book `fully` label "Đủ căn cứ" contradicts its own "chưa được đối chiếu" text; the refused closed-book copy claims a model answer exists when none was produced.
- blind-hunter: low — a V0 claim whose citations were all dropped by the budget is still emitted with `citations=[]`; the frozen rule drops citations, not claims, and the amended coverage rule + ❌ refused final convey the ungroundedness; dropping such claims is a frozen-block decision.
- blind-hunter: low — "split" (AD-17 timing key) vs "split_parts" (stage name) are two spec-mandated namespaces; rejected as cosmetic, both names are spec'd.
- blind-hunter: false — `domains.corpus_as_of` returns `date | None`; the spec Code Map already hands 3.3b the ICT-aware conversion; the pre-seed `None` policy is 3.3b's detail.
- blind-hunter: carried — Code Map/Pins prose drift (closed-book v2 wording, `test_config_hash.py` "unaffected"); same as loop-1 row 11 (low, rejected as spec edit).
- blind-hunter: false — the triage log reads as "stale" because loop-2 fixed items are still logged; it is the loop-1 historical record, and loop-2 rows update the live state.
- blind-hunter: low — the task list omits `dropped_claims`/`stages` from the `PipelineResult` fields; both are already named in Design Notes; rejected (fix is a spec edit).
- blind-hunter: low — "Non-Vietnamese: meta, then final only" prose omits the debug variant; the following debug bullet already covers it; rejected (fix is a spec edit).
- blind-hunter: low — the deferred-work 3.3b entry says "add api/tests/test_stream_contract.py" but the file exists; owner's own deferred entry, not modified without the owner.
- edge-case-hunter: low — `TokenCounter.count` is unguarded; the frozen outage bullet enumerates Embedder/SearchIndex/ChunkStore (+Generator); the counter is SHA-pinned deterministic local code, a failure is a packaging error caught by tests; rejected.
- edge-case-hunter: false — `load_prompt`/`build` before the generator try; same frozen catch-scope as the blind-hunter row above.
- edge-case-hunter: false — the syllable-file read in `is_vietnamese` is unguarded; same frozen catch-scope.
- verification-gap: low (patch) — the B0 test cannot distinguish which prompt file was loaded; pre-verified gap (assert a `claims_closed_book`-unique phrase).
- verification-gap: low (patch) — the pinned trust-summary test has no V0 partial case; pre-verified gap (the partial label can regress to "Đủ căn cứ" while green).
- verification-gap: low (patch) — `stop_after=rerank` (V0/B0) and `stop_after=context` (B0) are spec-mandated but untested; pre-verified gap.
- verification-gap: low (patch) — the context budget tests' fake counters ignore their input, so counting the rendered `document_block` is unasserted; pre-verified gap.
- verification-gap: low (patch) — the frozen 60% syllable-ratio boundary has no test on either side; pre-verified gap.

## Spec Change Log

- 2026-11-02 — Review loop 1 (status: in-review):
  - Triggering findings: interim coverage counts exception-only and citation-less claims as answered (blind-hunter rows 1-2); B0 trust summary claims document grounding (blind-hunter row 3).
  - Amended: Design Notes "Claims and status" interim rule (coverage requires a `kind=answer` claim with at least one context citation); Tasks & Acceptance `messages_vi` bullet (B0 closed-book finals get a separate non-document-grounding summary).
  - Known-bad state avoided: a Part answered only by an exception or an uncited claim showing ✅ "Đủ căn cứ"; B0 parametric answers labelled as grounded in "văn bản đã tra cứu".
  - KEEP: stage-order machinery and AD-17 timings; split-fallback flow; union/sync-fault/budget context building; escaped `<part>`/`<document>` block rendering; validate-and-retry-once structured generation with ttft/usage accounting; the fake-port test harness and its matrix coverage; the additive `AskEventParts.split_fallback` (SCHEMA_VERSION 2).
