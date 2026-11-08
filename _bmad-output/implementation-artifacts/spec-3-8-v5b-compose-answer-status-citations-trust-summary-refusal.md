---
title: 'Story 3.8 — V5b Compose: Answer Status, Citations, Trust Summary & Refusal'
type: 'feature'
created: '2026-11-08'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '440496b6ecdef74844f8d2ceea7a8954142ab07e'
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-3-context.md'
  - '{project-root}/_bmad-output/planning-artifacts/architecture/architecture-RAG-2026-10-16/ARCHITECTURE-SPINE.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Enforce compose is still the 3.7 safety floor: dropped claims vanish silently (no `claim_dropped` gap), trust texts are not the locked registry batch 3 copy, suggestions are always `[]`, `format_citation` returns one non-spec string, citations are not checked against the question-date window, `pages_unindexed`/`domain_limited` gaps never appear, exception drops are not counted, and B_prompt ignores its abstain prompt.

**Approach:** Add a pure `compose` stage (`api/rag/stages/compose.py`) that turns ground/generation output into the final claims, gaps, answer status (via `status.compute`, consumed unchanged), trust summary and suggestions, using only registry strings in `messages_vi.py`. Rework `format_citation` into short + accessible forms, hydrate `pages_unindexed`, skip empty-retrieval Parts in the generate call, and map B_prompt's per-part `insufficient` flag.

## Boundaries & Constraints

**Always:**
- Behavior derives from config fields (`grounding`, `abstain_prompt`, `layout`), never the rung name.
- `enforce`: emit only `verdict=grounded` claims with ≥1 in-window checker citation. Every dropped answer claim (`unsupported`, `contradicted`, `no_support`, or all citations out of window) yields exactly one `gap{kind: claim_dropped, part_id}` for that claim. A dropped `kind=exception` claim yields no gap; it is counted in `PipelineResult.dropped_exceptions` (SM-7; 3.9 logs it).
- Citations come only from checker `support_chunk_ids` + clause; generator hints never appear in displayed citations under observe/enforce. A citation whose Document is not in force at `question_date` (`effective_status_at`, Story 2.5) is discarded. No citation carries `version_note`.
- `format_citation(chunk, doc, clause) -> (short, accessible)`. Fixture Điều 81 k2 / 52/2014/QH13: short `"Điều 81 k2 · Luật HNGĐ 2014"`, accessible `"Điều 81 k2, Luật Hôn nhân và gia đình 2014. Mở nguồn."`. Clause "khoản N" (checker free text) normalizes to `kN`; an unparseable clause is omitted from both forms.
- A Part with zero emitted answer claims gets exactly one `part_not_found` gap, unless it already has a `claim_dropped` gap (then no extra gap). A Part whose own retrieval returned nothing gets `part_not_found` and is excluded from the generate payload; all Parts empty → generator not called.
- `domain_limited` (text `"Câu trả lời chỉ dựa trên các văn bản trong lĩnh vực đã chọn."`, `part_id=null`) is emitted once when `ask.domain` is set and any Part has a counting gap. `pages_unindexed` (`"{N} trang của tài liệu này chưa được lập chỉ mục"`) is emitted once per cited `doc_id` with `pages_unindexed > 0`, ordered by first Part citing it, `part_id` = that Part. Neither changes status.
- Trust summary label ∈ {"Đủ căn cứ","Một phần","Không đủ căn cứ"}; text: fully `"Mọi ý dưới đây đều có trong điều luật được trích."`, partial `"Có căn cứ về {found}. Chưa tìm thấy quy định về {missing}."`, refused `"Không tìm thấy quy định trong các văn bản đã tra cứu"`. Closed-book (B0) trust mapping stays unchanged.
- `parts=[]` → `refused`, zero claims. Grounded exception claims are emitted (`kind=exception`) but never cover a Part or change status.
- Suggestions: `string[]` from the registry, non-empty only for `partial`/`refused`, never affect status/label. No percentage/confidence anywhere in the payload.
- B_prompt (`abstain_prompt: true`, `grounding: off`): the abstain prompt is used; each Part with `insufficient=true` gets exactly one `part_not_found` gap with the standard text; other claims stay `unchecked`; no ground stage. Tested with a fake generator only.
- Every displayed claim has ≥1 citation; under `prod`/V5b no claim has `verdict != grounded`.
- Tests use fakes; CI makes no network or paid call.

**Never:**
- No `clarify` event, no Version Note (pre-cut slip #3). No `pipeline_log` (3.9). No B_prompt/B_thr tuning (Epic 4).
- No DB migration, no `rungs.yaml`/`models.yaml` value change, no change to `status.compute` semantics, no frozen eval artifact, no planning-doc or manifest edit.
- No string literal in compose outside `messages_vi.py`; never the phrase "luật không quy định".
- No Test-split use.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected | Error handling |
|---|---|---|---|
| V5b mixed | p1: c1 grounded, c2 unsupported; p2: c3 contradicted | c1 emitted; `claim_dropped` p1 (c2), p2 (c3); status partial | — |
| No support | grounded, support ids all foreign | dropped `no_support`; one `claim_dropped` | — |
| Out of window | grounded, only cited doc expired at D | claim dropped, `claim_dropped` gap | — |
| Exception dropped | exception claim unsupported | no gap; `dropped_exceptions=1` | — |
| Empty Part retrieval | p2 retrieves 0 chunks | p2 absent from generate payload; `part_not_found` p2 | — |
| All empty | every Part 0 chunks | generator 0 calls; refused | — |
| Domain + gap | `domain=dan_su`, p2 not found | `domain_limited` once; status partial (unchanged by it) | — |
| Unindexed | cited doc `pages_unindexed=3`, cited by p1 and p2 | one gap "3 trang…", part_id p1 | — |
| B_prompt insufficient | fake gen: p2 `insufficient=true` | one `part_not_found` p2; claims `unchecked`; checker 0 calls | — |
| Empty parts | `parts=[]` | refused, 0 claims, refusal text | — |
| Grounding unavailable | checker fails | unchanged 3.7 terminal `grounding_unavailable` | — |
| Topic missing | split off/failed (one Part, no topic) | `{found}`/`{missing}`/`{topic}` use the Part-text fallback | — |

## Owner Decisions (2026-11-08)

- OQ1 A: Short name is derived by rule in `citations.py`: Luật → "Luật " + initials of the title words after "Luật" except "và" (Hôn nhân và gia đình → HNGĐ); Bộ luật → "BL" + initials (BLDS, BLHS); other doc types → type abbreviation + number (`NĐ 126/2014`); year from `law_id` (a year already at the end of `title_vi` is not repeated); a small override dict for awkward titles. No data or schema change.
- OQ2 B: Split prompt bumps to v2 and its schema gains a short Vietnamese noun-phrase `topic` per Part (e.g. "án phí ly hôn"); `topic` is pipeline-internal (not added to the contract `Part`). When absent (split off, split failure fallback, empty topic) the fallback is the Part text with trailing "?" stripped and the first letter lower-cased. `{found}`/`{missing}` join topics with ", ". `part_not_found` and `claim_dropped` gap text is the batch-3 string `"Không tìm thấy quy định trong các văn bản đã tra cứu về {topic}."`.
- OQ3 A: Suggestions for `partial`/`refused` are exactly `["Nên hỏi: luật sư hoặc cơ quan nhà nước có thẩm quyền."]` (new registry string, owner-approved here); `fully` → `[]`.
- OQ4: Keep the full cohesive spec (~3.5k tokens) despite exceeding the workflow token target.

</frozen-after-approval>

## Code Map

- `api/rag/pipeline.py`:
  - ground block `:951-981` and `emit_claims` closure `:642-682`: move gap/coverage/status logic into `stages/compose.py`; pipeline only emits what compose returns (keep `_Emitter` seq ordering, claims then gaps).
  - `_citation` `:264-279` (uses `article_ids[0]`, returns None without article ids): call new `format_citation`, set `display` (short) and `display_accessible`; keep `cited_effective_status` recording `:646-654` but filter out-of-window citations.
  - `final_event` `:440-459`: take `trust_summary` and `suggestions` from compose (closed-book path unchanged).
  - generate payload `:918-924` (skips only when whole context empty): track chunks per Part from retrieval and drop empty Parts from the payload.
  - `PipelineResult`: add `dropped_exceptions: int = 0` (`field` defaults per 3.7 refinement). Preserve `c{n}` ids; never renumber.
- `api/rag/stages/compose.py` (new, pure): input parts, claims-with-results, dropped list, per-Part empty flags, insufficient flags, domain, docs info, mode → `ComposeOutcome(claims, gaps, answer_status, trust_summary, suggestions, dropped_exceptions)`. Style of `stages/ground.py`.
- `api/rag/status.py` — read only; `compute(parts, claims, gaps)` counts only `part_not_found`/`claim_dropped`.
- `api/rag/messages_vi.py`: replace `_TRUST_VI` texts `:81-97` with batch 3; add `COMPOSE_VI` entries (domain_limited, pages_unindexed template, partial template, gap-about-topic template, suggestions); keep `_TRUST_CLOSED_BOOK_VI` `:98`.
- `api/rag/citations.py` `format_citation` `:6-7` → two-output signature + clause normalization + short-name rule (per OQ1).
- `api/rag/contracts.py` `Citation` `:397`: add `display_accessible: NfcStr | None` (additive); regenerate `api/openapi.json` (`scripts/export_openapi.py`) and `web/lib/api-types.ts` (`npm run gen:types` in `web/`).
- `api/rag/chunks.py` hydrate SQL `:55-62`, `HydratedChunk` `:19-33`: add `pages_unindexed` and `title_vi` (if not already) from `documents` — no migration (column exists, `0005_corpus_schema.sql:35`).
- `api/rag/pipeline_schemas.py` `SplitOutput` + `api/prompts/split.md` (v2): optional `topic: str` per part (OQ2 B); carry topics in the pipeline next to `parts` (split stage near `pipeline.py:546`); `test_config_hash.py` covers the hash change.
- `api/rag/pipeline_schemas.py`: `ClaimsOutput` gains optional `parts: list[{part_id, insufficient: bool}] = []`; load `api/prompts/abstain.md` when `config.abstain_prompt` (already in `prompt_set_hash`, `prompts.py:184`).
- Fakes: `ScriptedGenerator` (`tests/test_pipeline.py:83`), `FakeChecker` in `adapters/llm/fake.py`.
- Tests: extend `test_pipeline.py` (trust mapping pin `:1088` changes to new texts), `test_ground_pipeline.py` (`preserves_gap` `:111`), `test_stream_contract.py`; new `test_compose_stage.py`, `test_citations.py`, `test_messages.py` (registry pins every batch-3 string used). `validate_stream` at `contracts.py:606`.

## Tasks & Acceptance

**Execution:**
- [x] `api/rag/messages_vi.py`, `api/tests/test_messages.py` -- batch-3 registry entries + pins -- single source of copy.
- [x] `api/rag/citations.py`, `api/rag/contracts.py`, `api/openapi.json`, `web/lib/api-types.ts`, `api/tests/test_citations.py` -- two-form citation, clause normalization, additive `display_accessible` -- AC fixture strings.
- [x] `api/rag/chunks.py` -- hydrate `pages_unindexed` -- needed by compose.
- [x] `api/rag/pipeline_schemas.py`, `api/prompts/split.md` -- split v2 with per-Part `topic` + fallback -- OQ2 B.
- [x] `api/rag/pipeline_schemas.py`, prompt loading -- optional per-part `insufficient`, abstain prompt for B_prompt.
- [x] `api/rag/stages/compose.py`, `api/tests/test_compose_stage.py` -- pure compose; every matrix row unit-tested.
- [x] `api/rag/pipeline.py`, `api/adapters/llm/fake.py` -- wire compose, per-Part empty skip, window filter, `dropped_exceptions`.
- [x] `api/tests/test_pipeline.py`, `test_ground_pipeline.py`, `test_stream_contract.py` -- stream-level matrix rows via `validate_stream`, actual V5b/`prod`/B_prompt presets.

**Acceptance Criteria:**
- Given V5b or `prod` with any fake checker answer, when the stream is validated, then no claim has `verdict != grounded`, every claim has ≥1 citation with `source=checker`, `version_note` null, and its Document in force at `question_date`.
- Given any final event, when serialized, then no field contains `%` or a confidence value and trust label/text equal registry strings exactly.
- Given V0/V3/B_thr (grounding off), when run, then claims stay `unchecked`, checker calls 0, and only the new gaps/trust/suggestion behavior differs from before.
- Given the api, eval and root suites, when run, then they pass; the contract diff is only the additive `display_accessible`.

## Implementation Notes

- Implemented pure compose, registry copy, static suggestions, inclusive citation-window filtering, checker-only citations for observed/enforced claims, exception-drop counts, and deterministic gap ordering.
- Added accessible citation form, document naming/year rules, hydration page metadata, split v2 topics and B_prompt sufficiency mapping with duplicate-ID retry.
- Filtered empty-Part drafts before checker after stable ID assignment. No changes to FakeChecker were necessary; its existing scripted interface covers every scenario.
- The universal citation/window invariants intentionally suppress citationless or expired-only retrieval-backed drafts even in observe/off. All checker verdicts still remain available in PipelineResult.verdicts.
- Existing modifications to epic-3-context.md were preserved and excluded from this build's commit. No planning, manifest, frozen eval, config-value or remote changes.

## Spec Change Log

## Review Triage Log

| ID | Verdict | Evidence and disposition |
|---|---|---|
| BH1 | false | Citationless observe suppression is required by this story's explicit every-displayed-claim citation invariant. Pipeline records all checker verdicts separately; the older observe population changes intentionally. |
| BH2 | false | The approved algorithm discards out-of-window citations and retains grounded claims with at least one remaining citation. No demonstrated claim depends conjunctively on an expired support; rechecking would invent an unsupported requirement. |
| BH3 | medium | Duplicate sufficiency IDs can conflict and silently suppress claims. Patch duplicate-ID validation and retry coverage. Exact completeness is not added: the spec explicitly permits optional parts=[]. Unknown IDs cannot match a real Part and do not affect compose. |
| BH4 | false | Production observe/enforce callers construct citations exclusively through _citation(..., CitationSource.checker), which leaves version_note null. No external caller reaches compose with forged citations. |
| BH5 | false | Only eligible Parts are passed as part elements; the original question remains context for shared conditions. The requirement excludes an empty Part as a generation target, not its words from the contextual question. |
| BH6 | medium | _resolve_claims accepts every known Part, including empty retrieval Parts, so an ignored generator instruction can send excluded drafts to checker. Patch filtering after stable ID assignment and before checking; add regression. Insufficiency-only B_prompt has grounding off. |
| BH7 | medium | _title_with_year overwrites law_id year with a trailing title year. Patch precedence and add mismatched-metadata fixture. |
| BH8 | low | A partially covered topic appears in found and missing by design, matching the approved topic templates and mixed-drop test. Reject: suggested remedy requires editing frozen owner-approved copy. |
| BH9 | low | Notes are emitted once per cited document in Part order exactly as approved. Adding document identity changes the prescribed copy/contract; reject this spec-edit-only proposal. |
| BH10 | medium | Percentage-bearing topics can appear in final text. The suggested restriction changes the frozen literal acceptance wording; reject the spec-edit-only proposal. No confidence metric is introduced by this build. |
| EC1 | false | Same verified behavior as BH1: citation availability is now a required display invariant, including observe. Negative checker verdicts remain in PipelineResult.verdicts. |
| EC2 | medium | Conflicting duplicate sufficiency entries are accepted by ClaimsOutput and any true wins in the set. Same patch as BH3. |
| EC3 | medium | Same literal percentage-copy tension as BH10. Reject suggested frozen-spec rewrite; no confidence feature or percentage is generated by compose itself. |
| EC4 | false | The explicit frozen constraints require every displayed citation to be in-window and every displayed claim to carry a citation. Off-mode filtering follows those specific rules, which supersede the general preservation wording. |
| VG1 | medium | Accepted pre-verified test gap: hydration fixtures contain only zero, so replacing row[12] with zero would pass. Patch nonzero mapping and optional database roundtrip coverage. |
| VG2 | medium | Accepted pre-verified test gap: direct compose topics are covered but split fixtures omit topics. Patch an actual split-response-to-stream assertion. |
| VG3 | false | Same verified behavior as BH1/EC1. Frozen story requirements intentionally tighten display invariants; old V5a comments do not override them. |


## Design Notes

Load `python-testing-patterns` first (AGENTS.md). `claude-api` does not apply.

**Why a pure compose stage:** the ground block and `emit_claims` already mix coverage, gaps and emission inside a closure; a pure function over plain inputs makes every AC a unit test and leaves the pipeline as orchestration (spine: `claim`/`gap` emitted only by compose).

**Gap order:** claims first, then per Part in Part order: `claim_dropped` gaps (claim order), `part_not_found`, `pages_unindexed`; `domain_limited` last.

## Verification

**Commands:**
- `uv run --locked --project api pytest -q api/tests eval/tests` -- all pass
- `uv run --locked --with pytest==9.1.1 --with fonttools==4.63.0 python -m pytest -q tests` -- all pass
- `uv run --locked --project api python scripts/export_openapi.py --check` -- passes after regeneration; `git diff --stat -- api/openapi.json web/lib/api-types.ts` shows only `display_accessible`
- `cd work && python scripts/eval_v2/verify_freeze.py` -- OK

### Completed verification (2026-11-08)

- Full API/eval: `uv run --locked --project api pytest -q api/tests eval/tests` — **2002 passed, 383 skipped**, 3 existing warnings, 65.34s. Windows TestClient requires execution outside the socket-restricted sandbox; no runner/product workaround was committed.
- Root: `uv run --locked --with pytest==9.1.1 --with fonttools==4.63.0 python -m pytest -q tests` — **126 passed, 1 skipped**, 16.57s.
- OpenAPI: `PYTHONPATH=api uv run --locked --project api python scripts/export_openapi.py --check` — current. Contract diff is solely additive `display_accessible`; SSE fixture regenerated accordingly.
- Frozen eval verification — all canonical hashes OK. No Test-split retrieval, model calls or tuning performed.
- `git diff --check` — passed.
- Review: three independent layers; 17 findings adjudicated individually above. Five patch groups fixed with regression tests; nothing deferred.

### Matrix audit

All named tests below ran and passed in the full API/eval run (the optional real-database roundtrip remains skipped without DATABASE_URL; nonzero hydration mapping is covered by a fake connection).

| Matrix row | Passing coverage |
|---|---|
| V5b mixed | test_v5b_mixed_drops_once_per_answer_and_preserves_ids; test_compose_stream_mixed_drops_window_notes_and_registry_payload[V5b/prod] |
| No support | test_no_support_is_one_claim_dropped_without_extra_part_gap; test_enforce_all_foreign_grounded_support_drops_claim_as_no_support |
| Out of window | test_out_of_window_drops_but_boundary_dates_are_inclusive; test_compose_stream_out_of_window_checker_citation_is_dropped |
| Exception dropped | test_exception_dropped_counts_without_claim_dropped_gap |
| Empty Part retrieval | test_empty_part_gets_exactly_one_part_not_found; test_compose_stream_empty_part_is_excluded_from_generate_payload; test_empty_retrieval_drafts_never_reach_checker_and_keep_eligible_ids |
| All empty | test_all_empty_refuses_with_standard_suggestion; test_zero_hits_refuses_without_calling_generate |
| Domain + gap | test_domain_gap_last_and_does_not_change_status |
| Unindexed | test_unindexed_note_once_per_document_in_part_order_does_not_lower_status; test_postgres_store_maps_the_joined_row |
| B_prompt insufficient | test_insufficient_has_one_gap_and_other_claims_stay_unchecked; test_b_prompt_stream_uses_abstain_prompt_and_per_part_insufficient; test_b_prompt_retries_duplicate_sufficiency_ids_without_suppressing_answer |
| Empty parts | test_empty_parts_refuses_even_with_claims |
| Grounding unavailable | test_checker_failure_is_terminal_without_claims_or_verdicts[partial/exception/unavailable] |
| Topic missing | test_topic_missing_uses_part_text_fallback; test_compose_stream_uses_structured_topics_in_gap_and_partial_summary |
