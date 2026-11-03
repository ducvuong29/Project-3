# eval/

Evaluation harness for the Vietnamese legal RAG system. `tools/` holds the
promoted copies of `work/tools/` (never duplicates) and `runner/` calls
`POST /v1/ask` only, never the pipeline.

| Path | Holds |
| --- | --- |
| `runner/` | Tier runner against the product endpoint |
| `tools/eval_retrieval.py` | Promoted scorer; `retrieval_metrics(run, gold, k=5)` scores article mode, pdf mode is diagnostic only |
| `tools/fixture_index.py` | In-memory BM25 fixture over `work/data/fulltext_cache` + `work/data/article_index` for Dev trials |
| `tools/` (later) | `build_split.py`, `verify_split.py` |
| `grading/` | Grading sample and agreement tooling |
| `runs/` | Run records and results; `model-selection-<date>.{md,json}` holds the pinned model selection |
| `questions/` | Question sets and split manifests |

Tests run with `uv run --locked --project api pytest -q eval/tests`. The
Story 3.1 selection record is `eval/runs/model-selection-2026-11-01.md`; pin
`api/config/models.yaml` from it with `python scripts/bakeoff.py --pin`.

## Week-4 checkpoint runbook (Story 3.3c)

`tools/week4_checkpoint.py` scores V0 only through `POST /v1/ask`
(`debug=true`, `stage_cache=false`) and reuses `eval_retrieval.py`; page mode is
`"pdf (diagnostic)"` and is never Recall@k. `fixtures/` holds the checked-in
Dev id lists; `runs/` receives the four JSON artifacts plus the markdown report.

**Preconditions (owner-approved):** the cloud project has migrations applied and
the 49-document seed done; `.env` has `DATABASE_URL`, `QDRANT_URL`,
`QDRANT_API_KEY` and `EVAL_KEY`; a Supabase user JWT is available (the route
requires a user; pass `--jwt` or set `EVAL_JWT`); the local backend runs with
`APP_ENV=prod` and reads `live__fixed__word`. The owner pauses the runbook before
(1) migrations + seed, (2) the paid runs, (3) the collection drop. The scripts
read `os.environ` and never source `.env`: export the values in the shell first
(`set -a; source .env; set +a`) and export `EVAL_JWT` by hand because
`.env.example` does not include it. The backend process also needs
`APP_ENV=prod`, `SUPABASE_URL` and the model provider keys it reads
(`OPENAI_API_KEY`, `DEEPSEEK_API_KEY`, `JINA_API_KEY`; see
`api/config/models.yaml`).

Run from the repository root with `PYTHONUTF8=1`. Choose one date and reuse it
everywhere: `export DATE=$(date +%F)`; every artifact and the report carry that
suffix. Each HTTP step defaults to `--base-url http://127.0.0.1:8000` and
`--collection live__fixed__word`; `--jwt`/`--eval-key` override
`EVAL_JWT`/`EVAL_KEY`. **Stop the runbook at the first non-zero exit code** and
fix that step before continuing.

| # | Step | Command | Expected exit |
|---:|---|---|---:|
| 0 | Start backend | `cd api && uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000` (own shell; leave running), then `curl -fsS http://127.0.0.1:8000/healthz` | 0 (`{"status":"ok"}`) |
| 1 | Rebuild fixed | `uv run --locked --project api python scripts/rebuild_index.py --version live --layout fixed --tokenizer word` | 0 (1 diff, 2 precondition, 4 unavailable, 5 fingerprint) |
| 2 | Write fixtures | `uv run --locked --project api python eval/tools/week4_checkpoint.py make-fixtures` | 0 (no network) |
| 3 | Dev-527 gate | `uv run --locked --project api python eval/tools/week4_checkpoint.py gate --jwt "$EVAL_JWT" --date "$DATE"` | 0 |
| 4 | No-diacritics slice | `uv run --locked --project api python eval/tools/week4_checkpoint.py nodiacritics --jwt "$EVAL_JWT" --date "$DATE"` | 0 |
| 5 | Dev-20 end to end | `uv run --locked --project api python eval/tools/week4_checkpoint.py dev20 --jwt "$EVAL_JWT" --date "$DATE"` | 0 |
| 6 | Latency | `uv run --locked --project api python eval/tools/week4_checkpoint.py latency --jwt "$EVAL_JWT" --date "$DATE"` | 0, or **1** when a client first `status` took >= 3000 ms (artifact still written, offending ids in `slow_ids`) |
| 7 | Report | `uv run --locked --project api python eval/tools/week4_checkpoint.py report --date "$DATE"` | 0 (2 when a run artifact is missing) |
| 8 | Drop fixed | `uv run --locked --project api python scripts/drop_collection.py --version live --layout fixed --tokenizer word` | 0 (already absent is a no-op; 2 refuses a non-fixed layout before any contact; 4 unavailable) |

The report is step 7 but must record the step-1 and step-8 exit codes. Run it
again after the drop with the observed codes, e.g.
`... report --date "$DATE" --build-exit 0 --drop-exit 0`; the second run
overwrites `runs/week4-report-<date>.md`.

`gate` and `nodiacritics` are retrieval-only (`stop_after=retrieve`, all 527
Dev items / the self-written stripped slice). `dev20` and `latency` are full V0
LLM runs on the Civil-Family scope (`dan_su`, `hon_nhan_gia_dinh`). The gate
still makes V0's split call on every item; token totals are recorded because
0-LLM retrieval-only runs wait for Story 4.3's stage cache. Latency runs 30
sequential requests with one warm-up excluded (owner 2026-11-03: reduced from
100 — the run must fit in one Supabase session-token lifetime); failed and
degraded requests are counted but excluded from the percentiles. The latency
artifact records the owner-approved deviation: a local backend against the
single cloud
Supabase/Qdrant project, not the deployed service.

The no-diacritics fixture is the only checked-in file with question text: it is
diacritic-stripped text of self-written Dev items with `-nd` ids and the
original gold. `dev20.json` and `latency30.json` carry Dev ids only (FR-30).
