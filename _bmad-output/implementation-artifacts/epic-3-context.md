# Epic 3 Context: Citizen Q&A with Trust Labels

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

A signed-in citizen asks legal questions in Vietnamese (phone or desktop), watches two-phase progress, and gets an answer where every Claim carries a Citation and is labeled ✅/⚠️/❌, with gaps named honestly, openable sources, a domain filter and server-side conversation history. The same single pipeline and endpoint also realize the evaluation ladder (B0, V0, V3, V5a, V5b plus refusal baselines), so the UI and the thesis experiments measure the same system. Pre-cut scope (owner, 2026-10-22, binding): FR-13 cross-references, the FR-18 explicit-signal path (detector, `clarify`, Version Note), the history list and old-answer replay UI, and UI polish beyond functional default-shadcn are NOT built. The date window, domain filter, persistence/RLS/deletion, account panel and the week-4 30-request latency measurement (owner 2026-11-03: reduced from 100) stay in scope.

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

- Every displayed Claim must pass a per-Claim Grounding Check by a checker from a different model family than the generator (enforced at config load). If the check is unavailable after one retry, show no answer text, only the failure turn "Chưa trả lời được, thử lại" (`grounding_unavailable`).
- Answer status is fully/partial/refused, computed by one `status.compute`; only `part_not_found` and `claim_dropped` gaps count. The only absence sentence is "Không tìm thấy quy định trong các văn bản đã tra cứu". Never say "the law does not regulate".
- Trust Summary explanation reachable in one tap; ✅ means "every statement is backed by a cited provision", not "legally correct for your case".
- Only Documents in force on the question date may be cited (`effective_date <= D <= expiry_date`). Question date is today in Asia/Ho_Chi_Minh for real users; a public request's `question_date` is ignored. Effective status is never stored and `role` is never read.
- Non-Vietnamese and no-diacritics questions are handled; empty retrieval refuses without calling the generator; rerank failure continues with fused order and `degraded=true`; split failure falls back to one Part.
- Sign-in is required to ask. A guest who taps a sample question or the composer returns to the exact question prefilled, not auto-sent. Guest home shows product name, data date, sample questions and label legend.
- History is client-sent (last 3 user turns) and authoritative in Project 3. It is stored server-side per user (RLS), with single and all-history deletion; it is display-only and never a Grounding Check source.
- Latency (NFR-2): first status under 3 s; full verified answer about 20 s p50 (assumption, set from measurement). Story 3.3 owns the week-4 measurement: at least 30 sequential requests (reduced from 100 by the owner on 2026-11-03), stage cache off, UTC time recorded, p50/p95, cold start excluded. Per-arm percentiles belong to Epic 4.
- Model choice is config-only behind adapters (NFR-6). Week-2 selection is research-agent-driven, with an optional Dev trial that varies exactly one knob. Article-mode Recall@5/MRR over `(law_id, article_id)` is the shared scorer; page mode is "diagnostic" only.
- Backend-owned copy lives in `api/rag/messages_vi.py`; UI chrome copy lives in a web strings module. UI text is Vietnamese, 320 px reflow floor and 360 px design target.
- Frozen eval artifacts are never modified. Tune on Dev only. Article text is checked against `work/data/fulltext_cache`.

## Technical Decisions

- One pipeline, one frozen `RungConfig`; Rungs are presets in `api/config/rungs.yaml` (11 presets: B0, V0, V3, V4, V5a, V5b, `prod`, `B_thr`, `B_prompt`, `V5a_v4`, `V5b_v4`). Rung `V1a`/`V1b`/`V2`/`B2`/`V2_syl`/`V1a_nofeat` were removed 2026-10-30. Story 3.2 must drop them from the `Rung` enum, `SEED_LAYOUTS` and regenerate `openapi.json`/`api-types.ts`. Seed builds 2 chunk sets: `fixed/word` and `article_bc/word`. V3 bundles breadcrumb chunks, hybrid dense+BM25 with RRF, rerank and date window, and the report must not attribute V3's gain to any single component. V4, V5a_v4 and V5b_v4 are placeholders for Epic 5 (`rewrite` is not implemented).
- Stage order: lang_check, rewrite(V4), split_parts, retrieve, hydrate, xref, rerank, gate (B_thr), context, generate, ground, compose, emit. Retrieval runs per Part, then union and dedupe. `prod` must have `grounding=enforce`; V0 through V3 and baselines are rejected for `prod` and reachable only with `X-Eval-Key`.
- Claims stream only after the check: generator draft is buffered and never leaves the process; Citations are built only from the checker's support ids; under enforce an unsupported Claim is dropped. `format_citation()` in `api/rag/citations.py` produces display strings. The backend decides content and the web renders it (no re-wording, re-ordering or status recomputation).
- Contract is defined once in `api/rag/contracts.py` (Pydantic) and exported to `openapi.json` and `web/lib/api-types.ts`; CI fails on diff. SSE grammar: `meta`, `status`/`parts`/`retrieved`, then `claim`/`gap`, then exactly one terminal (`final`, `clarify` or `error`); no `error` after the first `claim`. Every event has `type`, `schema_version`, `request_id` and a global `seq`. `final` carries answer_status, trust_summary, suggestions, status_counts, interpretation, documents_searched, corpus_as_of, degraded and usage.
- Routes: `POST /v1/ask` (signed-in), conversation routes (signed-in, per-user RLS), public `/v1/domains` and `/v1/articles/{chunk_id}` (includes `clause_span`, `pdf_url` signed 300 s, 404 for a deleted Document, shown as "Tài liệu đã bị xóa"). Stable codes include `rung_not_available` (409), `unknown_rung` (422), `eval_mode_unavailable` (400), `conversation_busy` and `deletion_in_progress` (409).
- `call_structured(port, schema, prompt)` validates and retries once. A second failure returns `ParseFailure` with no side effects. Providers: DeepSeek generator, OpenAI Structured Outputs checker (one batch call, one 429 retry), a rerank provider. Provider SDKs are imported only under `api/adapters/`.
- Search goes only through `SearchIndex`. Supabase is the source of truth; Qdrant holds filter fields and ids, with text hydrated from Supabase. `build_filter` requires `lifecycle=ready` and the date window when `version_select` is on. `effective_status_at` (from Story 2.5) is reused, and `resolve_question_date()` is written once in 3.4 and called by 3.9.
- `pipeline_log` is written once per ask, only in Story 3.9. Epic 4 reads it. `conversations`/`messages` and their RLS are created only in 3.13, which backfills `message_id`. Timings use a fixed 15-key set plus `time_to_first_status_ms`, monotonic and server-side.
- `B_thr` = V3 plus a score-threshold gate, tuned on Dev only (Epic 4). `B_prompt` = V3 plus an abstain prompt with a per-part `insufficient` flag. Epic 3 builds them as stubs/placeholders (`tuned=false`).
- Selection and the week-4 checkpoint run on `work/` fixtures (fulltext cache, `dev.json`, `FixtureSearchIndex`) until the Story 2.4 seed lands. BM25 defaults to k1=1.2, b=0.75, with the `bm25s` acceptance criterion pre-registered. The single `sparse_bm25` vector has no Qdrant modifier: document weights are client-computed saturated TF with length normalization, and the query vector is unique term ids weighted by Lucene IDF computed from Supabase ready-chunk statistics (N, df) of the searched collection (changed 2026-11-04 because Qdrant's IDF counts deleted point versions). Term ids come from the append-only `vocab` table; ingest and query share one `tokenize()`.

## UX & Interaction Patterns

- Three trust variants, rendered icon plus backend text verbatim: ✅ "Đủ căn cứ", ⚠️ "Một phần", ❌ "Không đủ căn cứ". The label is an `<h2>` inside `<article aria-labelledby>`, with the glyph `aria-hidden`. A "?" control (44×44) opens a focus-trapped help dialog.
- The gap block is neutral, dashed, never red or collapsible, with heading "Chưa tìm thấy căn cứ" and lead "Nên hỏi:". Backend text is rendered verbatim with no invented numbers. Exception claims (`kind=exception`) get a callout and never answer a Part.
- Two-phase progress: "Đang tra cứu" then "Đang kiểm tra căn cứ", driven by status codes. The retrieved Article titles show before the check.
- Citation chips (accessible name "<citation>. Mở nguồn."): at 1280px and above they select a persistent source column; 1024–1279px opens an overlay panel; below 1024px opens a bottom sheet. All are focus-trapped, with Esc/scrim/close. The source badge shows the current status as of today, not the answer's date.
- Layout: single column below 768px with history as a left drawer; 1024px and above uses a history rail (280) plus Q&A. In Project 3 the history rail UI and replay are pre-cut; the account/privacy panel (G6) and deletion stay.
- Domain filter options come from the corpus (13 manifest values including `khac`), not hardcoded. Sample questions are registry strings, untruncated. `web/lib/sse.ts` is delivered in 3.10. All strings come from the registry (copy-lint), and untrusted text needs XSS-safe rendering.

## Cross-Story Dependencies

- Chain: 3.1 → 3.2 → 3.3 → 3.4 → 3.5 → 3.6 → 3.7 → 3.8 → 3.9 → 3.10 → 3.11 → 3.12 → 3.14; 3.13 depends on 3.9, 1.7 and 1.6, and 3.14 depends on 3.12 and 3.13. 3.1 and 3.2 are never cut.
- Inputs from other epics: Epic 1 (auth, contract generation, design tokens, 1.3/1.4/1.6/1.7), Epic 2 (embedder port and `models.yaml` 2.2a/2.2b, `effective_status_at` 2.5, seed 2.4, citation/PDF sources 2.6a/2.6b, corpus fingerprint 2.9a).
- Epic 4 consumes this epic's endpoint, `pipeline_log`, presets, `config_hash`, `stop_after`, `eval_mode` hook, grounding verdicts and scorer. It adds the real stage cache, eval_mode, B_thr/B_prompt tuning and per-arm latency. Epic 5 later replaces the minimal history handling with V4 and adds the pre-cut version features.
- Any `contracts.py` change must regenerate `openapi.json` and `api-types.ts` in the same PR.
- Story 3.3 owns the grammar test file, and 3.9 extends it rather than creating a second.
