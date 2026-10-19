# Adversarial review: ARCHITECTURE-SPINE.md (Vietnamese Legal RAG)

Reviewer stance: find two units, each built by a different person who obeys every AD literally, that still do not fit. Locked decisions and rate limiting / cost cap are not challenged. "placeholder" lint hits are ignored. The spine was not edited.

Verdict: CONDITIONAL PASS, NOT SAFE TO FAN OUT YET. The paradigm and the AD set are sound. But the upload/delete/replace/freeze lifecycle (AD-5, 11, 13, 10) has several holes where two literal readings diverge, and the SSE wire format has one mismatch that breaks api vs eval on the first run. Seven findings below, two critical, all fixable with small AD amendments.

---

## F1 (Critical): "Search only sees ready documents" is false as written (api ask vs ingest worker)

Evidence:
- AD-13: "Search only sees points of `ready` documents because points are written last (AD-5)."
- AD-5 order: Supabase rows, then Qdrant points, then `documents.status=ready`. The ingest stage table has `index` before `verify` before `ready`.
- So between `index` and `ready` (and for the whole `verify` stage) the points are in Qdrant and the chunks are already committed in Supabase (`persist` is a transaction that commits earlier). The ask path hydrates by `chunk_id`, finds the rows, and answers from a document that is still `processing` and may yet fail `verify` and be cleaned up. That is a cited-then-vanished Document (the "dangling citation" AD-5 claims to prevent) and violates FR-6 "failed upload leaves nothing".
- The only filter AD-6 mandates is `build_filter(ctx)` on payload fields. The payload has `status (in_force|repealed)`, which is the admin-entered effective status, not `documents.status` (`processing|ready|failed|replaced`). Same word, two enums. Builder A (ingest) reads "status" in the payload as the lifecycle and writes `ready`/`processing` there; builder B (ask) reads it as in_force/repealed in `build_filter`. Both obey the AD text.
- Replace has the same hole: the new document's points are live while the old document is still `ready` and `in_force` with the same `law_id`. For the window, both laws are retrievable and citable as current (violates FR-4 intent). Also "`law_id` unique among `ready`": with a DB partial unique index the final flip of the new doc to `ready` fails unless the old one is retired in the same statement; with an app-level check the index is absent. Both obey AD-13.

Pair: `api/rag` ask (`build_filter`, hydrate) vs `ingest/worker.py` (index, ready).

Suggested AD fix (amend AD-13 and AD-6):
1. Rename the payload field to `effective_status` and add a separate payload field `lifecycle` written as `pending` at index time. The `ready` stage flips `lifecycle=ready` via Qdrant `set_payload` for the doc's points (cheap, no re-embed), and `build_filter` always includes `lifecycle=ready`. Alternative: hydrate must join `documents.status='ready'` and drop otherwise (log `sync_fault` kind `not_ready`). Pick one and state it.
2. State that replace is one Postgres transaction (new doc `ready`, old doc `replaced`), plus an ordered Qdrant payload flip (old points `lifecycle=retired` first, then new `ready`), and that the unique index on `law_id` is a partial unique index `WHERE status='ready'` created in migrations.

---

## F2 (Critical): Delete, replace, duplicate-upload and job cleanup race and share ids (api admin routes vs ingest worker, two ingest jobs)

Evidence and divergent builds:
1. `chunk_id = uuid5(content_hash, layout, ordinal)` is keyed on content, not on `doc_id`. Two documents with the same bytes (a concurrent duplicate, or re-upload after a "replaced" old doc whose chunks are retained) produce the same `chunk_id`s. `chunks.chunk_id` is the PK, so the second `persist` collides (builder A catches it as a dedupe), or, if the first is `failed`, the failure `finally` cleanup of job 2 deletes Qdrant points and chunk rows by `chunk_id` that job 1 (success) also owns. Builder B deletes by `doc_id` only (also AD-compliant) and orphans points. The AD does not say which key cleanup uses.
2. `DELETE /documents/{id}` vs an in-flight job on the same document: delete removes Qdrant points, rows and the Storage object; the job, which is mid-`embed` or `index`, then writes points and rows after the delete. No cancel state exists in `documents.status` or `ingest_jobs.state`. Also a delete of the old doc during a replace makes the later "retire old" step operate on nothing, with the new doc going `ready` with the old `law_id` no longer present. Nothing says delete is refused (409) while any job references the doc, as old or new.
3. Duplicate-hash handling has no single owner. "Duplicate content hash returns the existing document" (AD-13). `POST /documents` returns 202 with a `job_id` (API contract), so the API cannot know the hash unless the browser sends it (then `fetch` "verify SHA-256 equals `content_hash`" trusts a client value) or the worker discovers it later (then 202 has already been returned and the job result must say "duplicate of X"). Two builders pick differently. The unique index on `documents.content_hash` plus concurrent uploads of one file gives a constraint error that neither AD handles. Duplicate against a `processing` or `failed`-and-cleaned doc is also unspecified: admin is shown a document that then vanishes.
4. `sync_check` "runs after every upload, delete, replace and rebuild": it diffs ids and payload over what scope? A global diff run while another upload is between `index` and `ready` reports false `sync_fault`s, and a runner that "repairs" would delete another job's points.

Pair: `routes/documents.py` (delete, replace) vs `worker.py` (ingest, cleanup), and ingest job vs ingest job.

Suggested AD fix (amend AD-11 / AD-13):
- `chunk_id = uuid5(doc_id, layout, ordinal)`, with `content_hash` kept as a column for dedupe. Cleanup deletes strictly `WHERE doc_id=?`.
- Add `documents.status='deleting'` and `cancel_requested` on the job; delete of a `processing` doc sets it and returns 202/409, and the worker checks it before `index` and before `ready`. Delete is refused while the doc is the `replaces_doc_id` of a live job.
- Name one owner for the `documents` row: created by `POST /documents` (API) with `status=processing`, `content_hash` computed by the worker at `fetch` and compared to the client-claimed value; dedupe is a worker result `job.result={duplicate_of: doc_id}` and the `documents` row is removed. Specify that the unique constraint on `content_hash` applies only to `status in ('processing','ready')`.
- `sync_check` takes `--doc_id` or `--scope ready` only and is read-only unless run with `--repair`.

---

## F3 (High): Freeze has no membership, so the fingerprint and layout sets cannot be reproduced (freeze script vs ingest, rebuild, delete)

Evidence:
- AD-10 fingerprint = SHA-256 over "the version's Documents" plus chunking config hash. The model (ER diagram) has no relation from `corpus_versions` to `documents`; `chunks`/`documents` have no version column. "The version's Documents" is undefined: builder A takes all `ready` docs at freeze time; builder B takes `corpus/manifest.csv` rows (the git tag copies the manifest, which only covers seed docs). They produce different fingerprints and different eval sets (the exact open issue OQ-1, but the mechanism should not depend on that answer).
- After freeze, an admin deletes or replaces a document that is in version `v1`. AD-13/AD-5 delete the chunk rows, so the rebuild fallback in AD-10 (`rebuild_index.py` into the named collection from Supabase) can no longer reproduce `v1`, and the fingerprint check then returns 409 forever, or, if the snapshot restore works, a restored collection cites documents that `GET /articles` returns 404 for. Eval of a frozen version silently loses the cited evidence. FR-3 says evaluation "keeps using the named corpus version".
- `corpus_versions` is keyed per `(corpus_version, layout, tokenizer)` for `k1,b,avgdl` (AD-8) but the table in AD-10 is one row per name. Schema ambiguity: one row with a JSON blob, or one row per layout?
- AD-9 says experiment layouts are built "one at a time, dropped after measurement". Layouts for V0, V1a, V1b are therefore built from Supabase at different dates. Uploaded documents build only `article_bc` (Ingest section), so `live__fixed` and `live__article_bc` stop covering the same Documents the day after the first post-seed upload. B0/V0/V1a/V1b are compared (paired bootstrap, McNemar) on different Document sets with no check that catches it, since the fingerprint covers one collection.
- `freeze_corpus.py` "takes a snapshot of each used collection" while an upload is between `index` and `ready` (see F1): the snapshot contains points the fingerprint does not account for.
- Eval asking `rung=V0` with `corpus_version=v1` needs `v1__fixed`, which may have been dropped. The only listed error codes are `corpus_mismatch`, so builders invent codes.
- The API is read-only to Qdrant and the fingerprint is stored in collection metadata, but who recomputes the fingerprint on each non-live request, and from what (Supabase documents or Qdrant payload), is unspecified.

Pair: `scripts/freeze_corpus.py` + `eval/` vs `routes/documents.py` delete/replace + `rebuild_index.py`.

Suggested AD fix (amend AD-10, AD-9, AD-13):
- Add `corpus_version_docs(version, doc_id, content_hash, metadata_json)` written at freeze. The fingerprint is computed from it. State that a Document that belongs to a frozen version is not physically deleted: delete sets `status=deleted` (tombstone, chunks kept) while any frozen version references it; Qdrant live points are removed, and `GET /articles` answers 404 for live and 200 only for requests carrying a non-live `corpus_version`. Or state the opposite and make freeze refuse deletes of member docs (409).
- Freeze requires a quiet window: refuse while any `ingest_jobs` row is `queued|running`, and record the layouts frozen; the paired-comparison tooling asserts that the Rungs compared share one `corpus_versions` row and one fingerprint.
- Add error code `layout_unavailable` (409) to the event table.

---

## F4 (High): SSE `data:` shape is ambiguous about `type`, `seq` and terminal events (api vs eval vs web)

Evidence:
- AD-3: `AskEvent` is a Pydantic discriminated union on field `type`, and `eval/` "imports contracts.py to validate responses". The Contract section says "the `event:` name equals `type`; each `data:` is JSON with `schema_version`, `request_id`, `seq`", and lists payload fields per type with no `type` in the payload. API builder serializes `data` as the payload fields without `type` (the name is in the `event:` line). Eval builder validates `data` with `TypeAdapter(AskEvent)` and every event fails the discriminator. Web builder dispatches on the `event:` line and never notices. All three obey their ADs.
- `seq`: per request global counter, or per event type, or per claim? "`claim` events are ordered by part order, then `seq`" implies a within-part counter and a global one is not mentioned. Builders diverge; the web sorts by a different key than the server emits.
- Terminal rule: nothing says that exactly one of `final` or `error` ends the stream, or that `error` can follow `claim`s. AD-4 and the Contract say a client seeing `error` discards nothing "because nothing was shown before claim events", but the pipeline stages after `compose` (the `emit` stage; a storage error writing `pipeline_log`; the client's own network drop) can produce `error{internal}` after claims were emitted. The web builder then either keeps claims with no trust summary (shown as unlabelled text, against FR-17) or discards them; the eval builder counts the request failed or partial.
- `retrieved` is emitted before the grounding check (stage order puts it with retrieve) and carries Article titles and numbers. AD-4 says nothing visible before the check, and AD-2 says the web renders only what it is sent; `retrieved` for `prod` is either shown (unchecked content visible) or must be dropped by the web (web deciding). The table does not say `retrieved` is debug/eval-only.
- `status.step` lacks `lang_check`, `rewrite` and `hydrate`/`compose`; `lang_check` failure (non-Vietnamese question) has no event: is it a `refused` final with a gap, an `error`, or an HTTP 422 before the stream opens? Unspecified.
- `schema_version` bump: the web built on v1 receiving v2 events has no specified behavior (ignore unknown, hard fail). Pydantic `extra` mode in `contracts.py` (forbid vs ignore) decides whether eval breaks on additive changes.
- `citations[].clause?` has no producer. AD-4 builds Citations "only from `support_chunk_ids` returned by the checker", which are chunk-level. The Clause span (FR-15 style clause highlight) must come from somewhere (checker returns spans, compose regexes the claim text, or `GET /articles` is asked later by clause). `GET /articles/{chunk_id}` takes only a chunk id, so the web cannot request a Clause span. Three builders, three formats ("1", "khoản 1", "1.a").
- Client disconnect: AD-15 "every ask writes one `pipeline_log` row"; if the SSE client aborts mid-run the generator task is cancelled and the row is skipped (or written with a half-filled record). Eval/harness reproducibility rows (`eval_results.request_id` FK) then dangle. Also the `pipeline_log` write relative to `final`: if the log insert is after `final`, an eval runner that immediately inserts `eval_results` with an FK to `pipeline_log.request_id` races it.

Pair: `api/app/routes` + `contracts.py` vs `eval/runner.py` vs `web/lib/sse.ts`.

Suggested AD fix (amend AD-3 and the Contract):
- State: each `data:` JSON includes `type` (same as the `event:` name) plus `schema_version`, `request_id`, `seq`; `seq` is a single 0-based counter per request; `contracts.py` uses `extra="ignore"` on read side models and `schema_version` major mismatch makes the client stop with the generic error.
- Stream grammar: `meta (status | parts | retrieved?)* (claim | gap)* final` or `meta ... error`; exactly one terminal. `error` after a `claim` is allowed only with `retryable=false` and the client must render the claims it has with the Trust Summary replaced by the error text. Preferably compose buffers all claims and emits `claim..., final` in a single flush, and `error` cannot follow `claim` (state it).
- `retrieved` is emitted only when `debug=true` or `eval_mode`; never for public `prod`.
- Define `clause` as the checker-returned string from a closed form (`khoan:1|diem:a`), add `clause` to the checker output model, and add `GET /articles/{chunk_id}?clause=` echo, or drop the clause from the stream and let the article endpoint own it.
- `pipeline_log` is written (or upserted at the start with a `completed` flag, finalized in a `finally`) before `final` is yielded.

---

## F5 (High): Tokenizer breaks the one-collection-per-layout rule for sparse vectors (ingest/rebuild vs ask)

Evidence:
- AD-8: two named sparse vectors per collection, `sparse_tf`, `sparse_bm25`. Term ids come from `vocab(tokenizer, term, term_id)`, so ids are only unique per tokenizer.
- AD-9: collection name is `{version}__{layout}` with no tokenizer, and the V2b sub-arm requires `tokenizer=syllable` over the same layout (`article_bc`). A collection can hold only one id space in `sparse_bm25`. Builder A (rebuild with `--tokenizer syllable`) overwrites the sparse vectors in `live__article_bc`, and `prod` (which tokenizer? `RungConfig.tokenizer` has two values and `prod` preset isn't pinned) silently queries syllable ids with word ids. Builder B adds a collection suffix `__syl`, so a request now touches a name the AD-9 convention does not define. Both meet the AD text. `corpus_versions` also has one `tokenizer` column per version.
- Query side reads term ids from `vocab`. If the API caches `vocab` at start (necessary for latency, not forbidden), a live upload introduces new terms, which a cached instance treats as out-of-vocabulary and drops from the query; uploaded documents are then under-retrieved until restart. If the API instead queries `vocab` per request, it adds a Supabase round trip on the hot path. No AD says which, nor what happens to OOV query terms.
- Concurrent ingest jobs both upserting `vocab`: id assignment needs a sequence per tokenizer; "append-only" is not enough to say that ids are race-free (`SELECT max+1` is the natural naive build). This is the one ingest-vs-ingest race outside F2.
- `avgdl` for a live upload "uses the live version's stored avgdl" while a rebuild is recomputing all weights; a doc uploaded during the rebuild is weighted under the old avgdl and not covered by the rebuild snapshot of counts (rebuild reads `chunk_terms` at one time, upload commits right after).

Pair: `ingest/sparse.py` + `rebuild_index.py` vs `stages/retrieve.py` (query vector builder).

Suggested AD fix (amend AD-8, AD-9):
- Collection key = `{version}__{layout}__{tokenizer}` or tokenizer is a property of the version and `corpus_versions` has one row per `(name, layout, tokenizer)`. Pin `prod` tokenizer in `rungs.yaml` and add a contract test like AD-2's.
- `vocab` ids come from one Postgres sequence per tokenizer (`INSERT ... ON CONFLICT DO NOTHING RETURNING`); the API loads vocab with a TTL or refreshes on a cache miss ratio, and OOV terms are dropped but counted in `pipeline_log`.
- Rebuild takes an advisory lock that makes `run`ning ingest jobs wait (or refuses to run when jobs are active).

---

## F6 (Medium): Entity ownership gaps in the data model (documents / ingest_jobs / doc_events / eval tables)

Evidence:
- ER: `documents ||--o{ ingest_jobs`, `documents ||--o{ doc_events`. AD-11: on failure the cleanup "removes the Document row ... leaving only the failed job row with its reason". With an FK from `ingest_jobs.doc_id` to `documents`, the job row cannot outlive the document row (builder A uses `ON DELETE CASCADE`, losing the failure reason FR-6 wants shown; builder B makes `doc_id` nullable/no FK, losing referential integrity). Likewise `doc_events` must survive deletion ("Deletion writes doc_events (who, when)") but an FK with cascade deletes the audit trail (FR-5 violation); no FK leaves orphans. The `documents.status='failed'` value in AD-13 is then never persisted, so `GET /documents/{id}` for a failed upload is a 404 on one build and a `failed` row on another.
- `documents.storage_path` / `bucket path` is not in the model; the signed URL is issued by `/documents/upload-url`, the worker `fetch` stage reads Storage. Who derives the object path (`{doc_id}.pdf`)? Abandoned uploads (URL issued, no POST) leave Storage objects with no GC rule ("Failure leaves no file").
- `eval_results` belong to eval, written from `EVAL --> SB`. AD-12 says only the API's service-role key reads or writes Supabase. Builder A gives `eval/` the service-role key (a second writer of Supabase with no RLS policy), builder B adds an API route that no AD lists. `pipeline_log` is owned by the API, `eval_results` references it; ownership of `eval_runs.tier` and the freeze-tag check are in `eval/` only, which is fine, but then the "Test tier refuses unless tag `freeze-test-*` exists" is enforced by a client script, not by anything that guards the API. Acceptable, but should be stated as honor-system.
- Seed script vs admin upload: both run "the same worker code" but the seed script builds every layout and bypasses `ingest_jobs`, `uploaded_by` (a uuid, FK to auth users?) and `doc_events`. FR-5: "every Document records the Admin who uploaded it". The seed rows need a nominal Operator uid; builder A writes NULL (constraint failure if NOT NULL), builder B invents a sentinel uuid. `domain` must exist in `domains` (OQ-4) but the seed CSV vs the admin form both use free text, and `law_id` normalization is applied on one side only if the manifest columns arrive un-normalized (AD-7 says "all ids stored are already normalized"; `manifest.py` today does not pass through `norm_law_id` for every column).

Pair: `routes/documents.py` + `worker.py` vs `db/migrations` vs `scripts/seed_corpus.py` vs `eval/`.

Suggested AD fix (amend AD-11/AD-13 and add a Data ownership line):
- `ingest_jobs.doc_id` is a plain uuid (no FK), `doc_events.doc_id` is a plain uuid snapshot with `law_id` and `file_name` copied in; `documents.status='failed'` is retained (failed rows kept, only chunks/points/object removed) or removed from the enum, pick one.
- Add the table owner table: API owns `documents`, `ingest_jobs` (job transitions by worker), `pipeline_log`, `doc_events`; eval writes `eval_*` through a stated mechanism (a dedicated Postgres role, not the service-role key, or an API route).
- Storage path is `uploads/{doc_id}.pdf`; a daily sweep or `run_pending_ingest.py` deletes objects older than the signed-URL expiry with no job.
- Seed runs as the Operator uid named in config and writes the `doc_events` row.

---

## F7 (Medium): `xref`, per-Part union and `debug` ranks are under-specified for eval vs ask (api vs eval)

Evidence:
- "Retrieve runs per Question Part and hits are unioned and deduplicated". `debug.chunks[].rank` is then per part or global after union? `eval_retrieval.py` scores a single `ranked` list per question qid, so eval must flatten; builder of `debug` emits per-part ranks with `stage`, eval picks `stage=retrieve`, ranks collide across parts (two rank-1 chunks). Dedupe when the same chunk is hit by two parts keeps which rank?
- `xref` adds same-document Articles after hydrate: they carry no retrieval score; in `debug` they appear with `score` null or 0, and in `eval_retrieval.py` PDF mode (page overlap) they count as retrieved evidence and inflate recall@k versus the same Rung with `xref` toggled; the one-component-per-Rung ladder (V1a adds `xref` and `version_select` and `article` at once) is not what V1a vs V0 claim.
- `file` in debug chunks must equal manifest `file` (AD-14), stored as `documents.source_file`; for uploaded documents the file name is the admin's local name (not normalized, not unique); two uploads with different content but the same name produce an ambiguous mapping to eval labels. Eval only uses seeded docs so it is harmless, but `source_file` is not declared unique or optional.
- `eval_mode{options}` "changes only prompt framing": but the prompt is hashed into `config_hash`; eval_mode prompts are part of the hash or not? Two builders disagree and `config_hash` then differs between the UI and eval for the same Rung, defeating AD-1's reproducibility claim.

Pair: `stages/retrieve.py` + `compose` debug emitter vs `eval/runner.py`.

Suggested AD fix (amend AD-15):
- `debug.chunks[]` is one global list per `stage`, rank is 1-based within `stage` after union/dedupe (best rank wins), `score` nullable, and `origin` in {`hit`, `xref`}. The eval runner scores `stage=final_context` by default with `origin=hit` only, plus a variant including xref.
- `eval_mode` prompt files are listed under `config_hash` as a separate `eval_prompt_hash` field in `meta`.

---

## Things that held up (so they are not re-reviewed)

- AD-1/AD-15: one endpoint, presets as data; no way for eval to import the pipeline.
- AD-7 single text module; matches `work/tools/textutil.py` function names (`nfc`, `norm_law_id`, `norm_article_id`). Note that `nfc()` in the existing tool also maps look-alike `Ð/ð` and strips NBSP/ZWSP; the AD says "promoted unchanged", so ingest and query both gain those, which is the right outcome, but `tokenize` is documented as NFC, lowercase and does not mention it. Make sure `tokenize` calls the promoted `nfc()`, not `unicodedata` (AD-7 already forbids the latter).
- AD-12 deny-by-default access model, apart from the eval-write gap in F6.
- AD-2/AD-4 ordering of grounding before emission, apart from the `retrieved` event and the `error`-after-`claim` case in F4.

## Priority order for amendments

1. F1 and F2 together (one pass over AD-5, AD-11, AD-13): they decide what a Document is at any instant.
2. F4 (a one-line change in AD-3 prevents a day-one eval failure).
3. F3 (needed before the first freeze and OQ-1).
4. F5 (before the first V2b run; V2a/V2b is already flagged as the sharpest risk in the spine).
5. F6, F7 (cheap, mostly naming).
