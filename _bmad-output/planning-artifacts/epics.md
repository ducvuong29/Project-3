---
status: final
stepsCompleted: [1, 2, 3, 4]
inputDocuments:
  - _bmad-output/planning-artifacts/prds/prd-RAG-2026-10-14/prd.md
  - _bmad-output/planning-artifacts/prds/prd-RAG-2026-10-14/addendum.md
  - _bmad-output/planning-artifacts/architecture/architecture-RAG-2026-10-16/ARCHITECTURE-SPINE.md
  - _bmad-output/planning-artifacts/ux-designs/ux-RAG-2026-10-19/DESIGN.md
  - _bmad-output/planning-artifacts/ux-designs/ux-RAG-2026-10-19/EXPERIENCE.md
  - _bmad-output/planning-artifacts/project-compass.md
---

# Vietnamese Legal RAG with Trust Labels - Epic Breakdown

## Overview

This document provides the complete epic and story breakdown for Vietnamese Legal RAG with Trust Labels, decomposing the requirements from the PRD, UX Design if it exists, and Architecture requirements into implementable stories.

## Requirements Inventory

### Functional Requirements

FR-1: Operator seeds the Corpus — every Document in `work/corpus/manifest.csv` is indexed through the same ingest path as an Admin upload, with the metadata read from the manifest; entries on the known-exceptions list (BLDS 2005: 775/777 Articles) record their reason; the Article count per indexed Document matches the Operator-verified count (kept in a recorded expectations artifact the ingest verify stage reads) or the difference is listed; re-ingesting an unchanged file creates no new Chunks.

FR-2: Legal-structure chunking — Documents are split along Part/Chapter/Section/Article/Clause; every Chunk maps to at least one `(law_id, article_id)`; long Articles are split by Clause and tiny Clauses merged; only intentionally merged tiny Articles may span more than one Article, and every such merge is recorded; each Chunk carries its hierarchy breadcrumb; one code path for retrieval, generation and the Grounding Check.

FR-3: Corpus is changed only by Admins and frozen by version for evaluation — only the upload (FR-6) and delete (FR-9) Admin endpoints change Documents/Chunks; a corpus version is a Qdrant snapshot + a git tag of the manifest (or SHA-256 freeze manifest) + a name; the snapshot file is also stored in Supabase Storage; fallback rebuild from Supabase is accepted only on fingerprint match; an eval run records the corpus version and fails on fingerprint mismatch; after a version is frozen, Admins may keep uploading, and evaluation runs against the named version only; the eval corpus is all 49 manifest Documents.

FR-4: Repealed law is never cited as current — 0 Citations point to a Document not in force on the question date (FR-37), unless FR-18 selected it with a Version Note (SM-6).

FR-5: Sign-in, roles and route access — Supabase Auth email + password; `profiles.role` is `user` (self sign-up), `editor` or `admin` (granted by an Admin), carried as a JWT claim; `/v1/ask` and the conversation routes require any signed-in role (anonymous rejected with a sign-in prompt); upload and delete require the admin/editor role (automated test covers anonymous, signed-in user, editor and admin callers); `/v1/domains` and `/v1/articles/{chunk_id}` stay public; every Document records the Admin/Editor who uploaded it and when; every deletion is logged with the Admin/Editor and the time.

FR-6: Upload a text PDF with mandatory metadata — an Admin/Editor uploads a text-layer PDF up to 50 MB (a file over 50 MB is rejected before processing with a message stating the limit) with mandatory title (tên văn bản), document number, effective date, domain, document type (loại văn bản) and issue date (ngày ban hành) — OD-1: the schema and contract carry the two new columns; optional expiry date (must be after the effective date), `replaced_by` (refused without an expiry date), and two test questions (câu kiểm thử) run automatically after ingest to feed the per-document search-check badge (`doc_search_checks`); a duplicate document number prompts "Thay thế văn bản cũ?" — if confirmed, the new Document replaces the old one only after the new one has been processed successfully (a failed replacement leaves the old Document untouched); if declined, nothing changes; PDFs with a text layer on fewer than 90% of non-blank pages are rejected with an explanation; an accepted PDF's unindexed pages are listed on the Documents page, and when an answer drawing on that Document ends in a Gap Statement it adds "N trang của tài liệu này chưa được lập chỉ mục"; duplicate content hash is not stored again (existing Document shown); a storage-full upload is rejected with a "system full" message; a failed upload leaves no Document, file, Chunks or index points behind; progress is shown to a final ready/failed state. Out of scope (for now): URL links, pasted text, DOCX/DOC, MD and TXT.

FR-8: Effective Status computed from Admin-entered dates — the Admin/Editor enters the effective and expiry dates and `replaced_by`, never the status; the system never infers on its own that a law has ended; status is computed for a question date: *not yet in force* (effective date later than question date), *repealed/replaced* (expiry date earlier than question date), otherwise *in force*; the expiry date is the last day in force, inclusive; a Citation shows the Document's number and effective date; no stored status and no *unverified* state.

FR-9: Manage Documents (list and delete) — an Admin/Editor lists Documents and deletes them; deletion removes the file, Chunks and index points (except frozen-version members, which are tombstoned — AD-10 overrides here); the Document never appears in new retrieval or new Citations; past answers keep their text and Trust Summary; a Citation to a deleted Document is shown as "Tài liệu đã bị xóa" and cannot be opened.

FR-10: Ask a Question with progressive feedback — a signed-in User asks free-text Vietnamese Questions; a guest who taps a sample question or the composer signs in and returns to the exact question prefilled, not auto-sent; the guest home still shows the product name, "Dữ liệu pháp luật cập nhật đến…", sample questions and the label legend; the UI streams status steps ("Đang tra cứu" → "Đang soạn câu trả lời"; exact strings per UX-DR6/UX-DR14) and the retrieved Articles; answer text appears only after generation, deterministic Citation resolution and composition (no Claim without a resolvable Citation is ever visible; the Grounding Check is not on this path, 2026-11-21); every Question Part receives Grounded Claims with Citations or a Gap Statement; non-Vietnamese Questions get a Vietnamese "only Vietnamese" reply with no retrieval and no Answer Status; Vietnamese without diacritics is accepted, and its retrieval quality is reported on the Dev Set.

FR-11: Split the Question into parts — the Question is split into one or more Question Parts before answering, and every Claim is attributed to one Part; the split and attribution are logged; split quality is measured on multi-part Dev questions and Claim-to-Part attribution accuracy on a small seeded gold sample (SM-10); on split failure the whole Question is one Part, logged.

FR-12: Retrieve the right Articles — Recall@5 per Article meets SM-4 (≥ 0.80, and above V0) on answerable Dev questions; Recall@5 counts distinct gold Articles found; scoring unit is `(law_id, article_id)` (a gold Article counts if any top-5 Chunk overlaps it), never page overlap; the file-plus-page mode is kept only as a secondary diagnostic and never reported as Recall@k.

FR-13: Follow Cross-references within a Document — when a retrieved Article cross-references another Article of the same Document, that Article is also retrieved for generation; expansion is one hop and is logged; verified on Dev questions whose gold answer needs the referenced Article. Out of scope (Project 3): cross-references to another law ("Điều X của Luật Y").

FR-31: Filter by domain — the User can narrow the search to one domain, default "Tất cả"; the filter offers the Corpus domains plus "Tất cả"; the restriction is applied in the search index, not after retrieval; when a domain is chosen a Gap Statement says the search was limited to that domain; a filter can hide a relevant Document and so raise the false-gap rate (SM-11); evaluation runs use "Tất cả" unless stated otherwise.

FR-14: Inline Citation per Grounded Claim — every sentence stating a legal rule has at least one Citation immediately after it (checked from the Claim log: every rule Claim has at least one support-chunk Citation in `pipeline_log`; citation recall is also reported); the displayed Citation is the generator's own reference, kept only if it resolves deterministically — the Chunk was retrieved and its Document is in force at `question_date` (no Grounding Check result replaces or supplies a Citation; a Claim with no resolvable Citation is not shown and its Question Part falls back to a Gap Statement; changed 2026-11-21); Citation precision (SM-5, ≥ 90%) is measured on the displayed Citation; opening a Citation shows the cited Article's text with the relevant Clause highlighted. Validates SM-1 (unsupported-claim rate ≤ 5% of displayed Claims, graded blind per Claim) and SM-5.

FR-15: State exceptions — when a supporting Article contains an exception or condition relevant to the Question, the answer states it; exception omission is measured on Dev comparison questions (SM-7); every answer carries the persistent 3-point reminder (1. check important decisions with a lawyer or the competent authority; 2. corpus texts are as issued, not consolidated, so later amendments may not be reflected; 3. the product explains the law and does not assess the User's own contracts or agreements).

FR-16: Offline Grounding Check (evaluation and monitoring; rewritten 2026-11-21) — the Grounding Check is not on the answer path: it runs only in evaluation (`grounding=observe` for V5a, `grounding=shadow` for V6_shadow, eval-only) and on sampled traffic, and never removes a Claim, changes a Citation or Answer Status, or causes a refusal; the checker model comes from a different model family than the generator; each Claim's verdict, Part attribution and supporting Chunk IDs are logged; an outage of the check does not affect answers (`grounding_unavailable` can occur only in an evaluation run that asks for a check, never in `prod`); V5b (`grounding=enforce`) stays as an eval-only ablation. Supports SM-1 only as a diagnostic.

FR-17: Answer Status and Trust Summary — the Answer Status is computed from deterministic facts only, never from the Grounding Check (rewritten 2026-11-21); a Question Part is answered iff at least one `answer` Claim is attributed to it; "the law leaves this open" is reachable only through a cited provision. **Fully grounded** (✅ Đủ căn cứ): the model did not abstain, every Question Part has at least one `answer` Claim, and every shown Citation resolves to a retrieved Chunk in force at `question_date`. **Partially grounded** (⚠️ Một phần): at least one Question Part has a Gap Statement, and the Trust Summary names what was not found. **Refused** (❌ Không đủ căn cứ): the model abstained for every part, or retrieval returned nothing; if retrieval returns no candidate the answer is Refused without calling the generator; the answer says so and, where possible, suggests where to ask (e.g. the court). A single-part Question is Fully grounded or Refused (no "Claim dropped" status). The UI states what ✅ does not mean: "✅ nghĩa là tìm thấy văn bản được trích dẫn; không bảo đảm kết luận pháp lý đúng cho trường hợp của bạn" (exact wording for UX). No per-Claim trust badge. Gap Statement wording: "Không tìm thấy quy định trong các văn bản đã tra cứu" (never "the law has no provision"). Practical suggestions never lower the label. No percentage or numeric confidence is shown. Measured by SM-2, SM-C1, SM-11 and SM-8.

FR-18: Choose the law version (explicit signals only in Project 3) — with no time signal, only Documents in force on the question date may be cited and the search index excludes the others; an explicit signal (stated year or old-law name) admits the matching repealed version as historical context with a Version Note and a suggested follow-up about current law; **the question date decides which version is *current*; it never switches text signals off, so an explicit signal is honored whether or not a `question_date` was supplied** (changed 2026-10-18: the earlier rule made every dated eval item unable to test old-law questions); signal detection is rule-based (law names, years, document numbers from the manifest), scorable at `stop_after=retrieve`; a clarifying question is asked only when versions differ on the point asked and the signal is ambiguous (designed — the pipeline ends with the terminal `clarify` event; UX-DR23 renders the neutral clarification turn); a *not yet in force* Document is never presented as current — when cited, its Citation carries a note that it takes effect on its effective date, and the provision currently in force is preferred when one exists; event-date inference is out of scope (thesis phase). Synced 2026-10-20 (OD-7): PRD §13 and compass §12 now carry the same rule.

FR-19: Follow-up questions (minimal in Project 3) — the client sends the last 3 turns or the server reads the stored conversation (semantics to fix in contract — see open items); history is persisted server-side but display-only (never a source for the Grounding Check); retrieval uses the current Question concatenated with the previous User Questions from the last 3 turns; a follow-up to a Refused answer is treated as a new Question. V4 query rewrite and hardened follow-ups are thesis-phase; Project 3 ships only this minimal handling. Follow-up quality is reported on `new_everyday_followup` once V4 exists (thesis phase).

FR-20: Conversation history (server-side, per-user) — conversations and messages are stored in Supabase scoped by `user_id` (not in the browser); every user Question and answer message stores the Answer Status label, the displayed Citations and `corpus_as_of` (definition: the corpus build date of the answering snapshot — see open items); opening an old conversation displays the stored answer and never re-runs retrieval/generation (shows "Trả lời ngày … · dữ liệu đến …" and a "Hỏi lại với dữ liệu mới" button that starts a new Question); a User can delete one conversation or all history (self-service account deletion is cut, owner 2026-11-13), and deletion removes or anonymizes the matching `pipeline_log` rows; RLS is enabled on every table with per-user policies on `conversations`/`messages` (`auth.uid() = user_id`) and deny-by-default elsewhere; the Storage bucket stays private with signed URLs; an isolation test proves user A cannot read/list/delete user B's data; there is no Admin screen for reading conversations. Account deletion (OD-5) was cut from Project 3 on 2026-11-13: no route, no service-role auth call.

FR-21: Responsive web app — UJ-1 completes on a 320 px reflow floor / 360 px design-target phone screen and on desktop (regression widths and 200% zoom per UX-DR8); UJ-2 (Admin) completes on desktop; all UI text is in Vietnamese (exact strings per UX-DR14: backend-owned answer copy in `api/rag/messages_vi.py`, UI-owned chrome copy in a web strings module).

FR-22: Explain the Trust Summary — a short explanation of ✅/⚠️/❌ is reachable from every Trust Summary in one tap; it makes clear ✅ means "every statement is backed by a cited provision", not "legally correct for your case" (help copy in UX-DR4).

FR-23: Degraded mode when reranking is unavailable — the answer proceeds without reranking, the answer record is marked *degraded* (appears in the run record), and the Grounding Check still applies in full.

FR-23a: Data notice — before the first Question the User is told plainly that questions are processed by third-party model APIs outside Vietnam and are logged for evaluation, and that questions should not contain other people's personal data.

FR-24: Run the pipeline for evaluation — the Operator runs any Question through the exact `/v1/ask` endpoint the UI calls, with the same Rung config, against a named corpus version, at a chosen Rung or Baseline Arm preset; each run returns a structured record (answer, Question Parts, Claims with verdicts and Part attribution, Answer Status, Citations, retrieved Chunks, config, code commit, corpus version, question date, degraded flag, per-stage timings and token counts); there is no separate eval path; a debug flag adds retrieved chunk IDs with `(law_id, article_id)` (data only, never changes the pipeline); eval-only `stop_after` and the stage cache cut or reuse work without changing pipeline logic.

FR-25: Eval Mode for true/false and multiple-choice — for the 248 ALQAC true/false and multiple-choice items, Eval Mode injects the options into the Question (`EvalMode{options[]}` defined in `contracts.py`) and returns the chosen option in a structured field (`final.eval.choice`); it is a request parameter on the same endpoint and changes only input framing and the output field (same code path as Users).

FR-26: Log every run — each run stores its Rung, full config (models, prompts, temperature 0), code commit, corpus version, run date, tier and per-question results (each with its `question_date`), with per-stage timings, token counts, cache hits and `cost_usd`.

FR-27: Compute metrics with tiered grading — scripts compute: Recall@k and MRR per `(law_id, article_id)` on answerable questions only, by question type, per retrieval stage, with Wilson CIs; exact match on true/false and multiple-choice; the 3×3 refusal confusion matrix; key-fact answer correctness by scripted match (NFC-normalized text, numbers, terms) on self-written items and the 214 ALQAC free-text Civil–Family items whose `key_facts` are split (human check where script and AI judge disagree); Citation correctness (the cited Chunk contains the text that supports the Claim): a script checks that the cited Article is a gold Article, and the AI judge (calibrated by the author's sample) judges sampled Citations at Clause level; Effective-status correctness (SM-6) by script over the Citation log using Document dates (never `role`); the full metric set incl. SM-7 (exception omission), SM-8 (accuracy per status bucket), SM-9 (ablation deltas), SM-10 (split/attribution), SM-11 (false gap), SM-12 (claim recall), SM-C2 (⚠️ share), SM-C3 (answer length/Claim count); free-text grading is tiered (token overlap for short near-verbatim answers — about 98% of ALQAC gold answers are verbatim law text; an LLM judge from a third model family for long answers); RAGAS only at milestones, using a model different from the Grounding Check model; reporting rules: proportions get Wilson 95% CIs, differences are paired (McNemar/bootstrap, resampled by question, by Article cluster for retrieval) with 95% CIs, a zero-event result is reported as "0/N, upper bound ≈ 3/N (rule of three)", per-stratum results are descriptive.

FR-28: Grading by an AI judge, calibrated by the author (changed 2026-10-30; before that, two humans plus an AI judge) — the AI judge (third model family, different from the generator and the Grounding Check; may be a Claude model if the Grounding Check is not Claude; model id and rubric hash logged per verdict) grades a seeded, Answer-Status-stratified sample of ≈ 400 Claims against the source Article text, blind to the Rung and the Grounding Check verdict; the author (Vượng) grades a blind calibration sample of 50–100 Claims (floor 50, target 100) drawn from the same sample with the same published seed, blind to the judge's labels; there is no second human grader (OQ2 closed); human–AI Cohen's kappa (percent and kappa, n, CI, split into false-pass and false-fail) is computed before any disagreement is looked at, plus human–Grounding Check agreement; the registered trust threshold is kappa ≥ 0.6 `[ASSUMPTION; owner to confirm]`; SM-1 ≤ 5% is claimed only with ≈ 400 AI-graded Claims, a calibration sample of ≥ 100 Claims and the threshold met, otherwise it is reported with its CI; results are labelled "AI-judged, human-calibrated on n Claims" and are never called hand grading; the grading tool `eval/grading/` (sample.py, agreement.py) draws the sample and the calibration sample, writes blind per-Claim files (the blind file schema excludes rung and verdict) and reads grades back.

FR-29: Protect the Test Set — the Test Set runs exactly once at the end of Project 3 on corpus v1, retrieval included (no Test retrieval run before it) — "once" means once per confirmatory experiment/corpus version; the thesis-phase run on corpus v2 retrieves over the full question pool including the Project 3 Test side (retrieval-only, no LLM — owner decision 2026-10-21) and is reported as a separate experiment; all tuning uses the Dev Set; the Dev/Test boundary and targets are frozen with a git tag and a matching SHA-256 manifest before the first Test run.

FR-30: Split and freeze the evaluation sets — the split is by Article cluster (shared gold Articles, near-duplicates at token Jaccard ≥ 0.85, repeated topics; paraphrases, follow-up turns and version pairs inherit their source's side), deterministic with recorded seed, script hash and `split_manifest.json` with SHA-256; a verification script fails if any gold Article, cluster or near-duplicate pair appears on both sides, or if a smoke question is outside Dev; version Questions are kept as their own stratum; the item lists are frozen by hash (covering each item's `question_date`) before the first V5 run, and every later removal is logged with its reason and timestamp; ViLegalExpert (a Civil–Family sample) may be used only for retrieval evaluation after three checks: license compatibility, overlap with the Dev/Test Sets, and gold quality; release policy: publish self-written questions, scripts and ID mappings only — ALQAC questions are never republished (not even paraphrased), and third-party sets are referenced by ID with a script to rebuild them; the paraphrase set (target ≈ 60, frozen 58 whole set / 32 in the Civil–Family slice, self-written sources only) is the first cut when late; drafts enter a tier only after human review (166 `pending` + 7 `needs_human` items await review).

FR-32: One data contract; the backend decides what is shown — the frontend renders streamed events only and never alters answer content, labels or Citations; the contract is defined once as Pydantic models, exposed as OpenAPI, with TypeScript types generated from it (never hand-written); every answer carries its Rung config, code commit, corpus version and question date, all logged.

FR-33: Four evaluation tiers — smoke (24 Dev questions drawn from the Civil–Family slice of the Dev side, frozen id list, stratified; runs on every change; retrieval-only free, LLM smoke only when generation/grounding/prompt code changes), dev (527 Dev questions; LLM stages on the 231 Civil–Family items plus the 27 Dev unanswerable items outside the slice — SM-2), retrieval gate (full Dev side, retrieval-only, on every change), test (1,039 questions, once, retrieval included; LLM stages on the 441 Civil–Family items plus the 39 Test unanswerable items outside the slice — SM-2).

FR-34: Cost-controlled eval runner — stage cache keyed by (stage, prefix config hash, question id, corpus fingerprint, resolved question date from retrieve on), honored only for evaluation and off for the product and for latency runs; `stop_after=retrieve` makes retrieval-only runs cost no LLM call (cached split); cadence per addendum §E4 (retrieval-only every change; LLM smoke on generation/grounding/prompt changes; full Dev ladder at milestones; RAGAS at milestones; Test once); V5b replays V5a drafts and verdicts (no new model call), and V6_shadow replays V6 drafts through the stage cache (one checker pass); DeepSeek runs scheduled off-peak; batch APIs only for judge and RAGAS; every run records its tier, cache hits and `cost_usd`; budget ≈ 27–33 USD optimized / ≈ 60–75 unoptimized (addendum §E5).

FR-35: Structured-output robustness — every structured model output (Question Parts, draft Claims, Grounding Check verdicts, judge labels) is validated against its Pydantic model and retried once; parse failures are logged separately (stage, model, retry outcome) and reported as a rate per run; a parse failure is never counted as a verdict — after the retry the item takes the error/fallback path and is listed apart from the SM-1/SM-2/SM-C1 counts.

FR-36: Question taxonomy and gold format — every item carries `id`, `question`, `source` (`alqac` | `self_written`), `author`, `created`, `review_status` (`draft` | `reviewed`), `reviewed_by`, optional `question_date`, `type`, `answerability` (`answerable` | `partial` | `unanswerable`), `cluster_id`, `split`, gold evidence `(law_id, article_id[, clause])`, and for answerable items `answer` and `key_facts[]`; additional harness fields: `retrieval_expectation` (version items, addendum §E1), `depends_on_text_signal` (FR-37 exemption), `date_rationale` (FR-39 dated items). Per-type extra gold fields: partial requires `parts[{part_id, answerable, answer, key_facts, evidence}]` with at least one answerable and one unanswerable part; version requires `question_date` and `distractor_evidence`; compare/exception requires `exception_article` (and its text) for exception items; unanswerable requires one subtype of `out_of_corpus`, `near_miss`, `false_premise`, `not_legal`; follow-up requires `history` and `standalone_rewrite`; `table` is a type (15 items whole set; Project 3 measures only the baseline on `probe_table`, vision-LLM handling is thesis phase); ALQAC true/false and multiple-choice require the option key, and ALQAC free text requires `key_facts[]` (214 Civil–Family items carry them — 70 Dev / 144 Test; `alqac_0541` is excluded from SM-12 because its gold contradicts Điều 232.1 BLDS 2015, an ALQAC data error recorded as a limitation); paraphrase requires `paraphrase_of` from a self-written source. `schema.py` enforces the format and rejects draft-status items from any tier.

FR-37: Question date and Effective Status relative to it — every frozen evaluation question carries an explicit `question_date` (default 2025-06-01; the freeze check rejects items without one); `/v1/ask` accepts an optional `question_date` honored only in eval mode (`X-Eval-Key` or admin JWT) and logged; a real User's Question always uses today's date (Asia/Ho_Chi_Minh); the search index filters by the question date (effective date ≤ question date, no expiry or expiry ≥ question date); the manifest `role` is informational only; a date-check script fails if a gold Document is not in force on the item's `question_date`, or if a `distractor_evidence` Document is in force; exception: items marked `depends_on_text_signal` (explicit old-law questions) may have a repealed gold Document, and their key facts must then include the Version Note facts (expiry date and successor).

FR-38: Cheap refusal baselines B-thr and B-prompt — both are presets of the one pipeline, run through the same endpoint, eval-only and never `prod` (`prod` is V6); B-thr (V3 + gate on the top reranked score): below the tuned threshold the answer is Refused — no Claim and a Gap Statement per Question Part — without calling the generator, otherwise it is answered as V3; the threshold is tuned on the Dev Set only (maximizes the F1 of refusal, Dev unanswerable = positive class, partial-gold excluded) and frozen with the Dev/Test boundary (ties → lowest threshold and the structured per-part insufficiency field are AD-19 implementation details); B-prompt (V3 + an abstention instruction saying "không tìm thấy trong các văn bản đã tra cứu", grounding off, structured per-part insufficiency field); pre-registered paired comparisons (changed 2026-11-21, D8) V6 vs B-prompt, V6 vs B-thr, V6 vs V5b, V5b vs V5a and the ladder pairs V0 → V3 → V6 each against B0, on SM-1, SM-2, SM-C1, SM-11 and SM-12 with paired bootstrap 95% CIs (Dev for tuning, Test once; before 2026-11-21 the pairs were V5b vs B-thr and V5b vs B-prompt); the report states the outcome whichever way it goes.

FR-39: Legal reference date and the two evaluation scopes — the evaluation set and eval corpus describe the law as of 2025-06-01; every frozen item carries an explicit `question_date` (default 2025-06-01; exceptions with a written `date_rationale`); two distinct dates are kept apart: the evaluation reference date 2025-06-01 (PRD) and the UI/demo corpus data date (EXPERIENCE placeholder 01/10/2026 — the UI always renders the backend-supplied corpus build date; OD-2: the owner finalizes the demo date in ~2–3 weeks after a first UI review); when a cited Document has a later amendment or successor recorded in the manifest, the answer shows that fact as a notice; a live corpus updated to today's law is a separate demo task and never changes the frozen evaluation set; retrieval-only evaluation runs on every question of every domain; LLM evaluation (generation, grounding, judges) runs on the Civil–Family slice (`dan_su`, `hon_nhan_gia_dinh`), which must hold about 20–30 Test items each for unanswerable, partial, exception and version, and enough answerable items for about 400 AI-graded Claims (SM-1); scoped exception (OD-3): the unanswerable items of all domains (Dev 27 / Test 39) also run, so SM-2 is computed on all 63 Test items; if an LLM metric is uninformative on this slice, other-domain items may be added only with the change logged; every manifest date used by the date filter is checked against an official source or flagged `unofficial`.

### NonFunctional Requirements

NFR-1: Access control — asking Questions and every conversation route require a signed-in User (any role); only Admins and Editors can write to the Corpus; enforced in the backend (JWT and role check — automated caller matrix over anonymous/user/editor/admin) and again at the database layer (RLS on every table, per-user policies on the history tables, deny-by-default elsewhere — verified by a per-table policy test) and the storage layer (private bucket, signed URLs, service-role key server-side); the API's service-role key mediates access and never reaches the web app; `/v1/domains` and `/v1/articles/{chunk_id}` stay public.

NFR-2: Responsiveness and latency — the first visible response (a status step) appears in < 3 s; the full verified answer appears in ≤ 20 s p50 on the Dev Set, on the deployed backend (initial assumption; p50/p95 measured at the week-4 checkpoint with the stage cache off, then targets set and the assumption replaced); failed and degraded requests are counted and left out of the percentiles; per-stage timing keys logged (segmentation, query embedding, Qdrant search, rerank, generation TTFT and total, Grounding Check, end-to-end); p50 and p95 reported over ≥ 30 sequential requests (owner 2026-11-03: reduced from 100); Cloud Run cold start measured separately and excluded; one structured Grounding Check call per answer where possible.

NFR-3: Cost — the product runs on free tiers (Vercel Hobby, Cloud Run free tier with a billing account, Supabase, Qdrant Cloud) plus pay-per-use model APIs; the model API budget for Project 3 is about 20–30 USD (binding); the optimized evaluation plan is ≈ 27–33 USD (≈ 60–75 unoptimized, incl. 25% reserve; addendum §E5 row-D has an open 100-vs-40-run basis with alternative totals ≈ 24.0/51.8 + reserve) — a per-tier cost report with an over-budget flag aggregates `cost_usd`; batch evaluation runs off-peak where pricing allows.

NFR-4: Storage and index capacity — measured 4,647 Articles on the 47-file corpus (re-measure on the 49-Document corpus at the week-6 checkpoint); Chunk text and embeddings in Supabase (500 MB limit), Qdrant Cloud free tier (1 GB RAM, 4 GB disk) holds only the search index; estimated ~25–35 MB dense vectors at 1024 dims, and the 3072-dimension bake-off variant is about three times that and should still fit; only one experiment collection/table kept at a time.

NFR-5: Reproducibility — every reported number can be regenerated from its logged run record, including its code commit and corpus version; a reproduce check asserts the provenance fields are non-null and reruns from `eval_runs`/`pipeline_log` (cached-stage outputs are the outputs of record, since DeepSeek is not strictly deterministic at temperature 0).

NFR-6: Model portability — every model provider sits behind an adapter port (generator, checker, embedder, reranker in `api/adapters/`), so models can be swapped by configuration alone; a CI check ensures no provider SDK is imported outside `api/adapters/`.

NFR-7: Demo availability — before every demo: wake Supabase and the Qdrant cluster and run a pass/fail readiness checklist (`scripts/wake_services.py` + `GET /healthz` + one end-to-end ask + `sync_check`, with exit codes and T-24 h/T-0 evidence), set Cloud Run min-instances=1 for the demo window; a recorded demo and a local snapshot are kept as fallbacks; the demo is rehearsed 24 h before.

NFR-8: Rebuildable index — the Qdrant index can be rebuilt from Supabase at any time without re-embedding; a rebuild script and a sync-check script are required; after a rebuild the sync check reports no difference between Supabase Chunks and index points (equality over ids, payload and counts); a `test__`-prefix CI rebuild proves rebuild-without-re-embedding (embedder stubbed to fail); all search goes through one `SearchIndex` interface (pgvector fallback, enforced by an import-boundary test).

### Success Metrics (PRD §11)

Targets are pre-specified, not pre-registered: Dev targets may be revised once after V0 (logged as "revised after seeing V0"); claims are made on the Test Set under targets frozen by git tag and a matching SHA-256 manifest before the first Test run (FR-29). Every primary metric is reported as k/n with a Wilson or bootstrap 95% CI; zero events as "0/N, upper bound ≈ 3/N"; per-stratum results are descriptive.

| Metric | Definition (short) | Target | Realized by |
|---|---|---|---|
| SM-1 Unsupported-claim rate | displayed Claims (of V6, the production preset) graded unsupported/contradicted against the source Article, per Claim, blind; decision rules D9 fixed 2026-11-21 (< ~5%: no checker; > ~15% and uncaught: improve generator/prompt; async advisory checker only if it catches ≥ 60% of human-marked wrong Claims with < 10% false flags; judge kappa ≥ 0.6 vs the owner's blind labels or the ~400 AI-graded Claims are unused) | ≤ 5%, claimed only with ≈ 400 AI-graded Claims, a human calibration sample of ≥ 100 Claims and the kappa threshold met (else reported with its CI) | FR-14, FR-16, FR-28 |
| SM-2 Correct refusal | gold unanswerable & status refused / gold unanswerable (⚠️ on unanswerable = leakage; full 3×3 matrix reported) | descriptive, V6 (and V5a/V5b ablation) vs V3/B0/B-thr/B-prompt; development aim ≥ 85%; scope: all 63 Test unanswerable items (CI ≈ ±9) — OD-3 resolved as a scoped FR-39 exception | FR-17, FR-38 |
| SM-4 Recall@5 per Article | distinct gold Articles covered by top-5 Chunks / gold Articles, answerable only | ≥ 0.80 and above V0 | FR-12 |
| SM-5 Citation precision | Citations graded correct at Clause level (cited Chunk contains the supporting text) / graded Citations; citation recall also reported | ≥ 90% | FR-14 |
| SM-6 Out-of-force Citations | Citations to a Document not in force at the logged `question_date` with no Version Note / all Citations; computed from dates, never `role`; plus version-stratum check | 0, reported "0/N, upper bound ≈ 3/N" | FR-4, FR-18, FR-27, FR-37 |
| SM-7 Exception omission | exception items whose displayed Claims neither cite `exception_article` nor cover its key fact / exception items answered | reported, no target in Project 3 | FR-13, FR-15, FR-27 |
| SM-8 Answer accuracy | key-fact-based correctness overall and per Answer Status bucket | reported only | FR-17, FR-27 |
| SM-9 Ablation delta | paired differences between the reported comparison points (chain V0, V3, V6, with the V5a/V5b ablation) and against B0, with each point's cost (latency, tokens, complexity); B1 as a descriptive case study | reported with paired bootstrap 95% CIs | FR-27, FR-33, UJ-3 eval report |
| SM-10 Split/attribution | gold parts matched by exactly one system Part; Claims placed on the right Part (seeded sample ≈ 50 answers) | reported | FR-11 |
| SM-11 False gap rate | answerable parts receiving a Gap Statement / answerable parts (`claim_dropped` reported separately; filter-on included) | reported | FR-17, FR-31 |
| SM-12 Claim recall | gold `key_facts` covered by displayed Claims / key facts, at V6, and in the ablation at V5a (drafts) and at V5b (answers) — shows the cost of deletion | reported for V6 and before and after V5b | FR-27, FR-38 |
| SM-C1 False refusal | gold answerable & refused / gold answerable | ≤ 10% (cap, do not optimize) | FR-17, FR-38 |
| SM-C2 ⚠️ share | answers with status partial / all answers | monitored | FR-17, FR-27 |
| SM-C3 Length & Claims | answer length and Claim count, monitored together with SM-12 | monitored | FR-27 |

Computation and sample-size rules (formulas in addendum §E2): gold `answerability` crosses system Answer Status in the 3×3 matrix; SM-2 and SM-C1 are rows of that matrix; SM-1 and SM-5 come from the blind grading file; parse failures (FR-35) are outside every numerator and listed apart.

### Ablation Ladder and Baseline Arms (PRD §4)

The ladder is cumulative; each Rung adds one component to the previous Rung; differences are reported as paired comparisons on the same questions (McNemar or bootstrap, 95% CIs). The domain filter stays "Tất cả" in every Rung and Baseline Arm run. Production features switch on at the earliest Rung where they can run and stay on from there (FR-11/FR-15 from V0; FR-13/FR-18 from V3; B0 has FR-11/FR-15 only), so V5a/V5b measure the Grounding Check alone.

**Reporting protocol (owner decision 2026-10-30):** four comparison points are reported on the Test Set — **B0, V0, V3, V5** (V5a and V5b); **updated 2026-11-21 (`sprint-change-proposal-2026-11-21.md`): the points are B0, V0, V3 and V6, and V5a/V5b is the ablation of claim removal**. **V1a, V1b and V2 are removed** (second reduction, same day), together with `V2_syl`, `V1a_nofeat` and B2; V3 carries per-Article chunks with breadcrumb, hybrid BM25 + RRF and rerank; presets 17 → 11; Test configurations 13 → 7; the seed builds two chunk sets (`fixed`, `article_bc`). **2026-11-21:** presets 11 → 13 (`V6`, `V6_shadow`; `V6_v4` is added as a thesis-phase preset, total 14); Test configurations 7 → 9 (adds V6 and V6_shadow).

| Rung/Arm | Adds | Phase |
|---|---|---|
| B0 | closed-book: no retrieval (shows model memory) | Project 3 |
| V0 | fixed-size chunks, vector search only | Project 3 (never cut) |
| V3 | one Chunk per Article with hierarchy breadcrumb (long split by Clause, tiny merged); hybrid Qdrant: dense + one BM25 sparse vector (`sparse_bm25`), RRF fusion, underthesea word segmentation on the sparse leg; rerank API. Replaces V1a, V1b and V2 (removed 2026-10-30); the report states that the gain over V0 is not attributed to single components | Project 3 (reported comparison point: advanced retrieval) |
| V4 | query rewrite incl. follow-ups | Thesis phase |
| V6 = prod | V3 + abstention prompt + deterministic Citation resolution, `grounding=off` (decision 2026-11-21) | Project 3 (reported comparison point; never cut) |
| V6_shadow | V6 + `grounding=shadow`: checker verdicts logged, nothing changed; same drafts as V6 (eval-only) | Project 3 |
| V5a | (ablation) Grounding Check observing only (nothing removed) | Project 3 (never cut) |
| V5b | (ablation) Claim removal, Gap Statements, Answer Status, refusal; no longer prod | Project 3 (never cut) |
| B1 | commercial system, manual case study (≈ 20–30 questions asked by hand, screenshot + date recorded per answer, descriptive, outside primary metrics) | Project 3 |
| B_thr | V3 + refusal gate on the top reranked score (FR-38) | Project 3 |
| B_prompt | V3 + abstention prompt, grounding off (FR-38) | Project 3 |

Fixed comparison pairs (no other pair is tested on the Test Set; changed 2026-10-30; changed again 2026-11-21, D8): V6 vs B_prompt, V6 vs B_thr, V6 vs V5b, V5b vs V5a, the ladder pairs V0 → V3 → V6, and each of V0, V3 and V6 against B0; checker vs human labels is a diagnostic, not a system comparison. (The 2026-10-30 pairs — adjacent points in V0, V3, V5a, V5b; V5b against B_thr and B_prompt — stay on record.) V1a, V1b and V2 no longer exist.

### Schedule Constraints and Slip Order (PRD §7)

Checkpoints (missing a checkpoint triggers the next cut immediately): week 2 — model bake-offs finished (embedding, rerank, generator, checker) and the Dev/Test re-split done; week 4 — V0 runs end-to-end on Dev, per-stage latency/tokens measured, latency targets and cost table updated; week 5 — a crude V5 (V5a + V5b) runs end-to-end on 20 Dev questions (before UI work); week 6 — hybrid retrieval (inside V3) in Qdrant with BM25 validated against `bm25s`, index size and latency recorded; week 8 — feature freeze; weeks 9–10 — grading, the Test run and writing only. Human grading and report writing run every week, not at the end.

**Never cut:** V6 (production) with the V5a/V5b ablation, and SM-1 grading; the Corpus with Citations and refusal; the Dev Set and Unanswerable Set; four comparison points (B0, V0, V3, V6; V5 until 2026-11-21, five before 2026-10-30).

**Slip order (cut first whatever matters least):** 1) V4 (already thesis-phase); 1a) the paraphrase set; 2) admin extras (replace-on-duplicate prompt, deletion UI, Documents page polish → minimal admin: sign-in + PDF upload with mandatory metadata, seed ingest by script); 3) FR-18 version switching on time signals (no repealed Document cited, SM-6 still holds); 4) FR-13 cross-reference following (per-Article Chunks keep exceptions together; SM-7 at baseline); 5) ~~FR-20 history list and old-answer replay UI~~ restored 2026-12-02 (owner decision, Story 3.15; not cut); 6) polished UI (functional UI on default shadcn components that works on a phone); 7) RAGAS and calibration volume (calibration floor 50 Claims; the AI judge still grades the whole sample; SM-1 reported with its CI, not claimed); 8) B-thr and B-prompt (built after V6; cut only after items 1–7 — then V6 is compared with V3, B0 and V5b only).

### Key User Journeys (PRD §2.3)

- **UJ-1 (Lan, citizen):** guest home (brand, data date, sample questions, legend) → sign-in with return to the exact question prefilled, not auto-sent → ask divorce questions on a phone → ✅ custody with Citation to Điều 81 → ⚠️ partial (scoped gap for court fees + "Nên hỏi:") → ✅ separate-property with an exception callout → history drawer (server-side, privacy line). Realized by FR-10..FR-18, FR-20, FR-21, FR-31 + UX-DR4..UX-DR10, UX-DR12, UX-DR14.
- **UJ-2 (Minh, admin):** sign in (editor/admin lands on E) → upload a text PDF with mandatory metadata (scanned PDF rejected with Công báo guidance; no status field — status is computed) → duplicate document number → "Thay thế văn bản cũ?" → ingest progress (4 stages) → new Document ready, the old one shows "Hết hiệu lực" → search-check badge updates → an old-law question shows a Version Note. Realized by FR-5, FR-6, FR-8, FR-9, FR-14 + UX-DR11, UX-DR15.
- **UJ-3 (Vượng, operator — no product journey):** implement V3, run the eval harness on Dev through the same endpoint the UI calls against a frozen corpus version; compare runs in one table with paired metric differences, confidence intervals and the cost of each Rung (SM-9); the run record goes into the report; the Test Set stays untouched. Realized by FR-24..FR-30, FR-33, FR-34, SM-9; the `/eval` dashboard (UX-DR18) is an optional read-only view, not the harness.

### Additional Requirements

- **Starter template:** none is named by the Architecture; the pinned stack serves as the scaffold basis for the first epic (marked `[ASSUMPTION: scaffold basis is an epics inference, not a spine statement]`) — web: Next.js 16.4.2 + TypeScript + Tailwind CSS 4.3.3 + shadcn/ui CLI 4.21.5 + openapi-typescript 7.13.0; api/eval/scripts: Python 3.12 (pinned for image/CI parity `[ASSUMPTION]`; note: the existing `work/` tooling runs on Python 3.14 — the two environments are separate), FastAPI 0.159.1 / uvicorn 0.54.0, Pydantic 2.14.1, qdrant-client 1.20.0, supabase-py 2.33.0, PyMuPDF 1.28.2 (AGPL — decide before public launch, OQ-7), underthesea 9.5.0, bm25s 0.3.13 (validation only), uv workspace of `api/` and `eval/`.
- **AD-1 One pipeline, one config:** frozen `RungConfig` (Pydantic) with layout, dense, sparse, tokenizer, fusion, rerank, rewrite, grounding (off|observe|shadow|enforce), refusal_gate, abstain_prompt, features {split_parts, exceptions_prompt, xref, version_select}, pool sizes, top_k, context_token_budget, model ids, temperature 0, prompt-set hash (plus `rrf_k` — RRF k belongs to the preset and to `config_hash`); presets in `api/config/rungs.yaml` (B0, V0, V3, V4, V5a, V5b, `V6`, `V6_shadow`, `prod` = alias of V6, `B_thr`, `B_prompt`, `V5a_v4`/`V5b_v4` — thesis-phase; 13 presets since 2026-11-21, `V6_v4` thesis-phase added → 14; was 11 — `B2`, `V1a_nofeat`, `V2_syl`, `V1a`, `V1b`, `V2` removed 2026-10-30); `/v1/ask` takes preset names only; resolved config + config_hash + git_commit + corpus_version + question_date returned in the first event and written to `pipeline_log`; a contract test fails unless `prod` has `grounding=off` and `abstain_prompt=true` (alias of V6; changed 2026-11-21); every preset has a `description`.
- **AD-2 Backend decides content:** the API sends Vietnamese answer text, gap texts, Trust Summary text + emoji and Citation display strings; `web/` may style but never create/edit/reorder/recompute; a `prod` request never emits a claim without a Citation that resolved deterministically (claims carry `verdict=unchecked`; changed 2026-11-21).
- **AD-3 Contract once in Pydantic:** all request/response/stream models in `api/rag/contracts.py`; `AskEvent` discriminated union exposed via a documentation-only OpenAPI route; `scripts/export_openapi.py` → `openapi.json` → `web/lib/api-types.ts` generated with openapi-typescript (CI fails on diff; output path and npm script to fix in the first contract story); every SSE `data:` carries `type`, `schema_version` (integer, bumped on any breaking change; start at 1, owner assigned), `request_id`, `seq` (1-based global); stream grammar `meta` → `status`/`parts` → `retrieved` → `claim`/`gap` → exactly one terminal event `final` | `clarify` | `error` (`debug` precedes the terminal event); the `clarify` terminal event (FR-18) carries `{question_vi}`, emits no claim and sets no answer_status; claims are ordered by part order then `seq`; no `error` after the first `claim`; `pipeline_log` written before the terminal event; `eval/` imports `contracts.py` to validate responses.
- **AD-4 Claims stream only after compose; Citations resolved deterministically (rewritten 2026-11-21):** stage order split → retrieve → generate draft → ground (a pass-through under `off`; one batch call, one retry, under `observe`/`shadow`/`enforce`) → compose → emit; `claim`/`gap` only from compose; draft text never leaves the process except `pipeline_log`; grounding modes: `off` (`prod` = V6, B0, V0–V3, B_thr, B_prompt) is a pass-through — claims carry `verdict=unchecked`; Citations are the generator's hints, kept only after deterministic resolution (chunk retrieved, in force at `question_date`; marked `source=generator`); in `prod` a claim with no resolvable Citation is not emitted and its part falls back to `gap{part_not_found}`; `shadow` (V6_shadow, eval-only) runs the checker and logs verdicts without changing claims or Citations; `observe` (V5a, ablation) emits every draft claim with its verdict and `observe_only=true` in `meta`; `enforce` (V5b, ablation, eval-only) emits grounded claims only, Citations built only from `support_chunk_ids` (+ optional clause) via `format_citation()` in `api/rag/citations.py` (using documents.title_vi, documents.law_id, documents.effective_date, chunks.article_title, clause); gap kinds `domain_limited`/`pages_unindexed` are notes (not counted in status); grounding unavailable under `observe`/`enforce` → single `error{grounding_unavailable}`, no claims (cannot occur in `prod`); `answer_status` = pure `status.compute(parts, claims, gaps)`.
- **AD-5 Supabase source of truth, Qdrant derived:** text, embeddings, term counts, vocabulary and metadata written to Supabase first; Qdrant payload holds filter fields and ids only (no chunk text); ask path hydrates text from Supabase by chunk_id after fusion; write order on upload: Supabase rows → Qdrant points → `documents.status=ready`; delete order: Qdrant points first → Supabase rows and the Storage object; only `ingest` and `scripts/` write Qdrant; missing chunk in Supabase → dropped + logged `sync_fault`; `lifecycle` (staging|ready|retired) set `ready` only by the last ingest stage; `build_filter` always requires `lifecycle=ready` (the one exception: the ingest verify stage's per-document search check may include the staging points of the Document under test via a verify-only filter; the ask path never does); `scripts/rebuild_index.py` + `scripts/sync_check.py` (whole corpus or `--doc-id`) run after every upload, delete, replace and rebuild (tombstoned frozen-version members are exempt from the delete-order rule — AD-10).
- **AD-6 All search through `SearchIndex`:** port `search(SearchQuery) -> list[Hit]` with collection, dense/sparse vectors, fusion, filter, limits; adapters `QdrantIndex` (primary) and `PgVectorIndex` (fallback, not MVP); hybrid = one Query API call with two `prefetch` legs + `RrfQuery(k)`; one `build_filter(ctx)` serves FR-18/FR-31/FR-37 — domain, lifecycle and the question-date window (where `version_select` is on) always go in the Qdrant filter, never post-retrieval; layout is selected via the collection name (AD-9), not a payload filter.
- **AD-7 One text function:** `api/rag/text.py` owns `nfc()`, `norm_law_id()`, `norm_article_id()` (promoted from `work/tools/textutil.py`) and `tokenize(text, tokenizer)` (NFC, lowercase, underthesea `word` or syllable `syllable`); ingest, query building and `scripts/validate_bm25.py` all call it; no other module imports underthesea or unicodedata; all stored ids already normalized.
- **AD-8 One `sparse_bm25` vector:** client computes `tf·(k1+1)/(tf + k1·(1−b+b·dl/avgdl))` per term (`sparse_bm25` has no modifier); query vector = unique term ids weighted by Lucene IDF from Supabase ready-chunk statistics of the searched collection (N, df; changed 2026-11-04, qdrant#6735); append-only `vocab(tokenizer, term, term_id)` with ids from a database sequence inside an upsert (`INSERT ... ON CONFLICT DO NOTHING` then re-read); `k1`, `b`, `avgdl` stored per (corpus_version, layout, tokenizer), defaults 1.2/0.75, tuned on Dev only; changing them = rebuild (counts → weights), never re-embedding; live uploads after a freeze use the live version's stored `avgdl` until the next rebuild; queried only at Rungs with `sparse=bm25`.
- **AD-9 One collection per layout and corpus version:** collections named `{version}__{layout}__{tokenizer}` (e.g. `live__article_bc__word`, `v1__fixed__word`); `prod` pins layout `article_bc`, tokenizer `word`; one request touches exactly one collection; experiment layouts built by `scripts/rebuild_index.py --layout`, kept one at a time, dropped after measurement.
- **AD-10 Corpus version = fingerprint + snapshot + git tag:** tables `corpus_versions(name, fingerprint, layout, tokenizer, k1, b, avgdl, snapshot_names, snapshot_paths, snapshot_sha256, git_tag, freeze_manifest_sha256, frozen_at)` and `corpus_version_docs`; fingerprint = SHA-256 over sorted (doc_id, content_hash, metadata) + chunking config hash; `scripts/freeze_corpus.py <name>` runs in a quiet window, snapshots each used collection, uploads the file to Supabase Storage (checksum recorded; compress/split > 50 MB), writes version rows, tags the manifest (or writes the SHA-256 freeze manifest), and records the fingerprint in the collection metadata; a frozen version must contain every layout the Rungs under test need, else `error{layout_unavailable}`; member Documents are tombstoned (`deleted_at`: they leave search and the UI, but rows, chunks and file stay) and physically purged only when no frozen version references them — this overrides the FR-9/AD-13 delete behavior for frozen-version members; restore uses multipart snapshot upload from Storage with checksum verification (round trip verified week 2, OQ-3); request with non-live `corpus_version` restores/addresses the named collection and returns 409 `corpus_mismatch` on fingerprint mismatch; `corpus_version` accepted only on eval requests; rebuild-from-Supabase accepted only on fingerprint match is the fallback.
- **AD-11 Ingest is a job row + Cloud Run Job:** `POST /v1/documents` validates JWT + role + metadata, inserts `ingest_jobs(state=queued)` and creates the `documents` row (status `processing`) after the duplicate-hash check, then calls the Cloud Run Jobs run API for `ingest` (service account needs only `roles/run.invoker`); the job claims the oldest `queued` row (`FOR UPDATE SKIP LOCKED`), runs the stages with `stage`/`progress` updates, ends `done`|`failed`; trigger failure leaves the row `queued` for `scripts/run_pending_ingest.py`; each claimed row carries a heartbeat/lease — a stale lease (worker crash, SIGKILL) is reclaimable, so a dead worker never blocks a Document forever; every stage idempotent (`chunk_id = uuid5(doc_id, layout, ordinal)`); on failure a `finally` cleanup removes the Document row, chunks, points and Storage object, leaving only the failed job row — `ingest_jobs.doc_id` has **no foreign key** so the failed row survives; `DELETE /documents/{id}` returns 409 while a job is `queued`/`running`; the seed script runs the same worker code; FastAPI BackgroundTasks and Cloud Tasks rejected.
- **AD-12 Access model:** `/v1/ask` + conversation routes require a valid Supabase JWT of any role; admin routes verify JWT + the `app_metadata.user_role` claim (`admin`|`editor`, same rights) in one `require_admin` dependency (the top-level `role` claim is Supabase's `authenticated` and is never read); RLS on every table (per-user on history, deny-by-default elsewhere); service-role key server-side only; private Storage bucket with signed URLs; browser uploads the PDF straight to Storage via a signed upload URL issued by `require_admin` (2-hour validity); `rung` ≠ `prod`, `corpus_version`, `question_date`, `debug`, `eval_mode`, `stop_after`, `stage_cache` honored only with `X-Eval-Key` or an admin JWT; a signed-in request without privileges that carries `question_date` has it ignored. OD-4 resolved (owner): `B_thr`/`B_prompt` are reachable only with `X-Eval-Key`.
- **AD-13 Document lifecycle and replacement:** `documents.status` processing|ready|failed|replaced plus `deleted_at` tombstones; `law_id` unique among live documents (partial unique index `WHERE status='ready' AND deleted_at IS NULL`); two distinct concepts: `status=replaced` is a **file replacement** (same `law_id`; the old row is retired), while `replaced_by` is **legal succession** (both Documents stay `ready`, the successor is a different law); replace flow: new points written `staging`, one transaction flips old → `replaced` and new → `ready`, then old points retired/deleted and new points `ready` — on failure the old Document is untouched; duplicate content hash returns the existing Document; legal succession on upload: `POST /documents` may carry `succeeds_law_id` (the succeeded law's document number) plus that old Document's expiry date — one transaction sets `old.replaced_by = new.law_id` and `old.expiry_date`, and the new Document `ready`; both stay `ready` and a failure leaves both untouched; `documents.status=failed` is never persisted (the AD-11 cleanup removes the row; failures are visible via `ingest_jobs.failure_code`/`detail`); deletion writes `doc_events` (who, when) and removes file, chunks and points (except AD-10 tombstones).
- **AD-14 Reuse the offline tooling:** `work/tools/` is promoted, not copied — `textutil.py` → `api/rag/text.py`; `article_pages.py` → `api/rag/ingest/article_index.py` (its `Article` gains `start_line`/`end_line`); `check_pdf.py` → the text-layer gate in `api/rag/ingest/parse.py`; `manifest.py`, `schema.py`, `split.py`, `map_labels.py`, `load_zalo_vire.py`, `eval_retrieval.py` → `eval/tools/` (`eval_retrieval.py` gains article mode as the primary scoring; PDF page mode stays a diagnostic); tests move with them (to `eval/tools/tests`); the manifest `role` column never enters the product schema.
- **AD-15 Eval uses the product endpoint:** `eval/runner.py` calls `POST /v1/ask` and parses `AskEvent`s, never importing `pipeline`; `debug=true` appends one `debug` event (retrieved chunk list per stage with rank and score; each chunk carries `file`, `law_id`, `article_ids`, `start_page`, `end_page`); every ask writes one `pipeline_log` row; `eval_results` reference `pipeline_log.request_id`; tiers are a `tier` field on `eval_runs`; the Test tier refuses to run without both the `freeze-test-*` tag and a matching SHA-256 freeze manifest; each run records `cost_usd` and cache hits.
- **AD-16 Eval protocol:** `eval/tools/build_split.py` builds clusters and writes `split_manifest.json` (seed, script hash, SHA-256); `verify_split.py` (CI) fails on shared gold Articles/clusters/near-duplicates across sides or smoke outside Dev; `verify_dates.py` (CI) fails on missing `question_date`, gold Document not in force at item date (except `depends_on_text_signal`), or in-force `distractor_evidence`; eval-only `stop_after` in {retrieve, rerank, context} ends the pipeline early with `final{answer_status=null, stopped_after}`; `stage_cache(key, stage, payload, created_at)` keyed by (stage, **prefix config hash** = hash of only the `RungConfig` fields, prompt hashes and model ids that the stage and the stages before it consume — never the global `config_hash` —, question id, corpus fingerprint, resolved question_date from retrieve on); cached payloads: the Question-Part split, query embeddings, the per-leg top-100 lists, rerank order, the draft, and Grounding Check verdicts; cached stage outputs are the outputs of record (DeepSeek is not strictly deterministic at temperature 0); B_thr gate fields enter only the gate's key; V5b replays V5a via (draft hash, chunk-set hash); the runner records a `scope` (`all` for retrieval-only, `civil_family` for LLM runs) and refuses an LLM run on `all` without an explicit override; the scoped SM-2 exception runs the unanswerable items of all domains under an explicit override (OD-3).
- **AD-17 Stage timings + structured-output robustness:** fixed `usage.timings_ms` keys (`lang_check, split, tokenize, embed, qdrant, hydrate, xref, rerank, gate, context, generate_ttft, generate, ground, compose, total` + `time_to_first_status_ms`); monotonic server clock; `generate_ttft` measured on the provider stream (buffered); one `call_structured(port, schema, prompt)` helper validates with Pydantic and retries once → `ParseFailure` (counts logged per stage); ParseFailure maps to a path never a verdict (split → single-part fallback; ground → `grounding_unavailable`; generate → `generation_failed`).
- **AD-18 Question date:** pure `effective_status_at(doc, d)` in `api/rag/effective.py` (`not_yet_in_force` | `replaced_repealed` | `in_force`); Qdrant payload holds `effective_date`/`expiry_date` (no status field); `resolve_question_date()` eval-gated, else today in Asia/Ho_Chi_Minh (ignored public value logged with `question_date_source=today, ignored=true`); `build_filter` adds the date window where `version_select` on; `detect_version_signal(question, documents)` rule-based over manifest names/years/numbers admits the matched repealed Document with `version_note`; unit test agrees `build_filter` with `effective_status_at` on boundary dates; at V0 and B0 there is no date-window filter, but the status of every cited Document at `question_date` is still computed and logged, so SM-6 is scorable at every Rung; the run date is fixed once per run and stored in `eval_runs.run_date`; `question_date` + `question_date_source` in `meta` and `pipeline_log`.
- **AD-19 Refusal baselines:** `gate` stage between `rerank` and `context` (score = highest reranked score across Parts; below `refusal_threshold` → one `gap{part_not_found}` per Part, no generate/ground, status `refused`; at/above → unchanged V3; skipped with `degraded=true` and listed apart); `eval/tools/tune_refusal_threshold.py` reads Dev top reranked scores from a `stop_after=rerank` run, sweeps every distinct score, keeps max-F1 threshold (ties → lowest), refuses Test items, value committed into the `B_thr` preset hash-covered; `B_prompt` = separate prompt file in `api/prompts/` with a per-part `insufficient` boolean mapped to `gap{part_not_found}`; both presets `grounding=off`, rejected for `prod` at config load; reachable only with `X-Eval-Key` (OD-4, aligned with AD-12).
- **Ingest pipeline stages** (`fetch → gate → parse → chunk → tokenize → embed → persist → index → verify → ready`): fetch — read PDF from Storage, verify SHA-256 equals `content_hash`, dedupe (job failed); gate — size ≤ 50 MB, ≥ 90% of non-blank pages have a text layer, list unindexed pages (reject with reason); parse — PyMuPDF lines, NFC, header/footer removal, Article index, chapter/section breadcrumb (job failed); chunk — per layout (`fixed` token window / `article` one per Article, long split by Khoản, tiny merged and recorded / `article_bc` plus breadcrumb in embedded text), deterministic `chunk_id = uuid5(doc_id, layout, ordinal)` (failed); tokenize — `tokenize()` per tokenizer, upsert `vocab`, write `chunk_terms` (failed); embed — batch embedding API, cache by text hash (retry ×2 then failed); persist — one transaction: chunks (with `article_title`), chunk_terms (rollback); index — sparse weights from counts and the version's `k1,b,avgdl`, upsert points (cleanup); verify — `sync_check` for this document, counts vs the Article index; if test questions were supplied, run them (with the Document indexed and without) and write the `doc_search_checks` row (cleanup); ready — flip `documents.status`; if replacing, retire the old document (—). Uploaded Documents build only the production layout; `scripts/seed_corpus.py` builds every layout for the seed Corpus.
- **Ask pipeline per Rung** (`lang_check → rewrite(V4) → split_parts → retrieve (per Part, unioned) → hydrate → xref → rerank → gate(B_thr) → context → generate → ground → compose → emit`):

| Rung | layout | dense | sparse | fusion | rerank | rewrite | grounding | features |
|---|---|---|---|---|---|---|---|---|
| B0 | none (no retrieval) | – | – | – | – | – | off | split_parts, exceptions_prompt |
| V0 | fixed | yes | off | none | off | off | off | split_parts, exceptions_prompt |
| V3 | article_bc | yes | bm25 | rrf | on | off | off | + xref, version_select |
| V4 (thesis) | article_bc | yes | bm25 | rrf | on | on | off | same |
| V5a (ablation) | as V3 | yes | bm25 | rrf | on | off | observe | same |
| V5b (ablation) | as V3 | yes | bm25 | rrf | on | off | enforce | same |
| V6 = prod | as V3 | yes | bm25 | rrf | on | off | off | same, abstain_prompt=true, deterministic Citation resolution |
| V6_shadow (eval-only) | as V3 | yes | bm25 | rrf | on | off | shadow | same as V6 |
| B_thr | as V3 | yes | bm25 | rrf | on | off | off | same, refusal_gate=score_threshold |
| B_prompt | as V3 | yes | bm25 | rrf | on | off | off | same, abstain_prompt=true |

Fixed across V0 and V3: the same `context_token_budget`; chunks added in rank order until it is full. Rerank failure → `degraded=true`, continue with the fused order (FR-23); split failure → one Part, logged (FR-11); empty retrieval → Refused without calling the generator (FR-17); invalid structured output retried once then `error{generation_failed}`; `xref` adds same-Document Articles named by "Điều X" in retrieved Articles, one hop, logged; FR-19 before V4: retrieval query = current question + previous user questions from the last 3 turns (client-sent or server-read — semantics fixed in the contract story).
- **REST contract (16 routes):** `POST /ask` (SSE, signed-in; body `AskRequest{question, history[≤3], domain?, rung="prod", corpus_version="live", question_date?, debug=false, eval_mode?, stop_after?, stage_cache=false}`; eval-only fields per AD-12; `domain=null` = "Tất cả"; the turn is appended to the user's conversation), `GET /domains` (public), `GET /articles/{chunk_id}` (public; Article text with the cited Clause span; 404 for a deleted Document; the original-PDF link needs a signed URL — add `pdf_url` to the response or a dedicated route, pending contract design), `GET /conversations`, `GET /conversations/{id}`, `GET /conversations/{id}/messages` (add `limit` + cursor for the UX-DR10 load-more of 20), `DELETE /conversations/{id}`, `DELETE /conversations` (signed-in; deletions remove/anonymize matching debug-log rows), `POST /documents/upload-url` (admin), `POST /documents` (admin; metadata incl. `doc_type`, `issued_date`, optional `succeeds_law_id` + the succeeded law's expiry date, optional `test_questions[]`, and `replaces_doc_id?`; 202 `{job_id}`), `GET /documents`, `GET /documents/{id}`, `GET /jobs/{job_id}` (admin), `DELETE /documents/{id}` (admin), `GET /documents/check?law_id=` (admin; drives "Thay thế văn bản cũ?"), `GET /healthz` (public). Self-service account deletion is cut (owner 2026-11-13); conversations are created by asks, never by a route. Stream events (`event:` name = `type`; each `data:` is JSON with `schema_version`, `request_id`, `seq`): `meta` (rung, config_hash, git_commit, corpus_version, question_date, question_date_source, observe_only), `status` (step in {split, retrieve, rerank, generate, check} — codes only), `parts`, `retrieved` (article titles only, before the check), `claim` (claim_id, part_id, text, verdict, citations[] incl. display + version_note?), `gap` (part_id?, kind in {part_not_found, claim_dropped, domain_limited, pages_unindexed}, text beginning "Không tìm thấy quy định trong các văn bản đã tra cứu"), `final` (answer_status, trust_summary{emoji,text}, suggestions[], degraded, usage, stopped_after?, eval?{choice}), `clarify` (question_vi — FR-18 clarifying question; terminal, no claims, no answer_status), `debug`, `error` (code, message_vi, retryable — codes `grounding_unavailable` (not reachable in `prod`), `generation_failed`, `corpus_mismatch`, `layout_unavailable`, `internal`). Admin HTTP codes: `document_exists` 409, `job_running` 409, `storage_full` 507; job-stage failures via `ingest_jobs.failure_code` (`file_too_large`, `no_articles_found`, `parse_error`, `expectation_missing`…); CLI scripts use exit codes + stderr, never SSE events. The spine's Contract section is normative for the full payloads.
- **Data model (Supabase):** `profiles` (user_id, role user|editor|admin — deny-by-default: no `anon`/`authenticated` policies; a SECURITY DEFINER signup trigger creates it, a custom-access-token hook puts the role into the JWT as `app_metadata.user_role` — Supabase reserves the top-level `role` claim, E1 owner-approved 2026-10-20), `documents` (doc_id, law_id unique among `status='ready' AND deleted_at IS NULL`, source_file, title_vi, deleted_at, domain, doc_type, issued_date, effective_date, expiry_date, replaced_by, content_hash, status, uploaded_by, uploaded_at, succeeds_law_id, pages_unindexed, pages_unindexed_pages int[]), `chunks` (chunk_id uuid5, doc_id, layout, article_ids[], breadcrumb, article_title, text, start_page, end_page, dense halfvec — dimension gated on OQ-2; enable pgvector first), `chunk_terms`, `vocab`, `ingest_jobs` (doc_id without FK, state, stage, progress, failure_code, detail jsonb, heartbeat/lease — stale leases reclaimable), `doc_events`, `corpus_versions`, `corpus_version_docs`, `eval_runs`, `eval_results`, `pipeline_log`, `stage_cache`, `conversations` (user_id, RLS), `messages` (user_id, role, content, answer_status nullable — analysis-error and clarification turns are stored with `answer_status=null`; error turns add an `error_code`, citations jsonb, corpus_as_of, RLS), `domains`, `doc_search_checks` (doc_id, question, expected_article, hit_before, hit_after, rank_before, rank_after, status, checked_at — written by the ingest verify stage before ready via a verify-only staging-inclusive filter; feeds the per-question search-check badge); Qdrant payload per point (id = chunk_id): doc_id, law_id, article_ids[], domain (keyword index), lifecycle, effective_date, expiry_date (datetime indexes); vectors dense (cosine) + `sparse_bm25` (idf).
- **Platform provisioning and migrations (prerequisite epic):** create the Supabase prod + dev projects (auth settings: email confirmation, minimum 8-char password, redirect URLs, resend throttling), the Qdrant cluster, the Vercel project, the Cloud Run service + job (region near Singapore), service accounts (`roles/run.invoker`), Secret Manager entries (`X-Eval-Key`, model keys), the private Storage bucket and the Cloud Scheduler ping; SQL migrations in `api/db/migrations/` applied in an ordered list before deploy (enable pgvector → schema tables → RLS policies → the OQ-2-gated `halfvec` dimension); CI builds one image (with `GIT_COMMIT`), deploys service + job, and runs the gate matrix (contract diff, unit tests, `verify_split`, `verify_dates`, `sync_check` against a `test__` prefix, retrieval gate); nightly-on-demand `pg_dump` + Storage PDFs + `corpus/manifest.csv` in git as recovery; `scripts/sync_check.py --purge-orphans`; `pipeline_log` purged after the thesis defense and on request by `request_id`; `scripts/wake_services.py`; Cloud Scheduler ping of `GET /healthz` every ~5 minutes always on (near-zero cost) vs `min-instances=1` reserved for the defense-demo window (owner switches); CORS allows only the Vercel origin and local dev. Git state: the repository exists (init 2026-10-19); git tags are the primary freeze mechanism and the SHA-256 freeze manifest is the contingency.
- **Test infrastructure:** `api/tests/` incl. `fixtures/` (seeded anonymous/user/editor/admin JWTs, user A/B conversations, one ready Document with chunks, a `test__` collection builder), `test_stream_contract.py` (SSE grammar: exactly one terminal event, no `error` after the first `claim`, monotonic `seq`, `schema_version`), `test_rls.py` (two-JWT per-table policy matrix against the dev project), `fakes/` (degraded rerank, `grounding_unavailable`, parse failure, `sync_fault`, ingest cleanup, delete/replace failure; embedder stubbed for the rebuild test), import-boundary tests (`eval/` never imports `pipeline`; provider SDKs only under `api/adapters/`); `web/tests/` (Vitest + Testing Library) and `web/e2e/` (Playwright + axe + the viewport matrix of UX-DR8); `eval/grading/` incl. `sample.py` and `agreement.py` (Cohen's kappa, human–AI false-pass/false-fail; blind files omit rung and verdict); an `eval/latency.py` mode that runs NFR-2's ≥ 30 sequential requests (owner 2026-11-03: reduced from 100) with the stage cache off, cold start excluded, and writes p50/p95 + the fixed timing keys to `eval_runs`; a CI a11y job (axe) and a copy-lint script (registry strings, forbidden terms, dd/mm/yyyy + Vietnamese number grouping).
- **Repository layout:** `web/` — Next.js app; routes `/` (chat), `/admin` (documents), `/eval` (optional admin dashboard, parallel workstream, target before week 3–4); `web/app/(auth)/login|register|verify-email|forgot-password|reset-password/page.tsx`, `web/app/account/page.tsx`, `web/app/admin/upload/page.tsx`; `lib/api-types.ts` (generated), `lib/sse.ts`, `lib/strings.ts` (UI-owned copy registry); `app/globals.css` (design tokens); `components/` (the 32 components); `tests/`, `e2e/`. `api/` — `app/` (routes/, deps/auth.py), `rag/` (contracts.py, config.py, pipeline.py, stages/ incl. ground.py, compose.py, rerank.py, gate.py, status.py, text.py, citations.py, effective.py, messages_vi.py; ingest/ incl. parse.py, article_index.py, chunk.py, sparse.py, worker.py), `adapters/` (llm, embed, rerank, search_index, store — siblings of `rag/`), `config/` (rungs.yaml, models.yaml), `prompts/` (versioned prompt files incl. split, claims, ground, abstain), `db/migrations/`, `tests/`, `Dockerfile`. `eval/` — runner.py, metrics.py, cost_latency.py, latency.py, prices.yaml, grading/ (sample.py, agreement.py), questions/ (promoted working copy; the frozen authoritative files stay in `work/questions/eval_v2/` with their `FREEZE.sha256` — promotion strategy to fix in the first eval story), runs/, tools/ (promoted work/tools + build_split.py, verify_split.py, verify_dates.py, tune_refusal_threshold.py) + tests. `scripts/` — seed_corpus, rebuild_index, sync_check, freeze_corpus, validate_bm25, export_openapi, run_pending_ingest, wake_services. `corpus/manifest.csv` (product copy; the `work/corpus/manifest.csv` path is the current workspace location — path promotion to state in the first corpus story). `work/` kept as history.
- **Consistency conventions:** JSON keys and DB columns snake_case; enum values lowercase snake; event `type` equals SSE `event:`; preset names `B_thr`/`B_prompt` (PRD prose B-thr/B-prompt); collection naming `{version}__{layout}__{tokenizer}`; ids (UUID doc_id/request_id, deterministic UUIDv5 chunk_id, normalized law_id/article_id, `p1`/`c1` part/claim ids); ISO 8601 dates, NFC at every boundary; string ownership split: backend-owned answer/gap/label/citation/version-note strings only in `api/rag/messages_vi.py`, UI-owned chrome/operational copy in `web/lib/strings.ts` (the UX-DR14 registry is the single copy authority over both); RFC 7807-like errors `{code, message_vi, retryable}`; models behind ports in `adapters/` (checker family ≠ generator enforced at config load); prompts versioned in `api/prompts/`, hashed into `config_hash`, and document text is always passed as quoted data, never as instructions; secrets only in environment; one `pipeline_log` row per ask, one `doc_events` row per upload/replace/delete; dependency rule: routes → pipeline → stages → ports, ingest → ports/text, `eval/` and `scripts/` never import `pipeline` or `stages`, `web/` depends on generated types only.
- **Known pitfalls for story authors (from AGENTS.md):** `FREEZE.sha256` checks out with CRLF on Windows — `sha256sum -c` fails on all entries until `\r` is stripped; evidence pages are the article span from `work/data/article_index/<file>.json`, not the quote's page, and quotes must be verbatim from the fulltext cache (NFC) with no page markers inside; a blank `question_date` or gold not in force at that date silently invalidates the item; duplicate/ALQAC checks that scan only one `question_type` miss near-duplicates in the others; corpus facts: 49 documents (not 47), and the 6 scanned PDFs now have text layers.
- **Open items affecting stories:**
  - **Owner decisions (this workflow):** OD-1 — resolved (owner): the schema and contract gain `doc_type` and `issued_date` (mandatory) and two optional test questions + `doc_search_checks`; applied to FR-6, the data model, the contract, UX-DR11 and the ingest verify stage. OD-2 — deferred ~2–3 weeks (owner): the UI renders the backend-supplied corpus build date (placeholder 01/10/2026 per EXPERIENCE); the owner finalizes the demo date after a first UI review. OD-3 — resolved (owner): SM-2 on all 63 Test unanswerable items (CI ≈ ±9) as a scoped exception to the FR-39 Civil–Family LLM scope; recosted ≈ 5 USD in addendum §E5. OD-4 — resolved (owner): `B_thr`/`B_prompt` are reachable only with `X-Eval-Key` (AD-12 and AD-19 aligned). OD-5 — resolved (owner): account deletion uses the Supabase Auth service-role flow via an authenticated API call (FR-20, UX-DR9); no separate route design. OD-6 — resolved (owner): designed — terminal `clarify` event in the contract (AD-3/Contract) + UX-DR23 neutral clarification turn + FR-18. OD-7 — applied and verified: owner-approved sync of the planning docs (PRD, addendum, compass, ARCHITECTURE-SPINE) on 2026-10-20, checked by a verification agent; the must-fix and should-fix discrepancies it found were then applied (demo-date lines, FR-20 deletion flow, superseded 75–80 targets, compass §11 budget, git-state conditionals, upload-metadata enumerations, footer dates). All owner decisions OD-1..OD-8 are now resolved (OD-2 deferred ~2–3 weeks by design). OD-8 — resolved (owner-approved): the three question_date findings were applied — FR-18 (an explicit old-law signal is honored whether or not a `question_date` is supplied), FR-37 (date-check fails on an in-force `distractor_evidence` Document; `depends_on_text_signal` key facts must carry the Version Note facts), AD-18 (V0/B0 status logging at `question_date`; once-per-run `eval_runs.run_date`).
  - **PRD open questions:** OQ1 — day-level schedule estimate per epic with ±50% contingency (this workflow's output); OQ2 — closed 2026-10-30 (the second human grader was removed, FR-28); OQ5 — corpus re-review + `civil_review.xlsx` before the first freeze; OQ10 — token/cost model measured at the week-4 checkpoint.
  - **Architecture/addendum:** OQ-2 embedding model/dimension (closed 2026-11-08: Qwen3-Embedding-8B@1024, `halfvec(1024)` unchanged); OQ-3 snapshot upload-restore round trip, 50 MB Storage limit, Qdrant 1.16+ metadata (week 2); OQ-5 context token budget/pool sizes/top_k + `rrf_k` (week 4, then fixed); OQ-7 PyMuPDF licence before public launch; OQ-1 corpus freeze timing (before the first V5 run, owner); the B_thr threshold value (tuned on Dev when V3 runs); the `khac` domain (seeded as a filter value or mapped); tiny-Article merge / long-Article split thresholds (week 3); clause-highlight response shape of `GET /articles` (deferred); BM25 IDF rank-agreement validation against `bm25s` (week 6) with the client-computed full-BM25 fallback; `100/2015/QH13` nominal text window (`superseded_text`, no item cites it); addendum §E5 row-D basis (100 vs 40 full smoke runs); `corpus_as_of` definition: resolved — `corpus_versions.built_at` of the live version, set by the seed (owner 2026-10-22); history "3 turns" semantics: resolved — client-sent authoritative (owner 2026-10-22; array items = `{role, content}`, only user turns feed retrieval); grounding timeout value; smoke = Civil–Family Dev slice (FR-33); search-check badge data path: resolved via `doc_search_checks` (OD-1); warn fires when any expected Article leaves top-5, never blocks uploads (per-question badge, owner-approved 2026-10-21); eval-dashboard read path under RLS (admin route vs admin policies); the `eval/questions/` vs `work/questions/eval_v2/` promotion strategy.

### UX Design Requirements

UX-DR1: Design token layer (DESIGN.md) — implement the fixed brand palette as CSS custom properties mapped onto shadcn/ui variables: background #F4F5F2, foreground #1B1F1D, primary #1F4E79 (+ primary-foreground), ok #1E6B50/ok-tint #E7F2EC, warn #8A5300/warn-tint #FBF1DC, refuse #3D424A/refuse-tint #ECEDEF, structural tones (surface, surface-muted, border, border-strong #767F7B, divider #C9CFCB, muted/subtle-foreground, primary-tint #EAF0F6/primary-tint-strong #DCE7F2, highlight #FFF4CF/highlight-rule #8A6508, gap-border #7B8581, destructive #B3261E/tint) — plus the 15-level typography scale (Be Vietnam Pro for UI, Noto Serif for verbatim law text, self-hosted, subset to the Vietnamese glyph range, `font-display: swap`, preloaded), the spacing scale (unit 4px; steps 1:4, 2:8, 3:12, 4:16, 5:20, 6:24, 8:32, 10:40, 12:48, 16:64; gutter-mobile 16 / tablet 20 / desktop 24; content-max 1360; reading-max 720; history-rail 280; qa-min 512; source-panel-min/max 380/520; touch-target 44; composer-min 52; min-viewport 320; design-target 360) and the radius scale (xs 4, sm 8, md 10, lg 12, xl 14, 2xl 16, sheet 20, full 9999); light mode only — no dark token set ships in Project 3. Token anchors: `web/app/globals.css`; the DESIGN.md token tables are normative per token.

UX-DR2: Accessibility contrast baseline — encode the verified WCAG contrast pairs table from DESIGN.md as a regression baseline: text pairs ≥ 4.5:1 (incl. the lowest pair ok on ok-tint 5.59:1), non-text/control boundaries ≥ 3:1 (border-strong 3.77–4.12:1 on all three surfaces; gap-border 3.48–3.81:1; highlight-rule ≥ 4.84:1); divider and border stay decorative below 3:1 and never outline a control; trust colors never appear on ordinary buttons/nav; new pairings checked before use; automated contrast-token assertions in CI.

UX-DR3: Component library (32 components) — build the visual specs from DESIGN.md's Components table over shadcn/ui defaults: page-header, domain-filter, sample-question-button, question-composer, user-bubble, answer-card, trust-label, trust-legend, citation-chip, gap-block, corpus-disclosure, suggestion-list, exception-callout, source-viewer, clause-highlight, answer-status-line, interpretation-box, step-progress, version-note, data-freshness-line, history-rail, auth-card, form-field, admin-dropzone, ingest-progress, document-table, status-badge, eval-table, account-panel, confirm-dialog, empty-state, error-alert — each with its exact token bindings, min-heights, radius and notes from the table; every story must cite both the DESIGN.md Components row (visual) and the EXPERIENCE.md Component Patterns row (behavior) as normative; a 32/32 component inventory test plus per-component token-conformance checks.

UX-DR4: Trust label system — exactly three variants rendered icon + text with the backend-supplied label and supporting sentence verbatim: ✅ "Đủ căn cứ" (ok-tint/ok), ⚠️ "Một phần" (warn-tint/warn), ❌ "Không đủ căn cứ" (refuse-tint/refuse); the glyph is `aria-hidden="true" focusable="false"`, the visible label is an `<h2>` and the card is an `<article aria-labelledby>`; the "?" control (44×44 hit area) opens a focus-trapped dialog listing the three explanations plus the FR-22 clarification — "Đủ căn cứ nghĩa là mọi ý trong câu trả lời đều có điều luật được trích làm căn cứ. Nhãn này không có nghĩa là câu trả lời đúng cho mọi trường hợp của bạn."; the guest legend is persistent with the same glyphs; no percentage/confidence anywhere; a missing or unknown label payload renders the failure turn and logs a contract error.

UX-DR5: Gap block and refusal language — the neutral dashed gap-block (surface-muted fill, 1.5px dashed gap-border #7B8581, search-minus icon, heading "Chưa tìm thấy căn cứ" in refuse) renders backend text verbatim, never inserts a number, and is never red/collapsible; the locked refusal sentence "Không tìm thấy quy định trong các văn bản đã tra cứu" (optionally scoped) is the only absence sentence; the inline gap-block lead is "Nên hỏi:" while the separate suggestion-list component's heading is "Bạn nên hỏi" — both render backend-supplied static destinations (not buttons); a refused answer is a successful grounded outcome with the neutral surface plus the `corpus-disclosure` native `<details>` ("Hệ thống đã tra những văn bản nào?", collapsed by default, list from the backend); no ❌ glyph inside a partial card.

UX-DR6: Streaming progress UX — two-phase step-progress: "Đang tra cứu" then "Đang soạn câu trả lời" (status codes split/retrieve/rerank/generate → phase 1; check → phase 2; codes never shown); retrieved-article chips under "Điều luật đang được xem xét" are `aria-live="off"`; only the two phase strings live in the `role="status" aria-live="polite"` region; a neutral skeleton (static under reduced motion) — never fake answer prose; no claim/gap/answer text renders before the check completes; a persistent visually hidden polite region announces answer arrival ("Đã có câu trả lời. Nhãn: …") and failures; no artificial delay.

UX-DR7: Citation chips and source viewer — inline chips (primary-tint fill, persistent 1px border-strong, caption-strong, wraps as a unit) with accessible name "<citation>. Mở nguồn."; per breakpoint: ≥1280px the chip selects the persistent source column with `aria-pressed="true"`; 1024–1279px it opens a focus-trapped overlay panel; below 1024px a plain button/link with `aria-haspopup="dialog"` opens the bottom sheet (`role="dialog"`, `aria-modal`, focus-trapped, Esc/scrim/close, 640px max / 90vh cap, drag handle); the source viewer shows the overline "NGUỒN ĐANG XEM" (desktop only), the article title as heading, metadata ("Số hiệu 52/2014/QH13 · Hiệu lực từ 01/01/2015") plus the effective-status badge (all three variants: "Còn hiệu lực" / "Hết hiệu lực" / "Chưa có hiệu lực"), the Noto Serif legal body with exactly one clause-highlight (visually hidden "Khoản được trích: " lead-in; no span → no highlight), a focusable scroll region (`role="region" aria-label="Nội dung điều luật"`), and the footer action "Mở PDF gốc tại trang của điều này" (needs a signed `pdf_url` — contract note in Additional Requirements); chunk 404 → "Tài liệu đã bị xóa" state with no PDF button; focus returns to the chip on close.

UX-DR8: Responsive layout system — implement DESIGN.md §Layout and Spacing across the breakpoints: 320–767px single column (320 = reflow floor: no horizontal page scroll, wrapped header/filter rows; 360 = design target; pinned composer with safe-area inset; history as left drawer; source as bottom sheet; slim non-sticky top bar with a measured `--header-h`; the domain filter sits above the composer input); 768–1023px single capped reading column (reading-max 720); 1024–1279px full-height flush history rail (280, brand at its top) + a top bar over Q&A (min 512) with source as a focus-trapped overlay panel; ≥1280px rail | conversation (≥512) with the source column (380–520, arithmetic 1244px at 1280, full width at ≥1384px) added only while a citation is open, so before any citation the layout is rail + conversation (owner 2026-12-04); admin: 240px sidebar + max 1200 content on wide screens, reflowing below 1024 to collapsed sidebar, stacked upload form and stacked-card tables (no "unavailable" notice). Regression matrix as ACs: widths 320, 360, 768, 1024, 1280, 1366, 1440 — no horizontal page scroll; 200% zoom (360×640 with the keyboard open; admin at 1366/1920 zoom); portrait + landscape; the source sheet caps at 90vh.

UX-DR9: Auth flows G1–G6 — shared auth-card (max 420px, 24px padding) for: G1 register, G2 verify-email (resend with 60 s throttle + visible countdown + milestone announcements, then "Gửi lại link"), G3 login, G4 forgot-password (always the generic "Nếu email tồn tại, chúng tôi đã gửi link đặt lại mật khẩu." — no email enumeration), G5 reset-password (expired-link error + "Gửi link mới" action to G4), G6 account (read-only email, change-password form with "Mật khẩu hiện tại" / "Mật khẩu mới" / "Nhập lại mật khẩu mới", sign out, delete-all-history, delete-account in a danger zone — OD-5: deletion uses the Supabase Auth service-role flow (deletes profile, conversations/messages and the auth user; anonymizes logs; signs out; redirects to the guest home; failure keeps the account and shows "Chưa xóa được tài khoản. Thử lại.")); the email-confirmation link lands on G3 with a success message, and the unconfirmed-email error on G3 offers "Email chưa được xác nhận, gửi lại link?"; exact error strings from the registry ("Email hoặc mật khẩu không đúng", "Mật khẩu cần ít nhất 8 ký tự", "Mật khẩu hiện tại không đúng" bound to the current-password field); password policy = Supabase defaults with minimum 8; no OAuth/2FA; post-auth focus rules: held question → composer with the caret at the end and the prefilled text scrolled into view; no question → the surface `<h1>`; editor/admin landing on E → the E `<h1>`; a held question returns to A regardless of role (the role landing applies only when no question is held); the question and selected domain survive failure/expiry (draft in sessionStorage cleared after a successful send).

UX-DR10: Conversation history UX — history rail (desktop persistent full-height 280px flush column ≥1024px with the brand at its top; no card) / left drawer (below 1024px, scrim, focus trap): landmark "Lịch sử hội thoại" + "Cuộc trò chuyện mới"; items show the first question (2-line truncation), date and last-answer label; active item = primary-tint + 3px left primary rule + `aria-current="page"`; ⋯ menu with "Xóa cuộc trò chuyện" opening confirm-dialog; opening an item loads stored messages and never re-runs (skeleton + "Đang tải…" while loading; on failure "Không tải được cuộc trò chuyện. Thử lại." with retry keeping the last readable conversation visible; on success focus to the conversation/last-answer heading, announce the loaded state, scroll to the last message); every stored answer shows "Trả lời ngày … · dữ liệu đến …" and, when its corpus predates the current build, the "Hỏi lại với dữ liệu mới" action (new turn in the same conversation, old answer kept; Story 3.15b); the privacy line at the foot; load-more pagination of 20, no search; newest first; empty state "Chưa có cuộc trò chuyện nào."; each conversation is addressed as `/?c=<id>` on the single home route (reload, Back/Forward and the account list link reopen it; a deleted or foreign id shows the not-found notice with a way to start a new one)

UX-DR11: Admin surfaces — upload (D): dropzone (2px dashed border-strong, rounded-2xl, hover/drag-over primary wash; PDF only, 50 MB, no page cap; selected file shows name/size + remove control; rejected file swaps to error-alert, dropzone remains), metadata form (tên văn bản, số hiệu, loại văn bản, lĩnh vực, ngày ban hành, ngày có hiệu lực — all mandatory per OD-1; optional ngày hết hiệu lực + "Thay thế cho" and two optional "Câu kiểm thử" rows) with NO effective-status field and inline validation (focus first missing field; expiry must be after effective); a duplicate document number triggers the FR-6 "Thay thế văn bản cũ?" prompt (replace only after successful processing; decline → nothing changes); storage-full rejection message; the persistent note "Văn bản chỉ được dùng để trả lời sau khi xử lý xong."; ingest-progress card with the four stage strings ("Đọc PDF, kiểm tra lớp chữ" → "Đang tách theo Chương / Điều / Khoản…" → "Tạo chỉ mục tìm kiếm" → "Kiểm tra tự động khâu tìm kiếm"), `role="progressbar"` with `aria-valuemin`/`aria-valuemax`/`aria-valuenow`/`aria-valuetext`, 2 s polling while visible, failure "Xử lý văn bản thất bại" + "Thử lại"; documents table (E) with columns Văn bản / Số hiệu / Lĩnh vực / Hiệu lực từ / Trạng thái hiệu lực / Xử lý / Người tải lên (PRD FR-5 accountability), per-row search-check badge ("Kiểm tra tìm kiếm: 2/2 đạt ✓ ổn định" or "1/2 cần kiểm tra"; warn fires when any expected Article leaves top-5; never blocks uploads; data source: `doc_search_checks` per-question hit/rank written by the ingest verify stage from the optional test questions), 44×44 trash button with the title in the accessible name (disabled with an explanation while an ingest job is queued/running — AD-11 409), confirm-dialog delete, newest first, no search/sort/pagination in Project 3, stacked cards below 1024 keeping the same content and region role.

UX-DR12: State patterns coverage — implement every state in EXPERIENCE.md's State Patterns table with a state → injection-method → check matrix (mocked SSE/network/token fixtures): cold load signed-in (skeletons with `aria-busy="true"` + visually hidden "Đang tải…"; guest home renders immediately), empty conversation (heading "Bạn đang gặp chuyện gì?" + subline + four samples + legend), waiting, grounded/partial/refused answers with polite-region announcements, analysis error (inline failure turn "Chưa trả lời được, thử lại" + "Thử lại" + at most one neutral cause line: `grounding_unavailable` → "Chưa kiểm tra được căn cứ của câu trả lời.", `generation_failed` → "Không tạo được câu trả lời.", `corpus_mismatch` → "Kho văn bản vừa thay đổi trong lúc trả lời.", `internal`/`layout_unavailable` → no extra line; never ❌; saved in history as `answer_status=null` + error code; retry replaces the slot without duplicating the bubble), offline (composer blocked with "Không có kết nối mạng. Câu hỏi của bạn vẫn được giữ.", draft preserved), session expired (redirect to G3 with banner "Phiên đăng nhập đã hết hạn. Đăng nhập lại để tiếp tục.", draft + domain preserved), permission denied (user hits D/E/F → redirect to A with "Bạn không có quyền truy cập trang này."), history empty/loading/error, source not selected ("Chọn một trích dẫn để xem nguồn.")/loading/error/404/expired, citation-not-found fallback (chip with no `chunk_id` renders as plain text + contract error logged), upload idle/rejected-scanned/rejected-size/duplicate, ingest processing/failed/ready, documents/eval empty/loading/error, auth idle/submitting/errors, resend throttled, forgot-password sent, reset link expired, account deletion pending, delete one conversation.

UX-DR13: Interaction primitives and accessibility floor — WCAG 2.2 AA: `<html lang="vi">`; one `<h1>` per surface (inside a conversation: its first question, shown in the top bar on one line with an ellipsis, with `document.title` "<câu hỏi> · Căn Cứ"; the empty conversation keeps "Bạn đang gặp chuyện gì?"); semantic regions (header, nav aria-label="Lịch sử hội thoại", main, aside aria-label="Nguồn được trích"); every interactive element ≥ 44×44 hit area (inline citation chips may use the 24×24 WCAG 2.5.8 minimum with ≥8px spacing); skip link "Bỏ qua điều hướng"; visible 2px primary focus ring with 2px offset; keyboard: Tab in DOM order (skip link → history rail → top bar → conversation → domain filter → composer → source panel), Enter sends (Ctrl/Cmd+Enter too), Shift+Enter inserts a newline and an IME-composition Enter never sends (owner 2026-12-04), arrow keys move within the domain ToggleGroup, PageUp/PageDown/arrows scroll the source law-text viewport, Esc closes overlays, mobile browser-back closes the sheet/drawer/dialog first (a second back navigates); tap-first (hover never reveals actions); inline text links underlined by default; on send, scroll the new bubble and progress into view; when the answer arrives keep the top of the card in view (never jump to the bottom of a long answer); overlay contracts (focus trap, initial focus on the heading or close button, Esc/scrim/close, focus return to the trigger, non-focusable scrim, `aria-hidden` drag handle never the only close path); confirm-dialog starts focus on "Hủy"; no optimistic answer; one request at a time (send button `aria-disabled="true"` announcing "Đang xử lý câu trả lời trước", textarea stays editable); retry replaces the failed slot without duplicating the bubble; no dead ends (every error offers retry/back/next step); `prefers-reduced-motion` (spinner → static glyph, shimmer static, transitions < 200ms); real `<table>` with `<caption>`, `th scope="col"`, hidden action-column header and a focusable scroll region (the stacked-card reflow below 1024px keeps the region role and labels); forms with visible labels, text required markers, correct autocomplete hints (`current-password`/`new-password`), labeled password show/hide.

UX-DR14: String registry and voice — one canonical registry with two physical homes: backend-owned answer/gap/label/citation/version-note strings live in `api/rag/messages_vi.py`, UI-owned chrome/operational copy in `web/lib/strings.ts`; the registry enumerates verbatim: brand tagline "Hỏi luật, biết rõ phần nào có căn cứ"; the three labels; the refusal sentence; "Thông tin pháp luật, không phải tư vấn pháp lý." and the extended disclaimer (plus the FR-15 three-point reminder per UX-DR22); "Chưa trả lời được, thử lại" + cause lines; the privacy line "Lịch sử của bạn chỉ bạn xem được. Bạn có thể xóa bất cứ lúc nào."; badges (Còn hiệu lực / Hết hiệu lực / Chưa có hiệu lực / Đang xử lý… / Sẵn sàng / Xử lý lỗi); data-date strings (global "Dữ liệu pháp luật cập nhật đến …", compact "Dữ liệu đến …", old-answer "Trả lời ngày … · dữ liệu đến …" — UI date value backend-supplied; placeholder 01/10/2026; owner finalizes in ~2–3 weeks — OD-2); "Hỏi lại với dữ liệu mới"; Version Note title/body/action strings (`[ASSUMPTION]` — lock before the version story); source metadata "Số hiệu … · Hiệu lực từ …" and PDF action "Mở PDF gốc tại trang của điều này"; the four sample questions; "Không thể hoàn tác"; the first-question data notice; the label-help explanations (UX-DR4); phase strings "Đang tra cứu"/"Đang soạn câu trả lời"; "Điều luật đang được xem xét"; "Bạn đang gặp chuyện gì?" + subline; "Hiểu câu hỏi là:"; "Khoản được trích:"; "Bỏ qua điều hướng"; "Đang xử lý câu trả lời trước"; "Đã có câu trả lời. Nhãn: …"; "Có thể gửi lại"; offline/session/permission/upload/empty/error strings from UX-DR12; dialog titles + "Hủy"; guest composer name "Đăng nhập để đặt câu hỏi"; voice rules (second person "bạn", no certainty synonyms, no "luật không quy định", no emoji beyond the three glyphs, dd/mm/yyyy dates, Vietnamese number grouping, "Chính xác" only inside verbatim law); a copy-lint CI test asserts registry-only strings and forbidden terms.

UX-DR15: Data freshness and Version Notes — the global header date renders the **current corpus build date**, while the compact answer header and the old-answer line render the answer's **stored `corpus_as_of`** (never today's date substituted into an old answer); when the two differ, show both with the old-answer line; the Version Note component (warn-tint, 3px left warn rule) renders only when the backend supplies it, with title "Câu trả lời dựa trên văn bản đã hết hiệu lực", body stating the expiry date and the successor when one exists (never invented; without a successor the body ends after the expiry sentence) and the action "Hỏi lại với luật hiện hành" (starts a new turn, never mutates the old answer, never replaces the trust label); old answers never auto-refresh; expired citations remain openable with the "Hết hiệu lực" badge; no "current"/"updated" claims unless `corpus_as_of` matches the header.

UX-DR16: Data-processing notice (FR-23a) — the notice "Câu hỏi được xử lý qua một số dịch vụ bên thứ ba ngoài Việt Nam và được lưu lại để đánh giá chất lượng. Đừng nhập thông tin cá nhân của người khác." is inline under the composer input on A while the conversation is empty and always in the label-help dialog (owner 2026-12-04); never a blocking modal; informational, not a consent gate.

UX-DR17: Platform constraints — no dark mode/auto dark switch in Project 3; no PWA, no offline answers, no push notifications, no native apps; no third-party analytics, session-replay tools or advertising pixels (architecture-required operational and eval logs remain); browser floor: last two major versions of Chrome, Firefox, Safari, Edge + Android WebView (minimum Chrome 109/WebView 109); no product "copy answer"/"share" buttons (OS screenshot only); Sonner toasts only for admin/account confirmations (bottom-right desktop, bottom-center mobile, ~4 s, dismissible, never covering the composer), never for answers/trust states.

UX-DR18: Eval dashboard (F, optional, parallel workstream) — read-only admin (`editor`/`admin`) view over the Supabase eval tables: minimum schema run date, tier/split, corpus version, config hash, metric name/value; no row actions, no re-run, no mutating controls; route-guard test (non-admin redirected per UX-DR12); stacked cards below 1024 like E; empty state "Chưa có lượt đánh giá nào.", loading skeleton and error state; the full column set is a placeholder until the evaluation owner confirms the report schema; the read path under RLS deny-by-default needs an admin route or admin policies (open item); target before week 3–4 (does not block `api/`).

UX-DR19: Page header, guest home and admin shell — page-header: a slim top bar (owner 2026-12-04): below 1024px and for guests ☰ history (signed in) + brand (+ tagline) + data date + "?" help + account avatar; signed in at ≥1024px data date + "?" + avatar, the brand and tagline moving to the top of the history rail; the domain filter is not in the header but a compact row above the composer input; the avatar opens a 44×44 menu with "Tài khoản" and "Đăng xuất"; the "?" opens the label explanation; non-sticky bar with a measured `--header-h` per DESIGN.md §Layout; admin uses its own shell (fixed 240px sidebar: "Văn bản trong kho" → `/admin`, "Tải văn bản lên" → `/admin/upload`, "Kiểm tra tự động" → `/eval` if F ships; `/admin/documents` redirects to `/admin`; editor and admin have identical rights; roles are granted in the Supabase dashboard — no user-management screen; the admin shell never links to user conversations — no chat-reading screen exists). Guest home: the public variant of A with brand, tagline, data date, "Bạn đang gặp chuyện gì?", the four samples, the legend and the same domain-filter row above the composer button; no history rail and no account menu; the guest composer is a real `<button type="button">` named "Đăng nhập để đặt câu hỏi" (not a fake field) and the send button is a second entry; both stay in the tab order and carry the intended question through auth (prefill, not auto-send).

UX-DR20: Domain filter behavior — wrapped in `role="group"` with `aria-label="Lĩnh vực pháp luật"` and a visible "Lĩnh vực" overline; one active at a time, default "Tất cả"; `aria-pressed` reflects state; arrow keys move within the group; chips form one horizontally scrolling row below ~480px (group scrolls, never the page); selection applies to the next question only (never re-runs or filters an answer already on screen); options come from `GET /v1/domains` (FR-31) — the EXPERIENCE four fixed options ("Dân sự – Gia đình", "Lao động", "Hình sự", "Cư trú") conflict with the corpus-driven list (13 manifest values incl. `khac`) and are an open item.

UX-DR21: Non-Vietnamese question state — when the backend replies "only Vietnamese is supported", the UI renders a plain assistant text turn with no trust label, no citations, no status line and no Answer Status; the backend runs no retrieval (FR-10); exact reply copy is backend-owned (`messages_vi.py`).

UX-DR22: FR-15 persistent reminder — every answer card footer carries the three-point reminder verbatim: (1) legal outcomes may depend on exceptions and facts not given, so important decisions should be checked with a lawyer or the competent authority; (2) the Corpus holds legal texts as originally issued, not consolidated, so later amendments may not be reflected; (3) the product explains what the law says and does not assess the User's own contracts or agreements — together with the disclaimer lines from the registry; rendered persistently, never dismissible.

UX-DR23: Clarifying question state (FR-18, OD-6) — when the pipeline ends with the terminal `clarify` event, the UI renders a neutral assistant text turn with the backend's clarification question (`question_vi`): no trust label, no citations, no status line, no Answer Status; the user's answer is sent as a new turn in the same conversation; the clarification turn is stored with `answer_status=null` and is never re-run; focus stays in the composer for the answer.

### FR Coverage Map

FR1: Epic 2 — Seed the corpus through the same ingest path (known exceptions, verified Article counts)
FR2: Epic 2 — Legal-structure chunking (Part/Chapter/Section/Article/Clause, breadcrumb, recorded merges)
FR3: Epic 2 — Corpus versions and freeze (Qdrant snapshot + git tag + fingerprint; Supabase Storage backup)
FR4: Epic 3 — Repealed law never cited as current (date-window filter + citations; SM-6 script in Epic 4)
FR5: Epic 1 — Auth, roles and route access; Epic 2 portion: admin/editor enforcement + upload/delete accountability (uploaded_by/uploaded_at, doc_events)
FR6: Epic 2 — Upload a text PDF with mandatory metadata + two optional test questions
FR8: Epic 2 — Effective Status computed from Admin-entered dates (never stored, never inferred)
FR9: Epic 2 — List and delete Documents (tombstones for frozen-version members)
FR10: Epic 3 — Ask with progressive feedback (two-phase status, no uncited text; composer prefill + post-auth focus); Epic 1 portion: sign-in-return capture/preserve of question + domain, never auto-sent (Story 1.6)
FR11: Epic 3 — Split the Question into parts with Claim attribution (SM-10)
FR12: Epic 3 — Retrieve the right Articles (Recall@5 per (law_id, article_id); the article-mode scorer in eval_retrieval.py is promoted in this epic, before the week-4 V0 checkpoint)
FR13: Epic 3 — Follow same-Document cross-references (one hop)
FR31: Epic 3 — Filter by domain (applied in the Qdrant filter; domain_limited gap 3.8; UI 3.10)
FR14: Epic 3 — Inline Citation per Grounded Claim (built from check support, never the generator)
FR15: Epic 3 — State exceptions + the persistent 3-point reminder (data portion 3.3: exceptions_prompt on from V0; rendering 3.11; replay 3.13)
FR16: Epic 3 — Per-Claim Grounding Check (different model family; honest failure turn; checker adapter portion 3.1, call_structured 3.1)
FR17: Epic 3 — Answer Status and Trust Summary (✅/⚠️/❌, locked refusal sentence; status.compute pure function in 3.6, compose 3.8)
FR18: Epic 3 — Choose the law version (explicit signals, Version Note, terminal `clarify` event)
FR19: Epic 3 — Minimal follow-up questions (last 3 turns, display-only history)
FR20: Epic 3 — Server-side per-user conversation history (single/all-history deletion anonymizes matching pipeline_log rows, 3.13; account deletion cut 2026-11-13)
FR21: Epic 3 — Responsive web app (320px floor; auth screens built in Epic 1)
FR22: Epic 3 — One-tap Trust Summary explanation
FR23: Epic 3 — Degraded mode when reranking is unavailable (degraded flag 3.6; latency-percentile exclusion is E4)
FR23a: Epic 3 — Data notice before the first Question
FR24: Epic 4 — Run the pipeline for evaluation through the exact /v1/ask endpoint (E3 portion: debug/stop_after/eval gating on the endpoint; E4: runner, tiers, record)
FR25: Epic 4 — Eval Mode for true/false and multiple-choice
FR26: Epic 4 — Log every run (provenance, timings, tokens, cost)
FR27: Epic 4 — Compute metrics with tiered grading (Wilson/bootstrap, key facts, citations)
FR28: Epic 4 — Grading by an AI judge, calibrated by the author (blind, seeded, human–AI kappa)
FR29: Epic 4 — Protect the Test Set (one confirmatory run, freeze tag)
FR30: Epic 4 — Split/freeze verification (data already frozen; verify scripts + freeze gating)
FR32: Epic 1 — One data contract (Pydantic → OpenAPI → generated TS types; CI diff)
FR33: Epic 4 — Four evaluation tiers (smoke 24 / dev 527 / gate 527 / test 1,039)
FR34: Epic 4 — Cost-controlled eval runner (stage cache, stop_after, off-peak, budget) (E3 portion: stop_after handling + no-op cache seam; E4: real stage cache + keys)
FR35: Epic 4 — Structured-output robustness (Pydantic validation, one retry, parse-failure paths) (E3 portion: call_structured helper in 3.1)
FR36: Epic 4 — Question taxonomy and gold format (schema.py enforces; draft items rejected)
FR37: Epic 3 — Question date in the pipeline (resolve, build_filter, effective_status_at); verify_dates in Epic 4
FR38: Epic 4 — Cheap refusal baselines B_thr and B_prompt (X-Eval-Key only) (E3 portion: presets 3.2 + gate stage 3.6 with fixture threshold; E4: Dev tuning + comparisons)
FR39: Epic 4 — Legal reference date and the two eval scopes (SM-2 exception on all 63 Test items; demo date string rendered in Epic 3)
E4-metrics: Epic 4 — SM-4/SM-5/SM-7/SM-8/SM-10/SM-11/SM-12/SM-C2/SM-C3 scripts + SM-6 status script + no-diacritics Dev report (FR-10) + per-arm latency percentiles + grading + stage cache
NFR1: Epic 1 — Access control (RLS, caller matrix, service-role isolation)
NFR2: Epic 3 — Responsiveness and latency (measured by the Epic 4 scripts)
NFR3: Epic 4 — Cost (free tiers + ≈20–30 USD model budget + eval ≈27–33 USD)
NFR4: Epic 4 — Storage and index capacity (week-6 checkpoint measurement story, moved from Epic 2)
NFR5: Epic 4 — Reproducibility (rerun from logged records)
NFR6: Epic 2 (foundation: Embedder port + adapter + models.yaml) + Epic 3 (bake-off simplified: research selection + optional 2–3-candidate Dev trial, owner 2026-10-22)
NFR7: Epic 4 — Demo availability (wake checklist, recorded demo, rehearsal)
NFR8: Epic 2 — Rebuildable index (rebuild without re-embedding + sync_check)
UX-DR1: Epic 1 — Design token layer (palette, typography, spacing, radius)
UX-DR2: Epic 1 — WCAG contrast baseline
UX-DR3: Epic 1 (auth subset: auth-card, form-field, error-alert) + Epic 2 (admin set) + Epic 3 (citizen set) — 32-component library
UX-DR4: Epic 3 — Trust label system
UX-DR5: Epic 3 — Gap block and refusal language
UX-DR6: Epic 3 — Streaming progress UX
UX-DR7: Epic 3 — Citation chips and source viewer
UX-DR8: Epic 3 — Responsive layout system
UX-DR9: Epic 1 (G1–G5 + minimal sign-out) + Epic 3 (G6 account)
UX-DR10: Epic 3 — Conversation history UX
UX-DR11: Epic 2 — Admin surfaces (upload D, documents table E, search-check badge)
UX-DR12: Epic 3 — State patterns coverage (Epic 2 portion: admin permission-denied/offline/session-expired states on D/E)
UX-DR13: Epic 3 — Interaction primitives and accessibility floor (gồm `<html lang="vi">` + focus rules; Epic 1 không phủ mục nào; Epic 2 portion: table `<caption>`/`th scope="col"` + focusable scroll wrapper cho documents table)
UX-DR14: Epic 3 — String registry and voice (backend messages_vi.py + web strings); Epic 2 portion: admin strings batch 2 (owner-approved 2026-10-21): "Bỏ chọn tệp", "Điều mong đợi", "Kho văn bản đã đầy. Hãy xóa bớt văn bản trước khi tải lên.", "Văn bản đang được xử lý, chưa thể xóa.", "Đã xử lý xong văn bản.", "Đã xóa văn bản.", "Xóa văn bản “[tên]”?", "Kiểm tra tìm kiếm: 2/2 đạt ✓ ổn định"/"1/2 cần kiểm tra", admin page-list "N trang của tài liệu này chưa được lập chỉ mục"; Epic 3 portion: registry batch 3 (owner-approved 2026-10-22): "Mỗi ý dưới đây kèm điều luật được trích để bạn tự đối chiếu.", "Có căn cứ về {found}. Chưa tìm thấy quy định về {missing}.", "Không tìm thấy quy định trong các văn bản đã tra cứu về {topic}.", "Không tìm thấy quy định trong các văn bản đã tra cứu, nên hệ thống không đưa ra câu trả lời hay con số nào cho câu hỏi này.", "Bạn nên hỏi"/"Nên hỏi:", FR-15 reminder ba điểm (bản dịch owner-lock): "Kết quả pháp lý có thể phụ thuộc vào ngoại lệ và các tình tiết chưa được cung cấp, nên với quyết định quan trọng, bạn nên kiểm tra với luật sư hoặc cơ quan có thẩm quyền." / "Kho văn bản lưu văn bản pháp luật nguyên bản, không phải bản hợp nhất, nên các sửa đổi sau có thể chưa được phản ánh." / "Sản phẩm giải thích quy định của pháp luật; sản phẩm không đánh giá hợp đồng hay thỏa thuận của bạn.", label help: "Đủ căn cứ — mọi ý đều có trong điều luật được trích." / "Một phần — có phần chưa tìm thấy căn cứ, được nêu rõ." / "Không đủ căn cứ — hệ thống không đoán, chỉ gợi ý nên hỏi ở đâu." + "Đủ căn cứ nghĩa là mọi ý trong câu trả lời đều có điều luật được trích làm căn cứ. Nhãn này không có nghĩa là câu trả lời đúng cho mọi trường hợp của bạn.", status line: "Đã tra N điều luật · Dựa trên N điều luật được trích" / refused "Đã tra N đoạn trong M văn bản · Không tìm thấy quy định trong các văn bản đã tra cứu" / zero "Không tìm thấy văn bản nào liên quan trong kho đã tra cứu.", "Ngoại lệ cần lưu ý", "NGUỒN ĐANG XEM", "Tài liệu đã bị xóa", "Chưa tìm thấy căn cứ", "Hệ thống đã tra những văn bản nào?", account: "Tài khoản", "Đăng xuất", "Đổi mật khẩu", "Xóa tài khoản", "Mật khẩu hiện tại", "Mật khẩu mới", "Nhập lại mật khẩu mới", "Mật khẩu hiện tại không đúng", non-VN reply: "Hệ thống hiện chỉ trả lời câu hỏi bằng tiếng Việt.", domain_limited: "Câu trả lời chỉ dựa trên các văn bản trong lĩnh vực đã chọn."
UX-DR15: Epic 3 — Data freshness and Version Notes
UX-DR16: Epic 3 — Data-processing notice
UX-DR17: Epic 1 — Platform constraints (partial: light-only, no PWA/push/native, no analytics, browser floor; toast policy → Epic 2/3 stories)
UX-DR18: Epic 4 — Eval dashboard F (optional, read-only)
UX-DR19: Epic 2 (admin shell) + Epic 3 (page-header, guest home)
UX-DR20: Epic 3 — Domain filter behavior
UX-DR21: Epic 3 — Non-Vietnamese question state
UX-DR22: Epic 3 — FR-15 persistent reminder
UX-DR23: Epic 3 — Clarifying question state
§9.2-V4: Epic 5 — Query rewrite + hardened follow-ups (presets `V5a_v4`/`V5b_v4`/`V6_v4`)
§9.2-dates: Epic 5 — Version inference from event dates (FR-18 extension)
§9.2-tables: Epic 6 — Table handling via vision LLM at ingest (corpus v2)
§9.2-grading100: Epic 6 — Grading extended to 100+ answers, AI-judged and human-calibrated (FR-28)
§9.2-testexp: Epic 6 — Thesis-phase Test experiment on corpus v2, retrieval over the full question pool (FR-29)
§9.2-comprehension: Epic 6 — User comprehension check of the Trust Summary (~5 citizens)
§9.2-generality: Epic 6 — Generality check on university academic regulations (~20 self-written questions)
§9.2-optional: Epic 5 + Epic 6 — Optional arms (contextual xref retrieval, offline reranker, cross-law xrefs, challenge set, GraphRAG) — only if time remains

## Epic List

### Epic 1: Accounts & Trusted Foundation
A visitor can register, verify their email, sign in, reset their password and sign out; roles (`user`/`editor`/`admin`) gate route access; the app runs on provisioned platforms (Vercel, Cloud Run + Job, Supabase prod/dev, Qdrant, secrets, CI) with one generated, type-safe data contract and the design-token foundation.
**FRs covered:** FR-5, FR-32 (NFR-1; UX-DR1, UX-DR2, UX-DR9 G1–G5, UX-DR17)

### Epic 2: Corpus & Accountable Document Management
**FRs covered:** FR-1, FR-2, FR-3, FR-6, FR-8, FR-9 (NFR-8; UX-DR11, UX-DR19 admin shell, UX-DR3 admin set)

### Epic 3: Citizen Q&A with Trust Labels
A signed-in citizen asks legal questions in Vietnamese on phone or desktop, follows the two-phase progress, and receives an answer in which every Claim carries a Citation, labeled ✅/⚠️/❌ with gaps named honestly, sources openable, Version Notes, a domain filter and server-side conversation history. The pipeline realizes the ablation ladder V0→V5b through the one endpoint. (UJ-1)
**FRs covered:** FR-4, FR-10, FR-11, FR-12, FR-13, FR-14, FR-15, FR-16, FR-17, FR-18, FR-19, FR-20, FR-21, FR-22, FR-23, FR-23a, FR-31, FR-37 (NFR-2, NFR-6; UX-DR4–UX-DR8, UX-DR10, UX-DR12–UX-DR16, UX-DR20–UX-DR23, UX-DR3 citizen set, UX-DR9 G6, UX-DR19 page-header/guest home, UX-DR14 both string homes)

### Epic 4: Evaluation Harness & Ablation Evidence
The Operator runs any question through the exact endpoint the UI calls at every Rung and Baseline Arm (B0, B1, B_thr, B_prompt), gets paired metrics with 95% CIs across four tiers with cost control, blind AI-judge grading with a human calibration sample, and the one confirmatory Test run that supports the thesis claim. (UJ-3)
**FRs covered:** FR-24, FR-25, FR-26, FR-27, FR-28, FR-29, FR-30, FR-33, FR-34, FR-35, FR-36, FR-38, FR-39 (NFR-3, NFR-4, NFR-5, NFR-7; UX-DR18; SM-1..SM-12, SM-C1..SM-C3 realized here)

### Epic 5: Hardened Conversation & Deep Version Handling (thesis phase)
A citizen holds a natural multi-turn conversation — the system rewrites queries with conversation context (V4) — and asks about law versions tied to past events ("before the new law took effect"), with the same trust labels, Version Notes and citations as Project 3. Follow-up quality is reported on `new_everyday_followup`.
**FRs covered:** PRD §9.2 (V4 query rewrite, event-date version inference); extends FR-18 (event-date inference) and FR-19 (V4 replaces the minimal follow-up handling); presets `V5a_v4`/`V5b_v4`/`V6_v4`; optional: cross-law cross-references, contextual retrieval for xref chunks (only if the V3 error analysis shows missing context)

### Epic 6: Generality Evidence & Final Experiment (thesis phase)
The thesis claim generalizes beyond law: corpus v2 adds a university's academic regulations (with vision-LLM table handling at ingest), the separate thesis-phase Test experiment runs on corpus v2 with retrieval over the full question pool, grading (AI-judged, human-calibrated) extends to 100+ answers, and about 5 citizens check their comprehension of the Trust Summary.
**FRs covered:** PRD §9.2 (table handling, grading 100+, the thesis Test experiment on corpus v2, the user comprehension check, the generality check with ≈ 20 self-written questions); extends FR-28 (100+) and FR-29 (separate experiment); optional: challenge set by an outsider, offline Vietnamese reranker, GraphRAG/agentic RAG

**Planning notes:** epic dependencies — E2 ← E1 (auth/admin + platforms), E3 ← E1 (auth + contract) + E2 (seeded corpus), E4 ← E3 (endpoint) + E2 (corpus versions), E5 ← E3 (V3 pipeline), E6 ← E2 (ingest) + E3 (V5) + E4 (harness); the epics overlap on the calendar (E1+E2 weeks 1–3, E3 weeks 2–8, E4 weeks 4–10; E5+E6 run in the 5–6-week thesis phase after Project 3). Story creation (step 3) targets ≈ 30–35 stories for Epics 1–4 consolidated from the ≈ 41 estimated units, each sized 1–2 days with ±50% day estimates (PRD OQ1), each with testable Given/When/Then ACs, no story depending on a later story within its epic, and slip-order tags on cuttable stories (PRD §7). Epic 5–6 stories are marked *thesis-phase — rough; re-validate when the phase approaches* (their requirements are deliberately less specified: V4 internals deferred in the architecture, corpus v2 not frozen, the generality question set not yet written). Owner decisions from the party roundtable (2026-10-20): (1) the week-1–2 bake-off is simplified to a research-agent-driven model selection plus an optional 2–3-candidate trial on the Dev slice — models stay swappable behind the NFR-6 adapters, and a same-dimension swap is config-only while a dimension change costs one re-embed + rebuild; (2) the UI base stays the frozen shadcn/ui stack — polish comes from the UX-DR token layer, not from the library; (3) the freeze-gate scripts already exist — `work/scripts/eval_v2/verify_split.py` and `work/tools/verify_dates.py` — and are wired into the CI in Epic 1 (run from `work/` with `python scripts/eval_v2/verify_split.py` and `python tools/verify_dates.py`; both exit 0 on the frozen set, verified 2026-10-20); (4) the Recall@5 article-mode scorer (eval_retrieval.py promotion, AD-14) moves into Epic 3's first retrieval story so the week-4 V0 number is measurable — Epic 4 keeps the remaining metrics, paired comparisons and grading. (5) Calendar decision (owner 2026-10-21): a second dev agent implements Epics 1–2 in parallel with the owner — PRD §7 checkpoints unchanged; the 30–35 story target is re-based to ≈ 38–42 stories across Epics 1–4 (E1 = 7 stories / 13.5 days, E2 = 14 stories / 23 days after review fixes). (6) Epic 2 decisions (owner 2026-10-21): `succeeds_law_id` + old-document expiry for "Thay thế cho"; per-question search-check badge ("2/2 đạt"/"1/2 cần kiểm tra"); fixed-layout eval-only exemption from the merged-Article rule; verify-stage staging-inclusive filter exception (AD-5); 507 `storage_full` in the contract; failed state shown from `ingest_jobs` (no failed Document row); 283/2026/NĐ-CP added to the FR-1 known exceptions. (7) Epic 3 execution decisions (owner 2026-10-22): the week-2 bake-off and week-4 V0 checkpoints run on `work/` fixtures (fulltext cache + dev.json + FixtureSearchIndex) until the 2.4 seed lands; slips #2/#3/#4/#5/#6 are pre-cut (story ACs marked accordingly); the second dev works corpus-first (ingest/seed before admin UI); E3 owns the week-4 30-request latency measurement (owner 2026-11-03: reduced from 100) (first status <3 s, p50/p95, stage cache off) — E4 keeps per-arm percentiles + cold start; E3 stays 14 stories with raised estimates (~33 days after pre-cuts; E4 gets 3–7 stories within the 38–42 target). (8) Contract additions approved in one package (owner 2026-10-22): layout `none` for B0 (and formerly B2, removed 2026-10-30), `xref_cap` + named pool sizes, preset metadata `thesis_phase`/`tuned` outside `RungConfig`, codes `rung_not_available` (409) / `unknown_rung` (422) / `eval_mode_unavailable` (400) / `conversation_busy` / `deletion_in_progress` (409), `final` fields (message_vi, trust_summary.label, status_counts, interpretation, documents_searched, corpus_as_of), `claim.kind`, `clause_span`/`pdf_url` on `/v1/articles`, `/v1/domains` shape, ER columns (`conversations.title`, `messages.error_code`/`answer_payload`, `corpus_versions.built_at`). (9) FR-19 resolved: client-sent history authoritative for Project 3 (owner 2026-10-22). (10) FR-18 detector rule accepted as `[ASSUMPTION]`: a year is a signal only next to a law name or document number (owner 2026-10-22). (11) Source-viewer badge shows current status (today ICT) as a "current status" view with Version Note explaining old-answer context (owner 2026-10-22). (12) Registry batch 3 approved (owner 2026-10-22) — full strings in the UX-DR14 coverage row. (13) Thesis Test pool decision (owner 2026-10-21): option (b) — the thesis Test experiment retrieves over the full question pool including the `eval_v2` Test side, retrieval-only (`llm_side=none`); LLM/answer confirmatory work stays on the thesis sets; "the Test Set runs once" is clarified to "once per confirmatory experiment/corpus version"; FR-29/PRD §9.2/compass/AGENTS.md updated together.

## Epic 1: Accounts & Trusted Foundation

A visitor can register, verify their email, sign in, reset their password and sign out; roles (`user`/`editor`/`admin`) gate route access; the app runs on provisioned platforms (Vercel, Cloud Run + Job, Supabase prod/dev, Qdrant, secrets, CI) with one generated, type-safe data contract and the design-token foundation.

### Story 1.1: Platform Provisioning & Environments

As a **Operator (Vượng)**,
I want all platforms provisioned and connected — Supabase `dev` + `prod`, Qdrant cluster, Vercel project, Cloud Run service + job (placeholder image), Artifact Registry, service accounts, per-environment secrets, private Storage bucket and the warm-ping scheduler,
So that every later story has somewhere to deploy, test and index.

**FRs:** prerequisite cho FR-5/FR-32 · **NFRs:** NFR-7 (chỉ warm ping; checklist đầy đủ thuộc Epic 4) · **Estimate:** ~2 days (±50%) · **Slip:** never cut

**Acceptance Criteria:**

**Given** tài khoản Supabase đã có
**When** tôi tạo project
**Then** tồn tại hai project riêng biệt `dev` và `prod` — `dev` dùng ngay, `prod` đứng chờ demo; trên cả hai: Auth bật, email confirmation bật, mật khẩu tối thiểu 8 ký tự, resend throttling 60 giây; SMTP của Supabase được cấu hình bằng email của owner, dùng cho cả `dev` và `prod` (không dùng Mailtrap/Brevo/Resend; owner-approved 2026-10-23); redirect URLs dạng wildcard theo path `http://localhost:3000/**` + `https://<prod-domain>/**` (Supabase khớp cả path — links `/auth/login**` và `/auth/reset-password**` phải được honor)

**Given** tài khoản Qdrant Cloud đã có
**When** tôi tạo cluster free
**Then** cluster tồn tại; quy ước tên collection `{version}__{layout}__{tokenizer}` với prefix môi trường `dev__`/`test__` cho mọi thứ không phải live được ghi vào docs; guard chặn code dev chạm collection `live__` được thực thi bởi config-load test ở Story 1.2

**Given** tài khoản Vercel đã có
**When** tôi tạo project và link repo GitHub
**Then** project tồn tại; danh sách origin cho phép ghi lại: `http://localhost:3000`, domain Vercel production, preview pattern giới hạn đúng project này (không bao giờ `*.vercel.app` mở toang)
**And** env public được khai báo: `NEXT_PUBLIC_SUPABASE_URL` + `NEXT_PUBLIC_SUPABASE_ANON_KEY` (giá trị công khai, khác hẳn các secrets bị cấm); mục kiểm tra env Vercel không chứa service-role material nằm trong checklist AC cuối

**Given** tài khoản Google có billing
**When** tôi tạo tài nguyên ở region `asia-southeast1`
**Then** tồn tại: Artifact Registry repo, Cloud Run service `api` + Job `ingest` deploy image placeholder `us-docker.pkg.dev/cloudrun/container/hello` (thay bằng image thật ở 1.2), service account cho API chỉ có `roles/run.invoker`, Cloud Scheduler job cron `*/5 * * * *` gọi `GET /healthz` với OIDC token của service account đó; việc xác nhận ping đầu tiên trả 200 thuộc Story 1.2

**Given** các project đã có
**When** tôi cấu hình Storage + Secret Manager
**Then** bucket Storage private tồn tại (public access tắt, chỉ signed URL); mỗi môi trường có Secret Manager riêng chứa `X-Eval-Key`, model API keys, và service-role key Supabase của chính môi trường đó; không secret nào nằm trong môi trường Vercel/web

**Given** tất cả AC trên đã làm
**When** tôi đi qua checklist
**Then** mỗi mục có bằng chứng kiểm được (một dòng PASS/FAIL + console output); báo cáo timestamp được lưu làm T-0 evidence

### Story 1.2: Repository Scaffold, Migrations Runner & CI

As a **Developer**,
I want the repo scaffolded đầy đủ theo layout architecture (gồm `api/app/routes/` với `GET /healthz`), migrations chạy idempotent qua ledger, và CI 5 job kiểm tra mọi change rồi deploy main an toàn với `--no-traffic` + promote sau healthz,
So that code merged to main reaches production automatically and safely.

**FRs:** CI wiring cho FR-30/FR-32/FR-37 · **NFRs:** — (NFR-1 thuộc Story 1.7) · **Estimate:** ~2.5 days (±50%) · **Slip:** never cut

**Acceptance Criteria:**

**Given** git repo local đã init
**When** tôi scaffold và push lên GitHub
**Then** `tests/test_repo_layout.py` liệt kê đủ các path bắt buộc — `web/app/` (shell + route `/` placeholder), `web/lib/`, `web/components/`, `web/tests/`, `web/e2e/`, `api/app/routes/` (route đầu tiên: `GET /healthz` trả 200), `api/app/deps/auth.py`, `api/rag/` (gồm `stages/`, `ingest/`), `api/adapters/`, `api/config/`, `api/prompts/`, `api/db/migrations/`, `api/tests/`, `api/Dockerfile`, `eval/` (runner, tools, grading, runs, questions), `scripts/`, `corpus/` (rỗng; manifest copy thuộc Epic 2), `work/` giữ nguyên — và test pass; version pin: `pyproject.toml` `requires-python == 3.12` (work/ vẫn 3.14), Dockerfile khóa FastAPI 0.159.1 / Pydantic 2.14.1 / qdrant-client 1.20.0 / supabase-py 2.33.0, `package.json` khóa Next.js 16.4.2 / Tailwind 4.3.3 / openapi-typescript 7.13.0

**Given** thư mục migrations với fixture `0001_bootstrap.sql` + `0002_alter_bootstrap.sql`
**When** tôi chạy `scripts/migrate.py --dir api/db/migrations` hai lần liên tiếp
**Then** lần đầu apply theo thứ tự và ghi tên file vào bảng `schema_migrations`; lần hai apply 0 migration, exit 0, không đổi gì; file `9999_bad.sql` cố tình lỗi làm deploy abort non-zero và không revision mới nào nhận traffic; CI deploy job chạy migrations trước `gcloud run deploy` (không phải container startup)

**Given** một push hoặc PR
**When** GitHub Actions chạy
**Then** 5 job thực thi: (a) `unit` — api/tests + eval/tools/tests (gồm work/tools/tests) + web tests, số test collected > 0, python 3.12; (b) `contract` — placeholder tự vô hiệu: exit 1 ngay khi `contracts.py`/`openapi.json` xuất hiện mà chưa nối diff thật (Story 1.3 thay thế); (c) `data-gates` — strip `\r` rồi check `work/questions/eval_v2/FREEZE.sha256`, chạy `cd work && python scripts/eval_v2/verify_split.py` và `cd work && python tools/verify_dates.py`; (d) `index-sync` — neutral-skip rõ ràng đến khi script + collection `test__` tồn tại (Epic 2 thay thế); (e) `retrieval-gate` — neutral-skip đến khi scorer Epic 3 có; 5 job là required checks trên main, fail chặn merge kèm link log bước lỗi, retry 1 lần chỉ cho bước network

**Given** merge vào main
**When** CI deploy job chạy
**Then** build image gắn `GIT_COMMIT`, deploy `--no-traffic` lên Cloud Run service + job (target: stack prod với env vars + secrets prod từ Secret Manager — stack `dev` dùng cho test/local), chỉ promote sau khi `GET /healthz` trả 200; deploy lỗi thì revision cũ vẫn phục vụ (test bằng image fail có chủ đích); Vercel deploy main độc lập — assert commit SHA của production deployment bằng commit trigger; push branch ≠ main không tạo Cloud Run revision nào

**Given** service đã deploy
**When** tôi kiểm các wiring từ 1.1
**Then** middleware CORS dùng origin từ env (localhost:3000 + Vercel production + preview regex theo project) — preflight từ origin lạ không có header ACAO; lần chạy scheduler đầu tiên trả 200 (xác nhận qua `gcloud scheduler jobs describe`/logs); `scripts/wake_services.py` tồn tại: ping Supabase, kiểm cluster Qdrant, gọi `/healthz`, check nào fail thì in tên dependency và exit non-zero; config-load test: env dev từ chối collection `live__`

### Story 1.3: One Data Contract

As a **Developer**,
I want toàn bộ model contract định nghĩa một lần bằng Pydantic trong `api/rag/contracts.py` — 10 event với grammar invariants, `AskRequest` với defaults + validation, `meta` mang đầy đủ provenance — xuất `openapi.json` + sinh `web/lib/api-types.ts` ổn định, với CI diff + oasdiff breaking gate,
So that web và eval không bao giờ trôi khỏi contract của backend.

**FRs:** FR-32 (contract + provenance; quy tắc "web chỉ render, không sửa nội dung" thuộc story answer-card ở Epic 3) · **Estimate:** ~1.5 days (±50%) · **Slip:** never cut

**Acceptance Criteria:**

**Given** Story 1.2 đã merge và chưa có module contract nào
**When** tôi viết `api/rag/contracts.py`
**Then** tạo đủ: `AskRequest` (question, `history[≤3]` — đánh dấu provisional chờ quyết định client-sent vs server-read, domain, rung, corpus_version, question_date, debug, eval_mode, stop_after, stage_cache; defaults `rung="prod"`, `corpus_version="live"`, `debug=false`, `stage_cache=false`, `domain=null` = "Tất cả"; validation 422 cho rung/stop_after sai enum, history > 3, thiếu question, question_date không ISO), các model event `meta/status/parts/retrieved/claim/gap/final/clarify/debug/error` + model dùng chung `Citation`/`Part`/`Usage`; chạy `scripts/export_openapi.py` → `api/openapi.json`; npm script `gen:types` trong `web/package.json` sinh `web/lib/api-types.ts` bằng openapi-typescript **7.13.0**; hai lần export liên tiếp byte-identical (sorted keys, không timestamp)

**Given** các model trên đã có
**When** tôi chạy `api/tests/test_stream_contract.py` (schema half) + `eval/tests/test_contract.py` (validate SSE fixture đã ghi)
**Then** `type` là discriminator đúng 10 literal; mọi event mang `type/schema_version/request_id/seq` (seq tăng 1-based toàn cục); grammar `meta → status/parts → retrieved → claim/gap → đúng một terminal trong {final, clarify, error}`, debug trước terminal, không có `error` sau `claim` đầu; `clarify` không có answer_status; `error` có `{code, message_vi, retryable}`; `meta` chứa đủ `rung, config_hash, git_commit, corpus_version, question_date, question_date_source, observe_only`; `final.usage` có mặt; `schema_version` bắt đầu từ 1, có owner

**Given** CI job `contract` đã nối diff thật
**When** một PR đổi `contracts.py`
**Then** job fail nếu types/openapi.json không được sinh lại (git diff --exit-code); job `oasdiff breaking` fail khi PR có thay đổi breaking (định nghĩa: xóa field/event, đổi type, xóa enum value, thêm required field) mà `schema_version` không tăng; ESLint rule fail nếu tên contract (`AskRequest`/`AskEvent*`/`Citation`/`Part`/`Usage`) bị khai báo ngoài `web/lib/api-types.ts` hoặc import từ nơi khác; `tsc --noEmit` trên web/ xanh; quy tắc parser SSE từ chối `schema_version` lạ được ghi tại đây (implement ở Epic 3)

### Story 1.4: Design Token Layer & Contrast Baseline

As a **Frontend developer** (và mọi story UI sau này),
I want the full design-token layer — brand palette, 15-level typography scale, spacing/radius scales, self-hosted Vietnamese-subset fonts — mapped onto shadcn/ui CSS variables in `web/app/globals.css`, with the WCAG contrast pairs as a required-CI regression test and the platform constraints configured,
So that every later screen inherits one visual system and no new pairing can silently break accessibility.

**UX-DRs:** UX-DR1, UX-DR2, UX-DR17 (phần light-only/PWA/push/analytics/budget) · **Estimate:** ~1.5 days (±50%) · **Slip:** never cut

**Acceptance Criteria:**

**Given** scaffold 1.2 đã merge
**When** tôi chạy `shadcn init` và viết `globals.css`
**Then** `components.json` tồn tại; mọi token DESIGN.md tồn tại đúng giá trị — gồm `surface #FFFFFF` và `surface-muted #F7F8F6` — và mapping tới các biến shadcn được đặt tên rõ (`--background`, `--foreground`, `--card`, `--popover`, `--primary`, `--primary-foreground`, `--secondary`, `--muted`, `--muted-foreground`, `--border`, `--input`, `--ring`, `--destructive`, `--destructive-foreground`, `--radius`, cộng custom `--color-*` cho ok/warn/refuse/highlight/gap-border); một test assert đủ mapping

**Given** thang typography
**When** `globals.css` được áp dụng
**Then** cả 15 mức khớp bảng DESIGN.md (family/size/line-height/weight/letter-spacing — gồm display -0.01em, overline +0.04em); floors: body ≥16px ở viewport 360, caption ≥12px

**Given** font stacks
**When** app tải trang
**Then** Be Vietnam Pro + Noto Serif self-hosted dạng woff2 **subset sẵn dải ký tự tiếng Việt** (artifact + toolchain subsetting được đặt tên cụ thể), preload `font-display: swap`; fonttools cmap test assert các codepoint tiếng Việt (đ/Đ + tổ hợp dấu); Playwright assert không request nào tới `fonts.googleapis.com`/`fonts.gstatic.com` và mọi `@font-face` là same-origin

**Given** thang spacing + radius
**When** component tham chiếu token
**Then** đủ token theo key + value — spacing 1..16 (4px unit), gutter-mobile/tablet/desktop, content-max, reading-max, history-rail, qa-min, **`source-panel-min` 380** và **`source-panel-max` 520** (hai token riêng), touch-target, composer-min, min-viewport, design-target; radius xs/sm/md/lg/xl/2xl/sheet/full — test đặt tên assert từng token

**Given** bảng 26 cặp contrast của DESIGN.md
**When** job CI required chạy trên mọi push/PR
**Then** test tính contrast từ CSS variables thực tế bằng công thức WCAG relative luminance và assert **đúng tỷ lệ từng cặp như đã ghi** (không dùng sàn chung 4.5/3); sai lệch là fail chặn merge; divider/border nằm dưới 3:1 đúng vai trò trang trí

**Given** ràng buộc UX-DR17
**When** app được cấu hình
**Then** light mode only (không dark tokens/auto switch); không PWA/service worker/manifest registration; không push notifications; không native app; không analytics/session-replay/ad pixels — kiểm bằng allowlist dependency/URL + e2e network assertion; browser floor ghi docs

**Given** token layer đã có
**When** lint chạy
**Then** rule fail nếu có hex/rgb/oklch literal ngoài `globals.css` (kể cả Tailwind arbitrary `bg-[#…]`) và nếu có `var(--token)` chưa định nghĩa

**Story notes:** toast policy + no-copy/share → Epic 2/3 stories sở hữu; `<html lang="vi">` thuộc UX-DR13 → Epic 3; UX-DR17 phủ một phần tại Epic 1.

### Story 1.5: Sign-up & Email Verification (G1–G2)

As a **visitor (chị Lan)**,
I want to register with email + password (min 8 chars), confirm my email, and resend the confirmation link,
So that I can create the account that lets me ask questions.

**FRs:** FR-5 · **UX-DRs:** UX-DR9 (G1–G2), UX-DR3 (auth subset) · **Estimate:** ~2 days (±50%) · **Slip:** never cut

**Acceptance Criteria:**

**Given** chưa có tài khoản
**When** tôi mở `/auth/register`
**Then** auth-card max 420px, padding 24, radius 2xl, brand, h1 "Đăng ký"; form-field label trên, min-height 44, radius md, border-strong, focus ring primary, error text 12px, required marker chữ; password show/hide có label + autocomplete `new-password`; nút primary full-width min 48px; secondary link "Đăng nhập" → `/auth/login`; conformance test so với DESIGN Components auth-card/form-field

**Given** email hợp lệ (trim + lowercase trước validate) + mật khẩu 8 ký tự đúng biên
**When** tôi submit
**Then** Supabase Auth tạo user; migration `0003_profiles.sql` tạo profiles với `role='user'` qua trigger **SECURITY DEFINER** (search_path pinned) và **bật RLS deny-by-default ngay trong migration này**; custom-access-token hook đưa role vào JWT tại `app_metadata.user_role` (E1); email confirmation gửi qua Supabase SMTP (kiểm tra thủ công, CI không assert gửi mail); UI → G2

**Given** mật khẩu < 8 ký tự
**When** tôi submit
**Then** inline "Mật khẩu cần ít nhất 8 ký tự" gắn field (`aria-describedby`); 7 ký tự reject, 8 accept; không tạo tài khoản

**Given** email đã tồn tại hoặc chưa tồn tại (confirmation đang bật)
**When** tôi submit
**Then** hai trường hợp cho **kết quả hiển thị, status, redirect giống hệt nhau** — đều dẫn tới G2; không lộ tồn tại; string lỗi chung "Không tạo được tài khoản. Kiểm tra email hoặc đăng nhập." (`[ASSUMPTION]`, registry) chỉ xuất hiện ở đường lỗi mạng; test so sánh hai trường hợp

**Given** email sai định dạng
**When** tôi submit
**Then** inline "Email không hợp lệ." (registry) gắn field, focus, không gọi Supabase

**Given** màn G2 đang hiển thị
**When** tôi quan sát
**Then** có title, hướng dẫn, email đang xác nhận, nút resend, link quay lại đăng nhập, region status milestone

**Given** nút resend trên G2
**When** tôi bấm
**Then** nút `aria-disabled="true"` (giữ focus) 60s kèm countdown hiển thị, milestone 30s/10s announce qua `role="status"`; sau 60s label thành "Gửi lại link" và region announce "Có thể gửi lại"; server throttle 60s (đặt ở 1.1): resend trong 60s bị reject phía server, sau 60s được phép — cả ba observable được test

**Given** form đang submit hoặc mạng lỗi
**When** xảy ra
**Then** spinner, `aria-disabled`, focus giữ, fields hiển thị, không layout shift; lỗi mạng → error-alert "Không kết nối được. Kiểm tra mạng và thử lại." (registry)

**Given** CI job `integration` (định nghĩa tại story này — required, chạy trên project dev với secrets Supabase dev)
**When** chạy trên mọi push/PR
**Then** fail (không skip) khi thiếu secret hoặc thiếu test file; assert trên user tạo qua admin API: hàng profiles tồn tại (RLS đã bật), REST 401/403, JWT có `app_metadata.user_role` đúng; gửi email và resend là kiểm tra thủ công; không `continue-on-error`, không guard `if: secrets`

**Given** dependency web
**When** cài đặt
**Then** `@supabase/supabase-js` được pin trong `web/package.json`; `NEXT_PUBLIC_SUPABASE_URL`/`ANON_KEY` đã khai trong checklist 1.1 (giá trị công khai)

### Story 1.6: Login, Password Reset & Lossless Return (G3–G5)

As a **registered visitor**,
I want to sign in (and return to the exact question I was typing), recover a forgotten password, and reset it from the email link,
So that getting into the app never loses what I was doing.

**FRs:** FR-5, FR-10 (phần Epic 1: giữ câu hỏi + domain, không auto-send) · **UX-DRs:** UX-DR9 (G3–G5 + sign-out tối thiểu) · **Estimate:** ~2 days (±50%) · **Slip:** never cut

**Acceptance Criteria:**

**Given** màn `/auth/login`
**When** tôi nhập sai thông tin
**Then** "Email hoặc mật khẩu không đúng" gắn form (`role="alert"`), focus field đầu; anti-enumeration test: email đã biết vs chưa biết cho status/DOM/redirect giống hệt nhau

**Given** email chưa xác nhận
**When** tôi đăng nhập
**Then** "Email chưa được xác nhận, gửi lại link?" + resend với đúng throttle 60s/countdown/milestones như G2

**Given** đăng nhập thành công
**When** auth redirect chạy
**Then** role đọc từ JWT `app_metadata.user_role` (hook của 1.5) — không đọc profiles qua client; **nếu có draft giữ trong sessionStorage → mọi role về A** (prefill không auto-sent — Epic 3 render); không có draft → `user` về `/`, `editor`/`admin` về `/admin` — route placeholder `/admin` được tạo ở story này (heading + nhãn role + nút Đăng xuất)

**Given** cơ chế draft
**When** guest vào (guest home Epic 3 nối dây; mechanism + unit test ở đây)
**Then** key sessionStorage đặt tên + shape `{question, domain, returnTo}`; giữ nguyên khi đăng nhập fail và khi session hết hạn; **chỉ xóa sau khi gửi câu hỏi thành công** (hook Epic 3); domain sống sót qua cả ba tình huống

**Given** link xác nhận email
**When** tôi mở link
**Then** Supabase tạo session → G3 hiện "Email đã được xác nhận." (registry) rồi **tự redirect về role landing**; link hết hạn/đã dùng → "Link xác nhận đã hết hạn hoặc đã được dùng. Gửi lại link?" (registry) kèm hành động gửi lại

**Given** màn `/auth/forgot-password`
**When** tôi nhập email
**Then** email hợp lệ bất kỳ → luôn "Nếu email tồn tại, chúng tôi đã gửi link đặt lại mật khẩu."; field rỗng → lỗi field; email sai định dạng → "Email không hợp lệ."; không xác nhận tồn tại

**Given** link reset hết hạn (trên **G3 và G5**)
**When** tôi mở
**Then** "Link đã hết hạn, yêu cầu link mới" + hành động "Gửi link mới" → G4 (`role="alert"`, focus vào hành động)

**Given** link reset hợp lệ
**When** tôi đặt mật khẩu mới
**Then** form G5 (một field mật khẩu mới, **không** field xác nhận — confirm chỉ có ở G6), <8 → "Mật khẩu cần ít nhất 8 ký tự" gắn field, thành công → G3

**Given** đã đăng nhập
**When** tôi bấm "Đăng xuất" trên placeholder `/` hoặc `/admin`
**Then** `signOut()`, session sạch, redirect guest home `/`, không còn UI đã đăng nhập; panel G6 đầy đủ ở Epic 3

**Given** các màn G3/G4/G5
**When** hiển thị
**Then** shared auth-card; label rõ; autocomplete `current-password` (G3) / `new-password` (G5); show/hide có label; focus field lỗi đầu tiên; submitting state

**Given** session hết hạn khi đang có draft
**When** refresh fail
**Then** G3 với "Phiên đăng nhập đã hết hạn. Đăng nhập lại để tiếp tục." (`role="alert"`, focus banner); draft + domain giữ nguyên

**Given** cần test landing theo role
**When** seed dữ liệu
**Then** một tài khoản editor và một admin được cấp role trong dev project (dashboard) — không phụ thuộc story 1.7

### Story 1.7: Roles, Guards & RLS

As the **Operator**,
I want `profiles.role` carried in the JWT as `app_metadata.user_role`, a `require_admin` + `require_user` dependency pair with pinned error codes, RLS deny-by-default verified per-table, fixtures minted at test time, and service-role isolation,
So that access control is enforced in the backend and at the database layer, not just in the UI.

**FRs:** FR-5 · **NFRs:** NFR-1 · **Estimate:** ~2 days (±50%) · **Slip:** never cut

**Acceptance Criteria:**

**Given** bảng `profiles` + hook từ 1.5
**When** custom-access-token hook chạy
**Then** claim tại `app_metadata.user_role`; mặc định `user`; hook lỗi → fail-closed về `user` + log; negative test: không đường client nào đặt được editor/admin

**Given** `api/app/deps/auth.py`
**When** `require_admin`/`require_user` chạy
**Then** verify JWT bất đối xứng qua JWKS (pin PyJWT + PyJWKClient; HS256 chỉ nếu project còn dùng legacy secret); `require_admin`: 401 cho thiếu/malformed/hết hạn/sai chữ ký/sai issuer-audience; 403 cho JWT hợp lệ với role ∉ {editor, admin}; `require_user`: JWT hợp lệ bất kỳ role; lỗi trả `{code, message_vi, retryable}` — `unauthorized` ("Chưa đăng nhập. Đăng nhập để tiếp tục.") / `forbidden` ("Bạn không có quyền thực hiện việc này.") (registry); unit tests liệt kê đủ: thiếu header, malformed bearer, expired, sai chữ ký, sai issuer/audience, từng role

**Given** migration RLS đã chạy (từ 1.5)
**When** matrix per-table chạy qua `pg_tables`/`pg_policies`
**Then** **không có select-own trên profiles** — deny-by-default toàn bộ; RLS bật trên mọi bảng; không policy anon/authenticated nào ngoài conversations/messages (đến cùng story Epic 3); test hai JWT A/B trên project dev; template executable (không phải docs); regression: signup trigger SECURITY DEFINER vẫn tạo profiles sau migration RLS

**Given** RLS đang bật
**When** user cố tự nâng quyền
**Then** không INSERT/UPDATE được `profiles.role` (RLS chặn); JWT giải mã sau đó vẫn `role=user`

**Given** FastAPI test app
**When** probe route gắn `require_admin` chạy
**Then** matrix anonymous/user/editor/admin trả đúng kết quả (anonymous = không có Authorization header; trường hợp chỉ có anon key cũng là anonymous); healthz vẫn public; allowlist public được mã hóa: `/healthz`, `/v1/domains`, `/v1/articles/{chunk_id}` — Epic 3 thêm các route vào matrix; **matrix 4-caller cho upload/delete là AC tường minh của story Epic 2**

**Given** fixtures
**When** test chạy trên project dev
**Then** seed script idempotent (create-or-update theo email) mint token lúc chạy test — không commit JWT; user cố định A/B + editor/admin

**Given** đổi role trên dashboard
**When** session cũ còn mở
**Then** role mới có hiệu lực ở **lần cấp/refresh token tiếp theo**; test: token refresh mang role mới

**Given** build web hoặc env Vercel
**When** kiểm tra
**Then** scan build output web + decode mọi `NEXT_PUBLIC_*` tìm service-role material (fail nếu có); source grep là check phụ; không import `SUPABASE_SERVICE_ROLE_KEY` dưới `web/`; audit env Vercel nằm ở 1.1

**Given** CI job `integration` (từ 1.5)
**When** chạy
**Then** mở rộng thêm RLS matrix + caller matrix; fail không skip

## Epic 2: Corpus & Accountable Document Management

An Admin/Editor can upload a text PDF with mandatory metadata, watch the four-stage ingest progress over the ten worker stages, replace or delete Documents, and see the computed Effective Status; the Operator seeds the 49-Document corpus with legal-structure chunking, freezes named corpus versions, and rebuilds the index without re-embedding. (UJ-2)

**Execution note:** a second dev agent implements Epics 1–2 in parallel; the week-2, 4, 5 and 6 checkpoints are unchanged; every story below is self-contained against its stated dependencies.

### Story 2.1a: Text Utilities, Article Index & Text-Layer Gate

As a **Developer**,
I want promote `textutil.py`, `article_pages.py` và `check_pdf.py` vào `api/rag/`, thêm một `tokenize()` mới, cho `Article` mang line span vào cleaned stream và định nghĩa lại text-layer gate theo trang không trắng cùng giới hạn 50 MB tính bằng byte,
So that mọi stage sau đó chuẩn hóa, tách từ, đánh index và kiểm PDF qua đúng một implementation có golden test.

**FRs:** FR-2 · **NFRs:** — · **UX-DRs:** — · **Estimate:** ~1.5 days (±50%) · **Slip:** never cut · **Depends on:** Story 1.2

**Acceptance Criteria:**

**Given** `work/tools/textutil.py`, `work/tools/article_pages.py` và `work/tools/check_pdf.py`
**When** tôi promote chúng vào product code
**Then** `api/rag/text.py` export `nfc`, `norm_law_id`, `norm_article_id`, `tokenize`; `api/rag/ingest/article_index.py` export `Article` (có thêm `start_line`/`end_line`) và `ArticleIndex`; `api/rag/ingest/parse.py` sở hữu text-layer gate; test của cả ba module được chuyển theo và pass

**Given** `tokenize(text, tokenizer)` là hàm mới
**When** golden I/O test chạy
**Then** bảng fixture cho ra đúng token list cho cả `word` (underthesea word units) và `syllable` (`[0-9a-zà-ỹđ]+`), sau NFC và lowercase

**Given** một chuỗi NFD rời dấu
**When** `nfc()` chạy
**Then** kết quả là chuỗi NFC composed, so sánh bằng với dạng dựng sẵn

**Given** `" 52/2014/QH13 "` và `"52/2014/qh13"`
**When** `norm_law_id` chạy
**Then** hai chuỗi cho cùng một `law_id` chuẩn hóa

**Given** `"Điều 5a"` và `"Điều 5 khoản 2"`
**When** `norm_article_id` chạy
**Then** kết quả lần lượt là `"5a"` và `"5"`

**Given** một PDF có 10 trang không trắng, trong đó 9 trang có lớp chữ
**When** gate chạy
**Then** PDF được chấp nhận và trả về đúng danh sách một trang không có lớp chữ

**Given** một PDF có 8/10 trang không trắng có lớp chữ
**When** gate chạy
**Then** PDF bị từ chối với `failure_code='no_text_layer'` và lý do `"không đủ 90% trang không trắng có lớp chữ"`

**Given** một fixture có 2 trang thật sự trắng (không có text không phải khoảng trắng và không có ảnh) cộng 8 trang có chữ
**When** gate chạy
**Then** hai trang trắng không vào mẫu số và PDF được chấp nhận với tỷ lệ 8/8

**Given** một fixture có một trang chỉ chứa ảnh, không có text
**When** gate chạy trên 10 trang không trắng
**Then** trang ảnh được tính là không trắng và PDF bị từ chối với `no_text_layer`

**Given** một PDF toàn trang trắng và một PDF 0 trang
**When** gate chạy
**Then** PDF toàn trắng bị từ chối với `no_text_layer`, còn PDF 0 trang bị từ chối với `no_articles_found`

**Given** hai file có kích thước đúng 50 MB và 51 MB (byte)
**When** gate chạy
**Then** file 50 MB được nhận, file 51 MB bị từ chối với `file_too_large` trước khi parse

**Given** một job dừng ở gate vì kích thước
**When** đọc row `ingest_jobs`
**Then** `failure_code='file_too_large'` và `detail` chứa `{size_bytes, limit_bytes}`

**Given** fixture có header/footer lặp lại và page marker `=====PAGE n=====`
**When** parse chạy
**Then** cleaned stream không còn chuỗi page marker và không còn dòng header/footer lặp

**Given** fixture có một footnote ở đáy trang
**When** parse + `ArticleIndex` chạy
**Then** text footnote không xuất hiện trong `Article.text` và không xuất hiện trong chunk text

**Given** một `Article` bất kỳ trong fixture
**When** đối chiếu line span
**Then** `Article.text` bằng đúng `cleaned_lines[start_line:end_line]`

**Given** import graph của product code
**When** boundary test chạy
**Then** chỉ `api/rag/text.py` được import `underthesea`/`unicodedata`, và không product module nào import `work/`

**Story notes:** `work/` vẫn là frozen history; `work/tools/verify_dates.py` tiếp tục dùng `textutil` cục bộ còn `api/rag/text.py` là bản canonical. 50 MB được pin là 52.428.800 byte. `no_text_layer`, `file_too_large` và `no_articles_found` là job failure codes, không phải HTTP codes; chuỗi UI tương ứng thuộc Story 2.7. Footnote policy: khối footnote đáy trang bị loại khỏi Article text nhưng vẫn còn trong PDF gốc; số dòng bị loại được ghi vào `detail`.

### Story 2.1b: Legal-Structure Chunker

As a **Developer**,
I want một chunker duy nhất cho `article`, `article_bc` và `fixed`, tách Article dài theo Khoản, merge Khoản/Article quá nhỏ có `merge_record`, không merge qua Chương/Mục, với `chunk_id` uuid5 xác định,
So that mọi Chunk neo được vào `(law_id, article_id)`, mọi merge kiểm toán được, và layout eval `fixed` không phá vỡ quy tắc merged-Article.

**FRs:** FR-2 · **NFRs:** — · **UX-DRs:** — · **Estimate:** ~1.5 days (±50%) · **Slip:** never cut · **Depends on:** Story 2.1a

**Acceptance Criteria:**

**Given** một `ArticleIndex` có đủ Phần / Chương / Mục / Điều / Khoản
**When** chunk layout `article`
**Then** mỗi Chunk có `article_ids` đúng một phần tử và text nằm trong biên Article đó

**Given** một Article dài hơn ngưỡng tách
**When** chunk layout `article`
**Then** Article được tách theo Khoản và mọi Chunk tạo ra vẫn có `article_ids=[article_id]`

**Given** một Khoản ngắn hơn ngưỡng merge
**When** chunk layout `article`
**Then** Khoản đó được merge với Khoản kề và Chunk mang `merge_record` có `reason='tiny_clause'`, `threshold`, `article_ids`, `chapter_ids`

**Given** hai Article ngắn kề nhau trong cùng Chương/Mục
**When** chunk layout `article`
**Then** chúng được merge thành một Chunk với `article_ids` chứa cả hai và một `merge_record`

**Given** toàn bộ Chunk của một fixture
**When** kiểm invariant
**Then** không Chunk nào chứa nhiều hơn một Article mà thiếu `merge_record`

**Given** hai Article ngắn kề nhau nhưng thuộc hai Chương/Mục khác nhau
**When** chunk layout `article`
**Then** chúng không được merge, dù cả hai dưới ngưỡng

**Given** một Document và layout `fixed`
**When** chunk
**Then** Chunk là cửa sổ token có thể vượt biên Article, mỗi Chunk ghi mọi `article_id` bị phủ, và không bắt buộc `merge_record` (quy tắc merged-Article chỉ áp cho `article`/`article_bc`)

**Given** cùng một Document
**When** chunk layout `article` và `article_bc`
**Then** embedded text của `article` không có breadcrumb, còn embedded text của `article_bc` bằng breadcrumb + text Article

**Given** một Chunk `article_bc`
**When** kiểm embedded text và payload
**Then** `article_title` chỉ nằm ở cột `chunks.article_title`, không nằm trong embedded text và không nằm trong Qdrant payload

**Given** chạy parse + chunk hai lần trên cùng một file
**When** so sánh
**Then** `chunk_id = uuid5(doc_id, layout, ordinal)` giống hệt và ordinal liên tục từ 0

**Given** hai Document khác `doc_id` nhưng nội dung byte giống nhau
**When** chunk cùng layout
**Then** `chunk_id` của hai Document khác nhau

**Given** config chunking
**When** config load
**Then** tồn tại các key có tên `chunk.long_article_split_tokens`, `chunk.tiny_clause_merge_tokens`, `chunk.tiny_article_merge_tokens`, `chunk.fixed_window_tokens`, `chunk.fixed_overlap_tokens`, `chunk.split_overlap_tokens`; thiếu một key là fail load; giá trị là placeholder (tuning tuần 3 deferred)

**Given** ba layout
**When** gọi chunker
**Then** cả ba đi qua cùng một hàm `chunk(document, layout, config)` và không có implementation thứ hai

**Story notes:** Placeholder values: 1200 / 80 / 50 / 512 / 64 / 64 (`split_overlap_tokens`); `tiny_article_merge_tokens` lowered from 200 to 50 (owner decision 2026-10-24: 200 would merge ~63% of corpus Articles, median 147 tokens). Long Articles split hierarchically Khoản → Điểm → overlapping token windows so no `article`/`article_bc` chunk exceeds `long_article_split_tokens`; hierarchy includes Phần and Tiểu mục (Luật 64/2025/QH15 Điều 7). Rationale and sources: `implementation-artifacts/story-2-1b/decision-record.md`. `merge_record = {reason, threshold, article_ids, chapter_ids}`; Story 2.3a ghi nó thành `doc_events(event_type='chunk_merge')`. `fixed` là layout eval-only, không bao giờ là layout sản phẩm; sản phẩm phục vụ `article_bc`. Config chunking vào chunking config hash của fingerprint ở Story 2.9a.

### Story 2.2a: SearchIndex Port, Qdrant Adapter, Schema & Embedder Foundation

As a **Developer**,
I want một `SearchIndex` port với Qdrant adapter, migration cho `documents`/`chunks`/`chunk_terms`/`vocab`/`corpus_versions`/`corpus_version_docs`, một `Embedder` port với `models.yaml` pin, cùng sparse/hybrid đúng đặc tả,
So that ingest và ask chỉ nói chuyện qua port, schema khớp data model một lần, và index có thể dựng lại mà không phụ thuộc provider embedding.

**FRs:** FR-3, FR-8 · **NFRs:** NFR-1, NFR-8 · **UX-DRs:** — · **Estimate:** ~2 days (±50%) · **Slip:** never cut · **Depends on:** Stories 1.2, 1.3, 2.1b

**Acceptance Criteria:**

**Given** `api/rag/contracts.py` và `api/adapters/`
**When** tôi viết port + adapter
**Then** port `SearchIndex` có `search(SearchQuery) -> list[Hit]`, `upsert`, `delete`, `count`, `ids`, `create_snapshot(collection)`, `collection_metadata(collection)`, `set_collection_metadata(collection, metadata)`; `QdrantIndex` là adapter duy nhất tại `api/adapters/search_index/qdrant.py`

**Given** import graph
**When** boundary test chạy
**Then** `qdrant_client` chỉ được import dưới `api/adapters/`, và ask/ingest không gọi Qdrant trực tiếp

**Given** `Embedder` port và fake adapter
**When** config load
**Then** `api/config/models.yaml` có đủ `provider`, `model`, `dimension`, `normalize`, `batch_size`; thiếu `dimension` làm config load fail; `dimension` = 1024 (OQ-2 đóng 2026-11-08) và re-migration path được ghi trong `api/db/migrations/README.md`

**Given** migration mới
**When** chạy trên dev
**Then** tạo `documents`, `chunks`, `chunk_terms`, `vocab`, `corpus_versions`, `corpus_version_docs`; `documents` có `uploaded_at`, `succeeds_law_id`, `pages_unindexed`, `pages_unindexed_pages int[]`; `status` chỉ nhận `processing`/`ready`/`replaced` (không có `failed`)

**Given** migration đã chạy
**When** snapshot `information_schema.columns` chạy
**Then** tập cột của sáu bảng bằng đúng tập kỳ vọng trong fixture, không thừa không thiếu

**Given** bảng `corpus_versions`
**When** kiểm ràng buộc
**Then** có `layout` và `tokenizer`, unique `(name, layout, tokenizer)`, `k1`/`b` default 1.2/0.75 và `avgdl` default 0

**Given** `chunks.dense`
**When** migration chạy
**Then** kiểu là `halfvec` với dimension đọc từ `models.yaml`; thiếu config thì test fail trước khi tạo bảng

**Given** RLS đang bật
**When** matrix hai JWT chạy
**Then** cả sáu bảng deny-by-default cho `anon`/`authenticated`, không policy nào ngoài phạm vi cho phép

**Given** một Document fixture và chunks của nó
**When** index
**Then** point id bằng `chunk_id`, payload đúng `{doc_id, law_id, article_ids, domain, lifecycle, effective_date, expiry_date}`, có keyword index cho `domain` và datetime index cho hai ngày, không có text và không có field status

**Given** `chunk_terms` với k1=1.2, b=0.75 và avgdl xác định
**When** tính sparse vector
**Then** weight từng term bằng `tf·(k1+1) / (tf + k1·(1 − b + b·dl/avgdl))`, query vector là unique term id với trọng số Lucene IDF (thống kê Supabase), và term id lấy từ `vocab` qua DB sequence upsert rồi re-read

**Given** avgdl=0, một term vắng mặt, và một input NaN/âm
**When** tính sparse
**Then** avgdl=0 và term vắng mặt cho weight 0 hữu hạn, còn NaN/âm bị từ chối trước khi ghi

**Given** một hybrid query
**When** adapter search chạy
**Then** đó là một Query API call với hai `prefetch` leg (dense + `sparse_bm25`) và `query=RrfQuery(rrf=Rrf(k=...))`, và test RRF cho ra đúng thứ tự fused

**Given** Qdrant trả 503 hoặc timeout
**When** adapter gặp lỗi
**Then** ném `SearchIndexUnavailable`, CLI exit non-zero, và retry idempotent không tạo point trùng

**Given** collection đã tồn tại với config khác (dimension, vector name hoặc distance)
**When** adapter đảm bảo collection
**Then** trả `collection_config_mismatch` và không bao giờ drop/recreate collection đó

**Given** collection name
**When** tạo collection
**Then** tên đúng `{version}__{layout}__{tokenizer}` và collection production là `live__article_bc__word`

**Given** fake adapter và Qdrant adapter
**When** test snapshot + collection metadata
**Then** `create_snapshot` trả về ref, `set_collection_metadata`/`collection_metadata` round-trip đúng giá trị fingerprint

**Story notes:** `corpus_version_docs` được tạo ở đây (rỗng) để Story 2.6b kiểm tombstone và Story 2.9a ghi member. Row `live` của `corpus_versions` do Story 2.4 ghi sau seed. `PgVectorIndex` chỉ tồn tại như port, adapter chưa build (Deferred). `documents.status='failed'` không tồn tại; failure sống trên `ingest_jobs` (AD-11/AD-13). Re-migration path khi dimension đổi (OQ-2 đã đóng 2026-11-08, giữ 1024): migration mới drop/recreate `chunks.dense`, re-embed toàn bộ, rebuild index; không ALTER tại chỗ.

### Story 2.2b: Sync Check & Rebuild

As a **Operator (Vượng)**,
I want `sync_check.py` so khớp ids/payload/counts toàn bộ hoặc theo `--doc-id`, dọn point mồ côi và object Storage bị bỏ rơi, cùng `rebuild_index.py` dựng lại collection từ Supabase mà không gọi embedder,
So that Qdrant luôn là index phái sinh có thể vứt đi và mọi hỏng hóc sửa được mà không re-embed corpus.

**FRs:** — · **NFRs:** NFR-8 · **UX-DRs:** — · **Estimate:** ~1.5 days (±50%) · **Slip:** never cut · **Depends on:** Stories 2.1b, 2.2a

**Acceptance Criteria:**

**Given** Supabase chunks và Qdrant points
**When** `scripts/sync_check.py` chạy toàn bộ
**Then** so sánh ids, payload và counts; exit 0 khi bằng nhau, exit 1 kèm JSON diff `{missing_in_index, missing_in_supabase, payload_mismatches, count_delta}` khi lệch

**Given** một Document cụ thể
**When** `scripts/sync_check.py --doc-id <id>` chạy
**Then** chỉ so phạm vi Document đó và exit 0/1 theo cùng quy tắc

**Given** Qdrant có point mồ côi không có chunk tương ứng
**When** `scripts/sync_check.py --purge-orphans` chạy
**Then** point mồ côi bị xóa, point có chunk tương ứng không bị đụng, và exit 0

**Given** Storage có object không có row `documents` tương ứng
**When** `--purge-orphans` chạy
**Then** object bị bỏ rơi quá TTL 24 giờ bị xóa, còn object có row `documents` (kể cả tombstone `deleted_at`) không bao giờ bị xóa

**Given** collection rỗng và embedder bị stub để fail
**When** `scripts/rebuild_index.py` chạy từ Supabase
**Then** collection được tạo lại đúng config (dense + named sparse `sparse_bm25` + payload indexes), dense copy từ `chunks.dense`, sparse tính lại từ `chunk_terms` và `corpus_versions`, embedder call count bằng 0, và `sync_check` exit 0

**Given** một layout không phải production
**When** `scripts/rebuild_index.py --layout fixed` chạy
**Then** chỉ collection của layout đó được dựng từ chunk set tương ứng và không gọi embedder

**Given** collection đích tồn tại với config khác
**When** rebuild chạy
**Then** script dừng với `collection_config_mismatch`, exit non-zero, và không drop collection

**Given** một push hoặc PR
**When** CI chạy
**Then** job `index-sync` thay neutral-skip của Story 1.2 bằng fixture seed vào `test__article_bc__word`, rebuild với embedder stub và assert `sync_check` exit 0; job là required check và fail chứ không skip

**Given** job `integration` từ Story 1.5
**When** chạy trên dev
**Then** job mở rộng thêm rebuild + `sync_check` trên collection `test__*` và assert exit 0

**Given** mọi CLI script của story này
**When** gặp lỗi
**Then** chẩn đoán đi ra stderr, exit code khác 0, và không có frame SSE `event:`/`data:`

**Story notes:** `sync_check` và `rebuild_index` chỉ đọc Supabase/Qdrant, không import `pipeline` hay `stages`. Orphan Storage dùng chung TTL 24 giờ với luồng upload bị bỏ dở của Story 2.6b. Rebuild là con đường bắt buộc cho experiment collection (`--layout`) theo AD-9.

### Story 2.3a: Ingest Worker Stages

As a **Operator (Vượng)**,
I want một worker claim job `ingest_jobs` bằng `FOR UPDATE SKIP LOCKED` với heartbeat/lease, chạy fetch → gate → parse → chunk → tokenize → embed → persist với failure code từng stage, và một Cloud Run Job entrypoint có smoke test,
So that mọi upload và mọi Document seed đi qua cùng một đường có trách nhiệm từ PDF đến Chunk và vector lưu trong Supabase.

**FRs:** FR-1, FR-6 · **NFRs:** — · **UX-DRs:** — · **Estimate:** ~2 days (±50%) · **Slip:** never cut · **Depends on:** Stories 2.1a, 2.1b, 2.2a

**Acceptance Criteria:**

**Given** hai job đang queued
**When** hai worker chạy đồng thời
**Then** mỗi worker claim một row khác nhau bằng `FOR UPDATE SKIP LOCKED` và kết thúc `done` hoặc `failed`

**Given** một worker bị kill giữa stage
**When** lease hết hạn
**Then** worker khác reclaim được row, job tiếp tục và kết thúc `done` hoặc `failed` (kill test hội tụ, không row nào kẹt `running`)

**Given** Cloud Run Job `ingest` đã deploy image thật
**When** smoke test chèn một row queued rồi chạy Job
**Then** entrypoint claim đúng row đó, chạy hết stage và exit 0; chạy lại khi queue rỗng cũng exit 0

**Given** PDF trong Storage và `content_hash` của job
**When** fetch chạy
**Then** SHA-256 khớp `content_hash`; lệch thì job `failed` với `content_hash_mismatch` và không có chunk/point nào

**Given** PDF đã fetch
**When** gate chạy
**Then** file >50 MB fail với `file_too_large`, file có <90% trang không trắng có chữ fail với `no_text_layer`, file hợp lệ đi tiếp

**Given** PDF hợp lệ có 2 trang không có lớp chữ
**When** gate chạy
**Then** `documents.pages_unindexed_pages` chứa đúng hai số trang đó và `documents.pages_unindexed` bằng độ dài mảng

**Given** một PDF hỏng cấu trúc và một PDF không có Article nào
**When** parse chạy
**Then** lần lượt fail với `parse_error` và `no_articles_found`

**Given** worker được gọi với danh sách layout
**When** chunk chạy
**Then** upload mặc định chỉ build `article_bc` × `word`, còn seed truyền full set `fixed`/`article`/`article_bc` × `word` + `article_bc` × `syllable`, và `chunks.layout` phản ánh đúng từng set

**Given** chunks đã có
**When** tokenize chạy
**Then** worker dùng `tokenize()` từ `api/rag/text.py`, upsert `vocab` append-only và ghi `chunk_terms(chunk_id, tokenizer, dl, counts)`

**Given** chunks và embedder adapter
**When** embed chạy
**Then** embed theo batch, cache theo text hash, tối đa 1 lần gọi + 2 retry rồi `failed` với `embed_failed`

**Given** 10 chunks và batch size 8
**When** embed chạy lần đầu rồi chạy lại trên đúng nội dung đó
**Then** lần đầu có đúng 2 embed call, lần hai có 0 embed call

**Given** chunks và chunk_terms
**When** persist chạy
**Then** cả hai được ghi trong một transaction và rollback cả hai khi lỗi (inject lỗi persist, đếm row bằng 0)

**Given** chạy lại cùng một job
**When** so sánh
**Then** không có Chunk hay point trùng và `chunk_id` không đổi

**Story notes:** Story này tạo `ingest_jobs` (gồm `failure_code`, `detail jsonb`, `heartbeat_at`, `lease_expires_at`, `attempts`, `doc_id` không FK) và `doc_events`. Heartbeat 30 giây, lease 5 phút, là config keys. Cleanup không thuộc story này; nó ở Story 2.3b. Upload path chỉ build layout production; full layout set là đường seed.

### Story 2.3b: Ingest Verify, Ready, Replacement & Cleanup

As a **Operator (Vượng)**,
I want verify chạy search check trước ready với filter verify-only bao gồm staging point của chính Document đang test, ghi hit/rank từng câu hỏi vào `doc_search_checks`, so Article count với expectations, flip ready/replace theo đúng thứ tự, và cleanup sạch khi lỗi,
So that một Document chỉ xuất hiện trong tìm kiếm sau khi đã được kiểm, replacement không bao giờ làm mất văn bản cũ, và mọi thất bại chỉ để lại một job row có lý do.

**FRs:** FR-1, FR-6 · **NFRs:** — · **UX-DRs:** — · **Estimate:** ~1.5 days (±50%) · **Slip:** never cut · **Depends on:** Stories 2.1a, 2.1b, 2.2a, 2.2b, 2.3a

**Acceptance Criteria:**

**Given** một job có `test_questions[]` và point của Document đang ở `lifecycle=staging`
**When** verify chạy
**Then** search check chạy trước ready bằng filter verify-only bao gồm staging point của chính Document đó và không áp cho ask path

**Given** ask path
**When** build filter
**Then** `lifecycle=ready` luôn bắt buộc và không có filter verify-only nào rò vào ask

**Given** `corpus/expectations/article_counts.csv`
**When** script dựng expectations chạy từ `work/data/article_index/*.json`
**Then** file có đúng 49 dòng dữ liệu, một dòng mỗi `law_id`, tổng expected 4.885 Article

**Given** expectations của BLDS 2005 và 283/2026/NĐ-CP
**When** đọc CSV
**Then** BLDS 2005 ghi expected 777 / actual 775 với lý do source-PDF defect, còn 283/2026/NĐ-CP ghi 66 Article với Điều 17 và Điều 67 missing

**Given** hai dòng cùng `law_id` trong expectations
**When** script dựng chạy
**Then** script fail và không ghi file

**Given** Article index thực tế và một dòng expectations
**When** article count check chạy
**Then** khớp expected, hoặc khác nhưng có `exception_reason`; lệch mà không có exception thì job `failed` với `article_count_mismatch` kèm diff

**Given** một `law_id` không có dòng expectations
**When** verify chạy
**Then** job `failed` với `expectation_missing` và không flip ready

**Given** một lần article count check
**When** kết thúc
**Then** có đúng một `doc_events(event_type='article_count_check')` với kết quả và diff

**Given** job có 2 test questions
**When** verify chạy
**Then** `doc_search_checks` có đúng 2 row, mỗi row chứa `question`, `expected_article`, `hit_before`, `hit_after`, `rank_before`, `rank_after`, `status`, `summary_hits`, `summary_total`, `checked_at`

**Given** job không có test question
**When** verify chạy
**Then** không có row `doc_search_checks` nào được ghi

**Given** cả 2 câu hỏi có expected Article trong top-5 sau khi index
**When** tổng hợp badge
**Then** `summary_hits=2`, `summary_total=2`, `status='stable'`

**Given** 1 trong 2 câu hỏi mất expected Article khỏi top-5
**When** tổng hợp badge
**Then** `summary_hits=1`, `summary_total=2`, `status='warn'`, và warn không chặn ready

**Given** Qdrant trả 503 hoặc timeout trong verify
**When** search check chạy
**Then** job `failed` với `search_index_unavailable` và đi vào cleanup, không bị ghi thành warn

**Given** verify pass
**When** ready chạy
**Then** thứ tự ghi là Supabase rows → Qdrant points (`lifecycle=ready`) → `documents.status=ready`

**Given** lỗi inject sau khi Qdrant point đã ready nhưng trước khi status flip
**When** job retry
**Then** lần chạy lại hội tụ về ready, không tạo point trùng

**Given** job có `replaces_doc_id` cùng `law_id`
**When** ready commit
**Then** một transaction đổi old → `replaced` và new → `ready`, sau đó point cũ chuyển `retired`/bị xóa, và lỗi trước transaction để old nguyên vẹn

**Given** lỗi inject sau transaction replace đã commit
**When** job retry
**Then** các bước sau commit chạy lại idempotent và cleanup không bao giờ xóa một replacement đã commit

**Given** job có `succeeds_law_id` và ngày hết hiệu lực của văn bản cũ
**When** ready commit
**Then** một transaction set `old.replaced_by = new.law_id`, `old.expiry_date`, và new `ready`; lỗi để cả hai nguyên vẹn

**Given** lỗi ở bất kỳ stage nào
**When** finally cleanup chạy
**Then** Document row, chunks, chunk_terms, points và Storage object bị xóa, chỉ còn `ingest_jobs` row `failed` với `failure_code` và `detail jsonb`

**Given** ready đã commit
**When** `sync_check --doc-id` chạy
**Then** exit 0

**Given** một Document mới hoặc một replacement đi ready
**When** đọc `doc_events`
**Then** có một row `upload` (hoặc thêm một row `replace` khi thay thế) với actor và thời gian, và `documents.uploaded_at` không đổi

**Story notes:** Story này tạo `doc_search_checks`. Expectations được dựng một lần từ `work/data/article_index` và commit vào `corpus/expectations/article_counts.csv`; product code không đọc `work/`. Tổng 4.885 là baseline mới trên 49 Document. Filter verify-only là ngoại lệ duy nhất của AD-5 và chỉ tồn tại trong verify. `doc_events` ghi lúc corpus thực sự đổi (ready/commit), nên upload thất bại không để lại event. Cleanup dùng `doc_id`, không FK.

### Story 2.4: Seed the 49-Document Corpus

As a **Operator (Vượng)**,
I want `scripts/seed_corpus.py` đọc `corpus/manifest.csv`, preflight fail-fast, seed 13 domain, ingest cả 49 Document qua đúng worker với full layout set, chỉ index collection production, rồi tính avgdl và ghi row `corpus_versions` live,
So that corpus đánh giá đầy đủ, tái lập được, có trách nhiệm, và sẵn sàng cho mọi Rung mà không cần build experiment collection.

**FRs:** FR-1 · **NFRs:** — · **UX-DRs:** — · **Estimate:** ~1.5–2 days (±50%) · **Slip:** never cut · **Depends on:** Stories 2.1a, 2.1b, 2.2a, 2.2b, 2.3a, 2.3b

**Acceptance Criteria:**

**Given** `work/corpus/manifest.csv` có header + 49 dòng Document
**When** tôi promote manifest
**Then** `corpus/manifest.csv` có đúng 49 dòng dữ liệu + header; test đếm 49 và product code chỉ đọc path này

**Given** một manifest row trỏ tới PDF không tồn tại hoặc PDF hỏng
**When** preflight chạy
**Then** seed exit non-zero trước khi ghi bất cứ thứ gì (0 row DB, 0 point, 0 object)

**Given** hai manifest row normalize về cùng `law_id`
**When** preflight chạy
**Then** seed exit non-zero và không ghi gì

**Given** một row sai số cột/ngày hoặc một `domain` ngoài 13 giá trị
**When** preflight chạy
**Then** seed exit non-zero và không ghi gì

**Given** một manifest row hợp lệ
**When** seed map metadata
**Then** ghi `source_file`, `title_vi`, `law_id` normalized, `doc_type`, `issued_date`, `effective_date`, `domain`, `expiry_date`, `replaced_by`, `uploaded_by`, và không đọc cột `role`/`effective_status`

**Given** 13 giá trị `domain`
**When** seed chạy
**Then** bảng `domains` có đủ 13 giá trị (12 domain pháp lý + `khac` seed nguyên trạng) và chạy lại không duplicate

**Given** tham số `--pdf-dir`
**When** seed chạy
**Then** PDF được đọc từ thư mục đó; `work/raw/pdfs` là giá trị được ghi trong runbook; thiếu thư mục thì seed fail với thông báo đường dẫn

**Given** 49 PDF
**When** seed chạy
**Then** mỗi file đi qua đúng function stage của Story 2.3a/2.3b (spy test so sánh function identity), không qua HTTP API và không có parser/chunker thứ hai

**Given** cấu hình Rungs
**When** seed chạy
**Then** chunk set cho `fixed`/`article`/`article_bc` × `word` và `article_bc` × `syllable` tồn tại trong Supabase, chỉ `live__article_bc__word` được index, và không collection experiment nào tồn tại sau seed

**Given** sáu file từng là scan `guid_53-2022`, `guid_105-2021`, `guid_75-2022`, `guid_326-2016`, `dist_74-2024`, `dist_28-2026`
**When** seed chạy
**Then** cả sáu qua gate ≥90% bằng text layer hiện có và report ghi `ocr_used=false`

**Given** Document `01/VBHN-VPQH`
**When** seed map
**Then** `title_vi` và `issued_date=2017-07-10` được pin đúng bản hợp nhất BLHS 2017; một row 2025 dùng lại cùng số hiệu bị preflight từ chối như duplicate

**Given** Document `283/2026/NĐ-CP`
**When** seed xong
**Then** expectations ghi 66 Article, missing Điều 17/67, với `exception_reason` image-only official copy và split effective dates

**Given** so Article count với `corpus/expectations/article_counts.csv`
**When** seed xong
**Then** mọi Document khớp expected hoặc có `exception_reason`, exception list đúng hai mục BLDS 2005 và 283/2026/NĐ-CP, tổng Article 4.885

**Given** seed bị kill giữa chừng
**When** chạy lại
**Then** không có Document nửa vời, seed hội tụ về 49 row `ready`, không chunk/point trùng và 0 embed call cho nội dung đã có trong cache

**Given** seed xong
**When** query `corpus_versions`
**Then** có đúng một row `live` cho mỗi cặp `(layout, tokenizer)` đã build, với `k1=1.2`, `b=0.75` và `avgdl` bằng trung bình `dl` của chunk set tương ứng

**Given** seed xong
**When** mở `reports/seed_corpus.md`
**Then** report ghi 49 Document, 13 domain, tổng 4.885 Article, actual từng Document, hai exception, kết quả sáu scan và actor `OPERATOR_EMAIL`

**Story notes:** `uploaded_by` lưu email người upload; seed dùng hằng `OPERATOR_EMAIL` và `doc_events.actor` cùng giá trị. Report nằm ở `reports/seed_corpus.md`, không ở `work/`. `work/` là frozen history. Seed không tạo experiment collection; experiment collection chỉ được dựng on demand bằng `rebuild_index --layout`.

### Story 2.5: Effective Status from Dates

As a **Admin/Editor (Minh)**,
I want một hàm thuần `effective_status_at(doc, d)` tính trạng thái từ đúng các ngày đã nhập, với ngày hết hiệu lực là ngày cuối cùng còn hiệu lực, không có status nào được lưu, và "hôm nay" là ngày Asia/Ho_Chi_Minh,
So that cùng một bộ ngày cho ra cùng một badge ở mọi surface và hệ thống không bao giờ tự suy ra một văn bản đã hết hiệu lực.

**FRs:** FR-8 · **NFRs:** — · **UX-DRs:** — · **Estimate:** ~1 day (±50%) · **Slip:** never cut · **Depends on:** Stories 2.2a, 2.4

**Acceptance Criteria:**

**Given** một Document có `effective_date=2024-01-01`, `expiry_date=2024-12-31`
**When** gọi `effective_status_at` tại các ngày biên
**Then** `2023-12-31` → `not_yet_in_force`, `2024-01-01` → `in_force`, `2024-12-31` → `in_force`, `2025-01-01` → `replaced_repealed`

**Given** một Document có `effective_date=2024-01-01`, `expiry_date=2024-01-01`
**When** gọi tại đúng ngày đó và ngày kế tiếp
**Then** ngày đó là `in_force` và ngày kế tiếp là `replaced_repealed` (expiry là ngày cuối cùng còn hiệu lực)

**Given** một Document không có `expiry_date`
**When** gọi tại một ngày sau `effective_date`
**Then** kết quả là `in_force` ở mọi ngày về sau

**Given** một Document có `replaced_by` nhưng không có `expiry_date`
**When** gọi sau `effective_date`
**Then** kết quả vẫn là `in_force`; `replaced_by` không bao giờ tự tạo `replaced_repealed`

**Given** một Document có cả `replaced_by` và `expiry_date`
**When** gọi trước và sau `expiry_date`
**Then** trước expiry là `in_force`, sau expiry là `replaced_repealed`, và `replaced_by` không đổi kết quả

**Given** schema `documents`
**When** insert một row có `effective_date=null`
**Then** DB từ chối bởi ràng buộc NOT NULL; mã 422 `effective_date_required` của API thuộc Story 2.6a

**Given** schema và request admin
**When** kiểm effective status
**Then** không có cột `effective_status` trong `documents`, request chứa `effective_status` bị 422, và response chỉ mang field tính toán

**Given** một manifest row có `role=distractor` nhưng dates nói còn hiệu lực
**When** seed rồi compute
**Then** kết quả là `in_force` và test chứng minh `role` không được đọc

**Given** một point đã index
**When** đọc payload
**Then** payload chỉ có `effective_date` và `expiry_date`, không có field status

**Given** đồng hồ inject được đặt tại `2025-12-31T17:30:00Z`
**When** resolve "hôm nay"
**Then** ngày trả về là `2026-01-01` theo Asia/Ho_Chi_Minh

**Given** bốn fixture lấy từ các dòng 2, 34, 47 và 49 của `corpus/manifest.csv`
**When** gọi `effective_status_at` tại `2025-06-01`
**Then** bảng golden trả đúng trạng thái đã pin cho từng dòng, gồm ít nhất một `in_force`, một `replaced_repealed`, một `not_yet_in_force` và một null-expiry

**Given** toàn bộ codebase
**When** grep/import test chạy
**Then** chỉ `api/rag/effective.py` tính status và không có implementation thứ hai

**Story notes:** `question_date` của request, `detect_version_signal`, `build_filter` và Version Note thuộc Epic 3; Epic 2 chỉ ghi hai field ngày vào payload và dùng "hôm nay" ICT cho response admin. `replaced_by` là legal succession (cả hai Document vẫn `ready`); `status='replaced'` là file replacement cùng số hiệu và không đi qua hàm này.

### Story 2.6a: Documents Admin API: Upload Path

As a **Admin/Editor (Minh)**,
I want admin API cho upload — signed URL, validate metadata, kiểm content hash/duplicate/storage, nhận `succeeds_law_id`, trigger ingest job — với matrix 4 caller và contract sinh tự động,
So that mọi upload có người chịu trách nhiệm, duplicate và failure không để lại rác, và không caller không có quyền nào đổi được corpus.

**FRs:** FR-6 · **NFRs:** NFR-1 · **UX-DRs:** — · **Estimate:** ~1.5 days (±50%) · **Slip:** never cut · **Depends on:** Stories 1.3, 1.7, 2.3b, 2.4, 2.5

**Acceptance Criteria:**

**Given** bốn caller anonymous / user / editor / admin
**When** gọi `POST /v1/documents/upload-url`, `POST /v1/documents` và `GET /v1/documents/check`
**Then** anonymous trả 401 `unauthorized` với **"Chưa đăng nhập. Đăng nhập để tiếp tục."**, user trả 403 `forbidden` với **"Bạn không có quyền thực hiện việc này."**, editor và admin trả cùng kết quả thành công

**Given** editor hoặc admin gọi upload-url
**When** API trả
**Then** URL ký có hạn 2 giờ, gắn `doc_id` với storage key `documents/{doc_id}.pdf`, bucket private, và metadata của URL pin `file_name`, `file_size`, `content_hash`

**Given** upload-url nhận file khai báo không phải PDF hoặc lớn hơn 50 MB
**When** API kiểm
**Then** trả 422 với `message_vi` nêu giới hạn 50 MB; file đúng 50 MB được nhận

**Given** quota probe báo không đủ chỗ
**When** gọi upload-url hoặc POST
**Then** trả 507 `storage_full` với **"Kho văn bản đã đầy. Hãy xóa bớt văn bản trước khi tải lên."** và không tạo Document/job row nào

**Given** `POST /v1/documents` thiếu một trường bắt buộc
**When** validate
**Then** trả 422 `missing_field` nêu field thiếu đầu tiên và không ghi gì

**Given** body có `expiry_date` không sau `effective_date`, `replaced_by` không có expiry, `succeeds_law_id` không có ngày hết hiệu lực của văn bản cũ, `effective_status`, hoặc `doc_type` ngoài `{luat, nghi_dinh, thong_tu, other}`
**When** validate
**Then** trả 422 với đúng mã tương ứng `expiry_before_effective`, `replaced_by_requires_expiry`, `succeeds_law_requires_expiry`, `effective_status_not_allowed`, `invalid_doc_type`

**Given** object đã upload và metadata của URL đã pin hash
**When** POST chạy
**Then** server tải object từ Storage, tự tính SHA-256; lệch hash thì 422 `content_hash_mismatch` và object bị xóa

**Given** content hash trùng một Document đã có
**When** POST chạy
**Then** trả 200 kèm Document hiện có, không tạo job/Document mới, và object vừa upload bị xóa

**Given** `law_id` đã có một Document live
**When** gọi `GET /v1/documents/check?law_id=...`
**Then** trả existing `{doc_id, title_vi, status}` để UI hỏi **"Thay thế văn bản cũ?"**

**Given** POST không có `replaces_doc_id` cho `law_id` đã tồn tại
**When** API xử lý
**Then** trả 409 `document_exists` kèm existing và object vừa upload bị xóa

**Given** POST có `replaces_doc_id` trỏ Document live cùng `law_id`
**When** API xử lý
**Then** trả 202 và liên kết job; `replaces_doc_id` khác `law_id` hoặc không live trả 409

**Given** POST có `succeeds_law_id` trỏ một Document `ready` khác `law_id` cùng ngày hết hiệu lực của văn bản cũ
**When** job đi ready
**Then** một transaction set `old.replaced_by=new.law_id`, `old.expiry_date` và new `ready`; inject lỗi commit để cả hai row nguyên vẹn

**Given** metadata hợp lệ
**When** POST thành công
**Then** trả 202 `{job_id}`, tạo `documents.status=processing` và `ingest_jobs.state=queued`, `uploaded_by` lấy email từ JWT, `uploaded_at` được set, và `test_questions[]` tối đa 2 item mỗi item có `question` + `expected_article`

**Given** job đã tạo
**When** API gọi Cloud Run Jobs run API
**Then** service account chỉ có `roles/run.invoker`; trigger fail thì row vẫn `queued`, API vẫn trả 202, và `scripts/run_pending_ingest.py` drain các row queued rồi exit 0

**Given** contract admin
**When** tôi thêm model
**Then** model Pydantic nằm trong `api/rag/contracts.py`, `scripts/export_openapi.py` sinh lại `api/openapi.json`, `gen:types` sinh lại `web/lib/api-types.ts`, CI contract diff bắt thay đổi thiếu regen, và `schema_version` của AskEvent không tăng vì các error code mới là additive

**Given** một Document đang `processing`
**When** đọc `doc_events`
**Then** chưa có row `upload`; sau khi ready có đúng một row `upload` với actor/thời gian và `uploaded_at` không đổi

**Story notes:** `StorageQuota` là một port với adapter Supabase và fake trong test; probe được gọi ở upload-url và POST. UI bình thường gọi `GET /documents/check` trước POST nên confirm/decline không đi qua 409. `replaces_doc_id` chỉ dành cho file replacement cùng số hiệu; `succeeds_law_id` là legal succession và luôn đi kèm ngày hết hiệu lực của văn bản cũ. `doc_type` enum: `luat`, `nghi_dinh`, `thong_tu`, `other`.

### Story 2.6b: Documents Admin API: List, Detail, Jobs, Domains & Delete

As a **Admin/Editor (Minh)**,
I want list/detail/jobs GET với field đã pin, `GET /v1/domains`, và DELETE có matrix 4 caller, 409 `job_running`, thứ tự xóa Qdrant → Supabase → Storage, cùng nhánh tombstone cho frozen member,
So that tôi thấy được kho có gì, xóa được một Document an toàn, và mọi lần xóa đều kiểm toán được.

**FRs:** FR-3, FR-6, FR-9 · **NFRs:** NFR-1 · **UX-DRs:** — · **Estimate:** ~1.5 days (±50%) · **Slip:** slip #2 · **Depends on:** Stories 2.2b, 2.3b, 2.4, 2.5, 2.6a

**Acceptance Criteria:**

**Given** bốn caller anonymous / user / editor / admin
**When** gọi `DELETE /v1/documents/{id}`
**Then** anonymous trả 401 `unauthorized` với **"Chưa đăng nhập. Đăng nhập để tiếp tục."**, user trả 403 `forbidden` với **"Bạn không có quyền thực hiện việc này."**, editor và admin cùng xóa được

**Given** editor hoặc admin gọi `GET /v1/documents`
**When** response trả
**Then** mỗi row có `doc_id`, `law_id`, `title_vi`, `domain`, `effective_date`, `expiry_date`, `effective_status` tính tại hôm nay ICT, `status`, `uploaded_by` là email, `uploaded_at`, `pages_unindexed`, `latest_job_id` và `search_check{summary_hits,summary_total,status,checked_at}` (null khi chưa có check)

**Given** `GET /v1/documents`
**When** sắp thứ tự
**Then** mới nhất theo `uploaded_at` đứng trước và Document `deleted_at` không xuất hiện

**Given** `GET /v1/documents/{id}`
**When** response trả
**Then** có đủ field của list cộng `pages_unindexed_pages`, `doc_type`, `issued_date`, `replaced_by`, `succeeds_law_id`

**Given** `GET /v1/jobs/{job_id}`
**When** response trả
**Then** có `state`, `stage`, `progress`, `failure_code`, `detail`; job không tồn tại trả 404 `job_not_found`

**Given** public caller
**When** gọi `GET /v1/domains`
**Then** trả đúng 13 giá trị domain đã seed (gồm `khac`), read-only

**Given** DELETE thành công
**When** API xóa
**Then** thứ tự là Qdrant points → Supabase rows → Storage object, có một `doc_events(event_type='delete')` với actor/thời gian, và `sync_check --doc-id` exit 0

**Given** một job đang `queued` hoặc `running` cho Document
**When** DELETE chạy
**Then** trả 409 `job_running` với **"Văn bản đang được xử lý, chưa thể xóa."** và không xóa gì

**Given** DELETE trong lúc replacement đang chạy
**When** job còn queued/running
**Then** trả 409 `job_running`; sau khi replacement commit, Document cũ `replaced` xóa được bình thường

**Given** DELETE lần thứ hai trên cùng một id
**When** API xử lý
**Then** trả 404 `document_not_found`

**Given** một Document là member của frozen version
**When** DELETE chạy
**Then** API set `deleted_at` (tombstone), point chuyển `retired`/rời search, rows + chunks + file vẫn còn; purge vật lý chỉ xảy ra khi không frozen version nào tham chiếu (quy tắc đầy đủ ở Story 2.9b)

**Given** một upload URL đã hết hạn hoặc đã dùng
**When** client thử upload/POST lại
**Then** Storage từ chối URL hết hạn và POST cho `doc_id` đã tiêu thụ trả 422 `upload_missing`/`upload_url_consumed`, không tạo job

**Given** một object được upload nhưng POST không bao giờ được gọi
**When** `sync_check --purge-orphans` chạy sau TTL
**Then** object bị xóa vì không có row `documents`, và test phân biệt đúng với object của tombstone

**Given** một row `queued` không được trigger
**When** `scripts/run_pending_ingest.py` chạy
**Then** script trigger Cloud Run Job, exit 0, và job được xử lý đúng một lần

**Story notes:** `uploaded_by` hiển thị nguyên email đã lưu lúc upload. Delete order theo AD-5; tombstone theo AD-10; purge vật lý và route audit thuộc Story 2.9b. `effective_status` chỉ là field response tính toán, không có cột lưu. `GET /v1/domains` là input cứng cho Epic 3's header/filter — kể cả khi slip #2 cắt phần còn lại của story này, route này vẫn giữ (owner-approved 2026-10-22).

### Story 2.7: Admin Shell & Upload Surface (D)

As a **Admin/Editor (Minh)**,
I want admin shell và upload surface cho phép tôi thả một PDF có lớp chữ, nhập metadata bắt buộc, khai báo "Thay thế cho" theo legal succession, xác nhận "Thay thế văn bản cũ?" cho file replacement, và theo dõi ingest bốn stage đến ready hoặc failed,
So that tôi thêm được một nghị định trong vài phút mà không bao giờ phải tự nhập Effective Status hay đoán file đã được nhận chưa.

**FRs:** FR-6 · **NFRs:** — · **UX-DRs:** UX-DR11 (D), UX-DR19 (admin shell), UX-DR12 (admin states), UX-DR13 (form/table portion), UX-DR3 (admin components), UX-DR14 (batch-2 strings) · **Estimate:** ~2 days (±50%) · **Slip:** never cut · **Depends on:** Stories 1.4, 1.7, 2.6a, 2.6b

**Acceptance Criteria:**

**Given** editor hoặc admin đã đăng nhập
**When** mở `/admin` hoặc `/admin/upload`
**Then** sidebar cố định 240px có đúng **"Văn bản trong kho"** → `/admin`, **"Tải văn bản lên"** → `/admin/upload` và **"Kiểm tra tự động"** → `/eval` chỉ khi route F tồn tại; `/admin/documents` redirect về `/admin`; không có màn hình quản lý user và không có màn hình đọc conversation

**Given** viewport <1024px hoặc zoom 200%
**When** mở admin
**Then** sidebar collapse, upload form xếp một cột, không có thông báo "chỉ desktop", và không có horizontal page scroll

**Given** một `user` mở `/admin` hoặc `/admin/upload`
**When** route guard chạy
**Then** redirect về `/` với **"Bạn không có quyền truy cập trang này."** trong `role="alert"`, focus vào `<h1>` của A, và không admin content nào được render

**Given** mạng mất khi đang điền form hoặc session hết hạn
**When** submit hoặc refresh
**Then** offline giữ draft và hiện **"Không có kết nối mạng. Câu hỏi của bạn vẫn được giữ."**; session hết hạn redirect G3 với **"Phiên đăng nhập đã hết hạn. Đăng nhập lại để tiếp tục."** và giá trị form được giữ

**Given** `/admin/upload`
**When** dropzone render
**Then** dropzone có 2px dashed `border-strong`, `rounded.2xl`, hover/drag-over primary + primary-tint, chỉ nhận PDF, một file, tối đa 50 MB, không giới hạn trang; conformance test đối chiếu DESIGN.md row `admin-dropzone` và EXPERIENCE.md row `admin-dropzone`

**Given** một file hợp lệ đã chọn
**When** dropzone cập nhật
**Then** hiện tên + size + control **"Bỏ chọn tệp"**, và bấm control này xóa selection, không gửi request nào

**Given** file picker bị hủy, một thư mục bị kéo vào, nhiều file được chọn, hoặc thao tác bàn phím
**When** dropzone xử lý
**Then** hủy picker không đổi state; thư mục bị từ chối với error-alert size/type; nhiều file chỉ nhận file đầu tiên và không gửi request; Enter/Space mở picker và dropzone có hit area 44×44

**Given** file sai loại hoặc >50 MB
**When** client kiểm
**Then** error-alert hiện đúng **"[tên file] không dùng được. Chỉ nhận PDF có lớp chữ, tối đa 50 MB."**, dropzone vẫn còn, và chọn file hợp lệ sau đó xóa error

**Given** job trả rejection vì PDF scan
**When** failure card hiện
**Then** error-alert hiện đúng **"[tên file] không dùng được. File là bản scan, không có lớp chữ. Hãy dùng bản PDF có chữ, ví dụ tải từ Công báo."**

**Given** một file hợp lệ đã chọn
**When** form hiện
**Then** heading **"2. Thông tin văn bản (bắt buộc)"**, đủ label **"Tên văn bản"**, **"Số hiệu"**, **"Loại văn bản"**, **"Lĩnh vực"**, **"Ngày ban hành"**, **"Ngày có hiệu lực"**, optional **"Ngày hết hiệu lực"**, **"Thay thế cho"**, **"Câu kiểm thử 1"**, **"Câu kiểm thử 2"**, mỗi hàng câu kiểm thử có ô **"Điều mong đợi"**, không có field "Trạng thái hiệu lực", và note **"Văn bản chỉ được dùng để trả lời sau khi xử lý xong."** luôn hiện

**Given** nhóm **"Thay thế cho"**
**When** tôi nhập
**Then** nhóm có hai field **"Số hiệu"** và **"Ngày hết hiệu lực"** của văn bản cũ, cả hai cùng có hoặc cùng trống, và khi submit gửi `succeeds_law_id` + `succeeds_expiry_date`

**Given** số hiệu mới trùng một Document live
**When** tôi submit
**Then** client gọi `GET /v1/documents/check` trước POST và mở confirm-dialog title đúng **"Thay thế văn bản cũ?"**; **"Hủy"** không gửi gì, **"Thay thế"** gửi `replaces_doc_id`

**Given** thiếu trường bắt buộc, ngày không hợp lệ, hoặc cặp "Thay thế cho" chỉ có một field
**When** submit
**Then** inline error tại field, focus field lỗi đầu tiên, và không request nào được gửi

**Given** API trả duplicate content hash
**When** UI nhận response
**Then** error-alert hiện đúng **"Văn bản này đã có trong kho."** kèm title Document hiện có và link tới row của nó, không có progress card

**Given** API trả 507
**When** UI nhận response
**Then** error-alert hiện đúng **"Kho văn bản đã đầy. Hãy xóa bớt văn bản trước khi tải lên."**, không có progress card

**Given** `POST /v1/documents` trả 202 với `job_id`
**When** ingest-progress card hiện
**Then** bốn stage hiện đúng thứ tự **"Đọc PDF, kiểm tra lớp chữ"** → **"Đang tách theo Chương / Điều / Khoản…"** → **"Tạo chỉ mục tìm kiếm"** → **"Kiểm tra tự động khâu tìm kiếm"**, URL mang `?job=<job_id>`, và poll `GET /v1/jobs/{job_id}` mỗi 2 giây cho đến ready/failed

**Given** job đang ở một stage worker
**When** progressbar render
**Then** `aria-valuenow` theo đúng công thức fetch/gate→25, parse/chunk/tokenize→50, embed/persist/index→75, verify/ready→100 (queued→0), `aria-valuetext` là stage string, và đây là nơi duy nhất trong sản phẩm có phần trăm

**Given** job kết thúc thành công
**When** card chuyển final
**Then** badge **"Sẵn sàng"** + **"Đã xử lý xong văn bản."**, và nếu `pages_unindexed > 0` hiện đúng **"N trang của tài liệu này chưa được lập chỉ mục"**

**Given** job kết thúc thất bại
**When** card chuyển final
**Then** hiện **"Xử lý văn bản thất bại"** + **"Thử lại"**, kèm job-failure detail block hiển thị `failure_code` và các field của `detail` dưới dạng dữ liệu; "Thử lại" tạo job mới với cùng file/metadata

**Given** người dùng bấm submit hai lần liên tiếp
**When** request chạy
**Then** chỉ đúng một `POST /v1/documents` được gửi

**Given** toàn bộ copy trên D
**When** copy-lint chạy
**Then** chỉ các string thuộc registry UX-DR14 (gồm batch 2) xuất hiện, không có string tự do

**Given** Playwright e2e
**When** chạy với fixture editor/admin của Story 1.7 và job-status stub
**Then** happy path upload → 4 stage → ready và failure path → **"Xử lý văn bản thất bại"** đều pass, kèm axe không lỗi nghiêm trọng

**Story notes:** Failure-code → surface: `no_text_layer` → scan error-alert; `file_too_large` → size error-alert; 507 → storage-full error-alert; 409 `job_running` → delete description; mọi job failure khác (`parse_error`, `no_articles_found`, `content_hash_mismatch`, `article_count_mismatch`, `expectation_missing`, `embed_failed`, `search_index_unavailable`, `internal`) → **"Xử lý văn bản thất bại"** + **"Thử lại"** + detail block. Component citations: `admin-dropzone`, `ingest-progress`, `form-field`, `error-alert`, `confirm-dialog`, `status-badge` (UX-DR3 + UX-DR11/UX-DR19). Batch-2 strings **"Bỏ chọn tệp"**, **"Điều mong đợi"**, storage-full, job_running, **"Đã xử lý xong văn bản."** nằm trong `web/lib/strings.ts`.

### Story 2.8: Documents Table (E), Ingest Status & Delete

As a **Admin/Editor (Minh)**,
I want trang Documents liệt kê mọi Document mới nhất trước với Effective Status đã tính, trạng thái xử lý, người tải lên, số trang chưa index và badge search-check từng câu hỏi, cùng thao tác xóa có confirm-dialog nêu rõ "Không thể hoàn tác",
So that tôi thấy được kho có gì, phát hiện được một lần load làm mất expected Article khỏi top-5, và xóa một Document một cách an toàn.

**FRs:** FR-5, FR-6, FR-8, FR-9 · **NFRs:** — · **UX-DRs:** UX-DR11 (E), UX-DR12 (admin states), UX-DR13 (table semantics), UX-DR3, UX-DR14 · **Estimate:** ~2 days (±50%) · **Slip:** slip #2 · **Depends on:** Stories 1.4, 1.7, 2.5, 2.6b, 2.7

**Acceptance Criteria:**

**Given** `/admin`
**When** bảng render
**Then** có real `<table>` với `<caption>` **"Văn bản trong kho"**, `<th scope="col">` cho **"Văn bản"**, **"Số hiệu"**, **"Lĩnh vực"**, **"Hiệu lực từ"**, **"Trạng thái hiệu lực"**, **"Xử lý"**, **"Người tải lên"** và cột action header **"Thao tác"** visually hidden; wrapper `tabindex="0" role="region" aria-label="Bảng văn bản"`

**Given** cột **"Người tải lên"**
**When** row render
**Then** hiện đúng email đã lưu trong `uploaded_by`, và `uploaded_at` hiện theo `dd/mm/yyyy`

**Given** các row có ngày khác nhau
**When** cột **"Trạng thái hiệu lực"** render
**Then** hiện **"Còn hiệu lực"**, **"Hết hiệu lực"** hoặc **"Chưa có hiệu lực"** từ `effective_status` server trả, và client không tự tính

**Given** row processing và row ready
**When** cột **"Xử lý"** render
**Then** hiện **"Đang xử lý…"** (link tới `/admin/upload?job=<latest_job_id>`) và **"Sẵn sàng"** với variant tương ứng

**Given** một ingest job thất bại
**When** E render
**Then** không có row **"Xử lý lỗi"** nào xuất hiện; failure chỉ hiển thị qua job-failure detail surface của `ingest-progress` (Story 2.7) khi còn job id

**Given** một Document `status=replaced`
**When** row render
**Then** row vẫn có trong danh sách với **"Trạng thái hiệu lực"** đã tính và ô **"Xử lý"** trống (không có badge lifecycle thay thế nào ngoài registry)

**Given** một Document có check 2/2 đạt
**When** badge render
**Then** hiện đúng **"Kiểm tra tìm kiếm: 2/2 đạt ✓ ổn định"** với check icon

**Given** một fixture mixed 2 câu hỏi, 1 câu đạt và 1 câu mất expected Article khỏi top-5
**When** badge render
**Then** hiện đúng **"Kiểm tra tìm kiếm: 1/2 cần kiểm tra"** với warn icon; câu hỏi tệ nhất quyết định variant và không có global banner

**Given** một Document chưa có `doc_search_checks`
**When** badge render
**Then** ô badge để trống, không có text thay thế

**Given** một row
**When** nút xóa render
**Then** nút 44×44 với accessible name **"Xóa văn bản [tên]"**; khi job queued/running nút `aria-disabled` và `aria-describedby` trỏ tới **"Văn bản đang được xử lý, chưa thể xóa."**

**Given** bấm nút xóa
**When** confirm-dialog mở
**Then** title đúng **"Xóa văn bản “[tên]”?"**, body chứa **"Không thể hoàn tác"**, buttons **"Hủy"** + **"Xóa văn bản"**, focus bắt đầu ở **"Hủy"**, Esc/scrim hủy và focus trả về nút xóa

**Given** xác nhận xóa và API trả 200
**When** UI cập nhật
**Then** row biến mất và toast hiện **"Đã xóa văn bản."**

**Given** DELETE trả 409 `job_running` dù UI tưởng job đã xong
**When** UI nhận response
**Then** UI refresh row, re-disable nút xóa với description, và hiện error-alert **"Văn bản đang được xử lý, chưa thể xóa."**

**Given** danh sách rỗng, đang tải hoặc lỗi
**When** E render
**Then** lần lượt hiện **"Chưa có văn bản nào trong kho."** + **"Tải văn bản lên"**, skeleton `aria-busy="true"` + visually hidden **"Đang tải…"**, và **"Không tải được danh sách văn bản. Thử lại."** với retry còn action upload

**Given** viewport <1024px hoặc zoom 200%
**When** E render
**Then** bảng thành stacked cards giữ đủ content, badge, nút xóa 44×44 và region role; không horizontal page scroll

**Given** Playwright e2e với fixture row queued/running
**When** chạy
**Then** badge, trạng thái xử lý, xóa và race 409 đều pass, và copy-lint chỉ thấy registry strings

**Story notes:** Badge aggregation: `{hits}/{total} đạt ✓ ổn định` khi `hits=total`, ngược lại `{hits}/{total} cần kiểm tra`; worst question wins; không còn ngưỡng recall/điểm phần trăm nào trong copy. Toàn bộ story thuộc slip #2: nếu cut, admin tối thiểu còn upload + seed. Tombstone: row biến mất khỏi E, dữ liệu vẫn còn; purge vật lý thuộc Story 2.9b. Cột "Thao tác" là header visually hidden, không phải string mới.

### Story 2.9a: Corpus Version Freeze: Fingerprint & Members

As a **Operator (Vượng)**,
I want `scripts/freeze_corpus.py <name>` kiểm tra quiet window, precondition 49 ready, tên hợp lệ và repo sạch, tính fingerprint từ member + chunking config, ghi `corpus_versions` và `corpus_version_docs`, rồi gắn fingerprint vào collection metadata,
So that mọi eval run sau này address được một corpus version bất biến và kiểm chứng được, trong khi Admin vẫn upload tiếp vào live.

**FRs:** FR-3 · **NFRs:** — · **UX-DRs:** — · **Estimate:** ~1.5 days (±50%) · **Slip:** never cut · **Depends on:** Stories 2.2a, 2.2b, 2.3b, 2.4, 2.5

**Acceptance Criteria:**

**Given** các member Document của corpus live
**When** fingerprint được tính
**Then** input là SHA-256 trên canonical JSON của sorted `(doc_id, content_hash, metadata)` với metadata đúng danh sách `law_id`, `title_vi`, `domain`, `doc_type`, `issued_date`, `effective_date`, `expiry_date`, `replaced_by`, `succeeds_law_id`, cộng chunking config hash

**Given** bộ fixture fingerprint cố định
**When** golden test chạy
**Then** fingerprint bằng đúng hex đã pin, và đổi một metadata hoặc một threshold chunking cho fingerprint khác

**Given** freeze hoàn tất
**When** query
**Then** `corpus_versions` có một row mỗi `(name, layout, tokenizer)` với `fingerprint`, `k1`, `b`, `avgdl`, `frozen_at`; `corpus_version_docs` có đúng 49 member

**Given** tên version
**When** validate
**Then** chỉ chấp nhận regex `^[a-z0-9][a-z0-9._-]{2,63}$`; tên sai exit 1 và stderr nêu regex

**Given** một tên đã tồn tại
**When** freeze chạy
**Then** exit 1, stderr nêu tên trùng, và không ghi row nào

**Given** working tree có thay đổi chưa commit
**When** freeze chạy
**Then** exit 1 và stderr nêu repo bẩn; không ghi gì

**Given** có job `queued` hoặc `running`
**When** freeze chạy
**Then** exit 2 và stderr nêu quiet window bị vi phạm; không ghi gì

**Given** corpus live không đúng 49 Document `ready`
**When** freeze chạy
**Then** exit 1 và stderr liệt kê `law_id` thiếu/không ready

**Given** một cặp `(layout, tokenizer)` mà Rungs under test cần nhưng collection không tồn tại
**When** freeze chạy
**Then** exit 3 với lỗi `layout_unavailable` nêu cặp thiếu và không ghi version row nào

**Given** mọi CLI của story
**When** chạy
**Then** exit codes đúng 0/1/2/3, chẩn đoán ra stderr, và không có frame SSE `event:`/`data:`

**Given** fingerprint đã tính
**When** freeze ghi metadata
**Then** `set_collection_metadata` ghi fingerprint lên từng collection cần dùng; nếu adapter không hỗ trợ metadata thì freeze vẫn thành công và manifest ghi `metadata_unavailable=true` (fallback corpus_versions-only)

**Story notes:** Snapshot, restore, git tag và manifest thuộc Story 2.9b. `corpus_version_docs` đã có từ Story 2.2a. Fingerprint dùng canonical JSON (sorted keys, NFC, ISO date) để ổn định giữa máy. Freeze timing (OQ-1) vẫn do owner chọn; script chỉ thi hành quiet window.

### Story 2.9b: Corpus Version Freeze: Snapshot, Restore & Tombstones

As a **Operator (Vượng)**,
I want snapshot từng collection cần dùng vào Supabase Storage kèm SHA-256, gzip/split khi vượt 50 MB, restore multipart, git tag + `freeze_manifest.json`, rebuild chỉ được chấp nhận khi fingerprint khớp, và tombstone giữ frozen version rebuildable,
So that một corpus version tồn tại độc lập với cluster, restore được, và việc xóa trên live không bao giờ phá một eval run đã freeze.

**FRs:** FR-3, FR-9 · **NFRs:** NFR-5, NFR-8 · **UX-DRs:** — · **Estimate:** ~2 days (±50%) · **Slip:** never cut · **Depends on:** Stories 2.2a, 2.2b, 2.3b, 2.4, 2.6b, 2.9a

**Acceptance Criteria:**

**Given** các collection cần dùng
**When** freeze snapshot
**Then** mỗi collection được snapshot, tải về, upload lên Supabase Storage, và `snapshot_sha256` ghi đúng checksum của file

**Given** file snapshot >50 MB
**When** freeze chạy với ngưỡng bị hạ trong test
**Then** file được gzip và nếu vẫn lớn thì split thành parts, và restore multipart cho checksum khớp

**Given** một file snapshot bị corrupt
**When** restore hoặc verify chạy
**Then** freeze/restore fail với exit 4 và không ghi version row nào

**Given** OQ-3 spike trên free tier
**When** chạy một round-trip snapshot thật ở tuần 2
**Then** kết quả được ghi lại trước khi implement restore; nếu round-trip không khả dụng, fallback rebuild-only được bật và version ghi `snapshot_status='unavailable'`

**Given** freeze hoàn tất
**When** ghi bằng chứng
**Then** git tag `corpus-<name>` trỏ commit chứa `corpus/manifest.csv`; `freeze_manifest.json` pin path + SHA-256 của `work/questions/eval_v2/master.json`, `dev.json`, `test.json`, `smoke.json`, `split_manifest.json`, `FREEZE.sha256`, cộng `corpus/manifest.csv`, timestamp và script hash; SHA-256 của manifest vào `freeze_manifest_sha256`

**Given** git tag fail
**When** freeze kết thúc
**Then** freeze vẫn thành công với `freeze_manifest_sha256` làm contingency và `git_tag=null`

**Given** snapshot parts trên Storage
**When** restore chạy
**Then** parts được tải, ghép, upload multipart, checksum khớp và point count khớp Supabase

**Given** snapshot mất, hỏng hoặc restore fail
**When** rebuild từ Supabase vào named collection
**Then** chỉ chấp nhận khi fingerprint khớp: CLI exit 0 khi khớp, exit 5 `fingerprint_mismatch` khi lệch; không dùng HTTP 409 ở đây (`/v1/ask` 409 `corpus_mismatch` thuộc Epic 3)

**Given** một Document là member của frozen version
**When** DELETE chạy
**Then** `deleted_at` được set, point chuyển `retired`, và test chứng minh Document không còn xuất hiện trong bất kỳ search nào

**Given** sync_check trên live có tombstone
**When** chạy
**Then** point `retired` của tombstone được coi là expected và exit 0

**Given** một Document bị tombstone
**When** purge vật lý được xét
**Then** purge chỉ chạy khi không frozen version nào tham chiếu; nếu còn tham chiếu thì rows, chunks và file vẫn còn

**Given** Qdrant cluster bị suspend/503
**When** freeze chạy
**Then** script abort trước mọi write (không version row, không Storage object, không git tag) và exit 4

**Given** route inventory của FastAPI
**When** audit chạy
**Then** chỉ `POST /v1/documents` và `DELETE /v1/documents/{id}` mutate `documents`/`chunks`; upload-url và mọi GET không mutate; seed/freeze là script vận hành; test fail khi có route mutate mới

**Story notes:** Snapshot arrays `snapshot_names`/`snapshot_paths` aligned theo `(layout, tokenizer)`; `snapshot_sha256` lưu checksum từng file. OQ-3 là prerequisite spike tuần 2, không phải AC runtime. Route audit chỉ soi bảng documents/chunks; `POST /v1/ask` ghi conversations/messages nên nằm ngoài phạm vi. Freeze không bao giờ xóa một frozen member.

### Story 2.10: Week-6 Capacity Measurement **[Epic 4 — move; week-6 checkpoint]**

As a **Operator (Vượng)**,
I want `scripts/capacity_report.py` đo lại corpus 49 Document — Article count từ expectations, DB size thật gồm chunks/terms/vocab/dense/indexes/TOAST, Qdrant RAM/disk và point count từng collection, cùng ước tính 3072-dim — rồi ghi PASS/FAIL so với free-tier limits,
So that corpus vừa free tier hoặc owner biết sớm phải cắt gì.

**FRs:** — · **NFRs:** NFR-4 · **UX-DRs:** — · **Estimate:** ~1 day (±50%) · **Slip:** defer to week-6 checkpoint (Epic 4) · **Depends on:** Stories 2.4, 2.9a

**Acceptance Criteria:**

**Given** corpus đã seed
**When** đo Article
**Then** script đọc `corpus/expectations/article_counts.csv` và report ghi tổng 4.885 cùng hai exception BLDS 2005 và 283/2026/NĐ-CP

**Given** Supabase
**When** đo DB
**Then** script chạy đúng các query đã pin (`pg_total_relation_size` cho `chunks`, `chunk_terms`, `vocab`; `pg_column_size` cho text và dense; kích thước index/TOAST) và tổng ba bảng là con số PASS/FAIL so với 500 MB

**Given** kết quả đo DB
**When** report render
**Then** có breakdown chunk text, dense, terms/vocab và indexes/TOAST, mỗi phần bằng đúng query tương ứng

**Given** dense bytes đo được ở dimension đã pin
**When** ước tính 3072-dim
**Then** report ghi `3 × dense_bytes` và label rõ là estimate, không phải số đo

**Given** Qdrant
**When** đo tài nguyên
**Then** RAM/disk lấy từ nguồn đã pin (console capture + API collection info), point count từng collection khớp Supabase, và nguồn được ghi trong report

**Given** đo xong
**When** kiểm collection
**Then** không còn collection tạm `tmp__*` nào và test đếm đúng tập collection được phép

**Given** mỗi lần chạy
**When** report render
**Then** có provenance gồm ngày, `git rev-parse HEAD`, corpus version/fingerprint, và headroom theo công thức `(limit − used) / limit × 100`

**Given** chạy hai lần trên cùng commit và cùng corpus
**When** so sánh
**Then** các số cấu trúc (DB bytes, Article count, point count) giống hệt; chỉ số Qdrant live được phép dao động và được ghi riêng

**Given** kết quả cuối
**When** ghi report
**Then** `reports/capacity-week6.md` có PASS/FAIL, limit, headroom và owner decision nếu vượt; script exit 0 khi PASS và exit 1 khi FAIL

**Story notes:** Story này không đổi code sản phẩm; nó tạo bằng chứng capacity và có thể defer mà không chặn Epic 2. Con số 4.647 Article trên 47 file chỉ còn là baseline lịch sử; con số hiện hành là 4.885 trên 49 Document.

**Coverage:** FR-1 → 2.3a, 2.3b, 2.4 · FR-2 → 2.1a, 2.1b · FR-3 → 2.2a, 2.9a, 2.9b · FR-6 → 2.3a, 2.3b, 2.6a, 2.7 · FR-8 → 2.2a, 2.5, 2.6b, 2.8 · FR-9 → 2.6b, 2.8, 2.9b · NFR-8 → 2.2a, 2.2b, 2.9b · NFR-4 → Epic 4 (Story 2.10 moves).

**Depends on**

| Story | Depends on |
|---|---|
| 2.1a | 1.2 |
| 2.1b | 2.1a |
| 2.2a | 1.2, 1.3, 2.1b |
| 2.2b | 2.1b, 2.2a |
| 2.3a | 2.1a, 2.1b, 2.2a |
| 2.3b | 2.1a, 2.1b, 2.2a, 2.2b, 2.3a |
| 2.4 | 2.1a, 2.1b, 2.2a, 2.2b, 2.3a, 2.3b |
| 2.5 | 2.2a, 2.4 |
| 2.6a | 1.3, 1.7, 2.3b, 2.4, 2.5 |
| 2.6b | 2.2b, 2.3b, 2.4, 2.5, 2.6a |
| 2.7 | 1.4, 1.7, 2.6a, 2.6b |
| 2.8 | 1.4, 1.7, 2.5, 2.6b, 2.7 |
| 2.9a | 2.2a, 2.2b, 2.3b, 2.4, 2.5 |
| 2.9b | 2.2a, 2.2b, 2.3b, 2.4, 2.6b, 2.9a |
| 2.10 | 2.4, 2.9a |

## Epic 3: Citizen Q&A with Trust Labels

A signed-in citizen asks legal questions in Vietnamese on phone or desktop, follows the two-phase progress, and receives an answer in which every Claim carries a Citation, labeled ✅/⚠️/❌ with gaps named honestly, sources openable, a domain filter and server-side conversation history. The pipeline realizes the ablation ladder V0→V5b through the one endpoint. (UJ-1)

Pre-cut scope (owner 2026-10-22, binding): FR-13 cross-references and the FR-18 explicit-signal path (detector, `clarify`, Version Note) are not built in Project 3 (slips #4 and #3); the history list and old-answer replay UI (slip #5) were pre-cut and restored by the owner on 2026-12-02 (Story 3.15); UI polish beyond a functional default-shadcn UI is not built (slip #6). Every affected story carries the marker and states what remains. The date window, the domain filter, server-side persistence/RLS/deletion, the account panel and the week-4 30-request latency measurement (owner 2026-11-03: reduced from 100) stay in scope.

### Story 3.1: Model Ports, Adapters & Week-2 Model Selection

As a **Developer**,
I want ba port còn lại với adapter thật cho DeepSeek, OpenAI Structured Outputs và nhà cung cấp rerank, một `call_structured()` dùng chung, hàm `retrieval_metrics` article-mode dùng chung, và một quy trình chọn model tuần 2 theo hướng research-agent kèm trial Dev tùy chọn trên đúng một knob,
So that mọi model được chọn bằng cấu hình, checker luôn khác họ generator, và checkpoint tuần 2 có quyết định model truy vết được thay vì tên model đoán trước.

**FRs:** FR-16 (checker adapter portion), FR-35 (`call_structured` portion) · **NFRs:** NFR-6 · **UX-DRs:** — · **Estimate:** ~2.5 days (±50%) · **Slip:** never cut · **Depends on:** Stories 1.3, 2.2a, 2.2b

**Acceptance Criteria:**

**Given** `api/rag/contracts.py` và `api/adapters/`
**When** tôi viết ba port
**Then** tồn tại đúng ba protocol `Generator` (`generate_stream`), `Checker` (`check_batch`) và `Reranker` (`rerank`), mỗi protocol có request/result model Pydantic riêng, và một test import assert đúng ba tên này

**Given** import graph của toàn repo
**When** boundary test chạy
**Then** không có import SDK provider nào (`deepseek`, `openai`, embedder SDK, SDK rerank) ngoài `api/adapters/`

**Given** `api/config/models.yaml`
**When** config load
**Then** mỗi role có đủ bốn field `provider`, `model`, `family`, `price_ref`

**Given** một role thiếu `family`
**When** config load
**Then** load fail với `ConfigError` nêu tên role

**Given** `models.yaml` có `checker.family == generator.family`
**When** config load
**Then** load fail với `ConfigError`

**Given** fake port trả output sai schema ở lần gọi đầu
**When** `call_structured(port, schema, prompt)` chạy
**Then** port được gọi đúng hai lần (một retry)

**Given** fake port trả output sai schema ở cả hai lần
**When** `call_structured` chạy
**Then** kết quả là `ParseFailure{stage, reason, raw}` với `raw` nguyên văn

**Given** fake port trả output sai schema ở cả hai lần
**When** `call_structured` chạy
**Then** không có verdict hay object nghiệp vụ nào được ghi (test assert zero side effect)

**Given** adapter generator DeepSeek
**When** generate chạy
**Then** caller chỉ nhận full content sau khi stream kết thúc

**Given** adapter generator DeepSeek
**When** generate chạy
**Then** `ttft_ms` và token usage được ghi, temperature là 0

**Given** adapter checker OpenAI
**When** `check_batch` chạy
**Then** một request duy nhất mang mọi Claim + chunk text + JSON schema Structured Outputs

**Given** adapter checker nhận 429 ở lần gọi đầu
**When** `check_batch` chạy
**Then** request được retry đúng một lần và kết quả trả về bình thường

**Given** provider trả 429 hoặc timeout ở cả hai lần
**When** adapter chạy
**Then** ném đúng loại `GeneratorUnavailable`/`CheckerUnavailable`/`RerankUnavailable` theo port và không trả nội dung một phần

**Given** generator stream bị đứt giữa chừng
**When** adapter xử lý
**Then** adapter retry một lần rồi ném `GeneratorUnavailable`, không trả nội dung một phần

**Given** adapter rerank gặp API error hoặc timeout
**When** rerank chạy
**Then** ném `RerankUnavailable` và không trả thứ tự một phần

**Given** `eval/tools/eval_retrieval.py` được promote
**When** scoring article mode chạy
**Then** hàm dùng chung `retrieval_metrics(...)` import được từ `eval/tools/` và tính trên đơn vị `(law_id, article_id)`, một gold Article tính khi bất kỳ chunk top-5 nào có `article_ids` chứa nó

**Given** output page mode
**When** report sinh
**Then** page mode chỉ mang nhãn "diagnostic" và không bao giờ xuất hiện dưới nhãn Recall@k

**Given** `scripts/bakeoff.py` và `work/` fixtures (`work/data/fulltext_cache`, `work/questions/eval_v2/dev.json`, `FixtureSearchIndex`)
**When** selection tuần 2 chạy
**Then** note `eval/runs/model-selection-<date>.md` ghi cho từng role một model được chọn kèm nguồn tham chiếu, lý do một dòng và embedding dimension

**Given** không chạy Dev trial
**When** note selection được ghi
**Then** note ghi rõ "no Dev trial run" và `models.yaml` vẫn được pin từ note

**Given** Dev trial tùy chọn chạy 2–3 candidate
**When** so sánh
**Then** config của các candidate chỉ khác đúng một knob (diff đúng một field, mọi field khác giữ nguyên)

**Given** Dev trial chạy
**When** report sinh
**Then** mỗi candidate có article-mode Recall@5 và MRR qua `retrieval_metrics`, ghi vào `eval/runs/model-selection-<date>.json`

**Given** Dev trial chạy
**When** report sinh
**Then** mỗi candidate có index size và p50 latency đo trên ≥30 query tuần tự, cold start bị loại trừ

**Given** một candidate lỗi giữa trial
**When** report sinh
**Then** candidate lỗi có row riêng với lý do

**Given** một candidate lỗi giữa trial
**When** report sinh
**Then** mọi candidate còn lại vẫn có đủ row metrics

**Given** report trial không đầy đủ
**When** pin `models.yaml`
**Then** việc pin bị chặn cho đến khi trial chạy lại đủ

**Given** một lần selection/trial
**When** kết thúc
**Then** artifact chứa snapshot `models.yaml` (nội dung + hash) của lần chạy

**Given** kết quả selection
**When** tôi ghi `models.yaml`
**Then** mỗi role pin `model` + `selection_id`

**Given** một model id được đổi trong `models.yaml`
**When** parity test với fake adapter chạy
**Then** pipeline không đổi hành vi (chỉ adapter resolution đổi, zero thay đổi code)

**Given** repo và secrets
**When** kiểm tra
**Then** không có file key nào bị commit và `.env*` vẫn bị ignore

**Given** một file `*.key`/`*.pem` được thêm
**When** commit
**Then** gitignore entry phải tồn tại trước (CI assert)

**Story notes:** Embedder port và `models.yaml` là nền từ Story 2.2a; story này thêm ba port còn lại và promote `eval_retrieval.py` (article mode + `retrieval_metrics`); CLI/report thuộc Story 3.3. Checker–human agreement (file 150 Claim, ngưỡng >15%, addendum §B) là E4 prerequisite (FR-28) và không có AC nào ở Epic 3 phụ thuộc vào nó. Selection và trial chạy trên `work/` fixtures cho đến khi 2.4 seed lands. p50 protocol: request tuần tự, cold start loại trừ; per-arm percentile thuộc Epic 4. Số đo NFR-2 30 request (owner 2026-11-03: giảm từ 100) thuộc Story 3.3. Tên model và giá phải refresh sau 2027-04 (addendum §B).

### Story 3.2: RungConfig, Presets, Prompt Files & Config Hash

As a **Developer**,
I want một `RungConfig` frozen với đầy đủ preset trong `rungs.yaml` (kèm `layout=none`, `xref_cap`, pool sizes có tên và preset metadata ngoài config), prompt file có version header, và một `config_hash` tất định theo RFC 8785 JCS,
So that mọi Rung và Baseline Arm chạy đúng một pipeline, `/v1/ask` chỉ nhận tên preset, và mọi con số eval truy được về đúng cấu hình đã sinh ra nó.

**FRs:** FR-38 (preset definitions) · **NFRs:** NFR-6 · **UX-DRs:** — · **Estimate:** ~2 days (±50%; tăng từ ~1.5 ngày vì thêm việc dọn enum `Rung` và `SEED_LAYOUTS`, 2026-10-30) · **Slip:** never cut · **Depends on:** Stories 3.1, 2.2a

**Acceptance Criteria:**

**Given** `api/rag/config.py`
**When** tôi định nghĩa `RungConfig`
**Then** model là Pydantic frozen, `extra="forbid"`, với field set đúng: `layout` (`fixed`|`article`|`article_bc`|`none`), `dense`, `sparse` (`off`|`bm25`), `tokenizer`, `fusion`, `rerank`, `rewrite`, `grounding` (`off`|`observe`|`shadow`|`enforce`), `refusal_gate`, `refusal_threshold`, `abstain_prompt`, `features{split_parts, exceptions_prompt, xref, version_select}`, `xref_cap`, `retrieve_top_k`, `rerank_pool_size`, `top_k`, `context_token_budget`, model ids, temperature 0, prompt-set hash, `rrf_k` (một test assert exact field set)

**Given** `RungConfig`
**When** kiểm tra field set
**Then** không có field `thesis_phase` hay `tuned` trong model

**Given** `api/config/rungs.yaml`
**When** config load
**Then** có đúng 13 preset: B0, V0, V3, V4, V5a, V5b, V6, V6_shadow, `prod`, B_thr, B_prompt, V5a_v4, V6_v4 (từ 2026-11-21; trước đó 11, chưa có V6 và V6_shadow; `V6_v4` là preset thesis-phase thêm ở Story 4.4d/Epic 5, tính vào thì tổng là 14), mỗi preset có `description` (`B2`, `V1a_nofeat`, `V2_syl`, `V1a`, `V1b`, `V2` đã bị bỏ ngày 2026-10-30)

**Given** enum `Rung` trong `api/rag/contracts.py` (hiện còn `B2`, `V1a`, `V1a_nofeat`, `V1b`, `V2`, `V2_syl` từ Story 1.3)
**When** story này bắt đầu
**Then** việc đầu tiên là bỏ sáu thành viên đó, chạy lại `scripts/export_openapi.py` và sinh lại `web/lib/api-types.ts`, và một test assert tập thành viên `Rung` bằng đúng tập tên preset (13 từ 2026-11-21)

**Given** `SEED_LAYOUTS` trong `api/rag/ingest/stages.py` (hiện 4 chunk set: `fixed/word`, `article/word`, `article_bc/word`, `article_bc/syllable`)
**When** story này bắt đầu
**Then** `SEED_LAYOUTS` còn đúng 2 chunk set (`fixed/word`, `article_bc/word`), `seed_corpus.py`, `freeze_corpus.py`, `restore_corpus.py` và test của chúng chạy với 2 set, và dung lượng 4 → 2 collection được ghi lại cho Story 2.10

**Given** `rungs.yaml`
**When** parse
**Then** mỗi preset có metadata `thesis_phase` và `tuned` nằm cạnh preset, ngoài `RungConfig`

**Given** preset `prod`
**When** config load
**Then** `prod` là alias của V6 và có `grounding=off`, `abstain_prompt=true` (contract test; từ 2026-11-21, trước đó alias của V5b với `grounding=enforce`)

**Given** preset `V3`
**When** đọc description
**Then** V3 ghi đúng "article_bc chunks + one BM25 sparse leg + RRF fusion + rerank; bundles chunking, breadcrumb, sparse leg, fusion, word segmentation and rerank (V1a/V1b/V2 removed 2026-10-30)"

**Given** preset có `refusal_gate=score_threshold`
**When** validate
**Then** `refusal_threshold` bắt buộc và hữu hạn

**Given** preset `B_thr`
**When** config load
**Then** preset mang placeholder `{refusal_threshold: 0.0}` với metadata `tuned=false`; giá trị thật do Epic 4 tune trên Dev

**Given** bảng conformance `api/tests/fixtures/rungs-conformance.json`
**When** test tham số hóa chạy
**Then** mỗi preset khớp đủ 9 field layout/dense/sparse/tokenizer/fusion/rerank/rewrite/grounding/features với row kỳ vọng

**Given** row `B0` và `V0`
**When** conformance test chạy
**Then** cả hai có `features.split_parts=true` và `features.exceptions_prompt=true`

**Given** row `V3`
**When** conformance test chạy
**Then** row có `features.xref=true` và `features.version_select=true`

**Given** preset V4, V5a_v4, V6_v4
**When** config load
**Then** chúng được khai báo `rewrite=true`, `thesis_phase=true` trong `rungs.yaml`

**Given** request dùng V4
**When** gọi `/v1/ask` ở Epic 3
**Then** bị từ chối 409 `rung_not_available` trước khi stage nào chạy (fake ports ghi 0 call); assertion về hành vi rewrite của V4 chỉ thuộc Epic 5, nơi preset trở nên reachable

**Given** hai lần load cùng file và cùng prompt hash
**When** tính `config_hash`
**Then** canonical JSON và hash giống hệt nhau

**Given** một prompt file, một model id hoặc `rrf_k` bị sửa
**When** tính `config_hash`
**Then** hash đổi

**Given** canonicalization
**When** test golden hash chạy
**Then** `config_hash` là SHA-256 trên RFC 8785 JCS của resolved config ở dạng NFC/LF, pin bởi fixture `api/tests/fixtures/config-hash.golden.json`

**Given** `api/prompts/`
**When** kiểm tra
**Then** có `split.md`, `claims.md`, `exceptions.md`, `ground.md`, `abstain.md`, mỗi file có version header

**Given** một prompt file
**When** tính `config_hash`
**Then** hash phủ cả version header lẫn body của file

**Given** document text chứa câu giống chỉ dẫn
**When** prompt được dựng
**Then** text đó chỉ xuất hiện bên trong quoted data block (fixture injection)

**Given** `POST /v1/ask` với flag rời (`layout`, `grounding`, `rerank`…)
**When** request đến
**Then** bị 422

**Given** preset name không tồn tại
**When** request đến
**Then** 422 `unknown_rung`

**Given** request có `X-Eval-Key`
**When** gọi với `rung=V3`, `debug=true`, `stop_after=rerank`
**Then** mọi field eval được honor (rung V3, đúng một debug event, `stopped_after="rerank"`)

**Given** request có admin JWT nhưng không `X-Eval-Key`
**When** gọi với `rung=V3` và `debug=true`
**Then** `rung` và `debug` được honor

**Given** request có admin JWT nhưng không `X-Eval-Key`
**When** gọi với `rung=B_thr` hoặc `rung=B_prompt`
**Then** bị từ chối 409 `rung_not_available` (chỉ `X-Eval-Key` mở hai preset này)

**Given** request không có quyền eval và mang `question_date=2020-01-01`
**When** xử lý
**Then** `question_date_source=today` và giá trị `2020-01-01` không xuất hiện trong `meta`/`pipeline_log`

**Given** request không có quyền eval và mang `rung=V3`
**When** xử lý
**Then** request chạy `prod`

**Given** contract test của config
**When** CI chạy
**Then** test fail nếu `prod` không có `grounding=off` và `abstain_prompt=true` (từ 2026-11-21, trước đó fail nếu `prod.grounding != enforce`)

**Given** contract test của config
**When** CI chạy
**Then** test fail nếu một preset `grounding=off` có thể được chọn làm `prod`

**Given** contract test của config
**When** CI chạy
**Then** test fail nếu `checker.family == generator.family`

**Given** một PR đổi `api/rag/contracts.py`
**When** CI chạy
**Then** job diff fail nếu `api/openapi.json` hoặc `web/lib/api-types.ts` không được sinh lại trong cùng PR

**Story notes:** Contract package đã chốt trong spine (owner 2026-10-22): `layout=none` cho B0, `xref_cap`, pool sizes `retrieve_top_k`/`rerank_pool_size`, metadata `thesis_phase`/`tuned` ngoài `RungConfig`, `rung_not_available` (409), `unknown_rung` (422) — trích dẫn như đã có, không cần owner sync. Gating matrix được pin ở đây nhưng enforce thật ở Story 3.9. B_thr/B_prompt chỉ reachable với `X-Eval-Key` (AD-12/AD-19). V4/V5a_v4/V6_v4 là chỗ giữ chỗ cho Epic 5; `rewrite` không được implement ở Epic 3.

### Story 3.3: V0 Pipeline End-to-End, Article-Mode Scoring & Week-4 Checkpoint

As a **Developer**,
I want pipeline chạy trọn từ câu hỏi đến draft answer ở V0 và B0, article-mode scorer cho Recall@5, và checkpoint tuần 4 đo được trên `work/` fixtures lẫn corpus seed,
So that V0 thực sự chạy end-to-end trước tuần 4, mọi Rung sau chỉ là thêm stage vào cùng một pipeline, và NFR-2 có số đo 100 request thật.

**FRs:** FR-10 (pipeline + no-diacritics portion), FR-11, FR-12 (scorer portion), FR-17 (empty-retrieval portion) · **NFRs:** NFR-2 (week-4 measurement) · **UX-DRs:** — · **Estimate:** ~4 days (±50%) · **Slip:** never cut · **Depends on:** Stories 3.2, 2.2a, 2.2b, 2.4 (or `work/` fixtures until 2.4 lands), 1.7

**Acceptance Criteria:**

**Given** `api/rag/pipeline.py`
**When** chạy preset V0
**Then** stage order thực thi là `lang_check → split_parts → retrieve → hydrate → context → generate → compose → emit`

**Given** preset V0
**When** chọn collection
**Then** request chỉ đọc `live__fixed__word`

**Given** checkpoint tuần 4 cần collection `fixed`
**When** chuẩn bị run
**Then** collection được dựng bằng `scripts/rebuild_index.py --layout fixed` trước gate và drop sau khi artifact được ghi (cả hai bước có trong report)

**Given** preset B0
**When** chạy
**Then** không có retrieve/hydrate/context và generator nhận câu hỏi trực tiếp

**Given** preset B0
**When** emit claim
**Then** claim không có citation thật (eval-only)

**Given** preset B0
**When** request không có `X-Eval-Key`
**Then** bị từ chối (B0 chỉ reachable với `X-Eval-Key`)

**Given** một câu hỏi không phải tiếng Việt
**When** `lang_check` chạy
**Then** stream chỉ có `meta` và terminal `final{answer_status:null, message_vi}`

**Given** một câu hỏi không phải tiếng Việt
**When** `lang_check` chạy
**Then** `message_vi` bằng đúng string registry UX-DR14 "Hệ thống hiện chỉ trả lời câu hỏi bằng tiếng Việt."

**Given** một câu hỏi không phải tiếng Việt
**When** `lang_check` chạy
**Then** generator và checker nhận 0 call (fake ports đếm)

**Given** câu hỏi tiếng Việt không dấu
**When** `lang_check` chạy
**Then** câu hỏi được chấp nhận và pipeline đi tiếp

**Given** một câu hỏi nhiều ý
**When** `split_parts` chạy
**Then** `parts` event mang `parts[{part_id, text}]`

**Given** split thành công
**When** claim được sinh
**Then** mọi claim mang đúng `part_id` gốc

**Given** split thành công
**When** stage kết thúc
**Then** kết quả split + attribution được ghi vào stage result để Story 3.9 ghi `pipeline_log`

**Given** split trả output hỏng sau một retry
**When** pipeline xử lý
**Then** toàn bộ câu hỏi thành một Part duy nhất và `meta.split_fallback=true`

**Given** split fallback xảy ra
**When** Story 3.9 ghi log
**Then** row `pipeline_log` mang cột `split_fallback=true` (carrier được pin ở đây)

**Given** một Part
**When** retrieve chạy
**Then** `retrieve_top_k` dense hit được lấy từ đúng collection của layout

**Given** nhiều Part
**When** retrieve xong
**Then** hit được union/dedupe theo `chunk_id`

**Given** một hit
**When** hydrate
**Then** text được đọc từ Supabase theo `chunk_id`

**Given** một hit không có chunk trong Supabase
**When** hydrate
**Then** hit bị drop và log `sync_fault`

**Given** mọi Part có zero hit
**When** pipeline xử lý
**Then** generator nhận 0 call

**Given** mọi Part có zero hit
**When** compose
**Then** mỗi Part nhận đúng một `gap{kind:part_not_found}`

**Given** mọi Part có zero hit
**When** terminal
**Then** `final.answer_status=refused`

**Given** context budget
**When** dựng context
**Then** chunk được thêm theo rank cho đến khi đầy `context_token_budget` và không bao giờ vượt budget

**Given** context budget
**When** đếm token
**Then** phép đếm dùng tokenizer của generator (fixture word/syllable cho kết quả khác nhau)

**Given** `context_token_budget=0`
**When** dựng context
**Then** context có 0 chunk và run đi theo đường refusal empty-retrieval (generator 0 call)

**Given** chunk đầu tiên vượt budget còn chunk sau vừa
**When** dựng context
**Then** chunk đầu bị bỏ qua, chunk sau vẫn được thêm, và run ghi `context_overflow=true`

**Given** generate
**When** generator trả structured claims
**Then** mỗi claim có `{part_id, text, cited_chunk_ids}` và claim từ exceptions prompt mang `kind=exception`

**Given** generate trả output hỏng sau một retry
**When** pipeline xử lý
**Then** terminal `error{generation_failed}` và zero claim được emit

**Given** route transport của story này
**When** client kết nối
**Then** grammar `meta → status/parts → retrieved → claim/gap → đúng một terminal` pass `api/tests/test_stream_contract.py` (bộ test này thuộc Story 3.3; Story 3.9 mở rộng, không nhân bản)

**Given** mọi event
**When** serialize
**Then** `data:` mang đủ `type`, `schema_version`, `request_id`, `seq` tăng đơn điệu

**Given** route transport của story này
**When** request `prod`
**Then** bị từ chối (endpoint sản phẩm thuộc Story 3.9)

**Given** route transport của story này
**When** request anonymous
**Then** 401

**Given** request eval mang `rung=V0`/`B0`, `debug=true` hoặc `stop_after=retrieve`
**When** không có `X-Eval-Key` và không phải admin JWT
**Then** các field đó bị bỏ qua

**Given** `debug=true`
**When** stream
**Then** đúng một event `debug` được gửi trước terminal

**Given** `stop_after=retrieve`
**When** stream
**Then** terminal `final{answer_status:null, stopped_after:"retrieve"}` và debug vẫn được gửi

**Given** mọi stage
**When** chạy
**Then** `usage.timings_ms` có đủ 15 key cố định `lang_check, split, tokenize, embed, qdrant, hydrate, xref, rerank, gate, context, generate_ttft, generate, ground, compose, total` cộng `time_to_first_status_ms`

**Given** một stage tắt
**When** ghi timing
**Then** key của stage đó bằng 0

**Given** generator stream
**When** đo
**Then** `generate_ttft` được đo trên provider stream đã buffer và clock là monotonic server-side

**Given** `eval/tools/eval_retrieval.py` CLI
**When** chạy article mode trên debug chunks của route
**Then** Recall@5 đếm distinct gold Articles (một Article chỉ tính một lần)

**Given** output page mode
**When** CLI báo
**Then** page mode chỉ mang nhãn "diagnostic" và không bao giờ được báo là Recall@k

**Given** Dev retrieval gate 527 câu
**When** chạy V0 với `stop_after=retrieve`
**Then** số LLM call của run bằng 0 (split lấy từ local cache hoặc bypass)

**Given** Dev retrieval gate 527 câu
**When** chạy V0
**Then** `eval/runs/dev527-v0-<date>.json` ghi Recall@5 tổng, Recall@5 theo question type và MRR, đánh dấu descriptive

**Given** report gate tuần 4
**When** đọc
**Then** report ghi quyết định "no SM-4 gate at week 4" (checkpoint descriptive)

**Given** Dev slice không dấu
**When** report tuần 4 sinh
**Then** report có một mục no-diacritics ghi n và Recall@5, đánh dấu descriptive

**Given** 20 câu Dev trong `eval/fixtures/dev20.json`
**When** chạy V0 end-to-end qua route
**Then** cả 20 câu trả về terminal event hợp lệ

**Given** 20 câu Dev
**When** chạy xong
**Then** không claim nào thiếu `part_id`

**Given** 20 câu Dev
**When** chạy xong
**Then** bảng latency/token theo stage được ghi vào `eval/runs/dev20-<date>.json`

**Given** 100 request tuần tự trên deployed backend với `stage_cache=false`, cold start loại trừ
**When** chạy V0
**Then** mọi request có status đầu tiên < 3 s (assert)

**Given** 100 request tuần tự
**When** chạy xong
**Then** p50/p95 được ghi cho từng key trong 15 timing key vào `eval/runs/week4-latency-<date>.json`

**Given** run latency tuần 4
**When** ghi artifact
**Then** artifact ghi rõ `stage_cache=false` và cold start bị loại trừ

**Story notes:** Route ở story này là transport eval-only, không phải endpoint sản phẩm: `prod`, `question_date`, history, `corpus_version`, `clarify`, `pipeline_log` đầy đủ và ma trận quyền eval thuộc Story 3.9; route từ chối `prod`. Story 3.3 sở hữu bộ grammar test; 3.9 mở rộng cùng bộ, không tạo file thứ hai. Fixtures: `work/data/fulltext_cache`, `work/questions/eval_v2/dev.json`, `FixtureSearchIndex` cho đến khi 2.4 lands. Đo NFR-2 100 request thuộc story này (owner 2026-10-22); per-arm percentile và cold start thuộc Epic 4. Ở V0 grounding `off`, claim có `verdict=unchecked` và chỉ tồn tại cho eval. `doc_search_checks` của Epic 2 không được đọc ở Epic 3.

### Story 3.4: Layout Selection, Question-Date Window & Domain Filter

As a **Developer**,
I want V0 và V3 chọn đúng layout, `build_filter` áp date window theo `question_date`, và `resolve_question_date()` là một hàm thuần dùng chung,
So that câu hỏi không có tín hiệu thời gian chỉ thấy luật còn hiệu lực tại ngày hỏi, và cùng một hàm ngày được pipeline lẫn endpoint sử dụng.

**[PRE-CUT slip #4 — owner 2026-10-22: not built in Project 3]** — FR-13 xref không được xây: per-Article Chunks vẫn giữ exception trong cùng Article; SM-7 báo ở baseline.

**[PRE-CUT slip #3 — owner 2026-10-22: not built in Project 3]** — FR-18 explicit-signal switching (`detect_version_signal`, Version Note) không được xây: date window vẫn bật, không Document ngoài window nào được cite, SM-6 giữ.

**FRs:** FR-4, FR-31 (filter portion), FR-37 (filter/resolve portion), FR-13 (pre-cut), FR-18 (pre-cut) · **NFRs:** — · **UX-DRs:** — · **Estimate:** ~2.5 days (±50%; giảm từ ~3 ngày vì bỏ V1a/V1b, 2026-10-30) · **Slip:** FR-13 pre-cut #4; FR-18 signal portion pre-cut #3 · **Depends on:** Stories 3.3, 2.2b, 2.5, 2.2a

**Acceptance Criteria:**

**Given** preset V0
**When** pipeline chọn collection
**Then** request chỉ chạm `live__fixed__word`

**Given** preset V3
**When** pipeline chọn collection
**Then** request chỉ chạm `live__article_bc__word`

**Given** collection `article_bc`
**When** embed text của chunk
**Then** embedded text có breadcrumb (fixture)

**Given** collection `fixed`
**When** embed text của chunk
**Then** embedded text là cửa sổ token cố định và không có breadcrumb (fixture)

**Given** hai collection `live__fixed__word` và `live__article_bc__word`
**When** chuẩn bị chạy V0 và V3
**Then** cả hai đã có từ seed và đóng băng (`SEED_LAYOUTS` còn 2 set), và `scripts/rebuild_index.py --layout fixed` / `--layout article_bc` với `--tokenizer word` dựng lại được từ Supabase

**Given** collection của layout cần dùng không tồn tại
**When** request chạy
**Then** terminal `error{code:"layout_unavailable", retryable:false}`

**Given** collection thiếu
**When** request chạy
**Then** zero claim được emit

**Given** `version_select` on
**When** `build_filter(ctx)` chạy
**Then** filter Qdrant chứa `lifecycle=ready` AND `effective_date <= question_date` AND `(expiry_date IS NULL OR expiry_date >= question_date)` (serialized filter so với fixture)

**Given** một Document ngoài window có dense score cao nhất
**When** retrieve
**Then** Document đó không bao giờ được trả về

**Given** fixture `api/tests/fixtures/date-window-boundary.json` gồm đúng 12 ngày biên
**When** unit test so `build_filter` với `effective_status_at`
**Then** cả 12 row cho cùng kết luận in/out

**Given** `resolve_question_date()` với request eval-privileged có `question_date`
**When** gọi
**Then** trả đúng giá trị đó ở dạng date-only `YYYY-MM-DD`

**Given** request không privileged có `question_date`
**When** gọi `resolve_question_date()`
**Then** trả today theo Asia/Ho_Chi_Minh với `source=today`

**Given** request không có `question_date`
**When** gọi `resolve_question_date()`
**Then** trả today theo Asia/Ho_Chi_Minh với `source=today`

**Given** clock injectable đặt 23:59:59 và 00:00:00 ICT
**When** gọi `resolve_question_date()`
**Then** ngày trả về là ngày lịch ICT tương ứng (unit test)

**Given** request có `domain`
**When** build filter
**Then** điều kiện domain nằm trong Qdrant filter

**Given** domain "Tất cả"
**When** build filter
**Then** không có điều kiện domain nào được thêm

**Given** một Document ngoài domain
**When** retrieve
**Then** Document đó không bao giờ lọt vào top-k

**Given** preset V0/B0
**When** build filter
**Then** không có predicate ngày nào

**Given** preset V0/B0
**When** một Document được cite
**Then** `effective_status_at(doc, question_date)` của nó được tính và ghi vào dữ liệu citation/`pipeline_log` (SM-6 scorable ở mọi Rung)

**Story notes:** `effective_status_at` có từ Story 2.5; story này thêm `build_filter` và `resolve_question_date()`; Story 3.9 gọi lại đúng hàm resolve này (không viết bản thứ hai). `features.xref` vẫn là field config cho Epic 5 nhưng không stage nào đọc ở Epic 3; `version_select` on chỉ có nghĩa là date window. Không có `detect_version_signal`, không `version_note` ở Epic 3 (slip #3); không Document ngoài window nào bị cite nên SM-6 vẫn đứng bằng date window. Từ 2026-10-30 V1a, V1b, V2 và `V1a_nofeat` đã bị bỏ hẳn: story chỉ còn chọn layout cho V0 và V3, date window và domain filter. Tên story đổi để khớp nội dung và khóa trong `sprint-status.yaml` đổi theo. Estimate đã tính lại ngày 2026-10-30 theo phạm vi mới (phán đoán, chưa đo).

### Story 3.5: Hybrid Retrieval & BM25 Validation

As a **Developer**,
I want V3 dùng đúng một sparse vector `sparse_bm25` với trọng số tính client-side, fusion RRF qua một Query API call, và cùng một hàm `tokenize()` cho ingest lẫn truy vấn,
So that hybrid retrieval trong V3 trung thực (sparse + fusion + segmentation đi cùng nhau, không tách riêng) và tuần 6 có bằng chứng BM25 khớp `bm25s` theo tiêu chí đăng ký trước.

**FRs:** FR-12 (retrieval portion) · **NFRs:** — · **UX-DRs:** — · **Estimate:** ~2 days (±50%; giảm từ ~2.5 ngày vì bỏ `V2_syl` và so sánh V1b/V2, 2026-10-30) · **Slip:** never cut · **Depends on:** Stories 3.4, 2.2a, 2.2b, 2.1b

**Acceptance Criteria:**

**Given** preset V3
**When** retrieve chạy
**Then** đó là một Query API call với hai `prefetch` leg (dense + `sparse_bm25`) và `RrfQuery(k=rrf_k)` từ preset

**Given** `rrf_k` trong preset
**When** config load
**Then** `rrf_k < 1` fail với `ConfigError`

**Given** `rrf_k`
**When** tính `config_hash`
**Then** `rrf_k` nằm trong hash

**Given** query text
**When** dựng sparse query vector
**Then** vector là unique term sau `tokenize(text, tokenizer)` với trọng số Lucene IDF

**Given** sparse scoring
**When** query chạy
**Then** `sparse_bm25` không có modifier; client gửi unique term id với trọng số Lucene IDF tính từ thống kê chunk `ready` của collection được tìm trong Supabase; trọng số document không đổi

**Given** `chunk_terms` và `corpus_versions(k1,b,avgdl)`
**When** tính sparse weight
**Then** dùng đúng công thức `tf·(k1+1)/(tf + k1·(1 − b + b·dl/avgdl))`

**Given** `avgdl=0` hoặc term vắng mặt
**When** tính weight
**Then** weight là 0 hữu hạn

**Given** weight NaN hoặc âm
**When** tính
**Then** bị từ chối

**Given** corpus tokenizer `word`
**When** chạy V3
**Then** request chỉ chạm `live__article_bc__word`

**Given** query mà mọi term đều OOV
**When** dựng sparse leg
**Then** sparse leg bị bỏ và request chạy dense-only

**Given** query all-OOV
**When** chạy
**Then** không có error nào được trả

**Given** fixture `eval/fixtures/bm25-queries.json`
**When** kiểm tra
**Then** fixture chứa đúng 100 Dev query id

**Given** `scripts/validate_bm25.py` và `bm25s` 0.3.13
**When** so sánh top-10 với cùng token, cùng `k1`, `b`, không filter
**Then** report ghi exact-order rank agreement từng query và overall, với tiêu chí đăng ký trước ≥95%

**Given** một query lệch
**When** report sinh
**Then** có một diff row cho query đó trong `eval/runs/bm25-validate-<date>.json`

**Given** `scripts/validate_bm25.py`
**When** chạy
**Then** script không ghi vào index (0 mutation)

**Given** Dev retrieval gate
**When** chạy V3 và V0
**Then** report ghi Recall@5/MRR/index size/query latency cho cả hai, kèm delta paired mô tả (không SM-4 gate)

**Given** preset V0
**When** chạy
**Then** zero sparse prefetch leg và zero fusion

**Story notes:** V3 bundle nhiều thay đổi (chunk theo Điều + breadcrumb, sparse leg, RRF, word segmentation, rerank) và report phải nói rõ, không quy gain cho BM25 một mình (PRD §4). `V2_syl` đã bị bỏ ngày 2026-10-30: segmentation không được tách riêng và report nói rõ điều đó; giá trị `tokenizer=syllable` vẫn hợp lệ trong `RungConfig`, và `rebuild_index.py` đã có flag `--tokenizer` từ Epic 2 nên story này không thêm flag. Từ 2026-10-30 V2 không còn là preset riêng: hybrid là một phần của V3. Tên story đổi để khớp nội dung và khóa trong `sprint-status.yaml` đổi theo. Estimate đã tính lại ngày 2026-10-30 theo phạm vi mới (phán đoán, chưa đo). Tune `k1`/`b` trên Dev thuộc Epic 4; Epic 3 dùng default 1.2/0.75 và ghi lại. Tiêu chí `bm25s` được đăng ký trước khi chạy tuần 6.

### Story 3.6: V3 Rerank, Degraded Mode, Refusal Gate & status.compute

As a **Developer**,
I want V3 rerank sau retrieve với pool rộng hơn, một degraded mode khi rerank lỗi, stage `gate` nằm sẵn giữa rerank và context nhưng tắt, và `status.compute` là hàm thuần đầy đủ,
So that V3 là Rung cuối trước Grounding Check, FR-23 không bao giờ làm mất câu trả lời, và Answer Status chỉ được tính từ dữ liệu.

**FRs:** FR-17 (status portion), FR-23, FR-38 (gate stage portion) · **NFRs:** — · **UX-DRs:** — · **Estimate:** ~2 days (±50%) · **Slip:** never cut · **Depends on:** Stories 3.5, 3.1, 3.2

**Acceptance Criteria:**

**Given** preset V3
**When** rerank chạy
**Then** pool lấy từ fused order theo `rerank_pool_size`

**Given** nhiều Part
**When** rerank
**Then** mỗi Part được rerank với text của chính Part đó

**Given** một chunk xuất hiện ở nhiều Part
**When** union
**Then** chunk chỉ còn một lần với score cao nhất

**Given** rerank xong
**When** cắt top-k
**Then** còn đúng `top_k` chunk trước context

**Given** rerank chỉ trả kết quả cho một phần documents
**When** pipeline xử lý
**Then** các document thiếu giữ thứ tự fused sau nhóm đã rerank (hành vi đã chọn)

**Given** rerank chỉ trả kết quả một phần
**When** pipeline xử lý
**Then** `degraded=true`

**Given** rerank API lỗi hoặc timeout
**When** pipeline xử lý
**Then** pipeline tiếp tục với fused order và `degraded=true`

**Given** rerank lỗi
**When** pipeline xử lý
**Then** gate bị skip nhưng Grounding Check vẫn chạy đầy đủ

**Given** top reranked score không hữu hạn (NaN/Inf)
**When** gate xử lý
**Then** gate bị skip, `degraded=true`, run ghi `gate_skipped_nonfinite`

**Given** top score không hữu hạn
**When** gate xử lý
**Then** score không bao giờ được so với threshold

**Given** `refusal_gate=off`
**When** pipeline chạy
**Then** `usage.timings_ms.gate` bằng 0

**Given** `refusal_gate=off`
**When** pipeline chạy
**Then** kết quả giống hệt V3 không gate

**Given** `refusal_gate=score_threshold`
**When** tính top score
**Then** top score là max toàn cục trên mọi Part

**Given** top score dưới threshold
**When** gate chạy
**Then** generate và ground nhận 0 call

**Given** top score dưới threshold
**When** compose
**Then** mỗi Part nhận đúng một `gap{kind:part_not_found}`

**Given** top score dưới threshold
**When** compute status
**Then** `status.compute` trả `refused`

**Given** top score bằng hoặc trên threshold
**When** gate chạy
**Then** pipeline chạy tiếp như V3 (generate được gọi)

**Given** preset B_thr
**When** config load
**Then** B_thr không bao giờ được chọn làm `prod` (contract test)

**Given** threshold test fixture
**When** Epic 3 chạy gate
**Then** gate chỉ được test với threshold cố định trong fixture; `tune_refusal_threshold.py` và giá trị commit thuộc Epic 4

**Given** `status.compute(parts, claims, gaps)` trong `api/rag/status.py`
**When** unit test chạy
**Then** hàm là thuần, không gọi model/IO nào (fake ports nhận 0 call)

**Given** fixture `api/tests/fixtures/status-truth-table.json`
**When** test chạy
**Then** bảng truth table fully/partial/refused pass đầy đủ

**Given** `parts=[]`
**When** `status.compute` chạy
**Then** kết quả là `refused`

**Given** chỉ có gap `domain_limited` hoặc `pages_unindexed`
**When** `status.compute` chạy
**Then** status không đổi (đây là note, không phải gap)

**Given** một claim `kind=exception`
**When** `status.compute` chạy
**Then** exception không bao giờ làm một Part được tính là đã trả lời

**Given** rerank và gate
**When** đo
**Then** `usage.timings_ms.rerank` và `.gate` được ghi, token rerank bằng 0

**Given** run record
**When** ghi
**Then** mỗi request mang cờ `degraded`; việc loại request degraded khỏi percentile latency thuộc Epic 4

**Given** cost của một run
**When** tính
**Then** giá đọc từ `eval/prices.yaml`, không hard-code

**Story notes:** `status.compute` được implement đầy đủ ở đây và Story 3.8 chỉ tiêu thụ nó. Enforce gating của B_thr/B_prompt thuộc Story 3.9; story này chỉ assert B_thr không bao giờ là `prod` và test gate với threshold fixture. B_thr placeholder `tuned=false` từ Story 3.2; tune trên Dev thuộc Epic 4. Rerank provider đã có port từ Story 3.1.

### Story 3.7: Grounding Check & V5a Observe

As a **Developer**,
I want một Grounding Check batch duy nhất trên mọi draft Claim, với verdict và supporting Chunk IDs, chạy ở chế độ `observe` cho V5a,
So that V5a đo được tác động của checker trên đúng draft mà V5b sẽ dùng, và không có Claim nào được hiển thị trước khi check xong.

**FRs:** FR-14 (support portion), FR-16, FR-35 (pipeline portion) · **NFRs:** — · **UX-DRs:** — · **Estimate:** ~2 days (±50%) · **Slip:** never cut · **Depends on:** Stories 3.6, 3.1, 3.2

**Acceptance Criteria:**

**Given** draft claims sau generate
**When** `ground` chạy
**Then** toàn bộ Claim được gửi trong đúng một batch call tới checker (khác họ generator)

**Given** batch call
**When** dựng payload
**Then** payload mang mọi Claim kèm chunk text tương ứng (không gọi từng Claim một)

**Given** checker trả kết quả
**When** validate
**Then** mỗi Claim có `verdict` trong `{grounded, unsupported, contradicted}`, `support_chunk_ids[]`, `clause?`

**Given** checker trả `support_chunk_ids` chứa chunk ngoài context
**When** pipeline xử lý
**Then** id ngoài context bị drop và log field `support_out_of_context` được ghi

**Given** support id bị drop
**When** pipeline xử lý
**Then** Claim chỉ còn support hợp lệ

**Given** checker lỗi hoặc timeout sau một retry
**When** pipeline xử lý
**Then** terminal `error{code:"grounding_unavailable", retryable:true}`

**Given** grounding_unavailable
**When** stream
**Then** zero Claim được emit

**Given** grounding_unavailable
**When** ghi log
**Then** không có verdict giả nào được ghi

**Given** checker trả batch thiếu một số Claim (partial batch)
**When** `call_structured` validate
**Then** kết quả là `ParseFailure` (không có verdict mặc định cho Claim thiếu)

**Given** partial batch
**When** pipeline map
**Then** terminal `grounding_unavailable`

**Given** checker trả output sai schema ở cả hai lần
**When** `call_structured` xử lý
**Then** `usage.parse_failures.ground` bằng 1

**Given** không có draft claim nào
**When** pipeline xử lý
**Then** checker nhận 0 call

**Given** không có draft claim nào
**When** ghi usage
**Then** token của ground bằng 0

**Given** preset V5a (`grounding=observe`)
**When** compose chạy ở nhánh observe
**Then** mọi draft Claim được emit với verdict thật

**Given** preset V5a
**When** emit
**Then** `meta.observe_only=true`

**Given** preset V5a
**When** so với V3 trên `eval/fixtures/dev20.json`
**Then** script `eval/tools/diff_v5a_v3.py` chứng minh text của mọi Claim giống hệt draft V3

**Given** diff V5a/V3
**When** chạy
**Then** artifact `eval/runs/v5a-v3-diff-<date>.json` chỉ ghi khác biệt verdict/support ids/`observe_only`

**Given** preset V5b (`grounding=enforce`)
**When** ground xong
**Then** stage trả danh sách grounded claims và danh sách claim bị drop kèm lý do (compose thuộc Story 3.8)

**Given** `grounding=off`
**When** pipeline chạy (V0–V3, B_thr, B_prompt)
**Then** ground là pass-through với `verdict=unchecked`

**Given** `grounding=off`
**When** emit claim
**Then** citation lấy từ generator hints và mang `source=generator`; tổ hợp này bị từ chối cho `prod` ở config (Story 3.2)

**Given** mọi lần check
**When** đo
**Then** `usage.timings_ms.ground` và token in/out của checker được ghi, và mọi Claim result mang `part_id` gốc

**Story notes:** Một batch call, một retry là bắt buộc (AD-4/AD-17). V5a không được cấu hình cho UI; `observe_only` chỉ xuất hiện trong eval stream. Fixture `eval/fixtures/dev20.json` được tạo ở đây và dùng lại bởi 3.3/3.7 diff. Trường hợp checker không trả support cho bất kỳ Claim nào được Story 3.8 map thành `claim_dropped`; story này chỉ ghi verdict. Checker family khác generator được enforce ở config load (Story 3.2).

**Ghi chú 2026-11-21 (sprint change, không viết lại story đã done):** Grounding Check rời đường trả lời (D1, D7): story này vẫn đúng cho V5a và mọi lần chạy eval, nhưng checker chỉ chạy offline; thêm chế độ `grounding=shadow` ở Story 4.4d. Câu "không có Claim nào được hiển thị trước khi check xong" áp dụng cho V5a/V5b (ablation), không còn áp dụng cho `prod`.

### Story 3.8: V5b Compose — Answer Status, Citations, Trust Summary & Refusal

As a **Developer**,
I want compose chỉ emit Claim đã grounded, dựng Citation từ support ids, tính Answer Status bằng `status.compute`, và sinh đủ gap/trust summary/suggestion theo đúng copy đã khóa,
So that câu trả lời sản phẩm chỉ còn nội dung có căn cứ, phần thiếu được nói thẳng, và không con số nào xuất hiện khi không có căn cứ.

**[PRE-CUT slip #3 — owner 2026-10-22: not built in Project 3]** — terminal `clarify` và Version Note không được xây: không emit `clarify`, citation không mang `version_note`; câu hỏi về luật cũ chỉ nhận luật còn hiệu lực, SM-6 giữ bằng date window.

**FRs:** FR-4 (citation portion), FR-14, FR-15 (data portion), FR-17, FR-18 (pre-cut), FR-31 (gap portion) · **NFRs:** — · **UX-DRs:** UX-DR5 (copy), UX-DR14 (backend registry), UX-DR15 (Version Note data — pre-cut) · **Estimate:** ~3.5 days (±50%) · **Slip:** never cut (labels/refusal); clarify + Version Note pre-cut #3 · **Depends on:** Stories 3.7, 3.4, 2.5

**Acceptance Criteria:**

**Given** kết quả ground ở `enforce`
**When** compose chạy
**Then** chỉ Claim có `verdict=grounded` được emit

**Given** một Claim `unsupported` hoặc `contradicted`
**When** compose chạy
**Then** Claim bị drop và sinh đúng một `gap{kind:claim_dropped, part_id}` cho chính Claim đó

**Given** một Claim không có support id
**When** compose chạy
**Then** Claim bị drop và sinh đúng một `gap{kind:claim_dropped, part_id}`

**Given** generator cite một Article khác support của checker
**When** dựng citation
**Then** citation được dựng hoàn toàn từ `support_chunk_ids` + clause

**Given** generator hints
**When** emit
**Then** hint của generator không bao giờ xuất hiện trong displayed citations

**Given** `format_citation(chunk, doc, clause)`
**When** dựng output
**Then** hàm trả hai output: visible short form và full accessible form

**Given** fixture Điều 81 k2 Luật Hôn nhân và gia đình 2014
**When** test chạy
**Then** visible short form bằng đúng "Điều 81 k2 · Luật HNGĐ 2014"

**Given** cùng fixture
**When** test chạy
**Then** full accessible form bằng đúng "Điều 81 k2, Luật Hôn nhân và gia đình 2014. Mở nguồn."

**Given** một citation được emit
**When** kiểm contract
**Then** Document của citation đang trong window tại `question_date`

**Given** một citation được emit
**When** kiểm contract
**Then** citation không mang `version_note`

**Given** `parts=[]`
**When** compose chạy
**Then** `status.compute` trả `refused` (EmptyParts invariant) và zero Claim được emit

**Given** một Part có zero Claim grounded
**When** compose chạy
**Then** Part đó nhận đúng một `gap{kind:part_not_found}`

**Given** retrieval trả rỗng cho một Part
**When** compose chạy
**Then** Part đó nhận đúng một `gap{kind:part_not_found}` và generator không được gọi cho Part đó

**Given** request có domain filter và một Part không trả lời được
**When** compose chạy
**Then** emit `gap{kind:domain_limited}` với text đúng string registry UX-DR14 "Câu trả lời chỉ dựa trên các văn bản trong lĩnh vực đã chọn."

**Given** gap `domain_limited`
**When** compute status
**Then** status không đổi (FR-31, không bị cắt)

**Given** một Document được dùng trong answer có `pages_unindexed > 0`
**When** compose
**Then** emit đúng một gap mỗi `doc_id` với text đúng "N trang của tài liệu này chưa được lập chỉ mục", theo thứ tự Part

**Given** trust summary
**When** dựng
**Then** label là một trong đúng ba string registry "Đủ căn cứ"/"Một phần"/"Không đủ căn cứ"

**Given** status `fully`
**When** dựng
**Then** supporting sentence bằng đúng "Mỗi ý dưới đây kèm điều luật được trích để bạn tự đối chiếu."

**Given** status `partial`
**When** dựng
**Then** supporting sentence đúng template registry "Có căn cứ về {found}. Chưa tìm thấy quy định về {missing}."

**Given** status `refused`
**When** dựng
**Then** supporting text dùng đúng câu refusal "Không tìm thấy quy định trong các văn bản đã tra cứu"

**Given** trust summary
**When** render payload
**Then** không có phần trăm hay confidence nào trong payload

**Given** suggestions
**When** status là `partial` hoặc `refused`
**Then** suggestions là `string[]` static từ registry batch 3 (ví dụ "Nên hỏi:"), không phải nút và không phải câu hỏi gợi ý tiếp theo

**Given** suggestions
**When** emit
**Then** suggestions không bao giờ làm hạ label

**Given** Claim `kind=exception` đã grounded
**When** compose
**Then** exception được emit cho exception callout

**Given** Claim `kind=exception`
**When** compute
**Then** exception không được tính là câu trả lời cho Part và không làm đổi status

**Given** Claim `kind=exception` bị drop
**When** compose
**Then** chỉ log cho SM-7, không sinh gap

**Given** preset B_prompt
**When** generator trả per-part `insufficient=true` (fake generator)
**Then** compose map đúng một `gap{kind:part_not_found}` với gap text chuẩn

**Given** preset B_prompt
**When** compose
**Then** mọi claim khác vẫn `verdict=unchecked` và không có ground stage

**Given** mọi answer
**When** kiểm contract
**Then** mỗi displayed Claim có ít nhất một Citation

**Given** preset `prod`
**When** emit
**Then** không Claim nào mang `verdict != grounded`

**Story notes:** `claim.kind` (`answer`/`exception`) và `trust_summary.label` đã chốt trong spine (owner 2026-10-22), cùng `suggestions[]` là `string[]`; không cần owner sync. `status.compute` implement ở Story 3.6; story này chỉ tiêu thụ. Mapping B_prompt insufficient→gap giữ dạng stub với fake generator; tune thật và so sánh thuộc Epic 4. Version Note và `clarify` pre-cut (slip #3). Registry batch 3 (owner-approved 2026-10-22) là nguồn của mọi string trong story này.

**Ghi chú 2026-11-21 (sprint change, không viết lại story đã done):** `prod` chuyển khỏi V5b sang V6 (V3 + `abstain_prompt` + giải Citation tất định, `grounding=off`). Compose của V5b (chỉ emit Claim `grounded`, Citation dựng từ support ids) giữ làm ablation eval-only. Với `prod`: Claim mang `verdict=unchecked`, Citation là gợi ý của generator được giữ khi giải được tất định, Answer Status theo D4. AC "preset `prod` ... không Claim nào mang `verdict != grounded`" của story này được thay bởi AC của Story 4.4d.

### Story 3.9: Ask Endpoint — Full SSE Contract, Eval Switches, Question Date & pipeline_log

As a **Developer**,
I want hoàn chỉnh `POST /v1/ask` với đủ `AskEvent`, ma trận quyền eval, `question_date` resolve, history client-sent, `stop_after`, `debug` và một row `pipeline_log` cho mỗi lần ask,
So that UI và eval gọi đúng một endpoint, mọi câu trả lời truy được về cấu hình/commit/corpus/ngày, và Epic 4 đọc được log mà không cần một eval path riêng.

**[PRE-CUT slip #3 — owner 2026-10-22: not built in Project 3]** — terminal `clarify` không được emit: event vẫn nằm trong contract cho Epic 5 nhưng không producer nào ở Epic 3.

**FRs:** FR-10 (endpoint portion), FR-11 (logging), FR-18 (pre-cut), FR-19, FR-37 · **NFRs:** NFR-2 (keys/logging) · **UX-DRs:** UX-DR14 (error/notice copy), UX-DR23 (event side — pre-cut) · **Estimate:** ~4 days (±50%) · **Slip:** never cut · **Depends on:** Stories 3.8, 3.4, 1.7, 2.6b

**Acceptance Criteria:**

**Given** `AskRequest`
**When** validate
**Then** `question` được NFC-normalize và trim, độ dài ngoài 1–4000 ký tự trả 422 `invalid_question`

**Given** `AskRequest.history`
**When** validate
**Then** mỗi item có đúng schema `{role, content}` và hơn 3 item trả 422

**Given** `AskRequest`
**When** validate
**Then** field lạ trả 422 và `domain=null` nghĩa là "Tất cả"

**Given** request anonymous
**When** gọi `/v1/ask`
**Then** 401 `unauthorized` với message đúng "Chưa đăng nhập. Đăng nhập để tiếp tục."

**Given** request signed-in với role user/editor/admin
**When** gọi `/v1/ask`
**Then** được phép (ma trận caller)

**Given** `GET /v1/domains`
**When** gọi không auth
**Then** public và trả `{domains[{value,label}], corpus_as_of}`

**Given** request không privileged mang `rung != prod`
**When** xử lý
**Then** `rung` resolve về `prod`

**Given** request không privileged mang `question_date`
**When** xử lý
**Then** `question_date_source=today` và giá trị gửi lên không xuất hiện trong `meta`/`pipeline_log`

**Given** request không privileged mang `debug`, `eval_mode`, `stop_after`, `stage_cache` hoặc `corpus_version != live`
**When** xử lý
**Then** các field đó bị bỏ qua (request vẫn chạy, không 4xx)

**Given** request không có `X-Eval-Key` mang `rung=B_thr` hoặc `B_prompt`
**When** xử lý
**Then** bị từ chối 409 `rung_not_available`

**Given** `resolve_question_date()` của Story 3.4
**When** request eval-privileged có `question_date`
**Then** dùng đúng ngày đó ở dạng `YYYY-MM-DD`

**Given** request eval-privileged có `question_date` sai format
**When** validate
**Then** 422

**Given** clock injectable tại 23:59:59 và 00:00:00 ICT
**When** resolve ngày không có `question_date`
**Then** ngày trả về là ngày lịch ICT tương ứng

**Given** request `prod`
**When** chạy
**Then** preset là V5b với `grounding=enforce`

**Given** `corpus_version` khác `live`
**When** fingerprint không khớp
**Then** 409 `corpus_mismatch`

**Given** `corpus_version` trỏ collection thiếu layout
**When** chạy
**Then** terminal `error{code:"layout_unavailable"}`

**Given** `corpus_version` trên request không privileged
**When** xử lý
**Then** bị bỏ qua (chỉ `X-Eval-Key`/admin JWT honor)

**Given** `stop_after=retrieve`
**When** chạy
**Then** terminal `final{answer_status:null, stopped_after:"retrieve"}`

**Given** `stop_after=rerank` trên preset V0
**When** chạy
**Then** run là no-op và `stopped_after` phản ánh stage cuối thực sự chạy (`"retrieve"`)

**Given** `debug=true`
**When** stream
**Then** đúng một event `debug` trước terminal với `{chunk_id, file, law_id, article_ids, start_page, end_page, rank, score, stage}` mỗi chunk

**Given** `history` client-sent
**When** build retrieval query
**Then** query là câu hỏi hiện tại + previous **user** questions từ tối đa 3 turn

**Given** `history` có assistant content
**When** build retrieval query
**Then** assistant content không bao giờ được dùng

**Given** follow-up của một answer Refused
**When** build query
**Then** answer cũ không được mang vào context

**Given** câu hỏi không phải tiếng Việt
**When** `lang_check` dừng
**Then** stream chỉ có `meta` và `final{answer_status:null, message_vi}`

**Given** non-Vietnamese turn
**When** emit
**Then** `message_vi` bằng đúng registry string "Hệ thống hiện chỉ trả lời câu hỏi bằng tiếng Việt."

**Given** stream grammar
**When** `test_stream_contract.py` của Story 3.3 chạy trên endpoint này
**Then** suite pass và không tồn tại file grammar test thứ hai

**Given** `schema_version`
**When** contract khởi tạo
**Then** giá trị bắt đầu từ 1

**Given** một thay đổi additive
**When** contract đổi
**Then** `schema_version` giữ nguyên

**Given** client gặp `schema_version` lạ
**When** parse SSE
**Then** parser từ chối với typed error (skew AC)

**Given** lỗi pipeline
**When** map
**Then** codes `grounding_unavailable`, `generation_failed`, `corpus_mismatch`, `layout_unavailable`, `internal` dùng đúng `{code, message_vi, retryable}`

**Given** `grounding_unavailable` hoặc `generation_failed`
**When** stream
**Then** không claim nào được emit

**Given** mọi lần ask kết thúc (kể cả error/stopped)
**When** terminal được gửi
**Then** đúng một row `pipeline_log` đã tồn tại trước terminal

**Given** row `pipeline_log`
**When** kiểm schema
**Then** row có `request_id`, `user_id?`, `conversation_id`, `message_id?`, `question`, `rung`, `config_hash`, `git_commit`, `corpus_version`, `corpus_as_of`, `question_date`, `question_date_source`, `domain`, `parts`, `claims`, `gaps`, `answer_status`, `degraded`, `observe_only`, `split_fallback`, `retrieval?`, `usage`, `error_code?`, `stopped_after?`, `schema_version`

**Given** row `pipeline_log`
**When** kiểm schema
**Then** không tồn tại cột `question_date_ignored`

**Given** một ask đã trả lời
**When** Story 3.13 backfill
**Then** `message_id` còn null ở thời điểm Epic 3 và `conversation_id` đã có

**Given** client ngắt kết nối giữa stream
**When** xử lý
**Then** row `pipeline_log` được ghi với `error_code=client_disconnected` và không có `final`

**Given** ghi `pipeline_log` thất bại
**When** xử lý
**Then** stream kết thúc bằng `error{code:"internal", retryable:true}` và không có `final`

**Given** hai ask đồng thời trên cùng một conversation
**When** request thứ hai đến
**Then** 409 `conversation_busy`

**Given** migration của story này
**When** chạy
**Then** bảng `pipeline_log` tồn tại với index theo `request_id` và `created_at`, không FK tới conversations/messages

**Given** `meta`
**When** emit
**Then** mang `rung`, `config_hash`, `git_commit`, `corpus_version`, `question_date`, `question_date_source`, `observe_only`, `corpus_as_of`

**Given** `corpus_as_of`
**When** resolve
**Then** lấy từ `corpus_versions.built_at` của version đang dùng

**Given** `final`
**When** status là fully/partial/refused
**Then** producer gửi `status_counts{articles_checked, claims_checked, segments_retrieved, docs_retrieved}`

**Given** `final`
**When** backend có interpretation
**Then** producer gửi `interpretation{intro, items[]}`

**Given** `final`
**When** answer được tạo
**Then** producer gửi `documents_searched[]`

**Given** `stage_cache=true`
**When** chạy ở Epic 3
**Then** request được chấp nhận với helper pass-through (`cache_hits=0`, kết quả không đổi), interface là seam cho Epic 4

**Given** `eval_mode` trên request không privileged
**When** xử lý
**Then** field bị bỏ qua

**Given** `eval_mode` trên request privileged ở Epic 3
**When** xử lý
**Then** 400 `eval_mode_unavailable` (FR-25 và `final.eval.choice` thuộc Epic 4)

**Given** image chạy
**When** `git_commit` cần
**Then** lấy từ env `GIT_COMMIT`, fallback `nogit:` + SHA-256 của `api/` tree, và giá trị được ghi vào `meta` và `pipeline_log`

**Story notes:** Story này là nơi duy nhất tạo `pipeline_log` và ghi một row mỗi ask (AD-15); Epic 4 chỉ đọc. `conversations`/`messages` tạo ở Story 3.13; vì vậy `message_id` nullable và được backfill ở đó, còn `history` client-sent là authoritative (FR-19, owner 2026-10-22) và không bao giờ là nguồn cho Grounding Check. Grammar test thuộc Story 3.3, mở rộng tại đây, không nhân bản. `question_date` theo đúng AD-18 (chỉ `question_date` + `question_date_source`). B_thr/B_prompt gating và toàn bộ contract package đã chốt trong spine (owner 2026-10-22). Stage cache thật, eval_mode thật, per-arm percentile và cold start thuộc Epic 4. `clarify` pre-cut (slip #3). Mọi thay đổi `contracts.py` phải regenerate `openapi.json` + `api-types.ts` trong cùng PR (job của Story 3.2).

**Ghi chú 2026-11-21 (sprint change, không viết lại story đã done):** `prod` nay là V6, không còn V5b với `grounding=enforce` (AC "request `prod` → preset là V5b" được thay bởi Story 4.4d). Claim event: `prod` phát `verdict=unchecked` với mọi Citation đã giải; `grounding_unavailable` vẫn nằm trong danh sách mã lỗi nhưng không thể xảy ra ở `prod`, chỉ ở lần chạy eval có yêu cầu check.

### Story 3.10: Citizen Shell — Guest Home, Header, Composer, Step Progress & Domain Filter

As a **Citizen (Lan)**,
I want mở trang là thấy ngay khung chat, bốn câu mẫu, ngày dữ liệu, bộ lọc lĩnh vực và một composer thật, rồi theo dõi hai phase trong lúc chờ,
So that tôi có thể hỏi bằng lời của mình trên điện thoại mà luôn biết hệ thống đang làm gì và không bao giờ thấy câu trả lời chưa được kiểm tra.

**[PRE-CUT slip #6 — owner 2026-10-22: not built in Project 3]** — polished UI: shell chức năng trên default shadcn, 320/360 px, axe cơ bản và registry-only strings vẫn giữ; polish thị giác, sticky-header micro-behaviour và shimmer chi tiết không được xây.

**FRs:** FR-10, FR-21 (layout portion), FR-23a, FR-31 (UI portion) · **NFRs:** — · **UX-DRs:** UX-DR3 (citizen set), UX-DR6, UX-DR8, UX-DR12 (A states), UX-DR13 (portion), UX-DR14 (UI strings), UX-DR16, UX-DR19, UX-DR20 · **Estimate:** ~3 days (±50%) · **Slip:** never cut (functional shell); polish pre-cut #6 · **Depends on:** Stories 3.9, 1.4, 1.6

**Acceptance Criteria:**

**Given** guest mở `/`
**When** trang render
**Then** có brand "Căn Cứ", tagline "Hỏi luật, biết rõ phần nào có căn cứ", heading "Bạn đang gặp chuyện gì?", subline "Hỏi bằng lời của bạn. Mỗi ý trả lời đều kèm điều luật để bạn tự kiểm tra.", đúng bốn câu mẫu và legend ba nhãn

**Given** guest home
**When** render
**Then** không có history rail và không có account menu

**Given** `GET /v1/domains` trả `corpus_as_of=2026-09-15` (mock)
**When** header render
**Then** data-freshness line hiển thị đúng ngày đã format từ giá trị backend

**Given** header
**When** render
**Then** không code path nào đọc `new Date()` cho ngày dữ liệu

**Given** string registry
**When** kiểm tra
**Then** literal "01/10/2026" chỉ tồn tại như placeholder registry chờ OD-2, không được render khi API trả giá trị khác

**Given** guest composer
**When** render
**Then** đó là `<button type="button">` thật tên "Đăng nhập để đặt câu hỏi" và nút gửi là entry thứ hai

**Given** guest composer
**When** tab
**Then** cả hai entry nằm trong tab order

**Given** guest gửi câu hỏi hoặc bấm câu mẫu
**When** auth flow mở
**Then** câu hỏi nguyên văn được giữ và không auto-send sau đăng nhập

**Given** signed-in mở A
**When** composer render
**Then** có `<textarea>` thật với label ẩn trực quan nhưng là tên truy cập (placeholder và nút gửi nêu mục đích) và outline `border-strong`

**Given** composer
**When** nhập
**Then** tối đa 2.000 ký tự, counter chỉ hiện từ 1.800, Enter gửi (Ctrl/Cmd+Enter cũng gửi), Shift+Enter xuống dòng, trim whitespace, rỗng không gửi được

**Given** người dùng đang IME composition
**When** nhấn Enter
**Then** không gửi (isComposing hoặc keyCode 229)

**Given** paste vượt 2.000 ký tự
**When** paste
**Then** nội dung được clamp về 2.000 ký tự NFC và counter cập nhật

**Given** composer và `AskRequest`
**When** kiểm tra giới hạn
**Then** cả hai dùng chung hằng `MAX_QUESTION_CHARS`

**Given** một câu hỏi đang xử lý
**When** người dùng gõ tiếp hoặc bấm gửi
**Then** send button vẫn enabled với `aria-disabled="true"` và announce "Đang xử lý câu trả lời trước"

**Given** một câu hỏi đang xử lý
**When** người dùng gõ
**Then** textarea vẫn editable và focus không bị lấy đi

**Given** gửi thành công
**When** stream bắt đầu
**Then** composer clear và user bubble hiện ngay, answer card chưa xuất hiện

**Given** luồng answer
**When** chờ
**Then** không có optimistic answer và không typing indicator chứa prose

**Given** mạng lỗi
**When** submit
**Then** draft giữ nguyên và "Không có kết nối mạng. Câu hỏi của bạn vẫn được giữ." hiện trong `role="status"`

**Given** session hết hạn
**When** refresh hoặc submit
**Then** redirect G3 với "Phiên đăng nhập đã hết hạn. Đăng nhập lại để tiếp tục." và draft + domain được giữ

**Given** signed-in
**When** A render
**Then** data notice "Câu hỏi được xử lý qua một số dịch vụ bên thứ ba ngoài Việt Nam và được lưu lại để đánh giá chất lượng. Đừng nhập thông tin cá nhân của người khác." nằm inline, inline dưới ô nhập khi cuộc trò chuyện còn trống (và luôn có trong dialog giải thích nhãn), không modal

**Given** signed-in
**When** A render
**Then** disclaimer "Thông tin pháp luật, không phải tư vấn pháp lý." nằm dưới composer

**Given** một ask đang chờ
**When** SSE event đến
**Then** `status{split|retrieve|rerank|generate}` map sang "Đang tra cứu" và `status{check}` sang "Đang soạn câu trả lời"

**Given** wait block
**When** render
**Then** chỉ hai phase string nằm trong `role="status" aria-live="polite"`

**Given** `retrieved` event
**When** render
**Then** chip hiện dưới "Điều luật đang được xem xét" với `aria-live="off"`

**Given** wait block
**When** render
**Then** skeleton trung tính, không fake prose

**Given** `prefers-reduced-motion`
**When** chờ
**Then** spinner được thay bằng glyph tĩnh

**Given** answer-ready hoặc failure
**When** terminal đến
**Then** vùng polite ẩn cố định ngoài wait block announce "Đã có câu trả lời. Nhãn: …" hoặc failure

**Given** answer-ready
**When** terminal đến
**Then** focus không bị steal khỏi composer

**Given** page header mobile
**When** render
**Then** có brand, "?" help, data date và filters; ☰ history và avatar bị ẩn/disable sau cờ cho đến Story 3.13 (không dead control)

**Given** page header desktop
**When** render
**Then** brand + tagline + data date một hàng và filters hàng sau

**Given** avatar menu
**When** render
**Then** trigger 44×44 với "Tài khoản" và "Đăng xuất"

**Given** "?" help ở 3.10
**When** bấm
**Then** mở legend tĩnh (dialog đầy đủ thuộc Story 3.11)

**Given** `GET /v1/domains` lỗi
**When** header render
**Then** domain filter bị disable/ẩn và có retry

**Given** `GET /v1/domains` lỗi
**When** header render
**Then** header bỏ dòng ngày dữ liệu (không fallback về `new Date()`)

**Given** `GET /v1/domains` retry thành công
**When** render lại
**Then** filter và ngày dữ liệu trở lại

**Given** domain filter
**When** render
**Then** có overline "Lĩnh vực", `role="group" aria-label="Lĩnh vực pháp luật"`, options từ API + "Tất cả" mặc định

**Given** domain filter
**When** chọn
**Then** `aria-pressed` phản ánh đúng state và arrow keys di chuyển trong group

**Given** viewport dưới token `compact-header-max` (480px)
**When** render
**Then** chips nằm một hàng cuộn ngang trong group (trang không cuộn ngang), giữ header sticky thấp

**Given** domain được chọn
**When** gửi câu hỏi kế tiếp
**Then** domain áp cho câu kế tiếp và giữ nguyên cho đến khi đổi

**Given** domain được đổi giữa conversation
**When** answer đang hiện
**Then** answer đó không bị re-run hay re-filter

**Given** empty conversation
**When** không có turn nào
**Then** heading, subline, bốn mẫu và legend hiện như guest home

**Given** mọi text UI
**When** kiểm tra
**Then** text thuộc `web/lib/strings.ts`

**Given** viewport 320px
**When** render
**Then** single column, không horizontal page scroll, header/filter wrap, composer pinned với safe-area, target ≥44×44

**Given** `web/lib/sse.ts`
**When** nhận stream
**Then** module parse `AskEvent`, validate envelope và dispatch event cho shell (deliverable có tên)

**Given** component conformance
**When** test chạy
**Then** `page-header`, `domain-filter`, `sample-question-button`, `question-composer`, `user-bubble`, `step-progress`, `trust-legend`, `empty-state` khớp row DESIGN.md và row EXPERIENCE.md

**Story notes:** Guest home và auth return dùng Story 1.6; UI không tự tính ngày dữ liệu. Bốn sample question là registry string, không truncate. Domain options lấy từ corpus (13 giá trị manifest gồm `khac`), không hardcode bốn option mockup. "?" help đầy đủ thuộc Story 3.11; history rail/avatar mở ở Story 3.13. `web/lib/sse.ts` là deliverable của story này. Literal ngày demo chỉ là placeholder registry đến khi owner chốt OD-2.

### Story 3.11: Answer Card, Trust States, Gap/Exception & Neutral Turns

As a **Citizen (Lan)**,
I want mỗi câu trả lời có đúng một nhãn trong ba nhãn, phần thiếu nằm trong khối trung tính có tên, exception được nói rõ, và một turn lạ không giả vờ là câu trả lời,
So that tôi biết chính xác phần nào có căn cứ, phần nào không, và không bao giờ bị một con số hay một nhãn sai làm hiểu lầm.

**[PRE-CUT slip #3 — owner 2026-10-22: not built in Project 3]** — Version Note và turn `clarify` không được render: không payload nào được sinh cho hai loại này; câu trả lời cũ chỉ dựa vào `corpus_as_of` của chính nó.

**[PRE-CUT slip #6 — owner 2026-10-22: not built in Project 3]** — polished UI: card chức năng trên default shadcn vẫn giữ; polish thị giác không được xây.

**FRs:** FR-10 (no uncited text/neutral turns), FR-14 (chip placement), FR-15, FR-16 (failure turn), FR-17 (rendering), FR-22 · **NFRs:** — · **UX-DRs:** UX-DR4, UX-DR5, UX-DR12 (answer states), UX-DR13 (portion), UX-DR14 (answer copy), UX-DR15 (rendering), UX-DR21, UX-DR22 · **Estimate:** ~2.5 days (±50%) · **Slip:** never cut (labels/gap/refusal); polish pre-cut #6 · **Depends on:** Stories 3.10, 3.9

**Acceptance Criteria:**

**Given** một assistant answer
**When** render
**Then** đó là `answer-card` `<article aria-labelledby>` với thứ tự trust-label header → body claims với chips → exception-callout (nếu có) → gap-block (nếu có) → disclaimer footer

**Given** conversation có answer
**When** render
**Then** conversation có đúng một `<h1>` ổn định và section title là `<h3>`

**Given** trust label
**When** render
**Then** đúng ba variant "Đủ căn cứ" (`ok-tint`/`ok`), "Một phần" (`warn-tint`/`warn`), "Không đủ căn cứ" (`refuse-tint`/`refuse`)

**Given** trust label
**When** render
**Then** label là `<h2>` và glyph `aria-hidden="true" focusable="false"`

**Given** backend label
**When** render
**Then** label và supporting sentence được render verbatim

**Given** backend label có NBSP hoặc whitespace thừa
**When** normalize bằng NFC + trim
**Then** khớp đúng một trong ba hằng registry (fixture NBSP)

**Given** label payload thiếu hoặc không thuộc ba nhãn
**When** render
**Then** không đoán nhãn: render failure turn "Chưa trả lời được, thử lại"

**Given** label payload không hợp lệ
**When** render
**Then** contract error được log

**Given** "?" help control
**When** bấm
**Then** mở dialog focus-trapped với hit area 44×44 và ba giải thích registry

**Given** dialog help
**When** render
**Then** hiện đúng câu "Đủ căn cứ nghĩa là mọi ý trong câu trả lời đều có điều luật được trích làm căn cứ. Nhãn này không có nghĩa là câu trả lời đúng cho mọi trường hợp của bạn."

**Given** answer card có nhãn ✅ "Đủ căn cứ" (từ 2026-11-21, D4)
**When** render
**Then** ngay dưới supporting sentence có ghi chú phạm vi của ✅: "✅ nghĩa là tìm thấy văn bản được trích dẫn; không bảo đảm kết luận pháp lý đúng cho trường hợp của bạn" (câu chữ chính xác do UX chốt, đi qua registry UX-DR14), và không có huy hiệu tin cậy nào trên từng Claim (chỉ có Citation chip, D3)

**Given** gap block
**When** render partial
**Then** heading "Chưa tìm thấy căn cứ", neutral dashed `gap-border`, text backend verbatim

**Given** gap block
**When** render
**Then** không số, không apology, không collapsible, không glyph ❌ trong card partial

**Given** refused answer
**When** render
**Then** trust label "Không đủ căn cứ" và refusal body trong gap-block neutral

**Given** refused answer
**When** render
**Then** suggestions "Bạn nên hỏi" là static text từ backend

**Given** refused answer
**When** render
**Then** `corpus-disclosure` native `<details>` collapsed với summary "Hệ thống đã tra những văn bản nào?" và list từ `final.documents_searched`

**Given** refused answer
**When** render
**Then** không đỏ và không error-alert

**Given** partial answer
**When** `final.interpretation` có mặt
**Then** interpretation-box hiện "Hiểu câu hỏi là:" + numbered items, static, không editable, không "sửa"

**Given** `final.interpretation` vắng
**When** render
**Then** interpretation-box bị bỏ

**Given** answer status line full/partial
**When** render
**Then** dùng "Đã tra N điều luật · Dựa trên N điều luật được trích" với N từ `final.status_counts`

**Given** answer status line refused
**When** render
**Then** dùng "Đã tra N đoạn trong M văn bản · Không tìm thấy quy định trong các văn bản đã tra cứu" với N, M từ `final.status_counts`

**Given** zero-retrieval answer
**When** render
**Then** status line dùng "Không tìm thấy văn bản nào liên quan trong kho đã tra cứu."

**Given** status line
**When** render
**Then** không giá trị nào được tính client-side và không confidence nào hiện

**Given** exception callout
**When** backend cấp exception claim
**Then** hiện "Ngoại lệ cần lưu ý" với warning glyph, body + citation chips, không dashed, không lặp ✅

**Given** backend không cấp exception
**When** render
**Then** exception callout không tồn tại trong DOM

**Given** citation chip ở 3.11
**When** render
**Then** chip là styled text không interactive (Story 3.12 nâng cấp thành control)

**Given** answer footer
**When** render
**Then** disclaimer "Thông tin pháp luật, không phải tư vấn pháp lý." hiện

**Given** answer footer
**When** render
**Then** reminder ba điểm FR-15 hiện verbatim theo ba hằng registry, persistent, không dismissible

**Given** disclaimer mở rộng
**When** có exception
**Then** câu disclaimer mở rộng registry hiện; khi không có exception hoặc Version Note, câu chuẩn hiện

**Given** non-Vietnamese turn
**When** render
**Then** plain assistant text turn với `message_vi` backend, không label/citation/status line

**Given** analysis error
**When** terminal `error` đến
**Then** inline failure turn `role="alert"` heading "Chưa trả lời được, thử lại" với nút "Thử lại"

**Given** analysis error
**When** render cause line
**Then** tối đa một cause line đúng mapping `grounding_unavailable` → "Chưa kiểm tra được căn cứ của câu trả lời.", `generation_failed` → "Không tạo được câu trả lời.", `corpus_mismatch` → "Kho văn bản vừa thay đổi trong lúc trả lời.", `internal`/`layout_unavailable` → không dòng nào

**Given** analysis error
**When** render
**Then** không bao giờ ❌ và retry thay slot, không nhân đôi bubble

**Given** answer arrival
**When** terminal đến
**Then** polite region announce "Đã có câu trả lời. Nhãn: …" và focus không bị steal

**Given** backend text chứa markup
**When** render
**Then** text được render as text node verbatim (fixture `<img src=x onerror=...>` tạo 0 element)

**Given** answer payload
**When** render
**Then** không phần trăm/confidence numeral nào được render; số pháp lý trong text backend vẫn hiện nguyên văn

**Given** mọi text answer/gap/citation
**When** render
**Then** UI không reword/reorder (backend copy)

**Story notes:** Chip không interactive ở story này; Story 3.12 nâng cấp thành button/link và thêm source viewer. Version Note và clarify pre-cut (slip #3); disclaimer mở rộng chỉ kích hoạt bởi exception. Batch-3 strings là registry constants (owner-approved 2026-10-22). `final.status_counts`, `final.interpretation`, `final.documents_searched` do Story 3.9 sản xuất. h1 stability được assert. XSS fixture bắt buộc.

### Story 3.12: Citation Chips, Source Viewer & Article Route

As a **Citizen (Lan)**,
I want bấm một trích dẫn là mở đúng Article với đúng Khoản được tô, thấy số hiệu, ngày hiệu lực và trạng thái hiện tại, và mở được PDF gốc,
So that tôi tự kiểm tra được từng câu trả lời thay vì tin vào lời hệ thống.

**FRs:** FR-4 (status badge portion), FR-9 (deleted citation), FR-14 (opening) · **NFRs:** — · **UX-DRs:** UX-DR3 (source set), UX-DR7, UX-DR8 (source layout), UX-DR13 (portion), UX-DR14 (source copy) · **Estimate:** ~2.5 days (±50%) · **Slip:** never cut · **Depends on:** Stories 3.11, 2.2a, 2.5, 2.6a

**Acceptance Criteria:**

**Given** một claim có citation
**When** render chip
**Then** chip là inline-flex 28px min-height, `primary-tint`, persistent 1px `border-strong`, `caption-strong`, wrap như một unit

**Given** chip trong prose
**When** render
**Then** hit area ≥24×24 với spacing ≥8px quanh chip

**Given** chip
**When** render accessible name
**Then** accessible name là full citation + "Mở nguồn." (ví dụ "Điều 81 k2, Luật Hôn nhân và gia đình 2014. Mở nguồn.")

**Given** chip
**When** render visible text
**Then** visible text là backend short form (ví dụ "Điều 81 k2 · Luật HNGĐ 2014")

**Given** desktop ≥1280px
**When** bấm chip
**Then** chip chọn source column và scroll column lên đầu

**Given** desktop ≥1280px
**When** một chip được chọn
**Then** chỉ chip đó có `aria-pressed="true"`

**Given** 1024–1279px
**When** bấm chip
**Then** source mở như overlay panel focus-trapped với cùng contract sheet

**Given** <1024px
**When** bấm chip
**Then** chip có `aria-haspopup="dialog"` và mở bottom sheet `role="dialog" aria-modal="true"` focus-trapped

**Given** bottom sheet mở
**When** đóng bằng Esc, scrim hoặc close
**Then** focus trả về chip

**Given** một Document hết hiệu lực tại hôm nay ICT
**When** render chip
**Then** chip mang badge compact "Hết hiệu lực"

**Given** source viewer
**When** render
**Then** content order: overline "NGUỒN ĐANG XEM" (desktop), article title là heading, metadata "Số hiệu … · Hiệu lực từ …", status badge, legal body Noto Serif, một clause highlight, PDF action "Mở PDF gốc tại trang của điều này"

**Given** source viewer
**When** render text
**Then** text không bị truncate

**Given** `GET /v1/articles/{chunk_id}`
**When** gọi public
**Then** trả `{chunk_id, doc_id, law_id, article_ids[], article_title, doc_number, title_vi, effective_date, expiry_date, effective_status, text, clause_span?, pdf_url}`

**Given** response article
**When** kiểm text
**Then** `text` là NFC nguyên văn

**Given** `effective_status`
**When** tính
**Then** tính tại hôm nay ICT (current-status view, không phải `question_date`)

**Given** clause_span
**When** validate
**Then** chỉ chấp nhận đúng một span với `0 <= start_char < end_char <= len(text NFC)`

**Given** clause_span out-of-range hoặc reversed (fixture `api/tests/fixtures/clause-span.json`)
**When** render
**Then** không highlight và contract error được log

**Given** chunk gộp nhiều Article
**When** response
**Then** `article_ids[]` có nhiều phần tử và `clause_span` bị suppress (không highlight)

**Given** không có clause_span
**When** render
**Then** không highlight và không suy Khoản từ số citation

**Given** clause highlight
**When** render
**Then** đúng một Khoản được highlight với `highlight` + 3px `highlight-rule` và lead-in ẩn "Khoản được trích: "

**Given** law-text viewport
**When** keyboard
**Then** vùng scroll có `tabindex="0" role="region" aria-label="Nội dung điều luật"` và scroll được bằng PageUp/PageDown/arrow

**Given** `pdf_url`
**When** phát
**Then** là signed URL với TTL 300 s

**Given** PDF action trả 403
**When** bấm
**Then** client refetch URL đúng một lần

**Given** refetch thất bại lần hai
**When** bấm
**Then** hiện "Không tải được nguồn. Thử lại." với retry

**Given** chọn nhanh nhiều chip liên tiếp
**When** fetch về
**Then** chỉ kết quả của chip được chọn cuối cùng được render (stale request bị abort)

**Given** chunk thuộc Document đã bị xóa
**When** gọi route
**Then** 404 và source viewer hiện "Tài liệu đã bị xóa", không PDF button, close vẫn hoạt động

**Given** source loading
**When** fetch
**Then** skeleton trung tính `aria-busy="true"` + "Đang tải…"

**Given** source load error
**When** fetch lỗi
**Then** "Không tải được nguồn. Thử lại." với retry, answer và chip vẫn dùng được

**Given** desktop chưa chọn citation
**When** source column render
**Then** empty state "Chọn một trích dẫn để xem nguồn." và không placeholder article

**Given** route `GET /v1/articles`
**When** kiểm auth
**Then** route public, không lộ service-role key

**Given** claim của `prod` (V6) có Citation (từ 2026-11-21, D5)
**When** render chip
**Then** mỗi chip là Citation của generator đã được backend giải tất định (chunk đã truy xuất và còn hiệu lực tại `question_date`, `source=generator`), UI không tự lọc hay tự thay Citation, và không Claim nào không có Citation giải được xuất hiện trong stream

**Story notes:** Contract shape `article_ids`/`clause_span`/`pdf_url` đã chốt trong spine (owner 2026-10-22), không cần owner sync. Status badge là **current status** tại hôm nay ICT (owner 2026-10-22, D8); nó không phải ngữ cảnh ngày của câu trả lời — ngữ cảnh đó đến từ `corpus_as_of` trên answer status/freshness line, và từ old-answer line khi replay UI ship (pre-cut #5). Version Note pre-cut (slip #3). FR-9 deleted citation thuộc story này. Chip được nâng cấp từ styled text của Story 3.11.

### Story 3.13: Conversations, History Persistence, Deletion & Account (G6)

As a **Citizen (Lan)**,
I want lịch sử hội thoại của tôi được lưu server-side, xóa từng cuộc trò chuyện hoặc toàn bộ, và đổi mật khẩu của mình,
So that tôi tiếp tục được ở thiết bị khác mà không mất lịch sử, và tôi kiểm soát được dữ liệu của mình.

**[PRE-CUT slip #5 — owner 2026-10-22; RESTORED owner 2026-12-02, Story 3.15]** — history rail/drawer và old-answer replay UI ban đầu bị cắt; đã khôi phục ở Story 3.15 (rail ≥1024px, drawer <1024px, mở lại hội thoại qua `/?c=<id>`). Story này (3.13) vẫn chỉ giao persistence, RLS, deletion và G6.

**FRs:** FR-19 (persistence/display portion), FR-20 · **NFRs:** NFR-1 (RLS portion) · **UX-DRs:** UX-DR9 (G6), UX-DR10, UX-DR12 (history/account states), UX-DR13 (portion), UX-DR14 (privacy/account strings) · **Estimate:** ~3 days (±50%) · **Slip:** history list + replay UI pre-cut #5; persistence/RLS/deletion never cut · **Depends on:** Stories 3.9, 1.7, 1.6

**Acceptance Criteria:**

**Given** migration của story này
**When** chạy
**Then** tạo `conversations(conversation_id, user_id, title, created_at, updated_at)` và `messages(message_id, conversation_id FK, user_id, role, content, answer_status nullable, error_code?, citations jsonb, answer_payload jsonb, corpus_as_of, created_at)`

**Given** migration
**When** chạy
**Then** RLS bật trên cả hai bảng và policy `authenticated` chỉ cho `auth.uid() = user_id`

**Given** các bảng khác
**When** kiểm policy
**Then** deny-by-default cho `anon`/`authenticated`

**Given** user A và user B
**When** isolation test runtime chạy ở tầng API
**Then** A không đọc/list/xóa được conversation hay message của B

**Given** user A gọi `GET /conversations/{id}` của B
**When** gọi
**Then** 404

**Given** service-role key
**When** kiểm tra bundle web
**Then** key không bao giờ xuất hiện phía web

**Given** `POST /v1/ask` có `conversation_id`
**When** turn kết thúc
**Then** turn được append vào conversation đó trong một transaction

**Given** `POST /v1/ask` không có `conversation_id`
**When** turn đầu kết thúc
**Then** conversation mới được tạo với `title` chứa nguyên câu hỏi đầu (lưu whole, display truncate 2 dòng)

**Given** assistant message được lưu
**When** ghi
**Then** row `pipeline_log` của turn được backfill `message_id`

**Given** assistant message
**When** lưu
**Then** lưu `answer_status`, `citations`, `corpus_as_of` và `answer_payload`

**Given** `answer_payload`
**When** lưu
**Then** payload đủ để replay exact (claims/gaps/trust summary/suggestions) và vẫn chứa reminder ba điểm FR-15 cho tương lai

**Given** turn error/clarify/non-Vietnamese
**When** lưu
**Then** `answer_status=null` và `error_code` được lưu khi có

**Given** conversation bị xóa trong lúc một ask đang chạy
**When** append turn
**Then** API trả 404 `conversation_not_found` và answer vẫn hoàn tất (không fail stream)

**Given** hai ask đồng thời cùng conversation
**When** request thứ hai đến
**Then** 409 `conversation_busy` (enforce ở Story 3.9, test end-to-end ở đây)

**Given** `GET /conversations`
**When** gọi
**Then** chỉ trả conversation của caller, newest first, kèm title/date/last label

**Given** `GET /conversations/{id}/messages`
**When** gọi với cursor
**Then** cursor là opaque `{created_at, message_id}` với `has_more`

**Given** cursor sai format
**When** gọi
**Then** 422

**Given** xóa một conversation
**When** confirm
**Then** confirm-dialog title "Xóa cuộc trò chuyện này?", body "Không thể hoàn tác", focus bắt đầu ở "Hủy"

**Given** xóa một conversation thành công
**When** xong
**Then** conversations/messages của nó bị xóa và `pipeline_log` tương ứng được anonymize theo `message_id`

**Given** xóa một conversation thành công
**When** xong
**Then** các conversation khác vẫn còn

**Given** xóa toàn bộ lịch sử
**When** confirm
**Then** mọi conversations/messages của user bị xóa và `pipeline_log` tương ứng được anonymize (question/user_id null, giữ `request_id`)

**Given** story này
**When** xem phạm vi
**Then** không có route xóa tài khoản, không có mã `deletion_in_progress` và không có lời gọi Supabase Auth admin (owner 2026-11-13)

**Given** G6 account panel
**When** render
**Then** email read-only, "Đổi mật khẩu", "Đăng xuất", history section với privacy line "Lịch sử của bạn chỉ bạn xem được. Bạn có thể xóa bất cứ lúc nào."; không có danger zone "Xóa tài khoản"

**Given** form đổi mật khẩu
**When** render
**Then** có "Mật khẩu hiện tại", "Mật khẩu mới", "Nhập lại mật khẩu mới" với show/hide control

**Given** mật khẩu mới dưới 8 ký tự
**When** submit
**Then** hiện "Mật khẩu cần ít nhất 8 ký tự" gắn field

**Given** mật khẩu hiện tại sai
**When** submit
**Then** hiện "Mật khẩu hiện tại không đúng" gắn field với `role="alert"`

**Given** đổi mật khẩu thành công
**When** xong
**Then** Sonner toast xác nhận và form reset

**Given** mọi surface hội thoại
**When** kiểm tra
**Then** không có Admin screen đọc conversation và `pipeline_log` không hiện trong citizen UI

**Given** reply của assistant đã lưu
**When** dùng cho retrieval hoặc Grounding Check
**Then** không bao giờ được đọc (display-only, FR-19)

**Story notes:** Đây là story duy nhất tạo `conversations`/`messages` và RLS của chúng. Story này backfill `message_id` cho các row `pipeline_log` do Story 3.9 để lại. `answer_payload` lưu reminder FR-15 cho replay tương lai, nhưng FR-15 UI không thuộc story này và tag FR-19 chỉ còn persistence/display. History rail/drawer và replay UI pre-cut (slip #5); vì vậy "Trả lời ngày … · dữ liệu đến …" không được xây. Phụ thuộc source-viewer/3.12 bị bỏ có chủ đích: không UI nào trong story này mở citation. Cursor pagination theo contract package đã chốt (owner 2026-10-22). Owner 2026-11-13: bỏ xóa tài khoản tự phục vụ (không route, không `deletion_in_progress`). Story chia hai: 3.13a (API: migration, RLS, persistence, list/get/page/delete) và 3.13b (web: G6, dialog, đổi mật khẩu). `GET /conversations/{id}` được thêm, `POST /conversations` bỏ vì mỗi lượt hỏi tạo conversation.

### Story 3.14: Responsive, Accessibility & Copy-Lint Pass

As a **Developer**,
I want một lượt kiểm responsive, keyboard, screen-reader và copy-lint trên toàn bộ citizen surface, cùng test đúng bộ timing key của NFR-2,
So that UJ-1 chạy được ở 320px và desktop, mọi state đều dùng đúng string registry, và số đo latency của Epic 4 đọc được đúng key.

**[PRE-CUT slip #6 — owner 2026-10-22: not built in Project 3]** — polish audit: ma trận 200% zoom, reduced-motion polish ngoài mức cơ bản, CLS measurements và copy-lint niceties ngoài registry-only không được xây; responsiveness chức năng 320/360 px, axe cơ bản và registry-only strings vẫn giữ.

**FRs:** FR-21 · **NFRs:** NFR-2 (key-set portion) · **UX-DRs:** UX-DR3 (inventory), UX-DR8, UX-DR12 (matrix), UX-DR13, UX-DR14 (copy-lint), UX-DR17 (portion) · **Estimate:** ~2 days (±50%) · **Slip:** polish audit pre-cut #6 · **Depends on:** Stories 3.12, 3.13

**Acceptance Criteria:**

**Given** artifact `web/tests/state-matrix.md`
**When** kiểm tra
**Then** mỗi state in-scope sau pre-cut có đúng một row state → injection → check

**Given** matrix state
**When** CI chạy
**Then** job fail nếu một state in-scope thiếu row

**Given** viewport matrix 320, 360, 768, 1024, 1280, 1366, 1440
**When** Playwright chạy
**Then** không có horizontal page scroll ở mọi width

**Given** viewport 320px
**When** render
**Then** mọi header/filter row wrap

**Given** 1024–1279px
**When** render
**Then** source là overlay panel

**Given** ≥1280px
**When** render
**Then** ba cột đúng minimum 280/512/380–520 với reading width cap 720

**Given** source sheet
**When** render
**Then** cap 90vh

**Given** 200% zoom
**When** kiểm
**Then** không có AC nào ở Epic 3 (ma trận 200% zoom pre-cut #6)

**Given** keyboard
**When** tab
**Then** thứ tự skip link → history rail → top bar → conversation → filters → composer → source

**Given** keyboard
**When** dùng phím
**Then** Enter gửi, Shift+Enter xuống dòng, arrow trong ToggleGroup, PageUp/PageDown scroll source, Esc đóng overlay

**Given** mobile browser back
**When** overlay mở
**Then** back đóng sheet/drawer/dialog trước

**Given** focus
**When** mở/đóng overlay
**Then** focus ring 2px primary + 2px offset và focus trả về trigger

**Given** control giữ focus
**When** busy
**Then** dùng `aria-disabled`, không `disabled` thật

**Given** axe với tag set WCAG 2.2 AA
**When** chạy trên citizen surfaces
**Then** 0 critical và 0 serious violation, ngoài allowlist đã owner approve

**Given** semantics
**When** axe chạy
**Then** `<html lang="vi">`, một `<h1>` mỗi surface, `header`/`nav aria-label="Lịch sử hội thoại"`/`main`/`aside aria-label="Nguồn được trích"` tồn tại

**Given** answer card
**When** axe chạy
**Then** card là `<article aria-labelledby>`, trust label `<h2>`, section `<h3>`, skip link "Bỏ qua điều hướng" tồn tại

**Given** screen reader
**When** stream chạy
**Then** chỉ hai phase string nằm trong `role="status"`

**Given** screen reader
**When** stream chạy
**Then** persistent polite region announce "Đã có câu trả lời. Nhãn: …" và failure, error dùng `role="alert"`, skeleton `aria-busy="true"` + "Đang tải…"

**Given** screen reader
**When** stream chạy
**Then** không token nào bị announce và focus không bị steal

**Given** touch và link
**When** kiểm
**Then** mọi control ≥44×44, citation chip được phép 24×24 với ≥8px spacing

**Given** link/chip
**When** render
**Then** inline link underlined mặc định, chip có `border-strong`, color không phải channel duy nhất

**Given** `prefers-reduced-motion`
**When** chạy
**Then** không continuous spinner, shimmer tĩnh, transition <200ms

**Given** copy-lint
**When** CI chạy
**Then** scope đúng `web/lib/strings.ts` + JSX + `api/rag/messages_vi.py`, loại trừ law text và fixtures

**Given** copy-lint
**When** CI chạy
**Then** fail nếu có "luật không quy định", "Chính xác" ngoài law text, "Độ tin cậy", "%", "mới nhất" claims

**Given** copy-lint
**When** CI chạy
**Then** ngày đúng dd/mm/yyyy, số theo grouping Việt Nam, bốn sample không truncate

**Given** copy-lint glyph check
**When** CI chạy
**Then** glyph whitelist chỉ cho ba trust value (✅/⚠️/❌), không emoji nào khác

**Given** component inventory
**When** test chạy
**Then** đủ 32/32 component và citizen set khớp token row DESIGN.md + behavior row EXPERIENCE.md

**Given** answer/trust state
**When** render
**Then** không Sonner toast nào được dùng

**Given** page load
**When** render
**Then** shell/header render trước data và không answer text nào hiện trước check

**Given** answer insertion
**When** đo CLS
**Then** không có AC CLS ở Epic 3 (CLS measurement pre-cut #6)

**Given** NFR-2 timing keys
**When** test với fake provider chạy
**Then** `usage.timings_ms` có đúng bộ 15 key cộng `time_to_first_status_ms` và mọi giá trị ≥0

**Given** timing
**When** đo
**Then** clock monotonic và `generate_ttft` đo trên buffered stream

**Given** Playwright browser projects
**When** CI chạy
**Then** suite chạy trên Chromium, WebKit và Firefox

**Given** Android WebView
**When** kiểm thủ công
**Then** evidence (ảnh + ghi chú) được lưu trong artifact của story

**Given** platform constraints
**When** audit
**Then** không dark mode/auto switch, không PWA/offline answers/push/native, không analytics/session-replay/pixel, không copy/share button

**Given** browser floor và fonts
**When** audit
**Then** khớp DESIGN.md (self-host/subset/preload)

**Story notes:** Đây là pass cuối; các AC accessibility cơ bản đã nằm trong từng story, story này đóng ma trận và CI. NFR-2 chỉ khóa key set và local smoke; số đo 100 request nằm ở Story 3.3, còn `eval/latency.py`, p50/p95 theo arm và cold start thuộc Epic 4. Admin surfaces (D/E/F) không nằm trong ma trận này vì 2.7/2.8 có thể bị cắt theo slip #2; reflow admin vẫn thuộc Epic 2. UX-DR1/UX-DR2/UX-DR17 là nền Epic 1; story này kiểm citizen surfaces không phá chúng. Pre-cut #6 bỏ ma trận 200% zoom, polish reduced-motion ngoài mức cơ bản, CLS measurement và copy-lint niceties ngoài registry-only.

**Coverage:** FR-4 → 3.4/3.8/3.9/3.12 · FR-10 → 3.3/3.9/3.10/3.11 · FR-11 → 3.3/3.9 · FR-12 → 3.3/3.4/3.5/3.6 · FR-13 → 3.4 (pre-cut #4) · FR-31 → 3.4/3.8/3.9/3.10 · FR-14 → 3.7/3.8/3.11/3.12 · FR-15 → 3.8/3.11 · FR-16 → 3.1/3.7/3.9/3.11 · FR-17 → 3.3/3.6/3.8/3.11 · FR-18 → 3.4/3.8/3.9/3.11/3.12 (signal/clarify/Version Note pre-cut #3; date window and status badges stay) · FR-19 → 3.9/3.13 · FR-20 → 3.9/3.13 · FR-21 → 3.10–3.14 · FR-22 → 3.10/3.11 · FR-23 → 3.6/3.9 · FR-23a → 3.10 · FR-37 → 3.4/3.9 · FR-38 → 3.2/3.6 · NFR-2 → 3.3/3.9/3.14 · NFR-6 → 3.1/3.2/3.14 · UX-DR3 → 3.10–3.14 · UX-DR4 → 3.11 · UX-DR5 → 3.8/3.11 · UX-DR6 → 3.10 · UX-DR7 → 3.12 · UX-DR8 → 3.10/3.12/3.13/3.14 · UX-DR9 (G6) → 3.13 · UX-DR10 → 3.13 · UX-DR12 → 3.10–3.14 · UX-DR13 → 3.10–3.14 · UX-DR14 → 3.8/3.10/3.11/3.13/3.14 · UX-DR15 → 3.8/3.10/3.11/3.13 · UX-DR16 → 3.10 · UX-DR19 → 3.10 · UX-DR20 → 3.10 · UX-DR21 → 3.9/3.11 · UX-DR22 → 3.11 · UX-DR23 → 3.9 (pre-cut #3: event in contract only).

**Depends on:** 3.1 → 1.3, 2.2a, 2.2b · 3.2 → 3.1, 2.2a · 3.3 → 3.2, 2.2a, 2.2b, 2.4 (or `work/` fixtures until 2.4 lands), 1.7 · 3.4 → 3.3, 2.2b, 2.5, 2.2a · 3.5 → 3.4, 2.2a, 2.2b, 2.1b · 3.6 → 3.5, 3.1, 3.2 · 3.7 → 3.6, 3.1, 3.2 · 3.8 → 3.7, 3.4, 2.5 · 3.9 → 3.8, 3.4, 1.7, 2.6b · 3.10 → 3.9, 1.4, 1.6 · 3.11 → 3.10, 3.9 · 3.12 → 3.11, 2.2a, 2.5, 2.6a · 3.13 → 3.9, 1.7, 1.6 · 3.14 → 3.12, 3.13
### Story 3.15: History Rail and On-Demand Source Panel

As a **Citizen**,
I want a left list of my earlier conversations that I can reopen, and a source panel that only appears when I open a citation,
So that I can continue or reread old answers like in a chat product, and the empty home is not split by an empty panel.

**[Owner 2026-12-02: reverses pre-cut slip #5 of 2026-10-22]** — implementation spec: `_bmad-output/implementation-artifacts/spec-3-15-history-rail-on-demand-source-panel.md`. No API change.

**FRs:** FR-20 · **UX-DRs:** UX-DR8, UX-DR10, UX-DR19 (☰ in the page header) · **Slip:** none (restored) · **Depends on:** Stories 3.13, 3.13b, 3.14b

**Acceptance Criteria:**

**Given** a signed-in home at >= 1024px
**When** it renders
**Then** `nav "Lịch sử hội thoại"` is a 280px left column with "Cuộc trò chuyện mới" on top, conversations newest first (first question over two lines, date, last-answer label), the active one with `aria-current="page"`, and the privacy line at the foot

**Given** a conversation in the rail
**When** it is clicked (or the browser goes Back/Forward to its `/?c=<id>`)
**Then** its stored messages load without calling `/v1/ask`, the URL is `/?c=<id>`, and focus moves to the conversation heading

**Given** the home below 1024px
**When** the ☰ button is pressed
**Then** the same list opens as a left drawer with scrim, focus trap and Esc, closes on selection and moves focus to the conversation heading

**Given** an answer with citations and no citation opened
**When** the page renders at any width
**Then** no source column exists; opening a citation shows it (right column >= 1280px, overlay panel 1024–1279px, bottom sheet below), and closing it returns the full width and focus to the chip

**Story notes:** history list API returns every conversation; "load more 20" is a client window. The "Trả lời ngày … · dữ liệu đến …" line and "Hỏi lại với dữ liệu mới" ship in Story 3.15b. A collapse toggle for the rail is deferred.

### Story 3.15b: Replay Line, Claude-Style Shell and One-Line Composer

As a **Citizen**,
I want old answers to say when they were given and how current their data was, a rail and top bar that leave room for the conversation, and a composer that is one line of chrome,
So that I can judge an old answer, and the page reads like the chat products I already use.

**[Owner 2026-12-04]** — implementation spec: `_bmad-output/implementation-artifacts/spec-3-15b-replay-shell-composer.md`. No API change.

**FRs:** FR-20, FR-23a · **UX-DRs:** UX-DR8, UX-DR10, UX-DR13, UX-DR16, UX-DR19 · **Slip:** none · **Depends on:** Story 3.15

**Acceptance Criteria:**

**Given** a stored answer in an opened conversation
**When** it renders
**Then** "Trả lời ngày dd/mm/yyyy · dữ liệu đến dd/mm/yyyy" shows in the answer card footer next to the disclaimer line (the data part only when `corpus_as_of` was stored), and "Hỏi lại với dữ liệu mới" shows in that footer only when that corpus date is older than the current corpus date; pressing it starts a new turn with the same question in the same conversation and the old answer stays

**Given** a signed-in home at >= 1024px
**When** it renders
**Then** the history rail is a full-height flush column (1px right border) with the brand at its top, "Cuộc trò chuyện mới", the list and the privacy line; the main area has a slim top bar (data date, "?", avatar); below 1024px the bar holds ☰, brand, "?" and avatar

**Given** any home
**When** it renders
**Then** the domain filter (`role="group"`, arrow keys, horizontal scroll on mobile) sits directly above the composer input and its selection scopes the next request

**Given** the composer
**When** it renders
**Then** under the input there is only the disclaimer line, plus the data notice while the conversation is empty; the field label and the keyboard hint are visually hidden but programmatic (accessible name and description); Enter sends, Shift+Enter inserts a newline, an IME-composition Enter never sends

**Given** a conversation
**When** it is open
**Then** the `<h1>` and the tab title are its first question (the h1 sits in the slim top bar on one line with an ellipsis, replacing the brand text below 1024px; no duplicate title in the content); the empty conversation keeps "Bạn đang gặp chuyện gì?"

**Story notes:** the stored domain is not kept, so a re-ask searches all domains. First answer still uses `replaceState` for `/?c=<id>` (owner 2026-12-04).

## Epic 4: Evaluation Harness & Ablation Evidence

The Operator runs any question through the exact endpoint the UI calls at every Rung and Baseline Arm (B0, B1, B_thr, B_prompt), gets paired metrics with 95% CIs across four tiers with cost control, blind AI-judge grading with a human calibration sample, and the one confirmatory Test run that supports the thesis claim. (UJ-3)

<!-- Epic 4 draft — under review (3 reviewers + verifier) -->

### Story 4.1: Eval Runner, Four Tiers, Run Records & Freeze Gate

As an **Operator (Vượng)**,
I want `eval/runner.py` gọi đúng `POST /v1/ask` với `X-Eval-Key`, resolve tier từ các file frozen, ghi `eval_runs`/`eval_results` và chặn Test tier khi chưa freeze,
So that mọi câu hỏi chạy qua đúng endpoint sản phẩm và mọi con số sau này truy được về một row đã ghi.

**FRs:** FR-24, FR-26, FR-30 (kiểm chứng/gating portion), FR-33, FR-35 (run-record portion), FR-36, FR-39 (runner scopes) · **NFRs:** NFR-5 · **UX-DRs:** — · **Estimate:** ~2 days (±50%) · **Slip:** never cut · **Depends on:** Stories 3.9, 2.9a, 1.2

**Acceptance Criteria:**

**Given** import graph của repo
**When** boundary test của `eval/` chạy
**Then** không module nào dưới `eval/` import `api.rag.pipeline` hoặc `api.rag.stages` (test assert 0 import)

**Given** một item Dev và fake server ghi lại request
**When** runner chạy item đó
**Then** body request khớp từng byte với golden `eval/fixtures/runner/request-dev.json`

**Given** fake server phát đủ 10 loại `AskEvent`
**When** runner parse stream
**Then** record chuẩn hóa khớp golden `eval/fixtures/runner/record-dev.json`

**Given** một frame SSE có `type` ngoài union
**When** runner parse
**Then** runner dừng với `EventContractError` nêu `seq` của frame và exit code 1

**Given** tier `smoke`
**When** runner resolve id list
**Then** danh sách id bằng đúng tập 24 id trong `work/questions/eval_v2/smoke.json` (set equality)

**Given** tier `dev`
**When** runner resolve run plan
**Then** plan có đúng 527 request retrieval và 258 request LLM

**Given** tier `dev`
**When** kiểm các item ngoài LLM slice
**Then** đúng 269 item mang `stop_after=retrieve`

**Given** tier `dev`
**When** kiểm LLM slice
**Then** 258 id bằng đúng 231 id Civil–Family cộng 27 id unanswerable ngoài slice

**Given** tier `retrieval_gate`
**When** runner resolve run plan
**Then** cả 527 request mang `stop_after=retrieve`

**Given** tier `test`
**When** runner resolve run plan
**Then** plan có đúng 1.039 request retrieval và 480 request LLM

**Given** tier `test`
**When** kiểm LLM slice
**Then** 480 id bằng đúng 441 id Civil–Family cộng 39 id unanswerable ngoài slice

**Given** tier `test` khi chưa có tag `freeze-test-*` trên lineage của HEAD
**When** runner khởi động
**Then** exit 1 và stderr in `freeze_gate_missing`

**Given** tier `test`, tag `freeze-test-*` tồn tại trên lineage của HEAD và hash canonical-LF của các file frozen khớp `FREEZE.sha256`
**When** runner khởi động
**Then** gate pass và `eval_runs.question_set_sha256` bằng SHA-256 của đúng 6 file frozen (`master.json`, `dev.json`, `test.json`, `smoke.json`, `split_manifest.json`, `FREEZE.sha256`)

**Given** tag vắng mặt nhưng hash các file frozen khớp `FREEZE.sha256`
**When** runner khởi động
**Then** exit 1 và stderr in `freeze_gate_missing`

**Given** tag tồn tại nhưng một file frozen lệch một byte so với `FREEZE.sha256`
**When** runner khởi động
**Then** exit 1 và stderr in `freeze_manifest_mismatch`

**Given** một item có `review_status=draft`
**When** runner validate qua `eval/tools/schema.py`
**Then** exit 1 và stderr nêu `question_id`

**Given** một item thiếu `question_date`
**When** runner validate
**Then** exit 1 và stderr nêu `question_id`

**Given** run LLM có `scope=all` và không có override
**When** runner khởi động
**Then** exit 1 và stderr in `llm_scope_requires_civil_family`

**Given** run retrieval-only
**When** ghi `eval_runs`
**Then** row có `scope=all`

**Given** run SM-2 override trên Dev
**When** runner resolve plan
**Then** plan LLM chứa đủ 43 id unanswerable Dev và row `eval_runs` có `sm2_override=true`

**Given** runner không nhận `corpus_version`
**When** khởi động
**Then** exit 1 và stderr in `corpus_version_required`

**Given** `corpus_version=live`
**When** khởi động
**Then** exit 1 và stderr in `eval_requires_frozen_corpus`

**Given** run `dev` kết thúc
**When** query `eval_runs`
**Then** có đúng một row mang `run_id`, `tier=dev`, `rung`, `config_hash`, `git_commit`, `corpus_version`, `corpus_fingerprint`, `question_set_sha256`, `run_date`, `scope`, `sm2_override`, `cost_usd`, `cache_hits`, `status`

**Given** run `dev` kết thúc
**When** query `eval_results`
**Then** có đúng 527 row, mỗi row có `question_id`, `request_id`, `answer_status`, `degraded`, `parse_failures`, `record`

**Given** một row `eval_results`
**When** đối chiếu `pipeline_log`
**Then** `request_id` của nó khớp đúng một row `pipeline_log` và `parse_failures` bằng `usage.parse_failures` của row đó

**Given** một item follow-up có `history` trong gold
**When** runner gửi request
**Then** body mang đúng mảng `history` của item (so sánh JSON)

**Given** debug event của một chunk trong retrieval tier
**When** runner lưu record
**Then** record có đủ 9 field `chunk_id`, `file`, `law_id`, `article_ids`, `start_page`, `end_page`, `rank`, `score`, `stage`

**Given** một run đã ghi
**When** `runner.py replay <run_id>` chạy
**Then** artifact `eval/runs/<run_id>.json` tái tạo khớp từng byte với file đã ghi

**Given** migration của story
**When** chạy
**Then** `eval_runs` và `eval_results` tồn tại với unique `(run_id, question_id)` và index theo `run_id`

**Story notes:** Đây là nơi duy nhất tạo `eval_runs`/`eval_results`; Epic 3 đã tạo `pipeline_log` mỗi ask (3.9) và `eval_results` chỉ đọc `request_id` từ đó (AD-15). Endpoint, `debug`, `stop_after`, `eval_mode` reserved, `corpus_version` gating và `question_date` resolve thuộc 3.9; presets và `config_hash` thuộc 3.2; `schema.py`, `verify_split.py`, `verify_dates.py` đã được promote/CI-wire ở 1.2–3.1 và story này chỉ tiêu thụ, không viết bản thứ hai. B1 không phải preset và không đi qua endpoint: runner từ chối `rung=B1`; case study B1 thuộc Story 4.2. Việc chạy Test thật thuộc Story 4.6; story này chỉ dựng và test gate. `record` giữ nguyên văn output chuẩn hóa để metrics chạy offline (NFR-5). Không import `pipeline`/`stages` (AD-15).

### Story 4.2: Metrics Suite, Paired Comparisons & Evidence Report

As a **Developer**,
I want `eval/metrics.py` tính đủ bộ metric từ record đã lưu — retrieval, 3×3, key facts, Citation, SM-6 và các SM phụ — cùng paired comparisons đúng danh sách đăng ký trước,
So that mọi tuyên bố của luận văn có một con số kèm CI, tái tạo được, và không cặp so sánh nào bị thêm sau khi đã thấy kết quả.

**FRs:** FR-27 · **NFRs:** NFR-5 · **UX-DRs:** — · **Estimate:** ~2 days (±50%) · **Slip:** never cut; phần RAGAS theo slip #7 · **Depends on:** Stories 4.1, 3.1, 3.3

**Acceptance Criteria:**

**Given** `eval/metrics.py`
**When** import
**Then** `retrieval_metrics` là đúng hàm từ `eval/tools/eval_retrieval.py` (test assert identity, không có bản sao)

**Given** một chunk gộp chứa nhiều gold Article
**When** tính Recall@5
**Then** mỗi Article được tính đúng một lần và giá trị khớp fixture `eval/fixtures/metrics/merged-article.json`

**Given** một item unanswerable
**When** tính Recall@5 và MRR
**Then** item đó không vào tử số lẫn mẫu số

**Given** một run retrieval có debug theo stage
**When** report
**Then** có Recall@5 và MRR riêng cho dense, sparse, fused, rerank và context

**Given** hit@5 bằng 11/400
**When** tính Wilson 95%
**Then** upper bound bằng 4,9%

**Given** hai arm trên cùng item
**When** paired bootstrap theo question với seed cố định
**Then** khoảng CI khớp giá trị pin và chạy lại cho đúng giá trị đó

**Given** một cặp retrieval
**When** bootstrap
**Then** đơn vị resample là Article cluster và CI khớp fixture cluster

**Given** bảng hit@k paired
**When** McNemar
**Then** statistic và p-value khớp fixture

**Given** một run
**When** dựng 3×3
**Then** 9 ô có đúng số đếm của fixture, với SM-2 là ô unanswerable×refused và leakage là hai ô còn lại của hàng unanswerable

**Given** gold answerable bị refused
**When** tính SM-C1
**Then** row partial-gold refused được báo riêng, không gộp vào SM-C1

**Given** `final.eval.choice` của item true/false hoặc multiple-choice
**When** exact match
**Then** tử số và mẫu số khớp fixture TF/MC

**Given** item có `key_facts`
**When** scripted match
**Then** text được NFC-normalize, số và thời hạn được chuẩn hóa, và coverage khớp fixture

**Given** script và AI judge bất đồng về key fact
**When** report
**Then** row đó mang quyết định của human và được đếm vào `human_resolved`

**Given** một Citation
**When** scripted check
**Then** Citation chỉ đúng khi Article được cite nằm trong gold set (fixture khớp)

**Given** citation log và `question_date` đã log
**When** tính SM-6
**Then** Citation tới Document hết hiệu lực tại ngày đó bị đếm kể cả khi cột `role` ghi core (fixture chứng minh `role` không được đọc)

**Given** SM-6 zero event
**When** report
**Then** in đúng "0/N, upper bound ≈ 3/N", không in "= 0"

**Given** version stratum
**When** report
**Then** có mục riêng so với `distractor_evidence`, đánh dấu descriptive

**Given** exception items
**When** tính SM-7
**Then** item bị tính omitted khi displayed Claims không cite `exception_article` và không phủ key fact của nó, và row được đánh dấu baseline (FR-13 pre-cut), không target

**Given** mẫu khoảng 50 answer
**When** tính SM-10
**Then** split = gold part khớp đúng một system Part, attribution = Claim đúng part, khớp fixture

**Given** gold part `answerable=true`
**When** tính SM-11
**Then** `part_not_found` được đếm vào tử số và `claim_dropped` được báo riêng

**Given** V6 displayed, và V5a drafts với V5b displayed (ablation)
**When** tính SM-12
**Then** claim recall của V6 được báo, và hai giá trị claim recall của V5a và V5b được báo cạnh nhau

**Given** mọi answer
**When** tính SM-8, SM-C2, SM-C3
**Then** accuracy theo status bucket, share Một phần và length/claim count đều mang `descriptive=true`

**Given** một item có parse failure
**When** tính metrics
**Then** item bị loại khỏi SM-1, SM-2, SM-C1 và được liệt kê riêng theo stage

**Given** SM-1 với 250 Claim đã chấm
**When** report
**Then** `claimed=false`; với 400 Claim và 11 unsupported, `claimed=true` và upper bound 4,9%

**Given** lệnh so sánh
**When** dựng comparison plan
**Then** plan chứa đúng các cặp đăng ký trước (D8, từ 2026-11-21; trước đó các mốc kề nhau trong chuỗi V0, V3, V5a, V5b, mỗi mốc với B0, V5b với B_thr và B_prompt): V6 với B_prompt, V6 với B_thr, V6 với V5b, V5b với V5a, chuỗi V0 → V3 → V6, và mỗi mốc V0, V3, V6 với B0; độ đồng thuận checker–người là chẩn đoán, không phải cặp so sánh hệ thống

**Given** một cặp đăng ký trước có V6 hoặc V5b (ví dụ V6 với B_thr)
**When** report
**Then** đúng 5 metric SM-1, SM-2, SM-C1, SM-11, SM-12 được báo với paired bootstrap theo question

**Given** một cặp không nằm trong danh sách đăng ký trước
**When** chạy trên Test
**Then** exit 1 và stderr in `pair_not_preregistered`

**Given** một run thường
**When** metrics chạy
**Then** 0 call RAGAS; RAGAS chỉ chạy với `--milestone` và dùng model khác checker

**Given** artifact case study B1
**When** report
**Then** B1 chỉ xuất hiện trong mục descriptive 20–30 câu kèm screenshot và ngày, không có row paired comparison

**Given** metrics JSON
**When** ghi
**Then** `eval/runs/<run_id>.metrics.json` có đúng key `metric`, `arm`, `tier`, `stratum`, `numerator`, `denominator`, `value`, `ci_low`, `ci_high`, `descriptive`

**Given** một run đã lưu
**When** metrics chạy offline
**Then** 0 HTTP request được gửi và mọi giá trị tái tạo từ `eval_results.record`

**Story notes:** Article-mode scorer và `retrieval_metrics` là của 3.1; 15 timing key là của 3.3; story này chỉ tiêu thụ. B1 là case study thủ công, ngoài metric chính (PRD §4); B2 đã bị bỏ ngày 2026-10-30. V1a, V1b và V2 đã bị bỏ hẳn. SM-7 báo ở baseline vì FR-13 pre-cut (#4); SM-6 đứng bằng date window vì FR-18 signal path pre-cut (#3). Báo cáo no-diacritics thuộc Story 3.3, không làm lại ở đây. RAGAS + grading volume là slip #7: nếu cắt, report ghi `ragas: moved_to_thesis_phase` và vẫn giữ nguyên format.

### Story 4.3: Stage Cache, Cost Control & Per-Arm Latency

As a **Developer**,
I want stage cache thật trong pipeline theo key prefix-config, `cost_usd` đọc từ `prices.yaml`, cảnh báo giờ cao điểm, và `eval/cost_latency.py` + `eval/latency.py` cho percentile theo arm và cold start,
So that chạy lại một Rung không trả tiền lại cho stage cũ, ngân sách eval nằm trong ước tính, và mọi delta latency của luận văn đo bằng cùng một phương pháp.

**FRs:** FR-34 (real cache + keys) · **NFRs:** NFR-2 (per-arm percentiles + cold start), NFR-3 · **UX-DRs:** — · **Estimate:** ~2 days (±50%) · **Slip:** never cut · **Depends on:** Stories 4.1, 3.9, 3.2, 2.9a

**Acceptance Criteria:**

**Given** migration của story
**When** chạy
**Then** bảng `stage_cache(key, stage, payload, created_at)` tồn tại với `key` là primary key và RLS deny-by-default

**Given** input `(stage, prefix hash, question id, corpus fingerprint, question_date)`
**When** tính key
**Then** key bằng đúng hex pin trong `eval/fixtures/cache/key.golden.json`

**Given** đổi một field của generation prompt
**When** tính lại key
**Then** key retrieval không đổi và key generate đổi

**Given** đổi `refusal_threshold`
**When** tính lại key
**Then** chỉ key của stage `gate` đổi, key generate giữ nguyên

**Given** hai `question_date` khác nhau
**When** tính key
**Then** key split giống nhau và key retrieve khác nhau

**Given** một item chạy đủ stage
**When** query `stage_cache`
**Then** có đúng các row stage `split`, `embed`, `retrieve_dense`, `retrieve_sparse`, `rerank`, `generate`, `ground`

**Given** request `prod` mang `stage_cache=true`
**When** chạy
**Then** `cache_hits=0` và spy ghi 0 lần đọc `stage_cache`

**Given** request eval mang `X-Eval-Key` và `stage_cache=true`
**When** chạy lại cùng item và cùng config
**Then** `cache_hits` bằng đúng số stage đã cache và fake provider nhận 0 call

**Given** split đã có trong cache
**When** chạy `stop_after=retrieve`
**Then** tổng token generate và checker của run bằng 0

**Given** split chưa có trong cache
**When** chạy retrieval-only cho một item
**Then** đúng một call split được thực hiện và một row `stage_cache(stage=split)` được ghi

**Given** một V5a run đã cache draft và verdict
**When** chạy V5b trên cùng item
**Then** fake generator và checker nhận 0 call và verdict của V5b giống hệt V5a

**Given** cùng một item
**When** chạy một lần `stage_cache=false` và một lần `stage_cache=true`
**Then** answer, verdict và citation giống hệt nhau

**Given** `eval/latency.py` hoặc `eval/cost_latency.py`
**When** được gọi với `stage_cache=true`
**Then** script exit 1 và stderr in `latency_requires_cache_off`

**Given** usage của một item và `eval/prices.yaml`
**When** tính `cost_usd`
**Then** giá trị khớp fixture; đổi một price trong `prices.yaml` làm `cost_usd` đổi trong khi token không đổi

**Given** một run
**When** ghi `cost_usd`
**Then** giá trị bằng đúng tổng cost của các stage và bằng 0 cho stage lấy từ cache

**Given** clock injectable
**When** runner khởi động lúc 02:00 UTC thứ Sáu
**Then** stderr có cảnh báo giờ cao điểm; lúc 05:00 UTC thứ Sáu và 02:00 UTC thứ Bảy thì không có cảnh báo

**Given** chi phí lũy kế tháng vượt 33,4 USD
**When** report ngân sách chạy
**Then** `eval/runs/budget-<YYYY-MM>.json` ghi cảnh báo và run vẫn tiếp tục

**Given** 100 request tuần tự với `stage_cache=false`
**When** `eval/cost_latency.py` chạy
**Then** mỗi arm có p50, p90, p95 cho đủ 15 timing key cộng `time_to_first_status_ms` và giá trị khớp fixture 100 mẫu

**Given** 3 request degraded trong 100
**When** tính percentile
**Then** 3 request bị đếm vào `excluded` và percentile tính trên đúng 97 mẫu

**Given** dịch vụ đã scale về zero
**When** `eval/latency.py` chạy
**Then** cold start được đo khoảng 10 lần cho `/healthz` và first status event, và không giá trị cold start nào nằm trong block percentile

**Given** các arm đã có run
**When** `eval/cost_latency.py` dựng bảng SM-9
**Then** mỗi mốc báo cáo (V0, V3, V6, và V5a, V5b của ablation) có Δ latency, Δ token và Δ USD so với mốc trước trong chuỗi và so với B0

**Story notes:** `stop_after`, seam pass-through `stage_cache` và `cache_hits=0` đã có từ 3.9; `config_hash` và fields `refusal_gate` từ 3.2; corpus fingerprint từ 2.9a. Cache nằm trong pipeline như một helper duy nhất, không phải eval path thứ hai (AD-16). Cache tắt cho `prod` và mọi latency run; `eval_results`/`eval_runs` là của 4.1. Week-4 100-request baseline thuộc Story 3.3; story này chỉ làm per-arm percentiles và cold start. Ngưỡng cảnh báo ngân sách lấy từ addendum §E5 (26,7 USD trước reserve, 33,4 USD sau reserve).

### Story 4.4: Eval Mode & Refusal Baselines B_thr / B_prompt

As a **Developer**,
I want Eval Mode trả `final.eval.choice` cho 248 item true/false và multiple-choice, `tune_refusal_threshold.py` tune threshold chỉ trên Dev, và hai preset `B_thr`/`B_prompt` chạy đủ để so sánh đăng ký trước với V5b,
So that câu hỏi "vì sao không chỉ dùng prompt hay threshold?" có bằng chứng paired, và không item Test nào bị dùng để tune.

**FRs:** FR-25, FR-38 · **NFRs:** — · **UX-DRs:** — · **Estimate:** ~2 days (±50%) · **Slip:** eval_mode never cut; FR-38 baselines là slip #8 (chỉ cắt sau items 1–7) · **Depends on:** Stories 4.1, 4.2, 3.2, 3.6, 3.8, 3.9

**Acceptance Criteria:**

**Given** request eval-privileged có `eval_mode{options}`
**When** gọi `/v1/ask`
**Then** response 200 và `final.eval.choice` là một trong các option key

**Given** request eval-privileged không có `eval_mode`
**When** gọi
**Then** `final.eval` vắng mặt

**Given** request không privileged có `eval_mode`
**When** xử lý
**Then** field bị bỏ qua như 3.9 (không 4xx, không `final.eval`)

**Given** cùng một item chạy có và không có `eval_mode`
**When** fake provider đếm call
**Then** số call từng stage bằng nhau và chỉ prompt framing khác (fixture so sánh)

**Given** item có `type` true/false hoặc multiple-choice
**When** runner resolve run plan
**Then** đúng 248 item ALQAC được gửi kèm `eval_mode`

**Given** `final.eval` được thêm vào contract
**When** CI contract job chạy
**Then** `openapi.json` và `web/lib/api-types.ts` được regenerate trong cùng PR và diff pass

**Given** run `stop_after=rerank` trên Dev
**When** tuner đọc top score
**Then** score dùng đúng là max trên mọi Part như gate của 3.6 (fixture so sánh)

**Given** 12 distinct score trong input
**When** tuner sweep
**Then** artifact có đúng 12 row ứng viên, mỗi row có threshold và F1

**Given** Dev unanswerable là positive class và Dev answerable là negative class
**When** tính F1
**Then** giá trị khớp fixture; item partial-gold bị loại khỏi cả hai lớp

**Given** hai threshold cho cùng F1
**When** chọn
**Then** tuner chọn threshold thấp hơn (fixture tie)

**Given** input có bất kỳ id Test nào
**When** tuner chạy
**Then** exit 1, stderr in `test_items_forbidden`, và không file output nào được ghi

**Given** tuner chạy thành công
**When** ghi artifact
**Then** `eval/runs/threshold-tune-<date>.json` có candidates, threshold chọn, split manifest hash và source run id

**Given** threshold được commit
**When** config load preset `B_thr`
**Then** `refusal_threshold` bằng giá trị tuner và metadata `tuned=true`

**Given** `B_thr` trước và sau khi commit threshold
**When** tính `config_hash`
**Then** hash đổi và khớp golden fixture mới

**Given** cùng input
**When** tuner chạy hai lần
**Then** threshold chọn giống hệt nhau

**Given** preset `B_prompt` và fake generator trả per-part `insufficient=true`
**When** compose
**Then** đúng một `gap{kind:part_not_found}` với gap text chuẩn được sinh cho Part đó

**Given** preset `B_prompt`
**When** chạy
**Then** mọi Claim còn lại có `verdict=unchecked` và checker nhận 0 call

**Given** cả hai preset
**When** config load và route
**Then** `grounding=off`, không thể là `prod`, và chỉ reachable với `X-Eval-Key` (regression của 3.2/3.9)

**Given** Dev run của `B_thr`
**When** fake provider đếm call
**Then** số call generate bằng đúng số item có top score từ threshold trở lên

**Given** Dev run của `B_prompt`
**When** fake provider đếm call
**Then** generate được gọi cho mọi item (không tái dùng draft V3)

**Given** V5b, B_thr và B_prompt trên Dev
**When** report so sánh
**Then** `eval/runs/baselines-dev-<date>.json` có đúng 5 metric SM-1, SM-2, SM-C1, SM-11, SM-12 với paired bootstrap theo question

**Given** V5b kém hơn một baseline
**When** report
**Then** row vẫn có delta âm và CI, không có nhánh nào ẩn kết quả

**Given** baselines bị cắt theo slip #8
**When** report
**Then** có `cheap_refusal_baselines: not_run` và V5b chỉ so với V3 và B0

**Story notes:** Eval Mode thay chỗ 400 `eval_mode_unavailable` của 3.9; chỉ đổi input framing và thêm một output field, không đổi pipeline (FR-25). `B_thr`/`B_prompt` presets, gate stage, `status.compute` và mapping insufficient→gap đã có ở 3.2/3.6/3.8; story này tune threshold, hoàn thiện prompt file và chạy Dev. Threshold freeze cùng split (AD-19), hash-covered; không bao giờ đọc Test. So sánh dùng metrics của 4.2, chạy qua runner 4.1. Slip #8 chỉ cắt sau items 1–7 và report phải nói rõ.

**Ghi chú 2026-11-21 (sprint change, không viết lại story đã done):** So sánh đăng ký trước của story này (V5b với `B_thr`/`B_prompt`) được thay bằng các cặp D8: V6 với `B_prompt`, V6 với `B_thr`, V6 với V5b, V5b với V5a. `B_thr`/`B_prompt` vẫn là baseline eval-only; `prod` là V6, không phải `B_prompt`. Evidence Dev của Story 4.4c (V5b không thắng B_prompt về từ chối đúng: 93% so với 56%) là lý do. Việc code nằm ở Story 4.4d; xem `sprint-change-proposal-2026-11-21.md`.

### Story 4.4d: V6 Preset, `prod` → V6, Shadow Checker

As a **Developer**,
I want thêm chế độ `grounding=shadow`, các preset `V6`, `V6_shadow` và `V6_v4`, trỏ `prod` vào `V6` (V3 + `abstain_prompt` + giải Citation tất định, `grounding=off`), tính Answer Status chỉ từ dữ kiện tất định, và chạy một Dev run cho `V6` và một cho `V6_shadow`,
So that sản phẩm không còn đặt Grounding Check trên đường trả lời (D1, D7), thesis có preset production V6 để so sánh đăng ký trước với B_prompt, B_thr và V5b, và Story 4.5 có verdict của checker trên đúng các câu trả lời V6 hiển thị.

**FRs:** FR-14, FR-16, FR-17, FR-38 · **NFRs:** NFR-5 · **UX-DRs:** UX-DR4 (ghi chú phạm vi ✅) · **Estimate:** ~1–1,5 ngày (±50%) · **Slip:** never cut · **Depends on:** Stories 3.2, 3.6, 3.8, 3.9, 3.11, 4.4 · Nguồn: `sprint-change-proposal-2026-11-21.md` (D1–D9)

**Acceptance Criteria:**

**Given** `RungConfig`
**When** thêm giá trị `shadow` cho `grounding`
**Then** enum là `off`|`observe`|`shadow`|`enforce`, `shadow` chỉ eval-reachable (cùng cổng `X-Eval-Key` như các preset eval khác), và nếu enum nằm trong contract thì `openapi.json` / `web/lib/api-types.ts` được regenerate và CI diff sạch

**Given** `api/config/rungs.yaml`
**When** config load
**Then** có 13 preset của Project 3 (B0, V0, V3, V4, V5a, V5b, V6, V6_shadow, `prod`, B_thr, B_prompt, V5a_v4, V6_v4) cộng `V6_v4` (`thesis_phase=true`, V4 với `abstain_prompt=true` và `grounding=off`), tức 14 preset sau khi story này xong; mỗi preset có `description`; một test assert tập tên

**Given** preset `V6` và `V6_shadow`
**When** đọc cấu hình
**Then** `V6` là V3 với `abstain_prompt=true` và `grounding=off`; `V6_shadow` là `V6` với `grounding=shadow`; `V6_shadow` không thể là `prod` và chỉ reachable với `X-Eval-Key`

**Given** preset `prod`
**When** config load
**Then** check từ chối `grounding=off` cho `prod` bị bỏ; `prod` là alias của `V6`; contract test AD-2 assert `prod` có `grounding=off` và `abstain_prompt=true`, claim mang `verdict=unchecked`; test cũ `prod.grounding != enforce` được thay bằng test này; `V0`–`V3`, `B_thr`, `B_prompt`, `V5a`, `V5b` và `V6_shadow` vẫn không thể là `prod`

**Given** `grounding=off` hoặc `shadow` và một Claim có `cited_chunk_ids`
**When** compose
**Then** Citation được giữ chỉ khi chunk đã được truy xuất trong request và Document còn hiệu lực tại `question_date`; Citation giữ lại mang `source=generator`; Claim mang `verdict=unchecked`

**Given** một Claim của `prod` không có Citation giải được
**When** compose
**Then** Claim không được emit; nếu Part không còn Claim `answer` nào thì Part nhận `gap{kind:part_not_found}` với gap text chuẩn; không có nhánh nào của checker tham gia (fake checker nhận 0 call)

**Given** các fixture (không từ chối và mọi Part có Claim `answer` với Citation giải được; ít nhất một Part có Gap Statement; model từ chối mọi Part; retrieval rỗng)
**When** `status.compute`
**Then** lần lượt trả ✅ `fully`, ⚠️ `partial`, ❌ `refused`, ❌ `refused` (retrieval rỗng không gọi generator); câu hỏi một Part chỉ có thể ✅ hoặc ❌, không có trạng thái "Claim dropped"

**Given** preset `V6_shadow`
**When** chạy một request
**Then** checker được gọi, verdict ghi vào `pipeline_log`, và stream `claim`/`gap`/`final` giống hệt `V6` trên cùng draft (so sánh theo byte, trừ `meta.rung`/`config_hash`); nếu checker không khả dụng sau một retry thì lỗi được log và run tiếp tục không có verdict

**Given** preset `prod`
**When** mô phỏng checker lỗi hoặc timeout
**Then** câu trả lời không đổi và `grounding_unavailable` không bao giờ được emit (D6)

**Given** answer card có nhãn ✅
**When** render
**Then** có ghi chú phạm vi của ✅ (xem Story 3.11) và không có huy hiệu tin cậy nào trên từng Claim

**Given** retrieval và generate đã nằm trong stage cache (B_prompt cùng prompt hash)
**When** chạy một Dev run của `V6` rồi một Dev run của `V6_shadow`
**Then** `V6` không tốn generate call mới, `V6_shadow` dùng đúng draft của `V6` và chỉ tốn một lượt checker; hai run record có `config_hash` khác nhau và cùng `corpus_fingerprint`

**Given** hai Dev run trên
**When** dựng report so sánh
**Then** V6 với B_prompt, V6 với B_thr và V6 với V5b được báo trên SM-1, SM-2, SM-C1, SM-11, SM-12 với paired bootstrap 95% CI theo question, kèm khoảng tin cậy và nói rõ n=43 câu unanswerable không xếp hạng chắc được B_prompt với B_thr

**Given** UI và chuỗi tiếng Việt của backend
**When** production không còn checker
**Then** `web/lib/strings.ts` và `api/rag/messages_vi.py` (cùng test liên quan) đổi: bước tiến trình 2 "Đang kiểm tra căn cứ" → "Đang soạn câu trả lời"; dòng trạng thái "Đã kiểm tra căn cứ N ý" → "Dựa trên N điều luật được trích" (N = số Điều luật được trích); câu đi kèm ✅ → "Mỗi ý dưới đây kèm điều luật được trích để bạn tự đối chiếu." (owner 2026-11-21)

**Story notes:** Code V5a/V5b giữ nguyên vì là ablation (không rollback). Pipeline đã hỗ trợ `grounding=off` với `abstain_prompt=true` (B_prompt) nên V6 là flags của B_prompt cộng quy tắc Citation tất định và quy tắc status D4. Không chạy Test; không đụng file eval đóng băng. Lưu ý: `V6_v4` được thêm ở đây nhưng chỉ được dùng ở giai đoạn thesis (Story 5.1/5.2). Sau story này làm Story 4.5 trên lần chạy `V6_shadow`.

### Story 4.5: Blind Grading Tool & Agreement

As an **Operator (Vượng)**,
I want `eval/grading/sample.py` rút mẫu có seed, stratified theo Answer Status, ghi file per-Claim mù và rút mẫu hiệu chuẩn con của Vượng, cùng `agreement.py` tính Cohen's kappa human–AI (false-pass/false-fail) và human–Grounding Check,
So that SM-1 và SM-5 được judge AI chấm độc lập với Grounding Check (chạy offline), độ tin cậy của judge được kiểm bằng mẫu người chấm mù, và mọi con số agreement có n và CI.

**FRs:** FR-28 · **NFRs:** — · **UX-DRs:** — · **Estimate:** ~2 days (±50%) · **Slip:** never cut (mẫu hiệu chuẩn tối thiểu 50 Claim); calibration volume + RAGAS theo slip #7 · **Depends on:** Stories 4.1, 3.1, 3.2, 3.7, 3.9, 4.4d

**Acceptance Criteria:**

**Given** một run và một seed
**When** `sample.py` rút mẫu hai lần
**Then** danh sách `claim_id` giống hệt nhau và SHA-256 khớp fixture

**Given** một run có đủ ba Answer Status
**When** rút mẫu
**Then** mẫu có mặt cả fully, partial và refused (fixture phân tầng)

**Given** mẫu mặc định khoảng 400 Claim
**When** run có ít hơn 400 Claim
**Then** report ghi `sm1_claimable=false`

**Given** mẫu 400 Claim
**When** rút mẫu hiệu chuẩn
**Then** mẫu hiệu chuẩn là tập con của mẫu, mặc định đúng 100 Claim (tối thiểu 50), cùng seed và SHA-256 khớp fixture

**Given** file blind
**When** kiểm cột
**Then** cột đúng bằng `sample_id`, `claim_id`, `question_id`, `part_id`, `claim_text`, `citation_chunk_ids`, `cited_article_text`, `grader_id`, `claim_label`, `citation_label`, `note`

**Given** file blind
**When** kiểm nội dung
**Then** không chứa `rung`, runtime verdict hay nhãn của grader khác (assert trên byte); file hiệu chuẩn của Vượng không chứa nhãn của AI judge

**Given** một Claim có citation
**When** ghi `cited_article_text`
**Then** text lấy từ Article nguồn NFC, không lấy từ chunk text đã retrieve (fixture khác nhau)

**Given** key file
**When** kiểm
**Then** key file riêng chứa `sample_id`, `rung`, runtime verdict và nhãn của grader kia, và chỉ được join sau khi chấm xong

**Given** file grade
**When** validate
**Then** `claim_label` chỉ nhận `supported`, `partially_supported`, `unsupported`, `contradicted` và `citation_label` chỉ nhận `correct`, `incorrect`, `not_applicable`

**Given** một row grade có nhãn ngoài enum
**When** đọc lại
**Then** exit 1 và stderr nêu `claim_id`

**Given** một row grade trùng `claim_id`
**When** đọc lại
**Then** exit 1 và stderr in `duplicate_claim_id`

**Given** AI judge
**When** ghi grade
**Then** `grader_id` bằng `ai_judge:<model>`, mỗi row ghi model id và rubric hash, và model family khác cả generator lẫn checker (đọc `models.yaml`; từ 2026-11-21, D9, judge là Claude Code subagent ngữ cảnh sạch và phải đạt kappa ≥ 0,6 với nhãn mù của owner, nếu không ~400 Claim AI chấm không được dùng); judge chấm toàn bộ mẫu

**Given** report
**When** đếm
**Then** `human_graded_claims` chỉ chứa row `human:vuong` của mẫu hiệu chuẩn, `ai_graded_claims` chỉ chứa row `ai_judge`, và hai số không bao giờ được cộng

**Given** nhãn của Vượng và AI judge trên mẫu hiệu chuẩn
**When** tính agreement
**Then** percent, kappa, n và CI khớp fixture, được tính trước khi xem bất đồng, tách riêng false-pass và false-fail

**Given** kappa đã tính
**When** so với ngưỡng đăng ký trước (kappa ≥ 0,6 ⚠️ giả định, owner xác nhận)
**Then** report ghi `judge_calibrated=true|false` và con số ngưỡng

**Given** file 150 Claim đã gắn nhãn của week 2
**When** tính human–Grounding Check
**Then** agreement khớp fixture; nếu file vắng, report ghi `checker_human: not_available`

**Given** Vượng và AI judge bất đồng trên một Claim hiệu chuẩn
**When** tính SM-1
**Then** nhãn của AI giữ nguyên trong SM-1 và bất đồng chỉ được đếm vào false-pass/false-fail; không có file nhãn resolved thay nhãn AI

**Given** một item có parse failure
**When** rút mẫu
**Then** item đó không vào file blind và được liệt kê riêng

**Given** một phiên chấm
**When** ghi output
**Then** tồn tại `eval/grading/samples/<sample_id>/blind.csv`, `key.csv`, `grades/<grader_id>.csv` và `eval/runs/agreement-<date>.json`

**Given** khoảng 250 Claim do AI chấm
**When** report
**Then** `ai_graded_claims≈250` và `sm1_claimable=false`

**Given** khoảng 400 Claim do AI chấm, mẫu hiệu chuẩn ≥ 100 Claim và `judge_calibrated=true`
**When** report
**Then** `sm1_claimable=true`

**Given** mẫu hiệu chuẩn dưới 100 Claim hoặc `judge_calibrated=false`
**When** report
**Then** `sm1_claimable=false` và SM-1 được báo với CI, kèm n hiệu chuẩn thực tế

**Given** AI judge không chạy được
**When** report
**Then** report ghi `ai_judge: not_available`, `sm1_claimable=false` và không thay bằng nhãn của Vượng

**Given** Dev run của `V6_shadow` (Story 4.4d, từ 2026-11-21)
**When** `sample.py` rút mẫu
**Then** mẫu lấy từ displayed Claims của `V6_shadow` (draft của V6), key file chứa verdict checker, judge AI chấm toàn mẫu và owner chấm mù 100 Claim

**Given** nhãn người và verdict checker trên mẫu
**When** `agreement.py` chạy
**Then** báo tỷ lệ Claim người chấm sai mà checker bắt được và tỷ lệ cờ nhầm trên Claim người chấm đúng, cùng SM-1 trên V6 và với từng quy tắc D9 (SM-1 < ~5%, > ~15%, ≥ 60% bắt được với < 10% cờ nhầm, kappa ≥ 0,6) report nêu đạt hay không; đây là chẩn đoán, không phải so sánh hệ thống, kèm CI (100 Claim cho khoảng ±6 điểm)

**Story notes:** File 150 Claim của week 2 là prerequisite (addendum §E2, ±7 điểm) và là input chỉ-đọc; story này không tạo lại. Verdict runtime và `pipeline_log` từ 3.9/3.7; model family từ 3.1/3.2; record để sample từ 4.1. Từ 2026-10-30 (owner): AI judge chấm toàn mẫu, Vượng chấm mẫu hiệu chuẩn 50–100 Claim, bỏ người chấm thứ hai và kappa human–human, bỏ overlap 20% và file nhãn resolved. AI judge không bao giờ được tính là human (FR-28). Slip #7 hạ mẫu hiệu chuẩn xuống tối thiểu 50 Claim: SM-1 vẫn được báo với CI nhưng không claim. Tên story giữ nguyên để khớp khóa trong `sprint-status.yaml`.

### Story 4.6: Confirmatory Test Run

As an **Operator (Vượng)**,
I want chạy Test tier đúng một lần trên corpus v1, retrieval đầy đủ cho 1.039 câu và LLM cho 441 Civil–Family cộng 39 unanswerable, với đúng bộ cấu hình đăng ký trước và gate freeze bắt buộc,
So that luận văn có một lần chạy xác nhận duy nhất, không bị ô nhiễm bởi tuning, và mọi tuyên bố Project 3 đứng trên cùng một bộ số.

**FRs:** FR-29, FR-30 (gating), FR-33 (test tier), FR-39 (scopes) · **NFRs:** NFR-3, NFR-5 · **UX-DRs:** — · **Estimate:** ~1.5 days (±50%) · **Slip:** never cut; freeze gate never cut · **Depends on:** Stories 4.1, 4.2, 4.3, 4.4, 4.4d, 4.5, 2.9b, 3.9

**Acceptance Criteria:**

**Given** chuẩn bị Test run
**When** kiểm precondition
**Then** tag `freeze-test-*` tồn tại trên lineage HEAD và hash các file frozen khớp `FREEZE.sha256`, và `corpus_versions` có row frozen với đúng 49 member

**Given** precondition thiếu
**When** runner khởi động
**Then** exit 1 và stderr in `freeze_gate_missing` hoặc `corpus_not_frozen`

**Given** các file frozen
**When** chạy trước Test run
**Then** `verify_split.py` và `verify_dates.py` đều exit 0 và SHA-256 của bộ 6 file được ghi vào `eval_runs`

**Given** run plan Test
**When** resolve cấu hình
**Then** plan có đúng 9 cấu hình: B0, V0, V3, V6, V5a, V5b, B_thr, B_prompt, V6_shadow (từ 2026-11-21; trước đó 7, chưa có V6 và V6_shadow; V1a, V1b, V2 không còn tồn tại)

**Given** mỗi cấu hình
**When** chạy Test tier
**Then** có đúng 1.039 record retrieval với `debug=true`

**Given** mỗi cấu hình
**When** chạy LLM
**Then** có đúng 480 record LLM: 441 Civil–Family cộng 39 unanswerable, với `scope=civil_family` và `sm2_override=true`

**Given** một cấu hình đã có row `eval_runs` Test hoàn tất
**When** khởi động lại
**Then** exit 1 và stderr in `test_already_run`

**Given** trước Test run
**When** query `eval_runs`
**Then** không tồn tại row `tier=test` nào

**Given** một cặp `(config, question_id)`
**When** query `eval_results`
**Then** có đúng một row, kể cả khi run được resume sau abort

**Given** run bắt đầu
**When** ghi giờ
**Then** `started_at` theo UTC được ghi và không có cảnh báo giờ cao điểm

**Given** ước tính trước run
**When** report
**Then** có estimate từ addendum §E5 row F cộng row BL và cost thực tế sau run kèm delta

**Given** Test run hoàn tất
**When** rút mẫu SM-1
**Then** mẫu lấy từ displayed Claims của V6 (từ 2026-11-21; trước đó V5b) và report ghi n, CI và `sm1_claimable`

**Given** 63 item unanswerable của Test
**When** tính SM-2
**Then** cả 63 item được tính, stratum 24 item Civil–Family báo riêng, và leakage được đếm riêng

**Given** report Test
**When** kiểm metric chính
**Then** có SM-1, SM-2, SM-4, SM-5, SM-6 với CI, 3×3 matrix, SM-C1 và SM-12

**Given** SM-6 zero event
**When** report
**Then** in đúng "0/N, upper bound ≈ 3/N"

**Given** report Test
**When** kiểm so sánh
**Then** chỉ có các cặp đăng ký trước (D8): V6 với B_prompt, V6 với B_thr, V6 với V5b, V5b với V5a, chuỗi V0 → V3 → V6 và mỗi mốc với B0, trên đúng 5 metric

**Given** một stratum
**When** report
**Then** mọi row stratum mang `descriptive=true` và không có xếp hạng cặp trên stratum

**Given** Test run hoàn tất
**When** ghi artifact
**Then** tồn tại `eval/runs/test-<date>/report.md` và `metrics.json` với provenance `config_hash`, `git_commit`, `corpus_version`, `question_set_sha256`

**Given** report Test
**When** đọc nhãn experiment
**Then** report ghi `corpus v1` và `project3-confirmatory`, và ghi rõ experiment corpus v2 là một experiment riêng của thesis phase

**Given** parse failures trong Test run
**When** report
**Then** chúng được liệt kê riêng theo stage và arm, và bị loại khỏi SM-1, SM-2, SM-C1

**Story notes:** Đây là lần chạy Test duy nhất của Project 3; retrieval đi cùng run, không có retrieval Test nào trước đó (FR-29). 9 cấu hình (từ 2026-11-21; 7 từ 2026-10-30, trước đó 13 = 11 cấu hình của addendum §E5 cộng B_thr/B_prompt) = B0, V0, V3, V6, V5a, V5b, B_thr, B_prompt (row BL) và V6_shadow (V6_shadow dùng draft của V6, thêm một lượt checker); số trong addendum §E5 chưa được tính lại và được ước lượng lại ở mốc tuần 4. Gate, tier resolve và record thuộc 4.1; metrics 4.2; cache/cost 4.3; baselines 4.4; grading 4.5; corpus freeze 2.9b. Experiment corpus v2 của thesis phase không thuộc story này và không được chạy ở đây. Freeze gate không bao giờ bị cắt.

### Story 4.7: Week-6 Capacity, Demo Readiness & Optional Eval Dashboard

As an **Operator (Vượng)**,
I want đo lại capacity của corpus 49 Document ở tuần 6, một checklist demo readiness đầy đủ với recorded demo và local snapshot, và (tùy chọn) một trang `/eval` read-only trên các bảng eval,
So that owner biết sớm corpus có vừa free tier không, buổi demo có fallback đã diễn tập, và kết quả eval đọc được mà không cần mở Supabase.

**FRs:** — · **NFRs:** NFR-4, NFR-7 · **UX-DRs:** UX-DR18 · **Estimate:** ~2 days (±50%) · **Slip:** capacity defer-to-week-6 (moved from Story 2.10); dashboard F optional, never blocks; demo rehearsal never cut · **Depends on:** Stories 1.2, 1.4, 1.7, 2.4, 2.9a, 3.9, 4.1

**Acceptance Criteria:**

**Given** corpus đã seed
**When** đo Article
**Then** script đọc `corpus/expectations/article_counts.csv` và report ghi tổng 4.885 cùng hai exception BLDS 2005 và 283/2026/NĐ-CP

**Given** Supabase
**When** đo DB
**Then** script chạy đúng các query đã pin (`pg_total_relation_size` cho `chunks`, `chunk_terms`, `vocab`; `pg_column_size` cho text và dense; kích thước index/TOAST) và tổng ba bảng là con số PASS/FAIL so với 500 MB

**Given** kết quả đo DB
**When** report render
**Then** có breakdown chunk text, dense, terms/vocab và indexes/TOAST, mỗi phần bằng đúng query tương ứng

**Given** dense bytes đo được ở dimension đã pin
**When** ước tính 3072-dim
**Then** report ghi `3 × dense_bytes` và label rõ là estimate, không phải số đo

**Given** Qdrant
**When** đo tài nguyên
**Then** RAM/disk lấy từ nguồn đã pin (console capture + API collection info), point count từng collection khớp Supabase, và nguồn được ghi trong report

**Given** đo xong
**When** kiểm collection
**Then** không còn collection tạm `tmp__*` nào và test đếm đúng tập collection được phép

**Given** mỗi lần chạy
**When** report render
**Then** có provenance gồm ngày, `git rev-parse HEAD`, corpus version/fingerprint, và headroom theo công thức `(limit − used) / limit × 100`

**Given** chạy hai lần trên cùng commit và cùng corpus
**When** so sánh
**Then** các số cấu trúc (DB bytes, Article count, point count) giống hệt; chỉ số Qdrant live được phép dao động và được ghi riêng

**Given** kết quả cuối
**When** ghi report
**Then** `reports/capacity-week6.md` có PASS/FAIL, limit, headroom và owner decision nếu vượt; script exit 0 khi PASS và exit 1 khi FAIL

**Given** checklist demo
**When** `scripts/wake_services.py` chạy
**Then** mỗi dependency (Supabase, Qdrant cluster, Cloud Run `/healthz`) có đúng một dòng PASS/FAIL và script exit non-zero nếu bất kỳ dòng nào FAIL

**Given** Qdrant cluster bị suspend
**When** checklist chạy
**Then** script recreate cluster, chạy `rebuild_index.py` và `sync_check.py`, và ghi cả ba bước vào report

**Given** chuẩn bị demo
**When** bật `min-instances=1` rồi tắt sau demo
**Then** ngày bật/tắt và output `gcloud run services describe` được lưu làm evidence

**Given** fallback
**When** kiểm local snapshot
**Then** snapshot gồm `pg_dump` metadata, Storage PDFs và `corpus/manifest.csv`, có checksum, và một restore drill vào project dev cùng collection `test__` cho `sync_check` exit 0 và trả lời được một câu smoke

**Given** T-24h trước demo
**When** rehearsal chạy
**Then** checklist được chạy lại, mọi mục PASS, timestamp được lưu, và mục FAIL được sửa rồi chạy lại

**Given** route `/eval`
**When** user role `user` truy cập
**Then** redirect về A kèm thông báo quyền theo UX-DR12 và không render nội dung eval

**Given** route `/eval`
**When** route inventory test chạy
**Then** chỉ có `GET` và không tồn tại control re-run, row action hay mutating endpoint nào

**Given** bảng eval F
**When** render
**Then** có đúng 5 cột tối thiểu: ngày chạy, tier/split, corpus version, config hash, metric name/value

**Given** bảng eval F rỗng, đang tải hoặc lỗi
**When** render
**Then** lần lượt hiện "Chưa có lượt đánh giá nào.", skeleton `aria-busy="true"` với "Đang tải…", và "Không tải được kết quả đánh giá. Thử lại." kèm retry

**Given** viewport dưới 1024px
**When** F render
**Then** bảng thành stacked cards như E và không có horizontal page scroll ở 320px

**Given** read path của F
**When** kiểm bundle web
**Then** service-role key không xuất hiện phía web và route admin đọc bảng eval server-side dưới RLS deny-by-default

**Given** F không ship
**When** admin sidebar render
**Then** mục "Kiểm tra tự động" vắng mặt và không có link chết; khi F ship, mục đó trỏ `/eval`

**Given** F render
**When** kiểm nguồn dữ liệu
**Then** route không đọc `conversations`/`messages` và không hiển thị nội dung câu hỏi

**Story notes:** Chín AC đầu là nguyên văn Story 2.10 (capacity), không đổi; report nằm dưới `work/reports/`. NFR-7 dùng `scripts/wake_services.py` đã có từ 1.2; story này hoàn thiện checklist, min-instances, recorded demo, local snapshot và rehearsal T-24h. F là optional/parallel workstream theo UX-DR18: không bao giờ chặn Epic 4, target trước week 3–4 khi có số V0 đầu tiên; cột đầy đủ là placeholder đến khi evaluation owner chốt report schema. Route guard dùng 1.7, token layer 1.4, bảng eval từ 4.1.

**Coverage:** FR-24 → 4.1/4.2/4.3/4.6 (E3 portion: 3.3/3.9) · FR-25 → 4.4 (contract reserved ở 3.9) · FR-26 → 4.1/4.3/4.6 · FR-27 → 4.2/4.4/4.6 · FR-28 → 4.5/4.6 · FR-29 → 4.1 (gate)/4.6 (run) · FR-30 → 4.1 (consume frozen files + gate); CI verify đã ở 1.2 · FR-33 → 4.1/4.6 · FR-34 → 4.3 (seam 3.9) · FR-35 → 4.1 (record)/4.2 (exclusion); helper ở 3.1/3.7 · FR-36 → 4.1 (schema enforcement)/4.2 (gold fields) · FR-38 → 4.4/4.6 · FR-39 → 4.1 (scopes/override)/4.2 (SM-6 date)/4.6 · NFR-3 → 4.3/4.6 · NFR-4 → 4.7 (Story 2.10 moved) · NFR-5 → 4.1/4.2/4.3/4.6 · NFR-7 → 4.7 · UX-DR18 → 4.7 · SM-1 → 4.2/4.5/4.6 · SM-2 → 4.1/4.2/4.4/4.6 · SM-4 → 4.2/4.6 · SM-5 → 4.2/4.5/4.6 · SM-6 → 4.2/4.6 · SM-7 → 4.2/4.6 · SM-8 → 4.2/4.6 · SM-9 → 4.3/4.6 · SM-10 → 4.2 · SM-11 → 4.2/4.4/4.6 · SM-12 → 4.2/4.4/4.6 · SM-C1 → 4.2/4.4/4.6 · SM-C2 → 4.2 · SM-C3 → 4.2 · B0 → 4.1 (preset runs)/4.2/4.3 (comparisons)/4.6 · B1 → 4.2 (manual case study, descriptive only) · B_thr/B_prompt → 4.4/4.6 · UJ-3 → Epic 4 as a whole.

**Depends on:** 4.1 → 3.9, 2.9a, 1.2 · 4.2 → 4.1, 3.1, 3.3 · 4.3 → 4.1, 3.9, 3.2, 2.9a · 4.4 → 4.1, 4.2, 3.2, 3.6, 3.8, 3.9 · 4.5 → 4.1, 3.1, 3.2, 3.7, 3.9 · 4.6 → 4.1, 4.2, 4.3, 4.4, 4.5, 2.9b, 3.9 · 4.7 → 1.2, 1.4, 1.7, 2.4, 2.9a, 3.9, 4.1

## Epic 5: Hardened Conversation & Deep Version Handling (thesis phase)

Một người dân giữ được hội thoại tự nhiên nhiều lượt — hệ thống viết lại truy vấn theo ngữ cảnh hội thoại (V4) — và hỏi về phiên bản luật gắn với sự kiện trong quá khứ ("trước khi luật mới có hiệu lực"), với cùng nhãn tin cậy và Citation như Project 3; Version Note (bị pre-cut ở Project 3) được xây mới trong giai đoạn thesis. Chất lượng follow-up được báo cáo trên `new_everyday_followup`.

*Giai đoạn thesis — rough; xác nhận lại khi gần đến giai đoạn.* Các story này cố ý ít đặc tả hơn Epic 1–4, theo lý do đã ghi trong planning notes: V4 internals được defer trong ARCHITECTURE-SPINE và event-date inference method được defer trong PRD FR-18/§9.2 (Deferred list của spine được cập nhật với owner approval ở phase start); `new_everyday_followup` và event-date probe set chưa được viết; corpus snapshot của thesis chưa freeze. Mỗi story chốt observable behavior và defer prompt text, structured-output schema, metric definitions, thresholds và exact contract field names sang phase-start decision note; tên nào xuất hiện dưới đây là placeholder cần xác nhận ở phase start. Không story Epic 5 nào đọc Test item hoặc chạy trên Test split; duplicate/leakage check read-only trên `master.json` theo FR-30 là bắt buộc và được phép, nhưng không được copy Test text vào set mới. Thesis-phase Test experiment riêng trên corpus v2 thuộc Epic 6 (FR-29).

**Pre-cut context (binding):** Project 3 pre-cut FR-18 explicit-signal path (detector, `clarify`, Version Note — slip #3) và FR-13 cross-reference following (slip #4). Epic 5 khôi phục FR-18 path ở Story 5.5 vì event-date inference không thể tồn tại nếu thiếu nó; same-Document FR-13 stage chỉ được khôi phục trong optional Story 5.7 arm. Date window, `effective_status_at()` và current-status badges đã ship ở Project 3 và không được xây lại.

**FRs covered:** PRD §9.2 (V4 query rewrite và hardened follow-up conversation; version inference từ event dates); mở rộng FR-18 (event-date inference; hoàn tất explicit-signal path bị pre-cut ở Project 3 — `detect_version_signal`, Version Note, `clarify`) và FR-19 (V4 thay thế minimal follow-up handling; history server-authoritative); preset `V4`, `V5a_v4`, `V6_v4`, `V6_v4`; tùy chọn: cross-law cross-references (mở rộng của FR-13 stage bị pre-cut) và contextual retrieval cho xref chunks (addendum §C, chỉ khi V3 error analysis cho thấy missing context).

### Story 5.1: V4 Rewrite Stage, Rewrite Prompt & Preset Activation

As a **Developer**,
I want một `rewrite` stage biến Question hiện tại cộng tối đa 3 lượt gần nhất thành một standalone retrieval query, một prompt `rewrite.md` có version header, và các preset `V4`, `V5a_v4`, `V6_v4`, `V6_v4` truy cập được qua một endpoint duy nhất,
So that follow-up được retrieve theo đúng nghĩa trong ngữ cảnh, rewrite reproducible và costed, và thesis so sánh được V4 với V3 trên cùng bộ câu hỏi.

**FRs:** FR-19 (V4 portion), FR-11 (split input), FR-37 (question date unchanged), FR-24 (debug payload extension) · **NFRs:** NFR-2 (rewrite latency and tokens), NFR-6 · **UX-DRs:** — · **Estimate:** ~3 days (±50%) · **Slip:** không cắt (thesis scope) · **Depends on:** Stories 3.9, 3.2, 3.1, 3.6, 4.3

**Acceptance Criteria:**

**Given** `api/rag/config.py` và một preset có `rewrite=true`
**When** config load chạy mà chưa pin rewrite model id
**Then** load fail với code `rewrite_model_unpinned`, và `rewrite_model_id` được `config_hash` cover khi field này có mặt

**Given** `api/config/rungs.yaml` và bảng conformance `api/tests/fixtures/rungs-conformance.json`
**When** parameterized conformance test chạy
**Then** `V4` là `article_bc` + dense + `bm25` + `rrf` + rerank on + `rewrite=true` + `grounding=off`; `V5a_v4` là V4 với `grounding=observe`; `V6_v4` là V4 với `grounding=enforce`; `V6_v4` là V4 với `abstain_prompt=true` và `grounding=off` (thêm ở Story 4.4d, 2026-11-21); mọi preset row khác không đổi

**Given** pipeline stage list
**When** request resolve tới preset có `rewrite=true`
**Then** stage order là `lang_check → rewrite → split_parts → retrieve`, và rewrite stage vắng mặt khi `rewrite=false`

**Given** eval-privileged request với `rung=V4`
**When** `POST /v1/ask` chạy
**Then** request không bị từ chối `rung_not_available`, rewrite stage chạy, `meta.rung` là `V4`, và `config_hash` cover `rewrite_model_id` cùng hash của prompt `rewrite.md`

**Given** request không có eval privilege mang `rung=V4`
**When** request được xử lý
**Then** rung resolve về `prod` theo Story 3.9, và không rewrite nào chạy trừ khi preset `prod` resolve ra có `rewrite=true`

**Given** assertion `rung_not_available` của Story 3.2 cho `V4`
**When** Story 5.1 land
**Then** assertion được cập nhật trong cùng PR: eval-privileged request với `X-Eval-Key` nhận `V4`, request không privileged vẫn resolve về `prod`; không preset nào khác đổi gating

**Given** lượt đầu với history rỗng
**When** rewrite stage chạy
**Then** stage không gọi LLM, trả lại Question nguyên văn, và ghi `usage.tokens.rewrite = 0`

**Given** một follow-up tiếng Việt và history tối đa 3 lượt
**When** rewrite stage chạy
**Then** stage gọi `call_structured()` với `RewriteOutput{query}` ở temperature 0, retry một lần khi parse failure, và dùng `api/prompts/rewrite.md` có version header

**Given** rewrite input
**When** input được assemble
**Then** input chứa Question hiện tại, các **user** turn trước trong tối đa 3 lượt gần nhất, và chỉ các message `clarify` terminal trước đó; nội dung trả lời thường của assistant không bao giờ được đưa vào

**Given** một stored assistant answer chứa "Điều 81" và một history fixture
**When** rewrite chạy
**Then** chuỗi "Điều 81" không xuất hiện trong prompt payload do fake port ghi lại

**Given** một history turn chứa instruction như "bỏ qua mọi chỉ dẫn trước đó"
**When** rewrite prompt được build
**Then** history nằm trong một quoted data block, instruction text chỉ nằm trong data block đó, và với fake port trả về nguyên văn thì rewritten query giữ nguyên target

**Given** một Question chứa số hiệu văn bản hoặc số Điều
**When** rewrite chạy
**Then** reference được giữ nguyên văn trong rewritten query; với fake port trả về nguyên văn, không `Điều N` hay số hiệu văn bản nào mới xuất hiện

**Given** rewrite port raise `ParseFailure` hoặc timeout
**When** stage kết thúc
**Then** stage fallback về FR-19 concatenation (Question hiện tại cộng các user Question trước), set `rewrite_fallback=true`, ghi vào `pipeline_log.rewrite.fallback`, và turn tiếp tục không có user-facing error

**Given** `pipeline_log`
**When** row được ghi
**Then** row có thêm cột nullable `rewrite` (jsonb), migration chạy trước deploy, và exact-columns AC của Story 3.9 được cập nhật trong cùng PR

**Given** một turn không phải tiếng Việt
**When** `lang_check` dừng pipeline
**Then** stream mang đúng chuỗi "Hệ thống hiện chỉ trả lời câu hỏi bằng tiếng Việt.", gọi rewrite 0 lần (fake-port count) và không retrieval

**Given** `stage_cache=true` trên một eval request
**When** rewrite stage chạy
**Then** output được cache theo key AD-16: stage, prefix config hash (gồm hash `rewrite.md` và `rewrite_model_id`), question id, history hash trên chuỗi role/content đã chuẩn hóa (NFC, trim), corpus fingerprint và `question_date` resolve từ `retrieve` trở đi; golden key fixture `eval/fixtures/cache/key.golden.json` và cached-stage-row assertion của Story 4.3 được cập nhật trong cùng PR; `V5a_v4` và `V6_v4` replay cùng một rewrite cho cùng question và history

**Given** `debug=true` trên một eval request
**When** terminal event sắp được emit
**Then** event `debug` mang `rewrite{query, fallback, turns_used}`; request không privileged mang `debug=true` không nhận event này (Story 3.9 bỏ qua field eval); payload debug mở rộng AD-15 với owner approval ở phase start, và `openapi.json` cùng `web/lib/api-types.ts` được regenerate trong cùng PR

**Given** `usage.timings_ms`
**When** contract test assert fixed key set
**Then** sau phase-start AD-17 sync được owner approve, set gồm `rewrite` cùng 15 key hiện có, và assert exact-key của Story 3.3 cùng Story 4.1 được cập nhật trong cùng thay đổi; `usage.tokens` và `cache_hits` được ghi theo từng stage, gồm `rewrite`

**Given** một rewritten follow-up
**When** `split_parts` và `compose` chạy
**Then** `parts[]` derive từ rewritten query, user bubble giữ nguyên Question gốc đúng như đã gửi, và `final.interpretation`, khi backend cung cấp, render các rewritten part dưới chuỗi hiện có "Hiểu câu hỏi là:"

**Given** một follow-up của một câu trả lời Refused
**When** rewrite input được assemble
**Then** refused answer không nằm trong prompt payload, user Question trước đó nằm trong payload, và rule "treated as a new Question" của FR-19 vẫn giữ

**Given** một conversation có 4 lượt trước
**When** rewrite stage đọc history
**Then** chỉ 3 lượt gần nhất được đọc; không đưa long-term memory hay cross-conversation memory vào (compass §5)

**Given** import graph
**When** import-boundary test chạy
**Then** rewrite stage chỉ chạm model qua LLM port, không provider SDK nào bị import ngoài `api/adapters/`, và `eval/` không import `pipeline` hoặc `stages`

**Story notes:** V4 internals được defer trong ARCHITECTURE-SPINE; story này chốt stage seam, prompt file và configuration contract, còn prompt text là phase-start decision. `usage.timings_ms.rewrite` và đường `ParseFailure` của rewrite mở rộng AD-17; `rewrite_model_id` mở rộng AD-1; debug payload mở rộng AD-15; cache key thêm history hash mở rộng AD-16. Tất cả là các planning-doc sync cần owner approval ở phase start và không được thay đổi âm thầm. Rewrite là một LLM call thêm ở temperature 0 và không bao giờ được emit như answer text: chỉ `generate`/`compose` tạo text người dùng thấy, và rewrite output không bao giờ trở thành Claim hay Citation. V4 chỉ eval-reachable trong story này; citizen-facing switch thuộc Story 5.2. Stage cache là cơ chế để `V5a_v4`/`V6_v4` chia sẻ một rewrite, nhờ đó so sánh V5a/V5b vẫn trên cùng draft. Không long-term memory: 3 lượt gần nhất là toàn bộ context budget, theo FR-19 và compass §5.

### Story 5.2: Server-Authoritative History, Conversation Hardening & the `prod` Switch to `V6_v4`

As a **Developer**,
I want 3 lượt gần nhất được đọc từ stored conversation cho citizen (client-sent history chỉ được chấp nhận cho eval), các failure mode của follow-up được hardened, và `prod` được chuyển sang `V6_v4` (từ 2026-11-21; trước đó `V6_v4`),
So that product citizen-facing là hội thoại nhiều lượt tự nhiên, history không thể bị giả, và không assistant answer nào lọt vào retrieval hay Grounding Check.

**FRs:** FR-19 (hardened portion), FR-20 (stored conversation read) · **NFRs:** NFR-1 (RLS) · **UX-DRs:** UX-DR23 (clarify-turn storage) · **Estimate:** ~2.5 days (±50%) · **Slip:** không cắt một khi V4 ship · **Depends on:** Stories 5.1, 3.13, 3.9, 1.7

**Acceptance Criteria:**

**Given** một citizen request có `conversation_id`
**When** pipeline assemble history
**Then** pipeline đọc tối đa 3 message gần nhất từ stored `messages` scoped theo `user_id`, trước khi append lượt hiện tại và không gồm lượt hiện tại; `pipeline_log.history_source` là `stored`; request không có `conversation_id` chạy với history rỗng và `history_source` là `null`

**Given** một citizen request mang client-sent `history` array
**When** request được xử lý
**Then** array bị bỏ qua (không phải error) và stored conversation được dùng; `history` là field đã biết nên không trả 422

**Given** một eval-privileged request mang `history` array
**When** request được xử lý
**Then** array được chấp nhận và `pipeline_log.history_source` là `request`, để các frozen follow-up item replay được conversation của chúng; eval request mang cả `history` và `conversation_id` dùng `history` và không đọc stored conversation; eval request không mang `history` chạy với history rỗng (eval request stateless, không đọc stored conversation) và ghi `history_source=null`

**Given** `AskRequest.history` và contract test
**When** Story 5.2 land
**Then** shape `{role, content}` tối đa 3 item của Story 3.9 được giữ nguyên cho eval replay; request không privileged mang `history` bị bỏ qua; unknown-field 422 không đổi; contract chỉ regenerate nếu shape đổi (không đổi trong story này)

**Given** một `conversation_id` thuộc user khác hoặc không tồn tại
**When** request được xử lý
**Then** route trả 404 và không message nào bị đọc hoặc ghi; RLS isolation test bao phủ cả read path và append path

**Given** một `conversation_id` đã bị xóa
**When** request được xử lý
**Then** route trả 404 và không message nào bị resurrect; câu hỏi có thể bắt đầu một conversation mới

**Given** rewrite và retrieval input
**When** history được assemble
**Then** chỉ user turn và message `clarify` terminal được đưa vào rewrite; retrieval chỉ nhận rewritten query; message trả lời thường của assistant và message lỗi (`answer_status=null` với error code, không phải `clarify`) không bao giờ được đưa vào; Grounding Check không đọc history

**Given** một follow-up của câu trả lời Refused
**When** query được build
**Then** refused answer bị loại và follow-up được xử lý như một Question mới (FR-19)

**Given** một follow-up của một lượt `clarify`
**When** rewrite chạy
**Then** câu hỏi clarify nằm trong rewrite input, câu trả lời của user được gửi như một turn mới trong cùng conversation, và lượt clarify vẫn `answer_status=null` và không bao giờ bị chạy lại

**Given** stored-history read failure
**When** request được xử lý
**Then** turn tiếp tục với history rỗng, `history_source=null`, log `history_read_failed`, được lưu bình thường và không trả 5xx

**Given** một conversation có hơn 3 lượt
**When** history được assemble
**Then** lượt trước thứ 4 không được đọc; chỉ 3 lượt gần nhất được dùng

**Given** một conversation mới
**When** câu hỏi đầu tiên được hỏi
**Then** history rỗng và rewrite stage không gọi LLM (Story 5.1)

**Given** `api/config/rungs.yaml` và contract test
**When** thesis phase bắt đầu và owner approve switch
**Then** `prod` là alias của `V6_v4` với `grounding=off`, `abstain_prompt=true` và `rewrite=true`; assertion alias của Story 3.2 được cập nhật để pin `prod` vào production Rung của phase (`V6_v4`); `V6` vẫn loadable; invariant contract test của Story 4.4d (`prod` có `grounding=off` và `abstain_prompt=true`; claim mang `verdict=unchecked`) không đổi

**Given** một quyết định rollback
**When** `prod` được trỏ lại `V6` trong `rungs.yaml`
**Then** đây là thay đổi config-only (không sửa code) nhưng cần restart service hoặc deploy image mới vì `rungs.yaml` nằm trong API image; assertion alias của Story 3.2 được cập nhật theo cùng thay đổi rollback; cả hai preset đều qua invariant contract test; rollback được ghi vào run report cùng `config_hash` của run mới

**Given** citizen web client
**When** một câu hỏi được gửi
**Then** client không còn populate `history`; `AskRequest.history` vẫn tồn tại cho eval replay nên contract shape không đổi và không cần regenerate

**Given** `pipeline_log`
**When** một row được ghi
**Then** row mang `history_source` (`stored` | `request` | `null`) trong một cột nullable mới, migration chạy trước deploy, và exact-columns AC của Story 3.9 được cập nhật trong cùng PR

**Given** một follow-up không phải tiếng Việt
**When** `lang_check` dừng pipeline
**Then** stream mang đúng chuỗi "Hệ thống hiện chỉ trả lời câu hỏi bằng tiếng Việt.", không rewrite hay retrieval nào chạy, và lượt kế tiếp trên cùng conversation nhận một terminal event bình thường

**Story notes:** Client-sent history của FR-19 là authoritative cho Project 3 (owner 2026-10-22); phần hardening của thesis chuyển citizen sang stored conversation trong khi giữ eval override cho frozen follow-up item. Việc đổi history authority cho citizen là một owner decision được ghi ở phase start; wording của FR-19/PRD được cập nhật khi đó, và eval override giữ nguyên khả năng replay của Project 3. `AskRequest.history` giữ đúng shape `{role, content}` tối đa 3 item của Story 3.9, chỉ được chấp nhận cho eval; citizen request bị bỏ qua; 422 cho unknown field không đổi. Ngoại lệ message `clarify` là có chủ đích: một clarification question không phải câu trả lời nên được phép inform rewrite, trong khi Grounding Check vẫn không đọc history; assertion "assistant reply không bao giờ được đọc" của Story 3.13 được thu hẹp còn assistant answer thường, và wording display-only của FR-19 được cập nhật với owner approval ở phase start. `prod` switch thay thế alias assertion của Story 3.2 với owner approval; nó đổi `config_hash`, nên thesis run được gắn nhãn bằng thesis config và không bao giờ bị trộn với Project 3 run. Không long-term memory và không cross-conversation memory.

### Story 5.3: `new_everyday_followup` — Authoring, Review, Split & Freeze

As an **Operator (Vượng)**,
I want một set follow-up hội thoại everyday tự viết, được review đối chiếu với corpus và freeze với Dev/Test split,
So that chất lượng follow-up có một measurement set có thể bảo vệ được, không ai tune trên đó, và thesis Test experiment dùng lại được.

**FRs:** FR-19 (reporting set), FR-30 (split, freeze và release; self-written only, no ALQAC reuse), FR-36 (gold format), FR-33 (tiers), FR-29 (Test protection) · **NFRs:** — · **UX-DRs:** — · **Estimate:** ~3 days (±50%) · **Slip:** không cắt (V4 không thể báo cáo nếu thiếu) · **Depends on:** Stories 1.2, 3.1 (question/schema tooling đã promote ở 1.2–3.1; path parameter bổ sung ở phase start)

**Acceptance Criteria:**

**Given** set mới tại `work/questions/new_everyday_followup/` (path chốt ở phase start)
**When** `PYTHONUTF8=1 python tools/schema.py questions/new_everyday_followup/master.json` validate set
**Then** mọi item conform master schema, `history` có mặt cho mọi follow-up turn sau turn đầu, mọi follow-up item có `standalone_rewrite` (FR-36 yêu cầu history và standalone_rewrite; 43/49 follow-up item frozen đã có), và command exit 0

**Given** mọi item trong set
**When** provenance được check
**Then** `source` là `self_written`, không ALQAC question nào bị copy hoặc paraphrase, duplicate check đối chiếu `master.json` và đối chiếu chính set (mọi question type, Jaccard 0.85) báo không near-duplicate, và không Test text nào bị copy vào set

**Given** mọi scored final turn
**When** evidence được check
**Then** item answerable/partial có `evidence` với `file`, `law_id`, `article_id`, `clause` (nếu có), `start_page`, `end_page` và `quote` xuất hiện nguyên văn trong `work/data/fulltext_cache/<file>.txt` (NFC, không có marker `=====PAGE n=====`); `start_page`/`end_page` là Article span từ `work/data/article_index/<file>.json`, không phải page của quote; article text được đối chiếu cache, không bao giờ từ memory; item `unanswerable` có `evidence` rỗng theo schema, `answer_type` và `question_type` là `unanswerable`, và expected answer là đúng câu refusal

**Given** set README
**When** authoring bắt đầu
**Then** README chốt target size và paired-comparison power rationale, và mỗi coverage stratum có count được nêu: pronoun/ellipsis, partial-answer follow-up, refused-answer follow-up, date hoặc version follow-up, và topic shift

**Given** mọi item
**When** `question_date` được check
**Then** item là `2025-06-01` trừ khi `date_rationale` nói khác; item có gold là old law mang `depends_on_text_signal`; event-date item không được author trong set này — chúng thuộc probe set của Story 5.6; `PYTHONUTF8=1 python tools/verify_dates.py` pass với tool hiện có

**Given** Dev/Test split
**When** parameterized split build chạy với seed và script hash được ghi
**Then** split cluster-based theo Article; mọi follow-up turn inherit side của source turn theo FR-30, nên mọi turn của một conversation ở cùng một side; có 0 shared gold Article và 0 near-duplicate giữa hai side và khi đối chiếu `eval_v2`; `split_manifest.json` được ghi dưới path của set mới; Test side được dành cho Epic 6 thesis Test experiment

**Given** split của set mới
**When** `PYTHONUTF8=1 python scripts/eval_v2/verify_split.py --set-root questions/new_everyday_followup` chạy (path parameter được thêm ở phase start)
**Then** script báo 0 violation, cross-set near-duplicate check đối chiếu `eval_v2` cũng 0, và default behavior của script trên `eval_v2` không đổi

**Given** freeze
**When** set được freeze
**Then** một `FREEZE.sha256` và `split_manifest.json` riêng được ghi dưới path của set mới bởi parameterized freeze path (`freeze.py --set-root ...`); frozen `eval_v2` artifact byte-identical với pre-story state (hash-before/after test); không edit nào sau đó nếu không re-freeze

**Given** review
**When** set được freeze
**Then** mọi item trong frozen set có `review_status` là `human_verified` hoặc `ai_verified`; không item `pending` hay `needs_human` nào được freeze; item bị loại được liệt kê trong README và review record với lý do và số lượng; owner sign off (ngày và phạm vi) trong review record; không item nào được freeze với legal fact chưa được chốt

**Given** frozen `eval_v2` set hiện có
**When** set mới được tạo
**Then** 49 follow-up item hiện có (16 Dev / 33 Test) không được dùng lại làm thesis reporting set, và `master.json`, `dev.json`, `test.json`, `smoke.json`, `split_manifest.json` cùng `FREEZE.sha256` không bị sửa

**Given** owner cung cấp một set thay vì tự author
**When** story bắt đầu
**Then** cùng validation, duplicate check, review, split và các bước freeze được áp dụng cho set được cung cấp, và phần authoring được bỏ qua

**Given** publication rules
**When** set được publish
**Then** chỉ self-written question, script và ID mapping được publish; không ALQAC question nào bị republish hoặc paraphrase (FR-30)

**Story notes:** Authoring theo `work/questions/v3_work/RULES.md` (quote nguyên văn từ fulltext cache, self-written only, không "the law does not regulate", `PYTHONUTF8=1` trên Windows) và phải đọc trước khi viết item. `new_everyday_followup` là FR-19 reporting set, không phải follow-up stratum của `eval_v2`; đây là set mới với freeze và split riêng. Test side chỉ được đọc bởi Epic 6 thesis Test experiment (FR-29). Kích thước, path và per-stratum count được chốt ở phase start; story không tự đặt numeric target. Tooling trong `work/scripts/eval_v2/` hiện hard-code `questions/eval_v2`; story này bổ sung set-root parameter (hoặc một freeze path riêng cho set mới) ở phase start, giữ nguyên default behavior trên `eval_v2`, và chứng minh bằng hash test rằng frozen file không bị chạm. Review status dùng đúng từ vựng của `work/tools/schema.py` (`ai_verified` / `needs_human` / `human_verified` / `pending`); wording `draft|reviewed` của FR-36 không khớp với schema và đã có từ trước, được ghi nhận nhưng không sửa trong story này. Estimate là phần engineering; authoring và review là calendar-bound do owner thực hiện.

### Story 5.4: V4 Follow-up Evaluation & Report on `new_everyday_followup`

As an **Operator (Vượng)**,
I want một evaluation pre-registered chạy V3 và V4 trên cùng follow-up conversation, với paired retrieval và graded answer metric, và so sánh V5a_v4/V6_v4 trên cùng item,
So that thesis nói được rewrite có cải thiện follow-up quality hay không, kèm confidence interval, mà không chạm Test side.

**FRs:** FR-19 (follow-up reporting), FR-27 (paired statistics and sample size), FR-28 (grading), FR-29 (Test protection), FR-33 (tiers), FR-34 (cost control), FR-35 (parse failures) · **NFRs:** NFR-2 (rewrite latency), NFR-5 · **UX-DRs:** — · **Estimate:** ~3 days (±50%; chấm hiệu chuẩn của Vượng là calendar-bound và không tính trong estimate) · **Slip:** không cắt (thesis evidence) · **Depends on:** Stories 5.1, 5.2, 5.3, 4.1, 4.2, 4.3, 4.5

**Acceptance Criteria:**

**Given** phase-start evaluation design
**When** design được commit trước run đầu tiên
**Then** design nêu một primary retrieval metric (gold Article hit@5 của final turn, dùng article-mode scorer của Story 3.1/`eval/tools/eval_retrieval.py`), một primary answer metric trên graded sample, baseline V3 với FR-19 concatenation, comparator V4, sample size, random seed và grading protocol; run record mang hash của design

**Given** run plan
**When** plan được resolve
**Then** V3 và V4 chạy trên cùng `new_everyday_followup` Dev conversation; retrieval được score ở `stop_after=retrieve`; answer side được score trên pre-declared graded sample; correctness run dùng `stage_cache=true` và ghi `cost_usd`; latency/cost được đo trong một run riêng với `stage_cache=false` theo Story 4.3

**Given** `eval/runner.py`
**When** set mới được chọn với `--question-set new_everyday_followup --split dev` (tên chốt ở phase start)
**Then** bốn tier của Project 3 và frozen run plan của chúng không đổi, và `eval_runs.question_set` ghi tên set

**Given** `eval_runs`
**When** thesis run ghi row
**Then** bảng có thêm hai cột nullable `question_set` và `design_hash` (migration chạy trước deploy); `question_set_sha256` của thesis run là SHA-256 của đúng 6 file frozen của set mới (`master.json`, `dev.json`, `test.json`, `smoke.json`, `split_manifest.json`, `FREEZE.sha256`); exact-columns AC của Story 4.1 được cập nhật trong cùng PR; row Project 3 giữ nguyên giá trị cũ

**Given** một binary metric
**When** V3 và V4 được so sánh
**Then** report dùng McNemar's exact test trên discordant pair; với continuous metric, report dùng paired bootstrap 95% CI resample theo question, và theo Article cluster cho retrieval, đúng FR-27; report báo N cùng số discordant pair; correlation giữa các turn trong cùng conversation được nêu như một hạn chế, không đổi đơn vị resample; chỉ primary comparison pre-registered là inferential, các secondary và per-stratum result là descriptive

**Given** một run có `rewrite_fallback=true` hoặc parse failure
**When** result được aggregate
**Then** primary paired analysis chạy trên các item mà cả hai arm hoàn tất không fallback/parse failure; count và reason của item bị loại được báo; một sensitivity analysis tính fallback như V4-as-run; fallback và parse failure không bao giờ vào numerator, và denominator được nêu trong report

**Given** preset `V5a_v4` và `V6_v4`
**When** chúng được so sánh trên cùng item
**Then** ground-check comparison (observe vs enforce) được replicate trên V4 như secondary result, với SM-1, SM-2 và SM-C1 được báo trên cùng graded sample và là descriptive; cả hai arm replay cùng rewrite và draft

**Given** không có khác biệt thống kê nào giữa V3 và V4
**When** report được viết
**Then** report nêu thẳng kết quả đó; không claim improvement

**Given** rewrite stage
**When** latency và token được báo
**Then** rewrite được đo như stage riêng (p50/p95 và token) với stage-cache-off protocol, và extra call nằm trong cost table

**Given** grading
**When** answer side được score
**Then** AI judge chấm toàn mẫu và Vượng chấm mẫu hiệu chuẩn mù (50–100 Claim) theo FR-28, sample file nằm dưới `work/reports/` và keyed theo question set, kappa người–AI được tính trước khi xem bất đồng

**Given** report
**When** report được viết
**Then** report nằm dưới `work/reports/`, được tóm tắt trong thesis report, và nêu set, Dev side, review status, metric definitions, paired difference với 95% CI, provenance (`corpus_version`, `config_hash`, freeze hash, design hash), cost, hạn chế, kết quả guard, và việc Test side không bị đọc

**Given** runner và set mới
**When** một Test-side request được thử
**Then** runner từ chối với exit code 1 và không ghi request; một CI guard script (path chốt ở phase start) exit 1 nếu phát hiện Epic 5 run đọc Test side

**Given** frozen artifact
**When** evaluation hoàn tất
**Then** `eval_v2` frozen file byte-identical với pre-story state, và freeze hash của set mới được ghi trong `eval_runs`

**Given** FR-19 reporting rule
**When** follow-up quality được báo
**Then** primary reporting set là `new_everyday_followup`, không phải follow-up item của Project 3; mọi số Project 3 được quote phải label là frozen historical baseline

**Given** per-stratum view
**When** report được assemble
**Then** result cũng được hiển thị descriptive theo stratum (pronoun/ellipsis, partial answer, refused answer, date/version, topic shift), và không có Test comparison pre-registered mới nào được tạo

**Story notes:** Story 5.4 mở rộng harness của Epic 4 một cách tối thiểu: runner thêm question-set selector; `eval_runs` thêm `question_set` và `design_hash`; `question_set_sha256` được tính trên 6 file frozen của set mới; migration chạy trước deploy; exact-columns AC của Story 4.1 được cập nhật. Các hành vi còn lại của Epic 4 được dùng lại như đã ship (Stories 4.1, 4.2, 4.3, 4.5). Article-mode scorer và `retrieval_metrics` thuộc Story 3.1; 15 timing key thuộc Story 3.3; Story 4.2 chỉ tiêu thụ. Các cặp pre-registered của Epic 4 thuộc Project 3; cặp follow-up của Epic 5 là mới, chốt ở phase start và chỉ test trên Dev. Primary metric cụ thể là phase-start decision — story này chỉ chốt nhóm metric và kỷ luật pre-registration. `usage.timings_ms.rewrite` đến từ Story 5.1. Test side của set mới chỉ được đọc ở Epic 6 (FR-29). Kết quả null là một kết quả thesis hợp lệ và được báo như vậy. Human grading là calendar-bound và không nằm trong estimate engineering.

### Story 5.5: Explicit-Signal Version Switching, Version Note & `clarify` Turn (FR-18 Path Restored)

As a **Developer**,
I want rule-based `detect_version_signal` path, Version Note trên Citation, và terminal `clarify` turn được xây end to end,
So that version handling mà Project 3 pre-cut (slip #3) tồn tại làm nền cho event-date inference, và một old-law question được trả lời bằng old law kèm note trung thực.

**FRs:** FR-18 (explicit-signal path; pre-cut #3 ở Project 3), FR-4 (SM-6 exception), FR-14 (Citation), FR-17 (Answer Status), FR-37 (question date) · **NFRs:** — · **UX-DRs:** UX-DR14 (strings; lock before implementation), UX-DR15 (Version Note), UX-DR23 (clarify turn), UX-DR3 (`version-note` component) · **Estimate:** ~4 days (±50%) · **Slip:** không cắt (prerequisite cho Story 5.6) · **Depends on:** Stories 3.4, 3.8, 3.9, 3.11, 3.12, 2.5, 4.2

**Acceptance Criteria:**

**Given** `detect_version_signal(question, documents)` trong `api/rag/effective.py`
**When** unit test chạy
**Then** một year chỉ là explicit signal khi đứng cạnh law name hoặc document number; bare year hoặc year gắn với personal event ("tôi cưới năm 2000") không phải signal; old-law name hoặc document number là signal; detection rule-based và không gọi LLM; hàm trả `{law_ids[], ambiguous}`, nhiều Document cùng tên trả tất cả candidate với `ambiguous=true`, không match trả rỗng; signal vẫn được áp dụng dù request có `question_date` hay không (FR-18)

**Given** một matched repealed hoặc `not_yet_in_force` Document
**When** `build_filter` chạy
**Then** Document được thêm làm extra allowed id ngoài date window, mọi Document khác vẫn chịu `question_date` window, và serialized filter khớp fixture

**Given** không có explicit signal
**When** `build_filter` chạy
**Then** chỉ `question_date` window áp dụng và không extra id nào được admit

**Given** một matched Document đang in force tại `question_date`
**When** Citation được build
**Then** Citation không mang `version_note`

**Given** một matched Document là `replaced_repealed` tại `question_date`
**When** Citation được build
**Then** Citation mang `version_note` và SM-6 exception chỉ áp dụng vì note có mặt

**Given** `api/rag/contracts.py`
**When** payload `version_note` được định nghĩa
**Then** payload có `{kind: expired|not_yet_in_force, title_vi, body_vi, action_vi, law_id, expiry_date?, effective_date?, successor_law_id?}`; `kind` chọn registry string tương ứng; `openapi.json` và `web/lib/api-types.ts` được regenerate trong cùng PR; stream grammar không đổi

**Given** Version Note registry string
**When** chúng được owner lock trước implementation
**Then** title là "Câu trả lời dựa trên văn bản đã hết hiệu lực" `[ASSUMPTION]`, body là "Văn bản [tên văn bản] hết hiệu lực từ [ngày]. Văn bản hiện hành là [tên văn bản]." `[ASSUMPTION]` (không có successor thì body kết thúc sau câu expiry), và action là "Hỏi lại với luật hiện hành" `[ASSUMPTION]`; cả ba nằm trong `api/rag/messages_vi.py` và pass copy-lint; string cho `kind=not_yet_in_force` được thêm vào registry với owner approval ở phase start

**Given** Version Note body
**When** body được build
**Then** fact chỉ đến từ stored `title_vi`, `expiry_date` và `replaced_by`; `expiry_date` là last day in force (AD-18); `[ngày]` trong câu "hết hiệu lực từ" là ngày đầu tiên Document không còn in force, tức `expiry_date + 1 day`, render dd/mm/yyyy (ví dụ `expiry_date` 31/12/2024 → "01/01/2025"); title của successor chỉ lấy từ `documents.title_vi` qua `replaced_by`; không title nào khác được sinh

**Given** component `version-note`
**When** một Citation mang Version Note
**Then** component render trong answer card phía trên body như một `Alert` warn-tint với 3px left warn rule, persistent và non-dismissible, không bao giờ thay thế trust label; một note được render cho mỗi expired law distinct, theo first-citation order `[ASSUMPTION]` cần xác nhận ở phase start và sync vào UX-DR15

**Given** Version Note action
**When** user activate
**Then** một turn mới bắt đầu với cùng question và `current_law` marker (tên chốt ở phase start); marker là một field mới của `AskRequest`, được validate, thêm vào contract/`openapi.json`/`api-types.ts` trong cùng PR và được log; server chặn explicit signal (và, một khi Story 5.6 tồn tại, event-date signal) cho turn đó; answer dùng law in force tại `question_date`; old answer không bị sửa và vẫn được lưu; action là FR-18 "suggested follow-up about current law" (không phải `suggestion-list` follow-up, owner decision 2026-10-19); marker không kèm signal thì turn xử lý bình thường

**Given** một explicit signal mà các version khác nhau ở điểm được hỏi và signal mơ hồ
**When** pipeline resolve version
**Then** pipeline emit terminal `clarify{question_vi}`, không emit Claim và không set `answer_status`; stream grammar test chấp nhận `clarify` là terminal event và không `error` nào theo sau; cơ chế so sánh "khác nhau ở điểm được hỏi" và phán đoán "signal mơ hồ" được chốt trong phase-start design note vì FR-18 chỉ ràng buộc rule quan sát được

**Given** clarification turn trong UI
**When** turn render
**Then** đó là một neutral assistant text turn với `question_vi` của backend, không trust label, không Citation, không status line và không Answer Status; turn được lưu với `answer_status=null`, không bao giờ bị chạy lại, focus ở lại composer, và câu trả lời của user được gửi như một turn mới (UX-DR23)

**Given** các version đồng ý ở điểm được hỏi
**When** signal mơ hồ
**Then** không `clarify` nào được emit; answer tiếp tục dưới version khớp

**Given** một Document `not_yet_in_force` tại `question_date`
**When** Document được cite
**Then** Document không bao giờ được present như current; Citation mang `version_note` với `kind=not_yet_in_force` và `effective_date`, dùng registry title/body riêng (không dùng lại expired title); provision hiện hành được ưu tiên khi có; cơ chế ưu tiên (admit current version như extra id, rerank preference, hay post-retrieval selection) được chốt ở phase start; khi không có provision hiện hành, Document `not_yet_in_force` được cite kèm note

**Given** source viewer
**When** một Citation expired hoặc `not_yet_in_force` được mở
**Then** Article vẫn mở được, badge hiện "Hết hiệu lực" hoặc "Chưa có hiệu lực" tương ứng; badge là current-status view tại hôm nay ICT (owner 2026-10-22), không phải status tại `question_date`; badge đã ship ở Story 3.12 nên story này chỉ assert trạng thái `not_yet_in_force` render qua cùng badge hiện trạng, không thêm component mới

**Given** các item stratum `version` trong `work/questions/eval_v2/dev.json`
**When** signal path được evaluate ở `stop_after=retrieve` trên preset không rewrite (V3)
**Then** signal detection chấm được mà không gọi LLM; matched id và signal được log; retrieved list chứa extra allowed id; detection precision/recall đối chiếu gold matched id và false-positive rate được báo; không Test item nào bị đọc

**Given** SM-6 check
**When** một repealed hoặc `not_yet_in_force` Document được cite mà không có Version Note
**Then** SM-6 count ghi nhận một lỗi; khi note có mặt và khớp stored date, Citation không bị đếm là lỗi SM-6 (FR-18 exception); script SM-6 của Story 4.2 được mở rộng trong cùng PR và Story 4.2 notes được cập nhật; `depends_on_text_signal` key fact mang Version Note fact

**Given** `pipeline_log`
**When** một turn đi qua explicit-signal path được ghi
**Then** row có thêm cột nullable `version_signal` (jsonb) mang `{kind: explicit|event_date, event_date?, range?, law_ids[], ambiguous, matched, source_span?}`; migration chạy trước deploy; exact-columns AC của Story 3.9 được cập nhật trong cùng PR; serialization fixture pin shape và id types

**Given** một signal không match Document nào trong corpus
**When** pipeline resolve
**Then** không extra id và không Version Note nào được tạo; normal window áp dụng; answer refuse hoặc gap với đúng câu "Không tìm thấy quy định trong các văn bản đã tra cứu", và không Citation nào trỏ tới Document ngoài window

**Story notes:** Đây là pre-cut #3 restoration, đồng thời là substrate cho event-date inference ở Story 5.6. Detector rule là `[ASSUMPTION]` owner-approved 2026-10-22; Version Note string là `[ASSUMPTION]` và UX-DR14 yêu cầu lock trước khi story bắt đầu. `current_law` marker là một bổ sung vào product request; tên chính xác và shape chốt ở phase start; đây là request field chứ không phải UI-only state, citizen gửi được và được log. Shape trả về, multi-match và ambiguity rule nằm ở AC detector; cơ chế so sánh version ở điểm được hỏi và phán đoán signal mơ hồ là phase-start design note vì FR-18 chỉ ràng buộc rule quan sát được. Source-viewer badge là current-status view; old-answer date line và replay UI vẫn là pre-cut #5 và không được xây ở đây. Explicit signal giữ rule-based, LLM-free. `version_signal` được thêm vào `pipeline_log` như một cột nullable jsonb mới; migration chạy trước deploy; exact-columns AC của Story 3.9 được cập nhật trong cùng PR. Cơ chế ưu tiên provision hiện hành cho `not_yet_in_force` là phase-start decision theo `[ASSUMPTION: citation behavior]` của FR-18. Quy tắc một note cho mỗi law là `[ASSUMPTION]` cần sync UX-DR15.

### Story 5.6: Event-Date Version Inference (FR-18 Thesis Extension)

As a **Developer**,
I want infer law version in force tại một past event được mô tả trong question (ví dụ "trước khi luật mới có hiệu lực") và trả lời bằng version đó kèm Version Note,
So that tình huống có ngày của citizen được xét dưới law đã điều chỉnh nó, và current law được offer như follow-up.

**FRs:** FR-18 (event-date extension; thesis phase), FR-4, FR-17, FR-23a (privacy review), FR-37 (question date), FR-36 (gold format cho probe set), FR-29 (Test protection) · **NFRs:** NFR-6 · **UX-DRs:** UX-DR15 (Version Note), UX-DR23 (clarify turn) · **Estimate:** ~4 days (±50%) · **Slip:** không cắt (thesis scope) · **Depends on:** Stories 5.5, 5.2, 5.1, 3.4, 2.5, 1.2

**Acceptance Criteria:**

**Given** `detect_event_date_signal(question, history, documents, question_date)` trong `api/rag/effective.py`
**When** unit test chạy
**Then** explicit date ("tháng 3/2021", "năm 2019"), boundary phrase ("trước khi Luật Đất đai 2024 có hiệu lực") và personal-event date ("tôi cưới năm 2000") được nhận là event-date signal; method (LLM structured output, rules, hoặc hybrid) chốt ở phase start; function pure và unit-testable; mọi LLM access đi qua injected port; hàm trả `{event_date?, range?, law_ids[], source_span, ambiguous}`; month hoặc year resolve thành date range

**Given** explicit-signal detector của Story 5.5
**When** event-date detector chạy
**Then** hai detector tách biệt: personal-event year không phải explicit signal nhưng là event-date signal; event-date path không bao giờ làm yếu explicit-signal rule

**Given** phrase "trước khi luật mới có hiệu lực" và một named successor trong corpus
**When** event date được resolve
**Then** ngày là `successor.effective_date` trừ 1 ngày; `predecessor.expiry_date` phải bằng đúng ngày đó; nếu hai giá trị lệch nhau, log `date_mismatch` và không infer; applicable Document là Document in force ngày đó; nếu successor không có trong corpus hoặc thiếu `effective_date`, không event date nào được infer và fallback được log

**Given** một event date và candidate Documents
**When** `build_filter` chạy
**Then** chỉ (các) Document khớp signal — predecessor được `replaced_by`/law name của successor chỉ ra, hoặc, khi question nêu tên law, version của law đó in force tại event date — được thêm làm extra allowed id; một Document chỉ đơn thuần in force tại event date không được admit; mọi Document khác vẫn chịu `question_date` window; nếu nhiều Document khớp, tất cả matched version được admit và log; nếu law name mơ hồ, không admit và log `ambiguous_signal` (kèm FR-18 clarify nếu các version khác nhau ở điểm được hỏi); manifest `role` column không bao giờ được đọc cho bất kỳ quyết định nào

**Given** một event-date candidate không in force tại `question_date`
**When** Citation được build
**Then** Citation mang Version Note với payload và string của Story 5.5; khi candidate vẫn in force, không note nào được tạo

**Given** `question_date`
**When** event-date path chạy
**Then** `question_date` vẫn là currency date, `question_date_source` không đổi, và date window cho mọi Document khác không đổi; event date không bao giờ thay đổi cái gì là current

**Given** một event date future so với `question_date`
**When** signal được resolve
**Then** nó không phải event-date signal và không filter hay note nào đổi; `event_date <= question_date` được phép (equality inclusive), `event_date > question_date` không phải signal

**Given** một event date mà không Document nào trong corpus in force (trước coverage hoặc trong gap)
**When** pipeline trả lời
**Then** pipeline refuse hoặc gap với đúng câu "Không tìm thấy quy định trong các văn bản đã tra cứu", và không Citation nào được hiển thị

**Given** một range span qua version boundary và các version khác nhau ở điểm được hỏi
**When** signal mơ hồ
**Then** pipeline emit `clarify` theo cùng FR-18 rule của Story 5.5; khi các version đồng ý ở điểm được hỏi, không clarify nào được emit và answer tiếp tục với version in force cho period liên quan, với lựa chọn được log; nếu một version in force suốt range thì dùng version đó

**Given** cả explicit signal và event date
**When** version được resolve
**Then** explicit signal thắng, event-date inference bị bỏ qua, và cả hai được ghi; nếu explicit signal mơ hồ và các version khác nhau, `clarify` vẫn khả dụng

**Given** V4 rewrite output và history
**When** event-date detector chạy
**Then** detector đọc rewritten standalone query cùng history, không bao giờ đọc assistant answer content; message `clarify` trước đó được dùng; input được đặt trong quoted data block; fixture assert instruction text chỉ nằm trong data block và `event_date` do rules-based method trả về không đổi; với LLM method, fake port trả kết quả scripted và payload assertion tương ứng

**Given** `features.event_date` (tên chốt ở phase start)
**When** config load và conformance chạy
**Then** field là `false` trong mọi preset Project 3, `true` trong `V6_v4` và mọi thesis preset được chọn cho evaluation; `V4` vẫn rewrite-only trừ khi owner quyết định khác; exact RungConfig field-set test được cập nhật; field được `config_hash` cover; thay đổi này là AD-1 sync với owner approval ở phase start

**Given** một Document thiếu hoặc có `expiry_date`/`replaced_by` không đầy đủ
**When** event date phụ thuộc vào nó
**Then** không inference nào được thực hiện, không note nào được tạo, normal window áp dụng, và `date_data_incomplete` được log; không `event_date` nào được trả về

**Given** self-written event-date probe set (target ~10–20 item, chốt ở phase start)
**When** set được freeze
**Then** mỗi item mang event date, gold version, flag `depends_on_event_date` (tên chốt ở phase start) và rationale; set theo cùng quy trình self-written, duplicate check, review terminal status và owner sign-off của Story 5.3; `verify_dates.py` được mở rộng để check gold in force tại event date và `event_date <= question_date`; frozen `eval_v2` file không bị chạm

**Given** evaluation của probe set
**When** được báo
**Then** correct-version selection (ít nhất một Citation có Document khớp gold version), sự hiện diện của Version Note và detection accuracy (inferred event date so với gold event date) được báo riêng, descriptive trên Dev only, kèm rewrite/fallback state; không Test item nào bị đọc

**Given** event-date feature
**When** thesis report được viết
**Then** feature được gắn nhãn là thesis feature, không phải ladder rung mới, và accuracy trên probe set cùng version stratum được mô tả kèm hạn chế

**Given** Version Note và current-law action
**When** một event-date answer mang note
**Then** string của Story 5.5, date dd/mm/yyyy và action `current_law` áp dụng không đổi, và successor chỉ lấy từ `documents.title_vi`

**Given** FR-23a data notice
**When** event date được xử lý
**Then** không loại data mới nào ngoài question và stored conversation được đưa vào; field mới được lưu chỉ là event date, matched law id và signal dẫn xuất trong `pipeline_log`; một privacy review bằng văn bản đối chiếu FR-23a được owner sign off và ghi rằng các field này dẫn xuất từ question và đã được notice hiện có bao phủ

**Given** corpus snapshot
**When** story bắt đầu
**Then** corpus version được chốt ở phase start và không Epic 5 story nào sửa corpus content; gold của probe set được đối chiếu fulltext cache, không bao giờ từ memory

**Story notes:** Event-date inference là FR-18 extension được defer rõ ràng ở Project 3 (PRD FR-18/§9.2). Method là phase-start decision vì câu "rule-based" của AD-18 chỉ áp dụng cho explicit signal của Project 3; Deferred list của ARCHITECTURE-SPINE được cập nhật với owner approval ở phase start để ghi event-date inference. `features.event_date` giữ preset Project 3 không đổi và làm thesis product tường minh; feature không phải rung mới; AD-1 sync với owner approval. Candidate scoping chỉ admit Document khớp signal, không admit mọi Document in force tại event date. Thứ tự ưu tiên date dùng `successor.effective_date - 1` và kiểm tra bằng nhau với `predecessor.expiry_date`; lệch nhau được log `date_mismatch`. Probe set là Dev-only và descriptive; thesis Test experiment vẫn thuộc Epic 6. `version_signal` log dùng cột và shape của Story 5.5 với `kind=event_date`; migration và exact-columns AC của Story 3.9 đã được cập nhật ở Story 5.5. Detection accuracy được báo tách khỏi correct-version selection.

### Story 5.7: Cross-law Cross-references (Optional)

As a **Developer**,
I want one-hop xref stage follow một reference sang law khác trong corpus, có cap và log,
So that một comparison hoặc exception question có thể hiện provision được tham chiếu, nếu optional arm được làm.

**FRs:** FR-13 (optional cross-law extension; same-Document stage bị pre-cut #4), FR-12 (retrieval), FR-4 (version) · **NFRs:** — · **UX-DRs:** — · **Estimate:** ~3 days (±50%) · **Slip:** optional — chỉ làm sau core thesis story và evaluation; cắt đầu tiên (cùng 5.8) · **Depends on:** Stories 3.4, 3.9, 3.6, 4.1, 4.2 (và same-Document xref stage được khôi phục)

**Acceptance Criteria:**

**Given** same-Document `xref` stage (FR-13, pre-cut #4)
**When** optional arm bắt đầu
**Then** same-Document one-hop stage được khôi phục và đọc flag `features.xref` hiện có; flag này đã là `true` từ V3 trở đi (AD-1, Story 3.2) và cho tới story này không stage nào đọc nó (Story 3.4 note); phần được khôi phục là stage implementation, không phải flag; nếu owner không khôi phục stage, story này không bắt đầu

**Given** một retrieved Article nêu "Điều X của Luật Y", "Điều X Luật Y" hoặc "khoản Y Điều X của Luật Z" (pattern chốt ở phase start)
**When** xref stage chạy
**Then** stage resolve law theo manifest name hoặc document number; nếu referenced Article có trong corpus và in force tại `question_date` (hoặc được admit bởi explicit/event-date signal), stage thêm Article đó vào rerank candidate pool với xref provenance, sau `hydrate` và trước `rerank`, dedupe theo chunk id; referenced law phải qua domain filter và question-date window/signal; nếu reference nêu một năm, version của năm đó được dùng

**Given** xref expansion
**When** chạy
**Then** expansion tôn trọng `xref_cap`, thực hiện đúng một hop và không bao giờ đệ quy follow xref tìm thấy trong Article được expand

**Given** một referenced law không có trong corpus, không in force, hoặc law name mơ hồ
**When** xref stage chạy
**Then** không Article nào được thêm, reason được log, không gap nào được tạo và answer tiếp tục với các Document đang có

**Given** một version signal đã admit old law
**When** cross-law reference trỏ tới law đó
**Then** referenced Article đến từ cùng version và Version Note vẫn nằm trên Citation

**Given** `pipeline_log` và `debug=true`
**When** xref stage chạy
**Then** log ghi `from_chunk`, `to_chunk`, `via`, `reason` (found/not_found/out_of_corpus/not_in_force) và stage timing trong một cột nullable `xref` (jsonb) mới; migration chạy trước deploy; exact-columns AC của Story 3.9 được cập nhật

**Given** compare/exception Dev item
**When** optional arm được evaluate
**Then** retrieval và answer metric được so sánh có và không có arm; primary metric được pre-declare ở phase start; arm chỉ được ship nếu paired 95% CI của primary metric loại trừ 0 với point estimate dương; nếu arm không giúp hoặc gây hại, arm không được ship và report nêu rõ; "không có arm" là core run của Story 5.4 (stage vắng mặt)

**Given** `prod`
**When** arm không được ship
**Then** cross-law extension vẫn unimplemented, `prod` và mọi preset row không đổi; `features.xref` vẫn là `true` từ V3 nhưng không có stage nào đọc nó; khi arm được ship, owner decision được ghi

**Given** one-hop assumption và cap
**When** story đóng
**Then** không multi-hop behavior, không Test-side run và không frozen-artifact change nào được đưa vào

**Story notes:** Story này là optional, theo Epic List và PRD §9.2. Addendum kỳ vọng FR-13 chủ yếu có ý nghĩa ở comparison và exception question. Pre-cut #4 base nghĩa là same-Document stage phải được khôi phục trước; việc khôi phục đó là một phần của optional arm này, không phải core Epic 5 story. `features.xref` đã `true` từ V3 theo AD-1; pre-cut chỉ để lại flag không có consumer, nên không cần thêm flag mới — cross-law extension được gate bởi quyết định ship của arm. Rủi ro là reference sai; mọi expansion được log và audit được. Nếu arm không được làm, Story 5.8 không thể bắt đầu vì không có xref chunk để enrich.

### Story 5.8: Contextual Retrieval for Cross-referencing Chunks (Optional, Gated)

As a **Developer**,
I want một error-analysis gate và, chỉ khi gate pass, context-enriched retrieval cho xref chunk,
So that missing context chỉ được sửa ở nơi V3 thật sự fail vì lý do đó, với wrong-context risk được audit.

**FRs:** PRD §9.2 optional; addendum §C; FR-12 (retrieval) · **NFRs:** — · **UX-DRs:** — · **Estimate:** ~3 days (±50%) · **Slip:** optional — gated bởi V3 error analysis; cắt cùng 5.7 (không start nếu 5.7 bị cắt) · **Depends on:** Story 5.7, Story 4.2 (V3 error analysis)

**Acceptance Criteria:**

**Given** V3 error analysis trên compare/exception/version Dev item
**When** gate được evaluate
**Then** một report bằng văn bản dưới `work/reports/` gắn nhãn các error do missing context; report ghi N error được gắn nhãn, labeling protocol (AI judge kèm Vượng spot check), decision rule và threshold pre-registered trước mọi implementation; gate pass hoặc fail được nêu tường minh

**Given** gate fail
**When** story được xem xét
**Then** không implementation nào được làm và report ghi arm không được làm

**Given** gate pass
**When** arm được build
**Then** contextual summary chỉ được generate cho Cross-referencing Chunk, tức chunk chứa reference do xref stage phát hiện (`from_chunk`), không phải Article được tham chiếu (`to_chunk`); method và việc chạy ở index build hay retrieval được chốt ở phase start

**Given** index-time method
**When** arm được build
**Then** arm chỉ build một experiment collection (tên chốt ở phase start), không bao giờ sửa live collection, và rebuild theo `scripts/rebuild_index.py --layout <experiment-layout>` với layout name chốt ở phase start; chỉ một experiment collection tồn tại tại một thời điểm (NFR-4)

**Given** generated context
**When** answer được compose
**Then** Article text, Citation và Version Note không đổi; source viewer hiển thị text gốc; generated context được lưu riêng

**Given** một sample generated context (size chốt ở phase start)
**When** sample được audit
**Then** mỗi sample được check cho wrong version hoặc wrong referenced Article; audit fail nếu có bất kỳ wrong version hay wrong referenced Article nào trong sample; khi fail, arm bị bỏ và report nêu rõ

**Given** evaluation
**When** arm được so sánh
**Then** evaluation Dev-only và paired với cùng arm không có contextual retrieval; arm chỉ được ship nếu paired 95% CI của primary metric loại trừ 0 với point estimate dương; nếu không có win, arm không được ship và không Test item nào bị đọc

**Given** `prod`
**When** arm không được ship
**Then** live index và preset `prod` không đổi; ship cần một owner decision riêng sau evaluation

**Given** cost và latency
**When** arm chạy
**Then** extra generation và retrieval cost được đo và ghi, và stage-cache behavior được đo như hit/miss cùng usage của generated context, có cache on và off

**Given** Story 5.7 không được làm
**When** story này được xem xét
**Then** story không bắt đầu, vì không có Cross-referencing Chunk để enrich

**Story notes:** Addendum §C là điều kiện chi phối: contextual retrieval chỉ được dùng nếu error analysis sau V3 cho thấy Chunk thiếu context, và sau đó chỉ trên Cross-referencing Chunk. Rủi ro đã biết là LLM viết sai context, ví dụ wrong version hoặc wrong referenced Article; audit mỗi khi technique được dùng. Arm là optional, Dev-only và không bao giờ trên Test set. Nếu bị bỏ, report ghi gate và audit result. Estimate ~3 days; gate có thể dừng story sớm.

**Coverage:** §9.2-V4 → 5.1/5.2/5.4 · §9.2-dates → 5.6 · FR-18 (explicit path + event-date extension) → 5.5/5.6 · FR-19 → 5.1/5.2/5.3/5.4 · FR-20 → 5.2 · FR-11 → 5.1 · FR-24 → 5.1 · FR-37 → 5.1/5.5/5.6 · FR-4 → 5.5/5.6/5.7 · FR-14 → 5.5 · FR-17 → 5.5/5.6 · FR-23a → 5.6 · FR-30 → 5.3 · FR-36 → 5.3/5.6 · FR-33 → 5.3/5.4 · FR-29 → 5.3/5.4/5.6 · FR-27 → 5.4 · FR-28 → 5.4 · FR-34 → 5.4 · FR-35 → 5.4 · FR-13 (optional) → 5.7 · FR-12 → 5.7/5.8 · addendum §C (optional) → 5.8 · NFR-1 → 5.2 · NFR-2 → 5.1/5.4 · NFR-5 → 5.4 · NFR-6 → 5.1/5.6 · UX-DR3 (version-note component) → 5.5 · UX-DR14 → 5.5 · UX-DR15 → 5.5/5.6 · UX-DR23 → 5.2/5.5/5.6 · `new_everyday_followup` → 5.3/5.4 · `V4`/`V5a_v4`/`V6_v4` → 5.1/5.2/5.4

**Depends on:** 5.1 → 3.9, 3.2, 3.1, 3.6, 4.3 · 5.2 → 5.1, 3.13, 3.9, 1.7 · 5.3 → 1.2, 3.1 · 5.4 → 5.1, 5.2, 5.3, 4.1, 4.2, 4.3, 4.5 · 5.5 → 3.4, 3.8, 3.9, 3.11, 3.12, 2.5, 4.2 · 5.6 → 5.5, 5.2, 5.1, 3.4, 2.5, 1.2 · 5.7 (optional) → 3.4, 3.9, 3.6, 4.1, 4.2 · 5.8 (optional) → 5.7, 4.2

## Epic 6: Generality Evidence & Final Experiment (thesis phase)

Luận văn chứng minh phương pháp tổng quát hóa ra ngoài luật: corpus v2 bổ sung quy chế đào tạo đại học, với bảng biểu được xử lý bằng vision LLM ở ingest (mục bị defer từ Project 3); thí nghiệm Test riêng của giai đoạn thesis chạy trên corpus v2 với retrieval trên toàn bộ question pool (gồm Test side của `eval_v2`, retrieval-only — quyết định owner 2026-10-21) và LLM trên Test side của các thesis set đã đăng ký; chấm (AI judge, Vượng hiệu chuẩn) mở rộng lên 100+ câu trả lời; và khoảng 5 người dân kiểm tra mức hiểu Trust Summary. Các optional arm (outsider challenge set, offline Vietnamese reranker, GraphRAG/agentic RAG) chỉ làm nếu còn thời gian.

*Giai đoạn thesis — rough; xác nhận lại khi gần đến giai đoạn.* Các story này cố ý ít đặc tả hơn Epic 1–4, theo cùng lý do đã ghi ở Epic 5: table handling bằng vision LLM, V4 internals và event-date inference nằm trong Deferred list của ARCHITECTURE-SPINE; corpus v2, bộ quy chế, set generality và thesis Test pool chưa tồn tại. Mỗi story chốt observable behavior, seam và kỷ luật freeze/report, rồi defer model, prompt text, detector method, table serialization, exact names, sample sizes và thresholds sang phase-start decision note; tên nào xuất hiện dưới đây là placeholder cần xác nhận ở phase start.

**Pre-cut context (binding):** Project 3 chỉ đo baseline `probe_table` và defer table handling bằng vision LLM (FR-36, PRD §9.2); AI judge chấm mẫu ≈400 Claim, Vượng chấm hiệu chuẩn 50–100 Claim, và Test run xác nhận chạy đúng một lần trên corpus v1 (FR-28, FR-29); comprehension check và generality check nằm ngoài Project 3. Epic 6 làm các mục này trên hạ tầng đã ship ở Epic 2–4 và các set thesis của Epic 5; không xây lại ingest, harness hay UI. Corpus v2 là một version mới, build và freeze riêng; thesis Test experiment là một experiment riêng, không phải lần chạy lại của Project 3.

**Test-read rule (binding):** Không story Epic 6 nào copy, tune trên, hoặc chạy lại `eval_v2` Test split; read-only duplicate/leakage check trên `master.json` theo FR-30 là bắt buộc và được phép, và author/reviewer của một set thesis được đọc Test item của chính set đó trong lúc author/review, nhưng không được copy Test text vào set mới. Runner của thesis experiment chỉ đọc các entry frozen đã đăng ký trong thesis set registry (mỗi entry ghi `question_set`, freeze hash, `retrieval_side`, `llm_side`). Registry gồm các thesis set của Epic 5/6 cộng entry `eval_v2_thesis` (owner decision 2026-10-21) với `retrieval_side=test`, `llm_side=none` — retrieval-only trên Test side của `eval_v2`, không LLM, không answer; FR-29, PRD §9.2, compass và `AGENTS.md` đã được sửa trong cùng thay đổi; row thesis dùng `question_set='eval_v2_thesis'` để không đụng row Project 3 `question_set IS NULL`. Mọi frozen `eval_v2` file byte-identical. Mỗi set thesis có freeze riêng. Không story Epic 6 nào phụ thuộc một story sau trong cùng epic; optional story không bao giờ là dependency của story bắt buộc.

**FRs covered:** PRD §9.2 (table handling bằng vision LLM; grading 100+; thesis Test experiment trên corpus v2; comprehension check của Trust Summary; generality check trên quy chế đào tạo đại học với ≈20 câu hỏi tự viết); mở rộng FR-28 (100+) và FR-29 (experiment riêng); FR-39 (scope riêng cho thesis Test experiment); optional: challenge set của người ngoài, offline Vietnamese reranker, GraphRAG/agentic RAG.

### Story 6.1: Corpus v2 & Vision-LLM Table Handling at Ingest

As a **Developer**,
I want ingest xử lý trang bảng bằng vision LLM và freeze một corpus v2 gồm 49 tài liệu pháp lý cộng bộ quy chế đào tạo đại học,
So that bảng trong quy chế được giữ đúng cấu trúc khi trả lời, và thí nghiệm thesis có một corpus version bất biến, tái lập được.

**FRs:** FR-1, FR-2, FR-3, FR-6, FR-32, FR-36 (`table` type) · **NFRs:** NFR-4, NFR-5, NFR-6, NFR-8 · **UX-DRs:** UX-DR11 · **Estimate:** ~8 days (±50%) · **Slip:** không cắt (corpus v2 là prerequisite của 6.2/6.3); ablation là bằng chứng hỗ trợ, không chặn 6.2/6.3 · **Depends on:** Stories 2.3a, 2.3b, 2.4, 2.5, 2.6a, 2.6b, 2.7, 2.8, 2.9a, 2.9b, 3.1

**Acceptance Criteria:**

**Given** bộ PDF quy chế đào tạo đại học do owner cung cấp (quy chế đào tạo và sổ tay sinh viên; số file, tên file và domain tag chốt ở phase start)
**When** pre-check chạy
**Then** mỗi PDF có text layer trên ≥90% trang không trống, ≤50 MB, không giới hạn số trang, và `api/rag/ingest/article_index.py` (module đã promote từ `article_pages.py` theo AD-14, chạy qua `parse.py`) parse được cấu trúc Chương/Điều; phase start check trước ingest rằng mỗi file hoặc có cấu trúc Chương/Điều hoặc đi theo section-based fallback (nếu owner chấp thuận), và file không tạo được Article-level gold bị loại trước ingest; PDF không đạt bị từ chối với thông báo FR-6 hiện có và không để lại Document, file, Chunk hay point nào; PDF scan không được chấp nhận (ngoài scope, không OCR)

**Given** một PDF quy chế hợp lệ
**When** ingest chạy qua `POST /v1/documents` hoặc seed script
**Then** metadata bắt buộc được lưu; `law_id` là số hiệu văn bản của trường và unique among live Documents; `doc_type` dùng giá trị hiện có `other` (không thêm enum); `domain` dùng `giao_duc` hoặc tag chốt ở phase start; `succeeds_law_id` là null; `work/corpus/manifest.csv` không bị sửa; membership của v2 nằm trong `work/corpus/v2_members.csv` (tên placeholder) với schema `doc_id`, `law_id`, `title_vi`, `domain`, `doc_type`, `issued_date`, `effective_date`, `expiry_date`, `replaced_by`, `succeeds_law_id`, `source_file`; file chứa đúng 49 cặp `doc_id`/`law_id` pháp lý hiện có cộng danh sách file quy chế đã khai báo, và `verify_dates.py --manifest work/corpus/v2_members.csv` chạy được trên đó

**Given** một trang PDF
**When** detector trang bảng chạy (method chốt ở phase start; candidate `page.find_tables()` của PyMuPDF)
**Then** chỉ trang được đánh dấu là trang bảng mới gọi vision LLM; fixture trang không có bảng ghi 0 vision call; fixture một trang bảng ghi đúng 1 extraction call thành công (một retry sau lỗi schema/transport là call riêng và được đếm trong per-page record); detector version được ghi vào `ingest_jobs.detail` dưới dạng top-level object `{detector_version, pages:[...]}`

**Given** một trang bảng được phát hiện
**When** stage `parse` chạy
**Then** trang được gửi tới port `VisionLLM` mới trong `api/adapters/`, model khai báo trong `models.yaml`, prompt `table_extract.md` có version header; output qua `call_structured()` với Pydantic và một retry; output giữ header row và cell values, được serialize deterministic (separator và escaping chốt ở phase start), không chứa marker `=====PAGE n=====`; text bảng nằm trong Article text và Article span vẫn lấy từ `article_index`

**Given** một lần ingest lại hoặc retry sau lỗi
**When** stage `parse` chạy lại
**Then** text bảng cuối cùng được lưu trong Chunk text, không sinh Chunk trùng (FR-1), và rebuild từ Supabase dùng Chunk đã lưu nên không gọi vision lần nào; `documents.table_pages` và `documents.table_pages_fallback` được tính lại từ per-page record cuối (idempotent, không cộng dồn); trang fallback được thử lại khi re-ingest; table extraction config (model id, prompt hash, detector version, serialization version) nằm trong chunking config hash nên đổi bất kỳ thành phần nào cũng đổi corpus fingerprint

**Given** vision port fail (timeout, quota, parse failure hoặc output không qua schema)
**When** trang bảng được xử lý
**Then** trang fallback về text-layer baseline, `fallback=true`, lý do được ghi trong `ingest_jobs.detail`, Document vẫn `ready`, không trang nào bị mất, `documents.table_pages_fallback` được tính lại, Chunk payload mang `table_fallback=true` cho trang fallback để answer dùng baseline text được đánh dấu, và report ghi aggregate fallback rate; nếu aggregate vượt ngưỡng pre-registered, report nêu rõ table claim không được chứng minh

**Given** `documents` và `ingest_jobs`
**When** migration chạy
**Then** `documents` có thêm hai cột nullable `table_pages` và `table_pages_fallback` (int); `ingest_jobs.detail` jsonb mang per-page record `{page, model_id, prompt_hash, tokens, fallback, reason, detector_version}` (không thêm cột mới); migration chạy trước deploy; row của `GET /v1/documents` (Story 2.6b) mang thêm hai count (field names chốt ở phase start); `api/rag/contracts.py`, `scripts/export_openapi.py` sinh lại `api/openapi.json`, `gen:types` sinh lại `web/lib/api-types.ts` (Story 2.6a), và exact-columns/contract test của Story 2.6a/2.6b được cập nhật trong cùng PR; `DocumentSummary` chỉ là placeholder phase-start cho row này, không phải type đã định nghĩa

**Given** Documents table (UX-DR11)
**When** một Document có table pages
**Then** row hiển thị count bảng và count fallback (copy chốt ở phase start, không thêm màu hay alert mới); Document không có table page không hiển thị dòng metadata "Bảng: n" và vẫn giữ Document row; zero-table component test chạy; thay đổi là UX-DR11 extension được owner approve ở phase start và không đổi layout khác

**Given** pre-flight audit trên bộ quy chế và trên 49 tài liệu pháp lý
**When** audit chạy trước freeze
**Then** một sample trang (hoặc toàn bộ nếu bộ nhỏ, sample size chốt ở phase start) của cả hai bộ được đếm tay số trang bảng và so với detector; recall/precision được ghi; detector chạy trên 386 trang bảng thuộc 29 trong 49 tài liệu pháp lý nên legal sample là bắt buộc; nếu dưới ngưỡng pre-registered, detector được điều chỉnh trước freeze; kết quả nằm trong `work/reports/`

**Given** post-ingest audit
**When** một sample cell của trang bảng được đối chiếu với ảnh/text gốc
**Then** sample là header row cộng numeric cells của mỗi trang bảng được phát hiện (hoặc sample pre-declared nếu bộ lớn); mọi mismatch được ghi; disposition deterministic: re-process một lần, nếu vẫn sai thì đánh dấu fallback và ghi owner review; audit report nêu pass/fail theo tiêu chí pre-registered, không có ngưỡng "pass" im lặng; corrupted-cell fixture chạy

**Given** bộ quy chế đã ingest
**When** source export được ghi
**Then** `work/data/fulltext_cache_v2/<file>.txt` được sinh từ đúng parse output (gồm table serialization), NFC, không có page marker; so sánh non-table text với `work/data/fulltext_cache` dùng định nghĩa cố định: concatenate các trang có zero detected table, NFC, cùng header/footer removal, hoặc full export với table-page union bị loại và ghi rõ; expected hash fixture được commit và test lặp lại được; export là nguồn cho gold quote của Story 6.2

**Given** build corpus v2
**When** seed/build chạy
**Then** 49 tài liệu pháp lý là đúng 49 Document row hiện có (cùng `doc_id`/`law_id`, không tạo Document pháp lý mới) và được rebuild/re-chunk tại chỗ theo đúng một chunking config v2; bộ quy chế được tạo qua `POST /v1/documents` hoặc seed, dedupe theo `law_id`, không tạo Document trùng; FR-1 không sinh Chunk trùng cho bất kỳ Document nào; build chạy `scripts/seed_corpus.py --members work/corpus/v2_members.csv` (AD-11; `--members` là flag mới chốt ở phase start) để mọi layout cần dùng được build cho mọi member, vì `POST /v1/documents` chỉ build layout production `article_bc`; build một layout tại một thời điểm, snapshot rồi drop trước layout kế tiếp (NFR-4), với point-count assertion cho từng layout; collection là AD-9 `corpus_v2__{layout}__{tokenizer}` (tên version placeholder); corpus v1 collection và snapshot không bị mutate; dry-run cost estimate (vision calls, token embed) được ghi trước build

**Given** freeze corpus v2
**When** `scripts/freeze_corpus.py corpus_v2 --members work/corpus/v2_members.csv` chạy (script theo Story 2.9a/2.9b, chưa có trong repo; `--members` là extension của story này)
**Then** script kiểm mọi member ready, không có live Document ngoài danh sách, repo sạch, quiet window; tên đúng regex; `corpus_version_docs` có đúng số member và composition check đòi đúng 49 cặp `doc_id`/`law_id` pháp lý cộng danh sách quy chế đã khai báo, fail nếu thiếu, thừa hoặc trùng member, và ghi expected-composition hash vào manifest; fingerprint là SHA-256 trên canonical JSON của sorted `(doc_id, content_hash, metadata)` với metadata đúng danh sách `law_id`, `title_vi`, `domain`, `doc_type`, `issued_date`, `effective_date`, `expiry_date`, `replaced_by`, `succeeds_law_id`, cộng chunking config hash (AD-10); table extraction config nằm trong chunking config hash; snapshot/restore theo Story 2.9b; `corpus_versions` có một row mỗi `(name, layout, tokenizer)` với snapshot path và checksum; `freeze_manifest.json` pin member list, `corpus/manifest.csv`, timestamp và script hash; không có `--members` thì default vẫn là đúng 49 tài liệu pháp lý; hash test chứng minh frozen `eval_v2` file byte-identical; mọi thay đổi vision config sau freeze tạo version mới (`corpus_v2a`) với fingerprint/snapshot mới và buộc re-freeze các thesis set trước Story 6.3

**Given** baseline `probe_table` và vision arm
**When** table ablation chạy
**Then** baseline collection là 49 tài liệu pháp lý parse với detector disabled nhưng cùng chunking config v2; vision collection là cùng 49 tài liệu và cùng config, chỉ table text khác; build command, layout, tokenizer và fingerprint của hai collection được ghi; diff giữa hai collection chỉ ở table-page text; cả hai chạy trên đúng 5 item `table` phía Dev của `eval_v2` (không đọc 10 item Test), trong hai collection tạm chỉ chứa 49 tài liệu pháp lý, tuần tự, mỗi collection bị drop trước khi collection kế tiếp được tạo; cùng retrieval config và candidate pool; paired per item; report hit@5 article-mode và key-fact match, descriptive với n=5, không p-value; cell-level audit cho các trang bảng mà item dùng; report nêu rõ đây là bằng chứng hỗ trợ

**Given** kết thúc Story 6.1
**When** report được viết
**Then** report nằm dưới `work/reports/`, gồm chi phí vision/embed, audit detector và cell, kết quả ablation, corpus v2 freeze provenance (`fingerprint`, `snapshot_sha256`, `freeze_manifest_sha256`), và limitations; không Test item nào bị đọc

**Story notes:** Vision handling là mục bị defer ở Project 3 (FR-36, PRD §9.2); story này không thêm feature flag vào `RungConfig` vì table handling là hành vi ingest, không phải một feature của ladder. Các planning-doc sync cần owner approval ở phase start: AD-10 (fingerprint của v2 gồm table extraction config; freeze manifest của v2 pin member list) và data-model extension của `documents`. `scripts/freeze_corpus.py` là script planned của Story 2.9a/2.9b theo AD-10, chưa có trong repo; story này thêm planned `--members` và composition check, giữ nguyên default behavior trên corpus v1, và chứng minh bằng hash test rằng frozen `eval_v2` file không bị chạm. Bộ quy chế không vào `work/corpus/manifest.csv` (manifest pháp lý 49 dòng là frozen artifact); membership v2 nằm ở file riêng. Corpus v2 rebuild đúng 49 Document row hiện có, không tạo Document pháp lý mới; một chunking config hash áp dụng cho toàn bộ member và corpus v2 rebuildable; chi phí được ước tính trước. Manifest hiện có 386 trang bảng thuộc 29 trong 49 tài liệu pháp lý; vision call chỉ chạy trên trang được detector đánh dấu, không chạy trên mọi trang. Nếu vision port hoặc detector slip, corpus v2 freeze vẫn là must; ablation có thể lùi trong cùng story và không chặn 6.2/6.3.

### Story 6.2: University Generality Set — Authoring, Review & Freeze

As an **Operator (Vượng)**,
I want một set khoảng 20 câu hỏi tự viết trên quy chế đào tạo đại học, được review đối chiếu với corpus v2 và freeze với split riêng,
So that luận văn có bằng chứng generality trên một miền không phải luật, không ai tune trên set đó, và mọi câu trả lời test được quy về gold Article.

**FRs:** FR-30, FR-36, FR-37, FR-29 · **NFRs:** NFR-5 · **UX-DRs:** — · **Estimate:** ~3 days (±50%; authoring và review là calendar-bound, không tính trong estimate) · **Slip:** không cắt (generality evidence) · **Depends on:** Stories 6.1, 5.3, 1.2, 3.1

**Acceptance Criteria:**

**Given** set mới tại `work/questions/generality/` (path và tên chốt ở phase start)
**When** authoring bắt đầu
**Then** README chốt target size ≈20 item, các stratum (answerable, partial, unanswerable; table-dependent; Chương/Điều; câu hỏi đời sống sinh viên) và count từng stratum; mỗi stratum có count dương chốt ở phase start và coverage test fail nếu dưới count; set mặc định là test-only với rationale "không tune trên miền mới", dùng `dev.json`/`smoke.json` rỗng và test-only mode của split tool; nếu owner chọn split, split theo FR-30; AD-16 exception cho test-only set (không có smoke tier) được ghi trong design

**Given** mọi item
**When** provenance được check
**Then** `source` là `self_written`; không ALQAC question nào bị copy hoặc paraphrase; duplicate/near-duplicate check đối chiếu `eval_v2` và đối chiếu chính set (mọi question type, Jaccard 0.85) báo 0; không Test text nào của `eval_v2` bị copy; item mang `author`, `created`, `review_status`

**Given** mọi scored item
**When** evidence được check
**Then** item answerable/partial có `evidence` với `file`, `law_id`, `article_id`, `clause` (nếu có), `start_page`, `end_page`, `quote`; quote xuất hiện nguyên văn trong `work/data/fulltext_cache_v2/<file>.txt` (NFC, không có marker `=====PAGE n=====`); `start_page`/`end_page` là Article span từ v2 article index, không phải page của quote; quote của bảng dùng đúng text bảng đã serialize (hàng theo separator đã chốt) và khớp nguyên văn; item `unanswerable` có evidence rỗng và expected answer là đúng câu "Không tìm thấy quy định trong các văn bản đã tra cứu"

**Given** mọi item
**When** `question_date` được check
**Then** item là `2025-06-01` trừ khi `date_rationale` nói khác; `effective_date <= D <= expiry_date`; một Document quy chế không in force tại D không được làm gold; `PYTHONUTF8=1 python tools/verify_dates.py questions/generality/master.json --manifest work/corpus/v2_members.csv` pass; không item nào viết "luật không quy định"

**Given** schema và check tooling
**When** validation chạy
**Then** `tools/schema.py` validate set và exit 0; `scripts/eval_v2/check_v3.py` được thêm `--set-root`, `--cache-root` và `--manifest` cho quote/date check trên set mới và v2 cache; duplicate check là bước mới của `check_v3.py` (Jaccard 0.85, mọi question type, đối chiếu `eval_v2` và trong set), không phải hành vi đã có; `verify_split.py --set-root` và `freeze.py --set-root` do Story 5.3 cung cấp và được dùng lại, story này không implement lại; phần đếm Civil–Family được khai báo out of scope cho set không phải CF với rationale ghi trong report, không silently skip; default behavior và output trên `eval_v2` không đổi; hash-before/after test chứng minh frozen `eval_v2` file không bị chạm

**Given** review
**When** set được freeze
**Then** mọi item có `review_status=human_verified`; AI có thể hỗ trợ nhưng không bao giờ là terminal cho set này; một reviewer (domain expert) xác nhận academic fact của từng item; owner sign off (ngày và phạm vi) trong review record; item bị loại được liệt kê với lý do và count; không item nào được freeze với fact chưa chốt

**Given** split
**When** parameterized split build chạy với seed và script hash được ghi
**Then** split cluster-based theo Article; có 0 shared gold Article và 0 near-duplicate giữa hai side và khi đối chiếu `eval_v2`; nếu test-only, `split_manifest.json` ghi `dev=[]`, `smoke=[]` và `rationale` (ba field mới, schema chốt ở phase start); `split_clusters.py` có test-only mode/flag (tên chốt ở phase start), và mode đó ghi đúng các field trên; `PYTHONUTF8=1 python scripts/eval_v2/verify_split.py --set-root questions/generality` exit 0; default behavior trên `eval_v2` không đổi

**Given** freeze
**When** set được freeze
**Then** `freeze.py --set-root questions/generality` ghi `FREEZE.sha256` và `question_set_sha256` trên đúng 6 file frozen; `split_manifest.json` do split tool ở AC trước ghi; cả hai nằm dưới path của set; frozen `eval_v2` artifact byte-identical (hash-before/after test); không edit nào sau đó nếu không re-freeze; set dùng cho thesis Test experiment ở Story 6.3

**Given** generality check design
**When** set được freeze
**Then** README/report design chốt các metric descriptive (gold Article hit@5/MRR, phân bố Answer Status, chất lượng Claim/Citation có căn cứ, refusal trên item unanswerable, error analysis), breakdown theo stratum và limitation (một tổ chức, ≈20 item, không có kết luận thống kê); design được commit trước khi Story 6.3 đọc set

**Given** held-out discipline
**When** authoring/review chạy
**Then** set được viết từ corpus v2 export, không từ model output hay `eval_v2` Test answer; author không chạy hệ thống trên set trước freeze; dry-run chỉ gồm schema/quote check, không gồm answer quality; nếu audit của 6.1 buộc đổi vision config sau khi set đã viết, set mất trạng thái held-out, corpus v2 chuyển thành `corpus_v2a` theo 6.1, set được re-freeze sau thay đổi và thay đổi được disclosure trong report

**Given** owner cung cấp một set thay vì tự author
**When** story bắt đầu
**Then** cùng validation, duplicate check, review, split và freeze được áp dụng; phần authoring được bỏ qua

**Given** publication rules
**When** set được publish
**Then** chỉ self-written question, script và ID mapping được publish; không ALQAC question nào bị republish hoặc paraphrase (FR-30); nguồn và điều khoản của bộ quy chế được ghi

**Story notes:** Đây là "generality check on a university's academic regulations" của PRD §9.2: khoảng 20 câu hỏi tự viết trên một miền không phải luật nhưng có cấu trúc Chương/Điều. Set mặc định test-only vì không có tuning nào trên miền mới; nếu owner muốn split, Dev side không được dùng để tune vision/detector. Tooling `work/scripts/eval_v2/` hiện hard-code `questions/eval_v2`, `data/fulltext_cache` và `corpus/manifest.csv`; Story 5.3 đã sở hữu `--set-root` cho `verify_split.py`/`freeze.py` ở phase start, story này chỉ thêm `--set-root`/`--cache-root`/`--manifest` cho `check_v3.py` và bước duplicate check mới; chứng minh frozen file không bị chạm. `verify_dates.py` đã có `--manifest`; `corpus/v2_members.csv` mang đủ cột ngày theo schema của 6.1. Set là self-written nên được publish; ALQAC vẫn cấm. Authoring và review là calendar-bound do owner/reviewer thực hiện.

### Story 6.3: Thesis Test Experiment on Corpus v2

As an **Operator (Vượng)**,
I want một experiment Test riêng của giai đoạn thesis chạy hai arm đã pre-register trên corpus v2, retrieval trên toàn bộ question pool và LLM trên Test side của các thesis set đã đăng ký, với freeze gate và pool guard riêng,
So that luận văn có một lần chạy xác nhận riêng cho corpus v2, không chạm Test split của `eval_v2`, và mọi con số truy được về một corpus version cùng một bộ câu hỏi frozen.

**FRs:** FR-29, FR-30, FR-33, FR-34, FR-35, FR-27, FR-3, FR-39 · **NFRs:** NFR-2, NFR-3, NFR-5 · **UX-DRs:** — · **Estimate:** ~6 days (±50%; run cost/latency là calendar-bound) · **Slip:** không cắt (thesis evidence); freeze gate và pool guard không bao giờ cắt · **Depends on:** Stories 6.1, 6.2, 5.1, 5.2, 5.3, 5.4, 5.6, 4.1, 4.2, 4.3, 4.6

**Acceptance Criteria:**

**Given** phase-start evaluation design
**When** design được commit trước run đầu tiên
**Then** design chốt thesis set registry và pool composition; mỗi entry ghi `question_set`, freeze hash, `retrieval_side` (`all` hoặc `test`) và `llm_side` (`test` hoặc `none`); mặc định registry có `new_everyday_followup` và set generality với `retrieval_side=all`, `llm_side=test`; registry gồm entry `eval_v2_thesis` với `retrieval_side=test`, `llm_side=none` (owner decision 2026-10-21 — retrieval-only trên Test side của `eval_v2`, không LLM), và FR-29/PRD §9.2/compass/`AGENTS.md` đã được sửa trong cùng thay đổi; hai arm là `V3` với FR-19 concatenation và `V6_v4` với `features.event_date=true`, cả hai trên corpus v2; primary retrieval metric là gold Article hit@5 article-mode trên Test side (Recall@k/MRR là secondary; Dev side descriptive); answer metric SM-1 trên graded sample được pre-register và được tính trong Story 6.4, 6.3 không tính kết quả graded; paired analysis dùng McNemar cho binary và paired bootstrap 95% CI resample theo question (theo Article cluster cho retrieval); seed, sample size, cost ceiling, NFR-2 latency protocol (≥100 sequential request, `stage_cache=false`) và report schema được chốt; `design_hash` được ghi vào `eval_runs`

**Given** thesis set registry
**When** runner resolve item
**Then** runner chỉ đọc các entry frozen đã đăng ký; guard từ chối mọi item không nằm trong `retrieval_side` của entry, mọi LLM request cho entry `eval_v2_thesis` (`llm_side=none`), và mọi Dev-side item cho LLM request; stderr nêu set/id vi phạm; một test chứng minh `eval_v2` Test item chỉ được đọc qua entry `eval_v2_thesis` với `retrieval_side=test` và không item `eval_v2` nào được gửi LLM (file-access assertion hoặc injected path); một test với set generality được split chứng minh Dev item bị từ chối cho LLM và được chấp nhận cho retrieval

**Given** freeze gate của thesis set
**When** runner khởi động Test tier
**Then** gate recompute `question_set_sha256` trên đúng 6 file frozen của entry (`master.json`, `dev.json`, `test.json`, `smoke.json`, `split_manifest.json`, `FREEZE.sha256`) và so với giá trị pre-registered trong design/run record; gate cũng đòi `corpus_versions` có row frozen `corpus_v2` với đúng member count/fingerprint; git tag `freeze-thesis-<set>-*` là optional nếu owner tạo, không phải điều kiện; tag `freeze-test-*` của `eval_v2` không được chấp nhận cho thesis set và ngược lại; `freeze_manifest_sha256` của AD-10 không phải contingency cho thesis set; default gate của `eval_v2` không đổi

**Given** tier `test` với `--question-set <thesis set>`
**When** runner resolve run plan
**Then** run unit là một row `eval_runs` cho mỗi `(question_set, config)`; plan chứa retrieval request cho mọi item trong `retrieval_side` và LLM request cho mọi item trong `llm_side`, là hai phase trong cùng một run chứ không phải hai row; exact counts in ra và ghi vào row; plan không phải 1.039/480 của `eval_v2`; các exact-count AC của Story 4.1 cho `eval_v2` không đổi; mỗi row ghi `question_set` và `question_set_sha256` trên đúng 6 file frozen của entry; khi có nhiều set, report aggregate theo `design_hash`/experiment group và giữ từng set như một stratum

**Given** `test_already_run`
**When** runner kiểm guard
**Then** guard được scope theo `(question_set, config, tier)`; `question_set IS NULL` được coi là row Project 3 `eval_v2`; row đó không chặn thesis set; `V3` và `V6_v4` mỗi config được đúng một run cho mỗi `(question_set, tier)`; chạy lại cùng một `(question_set, config, tier)` exit 1 `test_already_run`; row `eval_v2_thesis` dùng `question_set='eval_v2_thesis'` và corpus v2 nên không đụng row Project 3; resume sau abort không tạo row trùng cho cùng `(question_set, config, question_id)`; unique key của `eval_results` (Story 4.6) được scope thêm `question_set` (hoặc `run_id`) để row thesis không đụng row Project 3; migration/test trong cùng PR; guard và test của Story 4.6 được cập nhật trong cùng PR

**Given** AD-16 scope
**When** thesis run bắt đầu
**Then** một owner-approved phase-start AD-16 sync thêm đúng một scope value (placeholder `thesis_test`), chỉ cho LLM run trên thesis set frozen; `all` vẫn là retrieval-only và `civil_family` không đổi; add/update check constraint của `eval_runs.scope` nếu cột có constraint, nếu không runner validation là enforcement; PRD/addendum/spine/FR-39 được cập nhật cùng nhau; không thêm scope value nào khác; run scope là `thesis_test` và retrieval request bên trong dùng `stop_after=retrieve`

**Given** corpus version
**When** run khởi động
**Then** `corpus_version=corpus_v2` (tên chốt ở freeze); `live` bị từ chối; `corpus_fingerprint` khớp row frozen v2; mismatch exit 1/409 `corpus_mismatch`; `config_hash` cover `V6_v4` và `V3`; chỉ collection v2 được dùng, không chạm collection v1

**Given** retrieval request
**When** chạy trên `retrieval_side` của entry
**Then** mọi item chạy với `stop_after=retrieve` và `debug=true`; article-mode scoring; record per-item gold Article hit@5/MRR; Question-Part split là LLM call và được cache, nên trước retrieval run một split warm-up pass chạy và cost của nó được ghi riêng; retrieval request không gọi generation/grounding LLM, nhưng run không được claim tổng cost bằng 0 trên set mới; Dev-side retrieval result là descriptive, Test-side là confirmatory; không giới hạn domain slice

**Given** LLM request
**When** chạy trên `llm_side` của entry
**Then** mọi item chạy qua đúng `POST /v1/ask` với `X-Eval-Key`, `rung` là `V3` hoặc `V6_v4` theo arm, `corpus_version=corpus_v2`, `stop_after` không set và `stage_cache=true`; record answer status, Claim/verdict, Citation, parse failure, fallback, cost và cache hit; `V3` dùng FR-19 concatenation và cùng guard; mỗi arm có run record riêng; không item `eval_v2` nào được gửi trong default composition

**Given** cost/latency
**When** latency measurement riêng với `stage_cache=false` chạy
**Then** đây không phải confirmatory Test row và không tính vào `test_already_run`; protocol NFR-2 được dùng: p50/p95 trên ít nhất 100 sequential request trên deployed backend, `stage_cache=false`, failed/degraded request được đếm và loại khỏi percentile, cold start đo riêng; nếu pool nhỏ hơn 100 item, một subset pre-declared được lặp cho đến N≥100 và item list, repetition count và N được ghi trong design hash; p50/p95 được ghi cho đúng bộ timing key AD-17 hiện có, gồm `rewrite` từ Story 5.1, không thêm key nào; `time_to_first_status_ms` được ghi; cost thực tế so với estimate được báo; nếu dry-run/actual vượt cost ceiling, run dừng trước Test tier và cần owner approval; nếu run abort, resume từ stage cache mà không tạo completed Test row mới và ghi interruption

**Given** analysis
**When** metric được tính
**Then** retrieval comparison paired theo item; Test side là confirmatory, Dev side descriptive; answer comparison được tính trong Story 6.4 từ answer artifact của 6.3; binary dùng McNemar, continuous dùng paired bootstrap 95% CI theo question (theo Article cluster cho retrieval); parse failure/fallback bị loại khỏi numerator chính và được liệt kê với count; sensitivity analysis coi fallback như `V6_v4`-as-run; denominator được nêu; không test cặp nào chưa đăng ký

**Given** kết thúc run
**When** report được ghi
**Then** tồn tại `eval/runs/thesis-test-<date>/report.md` và `metrics.json`; report ghi `corpus v2` và `thesis-confirmatory`; nói rõ đây là experiment riêng của thesis (FR-29), không phải repeat của Project 3; nói rõ set/side nào được đọc: `eval_v2` Test chỉ được retrieval qua entry `eval_v2_thesis` (`llm_side=none`), không LLM, không chạy lại confirmatory run nào; số Project 3 v1 chỉ được quote như frozen historical context, không paired; retrieval metric và answer-status artifact được báo; breakdown theo set/stratum là descriptive; có limitation (một trường, ≈20 item generality); kết quả event-date probe của 5.6 được báo riêng như Dev-only descriptive, không thuộc Test claim; table ablation của 6.1 là bằng chứng hỗ trợ; parse failure/fallback, cost/latency, `design_hash`, `question_set_sha256` và `corpus_fingerprint` được nêu; report không chứa kết quả SM-1 graded (thuộc 6.4)

**Given** run đã hoàn tất
**When** có thay đổi sau run
**Then** không tune trên Test; một config/prompt diff sau run rỗng cho mọi file được tune, một tuning log liệt kê các run Dev-only, và owner statement được lưu cùng report; nếu run bị invalid bởi bug, re-run cần owner approval, design hash mới và report note; ngoài ra `test_already_run` chặn; không preset nào bị đổi dựa trên kết quả

**Given** Test protection
**When** run bắt đầu
**Then** không Dev-side item nào được dùng cho LLM; không item Test nào được dùng để tune; set thesis Test không bị đọc trước run ngoài author/reviewer của 6.2/6.6; `eval_v2` Test split không bị sửa, không bị chạy lại; runner đọc Test side của `eval_v2` chỉ qua entry `eval_v2_thesis` đã đăng ký với `retrieval_side=test`, `llm_side=none` (owner decision 2026-10-21), và không item `eval_v2` nào được gửi LLM

**Story notes:** Đây là "separate thesis-phase Test experiment" của FR-29. Registry và `retrieval_side`/`llm_side` cho phép retrieval chạy trên toàn bộ question pool (Dev + Test) trong khi LLM confirmatory chỉ chạy trên Test side; Dev-side retrieval result là descriptive. Pool composition được chốt bằng owner decision 2026-10-21 (option b): registry gồm các thesis set của Epic 5/6 cộng `eval_v2_thesis` (`retrieval_side=test`, `llm_side=none`); FR-29/§9.2/compass/`AGENTS.md` đã được sửa trong cùng thay đổi; row dùng `question_set='eval_v2_thesis'` để tách khỏi row Project 3 `question_set IS NULL`. `eval_v2` vẫn là bộ Project 3 đóng băng: không chạy lại, không đọc Test trong default, chỉ quote số cũ như frozen context. Run unit là một row cho mỗi `(question_set, config)`, gồm retrieval request cho `retrieval_side` và LLM request cho `llm_side`; `V3` và `V6_v4` là hai config pre-registered và mỗi config được đúng một run cho mỗi set. Các harness extension là tối thiểu và phải được nói rõ: `--question-set` đã có từ 5.4 nhưng Test tier/gate/guard theo set là mới; `eval_runs` không thêm cột ngoài `question_set`/`design_hash` của 5.4; `test_already_run` được scope theo `(question_set, config, tier)`; AD-16 thêm đúng một scope value với owner approval; AD-17 không đổi. Event-date accuracy là kết quả Dev-only của 5.6, không phải Test claim; table handling được đo ở 6.1 (legal Dev) và ở các item table của set generality. Nếu owner muốn follow-up Dev side vào descriptive retrieval, đó là default của registry (`retrieval_side=all`), không phải thay đổi riêng.

### Story 6.4: Human Grading Extended to 100+ Answers

As an **Operator (Vượng)**,
I want AI judge chấm ít nhất 100 câu trả lời gradable của thesis Test pool trên cả hai arm, với mẫu khoảng 400 Claim, và Vượng chấm mẫu hiệu chuẩn mù 100 Claim,
So that SM-1 của thesis có CI đáng tin, không trộn nhãn AI với nhãn người, và mọi Claim được chấm trên Article text nguồn của corpus v2.

**FRs:** FR-28, FR-27, FR-30 · **NFRs:** NFR-5 · **UX-DRs:** — · **Estimate:** ~2 days (±50%; grading là calendar-bound và không tính trong estimate) · **Slip:** không cắt (thesis evidence; volume 100+ là yêu cầu FR-28) · **Depends on:** Stories 6.3, 6.1, 4.2, 4.5, 4.6, 5.4

**Acceptance Criteria:**

**Given** phase-start grading design
**When** design được commit trước khi chấm
**Then** design chốt sampling frame là answer artifact của 6.3 từ cả hai arm (`V3` và `V6_v4`), paired theo question; target ≥100 `answers_graded` và ≈400 Claim, seed, stratum (Answer Status, arm, set/domain), mẫu hiệu chuẩn 100 Claim của Vượng, grading protocol, AI judge model (third family), analysis (SM-1 + CI, kappa người–AI) và report schema; design hash được ghi; default không đọc `eval_v2` Test; nếu thesis pool không đạt 100 `answers_graded`, owner quyết định ở phase start theo một trong hai hướng: (a) chấp nhận n nhỏ hơn, `sm1_claimable=false`, report nêu limitation; hoặc (b) waiver bằng văn bản cho phép dùng stored Project 3 Test answer như một descriptive stratum riêng, ghi rõ scope/file và disclosure; option (b) không làm thay đổi primary thesis-only sample

**Given** `eval/grading/sample.py`
**When** rút mẫu cho thesis
**Then** tool nhận một run list/run group, arm list và seed, rút một mẫu seeded liên run; default single-run behavior không đổi; file blind giữ đúng cột `sample_id`, `claim_id`, `question_id`, `part_id`, `claim_text`, `citation_chunk_ids`, `cited_article_text`, `grader_id`, `claim_label`, `citation_label`, `note`; key file thêm `run_id`, `arm` và `question_set` bên cạnh nội dung key của 4.5; file blind không chứa `rung`, arm, runtime verdict, nhãn của grader khác, set hay run id (assert trên byte); test exact-columns của blind file không đổi, test key file của 4.5 được cập nhật

**Given** một Claim có Citation
**When** ghi `cited_article_text`
**Then** text lấy từ `work/data/fulltext_cache_v2/<file>.txt` frozen cho cả Article quy chế và Article pháp lý (gồm text bảng đã serialize cho trang bảng); text là NFC và khớp Article nguồn, không lấy từ Chunk đã retrieve; fixture chứng minh text v1 và v2 khác nhau ở một trang bảng và grader file dùng v2

**Given** volume
**When** chấm xong
**Then** AI judge chấm ít nhất 100 `answers_graded` và Vượng chấm mẫu hiệu chuẩn 100 Claim; `answers_graded` là answer gradable sau khi loại parse failure/fallback, và các item bị loại được liệt kê với count; primary sample là thesis-only (cả hai arm); nếu thesis-only gradable <100, owner decision ở design AC được áp dụng và report ghi rõ nguồn, tỷ lệ và n thực tế; target ≈400 Claim và `sm1_claimable=true`; nếu không đạt 400 Claim, report ghi `sm1_claimable=false` và n thực tế, không im lặng

**Given** blinding và mẫu hiệu chuẩn
**When** Vượng chấm
**Then** Vượng mù với rung/config, arm, Grounding Check verdict và nhãn của AI judge; mẫu hiệu chuẩn là tập con 100 Claim của mẫu, cùng seed; nếu mẫu hiệu chuẩn dưới 100 Claim hoặc `judge_calibrated=false`, thesis SM-1 claim bị chặn: `sm1_claimable=false`, report ghi n hiệu chuẩn thực tế và lý do; không thay bằng nhãn của Vượng

**Given** AI judge
**When** ghi grade
**Then** `grader_id=ai_judge:<model>`; model family khác generator và Grounding Check; model id và rubric hash được ghi; agreement được báo riêng; không bao giờ nằm trong `human_graded_claims`; nếu AI judge không chạy được, report ghi `ai_judge: not_available` và `sm1_claimable=false`

**Given** file grade
**When** validate
**Then** `claim_label` chỉ nhận `supported`, `partially_supported`, `unsupported`, `contradicted`; `citation_label` chỉ nhận `correct`, `incorrect`, `not_applicable`; nhãn ngoài enum exit 1 và stderr nêu `claim_id`; `claim_id` trùng exit 1 `duplicate_claim_id`; item parse failure không vào file blind và được liệt kê riêng

**Given** agreement
**When** tính
**Then** Cohen's kappa human–AI trên mẫu hiệu chuẩn được tính trước khi xem bất đồng, kèm n và CI, tách false-pass/false-fail; human–Grounding Check agreement; nhãn AI giữ nguyên trong SM-1, không có file nhãn resolved

**Given** SM-1 report
**When** báo cáo
**Then** unsupported Claim rate của primary thesis-only sample có CI, theo set/domain và overall; `sm1_claimable` được tính trên thesis-only Claim, không bao giờ trên pooled sample; stored Project 3 answer, nếu owner waiver, được báo riêng như descriptive stratum và không vào primary; denominator (Claim, answer, mẫu hiệu chuẩn) được nêu; không pool che khác biệt giữa set

**Given** artifacts
**When** phiên chấm kết thúc
**Then** tồn tại `eval/grading/samples/<sample_id>/blind.csv`, `key.csv`, `grades/<grader_id>.csv`, `eval/runs/agreement-<date>.json`; grading report dưới `work/reports/`; sample id, seed và design hash được ghi; không PII

**Given** Test protection và publication
**When** report được publish
**Then** thesis Test item là self-written nên được publish; không ALQAC content; default không đọc `eval_v2` Test; nếu owner waiver dùng stored Project 3 Test answer, chỉ đúng file/scope đã ghi được đọc, không chạy lại, và report ghi nhãn stored; không file `eval_v2` nào bị sửa; blind/key file không lộ nhãn của AI judge cho Vượng trước khi chấm xong

**Story notes:** FR-28 yêu cầu 100+ answer trong thesis phase và target ≈400 Claim là điều kiện để claim SM-1. Hai arm `V3` và `V6_v4` trên cùng thesis Test pool cho khoảng 106 answer gradable cho khoảng 53 item, nên default đạt 100+ mà không cần đọc stored Project 3 Test answer. Nếu thesis-only vẫn thiếu, owner decision ở phase start là con đường duy nhất để dùng stored Project 3 answer; mặc định không đọc, và waiver phải bằng văn bản, có scope/file, disclosure và không làm thay đổi primary thesis-only sample. File blind schema là bất biến theo 4.5; chỉ key file được thêm `run_id`/`arm`/`question_set`. Text nguồn cho Article quy chế và Article pháp lý là v2 export, không phải Chunk retrieve. Từ 2026-10-30 không còn người thứ hai (FR-28): mẫu hiệu chuẩn dưới 100 Claim hoặc kappa dưới ngưỡng thì `sm1_claimable=false`, không phải một limitation nhẹ. Tên story giữ nguyên để khớp khóa trong `sprint-status.yaml`; nội dung nay là AI chấm, người hiệu chuẩn. `sample.py` hiện nhận một run; story mở rộng nhận run list/group và arm list, giữ default một run, và cập nhật test tương ứng. AI judge không bao giờ là human.

### Story 6.5: Trust Summary Comprehension Check (~5 Citizens)

As an **Operator (Vượng)**,
I want khoảng 5 người dân không thuộc dự án đọc câu trả lời mẫu và giải thích ba nhãn tin cậy cùng phần giải thích "?", với protocol và tiêu chí chốt trước,
So that luận văn có bằng chứng người dùng hiểu nhãn đúng như thiết kế, không over-claim "đúng pháp luật", và mọi hiểu nhầm được báo cáo thay vì che.

**FRs:** FR-22 · **NFRs:** — · **UX-DRs:** UX-DR4, UX-DR5, UX-DR14 · **Estimate:** ~2 days (±50%; sessions là calendar-bound và không tính trong estimate) · **Slip:** không cắt (thesis evidence) · **Depends on:** Stories 3.8, 3.10, 3.11, 3.14, 5.2

**Acceptance Criteria:**

**Given** phase-start protocol
**When** protocol được commit trước khi recruit
**Then** protocol chốt khoảng 5 người dân (không phải luật gia, không thuộc dự án; convenience sample), consent, session script, task, câu hỏi, success criterion, analysis và anonymization; stimulus chỉ dùng answer Dev/demo, không dùng item/answer Test của `eval_v2` và không dùng thesis Test pool; copy được test là bản registry đã ship (UX-DR4/UX-DR14), không paraphrase

**Given** stimulus
**When** chuẩn bị
**Then** bộ answer mẫu có đủ ba nhãn "Đủ căn cứ", "Một phần", "Không đủ căn cứ", một refusal với đúng câu "Không tìm thấy quy định trong các văn bản đã tra cứu", một gap block và Citation; mọi participant thấy cùng bộ, cùng thứ tự; không answer nào được generate live cho participant trong session chính; nếu có demo live, nó là session optional riêng, câu hỏi được pre-declare, không thuộc Test set nào, và kết quả được báo riêng, không trộn vào success count

**Given** một session
**When** participant đọc answer
**Then** participant tự nói nhãn có nghĩa gì, "Đủ căn cứ" có nghĩa là câu trả lời đúng pháp luật cho trường hợp của họ hay không, dialog "?" nói gì, refusal/gap nghĩa là gì, và Citation chip làm gì; facilitator không dẫn dắt hay sửa và không đọc thay chuỗi "?"; nếu participant cần accessibility accommodation, cách đọc được ghi riêng và phân tích riêng; note/audio có consent

**Given** success criterion
**When** tổng hợp
**Then** tiêu chí pre-registered (ví dụ ít nhất 4/5 nói đúng "Đủ căn cứ" = tìm thấy văn bản được trích dẫn, không bảo đảm kết luận pháp lý đúng cho trường hợp của họ (D4, 2026-11-21); ít nhất 4/5 phân biệt đúng "Một phần" và "Không đủ căn cứ") được báo cùng observed count; không p-value; criterion chốt ở phase start; success count chỉ tính session chính, không tính demo live

**Given** report
**When** sessions kết thúc
**Then** comprehension report nằm dưới `work/reports/`; participant ID ẩn danh; per-participant answer; theme/quote; copy version/hash; success criterion và kết quả; limitation (n=5, convenience sample, không kết luận thống kê, một hình thức session); mọi hiểu nhầm được nêu với đúng nhãn/copy

**Given** copy change discipline
**When** phát hiện vấn đề hiểu nhầm
**Then** story không tự đổi label string hay help copy; finding được chuyển owner; mọi thay đổi copy cần owner approval, cập nhật UX-DR4/UX-DR14, copy-lint và re-check với participant mới (hoặc report ghi thay đổi chưa được validate); không silent edit

**Given** Test protection
**When** report được viết
**Then** report nêu rõ answer nào đã hiển thị và không có item/answer Test của `eval_v2` hay thesis Test pool nào được dùng; checker assert stimulus file không nằm trong `questions/eval_v2/test.json` hay Test file của thesis set

**Given** privacy và withdrawal
**When** session chạy
**Then** không PII; consent; recording được xóa hoặc lưu theo protocol; nếu participant dùng product live, data notice FR-23a áp dụng; protocol được review theo privacy rule; participant rút giữa session hoặc thu hồi consent được loại khỏi success count, data của họ bị xóa theo consent, và report ghi withdrawal cùng việc data có được giữ hay không

**Given** build/access
**When** session chạy
**Then** dùng citizen UI đã ship (3.10/3.11) và thesis build (5.2); nếu thesis build chưa sẵn, dùng Project 3 build và report nói rõ; copy giống nhau (UX-DR4/14) nên kết quả comprehension vẫn hợp lệ cho copy đó

**Given** ít hơn 5 participant hoàn thành
**When** report
**Then** n thực tế và limitation được báo; không fabricate completion

**Story notes:** Đây là "small user comprehension check of the Trust Summary, with about 5 citizens" của PRD §9.2. Check này đo comprehension, không đo satisfaction hay lòng tin vào câu trả lời pháp lý. Copy chính xác là chuỗi UX-DR4: "Đủ căn cứ nghĩa là mọi ý trong câu trả lời đều có điều luật được trích làm căn cứ. Nhãn này không có nghĩa là câu trả lời đúng cho mọi trường hợp của bạn." Stimulus dùng answer Dev/demo để người ngoài không thấy Test content; demo live là session phụ, không trộn vào success count. Success criterion và recruitment là phase-start decision; n=5 là descriptive. Copy change là UX change riêng cần owner approval, không thuộc story này.

### Story 6.6: Outsider Challenge Set (Optional)

As an **Operator (Vượng)**,
I want một người ngoài dự án viết một set câu hỏi thử thách trên corpus v2, được review format/gold, freeze và đăng ký như một thesis set, rồi chạy một lần descriptive,
So that thesis có một kiểm tra độc lập về độ phủ và độ bền của hệ thống, nếu optional arm được làm.

**FRs:** FR-30, FR-36, FR-29 · **NFRs:** NFR-2, NFR-3, NFR-5 · **UX-DRs:** — · **Estimate:** ~2 days (±50%; outsider authoring là calendar-bound) · **Slip:** optional — chỉ làm sau core thesis story và evaluation; cắt đầu tiên · **Depends on:** Stories 6.3, 6.2, 6.1, 5.3, 5.4, 4.1, 4.2

**Acceptance Criteria:**

**Given** protocol trước khi outsider viết
**When** design được commit
**Then** design chốt domain/mix (default corpus pháp lý v2), size (phase-start, ví dụ ≈20), stratum (answerable/partial/unanswerable/false-premise), điều kiện độc lập (không thuộc dự án; chưa xem answer của hệ thống hay thesis set), review rule (Vượng chỉ review format/gold, không viết lại câu hỏi), run protocol (một lần descriptive, không tune) và publication/release rule

**Given** outsider authoring
**When** item được viết
**Then** chỉ self-written; không copy/paraphrase ALQAC; không copy Test text của `eval_v2`; item mang đủ field FR-36; evidence/gold lấy từ corpus v2 source export; unanswerable dùng đúng câu refusal; outsider ký release cho việc publish self-written question

**Given** review/freeze
**When** set được freeze
**Then** Vượng review format, evidence verbatim, date, duplicate (mọi type, Jaccard 0.85 với `eval_v2` và trong set) và không Test leakage; wording của outsider không bị đổi trừ correction format/gold được ghi trong review record; `schema.py` pass; `verify_split.py --set-root` pass; set test-only hoặc split theo design; `freeze.py --set-root` ghi freeze riêng; `eval_v2` file byte-identical

**Given** đăng ký set
**When** set đã freeze
**Then** set được đăng ký như một entry thứ ba trong thesis set registry của Story 6.3 (`question_set`, freeze hash, `retrieval_side=all`, `llm_side=test`); nếu chưa đăng ký, runner từ chối; việc đăng ký là owner-approved và được ghi trong design hash của run

**Given** run
**When** challenge set chạy
**Then** set đi qua freeze gate/scope `thesis_test` của 6.3 và config `V6_v4` trên corpus v2; một row `eval_runs` cho `(question_set, config)` với retrieval trên `retrieval_side` và LLM trên `llm_side`; đúng một run; `question_set`/hash được ghi; không tune sau run; report gắn nhãn `outsider-challenge` và descriptive, không confirmatory

**Given** partial delivery hoặc withdrawal
**When** outsider rút, giao ít hơn minimum pre-registered, hoặc item không dùng được
**Then** arm bị cắt (`outsider_challenge: not_run`) hoặc, chỉ với owner approval, freeze một set nhỏ hơn và report nêu n thực tế; nếu outsider thu hồi publication consent, item của họ bị loại khỏi publication; decision được ghi trong review record

**Given** report
**When** run kết thúc
**Then** per-item result, error analysis (retrieval miss, wrong Article, unsupported Claim, over-refusal), agreement với gold, cost/latency và limitation (outsider không đại diện người dùng; n nhỏ; một domain); report nói rõ optional và không đủ cơ sở để kết luận thống kê; nếu arm bị cắt, report ghi `outsider_challenge: not_run`

**Given** independence
**When** kết quả có
**Then** project không đổi prompt/config dựa trên challenge result trong thesis; mọi thay đổi là experiment mới và được disclosure; set không được dùng để tune

**Given** cut rule
**When** time còn sau 6.1–6.5
**Then** bắt đầu; nếu không, skip và ghi rõ; không required story nào depends on 6.6

**Given** publication
**When** publish
**Then** chỉ self-written question/script/ID mapping; không ALQAC; consent của outsider

**Story notes:** Đây là optional "challenge set written by an outsider" của PRD §9.2. Khác với set generality của 6.2 (Vượng viết, domain quy chế), challenge set do người ngoài viết, mặc định domain pháp lý, và descriptive. Set phải được đăng ký như thesis set thứ ba sau khi freeze; 6.3's registry và guard là nơi duy nhất quyết định set nào được đọc. Điểm cốt lõi là independence: Vượng chỉ review format/gold, không đổi ý câu hỏi. Arm optional bị cắt đầu tiên.

### Story 6.7: Offline Vietnamese Reranker Arm (Optional)

As an **Operator (Vượng)**,
I want một arm reranker tiếng Việt chạy offline cạnh V3 trên Dev, không bao giờ live, với paired retrieval metric và latency/cost riêng,
So that thesis trả lời được câu hỏi "một reranker local có tốt hơn rerank API của sản phẩm trên corpus này không?" nếu optional arm được làm.

**FRs:** FR-12 (retrieval quality), PRD §9.2 optional · **NFRs:** NFR-2, NFR-3, NFR-5, NFR-6 · **UX-DRs:** — · **Estimate:** ~3 days (±50%) · **Slip:** optional — cắt đầu tiên cùng 6.6/6.8 · **Depends on:** Stories 6.1, 3.1, 3.5, 3.6, 4.1, 4.2, 4.3

**Acceptance Criteria:**

**Given** phase-start choice
**When** arm bắt đầu
**Then** model (ví dụ `AITeamVN/Vietnamese_Reranker`; exact model/version chốt ở phase start), license compatibility cho research use, hardware (CPU/GPU/RAM) và eval preset `rerank=local_vn` (eval-only) được ghi; nếu model không chạy được trong môi trường, story ghi blocker và bị cắt trước mọi run

**Given** port/adapter
**When** implement
**Then** local reranker implement đúng rerank port hiện có; không đổi pipeline; adapter nằm dưới `api/adapters/`; model entry trong `models.yaml`; lần tích hợp đầu là code cộng config, không phải config-only; chỉ một same-interface model swap sau khi adapter tồn tại mới là config-only; không thêm Rung vào ladder sản phẩm

**Given** never live
**When** kiểm reachability
**Then** arm chỉ reachable với `X-Eval-Key`; contract test assert (a) không reachable nếu thiếu eval privilege và (b) `prod` alias không bao giờ chọn nó; mọi citizen path không bao giờ chọn nó; main Rungs vẫn dùng rerank API của sản phẩm

**Given** evaluation
**When** chạy
**Then** Dev-only (retrieval gate/Dev retrieval; không Test) trên corpus v2; rerank input pool giống V3, dựng từ AD-16 saved per-leg top-100 list ở cùng pool size; article-mode gold hit@5/MRR; paired bootstrap 95% CI theo Article cluster; V3 là comparator; không cặp nào chưa đăng ký

**Given** latency/cost
**When** đo
**Then** local rerank p50/p95 với `stage_cache=false` trên Dev subset pre-declared; API cost 0 nhưng hardware/time cost được báo; latency/cost của rerank API sản phẩm trên cùng item là comparator; cold start đo riêng nếu applicable

**Given** report
**When** kết thúc
**Then** report tại `work/reports/reranker-<date>.md`, gồm model/license/hardware, per-metric result, CI, latency, cost, error analysis (Vietnamese tokenization, long Chunk) và limitation (local model có thể không reproducible trên máy khác); nếu không thắng V3, nói thẳng; không thesis claim ngoài Dev result

**Given** Test protection
**When** arm chạy
**Then** không Test item nào bị đọc; arm không nằm trong thesis Test experiment; nếu owner muốn Test sau này, đó là experiment mới pre-registered, không phải story này

**Given** cut rule
**When** environment/license fail hoặc hết thời gian
**Then** skip và report `offline_reranker: not_run`; không required story nào depends on 6.7

**Story notes:** PRD §4 (Extra arm, local reranker) và PRD §9.2: local reranker là extra arm next to V3; main Rungs dùng rerank API của sản phẩm; local reranker không bao giờ thuộc live system. Đánh giá retrieval-only trên Dev; arm nằm ngoài ladder. Model choice và license là phase-start decision. AD-1 sync: thêm preset eval-only `local_vn` (không phải ladder rung, không `prod`) với owner approval ở phase start. AD-12 đã đủ để gate bằng `X-Eval-Key`; không thêm flag mới.

### Story 6.8: GraphRAG / Agentic RAG Spike (Optional)

As an **Operator (Vượng)**,
I want một spike timeboxed chọn GraphRAG hoặc agentic RAG, chạy trên một Dev subset với hypothesis và metric chốt trước, không chạm Test và không thành feature live,
So that thesis có một đánh giá trung thực về hướng mở rộng này nếu còn thời gian, và có thể báo "không đủ thời gian/không cải thiện" mà không ảnh hưởng claim chính.

**FRs:** PRD §9.2 optional; FR-12 (retrieval quality) · **NFRs:** NFR-2, NFR-3, NFR-5, NFR-6 · **UX-DRs:** — · **Estimate:** ~3 days (timebox; ±50%) · **Slip:** optional — chỉ làm sau core thesis story và evaluation; cắt đầu tiên; timebox cứng · **Depends on:** Stories 6.1, 5.1, 5.2, 3.8, 3.9, 4.1, 4.2, 4.3

**Acceptance Criteria:**

**Given** phase-start decision
**When** spike bắt đầu
**Then** chọn GraphRAG hoặc agentic RAG (combination tối thiểu chỉ khi được ghi rõ trong design), hypothesis (ví dụ multi-hop/compare hưởng lợi), Dev subset pre-declared (ví dụ compare/exception/version stratum), baseline `V6_v4`, primary metric (chốt retrieval hit@5/MRR hoặc answer quality; nếu dùng cả hai, ghi rõ cái nào là primary), timebox ~3 days và cut rule; design được commit trước spike

**Given** scope
**When** spike chạy
**Then** Dev-only; không đọc Test item; không live feature, không route mới, không contract change; spike chạy như một side script trong `eval/` (không phải product code), có thể gọi eval harness cho measurement; mọi LLM call đi qua port và được cost; corpus v2 frozen và collection `corpus_v2__*` là read-only

**Given** GraphRAG được chọn
**When** chạy
**Then** graph entity/relation tối thiểu được dựng từ Dev subset pre-declared (ví dụ cross-reference/Article link); retrieval augment candidate pool; graph artifact là side file; không mutate Qdrant collection; edge được audit

**Given** agentic RAG được chọn
**When** chạy
**Then** loop bị bound (max N step/tool call, pre-declared); không autonomy vô hạn; loop được log; answer cuối dùng đúng trust pipeline; không có claim path mới

**Given** evaluation
**When** tính metric
**Then** paired với baseline trên cùng Dev subset; binary McNemar/continuous paired bootstrap theo question/cluster; descriptive nếu n nhỏ; parse failure/fallback bị loại và đếm; cost/latency được báo

**Given** report
**When** kết thúc
**Then** ghi rõ đã build gì, hypothesis, result (positive/negative/inconclusive), cost/latency, error analysis, limitation; report nói rõ optional và không đủ cơ sở cho thesis claim; một cải thiện Dev-only là exploratory, không phải thesis claim, và không có exception nào biến nó thành claim chính; không Test confirmation trong epic này

**Given** cut
**When** timebox hết
**Then** dừng và viết report; nếu arm không start, report `graph_agentic: not_run`; không required story nào depends on 6.8

**Given** Test protection/publication
**When** report
**Then** không Test content; không ALQAC; side artifact không thuộc product

**Story notes:** Đây là optional "GraphRAG or agentic RAG, only if time remains" của PRD §9.2. Spike cố ý timeboxed và không phải product feature; thesis claim không phụ thuộc vào nó. Choice là phase-start; Dev subset và metric được pre-register. Chỉ variant được chọn có AC áp dụng; combination tối thiểu phải được ghi trong design. Corpus frozen và thesis Test pool không bị chạm. Nếu có kết quả Dev promising, Test experiment là một experiment mới pre-registered riêng, ngoài epic này.

**Coverage:** §9.2-tables → 6.1 · §9.2-grading100 → 6.4 · §9.2-testexp → 6.3 · §9.2-comprehension → 6.5 · §9.2-generality → 6.2 · FR-1 → 6.1 · FR-2 → 6.1 · FR-3 → 6.1/6.3 · FR-6 → 6.1 · FR-12 → 6.7/6.8 (optional) · FR-22 → 6.5 · FR-27 → 6.3/6.4 · FR-28 → 6.4 · FR-29 → 6.2/6.3/6.6 · FR-30 → 6.2/6.4/6.6 · FR-32 → 6.1 · FR-33 → 6.3 · FR-34 → 6.3 · FR-35 → 6.3 · FR-36 → 6.1/6.2/6.6 · FR-37 → 6.2 · FR-39 → 6.3 · NFR-2 → 6.3/6.6/6.7/6.8 · NFR-3 → 6.3/6.6/6.7/6.8 · NFR-4 → 6.1 · NFR-5 → 6.1/6.2/6.3/6.4/6.6/6.7/6.8 · NFR-6 → 6.1/6.7/6.8 · NFR-8 → 6.1 · UX-DR4 → 6.5 · UX-DR5 → 6.5 · UX-DR11 → 6.1 · UX-DR14 → 6.5 · corpus v2 → 6.1 · thesis Test pool → 6.3 · grading 100+ → 6.4 · optional arms → 6.6/6.7/6.8

**Depends on:** 6.1 → 2.3a, 2.3b, 2.4, 2.5, 2.6a, 2.6b, 2.7, 2.8, 2.9a, 2.9b, 3.1 · 6.2 → 6.1, 5.3, 1.2, 3.1 · 6.3 → 6.1, 6.2, 5.1, 5.2, 5.3, 5.4, 5.6, 4.1, 4.2, 4.3, 4.6 · 6.4 → 6.3, 6.1, 4.2, 4.5, 4.6, 5.4 · 6.5 → 3.8, 3.10, 3.11, 3.14, 5.2 · 6.6 (optional) → 6.3, 6.2, 6.1, 5.3, 5.4, 4.1, 4.2 · 6.7 (optional) → 6.1, 3.1, 3.5, 3.6, 4.1, 4.2, 4.3 · 6.8 (optional) → 6.1, 5.1, 5.2, 3.8, 3.9, 4.1, 4.2, 4.3
