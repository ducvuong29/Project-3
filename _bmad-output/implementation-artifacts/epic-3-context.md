# Epic 3 Context: Citizen Q&A with Trust Labels

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

A signed-in citizen asks legal questions in Vietnamese (phone or desktop), watches two-phase progress, and gets an answer where every Claim carries a Citation and is labeled ✅/⚠️/❌, with gaps named honestly, openable sources, a domain filter and server-side conversation history. The same single pipeline and endpoint also realize the evaluation ladder (B0, V0, V3, V5a, V5b plus refusal baselines), so the UI and the thesis experiments measure the same system. Pre-cut scope (owner, 2026-10-22, binding): FR-13 cross-references, the FR-18 explicit-signal path (detector, `clarify` terminal, Version Note / `version_note` on citations), the history list and old-answer replay UI, and UI polish beyond functional default-shadcn are NOT built. The date window, domain filter, persistence/RLS/deletion, account panel and the week-4 30-request latency measurement (owner 2026-11-03: reduced from 100) stay in scope.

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
- Story 3.13: Conversations, History Persistence, Deletion & Account (G6)
- Story 3.14: Responsive, Accessibility & Copy-Lint Pass

## Requirements & Constraints

- Every displayed Claim must pass a per-Claim Grounding Check by a checker from a different model family than the generator (enforced at config load). If the check is unavailable after one retry, show no answer text, only the failure turn "Chưa trả lời được, thử lại" (`grounding_unavailable`). No default or fake verdict is ever recorded; a parse failure is never scored as unsupported.
- Answer status is fully/partial/refused, computed by one `status.compute`; only `part_not_found` and `claim_dropped` gaps count (`domain_limited` and `pages_unindexed` never change status). Empty `parts` is always `refused`. The only absence sentence is "Không tìm thấy quy định trong các văn bản đã tra cứu". Never say "the law does not regulate".
- Trust Summary explanation reachable in one tap; ✅ means "every statement is backed by a cited provision", not "legally correct for your case". No percentages or confidence values anywhere in the payload. Suggestions are static `string[]` from the copy registry, present only for partial/refused, never buttons, never lowering the label.
- Every displayed Claim has at least one Citation, and every cited Document is in force on the question date (`effective_date <= D <= expiry_date`). Question date is today in Asia/Ho_Chi_Minh for real users; a public request's `question_date` is ignored. Effective status is never stored and `role` is never read.
- Non-Vietnamese and no-diacritics questions are handled; empty retrieval refuses without calling the generator for that Part; rerank failure continues with fused order and `degraded=true`; split failure falls back to one Part.
- Sign-in is required to ask. A guest who taps a sample question or the composer returns to the exact question prefilled, not auto-sent. Guest home shows product name, data date, sample questions and label legend.
- History is client-sent (last 3 user turns) and authoritative in Project 3. It is stored server-side per user (RLS), with single and all-history deletion; it is display-only and never a Grounding Check source.
- Latency (NFR-2): first status under 3 s; full verified answer about 20 s p50 (assumption, set from measurement). Story 3.3 owns the week-4 measurement: at least 30 sequential requests, stage cache off, UTC time recorded, p50/p95, cold start excluded. Per-arm percentiles belong to Epic 4.
- Model choice is config-only behind adapters (NFR-6). Embedding is closed (2026-11-08): Qwen3-Embedding-8B at 1024 dimensions via DeepInfra, with a query prefix that is part of `config_hash`; `halfvec(1024)` is unchanged. Article-mode Recall@5/MRR over `(law_id, article_id)` is the shared scorer; page mode is "diagnostic" only.
- Backend-owned copy lives in `api/rag/messages_vi.py` (owner-approved registry batches; every string in compose comes from it); UI chrome copy lives in a web strings module. UI text is Vietnamese, 320 px reflow floor and 360 px design target.
- Frozen eval artifacts are never modified. Tune on Dev only. Article text is checked against `work/data/fulltext_cache`.

## Technical Decisions

- One pipeline, one frozen `RungConfig`; Rungs are presets in `api/config/rungs.yaml` (11 presets: B0, V0, V3, V4, V5a, V5b, `prod`, `B_thr`, `B_prompt`, `V5a_v4`, `V5b_v4`; `prod` aliases V5b). V1a/V1b/V2/B2/V2_syl/V1a_nofeat were removed 2026-10-30. V3 bundles breadcrumb chunks, hybrid dense+BM25 with RRF, rerank and date window; the report must not attribute V3's gain to one component. V4, V5a_v4, V5b_v4 are Epic 5 placeholders. Behavior derives from config fields (e.g. `grounding=off|observe|enforce`), never from the rung name.
- Stage order: lang_check, rewrite(V4), split_parts, retrieve, hydrate, xref, rerank, gate (B_thr), context, generate, ground, compose, emit. Retrieval runs per Part, then union and dedupe. `prod` must have `grounding=enforce`; V0 through V3 and baselines are reachable only with `X-Eval-Key`.
- Grounding (Story 3.7, implemented, in review): `api/rag/stages/ground.py` makes exactly one batch checker call over all resolved draft claims (stable `c{n}` ids, each keeping its `part_id`) with the full context; the output must contain exactly the expected claim ids, else `ParseFailure` after one retry and terminal `grounding_unavailable`. Verdicts are `grounded | unsupported | contradicted` (`contradicted` added to `Verdict`; ground prompt is v2) with `support_chunk_ids[]` and optional `clause`. Support ids outside the context are dropped and counted in `PipelineResult.support_out_of_context` (3.9 logs it). `off` passes through with `verdict=unchecked` and generator-hint citations (`source=generator`); `observe` emits every draft with its real verdict and `meta.observe_only=true`; `enforce` returns grounded and dropped lists (drop reasons `unsupported | contradicted | no_support`; a claim with no usable supporting citation is `no_support`) carried in `PipelineResult.dropped_by_ground`. Until 3.8, enforce compose is a minimal safety floor: grounded claims with checker citations (`source=checker`) and the existing `part_not_found` gap, no `claim_dropped` gap. Story 3.8 replaces this floor with full compose. The checker is a required port; it fails closed with no degraded mode.
- Claims stream only after the check: the generator draft is buffered and never leaves the process; Citations are built only from checker support ids plus clause (generator hints never reach displayed citations). `format_citation()` in `api/rag/citations.py` yields a short visible form and a full accessible form. The backend decides content and the web renders it (no re-wording, re-ordering or status recomputation). `claim.kind` is `answer` or `exception`: a grounded exception is emitted for the callout but does not answer a Part or change status; a dropped exception is logged only (SM-7), with no gap. Under B_prompt the generator's per-part `insufficient` flag maps to one `part_not_found` gap (stub; tuning is Epic 4), other claims stay `unchecked`.
- Contract is defined once in `api/rag/contracts.py` (Pydantic) and exported to `openapi.json` and `web/lib/api-types.ts`; CI fails on diff. SSE grammar: `meta`, `status`/`parts`/`retrieved`, then `claim`/`gap`, then exactly one terminal (`final`, `clarify` or `error`); no `error` after the first `claim`. Every event has `type`, `schema_version`, `request_id` and a global `seq`. Gap kinds: `part_not_found`, `claim_dropped`, `domain_limited`, `pages_unindexed`. `final` carries answer_status, `trust_summary{emoji,label,text}`, suggestions, status_counts, interpretation, documents_searched, corpus_as_of, degraded and usage (tokens include `ground_prompt`/`ground_completion`; fixed timing keys include `ground`).
- Routes: `POST /v1/ask` (signed-in), conversation routes (signed-in, per-user RLS), public `/v1/domains` and `/v1/articles/{chunk_id}` (includes `clause_span`, `pdf_url` signed 300 s, 404 for a deleted Document shown as "Tài liệu đã bị xóa"). Stable codes include `rung_not_available` (409), `unknown_rung` (422), `eval_mode_unavailable` (400), `conversation_busy` and `deletion_in_progress` (409).
- `call_structured(port, schema, prompt)` validates (optionally with a validation context) and retries once, returning the value plus summed usage, or `ParseFailure` with no side effects. Providers: DeepSeek generator, OpenAI Structured Outputs checker (one batch call, one 429 retry), a rerank provider. Provider SDKs are imported only under `api/adapters/`.
- Search goes only through `SearchIndex`. Supabase is the source of truth; Qdrant holds filter fields and ids, text hydrated from Supabase. `build_filter` requires `lifecycle=ready` and the date window when `version_select` is on. `effective_status_at` (Story 2.5) is reused; `resolve_question_date()` is written once in 3.4 and called by 3.9.
- `pipeline_log` is written once per ask, only in Story 3.9; Epic 4 reads it. `conversations`/`messages` and RLS are created only in 3.13. Timings use a fixed key set plus `time_to_first_status_ms`, monotonic, server-side.
- `B_thr` = V3 plus a score-threshold gate (tuned on Dev only, Epic 4); `B_prompt` = V3 plus an abstain prompt. Epic 3 builds them as stubs (`tuned=false`).
- BM25: defaults k1=1.2, b=0.75; the single `sparse_bm25` vector has no Qdrant modifier. Document weights are client-computed saturated TF with length normalization; the query vector is unique term ids weighted by Lucene IDF from Supabase ready-chunk statistics (N, df) of the searched collection. Term ids come from the append-only `vocab` table; ingest and query share one `tokenize()`.

## UX & Interaction Patterns

- Three trust variants, rendered icon plus backend text verbatim: ✅ "Đủ căn cứ", ⚠️ "Một phần", ❌ "Không đủ căn cứ". The label is an `<h2>` inside `<article aria-labelledby>`, glyph `aria-hidden`. A "?" control (44×44) opens a focus-trapped help dialog.
- Locked backend copy for trust text: fully "Mọi ý dưới đây đều có trong điều luật được trích."; partial "Có căn cứ về {found}. Chưa tìm thấy quy định về {missing}."; refused uses the absence sentence; domain-limited "Câu trả lời chỉ dựa trên các văn bản trong lĩnh vực đã chọn."; unindexed pages "N trang của tài liệu này chưa được lập chỉ mục" (once per Document, in Part order).
- Citation display: short form like "Điều 81 k2 · Luật HNGĐ 2014" and accessible name like "Điều 81 k2, Luật Hôn nhân và gia đình 2014. Mở nguồn."
- The gap block is neutral, dashed, never red or collapsible, heading "Chưa tìm thấy căn cứ", lead "Nên hỏi:". Backend text is rendered verbatim with no invented numbers. Exception claims get a callout and never answer a Part.
- Two-phase progress: "Đang tra cứu" then "Đang kiểm tra căn cứ", driven by status codes (the check step is emitted before the checker call). Retrieved Article titles show before the check.
- Citation chips: at 1280px and above they select a persistent source column; 1024–1279px opens an overlay panel; below 1024px a bottom sheet; all focus-trapped with Esc/scrim/close. The source badge shows current status as of today, not the answer's date.
- Layout: single column below 768px with history as a left drawer; 1024px and above uses a history rail (280) plus Q&A. In Project 3 the history rail UI and replay are pre-cut; the account/privacy panel (G6) and deletion stay.
- Domain filter options come from the corpus (13 manifest values including `khac`), not hardcoded. Sample questions are registry strings, untruncated. `web/lib/sse.ts` is delivered in 3.10. All strings come from the registry (copy-lint); untrusted text needs XSS-safe rendering.

## Cross-Story Dependencies

- Chain: 3.1 → 3.2 → 3.3 → 3.4 → 3.5 → 3.6 → 3.7 → 3.8 → 3.9 → 3.10 → 3.11 → 3.12 → 3.14; 3.13 depends on 3.9, 1.7 and 1.6, and 3.14 depends on 3.12 and 3.13. 3.1 and 3.2 are never cut. 3.8 depends on 3.7 (ground outcome), 3.4 (date window) and 2.5; it only consumes `status.compute` from 3.6.
- Inputs from other epics: Epic 1 (auth, contract generation, design tokens), Epic 2 (embedder port and `models.yaml`, `effective_status_at`, seed, citation/PDF sources, corpus fingerprint).
- Epic 4 consumes this epic's endpoint, `pipeline_log`, presets, `config_hash`, `stop_after`, `eval_mode` hook, grounding verdicts and scorer, and adds the real stage cache, eval_mode, B_thr/B_prompt tuning and per-arm latency. Epic 5 later adds V4 and the pre-cut version features.
- Any `contracts.py` change must regenerate `openapi.json` and `api-types.ts` in the same PR. Story 3.3 owns the grammar test file; 3.9 extends it rather than creating a second.
