---
title: 'Story 3.3c — Article-Mode Scoring Runs & Week-4 Checkpoint'
type: 'feature'
created: '2026-11-02'
status: 'in-review'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '538b3bae31a55680e9a0811b91d78d0c8f403703'
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-3-context.md'
  - '{project-root}/_bmad-output/planning-artifacts/architecture/architecture-RAG-2026-10-16/ARCHITECTURE-SPINE.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** V0 runs end to end over `POST /v1/ask` (3.3a + 3.3b), but nothing scores it yet. There is no week-4 number: no Dev-527 Recall@5/MRR, no no-diacritics slice, no 20-question end-to-end check and no NFR-2 latency measurement.

**Approach:** Add an eval-side week-4 checkpoint tool that only calls the route over HTTP, parses the SSE frames into `AskEvent`s, and turns `debug` chunks into run lines for the existing `eval/tools/eval_retrieval.py` article scorer. It writes the four descriptive run artifacts and a report. A guarded script drops the eval-only `fixed` collection after the run. The owner runs the paid and side-effecting steps from a runbook.

## Boundaries & Constraints

**Always:**
- Spine AD-14/15/16/17 bind. `eval/` never imports `rag.pipeline` or `rag.stages`. It talks to the backend only through `POST /v1/ask` with a JWT and `X-Eval-Key`. It may import `rag.contracts` and `rag.text`.
- Scoring reuses `eval_retrieval.retrieval_metrics`, `load_qrels(mode="article")` and `mean_metrics`; no second scorer. Recall@5 counts distinct gold `(law_id, article_id)`. Page mode is printed and written only as `"pdf (diagnostic)"`, never as Recall@k.
- Every frame is validated with `contracts.validate_stream`. A stream that fails validation, or has no terminal, is recorded as a failed item with its reason, never scored as zero hits.
- Run lines use `debug.chunks` at `stage="retrieve"`, ranked by `rank`. Unanswerable items (no evidence) are skipped by `load_qrels` and their count is reported.
- Checked-in fixtures carry Dev ids only, never question text (FR-30). The one exception is `dev_nodiacritics.json`: diacritic-stripped copies of self-written Dev items only, with id suffix `-nd` and the original gold (owner decision 2026-11-02). Frozen eval files are only read.
- LLM runs (dev20, latency) use the Civil–Family scope (`dan_su`, `hon_nhan_gia_dinh`, AD-16). Retrieval-only runs use all 527 Dev items.
- Every artifact records: rung, `config_hash`, `git_commit`, collection name, `corpus_as_of`, date, backend URL, `stage_cache=false`, item counts, failed ids, and the label `"descriptive"`.
- Latency: 30 sequential V0 requests, `stage_cache=false`, with 1 warm-up request excluded as cold start (owner 2026-11-03: reduced from 100 — a ~2-hour sequential run cannot fit in the 1-hour Supabase session token; 30 keeps the run inside one token lifetime). Assert that every request's client-observed time to the first `status` frame is under 3 s. Record p50/p95 for all 15 timing keys plus `time_to_first_status_ms`. Failed and degraded requests are counted and excluded from the percentiles. The artifact states the owner-approved deviation: a local backend against the single cloud Supabase/Qdrant project, not the deployed service.
- The report states "no SM-4 gate at week 4 (checkpoint descriptive)" and records the collection build and drop steps with their exit codes.

**Never:**
- No `eval/runner.py`, `eval_runs`/`eval_results` writes, tiers, or freeze gate (4.1). No real stage cache or `stage_cache` table (4.3). No metrics beyond Recall@k/MRR/HitRate/nDCG (4.2). No pipeline or route behaviour change, unless an Open Question answer requires one.
- No paid model call or network call in tests; tests use a fake ASGI app or recorded SSE.
- No edit to frozen eval artifacts, planning docs or `corpus/manifest.csv`. No DB migration.
- The drop script never drops a non-`fixed` collection.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected | Error handling |
|---|---|---|---|
| Gate item | V0, `stop_after=retrieve`, `debug=true` | run line from retrieve-stage debug chunks; `final.stopped_after="retrieve"` | — |
| Duplicate Articles | two chunks cover the same gold Article | counted once | — |
| Unanswerable | item with no evidence | skipped, counted in `n_unanswerable` | — |
| Bad stream | missing terminal / grammar break | item in `failed[]` with reason; excluded from means, listed | — |
| HTTP error | 4xx/5xx before stream | item failed with status and code; run continues | — |
| Gate LLM use | any item with `usage.tokens` > 0 | recorded per item and summed in `llm_tokens_total`; not enforced in 3.3c (decision below) | — |
| Latency slow first status | ≥ 3 s | assertion fails, CLI exits 1, artifact still written with the offending ids | — |
| Drop guard | `--layout article_bc` | refused, exit 2, nothing dropped | — |

**Decisions (owner, 2026-11-02):**
- Spec size (~2,900 tokens) accepted; no split.
- Environments (supersedes the 2026-11-02 "dev Supabase/Qdrant" wording): during development there is one cloud Supabase project + its Qdrant cluster, plus local. No separate prod is considered. The code's `APP_ENV=prod` / `live__*` names are labels for that cloud project; seed (`scripts/seed_corpus.py`), rebuild and the local backend all target it. Dense embeddings persist in Supabase `chunks.dense` and the seed's disk cache `corpus/cache/embed_cache.json`; dropping the `fixed` Qdrant collection never deletes embeddings, rebuilds make no embedding call, and re-seeding embeds only new documents.
- Runbook preconditions (not 3.3c code): migrations applied to the cloud project, the 49-document seed done, `DATABASE_URL` and `EVAL_KEY` set in `.env`.
- Execution: the agent runs the runbook in the implementing session against `.env` (DATABASE_URL = the cloud project's direct connection, filled 2026-11-02; EVAL_KEY generated locally), pausing for owner approval before (1) migrations + seed, (2) the paid runs, (3) the collection drop. The story is done only when the artifacts exist. Models are the pinned `api/config/models.yaml` (generator `deepseek-flash`, embedding `text-embedding-3-large` @1024); V0 uses no checker or reranker.
- Zero-LLM gate: option (c). The gate makes V0's split call on every item (no cache in 3.3c). Token totals are recorded and the report states that 0-LLM retrieval-only runs arrive with Story 4.3's stage cache; a deferred-work entry asks for the owner-approved AC wording edit.

</frozen-after-approval>

## Code Map

- `eval/tools/eval_retrieval.py` -- reuse `load_qrels(path, split, mode="article")`, `retrieval_metrics(run, gold, k)`, `evaluate(..., "pdf")` (diagnostic), `mean_metrics`, `MODE_LABELS`. The run-line shape is `{"qid", "ranked":[{law_id, article_ids, file, start_page, end_page, stage}]}`. Do not modify it.
- `eval/tests/test_contract.py:29` `parse_sse(text)` -- a test-local SSE parser. Production parsing goes in the new client; the test may later import it (do not refactor the test now).
- `eval/pytest.ini` -- `pythonpath = ../api tools`; tests run with `uv run --locked --project api pytest -q eval/tests`.
- `api/rag/contracts.py` -- `AskEvent` (RootModel) `:573`, `validate_stream` `:605-664`, `DebugChunk` `:459` (chunk_id, file, law_id, article_ids, start/end_page, rank, score, stage), `Usage` `:445-449` (`timings_ms` 15 keys, `time_to_first_status_ms`, `tokens` per stage). Import only, no change.
- `api/app/routes/ask.py`, `api/app/deps/ask.py` -- the 3.3b route. `X-Eval-Key` is required for `rung=V0` + `stop_after`. The local backend runs with `APP_ENV=prod` (code label only, see decisions) and reads `live__fixed__word` (`build_env` → `index_version`, deps/ask.py:125).
- `scripts/rebuild_index.py --version live --layout fixed --tokenizer word` -- builds the collection from Supabase `chunks` (seed 2.4 wrote `fixed/word`, `rag/ingest/stages.py:97` `SEED_LAYOUTS`). Exit codes are 0/1/2/4/5. Mirror its CLI style (stderr `name: code: message`, `main(argv, environ, make_index)` for tests) in the drop script.
- `api/rag/ports.py:245` `SearchIndex.drop_collection(name)`, `:69` `collection_name`, `parse_collection_name`; `adapters/search_index/qdrant.py` `QdrantIndex(connect(url, key))`; `api/rag/index_sync.py:108` `resolve_target`.
- `work/questions/eval_v2/dev.json` -- a list of 527 items with `id, question, question_type, domain, source, evidence, question_date`. 43 are unanswerable. Civil–Family is 231 (`dan_su` 188, `hon_nhan_gia_dinh` 43). Self-written items have `source == "self_written"`.
- `api/rag/text.py` -- the canonical normalizers. Use them for diacritic stripping if a helper exists; otherwise use `unicodedata` NFD + drop combining marks + `đ→d`/`Đ→D`, then NFC.
- `eval/runs/model-selection-2026-11-01.{md,json}` -- the existing artifact style (md + json pair, checked in).

## Tasks & Acceptance

**Execution:**
- [x] `eval/tools/ask_client.py` (new) -- `stream_ask(client, body, *, jwt, eval_key) -> AskOutcome(events, http_status, error, first_status_s)`. It parses SSE frames into `AskEvent`, runs `validate_stream`, and measures the client-side time to the first `status`. It takes an injected `httpx.Client`, so tests use `httpx.ASGITransport`/`MockTransport`.
- [x] `eval/tools/week4_checkpoint.py` (new) -- CLI subcommands:
  - `make-fixtures` writes `eval/fixtures/dev20.json`, `dev_nodiacritics.json` and `latency30.json`
  - `gate`, `nodiacritics`, `dev20` and `latency` write `eval/runs/{dev527-v0,dev-nodiacritics-v0,dev20,week4-latency}-<date>.json`
  - `report` writes `eval/runs/week4-report-<date>.md`
  Item selection is deterministic: Civil–Family answerable Dev items sorted by id, round-robin across `question_type`. dev20 takes the first 20; latency takes 30 (not dev20).
- [x] `scripts/drop_collection.py` (new) -- drops `{version}__fixed__{tokenizer}` only; any other layout exits 2; a missing collection is a no-op (exit 0).
- [x] `eval/tests/test_ask_client.py`, `eval/tests/test_week4_checkpoint.py`, `api/tests/test_drop_collection.py` -- every matrix row; percentile math; fixture determinism and the no-text rule; the import-boundary check (no `rag.pipeline`/`rag.stages` under `eval/`).
- [x] `eval/README.md` -- the week-4 runbook in order: rebuild fixed → make-fixtures → gate → nodiacritics → dev20 → latency → report → drop. Each step lists its command and expected exit code.

**Acceptance Criteria:**
- Given a fake app streaming fixed V0 debug chunks for 3 qids, when `gate` runs, then the JSON holds overall Recall@5, Recall@5 per `question_type`, MRR@5 and `n_unanswerable`, and equals `retrieval_metrics` on the same run lines.
- Given `gate --mode pdf`, then the output key and stdout label read `pdf (diagnostic)` and contain no `recall@` key.
- Given `make-fixtures` run twice, then the outputs are byte-identical. `dev20.json`/`latency100.json` contain no `question` field, and `dev_nodiacritics.json` contains only ids whose source is `self_written`.
- Given 30 fake timings, when `latency` aggregates, then p50/p95 per key match nearest-rank percentiles, and the artifact carries `stage_cache:false`, `cold_start_excluded:true` and the deviation note.
- Given the eval and api suites, then they pass, and `verify_freeze.py` (from `work/`) still passes.

## Spec Change Log

- 2026-11-03 (owner decision): latency sample reduced from 100 to 30 sequential requests. Reason: a ~2-hour sequential run cannot fit in the 1-hour Supabase session JWT, and the backend only accepts Supabase-signed tokens (JWKS, ES256/RS256). 30 keeps the run inside one token lifetime; p95 is noisier (nearest-rank p95 of n=30 = the 2nd-largest value) and the owner accepted that trade-off. Planning docs updated together: `epics.md` (NFR-2 text, week-4 notes, Story 3.3 note), `prd.md` (§checkpoint + calendar note), `addendum.md` (latency method). Fixture renamed `latency100.json` → `latency30.json`; tests, README and the runbook updated accordingly.

## Review Triage Log

### 2026-11-03 review (blind-hunter 20, edge-case-hunter 4, verification-gap 2)

- **BH-1** `eval/README.md` env/preconditions incomplete — **low, patch** (docs group). Verified: `scripts/rebuild_index.py` reads `os.environ` only and `settings.py` requires `SUPABASE_URL` when `APP_ENV=prod`; the runbook omits APP_ENV/SUPABASE_URL/model keys, EVAL_JWT is absent from `.env.example`, and no step sources `.env`.
- **BH-2** no backend-start/readyz step — **low, patch** (docs group). Verified: README goes from rebuild straight to HTTP steps; a down backend or stale EVAL_KEY fails every item.
- **BH-3** gate/nodiacritics/dev20 always exit 0 — **reject (low)**. Failed ids and reasons are already visible in the artifact (`n_failed`, `failed[]`) and report; a new exit condition would infer intent beyond the spec's exit-code matrix.
- **BH-4** gate sends 484 not 527 requests — **false**. The spec itself mandates the skip ("Unanswerable items (no evidence) are skipped by load_qrels and their count is reported"); the artifact records `n_dev_items: 527` and `n_unanswerable: 43`.
- **BH-5** latency100 rule "(not the dev20 slice)" contradicts its own ids — **maybe-false, defer** (medium unverified). The slice `order[:100]` contains dev20's 20; settle by asking the owner what "(not dev20)" means; if disjoint was intended, change the slice + rule text + fixture.
- **BH-6** no automated fixture-integrity check — **reject (low)**. Fixtures are frozen checked-in artifacts; the design notes give the reader the manual hash check; the fix adds guards for a state nothing produces.
- **BH-7** provenance not cross-checked (wrong APP_ENV can mislabel collection) — **reject (low)**. The runbook is owner-operated with explicit APP_ENV/collection instructions; the fix adds guard code for an undemonstrated misconfiguration.
- **BH-8** `stream_ask` discards measured `first_status_s` on mid-stream transport errors — **low, patch**. Verified at ask_client.py:162-168; the latency 3 s assertion misses a slow-then-broken request; the only transport test raises before any frame.
- **BH-9** pdf mode prints recall numbers — **false**. Every presentation is labeled "pdf (diagnostic)" (stdout, artifact key, report heading plus the explicit "never reported as Recall@k" note); the spec requires labeling, not metric suppression.
- **BH-10** nDCG printed without the chunk-level caveat — **low, patch**. `eval_retrieval.py:53-56` warns nDCG is chunk-level; the report/artifact print it bare; add the caveat line.
- **BH-11** empty retrieve stage scores zero instead of failing — **false**. An empty retrieve result is a legitimate no-hit outcome that must score zero; treating it as failure would corrupt scoring; stage renames are caught by the stream contract tests.
- **BH-12** report-before-drop + no stop conditions — **low, patch** (docs group). The drop-order half is spec-mandated and the README documents the re-run; the stop-on-non-zero instructions are missing and belong in the README.
- **BH-13** per-step `--date` defaults can split a midnight-crossing run — **low, patch** (docs group). README should state one explicit date for all steps.
- **BH-14** runbook commands are POSIX-only — **low, patch** (docs group). The project documents a Windows environment; add a note on the expected shell.
- **BH-15** frozen spec contradicts itself on who runs the runbook — **reject**. The fix would edit the frozen block; the dated execution decision governs (re-confirmed with the owner 2026-11-03).
- **BH-16** no run artifacts yet while tasks are `[x]` — **false**. Owner chose review-first sequencing on 2026-11-03; the runbook runs after review and the "done when artifacts exist" decision still gates completion.
- **BH-17** latency slow-path test mocks `run_latency`, so "artifact still written with offending ids" is untested — **low, patch**. Drive `main` with a real slow run and assert the artifact exists with the id in `slow_ids`.
- **BH-18** import-boundary AST check misses `from rag import pipeline` and `importlib` — **low, patch** (with EH-4).
- **BH-19** `run_dev20` n_scored counts non-gold fixture ids — **reject (low)** (with EH-3). Masked by the fixture invariant (all 20 ids are answerable); the fix adds a branch for a state nothing produces.
- **BH-20** blank `question_date` silently falls back to today — **reject (low)**. All frozen dev.json items carry dates; the guard adds a branch for undemonstrated state; the missing request-body assertion is covered by VG-1's patch.
- **EH-1** `dev_nodiacritics.json` copies `parts` unstripped — **low, patch**. Verified: 25 self-written items have parts with 130 diacritic-bearing fields (answer/text/key_facts); the spec says "diacritic-stripped copies"; parts are not sent to the route (gold only), so severity is low; strip the text fields and regenerate the fixture.
- **EH-2** mixed provenance across items (backend redeploy mid-run) — **reject (low)**, same root cause as BH-7.
- **EH-3** dev20 non-gold fixture id overstates n_scored — **reject (low)**, same root cause as BH-19.
- **EH-4** import-boundary AST holes — **low, patch**, same root cause as BH-18.
- **VG-1** question-date forwarding has no verification (pre-verified) — **low, patch**. The layer demonstrated the suite stays green with the field removed; add `question_date` assertions to the four seen-capture tests.
- **VG-2** client first-status timer only range-checked (pre-verified) — **low, patch**. The layer demonstrated moving the clock start keeps the suite green; add a delayed-transport test pinning `first_status_s >= delay`.

**Routing:** 8 patch groups (runbook docs; fixture stripping; client error path; nDCG caveat; latency CLI coverage; import-boundary holes; question-date assertions; timer pinning) → re-engage implementation subagent. 1 defer (BH-5). 10 rejected (BH-3/4/6/7/9/11/15/16/19/20 + EH-2/3 grouped). No intent_gap, no bad_spec, no loopback.

## Design Notes

Skill to load first (AGENTS.md): `python-testing-patterns`. Percentiles use nearest-rank (`ceil(p·n)`), which is stated in the artifact. The fixtures (`dev20`, `latency100`) are id lists plus the selection rule and the source file's git-blob hash, so a later reader can check that they still match the frozen `dev.json`.

### Runbook progress (2026-11-03)

Cloud project `hodpucawnuodqmcgjkta` (the single cloud Supabase/Qdrant project, `APP_ENV=prod`):

- Migrations: 9/9 applied (`schema_migrations` 0001–0009) — done before this story.
- Seed: `scripts/seed_corpus.py --pdf-dir work/raw/pdfs` ran 2026-11-02 (UTC) — 49/49 documents ready, 0 failed, 7,787 chunks, 13 domains, `reports/seed_corpus.md` + `corpus/cache/embed_cache.json` (169 MB) written, `live` corpus_versions created. Owner approved (pause 1).
- Rebuild: `scripts/rebuild_index.py --version live --layout fixed --tokenizer word` — exit 0, 2,611 points in `live__fixed__word`, 0 mismatches.
- `make-fixtures` — ran, fixtures byte-identical to the checked-in copies.
- EVAL_JWT: dedicated user `eval@rag.local` created on cloud auth (service role), session JWT minted and saved to `.env` as `EVAL_JWT` alongside `EVAL_EMAIL`/`EVAL_PASSWORD`. The session JWT expires (~1 h); re-mint before the paid runs with a password grant: `POST {SUPABASE_URL}/auth/v1/token?grant_type=password` using the anon key and `EVAL_EMAIL`/`EVAL_PASSWORD`, then rewrite `EVAL_JWT` in `.env`. The user has a `profiles` row (role `user`).
- Paid runs resumed 2026-11-03 after owner approval: gate (484/484 scored, 0 failed; Recall@5 0.7543, MRR@5 0.5299 — `git_commit: unknown` because the backend ran without `GIT_COMMIT`; re-run at the end for provenance), nodiacritics (142/142, 0 failed), dev20 (20/20, 0 failed) — artifacts in `eval/runs/` dated 2026-11-03. The latency run was killed three times by the OS memory reaper (~1.1 GB free of 15.7 GB); the owner then reduced the sample from 100 to 30 (see Spec Change Log), fixture renamed `latency30.json`; DATABASE_URL moved to the IPv4 pooler (owner-approved 2026-11-03; the direct host is IPv6-only and the current network has no IPv6). The owner paused the latency run on 2026-11-03 for a later session. Remaining: latency (30 + 1 warm-up), re-run of gate (provenance), `report` (then again after the drop with `--build-exit/--drop-exit`), owner approval for pause 3, then the drop. Backend restarts with `GIT_COMMIT` set from `git rev-parse HEAD`; `EVAL_JWT` is re-minted before each run step. The story is done only when the four JSON artifacts and `week4-report-<date>.md` exist in `eval/runs/`.

### Runbook completion (2026-11-03 → 04, owner-approved paid runs)

Local backend (single uvicorn, `APP_ENV=prod`, `GIT_COMMIT=2cfe768008a7bb0fef759b12e6e6a10b71994fc2`), `/healthz` ok (the backend has no `/readyz`). ~1.9 GB free RAM at start, no OS kill. `EVAL_JWT` re-minted before each step. All steps use `--date 2026-11-03` (the gate run crossed midnight).

- `latency` → `eval/runs/week4-latency-2026-11-03.json`: 30 usable, 0 failed, 0 degraded, warm-up excluded, `slow_ids` [] (exit code not observed — the wrapper hit the 10-minute background limit; the code exits 1 only when `slow_ids` is non-empty, so exit 0 is inferred). Client first-status p50 458 ms / p95 1,209 ms / max 1,222 ms (< 3 s, NFR-2 assertion passes). Total p50 67,068 ms / p95 188,453 ms; dominated by `generate` (p50 62.7 s / p95 178.8 s; `generate_ttft` p50 20.8 s / p95 96 s).
- `gate` re-run (provenance) → `eval/runs/dev527-v0-2026-11-03.json` overwritten, exit 0: 484 scored, 43 unanswerable skipped, 0 failed, `git_commit` 2cfe768. Recall@5 0.7550 (was 0.7543), MRR@5 0.5366 (was 0.5299), Hit 0.7789, nDCG 0.5753 (chunk-level). `llm_tokens_total` 522,156 (was 473,236).
- `report --date 2026-11-03 --build-exit 0` → `eval/runs/week4-report-2026-11-03.md`, exit 0; states "No SM-4 gate at week 4 (checkpoint descriptive)". `dev-nodiacritics-v0` and `dev20` keep `git_commit` 221b5df (not re-run).
- Drop: **not run** — `live__fixed__word` stays for Story 3.5 Phase B (V0 re-run, 3.5 spec decision 2026-11-03). After 3.5 Phase B: `drop_collection.py` (owner pause 3), then `report --build-exit 0 --drop-exit <code>`.
- Verification: `pytest eval/tests api/tests` 1,668 passed, 372 skipped, 1 failed (`test_live_smoke.py::test_openai_checker_live_structured_output_parses`, the known OpenAI checker smoke deferred to 3.7); `verify_freeze.py` OK.

## Verification

**Commands:**
- `uv run --locked --project api pytest -q eval/tests api/tests` -- all pass
- `uv run --locked --with pytest==9.1.1 --with fonttools==4.63.0 python -m pytest -q tests` -- all pass
- `cd work && python scripts/eval_v2/verify_freeze.py` -- OK
