# Epic 3 Context: Citizen Q&A with Trust Labels

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

A signed-in citizen asks legal questions in Vietnamese (phone or desktop), watches two-phase progress, and gets an answer where every Claim carries a Citation and is labeled ✅/⚠️/❌, with gaps named honestly, openable sources, a domain filter and server-side conversation history. The same single pipeline and endpoint also realize the evaluation ladder (B0, V0, V3, V5a, V5b plus refusal baselines), so the UI and the thesis experiments measure the same system. Pre-cut scope (owner 2026-10-22, binding): FR-13 cross-references, the FR-18 explicit-signal path (detector, `clarify`, Version Note), the history list/rail and old-answer replay UI, and UI polish beyond functional default-shadcn are NOT built. The date window, domain filter, persistence/RLS/history deletion and the week-4 30-request latency measurement (owner 2026-11-03: reduced from 100) stay in scope. Owner 2026-11-13: self-service account deletion is cut (no route, no `deletion_in_progress`); the account panel keeps only password change.

## Stories

- Story 3.1: Model Ports, Adapters & Week-2 Model Selection
- Story 3.2: RungConfig, Presets, Prompt Files & Config Hash
- Story 3.3: V0 Pipeline End-to-End, Article-Mode Scoring & Week-4 Checkpoint
- Story 3.4: Layout Selection, Question-Date Window & Domain Filter
- Story 3.5: Hybrid Retrieval & BM25 Validation
- Story 3.6: V3 Rerank, Degraded Mode, Refusal Gate & status.compute
- Story 3.7: Grounding Check & V5a Observe
- Story 3.8: V5b Compose — Answer Status, Citations, Trust Summary & Refusal
- Story 3.9: Ask Endpoint — Full SSE Contract, Eval Switches, Question Date & pipeline_log
- Story 3.10: Citizen Shell — Guest Home, Header, Composer, Step Progress & Domain Filter
- Story 3.11: Answer Card, Trust States, Gap/Exception & Neutral Turns
- Story 3.12: Citation Chips, Source Viewer & Article Route
- Story 3.13a: Conversations API — migration, RLS, persistence, list/get/page/delete
- Story 3.13b: Conversations web — G6 account/privacy panel, deletion dialog, password change
- Story 3.14: Responsive, Accessibility & Copy-Lint Pass

## Requirements & Constraints

- Every displayed Claim passes a per-Claim Grounding Check by a checker from a different model family than the generator (enforced at config load). If the check is unavailable after one retry, show no answer text, only the failure turn "Chưa trả lời được, thử lại" (`grounding_unavailable`). No default or fake verdict is recorded; a parse failure is never scored as unsupported.
- Answer status is fully/partial/refused from one `status.compute`; only `part_not_found` and `claim_dropped` gaps count (`domain_limited`, `pages_unindexed` never change status). Empty `parts` is `refused`. The only absence sentence is "Không tìm thấy quy định trong các văn bản đã tra cứu"; never say "the law does not regulate".
- No percentages or confidence values anywhere in the payload. ✅ means "every statement is backed by a cited provision", not "legally correct for your case"; the explanation is one tap away. Suggestions are static `string[]` from the copy registry, only for partial/refused, never buttons.
- Every displayed Claim has at least one Citation, and every cited Document is in force on the question date (`effective_date <= D <= expiry_date`). Question date is today in Asia/Ho_Chi_Minh for real users; a public `question_date` is ignored. Effective status is computed, never stored; `role` is never read.
- Non-Vietnamese and no-diacritics questions are handled; empty retrieval refuses without calling the generator; rerank failure continues with fused order and `degraded=true`; split failure falls back to one Part.
- Sign-in is required to ask. A guest tapping a sample question or the composer returns to the exact question prefilled, not auto-sent. A data notice (third-party model APIs outside Vietnam, logged for evaluation) shows before the first question.
- History: client sends the last 3 user turns and that is authoritative in Project 3; it is also stored server-side per user (RLS), with single and all-history deletion, display-only and never a Grounding Check source. Opening an old conversation never re-runs the pipeline.
- Latency (NFR-2): first status under 3 s; full answer about 20 s p50 (assumption, set from measurement). Story 3.3 measures at least 30 sequential requests, stage cache off, cold start excluded; per-arm percentiles belong to Epic 4.
- Model choice is config-only behind adapters (NFR-6). Embedding closed 2026-11-08: Qwen3-Embedding-8B at 1024 dims, `halfvec(1024)`; the query prefix is part of `config_hash`. Retrieval is scored per Article over `(law_id, article_id)`; page mode is diagnostic only.
- Backend-owned copy lives in `api/rag/messages_vi.py` (owner-approved registry); UI chrome copy in `web/lib/strings.ts`. UI is Vietnamese, 320 px reflow floor, 360 px design target.
- Frozen eval artifacts are never modified; tune on Dev only; article text is checked against `work/data/fulltext_cache`.

## Technical Decisions

- One pipeline, one frozen `RungConfig`; Rungs are presets in `api/config/rungs.yaml` (B0, V0, V3, V4, V5a, V5b, `prod` = V5b alias, `B_thr`, `B_prompt`, `V5a_v4`, `V5b_v4`). V1a/V1b/V2/B2/V2_syl/V1a_nofeat were removed 2026-10-30. V3 bundles breadcrumb chunks, hybrid dense+BM25 with RRF, rerank and date window; reports must not attribute its gain to one component. V4 and the `_v4` presets are Epic 5 placeholders (`rewrite` not implemented here). Behavior derives from config fields, never the rung name.
- Stage order: lang_check, rewrite(V4), split_parts, retrieve (per Part, unioned), hydrate, xref, rerank, gate (B_thr), context, generate, ground, compose, emit. `prod` needs `grounding=enforce`; V0–V3 and baselines are reachable only with `X-Eval-Key`. `B_thr`/`B_prompt` are stubs here (`tuned=false`); tuning is Epic 4.
- Claims stream only after the check: the generator draft is buffered and never leaves the process (except `pipeline_log`). Citations come only from checker support ids plus clause; generator hints never reach displayed citations. Grounding makes one batch checker call with one retry; verdicts `grounded | unsupported | contradicted`; the checker is a required port that fails closed (no degraded mode). `claim.kind` is `answer` or `exception`; an exception never answers a Part or changes status.
- The backend decides content; the web renders it verbatim (no re-wording, reordering or status recomputation). `format_citation()` in `api/rag/citations.py` gives short and accessible forms.
- Contract is defined once in `api/rag/contracts.py`, exported to `openapi.json` and `web/lib/api-types.ts`; CI fails on diff, so any contract change regenerates both in the same PR. SSE grammar: `meta`, `status`/`parts`/`retrieved`, `claim`/`gap`, then exactly one terminal (`final`, `clarify`, `error`); no `error` after the first `claim`; every event has `type`, `schema_version`, `request_id`, global `seq`. Gap kinds: `part_not_found`, `claim_dropped`, `domain_limited`, `pages_unindexed`. `usage.timings_ms` has a fixed key set plus `time_to_first_status_ms`.
- `call_structured(port, schema, prompt)` validates and retries once, else `ParseFailure`. Provider SDKs are imported only under `api/adapters/`. Search goes only through `SearchIndex`; Supabase is source of truth, Qdrant holds filters and ids; `build_filter` requires `lifecycle=ready` plus domain and the date window (when `version_select` is on), always in the index query. `effective_status_at` (2.5) is reused; `resolve_question_date()` is written once in 3.4 and called by 3.9.
- BM25: k1=1.2, b=0.75; a single `sparse_bm25` vector, client-computed weights, query weights from Lucene IDF over Supabase ready-chunk stats; term ids from append-only `vocab`; one shared `tokenize()` for ingest and query.
- Routes: `POST /v1/ask` (signed-in), per-user conversation routes (list, `GET /conversations/{id}`, cursor-paged messages, delete one / delete all; no `POST /conversations` because each ask creates the conversation), public `/v1/domains` and `/v1/articles/{chunk_id}` (with `clause_span`, signed `pdf_url`, 404 for a deleted Document shown as "Tài liệu đã bị xóa"). Codes include `rung_not_available` (409), `unknown_rung` (422), `eval_mode_unavailable` (400), `conversation_busy` (409).
- `pipeline_log` is created and written once per ask only in 3.9 (Epic 4 reads it). `conversations`/`messages` and their RLS are created only in 3.13a (RLS: `auth.uid() = user_id`, deny-by-default elsewhere); 3.13a backfills `message_id` on `pipeline_log` rows. `answer_payload` stores data for future replay.

## UX & Interaction Patterns

- Three trust variants, icon plus backend text verbatim: ✅ "Đủ căn cứ", ⚠️ "Một phần", ❌ "Không đủ căn cứ". The label is an `<h2>` inside `<article aria-labelledby>`, glyph `aria-hidden`. A 44×44 "?" opens a focus-trapped help dialog.
- Locked trust copy: fully "Mọi ý dưới đây đều có trong điều luật được trích."; partial "Có căn cứ về {found}. Chưa tìm thấy quy định về {missing}."; domain-limited "Câu trả lời chỉ dựa trên các văn bản trong lĩnh vực đã chọn."; unindexed "N trang của tài liệu này chưa được lập chỉ mục" (once per Document, in Part order).
- Citation chip: short "Điều 81 k2 · Luật HNGĐ 2014", accessible name "Điều 81 k2, Luật Hôn nhân và gia đình 2014. Mở nguồn." Chips are styled text in 3.11 and become interactive in 3.12. At 1280px and above they select a persistent source column; 1024–1279px an overlay panel; below 1024px a bottom sheet; all focus-trapped with Esc/scrim/close. The source badge shows current status as of today, not the answer's date.
- Gap block is neutral, dashed, never red or collapsible, heading "Chưa tìm thấy căn cứ", lead "Nên hỏi:", backend text verbatim. Exception claims get a callout.
- Two-phase progress: "Đang tra cứu" then "Đang kiểm tra căn cứ", driven by status codes; retrieved Article titles show before the check.
- Layout: single column below 768px; from 1024px a signed-in home has the history rail (drawer below 1024px) and, at 1280px and above, a source column only while a citation is open (history rail and replay restored 2026-12-02, Story 3.15). G6 account/privacy panel, history deletion dialog and password change stay; no account deletion.
- Domain options come from the corpus (13 manifest values including `khac`), not hardcoded. Sample questions are registry strings, untruncated. `web/lib/sse.ts` is delivered in 3.10. All strings come from the registry (copy-lint); untrusted text needs XSS-safe rendering.

## Cross-Story Dependencies

- Chain: 3.1 → 3.2 → 3.3 → 3.4 → 3.5 → 3.6 → 3.7 → 3.8 → 3.9 → 3.10 → 3.11 → 3.12. 3.13a depends on 3.9, 1.7, 1.6; 3.13b follows 3.13a. 3.14 depends on 3.12 and 3.13. 3.1 and 3.2 are never cut. 3.8 depends on 3.7, 3.4 and 2.5 and only consumes `status.compute` from 3.6. 3.13 deliberately has no source-viewer (3.12) dependency.
- Story 3.3 owns the SSE grammar test file; 3.9 extends it rather than adding a second.
- Inputs from other epics: Epic 1 (auth, contract generation, design tokens, roles/RLS), Epic 2 (embedder port and `models.yaml`, `effective_status_at`, seed corpus, PDF sources, corpus fingerprint).
- Epic 4 consumes this epic's endpoint, `pipeline_log`, presets, `config_hash`, `stop_after`, `eval_mode` hook, grounding verdicts and scorer, and adds the real stage cache, eval_mode, B_thr/B_prompt tuning and per-arm latency. Epic 5 adds V4 and the pre-cut version features.
