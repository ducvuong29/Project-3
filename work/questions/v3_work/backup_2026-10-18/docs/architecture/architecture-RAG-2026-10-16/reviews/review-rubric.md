# Rubric Review: ARCHITECTURE-SPINE.md

Reviewed 2026-10-16 against the checklist, the PRD and the addendum. Locked decisions, the out-of-scope rate limit and cost cap, and the superseded sections (addendum A1, Notebooks/RLS, ts_rank_cd, SQL BM25) were not reopened. The spine was not edited.

## Verdict

**Pass with fixes.** The spine is strong: one pipeline, one contract, enforceable source-of-truth and index rules. It has one real divergence point (F1) and several gaps (F2 to F6) to close before epics are cut. None needs a locked decision reopened.

## Checklist results

| Check | Result |
| --- | --- |
| Fixes real divergence points, misses none | Mostly. Misses: claim and citation source below V5 (F1), gap kinds vs status (F4), Citation display-string source data (F3), token counting for the budget (F7). |
| Every AD Rule enforceable and prevents its stated divergence | Mostly. AD-4 and AD-1 conflict at Rungs with grounding off (F1). AD-9 "one layout at a time" collides with AD-10 freezing (F8). Others are enforceable (config-load check, contract test, CI diff, sync_check, Test-tier tag gate). |
| Nothing under Deferred lets two units diverge | Mostly. Merge/split thresholds and the GET /articles shape are safe only if they live in one config or the contract; the spine does not say where chunking config lives (F7). |
| Named tech verified-current | Pass. On 2026-10-16 PyPI and npm returned exactly the listed versions for FastAPI, uvicorn, Pydantic, qdrant-client, supabase-py, PyMuPDF, underthesea, bm25s, Next.js, Tailwind, shadcn, openapi-typescript. The Python 3.12 pin is tagged ASSUMPTION; all packages allow 3.10+, so the stated reason is unverified but harmless. |
| Covers the specs' capabilities | Mostly. Gaps: Baseline Arm B2 and the named extra runs (F2); log retention and delete-on-request, PRD section 8 (F5). Notebooks, ts_rank_cd and SQL BM25 are correctly absent. |
| Deployment/environments, infra/provider strategy, operations each decided, deferred or open | Partial. See F5 and F6. Provider strategy (ports, adapters, pgvector fallback, region) is decided. |

## Findings

### F1 (High) Claims, citations and grounding are undefined at Rungs with grounding off
- **What:** AD-4 says Citations come only from checker `support_chunk_ids`, a claim with no support id is dropped, and `claim` events come only from `compose` after the check. The Ask Pipeline says V0 to V3 emit claims with `verdict=unchecked`, and `ground` is a fixed stage. Nothing says who splits the draft into claims at V0 to V3, or where their Citations come from when no checker runs. Read literally, every claim is dropped at V0 to V3 (empty answers). Read loosely, builders take generator references, which AD-4 and FR-14 forbid. This blocks SM-5 and SM-1 at V0 to V3 and the V5a vs V5b "same drafts" guarantee.
- **Fix:** Add to AD-4: the generator returns structured claims `{part_id, text, cited_chunk_ids}`. With `grounding=off`, `ground` is a pass-through that sets `verdict=unchecked` and takes Citations from `cited_chunk_ids` (marked `source=generator`, eval-only, rejected on `prod`). With `observe` and `enforce` the checker overrides them. B0 has no Citations. Add the citation `source` field to the contract.

### F2 (Medium) Preset list cannot express all runs the PRD requires
- **What:** AD-1 makes `/v1/ask` take only a preset name and lists B0, V0 to V5b and `prod`. Missing: Baseline Arm B2 (general chatbot, no retrieval; FR-24, SM-9), the V1a run with FR-13/FR-18 off, the V2b syllable sub-arm (and the V2a syllable run proposed in Open Issues item 4), V4, the V5-on-V4 pair, and the local-reranker arm. Without named presets the eval would need request-body overrides, which AD-1 and AD-12 forbid.
- **Fix:** Enumerate these in AD-1 and the Rung table (for example `B2`, `V1a_nofeat`, `V2a_syl`, `V2b_syl`, `V4`, `V5a_v4`, `V5b_v4`), and state that the eval runner may only name presets.

### F3 (Medium) Citation and `retrieved` payloads need data the schema does not hold
- **What:** `Citation.display` (PRD example `[Điều 468 khoản 1, BLDS 2015]`) and `retrieved.articles[].title` need a short law name and an Article title. The `documents` and `chunks` seed has `law_id` and `doc_number` but no title or short name, and no rule says how `display` is built or where Clause spans come from. Ingest and compose will invent different sources.
- **Fix:** Add mandatory `documents.title` and `documents.short_name` (Admin form and seed manifest) and `chunks.article_title`. Add a single `format_citation()` rule in `messages_vi.py`, and say that the chunker stores Clause spans per chunk.

### F4 (Medium) Gap kinds vs Answer Status can contradict FR-17
- **What:** `status.compute(parts, claims, gaps)` is pure, but `gap.kind` includes `domain_limited` and `pages_unindexed`, which the PRD (FR-6, FR-31) treats as notes attached to a Gap Statement. If they count as gaps, a fully answered question with a domain filter or a partly indexed file can never be Fully grounded. The spine does not say which kinds count, nor when `domain_limited` is emitted.
- **Fix:** Add to AD-4: only `part_not_found` and `claim_dropped` count for status; `domain_limited` and `pages_unindexed` are appended only when a gap exists. Add a table-driven test of `status.compute` for these cases.

### F5 (Medium) Operations dimension is only partly decided
- **What:** Not decided, deferred or open: (a) CI/CD and deploy path (CI is relied on by AD-3 and Tests, but platform, image build, Cloud Run and Vercel deploys are unnamed); (b) who applies `db/migrations/` and how; (c) `pipeline_log` retention, purge and delete-on-request (PRD section 8; the table stores raw Questions); (d) Supabase backup and restore, although Supabase is the sole source of truth and only Qdrant recovery is described; (e) cleanup of Storage objects when a signed upload URL is issued but the metadata POST never arrives (AD-11 cleanup covers only jobs that ran); (f) secret rotation. "Observability beyond pipeline_log: out of scope" is a valid decision, but the rest is silent.
- **Fix:** Add a short Operations block or Open Questions: CI platform and the three deploy jobs, migration step, `scripts/purge_logs.py` with the retention date, a stated Supabase backup stance (free-tier backups or periodic `pg_dump`), a sweep for upload objects with no job after 24 h.

### F6 (Medium) Dev and test share the production database
- **What:** Environments use one hosted Supabase project, separated from production only by Qdrant collection prefix (`dev__`, `test__`). Postgres tables and the Storage bucket have no environment separator, and `law_id` is unique among `ready` documents. A dev or test ingest therefore pollutes the live Corpus, can trigger a replace of a live law, and pollutes eval `pipeline_log`.
- **Fix:** Use a second free Supabase project for dev/test, or add an `env` column honored by `build_filter` and the stores. State which, and say where `sync_check` against `test__` reads its Supabase rows.

### F7 (Low-Medium) Small unspecified details that cause silent divergence
- Token counting for `context_token_budget` (which tokenizer) is not fixed, and the budget must be equal across V0 to V1b. Whether `xref`-added Articles count against it is not stated.
- Chunking config (fixed window size, overlap, merge/split thresholds, breadcrumb format) has no stated home, yet AD-10 hashes "the chunking config". Add `api/config/chunking.yaml`, read only by `ingest/chunk.py`, and fix the breadcrumb format.
- `lang_check` and the no-diacritics path (FR-10) have no decided mechanism.
- Concurrent ingest jobs can race on `vocab` term_id assignment; require a unique key and `INSERT ... ON CONFLICT` with a sequence.
- RRF `k` and per-leg limits are said to be identical for V2a and V2b but are not pinned in the config.

### F8 (Low) Freeze vs "one layout collection at a time"
- **What:** AD-9 keeps experiment layouts one at a time and drops them after measurement. AD-10 and FR-29 need frozen `fixed`, `article` and `article_bc` collections for the V0 to V1b comparison and the single Test run. The rebuild fallback exists but is not stated as the expected route, and three snapshot sets may exceed free-tier disk.
- **Fix:** In AD-10 state that non-production layouts are rebuilt from Supabase into `{version}__{layout}` just before a run and verified by fingerprint, and that only `article_bc` is snapshotted. Update OQ-3.

## Strengths worth keeping
- Single `RungConfig`, eval through the product endpoint, and the `prod` contract test.
- Supabase-first write order and rebuildable index (NFR-8), with a clear delete order and `sync_check`.
- The V2a/V2b analysis is honest (separate named vectors, IDF verification, timebox consequence).
- Assumptions are tagged and indexed; open questions have owners and dates.
