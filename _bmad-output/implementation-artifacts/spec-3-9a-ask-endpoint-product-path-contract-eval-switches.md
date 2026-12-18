---
title: 'Story 3.9a — Ask Endpoint: Product Path, Contract, Eval Switches & Question Date'
type: 'feature'
created: '2026-11-09'
status: 'done'
baseline_commit: '1efc70d715bd5ee2710db312fd7e905d1fdd009f'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-3-context.md'
  - '{project-root}/_bmad-output/planning-artifacts/architecture/architecture-RAG-2026-10-16/ARCHITECTURE-SPINE.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `POST /v1/ask` serves only eval rungs (409 for `prod`). History never reaches retrieval. `stopped_after` echoes the request instead of the last stage run. `final` lacks `status_counts`, `interpretation` and `documents_searched`, and `meta` lacks `corpus_as_of`. Named corpus versions always fail. The request shape differs from the epic. So the UI cannot call the endpoint.

**Approach:** Serve the product path on the existing route with the full privilege matrix, align the request contract with Story 3.9's ACs, and finish the eval switches: `stop_after`, `debug`, `stage_cache` pass-through, named `corpus_version`, and `eval_mode` refusal. `pipeline_log`, the `conversation_busy` lock and the disconnect/log-failure paths are Story 3.9b (split 2026-11-09).

## Boundaries & Constraints

**Always:**
- Story 3.9 epic ACs (epics.md:2769-2961), minus the 3.9b items, are the acceptance source. Where they are silent, the spine governs (AD-1/3/12/17/18/19).
- Privilege comes only from `resolve_ask`:
  - Unprivileged requests run `prod`, `live` and today's ICT date (`resolve_question_date`). Debug, eval, stop and cache fields are dropped, never with a 4xx.
  - `B_thr`, `B_prompt` or `B0` without `X-Eval-Key` → 409 `rung_not_available`.
  - Any privileged caller (eval key or admin JWT) sending `eval_mode` → 400 `eval_mode_unavailable`.
  - Unknown rung → 422 `unknown_rung`, checked before any privilege logic.
- `AskRequest`:
  - `question` is NFC-normalized and trimmed. Blank or longer than 4000 chars → 422 `{code: invalid_question}`.
  - `history` holds at most 3 items, each exactly `{role: user|assistant, content}`. Extra fields → 422. `domain=null` means all domains.
  - The history shape change is breaking, so `SCHEMA_VERSION` goes 2 → 3. Regenerate `api/openapi.json`, `web/lib/api-types.ts` and the eval SSE fixtures in the same change.
- Retrieval query per Part = the previous `role=user` contents (oldest first, at most 3) + the Part text. Assistant content is never read by any stage or port. This applies to citizen and eval requests alike (FR-19).
- `meta` gains `corpus_as_of` (additive). Its value is `corpus_versions.built_at` of the version in use.
- `corpus_version != live` is honored for privileged callers only:
  - An unknown name, or a `corpus_versions.fingerprint` that differs from the `fingerprint` metadata of any required collection → HTTP 409 `corpus_mismatch`, before streaming starts.
  - A missing layout collection → terminal `error{layout_unavailable}` (the existing path).
  - A request never restores a version; `scripts/restore_corpus.py` stays the operator path.
- `stopped_after` = the last of `retrieve`, `rerank` or `context` that actually ran. With `debug`, exactly one `debug` event precedes the terminal event, including on stopped runs.
- `stage_cache=true`: every stage goes through one pass-through helper and sets `usage.cache_hits[stage]=0` for each stage run. Output is identical to `stage_cache=false`.
- `git_commit` = env `GIT_COMMIT`. Fallback: `"nogit:"` + SHA-256 over the sorted (relative path, bytes) of the source files under `api/`, excluding `__pycache__`, computed once per process.
- `final` with a non-null `answer_status` carries `status_counts` and `documents_searched`, plus `interpretation` per the Owner Decisions.
- `grounding_unavailable` and `generation_failed` emit no claim. Error events use `{code, message_vi, retryable}` with registry strings.
- `test_stream_contract.py` is the only grammar suite: extend it, never duplicate it. Tests use fakes. CI makes no network or paid calls.

**Never:**
- No `pipeline_log` table or writer, no `conversation_id`, no `conversation_busy`, no disconnect or log-failure handling (all Story 3.9b).
- No `clarify` producer and no Version Note (pre-cut #3).
- No real stage cache, no real `eval_mode`, no per-arm percentiles (Epic 4).
- No web SSE parser: Story 3.10 owns the client-side skew AC.
- No change to `rungs.yaml` or `models.yaml` values, `status.compute` or compose semantics.
- No change to frozen eval artifacts, planning docs or the manifest. No Test-split use.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected | Error handling |
|---|---|---|---|
| Citizen happy path | user JWT, no key | meta (`rung=prod` → V5b enforce, today, source `today`, `corpus_as_of`) → claims/gaps → final with counts | — |
| Citizen eval fields | user JWT + `rung=V0`, `question_date`, `debug`, `stop_after`, `corpus_version=v1` | runs `prod`, `live` and today; no debug event; full answer | — |
| Anonymous | no JWT | 401 `unauthorized` "Chưa đăng nhập. Đăng nhập để tiếp tục." | — |
| B_thr without key | admin JWT, `rung=B_thr` | 409 `rung_not_available` | — |
| Privileged eval_mode | key + `eval_mode` | 400 `eval_mode_unavailable` | — |
| Question too long | 4001 chars | 422 `invalid_question` | — |
| Bad history | 4 items, or an item `{question, answer}` | 422 | — |
| History follow-up | history [user "A", assistant "B"] | retrieval text "A\n<part>"; "B" absent from every port call | — |
| Stop on V0 | key, `V0`, `stop_after=rerank`, `debug` | one debug event, then `final{answer_status:null, stopped_after:"retrieve"}` | — |
| Named version mismatch | key, `corpus_version=v1`, fingerprint differs or name unknown | 409 `corpus_mismatch` | — |
| Named version, no layout | fingerprint matches, layout collection absent | terminal `error{layout_unavailable}` | — |
| Non-Vietnamese | "What is divorce?" | meta + `final{answer_status:null, message_vi}` | — |
| Multi-part | split yields p1, p2 | `interpretation{intro:"Hiểu câu hỏi là:", items:[p1 text, p2 text]}` | — |
| ICT midnight | injected clock 16:59:59Z / 17:00:00Z | question_date D / D+1 | — |
| Stage cache on | key + `stage_cache=true` | same events as without it; `cache_hits` all 0 | — |

## Owner Decisions (2026-11-09)

- OQ1: New registry strings approved as drafted: `invalid_question` "Câu hỏi cần có từ 1 đến 4.000 ký tự."; `eval_mode_unavailable` "Chế độ đánh giá chưa khả dụng.".
- OQ2 A: `final.interpretation` is sent only when the question has ≥2 Parts: `intro` = "Hiểu câu hỏi là:" (UX-DR14 registry string), `items` = the Part texts in order. Otherwise it is null.
- OQ3 A: `final.documents_searched` lists the distinct Documents of the retrieved pool, in rank order, using the `citations.py` short name (e.g. "Luật HNGĐ 2014"). (Amended 2026-12-12, owner-approved after manual QA: the refused status line counts the pool — `segments_retrieved`/`docs_retrieved` — so the corpus disclosure must list the same documents instead of only the final context; regression test in `api/tests/test_pipeline.py::test_documents_searched_covers_the_whole_retrieved_pool`.)
- Split: the story is split into 3.9a (this spec) and 3.9b (`pipeline_log`, `conversation_id` + `conversation_busy` lock, disconnect and log-failure terminals).

</frozen-after-approval>

## Code Map

- `api/app/routes/ask.py`: route at `:81`. Remove the `prod` 409 at `:103`. `sse_frames` at `:67-78` stays (3.9b reworks it).
- `api/app/ask_gate.py`: privilege matrix at `:134-203`.
  - Admin `eval_mode` (`:181`) → raise 400 `eval_mode_unavailable` for every privileged caller.
  - Map `question` blank/length errors to 422 `invalid_question` (`app/errors.py` shape).
  - Keep the unknown-rung-first order and the raw-body mount.
- `api/rag/contracts.py`:
  - `SCHEMA_VERSION` (`:58`) → 3; `MAX_QUESTION_CHARS` (`:61`) → 4000.
  - `Turn` (`:345`) → `{role: Literal["user","assistant"], content}`, with the content cap from the existing answer/question max.
  - `AskEventMeta` (`:482`): add `corpus_as_of: AwareDatetime`.
  - `ApiErrorCode` (`:158`): add `invalid_question` and `eval_mode_unavailable`.
  - `final` field types already exist (`:417-426`, `:533`).
- `api/rag/messages_vi.py`: add the two codes to `MESSAGES_VI` (OQ1) and `interpretation_intro` to `PIPELINE_VI`. Pin all three in `test_messages.py`.
- `api/app/deps/ask.py`: `build_env` at `:120-150`.
  - `git_commit` fallback lives in a new `api/app/provenance.py`.
  - Named version: look up the `corpus_versions` row and compare its fingerprint with `SearchIndex.collection_metadata(c)["fingerprint"]` (`rag/ports.py:287`, written by `freeze.write_metadata` at `freeze.py:621`) for each collection the rung needs. Set `index_version` to the version name and `corpus_as_of` to that row's `built_at`.
  - `live` keeps `rag/domains.py:40`. `PipelineEnv.index_version` is currently `Literal["live","dev","test"]`: widen it.
- `api/rag/pipeline.py`:
  - Delete the "only live" block (`:500-513`); the route decides now.
  - `stopped_after` (`:464`) comes from the actual `stages` list.
  - The per-Part retrieval text (`:713`, `:731`) gets the history prefix from `ResolvedAsk.history`.
  - `final_event` (`:440-465`) fills the new fields:
    - `articles_checked` = distinct `(law_id, article_id)` in the context.
    - `claims_checked` = drafts sent to the checker (0 when grounding is off).
    - `segments_retrieved` = distinct hydrated chunk ids.
    - `docs_retrieved` = distinct doc ids.
  - Wrap stage calls in the helper from a new `api/rag/stage_cache.py`.
- `api/rag/question_date.py:15`: reuse as is.
- Tests:
  - Extend `api/tests/test_stream_contract.py` (fake connection at `:432-503`, overrides at `:520`), `test_ask_gate.py`, `test_question_date.py`, `test_pipeline.py` and `test_messages.py`.
  - New `test_provenance.py`.
  - Eval: `eval/tests/fixtures/*.sse`, `eval/tests/test_contract.py`, and `eval/tools/ask_client.py` if it builds history.

## Tasks & Acceptance

**Execution:**
- [x] `api/rag/contracts.py`, `api/rag/messages_vi.py`, `api/openapi.json`, `web/lib/api-types.ts`, eval SSE fixtures, `api/tests/test_messages.py` -- schema v3, history shape, 4000 cap, `meta.corpus_as_of`, new codes and strings -- one regenerated contract.
- [x] `api/app/ask_gate.py`, `api/tests/test_ask_gate.py` -- `invalid_question`, `eval_mode_unavailable` -- privilege matrix rows.
- [x] `api/app/provenance.py`, `api/tests/test_provenance.py` -- `git_commit` fallback.
- [x] `api/rag/stage_cache.py`, `api/rag/pipeline.py`, `api/tests/test_pipeline.py` -- history query, actual `stopped_after`, final fields, cache pass-through.
- [x] `api/app/deps/ask.py`, `api/app/routes/ask.py` -- product path, named-version check, `corpus_as_of` per version.
- [x] `api/tests/test_stream_contract.py` -- every matrix row at stream level via `validate_stream`.

**Acceptance Criteria:**
- Given a citizen `prod` ask, when the stream is validated, then meta shows V5b with `grounding=enforce`, `git_commit` and `corpus_as_of`, and the 3.8 invariants still hold (grounded-only claims, ≥1 checker citation each).
- Given `grounding_unavailable` or `generation_failed`, when streamed, then no claim precedes the terminal error.
- Given the api, eval and root suites, when run, then they pass, and the contract diff covers only this spec's fields.

## Spec Change Log

## Review Triage Log

- provenance digest hashes non-source files (e.g. `.pytest_cache`) — `medium`, patch. Verified: `.pytest_cache` exists under `api/` and `source_digest` excludes only `__pycache__`; with no `GIT_COMMIT` the fallback changes after every test run, destabilizing the `git_commit` values recorded in eval reports.
- live `corpus_as_of` is a midnight-ICT date while the named path carries the exact `built_at` — `low`, defer. Verified: `rag/domains.py:40` returns a date by design and the spec's Code Map keeps it for live; aligning precision would change pre-existing 3.3b behavior.
- spec labels `corpus_as_of` "(additive)" though a required field is structurally breaking — `low`, rejected. `scripts/check_contract.py:131-136` does flag added-required fields; the 2→3 bump covers it and the fix would edit this spec.
- the stream `corpus_mismatch` producer was deleted, leaving the `meta_error` fixture modeling a state the server no longer emits — `low`, patch. The fixture is kept deliberately (client-side robustness) and gets the registry string via the same fix.
- `make_fixture.py` `meta_error` message `"Phiên bản dữ liệu không khớp."` differs from the registry string — `low`, patch. Same root cause as the orphaned-producer finding.
- the `full_answer` fixture has `answer_status: fully` with null `status_counts`/`documents_searched`, contradicting the new server invariant — `low`, patch. Verified: `make_fixture.py:120-128` omits both; the server always fills them when `answer_status` is non-null, and no eval test pins the pairing.
- named-version coverage gaps (layout-`none` branch, `CollectionNotFound` path, admin+named stream, `StageCache` raise recording) — `low`, patch. Folded into the verification-gap patch groups with the same root causes.
- pre-stream 500 `internal` (retryable false) vs mid-stream SSE `internal` (retryable true) inconsistency — `low`, rejected. Verified: `ApiErrorResponse` defaults `retryable=False`; the `misconfigured` envelope predates this story and changing it touches shared semantics for a rare infra edge.
- 3-item history cap vs "last 3 user turns" and the defensive re-slice — `false`. The frozen spec sets 3 items total; `retrieval_texts` correctly selects user turns among them and the slice expresses the documented `MAX_HISTORY_TURNS` rule; no caller is harmed.
- `Turn.content` capped at 8000 for both roles lets a client prepend 24k chars of history — `low`, rejected. 8000 is max(question, answer) per the spec's "answer/question max"; worst-case embedding cost is bounded and a per-role cap is a design change the spec did not ask for.
- history prefix is duplicated across Parts' retrieval queries — `false`. The frozen spec mandates "Retrieval query per Part = previous user contents + the Part text"; duplication is by design.
- `_invalid_question` masks sibling errors and baseline 409 precedes `eval_mode` 400 — `low`, rejected. Single-actionable-error 422 is standard practice and gate-close-first ordering is defensible; the spec pins only unknown-rung-first.
- the Code Map asked to extend `test_question_date.py` but the diff does not touch it — `low`, rejected. No question-date code changed; the ICT-midnight row is covered at stream level (`test_eval_key_v0_streams_a_valid_grammar` parametrized), so adding tests to an untouched module is churn.
- `"v1" not in raw` / `"V0" not in raw` substring assertions are fragile and redundant — `low`, patch. The parsed `meta`/`final` assertions already pin the behavior; drop the raw checks.
- frozen eval history stays `{question, answer}` while the API contract is now `{role, content}` — `medium`, defer. Verified in `work/tools/schema.py`; the Epic 4 harness needs a documented conversion when replaying frozen questions.
- privileged caller sending `eval_mode: null` bypasses the 400 — `low`, patch. Verified: `ask_gate.py:183` checks only `is not None`; the frozen spec says any privileged caller *sending* `eval_mode` gets 400, so presence must count.
- the Multi-part matrix row is covered only in `test_pipeline.py`, not at stream level via `validate_stream` — `low`, patch. Task 6 says every matrix row at stream level.
- `stopped_after="rerank"` is never asserted on a run where rerank actually ran — `low`, patch. Pre-verified: the reviewer mutated the mapping and the suite stayed green; only V0 (rerank-free) stop cases assert the value.
- the layout-`none` named-version branch (`_VERSION_LATEST_SQL`) has no test — `low`, patch. Pre-verified: swapping to `_VERSION_SQL` or dropping the early return breaks B0+named silently.
- `documents_searched` deduplication is never exercised (every test chunk has its own `doc_id`) — `low`, patch. Pre-verified: removing the `seen` guard leaves the suite green.
- `status_counts` retrieved-vs-context distinction is not pinned — `low`, patch. Pre-verified: reading `context_chunks` instead of `retrieved_chunks` under-reports with the suite green.
- `cache_hits` for the rerank/gate/ground stages is never observed (both tests run V0) — `low`, patch. Pre-verified: unwrapping any of those stages leaves the suite green.
- named-version failure branches (lookup raise, `collection_exists` raise, metadata `CollectionNotFound`, other metadata raise, invalid collection name) have no test — `low`, patch. Pre-verified: removing any `except` conversion leaves the suite green.
- `B_thr` + `stop_after=context` + gate refusal emits `final{refused, stopped_after}` which `validate_stream` rejects — `medium`, defer. Verified at `pipeline.py:946-950` plus the rule at `contracts.py:670-674`; the invalid pairing pre-existed (the echo produced it too) and B_thr gate tuning is Epic 4; suggested fix: emit `stopped_after` only on stop-path finishes.

## Design Notes

Load `python-testing-patterns` first (AGENTS.md). `claude-api` and `supabase-postgres-best-practices` do not apply: there is no migration in 3.9a.

**Why `SCHEMA_VERSION` 3:** the version started at 1 and became 2 in Story 3.2a, when rung enum values were removed (a breaking change). Moving history items from `{question, answer}` to `{role, content}` (compass: owner decision 2026-10-22) is also breaking. Every other change in this spec is additive.

**History prefix:** it is applied only to the retrieval query (dense and BM25). It is not applied to split, generate or ground, so the Grounding Check never sees history (FR-19).

## Verification

**Commands:**
- `uv run --locked --project api pytest -q api/tests eval/tests` -- all pass
- `uv run --locked --with pytest==9.1.1 --with fonttools==4.63.0 python -m pytest -q tests` -- all pass
- `PYTHONPATH=api uv run --locked --project api python scripts/export_openapi.py --check` -- current after regeneration
- `cd work && python scripts/eval_v2/verify_freeze.py` -- OK
