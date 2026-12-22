# Addendum — Vietnamese Legal RAG with Trust Labels

This file holds depth for downstream work: architecture, solution design, and evaluation design. It complements `prd.md` and does not override it. Source of the locked decisions: `_bmad-output/forge/vn-legal-rag-trust/forged-idea.md`, updated by the scope and stack decisions of 2026-10-15/16 (see PRD §14). Sections that are superseded are marked and kept as recorded alternatives.

## A. Stack (decided 2026-10-16; replaces the Node/TS-backend decision)

- **Frontend:** Next.js + TypeScript + Tailwind + shadcn, deployed on Vercel Hobby (4.5 MB request body: verified 2026-10-14). It is UI only and holds no RAG logic. It renders streamed events and never alters answer content, labels or Citations (PRD FR-32). The Hobby tier is allowed only because the project is non-commercial. Revisit before any commercial or broad public launch.
- **Backend:** Python FastAPI on the Google Cloud Run free tier. It needs a billing account. The demo itself runs on localhost against the `dev` Supabase project and Qdrant Cloud `dev__` collections, so min-instances is not needed (owner 2026-12-17). Ingest runs as a job or background task. The backend holds **all** RAG logic:
  - PDF parsing with PyMuPDF. Its AGPL licence is accepted because the project is private and non-commercial. Revisit before any commercial use.
  - Chunking by Điều/Khoản (PRD FR-2).
  - Vietnamese word segmentation with underthesea, through **one function** used at ingest and at query time, with NFC Unicode normalization everywhere.
  - Embeddings via API, BM25 sparse vectors (§A2), hybrid search, rerank (Qwen3-Reranker-4B via DeepInfra; selection 2026-11-06), generation.
  - Deterministic Citation resolution and the Answer Status labeling. It streams Claims whose Citations resolve (retrieved Chunk, in force on the question date); no Grounding Check is on this path (decision 2026-11-21).
  - The Grounding Check, with a model from a different family than the generator, **offline only**: evaluation runs and monitoring of sampled traffic. It never changes a displayed answer.
  - No LangChain. All models are called via API and chosen by a bake-off in weeks 1–2 (§B).
- **Supabase is the source of truth:**
  - Auth: every User signs in with Supabase Auth email + password. `profiles.role` is `user` (self sign-up), `editor` or `admin` (granted by an Admin); the role is a JWT claim. `/v1/ask` and the conversation routes require any signed-in role, while FastAPI verifies the JWT and the admin/editor role on the upload and delete endpoints (PRD FR-5).
  - Storage: the original PDFs and the corpus-version snapshot files (§A3).
  - Postgres: documents and metadata, Chunk text **and embeddings**, eval results and `eval_runs`, a pipeline log table (Langfuse is optional), and the per-user conversation history `conversations` + `messages`. RLS is enabled on every table: the two history tables have per-user policies for `authenticated` (`auth.uid() = user_id`); all other tables are deny-by-default. The API's service-role key mediates all access and never reaches the web app; the Storage bucket stays private with signed URLs (PRD FR-20).
- **Qdrant Cloud free tier is the search index only** (1 GB RAM, 4 GB disk; suspended after 1 week of inactivity, deleted after 4 weeks):
  - One collection with a dense vector and one BM25 sparse vector `sparse_bm25` (no modifier; IDF is applied on the query side), plus payload for filters: domain, `effective_date`, `expiry_date` (the question-date window filter, PRD FR-37, architecture AD-18), `lifecycle`, `law_id`, `article_id`. There is no stored effective-status payload: status is computed from the dates for each question.
  - It can be rebuilt from Supabase at any time without re-embedding. A rebuild script and a sync-check script are required (§A3).
  - All search goes through a `SearchIndex` interface. pgvector stays as a fallback.
  - Hybrid search uses the Qdrant Query API: `prefetch` a dense query and a sparse query, then fuse with RRF.
- **Deploy:** Next.js on Vercel. FastAPI on Cloud Run. Render free was rejected because of 30–60 s cold starts.
- **Contract:** Pydantic models → FastAPI OpenAPI → generated TypeScript types for Next.js (§E).
- **Authorization model:** the question endpoint and the conversation routes require a signed-in User (any role); `/domains` and `/articles/{chunk_id}` stay public so the guest home can show domains, samples and the label legend. Upload and delete require the JWT and the admin/editor role (PRD FR-5). Document text is passed to the model as data, never as instructions.
- **Upload form validation** (PRD FR-6): title, document number, effective date, domain, document type (loại văn bản) and issue date (ngày ban hành) required; expiry date, if any, after the effective date; if the document number already exists, ask "Thay thế văn bản cũ?" and replace only after the new Document has been processed.
- **pgvector as fallback:** HNSW on `halfvec` needs pgvector ≥ 0.7, and is capped at 4,000 dimensions for `halfvec` (2,000 for `vector`). Supabase Free has 500 MB of RAM, which limits HNSW index builds. Enable the extension first (Dashboard → Database → Extensions, or `create extension vector;`). `select extversion from pg_extension where extname='vector'` returned no row on 2026-10-15, which means not enabled yet.
- **Corpus version traps:** BLDS 2005 and Luật HNGĐ 2000 stay in the Corpus on purpose, to measure wrong-old-law answers (SM-6).
- **Scale practices:**
  - Idempotent ingest keyed by content hash.
  - A stateless streaming API.
  - Experiment collections and tables are dropped after measurement.
  - Supabase and Qdrant are woken before demos.
- **Superseded by this stack:** the Node/TS backend, Postgres `tsvector` keyword search, RRF fusion in one SQL function, Notebook isolation by RLS, and the self-built SQL BM25 (§A1).

### A1. Self-built BM25 in SQL: design B (decision 2026-10-15; **SUPERSEDED 2026-10-16** by §A2, kept as a recorded alternative)

This design assumed Postgres as the search store, per-Notebook statistics and RLS. It is not part of the current stack. It remains the fallback if Qdrant is dropped for pgvector (§A4). The text below is the original record. The names V2a and V2b in it are historical: both were merged into one Rung on 2026-10-16, and that Rung was folded into V3 on 2026-10-30 (§C). Original finding: a check of `pg_available_extensions` on 2026-10-15 found only `rum` 1.3 and `pgroonga` 3.2.5 among the search extensions, and neither `pg_search`, `pg_textsearch` nor `vchord_bm25`, so BM25 would have had to be self-built in SQL. No Elasticsearch, no PGroonga.

**Measured corpus statistics** (`work/data/fulltext_cache`, 47 files, split by Article, `[0-9a-zà-ỹđ]+` tokens, lowercased, NFC):

| Metric | Value |
|---|---|
| Articles (≈ Chunks at V3) | 4,647 |
| Syllables per Article | mean 239, p50 144, p95 644, max 60,229 (an appendix outlier) |
| Unique unigrams per Article | mean 91, p95 193 |
| Unique syllable bigrams per Article | mean 144, p95 343, max 15,742 |
| Vocabulary | 6,342 unigrams, 101,443 bigrams |
| (Chunk, term) pairs | 421k unigram only, **1.09M** unigram + bigram |
| Very common unigrams (df > 30% of Articles) | 69 terms, covering 149k postings (~35% of unigram postings) |

**Options compared** (sizes are estimates from the statistics above):

| | A. Postings table, one row per (Chunk, term) | **B. One sparse weight vector per Chunk (chosen)** |
|---|---|---|
| Corpus storage | ~70 MB (int term_id) to ~100 MB (text term) | **~10–15 MB** (weights + vocabulary) |
| One 300-page upload (~600 Chunks) | ~140k rows, ~8 MB | **~600 rows, ~1 MB** |
| Query | Per-term lookups; common terms pull thousands of rows; est. 10–30 ms | Score all ~4.6k Chunks, or GIN-filtered candidates; est. a few ms to ~10 ms |
| Corpus ingest write | ~1.09M rows | **~4.6k rows** |
| Recompute for corpus v2 | Rewrite ~1M rows | Rewrite ~4.6k rows |

**Design B:**
- **`bm25_vocab(term_id, term, df)`:** computed once from the frozen Corpus. It also stores `N` and `avgdl`.
- **A BM25 weight column on `chunks`:** `sparsevec` if pgvector ≥ 0.7 (check `select extversion from pg_extension where extname='vector'`). Otherwise use two arrays, `int4[]` term ids and `real[]` weights.
  - Weight = `idf · tf·(k1+1) / (tf + k1·(1 − b + b·dl/avgdl))`, with `idf = ln(1 + (N − df + 0.5)/(df + 0.5))`.
  - Defaults are k1 = 1.2 and b = 0.75, tuned on the Dev Set.
- **Terms:** syllable unigrams. In the bigram sub-arm, also syllable bigrams (`hợp_đồng`). Ingest and query must use the **same tokenizer**.
- **Query:** tokenize the Question, map terms to term_ids, then sum the weights per Chunk. Candidates may be pre-filtered with the existing GIN `tsvector` index. The scores feed the same SQL RRF function, so RLS still applies.
- **Statistics per store (decision 2026-10-15):** BM25 statistics (`N`, `avgdl`, `df`) are kept separately for each store.
  - The **Corpus statistics are frozen** with the corpus version (v1, v2).
  - Each **Notebook** keeps its own statistics, recomputed when its Documents change.
  - Scores from the two stores are fused by rank (RRF), never by raw BM25 value.
  - Risk: a Notebook with very few Documents gives unstable IDF. The fallback is to use Corpus statistics for small Notebooks `[ASSUMPTION: threshold set during build]`.
- **Guards:** cap the unique terms per Chunk below the `sparsevec` limit of 16,000 non-zeros. The chunker splits long Articles by Clause, which normally prevents the outlier.
- **Optional pruning arm:** drop the 69 very common unigrams. This saves ~35% of unigram postings with little expected effect on ranking. Measure it on the Dev Set before adopting.

**Required measurements at implementation** (to be recorded at the week-6 checkpoint and logged per run):
1. Storage: the size of the vocabulary table plus the weight column, against the estimate (~10–15 MB), and the remaining headroom under 500 MB.
2. Query latency of the BM25 leg and of the full RRF SQL function, p50 and p95 on the Dev Set.
3. Write time: Corpus ingest and one 300-page upload.
4. Quality: Recall@5 and MRR for V2a (`ts_rank_cd`) vs V2b (BM25), unigram vs unigram + bigram, and with vs without pruning.
5. If any measurement is far off its estimate, record the reason and revisit option A or an external engine for the Corpus only.


### A2. BM25 on Qdrant (current design, 2026-10-16)

**Correction, stated precisely.** Qdrant's sparse vector `modifier: idf` only ever applies the IDF factor; it never does term-frequency saturation or length normalization. Since 2026-11-04 the collection uses no modifier and the client sends IDF on the query side (see Query side below). It does not compute term-frequency saturation or length normalization. The client must therefore compute the document-side weight:

`tf · (k1 + 1) / (tf + k1 · (1 − b + b · dl / avgdl))`

with `k1`, `b` and `avgdl` kept **per collection**. Sending raw term counts would give TF-IDF, not BM25, so V3 sends only the saturated, length-normalized weights. There is no raw-count leg and no second sparse vector (V2a and V2b merged, 2026-10-16, §C).

- **Terms:** underthesea word-segmented tokens, NFC-normalized, through the one shared function (§A). Terms map to integer ids through a vocabulary table in Supabase `[ASSUMPTION: vocabulary table rather than hashing, to avoid collisions]`. The `syllable` tokenizer (syllable unigrams) remains a configuration value, but the `V2_syl` Dev run was removed on 2026-10-30.
- **Document side:** each Chunk's sparse vector holds the weight above for every term it contains. Defaults are k1 = 1.2 and b = 0.75, tuned on the Dev Set.
- **Query side (changed 2026-11-04):** `sparse_bm25` has no modifier; the client sends unique query term ids weighted by Lucene IDF `ln(1 + (N − df + 0.5)/(df + 0.5))`, computed from Supabase ready-chunk statistics of the searched collection; document weights are unchanged. Reason: Qdrant's own IDF counts soft-deleted point versions (qdrant#6735); see the architecture spine, AD-8.
- **`avgdl`:** recorded with the corpus version. Documents uploaded after a freeze use the stored `avgdl` until the next rebuild, which recomputes all weights without re-embedding `[ASSUMPTION]`.
- **Validation:** compare the ranking against the `bm25s` library on identical tokens on the Dev Set, and report the agreement before V3 is used for any claim.
- **Measurements to record at the week-6 checkpoint:** index size, query latency of the hybrid query (p50/p95 on the Dev Set), ingest write time, and Recall@5 and MRR for V0 vs V3 on the Dev retrieval gate (V3 bundles per-Article chunking with breadcrumb, the sparse leg, RRF, word segmentation and reranking). The former V1b vs V2 and V2 vs `V2_syl` comparisons were removed on 2026-10-30.

### A3. Corpus freeze, rebuild and sync check

- **Git state (updated 2026-10-20):** the repository was initialised and committed on 2026-10-19 (PRD OQ15 resolved). Git tags are the freeze record; the Test tier also requires the SHA-256 manifest of the corpus manifest and the question and split files (path, SHA-256, timestamp, its own hash stored in `corpus_versions` and in the run record) to match.
- **Freeze mechanism (designed):** a corpus version is a Qdrant snapshot, a git tag of the manifest (or that SHA-256 manifest), and a name. Afterwards Admins may keep uploading. Evaluation runs name the version, and the snapshot is restored into a separate collection for the run `[ASSUMPTION]`. The same endpoint and Rung config are used (PRD FR-24).
- **Snapshot kept in Supabase Storage (decision 2026-10-16).** Most of the retrieval state lives in Qdrant, so the snapshot stays part of the freeze. The snapshot file is also uploaded to Supabase Storage, because deleting the free cluster would otherwise lose it. A freeze is complete only when the file is uploaded and its checksum recorded. **Fallback:** rebuild from Supabase into the named collection, accepted only if the fingerprint matches. A review had recommended dropping the snapshot; the owner kept it (§F). Supabase Free caps a file at 50 MB: if a snapshot is larger, compress or split it, and check this in week 2 with the restore round trip.
- **Eval Document set: all 49 manifest Documents** (decided 2026-10-18; PRD OQ11/FR-39). The v3 question set was frozen on 2026-10-19 (1,566 items, `work/questions/eval_v2/FREEZE.sha256`); the corpus freeze date itself is still open (PRD OQ11).
- **Rebuild script:** recreates the collection from Supabase Chunks, text and embeddings, with no re-embedding. It also recomputes the sparse weights when `avgdl` changes.
- **Sync-check script:** compares Supabase Chunks with Qdrant points (ids and payload) and reports every difference. Run it after each upload, delete, replace and rebuild.
- **Lifecycle risk:** the free cluster is suspended after 1 week of inactivity and deleted after 4 weeks, so the rebuild script is also the recovery path.

### A4. Recorded options, not committed
- **pgvector + Postgres FTS or the SQL BM25 of §A1** as the search store, behind the `SearchIndex` interface, if Qdrant becomes unavailable or the free tier proves too small.
- **Keyword leg options tried earlier:** the `simple` config without `unaccent`, and `pg_trgm`. `unaccent` is unsafe for Vietnamese because it merges distinct words (unverified).
- **Syllable bigrams** as a sparse-term variant. Not adopted, since word segmentation is the default.

## B. Models (each behind an adapter)

All models are called via API and chosen by a bake-off in weeks 1–2. The table lists the starting candidates, not final choices.

| Role | Model |
|---|---|
| Generator, query rewriter | `deepseek-flash`. Batch eval runs off-peak |
| Grounding Check (offline: evaluation and monitoring; not on the production answer path since 2026-11-21) | `gpt-5.4-nano` with Structured Outputs. It comes from a different model family than the generator |
| Embedding | **Decided 2026-11-08 (owner): `Qwen/Qwen3-Embedding-8B` at 1024 dimensions via DeepInfra**, with a query-only instruction prefix (`embedding.query_prefix` in `models.yaml`). Evidence: the Dev bake-off `eval/runs/embed-bakeoff-2026-11-08.md` (Qwen beat BGE-M3 on every paired metric); the owner adopted it and retired OpenAI 3-large, overriding the bake-off rule's +0.02 threshold. Selection record `eval/runs/model-selection-2026-11-08.md`. 3072 dimensions were not tested |
| Rerank | rerank (Qwen3-Reranker-4B via DeepInfra; selection 2026-11-06). RRF-only is the baseline |
| Graders and eval judge | Two graders (PRD FR-28, changed 2026-10-30): the **AI judge**, which grades the whole sample of about 400 Claims, and **Vượng**, who grades a blind calibration sample of 50–100 Claims drawn from it. **Only Vượng's grades count as human grading.** The AI judge comes from a third model family, different from both the generator and the offline Grounding Check (it may be a Claude model if the Grounding Check model is not Claude; from 2026-11-21, D9, it is a Claude Code subagent on a clean context, and it must reach kappa ≥ 0.6 against the owner's blind labels or the ~400 AI-graded Claims are not used). It is chosen in the bake-off by a selection rule written before the run `[ASSUMPTION]`; its model id and rubric hash are logged with each verdict; it is reported with human–AI agreement (Cohen's kappa on the calibration sample); and it also grades long free-text answers and gives the second opinion in key-fact checks (§E2). Registered trust threshold: kappa ≥ 0.6 `[ASSUMPTION]`. RAGAS faithfulness also uses a model different from the Grounding Check |

**Model risks and switch rules:**
- **DeepSeek JSON risk.** DeepSeek JSON mode is not schema-strict and can return empty content. This is why the checker runs on OpenAI with Structured Outputs. All structured generator output (Question Parts, Claims) must be validated, retried once, and logged.
- **Runner-ups.** If needed, the generator falls back to `deepseek-v4-pro` and the checker to `gpt-5-mini`.
- **Switch trigger for the checker.** Switch if `gpt-5.4-nano` disagrees with Vượng's labels on more than about 15% of Claims. This is measured through PRD FR-28.
- **Vietnamese evidence.** The offline checker is unvalidated on Vietnamese, and per-model Vietnamese scores were not retrievable. FR-28 agreement is the first evidence.
- **Staleness.** Refresh prices and model names before acting on them after 2027-04.

**Budget:** about 20–30 USD for all of Project 3. Cost was not a deciding factor in the forge: embedding came to under 1 USD, and rerank to under 3 USD per month. The evaluation cost model and the budget table are in §E5.

## C. Ablation Ladder

The ladder is **cumulative** and matches PRD §4. Each Rung adds one component to the previous Rung, so its **primary change** is one component. Secondary factors still move with it, for example chunk count, context size and prompt text, and they are listed in the table below and logged per run. Model, temperature (0) and corpus fingerprint stay fixed, and each run logs its config, commit and results.

- **Reporting protocol (owner decision 2026-10-30, PRD §4).** Four comparison points are reported on the Test Set: **B0, V0, V3, V5** (V5a and V5b). **Updated 2026-11-21 (owner decision, `sprint-change-proposal-2026-11-21.md`): the four points are B0, V0, V3 and V6; V5a/V5b is the ablation of claim removal.** **V1a, V1b and V2 were removed** (second reduction, same day): they would only attribute small gains to single components, which is no longer measured, so they are not built or indexed. V3 carries their components. `V2_syl`, `V1a_nofeat` and Baseline Arm B2 are removed too. The V3 row below lists the secondary factors of the whole bundle.

- **V6 (production, decided 2026-11-21):** V3 + `abstain_prompt` (the B-prompt generation prompt and its per-part `insufficient` field) + deterministic Citation resolution; `grounding=off`. `prod` is an alias of V6. The displayed Citation is the generator's reference, kept only if the Chunk was retrieved and is in force on `question_date`; a Claim with no resolvable Citation is not shown and its part becomes a Gap Statement. The Answer Status comes from deterministic facts (PRD FR-17).
- **V6_shadow (eval-only):** V6 + `grounding=shadow`. The Grounding Check runs and logs verdicts without changing claims or Citations. Drafts are identical to V6's through the stage cache, so it supplies checker verdicts on the exact answers V6 shows, for the human-agreement diagnostic (Story 4.5).
- **V5a vs V5b (ablation of claim removal):** V5a runs the Grounding Check on the draft answers (see Production features below) and only observes (nothing is removed, so the displayed answer equals the draft). V5b acts on the same drafts: it removes failed Claims and adds Gap Statements, Answer Status and refusal. SM-1 and SM-12 before and after V5b are therefore measured on identical drafts. V5b is no longer the production preset; the Dev evidence that moved production to V6 is in PRD §4 and the sprint change proposal.
- **Baseline Arm B0 (closed-book):** the generator answers with no retrieval. It sits outside the ladder and shows how much of the result comes from model memory, since ALQAC and the statutes are public.
- **Baseline Arm B-thr (retrieval-score threshold refusal; decided 2026-10-18, PRD FR-38):** the V3 pipeline plus a gate after rerank. If the top reranked score of the Question is below a threshold, the answer is Refused without calling the generator; otherwise it is answered as V3. The threshold is tuned on the Dev Set only. **Tuning rule:** sweep every distinct top-1 reranked score on Dev as a candidate threshold, predict *refuse* when the score is below it, and keep the threshold that maximizes the F1 of refusal, with Dev unanswerable questions as the positive class and Dev answerable questions as the negative class. Ties go to the lowest threshold, which refuses less `[ASSUMPTION]`. Partial-gold questions are left out of the tuning `[ASSUMPTION]`. The sweep is offline on the cached rerank scores (`stop_after=rerank`), so it makes no LLM call. The value is written into the `B_thr` preset and frozen with the Dev/Test boundary. Inspired by the AnythingLLM query-mode refusal. Because the gate only decides whether later stages run, B-thr reuses V3's cached drafts for the questions it lets through, so its extra LLM cost is about zero.
- **Baseline Arm B-prompt (prompt-only abstention; decided 2026-10-18, PRD FR-38):** the V3 pipeline with a different generation prompt that tells the model to say "không tìm thấy trong các văn bản đã tra cứu" when the documents are insufficient. There is no per-Claim check (grounding off). The generator reports the case in a structured per-part field, not by string match `[ASSUMPTION]`, and the pipeline turns it into a Gap Statement. Retrieval and rerank come from the cache; generation is new, so the cost is about one Dev run and one Test run.
- **Why B-thr and B-prompt (the committee question "why not just a prompt or a threshold?"):** they are the cheapest ways to get a refusal behaviour. On Dev, V5b's SM-2 was no better than B-prompt's (93% vs 56% correct refusal), so the Grounding Check is not needed for refusal and production is V6 (2026-11-21). The pre-registered comparisons (D8) are V6 vs B-prompt, V6 vs B-thr, V6 vs V5b and V5b vs V5a on SM-1, SM-2, SM-C1, SM-11 and SM-12, with paired bootstrap 95% CIs; Dev for tuning, Test once. (Before 2026-11-21 they were V5b vs B-thr and V5b vs B-prompt.) Neither arm is a Rung and neither is the `prod` preset.
- **Fixed token budget across V0 and V3:** the generator receives the same fixed context token budget at V0 and V3. Chunks are added in rank order until the budget is full. Context size therefore does not confound chunking, and the number of Chunks that fit is allowed to differ. From V3 on, the same budget stays the default, and any Rung that must change it records the change in this table and in the run config.
- **Production features** (PRD FR-11 part split, FR-13 Cross-reference following, FR-15 exception prompt, FR-18 version selection) are switched on at the **earliest Rung where they can run, and stay on** from there (decision 2026-10-15). V5a and V5b therefore isolate the Grounding Check alone; V6 isolates prompt-based abstention with deterministic Citation resolution.
  - FR-11 and FR-15 are generation-side, so they are on from **V0**.
  - FR-13 and FR-18 need per-Article Chunks and Article metadata, so they are on from **V3**. The question-date window filter (PRD FR-37) belongs to FR-18 and is on from V3 too. V0 and B0 apply no status filter, but the Effective Status of every cited Document at the question date is still computed from its dates and logged, so SM-6 can be scored at V0.
  - B0 has no retrieval, so it has FR-11 and FR-15 only.
- **V1a feature-off run: removed 2026-10-30** (FR-13 and FR-18 were pre-cut on 2026-10-22, and V1a itself no longer exists).
- **Per-stratum reporting at every Rung:**
  - FR-18 mainly affects the version-trap Questions (at least 30 after PRD FR-36).
  - FR-13 mainly affects comparison and exception Questions.
  - Recall on ALQAC Questions depends almost entirely on chunking.

  Results are reported per stratum, so each contribution is visible without adding Rungs.

| Rung | Primary change | Secondary factors that also change | Production features on |
|---|---|---|---|
| B0 | No retrieval (closed-book Baseline Arm) | Context tokens 0; chunk count 0; prompt delta: closed-book instruction, no Citations to retrieved text | FR-11, FR-15 |
| V0 | Fixed-size chunks, vector search only | Reference point. Chunk size is fixed, so Chunks may cut across Articles; context fills the fixed token budget; candidate pool = top-k vector hits; reference prompt | FR-11, FR-15 |
| V3 | One Chunk per Article with hierarchy breadcrumb (long Articles split by Clause, tiny ones merged, PRD FR-2); hybrid search in Qdrant: dense vector + one BM25 sparse vector `sparse_bm25` (document weights computed client-side, §A2; query-side IDF from Supabase statistics, no modifier), fused with RRF through the Query API; rerank API. **Replaces V1a, V1b and V2 (removed 2026-10-30; V2 was itself merged from V2a and V2b on 2026-10-16)** | **Bundles many changes versus V0:** Chunk count and length distribution change and the breadcrumb lengthens embedded text, so fewer or more Chunks fit in the fixed budget; display text is a whole Article carrying the breadcrumb; a sparse leg, RRF fusion and word-segmented tokens on that leg (candidate pool = union of two lists before fusion, one extra query leg); the pool is widened before reranking and cut to the final top-k; added latency and cost; degraded mode when the rerank API fails (PRD FR-23); FR-13 and FR-18 (date window) switch on. The changes are not separated inside the ladder, and the report says so | FR-11, FR-13, FR-15, FR-18 |
| V4 (thesis phase) | Query rewrite, including follow-ups | Extra LLM call; prompt delta for the rewrite; replaces the minimal follow-up handling of PRD FR-19; latency and tokens | FR-11, FR-13, FR-15, FR-18 |
| V6 (production; `prod` alias) | V3 plus the abstention prompt and deterministic Citation resolution; `grounding=off` | Prompt delta and one structured per-part field (as B-prompt); displayed Citations are the generator's, kept when they resolve, so a Claim may be hidden and its part become a Gap Statement; Claims carry `verdict=unchecked`; no checker call, so no per-answer checker tokens or latency | FR-11, FR-13, FR-15, FR-18 |
| V6_shadow (eval-only) | V6 plus `grounding=shadow` | One checker pass for logging; displayed text identical to V6; drafts identical through the stage cache | FR-11, FR-13, FR-15, FR-18 |
| V5a (ablation) | Grounding Check on the same drafts, observe only | Extra check calls add latency and tokens; Claim-to-Part attribution is logged. Displayed text is unchanged. Drafts are identical to the previous Rung's | FR-11, FR-13, FR-15, FR-18 |
| V5b (ablation) | Claim removal, Gap Statements, Answer Status, refusal | Displayed text changes (removed Claims, Gap Statements, Trust Summary); retrieval with no candidate refuses without calling the generator; same drafts as V5a | FR-11, FR-13, FR-15, FR-18 |
| B-thr (outside the ladder) | V3 plus a refusal gate on the top reranked score | Gate threshold tuned on Dev; a refused Question skips generation; grounding off; Question-level only, so no ⚠️ | FR-11, FR-13, FR-15, FR-18 |
| B-prompt (outside the ladder) | V3 plus an abstention instruction in the generation prompt | Prompt delta and one structured per-part field; grounding off; no per-Claim check | FR-11, FR-13, FR-15, FR-18 |

In the thesis phase V6 sits on top of V4 instead of V3 as the preset `V6_v4` (the `prod` switch target; it replaces `V5b_v4`), and the V5a/V5b ablation stays as `V5a_v4` and `V5b_v4`.

**Paired comparisons.** Rungs and Baseline Arms are compared on the same questions, never as separate samples.
- **Binary outcomes** (for example an Article hit, an exact-match answer, a supported Claim, a correct refusal): McNemar's test on the discordant pairs. Use the exact version when there are few discordant pairs.
- **Continuous outcomes** (for example MRR, token-overlap score, latency, cost): paired bootstrap over questions, with the resample count and seed recorded. Claim-level metrics resample by question, since Claims from one answer are not independent.
- Each comparison reports the paired difference with a 95% CI, as in PRD FR-27 and SM-9. The compared pairs are fixed in advance (changed 2026-10-30; changed again 2026-11-21, D8): V6 vs B-prompt, V6 vs B-thr, V6 vs V5b, V5b vs V5a, the ladder pairs V0 → V3 → V6 and each of V0, V3 and V6 against B0 (SM-1, SM-2, SM-C1, SM-11, SM-12; PRD FR-38). Checker vs human labels is a diagnostic, not a system comparison. No other pairs are tested on the Test Set. On Test each pair has one confirmatory test in a Holm family of 8 (§E2, sample-size and reporting rules); V6 and B-prompt share flags and config hash, so V6 vs B-prompt is an identity check, not a measure of Citation resolution (corrected 2026-12-01). The 2026-10-30 pairs (adjacent points in V0, V3, V5a, V5b; V5b against B-thr and B-prompt) stay in this record.

Contextual retrieval in the Anthropic style is used only if the error analysis after V3 shows Chunks missing context, and then only on Cross-referencing Chunks. The risk is that the LLM writes the wrong context, such as the wrong version or the wrong referenced Article. This error is hard to reproduce, so audit it whenever the technique is used.

**Candidate extra arms from the source-level deep-dive** (`research/rag-repos-deep-dive-node-vs-python-2026-10-14/research.md`). None are committed:

- **RAGFlow "laws" chunker** (`title.go`, `hierarchy.go`). It detects heading levels with a regex ladder and builds a title tree. This is a recipe for the V3 Vietnamese chunker, which needs Vietnamese patterns (Phần/Chương/Mục/Điều/Khoản/Điểm). RAGFlow has Chinese and English patterns only.
- **RAGFlow citation insertion** (`citation.go`). It matches sentences to chunks by embedding similarity. Use it as a cheap baseline to compare against the V5 Grounding Check, which shows what V5 adds.
- **AnythingLLM retrieval-floor gate.** It refuses when the top similarity falls below a floor (0.25 there). AnythingLLM itself has no grounding check. **Adopted on 2026-10-18 as the Baseline Arm B-thr** (PRD FR-38), with a tuned threshold on the reranked score.
- **LightRAG.** Borrow the idea of Cross-reference edges, but extract them with a regex on "quy định tại Điều X" rather than with an LLM. Its LLM extraction costs roughly 2–3× corpus tokens. Its retrieval modes could serve as thesis-phase arms.
- **PageIndex.** Its full agentic tree search is slow. A single-call "pick Articles from the table of contents" arm is a cheap thesis-phase experiment.
- **Docling `HierarchicalChunker`.** It keeps a heading path per chunk, which is the reference design for the V3 breadcrumb.

## D. Backend language and upload path (decision 2026-10-16: Python FastAPI backend, Next.js frontend)

The earlier Node/TS-vs-Python comparison is kept below as the evidence behind the decision. The old Options A and B are not chosen. The chosen shape is the old **Option C** (Python backend + Next.js frontend), now on Cloud Run instead of competing with Vercel Hobby.

**Evidence summary (original):** the net scorecard was about zero. The app side favoured TS (streaming UI, Vercel deploy, one codebase). The offline side favoured Python (parse quality, eval tooling, research code).
- **Language-neutral:** API calls to embed, rerank and generate; structured outputs (zod vs pydantic).
- **Python stronger:** parse quality (PyMuPDF, Docling, MinerU, Marker); eval tooling (ragas, deepeval); research code; Vietnamese word segmentation (the JS libraries are abandoned, and underthesea is Python).
- **Why Python now:** one language for all RAG logic, so the eval harness calls the same code the UI calls (PRD FR-24, FR-32).

**Uploads of 50 MB (PRD FR-6) against request limits** (Vercel Hobby 4.5 MB request body; Cloud Run has its own request size limit, to be verified):
- The Admin's browser uploads straight to Supabase Storage, for example through a signed upload URL, and never through a Vercel function.
- The browser then calls FastAPI with the storage path and the metadata. FastAPI verifies the JWT and role and starts ingest as a background task or a job. Whether Cloud Run background work needs CPU always allocated, or a separate Cloud Run job, is decided in architecture.
- Progress and the final *ready* or *failed* state are written to Supabase and read by the UI.

**Streaming decision (PRD FR-10):** stream status steps and the list of retrieved Articles. Release the answer only after generation, deterministic Citation resolution and composition (the Grounding Check is not on this path, 2026-11-21). Answer tokens are never streamed.

**Superseded options (original text, condensed):**
- Option A, all-TS with a hosted parse API: not chosen.
- Option B, TS app + Python Docling worker: not chosen. Docling remains a candidate for thesis-phase table handling.
- Option C, Python backend + Next.js frontend: **chosen**.

## E. Evaluation contract (one endpoint, one schema)

- Eval in `eval/` (Python, run with uv) calls **the exact endpoint the UI calls**, with the same Rung config. There is no separate eval path.
- A debug flag on that endpoint may additionally return the retrieved Chunk IDs with `(law_id, article_id)`, for Recall@k. It adds data only.
- Each record holds: answer, Question Parts, Claims and verdicts (with Part attribution), Answer Status, degraded flag, Citations, per-stage timings (§E3), token counts, parse-failure counts (§E6), Rung config, code commit and corpus version. Retrieved Chunk IDs appear only with the debug flag.
- The schema is defined once, as Pydantic models. FastAPI exposes it as OpenAPI, and TypeScript types are generated from that. Python eval imports or validates against the same models. A schema version field is required.
- The frontend never edits the answer. Labels and Citations are decided by the backend.
- Eval results go to the Supabase `eval_runs` and results tables. Every answer, from the UI or from eval, is also written to the pipeline log with its Rung config, commit and corpus version.
- Python eval never re-implements chunking, retrieval or prompts, because it would then measure a different system.

### E1. Splits, tiers and cluster build (PRD FR-30, FR-33)

**Leak found 2026-10-16** (review `03-question-set-audit.md`, checked on the files):
- `pdf_set.json` is split by question type and seed 42, not by Article. 130 of 630 gold Articles occur on both sides (194 of 360 Dev questions and 269 of 731 Test questions touch one). There are 609 connected components over the 1,091 questions (largest 15), so a cluster split is feasible.
- 81 near-duplicate ALQAC pairs exist (token Jaccard ≥ 0.85), 43 of them across the boundary.
- `civil/*` were re-split independently, so there are two Dev definitions: 78 of 120 ALQAC questions in `civil_dev` are Test in `pdf_set.json`, 74 of 235 in `civil_test` are Dev, and 17 of the 30 ALQAC smoke questions are Test. The repeated 20%-per-year interest topic (Điều 468) spans everyday, follow-up and version items.
- `schema.py` accepts only `dev` and `test`, so `smoke` and `probe` values fail validation.

**Cluster build (a script in `eval/tools/`):**
1. Nodes are questions. Edges join questions that share a gold `(law_id, article_id)`, that are near-duplicates (token Jaccard ≥ 0.85), or that a human marks as the same repeated topic. Connected components are the clusters.
2. Derived items inherit the cluster and side of their source: paraphrases (`paraphrase_of`), the turns of one follow-up conversation, version pairs.
3. Clusters are assigned to sides by a seeded shuffle stratified by `answerability` and `type`. The scarce trust strata (unanswerable, partial, version, compare/exception) are split about half and half so the Test side can report them.
4. Outputs: `split_manifest.json` (question id → side, cluster id), the seed, the script hash, and the file's SHA-256, all committed. The verification script fails on any shared gold Article, shared cluster, near-duplicate pair across the boundary, or smoke item outside Dev.
5. Freezing: the split is tagged in git; the Test tier refuses to run without the `freeze-test-*` tag (architecture AD-15) and also requires the SHA-256 manifest of the split and question files to match (architecture AD-10).

Bootstrap resampling for retrieval is by cluster, because the effective sample is about 40% smaller than the question count.

| Tier | Questions | LLM calls | Runs | Count |
|---|---|---|---|---|
| Smoke | 20–30 from the Civil–Family slice of the Dev side, stratified (ALQAC, unanswerable, version, compare/exception, partial, everyday, follow-up), ids frozen | none in the retrieval-only form; yes in the end-to-end form | every change; end-to-end only when generation, grounding or prompts change | 24 (ids frozen) |
| Dev | retrieval stages: all 527 Dev-side questions; LLM stages: the 231 Civil–Family Dev items plus the 27 Dev unanswerable items outside the slice (SM-2, OD-3) | yes | Rung milestones (full ladder) | 527 retrieval / 258 LLM |
| Retrieval gate | the full Dev side (527 questions) | none (`stop_after=retrieve`, cached split) | every change, nightly | 527 |
| Test | retrieval: all 1,039 Test-side questions; LLM stages: the 441 Civil–Family Test items plus the 39 Test unanswerable items outside the slice (SM-2, OD-3) | yes | once, retrieval included (PRD FR-29) | 1,039 retrieval / 480 LLM |

**Legal reference date and scopes (decided 2026-10-18, PRD FR-39).** The set describes the law as of 2025-06-01; every frozen item carries an explicit `question_date`. Retrieval-only runs use every question (Dev 527, Test 1,039); runs that call an LLM use the Civil–Family slice (672 items: Dev 231, Test 441), whose Test trust strata are 24 unanswerable, 23 partial, 22 exception, 22 version and 18 compare items. Version items also carry a `retrieval_expectation` (Documents/Articles that must or must not appear as current law), scored with no LLM call at `stop_after=retrieve`.

**Frozen question set (2026-10-19).** 1,566 items: Dev 527, Test 1,039, smoke 24 (a Dev subset). The Civil–Family slice used for LLM runs is 672 (Dev 231, Test 441); per type Dev/Test: ALQAC 125/260, everyday 20/43, follow-up 14/29, unanswerable 16/24, partial 15/23, exception 16/22, version 16/22, compare 9/18. Per type, source and domain: `work/questions/README_eval_v2.md` (v3 update). The leak figures above describe the files before the re-split.

### E2. Metric computation (trust, accuracy, retrieval)

**Retrieval.** The gold unit is the set of `(law_id, article_id)` pairs. A returned Chunk covers every Article in its `article_ids`. Recall@k = distinct gold Articles covered by the top k / gold Articles, averaged over answerable questions; MRR uses the first rank that covers a gold Article. Reported per question type and per stage (dense, sparse, fused, rerank, and the context after cross-reference expansion and the token budget), with Wilson CIs on hit@k and McNemar for paired hit@k. The earlier file-plus-page-overlap mode stays only as a secondary diagnostic, because one page often holds several Articles.

**3×3 outcome matrix.** Gold `answerability` is crossed with the system's `answer_status`:

| gold \ system | refused | partial | fully |
|---|---|---|---|
| answerable | false refusal (SM-C1) | under-answer | correct |
| partial | over-refusal | correct | over-claim |
| unanswerable | correct refusal (SM-2) | leakage | leakage (worst case) |

**Formulas.** "Displayed" means shown to the user (Claims with a resolvable Citation at V6, grounded Claims at V5b, all draft Claims at V5a). SM-1 is measured on the Claims V6 shows (PRD §11).

| Metric | Numerator / denominator | Source |
|---|---|---|
| SM-2 correct refusal | gold unanswerable and status refused / gold unanswerable. Leakage = the rest, with `fully` reported apart | matrix |
| SM-C1 false refusal | gold answerable and refused / gold answerable. The partial-gold refused row is reported separately | matrix |
| SM-C2 | answers with status partial / all answers | matrix |
| SM-1 | Claims graded unsupported or contradicted / AI-graded displayed Claims (human-calibrated on a sample). Per-answer rate is secondary | grading file |
| SM-5 | Citations graded correct (the cited Chunk contains the supporting text, at Clause level) / graded Citations. Citation recall = rule sentences with a Citation / rule sentences | grading file; scripted check that the cited Article is a gold Article |
| SM-6 | Citations to a Document that is not in force at the answer's logged `question_date` (every frozen item has one; default 2025-06-01, PRD FR-39), with no Version Note / all Citations. "Not in force" = `expiry_date` before the date, or `effective_date` after it; the manifest `role` is never used. Also the version stratum: the cited Document is the gold one and not `distractor_evidence` | script over the Citation log and `documents` dates |
| SM-7 | exception items whose displayed Claims neither cite `exception_article` nor cover its key fact / exception items answered | script plus human check |
| SM-10 | split: gold parts matched by exactly one system Part / gold parts; attribution: Claims placed on the right part / Claims, on a sample of about 50 answers | script alignment (token overlap with the gold part text and key facts, greedy one-to-one) plus human check |
| SM-11 | gold parts with `answerable=true` that receive a `part_not_found` Gap / gold parts with `answerable=true` (a single-part answerable question counts as one part). `claim_dropped` Gaps are reported separately | script on per-part gold |
| SM-12 | gold `key_facts` covered by displayed Claims / gold `key_facts` of answerable parts, at V6, and in the ablation at V5a (drafts) and at V5b | scripted match |

**Question date and status at scoring (PRD FR-37).** Every run row carries the `question_date` the pipeline used (the item's value; every frozen item has one, default 2025-06-01, PRD FR-39). SM-6, the version stratum and the gold-in-force check all compute a Document's status from `effective_date`, `expiry_date` and `replaced_by` at that date. Retrieval credit goes to the gold `(law_id, article_id)` of the item, never to a Document because of its `role`. A check script fails when a gold Document is not in force on the item's date (except `depends_on_text_signal` items, whose key facts must carry the Version Note facts) or a `distractor_evidence` Document is.

**Baseline comparisons (PRD FR-38).** SM-1, SM-2, SM-C1, SM-11 and SM-12 are computed for B-thr and B-prompt exactly as for the Rungs. B-thr shows V3's Claims for the questions it lets through, so its SM-1 reuses the V3 grades on those Claims; B-prompt has its own Claims, which join the blind grading sample drawn with the same seed. If grading capacity is short, B-prompt's SM-1 is reported with its CI and not claimed (PRD §7, slip item 7). B-thr gates per Question, so a partial-gold question can only be answered or refused whole, and its leakage and over-claim cells are read from the 3×3 matrix.

**Answer correctness.** Per question, key-fact coverage = key facts found in the displayed Claims / key facts. The scripted match works on NFC-normalized text, numbers, durations and legal terms. Where the script and the AI judge disagree, the AI judge decides and the disagreement count is reported; Vượng reviews the disagreements that fall inside his calibration sample. "Correct" means all key facts covered and no contradicted Claim `[ASSUMPTION]`; coverage is also reported as a fraction. ALQAC true/false and multiple-choice use exact match (Eval Mode).

**Grading tool (`eval/grading/`).** `sample.py` draws the sample with a published seed, stratified by Answer Status, and picks the calibration sample (50–100 Claims) from it with the same seed. It writes a **blind** per-Claim file (CSV or JSON) with: `sample_id, claim_id, question_id, part_id, claim_text, citation_chunk_ids, cited_article_text`, and empty grade columns: `grader_id, claim_label (supported | partially_supported | unsupported | contradicted), citation_label (correct | incorrect | not_applicable), note`. The Rung, the runtime verdict and the other grader's labels are kept in a separate key file and joined only after grading. The AI judge writes the same columns with `grader_id = ai_judge:<model>` for the whole sample, plus the model id and rubric hash; Vượng's calibration file uses `grader_id = human:vuong` and is graded without seeing the judge's labels. `agreement.py` computes human–AI Cohen's kappa on the calibration sample (n, CI, before any disagreement is looked at), split into false-pass and false-fail, and human–Grounding-Check agreement (checker verdicts from the V6_shadow run; a diagnostic, not a system comparison). The human–human kappa was removed on 2026-10-30. Parse failures (§E6) never appear as a label.

**Sample-size and reporting rules.**
- Proportions get Wilson 95% CIs. Differences between Rungs or arms get paired bootstrap 95% CIs, resampled by question (by Article cluster for retrieval).
- A zero-event result is written "0/N, upper bound ≈ 3/N (rule of three)", never "= 0".
- Per-stratum results (version, compare/exception, partial, follow-up, paraphrase) are descriptive. Comparing adjacent Rungs is supported only on the retrieval gate and on pooled trust metrics.
- Claiming SM-1 ≤ 5% needs about 400 AI-graded Claims and the registered calibration threshold met (11 unsupported in 400 has a Wilson upper bound ≈ 4.9%; 7 in 250 stays above 5%). At about 4–6 Claims per answer that is roughly 70–100 answers. With fewer Claims, fewer than 100 calibration Claims, or a calibration below the threshold, SM-1 is reported with its CI and not claimed (`sm1_claimable=false`). The Test SM-1 sample is drawn from the V6_shadow Test run (Story 4.6b), not from the Story 4.5 Dev sample.
- **Confirmatory pairwise tests on Test (owner 2026-11-24, synced 2026-12-01; PRD §11):** one Holm family of 8 at α = 0.05: V6 vs B-thr on SM-2; V6 vs V5b on SM-12; V5b vs V5a on SM-C1; V0 → V3 on SM-12; V3 → V6 on SM-2; V0, V3 and V6 each vs B0 on SM-12. p-values: exact McNemar for SM-2 and SM-C1; for SM-12 a paired bootstrap p = 2·min(P(d ≤ 0), P(d ≥ 0)) over the same 10,000 paired draws as the CI (seed 0), floored at 1/(B+1). V6 vs B-prompt is an identity check outside the family (0 discordant Answer Statuses expected). CIs are unadjusted 95%. The other pair × metric cells are reported with CIs and carry no confirmatory claim.
- Unanswerable: the frozen set has 106 items (Dev 43 / Test 63), with 40 in the Civil–Family slice (Dev 16 / Test 24). **SM-2 scope (decided 2026-10-20):** all 63 Test items (Wilson 95% CI at p ≈ 0.85 about ±9 points) plus the 43 Dev items for tuning — a scoped exception to the FR-39 Civil–Family LLM scope, recosted in §E5.
- The checker–human mismatch check (switch trigger in §B) needs at least 150 labelled Claims in week 2 for about ±7 points. From 2026-11-21 the checker verdicts for the graded sample come from the V6_shadow Dev run (Story 4.5); 100 owner-graded Claims give about ±6 points, so report intervals and do not overclaim. Decision rules D9 are in PRD §11 (SM-1).

### E3. Latency measurement (PRD NFR-2)

- **Per-stage timings** in `usage.timings_ms` and the pipeline log, monotonic server clock: `lang_check, split, tokenize` (word segmentation), `embed` (query embedding), `qdrant, hydrate, xref, rerank, gate (B-thr only), context, generate_ttft` (time to first token of the generator, measured on the provider stream even though answer text is never streamed to the client), `generate` (total generation), `ground, compose, total` (end to end), plus `tokens_in`/`tokens_out` per LLM stage and `cache_hit`. The time to the first `status` event is logged as well.
- **Method:** sequential requests (concurrency 1) against the deployed Cloud Run backend, stage cache off, at least 30 requests (owner 2026-11-03: reduced from 100), UTC time recorded (DeepSeek peak hours matter). Failed and degraded requests are counted and excluded from the percentiles. Report p50, p90 and p95.
- **Cold start** is measured separately: scale to zero, then time `/healthz` and the first status event, about 10 times. It is not part of p50 or p95.
- **Targets** are set from the week-4 measurement. Until then p50 ≤ 20 s is the initial assumption and there is no p95 target. A back-of-the-envelope sum of the stages gives about 12 s `[ASSUMPTION: unmeasured]`.
- A per-Rung table of Δ latency, Δ tokens and Δ USD is produced by `eval/cost_latency.py` (SM-9).
- **Production path (2026-11-21):** the `prod` preset (V6) has no `ground` stage, so the production budget has no checker call, no checker tokens and no checker latency per answer; the `ground` timing exists only in evaluation runs (V5a, V5b, V6_shadow).

### E4. Cost-controlled runner and cadence (PRD FR-34)

- **Stage cache** in a Supabase `stage_cache` table, honored only with `X-Eval-Key`. Key = (stage, hash of the config fields that affect that stage and every stage before it, question id, corpus version), plus the resolved `question_date` for the stages from retrieval on (the Question-Part split does not depend on it). The fields of the B-thr gate enter only the gate's own key, not later keys, because the gate only decides whether later stages run. Cached stages: Question-Part split, query embedding, the dense and the sparse retrieval leg (top 100 each), rerank, generate, ground. Prompt hashes and model ids are part of the prefix hash of the stage they feed. Changing generation prompts therefore leaves retrieval cached. Temperature 0 plus a cached draft means a rerun costs nothing; because DeepSeek is not strictly deterministic, a cached draft is treated as the draft of record.
- **`stop_after=retrieve`** (also `rerank`, `context`) ends the pipeline early. The Question-Part split is cached, so retrieval-only runs make no LLM call. RRF `k` and pool sizes are swept offline on the saved top-100 legs; `k1` and `b` are swept with `bm25s` and applied by one rebuild.
- **V5b replays V5a:** drafts and verdicts are cached by (draft hash, chunk-set hash), so V5b costs no model call. **V6 and V6_shadow share drafts:** the `grounding` mode does not enter generate's cache key, so V6_shadow replays V6's drafts (and B-prompt's generation, where the prompt hash matches) and pays only one checker pass.
- **Cadence:**

| When | What | LLM? | Approx. cost |
|---|---|---|---|
| every change | unit tests, `sync_check`, OpenAPI diff, retrieval gate (full Dev, retrieval-only) | no | ≈ 0 |
| change to generation or grounding code or to prompts | end-to-end smoke (20–30 Dev questions) with cache | yes | ≈ 0.1–0.3 USD per run |
| nightly, off-peak | retrieval gate on the current config | no | 0 when the pool is unchanged |
| weekly from week 5 | V6 regression (V5 until 2026-11-21) on a stratified Dev subset (about 100 questions); p50/p95 on Cloud Run; draw 20–30 Claims for the AI judge, of which Vượng grades a subset toward the calibration sample | yes | ≈ 0.5 USD |
| each reported comparison point (V0, V3, V6; B0; V5a/V5b as the ablation) | the full Dev run of that point, paired against the previous point and B0; RAGAS (milestones only) | yes | ≈ 0.5–1.2 USD per point |
| after V3 and V6 are stable | B-thr threshold sweep on cached Dev rerank scores, then the B-thr and B-prompt Dev runs (B-prompt regenerates, B-thr replays V3) | B-thr no; B-prompt yes | ≈ 0 and ≈ 0.25 USD |
| week 2 | bake-offs and at least 150 labelled Claims for the checker check | yes | ≈ 2 USD |
| once | Test, retrieval included, plus RAGAS and judging | yes | ≈ 3.9 USD plus ≈ 1 USD grading (optimized) |

- **DeepSeek off-peak:** batch runs go in the evening and at weekends. The review read the official page as peak = 01–04 and 06–10 UTC, Monday to Friday (about 08–11 and 13–17 Vietnam time), at twice the off-peak price; re-check the page before a large run `[ASSUMPTION]`. The runner warns when it starts in a peak hour.
- **Batch APIs** are used only for judge and RAGAS calls. Grounding is not batched, because evaluation must go through the real endpoint.

### E5. Cost model and budget

Assumptions, measured at the week-4 checkpoint (all `[ASSUMPTION]` until then): an Article ≈ 450 tokens, fixed context ≈ 4,000 tokens, system prompt ≈ 800, about 1.5 Parts and about 6 Claims per question, reasoning off for generator and checker. Per question, the ladder of 11 configurations (B0, B2, V0, V1a, V1a feature-off, V1b, V2, V2_syl, V3, V5a, V5b) costs ≈ 0.022 USD at list price and ≈ 0.013 USD optimized. Replacing V2a and V2b by V2 and V2_syl keeps the configuration count, so the totals do not change. **Superseded 2026-10-30:** the LLM configurations are now B0, V0, V3, V5a and V5b (V1a, V1b, V2, B2, `V1a_nofeat` and `V2_syl` are removed). The figures in this section were computed for 11 LLM configurations, so they now **overstate** the cost; they have not been recomputed and are re-estimated at the week-4 checkpoint (PRD OQ10). The table is recalculated on 2026-10-19 from the frozen counts: LLM stages run only on the Civil–Family slice (Dev 231, Test 441), smoke is 24, and retrieval stages run on the full Dev side (527) at a per-item cost that is small next to generation (the gate is retrieval-only and cached). Every value in the table is an **estimate**; the token and price assumptions are unchanged. B-thr and B-prompt (added 2026-10-18) are outside the 11-configuration count; they are costed in row BL. If the context grows from 4k to 8k tokens the cost rises about 55%. **Update 2026-11-21:** production (V6) makes no checker call per answer. The Dev run of V6 costs about zero generate calls through the stage cache (same drafts as B-prompt where the prompt hash matches), and V6_shadow adds one checker pass over those drafts. The per-question figure above still includes a checker call for V5a/V5b, which remain only as the ablation; the budget is not recomputed here and is re-estimated at the week-4 checkpoint (PRD OQ10).

| # | Item | Unoptimized (USD) | Optimized (USD) | Note |
|---|---|---|---|---|
| A | Bake-offs, weeks 1–2 | 2.3 | 1.9 | off-peak DeepSeek; rerank sample follows the Civil–Family Dev slice (231) |
| B | Retrieval: rerank sweeps and the V3 gate (twice) | 4.9 | 2.0 | rerank cache; sweep on the 231 Civil–Family Dev items, gate twice on the full Dev side (527), replacing the former 780-question gate |
| C | Dev ladder, 3 full passes | 15.2 | 5.0 | 231 Civil–Family Dev items; passes 2 and 3 rerun about 35% thanks to the cache |
| D | LLM smoke, 100 runs | 14.0 | 4.5 | 24-question smoke; unoptimized assumes 100 full LLM runs, optimized assumes the 60-run cached schedule (see the open-decision note below) |
| E1 | Dev grading (long-answer judge, SM-1 judge, RAGAS at 3 milestones) | 2.3 | 1.2 | batch API |
| F | Test, once | 9.7 | 5.6 | 441 Civil–Family Test items; off-peak |
| E2 | Test grading (judge, SM-1, RAGAS at 2 milestones) | 2.9 | 1.4 | |
| W | Weekly regression, 6 runs of about 100 questions | 3.5 | 2.7 | fixed 100-question subset |
| P | Paraphrase set, 2 V5 passes | 0.7 | 0.3 | about 60 paraphrases |
| BL | B-thr and B-prompt (added 2026-10-18): B-thr threshold sweep and replay ≈ 0; B-prompt one Dev run and one Test run, taken as 1/11 of the per-pass cost of rows C and F | 1.3 | 0.7 | small increment; an estimate from this table, not a measurement |
| R | Retries for JSON or empty output (about 8% of LLM spend) | 3.4 | 1.4 | |
| | **Total** | **60.2** | **26.7** | |
| | **With a 25% reserve** | **75.3** | **33.4** | PRD budget 20–30 USD: unoptimized is over; optimized is 26.7 before the reserve and 33.4 with it (was 51.1 / 23.2, reserve 63.9 / 29.0, on the 2026-10-18 counts) |

**SM-2 scope (decided 2026-10-20):** SM-2 runs on all unanswerable items (Dev 43, Test 63), adding ≈ 39 Test + 27 Dev item-runs outside the Civil–Family slice across the compared arms (V3, V5a/V5b, B0, B_prompt; B_thr replays V3) — an estimated **≈ 5 USD** on top of the table (scoped FR-39 exception).

**Pre-run Test estimate (2026-12-01):** rows F + BL = **6.3 USD optimized / 11.0 unoptimized** (pre-V6 figures, not recomputed); the Test report compares it with the summed actual `cost_usd`.

**Open decision — row D basis (user decision, not chosen here).** The unoptimized value assumes 100 full LLM smoke runs (24 × 100 × 0.005833 = 14.0); the optimized value assumes the 60-run cached schedule (24 × 40 × 0.00469 = 4.5), so the two columns use different run counts. If the plan is 40 full runs (60 cached for both columns), row D becomes **5.6 / 1.8**, the total **51.8 / 24.0**, and the 25% reserve **64.8 / 30.0** (estimates). Choosing the 100-run or 40-run basis is left to the user.

Savings, largest first: stage cache (≈ 11.7 USD), DeepSeek off-peak (≈ 10.6), tiered smoke with offline fusion sweeps, batch API for judge and RAGAS (≈ 2), RAGAS only at milestones (avoids ≈ 17), cheaper judge (≈ 1), trimming checker input to the cited Chunks plus the top 3 (≈ 1). Not counted: prompt caching and early stopping. Model prices behind these figures are from the review of 2026-10-16 (DeepSeek official page; some third-party prices are unverified); refresh before large runs.

### E6. Structured-output robustness (PRD FR-35)

- Question Parts, draft Claims, Grounding Check verdicts and judge labels are validated against Pydantic models. One retry on failure.
- Each failure is logged with stage, model and whether the retry worked (`usage.parse_failures`); a rate per run goes into the run record.
- After the retry the item takes the error path (split → single-part fallback, check → `grounding_unavailable`, generate → `generation_failed`). It is never given the verdict `unsupported`, is excluded from SM-1, SM-2 and SM-C1, and is listed beside them with its count.

## F. Rejected alternatives (from forge)

- **Percentage confidence score:** it needs calibration, so it is overengineering.
- **Asking back by default about law versions:** it fails the version gold answers, which expect current law, and adds friction. Showing both versions confuses Users.
- **Self-hosted rerank in the live system:** it saves no money and adds infrastructure plus a Python runtime.
- **Supabase locally in Docker:** it uses too much RAM.
- **Elasticsearch:** no lasting free tier, and a second store to keep in sync.
- **PGroonga:** its score is TF only, not BM25.
- **Token overlap as the main metric for all free-text answers:** unreliable for Vietnamese paraphrases. It is kept only for short, near-verbatim answers (PRD FR-27), and long answers use an LLM judge.
- **LLM reranker:** seconds of latency, unproven on small models and Vietnamese.
- **Forking a high-star RAG engine** (LightRAG, GraphRAG, RAGFlow, R2R, Kotaemon): each is Python or Go with its own storage. Forking one means a second runtime and leaving Supabase. Use them as references only.
- **Node/TS backend for RAG logic:** replaced by a Python FastAPI backend on 2026-10-16 (§D).
- **Self-built SQL BM25 in Postgres (§A1):** replaced by client-side BM25 weights in Qdrant sparse vectors (§A2). Kept as a fallback record.
- **A raw-count (TF-IDF) sparse leg and a second sparse vector (former V2a):** removed 2026-10-16. It did not serve the thesis claim, and Qdrant makes real BM25 cheap.
- **Dropping the Qdrant snapshot from the corpus freeze** (proposed by the review): not adopted. The owner keeps it, with the file also stored in Supabase Storage; rebuild plus fingerprint is the fallback (§A3).
- **Rate limiting and a cost cap:** not required (owner decision). Only the runbook note in §H.
- **Render free for the backend:** 30–60 s cold starts.
- **LangChain:** not used. The pipeline is written directly.
- **User-private document stores and Notebooks** (per-user collections, RLS isolation for Documents, fusion across collections): removed from the scope on 2026-10-15/16 to keep one Corpus with an accountable uploader per Document. Conversation history is the one per-user data set and does use RLS isolation (PRD FR-20).
- **Licences to avoid copying from** if the app is deployed later:
  - RAG_Techniques: non-commercial.
  - MaxKB: GPL-3.0.
  - QAnything and Khoj: AGPL-3.0.
  - PathRAG and `chatgpt-your-files`: no licence.

## G. Research inputs

**Novelty claim (for the report's related-work section only, not the PRD Vision):**
- Never claim "no one has done this". If the claim is used, scope it, for example: "Among the N products surveyed (list and criteria in Appendix X, as of 10/2026), none showed a per-part trust label with a sentence naming the unsupported part."
- The claim stands only if all three conditions hold:
  - a real survey table, with product, date tested, screenshot and criteria;
  - acknowledgement of nearby work: inline citations (NotebookLM, Perplexity), and research on abstention and per-claim attribution;
  - positioning the novelty as the *combination* of these for Vietnamese law.

**Missing references:** no external reference range exists for RAGAS faithfulness. CRAG, "Know Your Limits", per-model rates from RAGTruth, ALQAC score tables and Zalo legal retrieval results were not retrieved. AbstentionBench (arXiv 2506.09038) finds that model scale does not fix abstention, which is optional context for SM-2.

**Source reports:**
- `research/technical-model-selection-vietnamese-legal-rag-2026-10-13/research.md`
- `research/academic-lit-rag-trust-benchmarks-2026-10-14/research.md`
- `research/competitive-rag-platforms-repos-2026-10-14/research.md`: UX patterns for Citations and trust. No product examined shows a 3-level label that names the unsupported parts.
- `research/top-rag-repos-landscape-2026-10-14/research.md`: its borrow notes are partly from memory, marked [M].
- `research/rag-repos-deep-dive-node-vs-python-2026-10-14/research.md`: source-level, and corrects several [M] notes.

## H. Operations (runbook notes)

- Set a spending alert on the provider dashboards. This is a runbook note only, not a product requirement and not a cost cap.

## I. Crawler source and review queue (owner decision 2026-12-23; post-evaluation, production corpus only)

Scope addition after the evaluation phase, for production corpus freshness. The eval corpus, `manifest.csv` and every frozen artifact stay untouched. Design: ARCHITECTURE-SPINE AD-20; detail: `implementation-artifacts/spec-crawler-review-queue.md`. FR numbers continue the PRD list (FR-39 was the last).

#### FR-40: Automatic crawl of phapluat.gov.vn into a review queue
A scheduled job (nightly, also manually triggerable) discovers legal documents not yet known and stores each as a *pending* candidate; nothing enters the Corpus by itself.
**Consequences (testable):**
- **Discovery and change:** new ids come from the portal sitemap; a changed document is detected by the portal's `updatedDate`, not by the sitemap `lastmod`. A rejected candidate returns to *pending* only when `updatedDate` changes.
- **Politeness:** robots.txt is respected (1 request per second, generic User-Agent, backoff on 429/5xx); `/api/legal-documents/download` is never called; a cap limits new candidates per run (default 50).
- **Scope:** local-authority documents (HĐND/UBND) are excluded by a config switch (`include_local=false`).
- **Stored per candidate:** metadata, dates, effective status, portal fields, a `suggested_domain` (keyword rules over title and abstract first, else inherited from a related known law, else `khac`; a law often cites documents of another domain, so relations are only the fallback), raw relation JSON, and the full HTML in Storage with its SHA-256. Relations are recorded and never auto-followed.

#### FR-41: Admin review queue with search, filter and bulk actions
An Admin or Editor reviews candidates on an admin screen.
**Consequences (testable):**
- **Search and filter:** by free text over title and document number, and by status, domain, document type and issue date; candidates whose document number already has a live Document are flagged `already_in_corpus`.
- **Preview** of the candidate's content before a decision.
- **Bulk approve and bulk reject** over the selection; the reviewer and time are recorded. The domain defaults to `suggested_domain` and the reviewer may override it.
- Only `admin` and `editor` roles reach the queue (FR-5); anonymous and `user` callers are rejected.

#### FR-42: Approve starts ingest from the HTML source
Approving a candidate creates a Document and an ingest job exactly as an upload does (FR-6), with an HTML source instead of a PDF.
**Consequences (testable):**
- **Source kind:** the Document records `source_kind` (`pdf` or `html`) and `source_url`; the PDF path is unchanged.
- **Same pipeline:** the worker parses the HTML into the same parse result as a PDF (page number 1), then runs the unchanged chunk, embed and index stages; a failure follows FR-6 (no leftovers; the candidate is marked `failed`).
- **Article-count check** for a crawled Document uses the candidate's article count (portal tree, else the parsed count with its source recorded), not the frozen CSV.
- **Trigger:** best-effort after approve; a failed trigger leaves the job queued. For the localhost demo the local worker loop (`scripts/dev.sh`) picks queued jobs up.

#### FR-43: Citation links to the HTML source
For a Document with `source_kind=html`, the "xem văn bản gốc" link in a Citation opens `source_url` on phapluat.gov.vn instead of a signed PDF URL. Citations of PDF Documents are unchanged. Effective status, the refusal text and every other FR-14/FR-17 behaviour are unchanged.

## Changelog

- **2026-12-23 — crawler source and review queue** (owner decision; compass 2026-12-23; spec-crawler-review-queue.md). New §I with FR-40 to FR-43; ARCHITECTURE-SPINE AD-20. Frozen eval artifacts and the eval corpus are untouched. Earlier entries unchanged.

- **2026-12-01 — confirmatory tests for the Test run** (owner decisions 2026-11-24, Story 4.6b; PRD §14). §C: V6 vs B-prompt is an identity check (same flags and config hash); pointer to the Holm family. §E2: new rule "Confirmatory pairwise tests on Test"; SM-1 not claimed below 100 calibration Claims; Test SM-1 sample from the V6_shadow Test run. §E5: pre-run Test estimate F + BL = 6.3 / 11.0 USD. Earlier entries are unchanged.

- **2026-11-21 — Grounding Check leaves the answer path; production = V6** (owner decisions D1–D9; PRD §14; `sprint-change-proposal-2026-11-21.md`). §A: the backend resolves Citations deterministically and streams Claims whose Citations resolve; the Grounding Check is offline only. §B: checker and judge rows (offline checker; judge a Claude Code subagent, kappa ≥ 0.6 rule). §C: V6 and V6_shadow added, V5a/V5b marked ablation, V5 → V6 as the reported point, pre-registered pairs per D8, thesis phase `V6_v4`. §E2: "displayed" and SM-1/SM-12 on V6; checker verdicts from the V6_shadow run. §E3: no checker call or latency on the production path. §E4: V6/V6_shadow cache sharing and cadence rows. §E5: Dev run of V6 about zero generate cost plus one checker pass for V6_shadow; budget not recomputed. Earlier entries are unchanged.

- **2026-11-08 — embedding model decided** (owner decision; `spec-embedding-switch-qwen3-8b.md`). §B: embedding row changed from "bake-off pending" to Qwen3-Embedding-8B@1024 on DeepInfra with a query-only prefix; OQ-2 closed (ARCHITECTURE-SPINE, epics, PRD §13 item 9, compass updated together).

- **2026-10-30 (c) — V1a, V1b and V2 removed** (owner decision; PRD §14, `sprint-change-proposal-2026-10-30-b.md`). §A1/A2: V2 wording points to V3. §C: reporting-protocol note, token-budget bullet (V0 and V3), feature switch-on (V3), feature-off run struck, ladder rows V1a/V1b/V2 removed and folded into the V3 row. §E4: cadence row. §E5: configuration note. This supersedes the "Dev retrieval-only diagnostic" wording of the entry below.

- **2026-11-16 — freeze gate:** Test tier requires tag AND manifest match (owner decision, story 4.1 spec review).

- **2026-12-02 — history rail and old-answer replay restored** (owner decision, Story 3.15; PRD §7 item 5). No API change: the list, get-one, page-messages and delete routes of 2026-11-13 are what the UI uses, and `/v1/ask` already appends to a conversation by `conversation_id`. The signed-in home shows the history rail (>= 1024px) or drawer (< 1024px); an opened conversation is addressed as `/?c=<id>`; the source column opens on demand instead of being reserved. Reverses the 2026-10-22 pre-cut for slip item 5 only; slips 3, 4 and 6 are unchanged.

- **2026-11-13 — self-service account deletion cut** (owner decision, Story 3.13a; PRD §14). §A: the conversation routes are list, get one, page messages, delete one and delete all; asks create conversations (`ask` appends each completed turn), there is no `POST /conversations`, no account-deletion route and no Supabase Auth admin call from the API. Deleting history anonymizes the matching `pipeline_log` rows (`question`, `user_id` null; `request_id` kept).

- **2026-10-30 (b) — grading by an AI judge calibrated by the author** (owner decision; PRD §14, `sprint-change-proposal-2026-10-30-grading.md`). §B: graders row rewritten (two graders, kappa threshold assumption). §E2: SM-1 denominator, key-fact disagreement rule, grading tool (calibration sample, `human:vuong`, no human–human kappa), sample-size rule. §E4: weekly regression row. The second human grader is removed.

- **2026-10-30 — evaluation protocol reduced to four comparison points** (owner decision; PRD §14, `sprint-change-proposal-2026-10-30.md`). §A2: `V2_syl` and its comparison removed. §C: reporting-protocol note, V1a and V2 rows, comparison pairs. §E4: cadence row. §E5: configuration count superseded, budget not recomputed. Removed: B2, `V2_syl`, `V1a_nofeat`.

- **2026-10-20 — sync after the epic-review session.** §A3/§E1: the repository exists (init 2026-10-19); git tags primary, SHA-256 manifest contingency. PRD FR-6 metadata (PRD) gains document type, issue date and optional test questions (`doc_search_checks`); account deletion uses the Supabase Auth service-role flow; the FR-18 clarifying question is a terminal `clarify` event (PRD §14 has the full entry). SM-2 scope decided: all 63 Test unanswerable items (scoped FR-39 exception; §E1/§E2/§E5 updated).

- **2026-10-19 (b) — auth, server-side history and per-user RLS** (owner-approved, from UX session ux-RAG-2026-10-19). §A: asking requires a signed-in Supabase account; conversations/messages are stored in Postgres with per-user RLS, all other tables deny-by-default; the service-role key stays server-side. §F: the per-user exception for history is recorded. No ladder or evaluation decision changed.

- **2026-10-19 — frozen question-set counts and recalculated cost table.** §E1 fills the tier counts and the Civil–Family strata from the frozen set (1,566 items: Dev 527 / Test 1,039 / smoke 24; Civil–Family 672: Dev 231 / Test 441). §E5 is recalculated from the same counts: LLM rows use the Civil–Family slice, retrieval rows the full Dev side; totals ≈ 60.2 USD unoptimized / ≈ 26.7 optimized, reserve ≈ 75.3 / ≈ 33.4 (estimates; token and price assumptions unchanged). No decision changed.
  - **Post-D2 review fixes:** §A3 states the eval Document set (all 49 manifest Documents) and the 2026-10-19 question-set freeze; §E2 replaces the 75–80/±9 statement with the frozen 106 (43 / 63; 40 in the Civil–Family slice = 16 / 24) and leaves the SM-2 scope (24 CF, CI ≈ ±14, or 63 Test, CI ≈ ±9) to the user; §E5 row D now states its two run-count bases and records the 40-run alternative (D = 5.6 / 1.8, total 51.8 / 24.0, reserve 64.8 / 30.0) as a user decision. No decision changed.

- **2026-10-18** — owner decisions of 2026-10-18 (PRD §14).
  - **Baselines B-thr and B-prompt** added outside the ladder (§C: tuning rule, rationale, ladder table rows, comparison pairs; §E2 baseline comparisons; §E4 cadence; §E5 row BL and new totals 51.1 / 23.2, with reserve 63.9 / 29.0 USD). The AnythingLLM floor gate in the extra-arm list is now B-thr.
  - **Question date** (PRD FR-37): payload and scoring use dates, not a stored status (§A, §C features, §E2 SM-6 row and a new paragraph, §E4 cache key).
  - **Git prerequisite:** the project folder is not a git repository; a SHA-256 manifest records freezes until it is (§A3, §E1 step 5).
  - **Question set in progress:** no counts; see `work/questions/README_eval_v2.md` (§E1, §E5).

- **2026-10-16 (b)** — closes the evaluation gaps found in `reviews/stack-eval-review-2026-10-16/`.
  - V2a and V2b merged into one Rung V2 (§C, §A2): one BM25 sparse vector, no raw-TF leg, flag-only `V2_syl` run, honest note that V1b → V2 bundles three changes. V2b timebox obsolete.
  - Snapshot kept in the corpus freeze and also stored in Supabase Storage; rebuild plus fingerprint as fallback (§A3, §F).
  - Graders: two humans plus an AI judge, reported separately (§B, §E2).
  - New §E1 to §E6: split and tiers, metric computation and sample-size rules, latency measurement, cost-controlled runner, cost model and budget table, structured-output robustness. New §H: spending-alert runbook note.
