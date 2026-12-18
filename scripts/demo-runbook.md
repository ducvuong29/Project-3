# Demo runbook (Story 4.7a, NFR-7)

The demo runs on localhost: API (uvicorn) and web (Next.js) on this machine, against the Supabase
**dev** cloud project and the existing Qdrant Cloud `dev__` collections. No Cloud Run, no prod
Supabase, no `live__` or frozen `v*` collections. Generated reports go to `reports/` (gitignored
local record); snapshots go outside the repo.

## 1. Checklist (pass/fail)

Run from the repo root. Start the API and the web app, each in its own shell, and leave them running:

```
(cd api && uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8080)
(cd web && npm run dev)        # the UI on http://localhost:3000
```

Then:

```
python scripts/wake_services.py --env-file <dotenv> --report reports/demo-check-<UTC date>.md
```

Expected: `PASS supabase`, `PASS qdrant`, `PASS api`, exit 0. Any `FAIL` exits 1 and prints a `HINT`.

| Result | Action |
|---|---|
| `FAIL api` | start uvicorn as above, re-run |
| `FAIL qdrant` (timeout / 5xx) | the cluster is suspended: the owner resumes it in the Qdrant Cloud console, then re-run |
| `FAIL supabase` | check the dev project is not paused in the Supabase dashboard, then re-run |
| collections drifted or missing | `python scripts/wake_services.py --env-file <dotenv> --recover` (see below) |

`--recover` runs only when Qdrant answers: `sync_check --version dev`; if it exits non-zero,
`rebuild_index --version dev` into the same collection names, then `sync_check` again. It never
creates a new cluster or collection. Every step and exit code lands in the report.

## 2. T-24h rehearsal

1. Re-run section 1 exactly as on the day (API and web started cold, `--report` to a dated file).
2. All three lines must be `PASS`; keep the timestamped report under `reports/`.
3. On any `FAIL`: fix it (hint table above), re-run, keep the final all-PASS report as well.
4. Ask one real question in the UI and confirm a cited answer with a label appears.
5. Confirm a recent verified snapshot exists (section 3) and the fallback drill passed once.

## 3. Snapshot, verify, drill (fallback data)

Needs the local Supabase stack running (`supabase start`, Docker Desktop up): `pg_dump` runs inside
its DB container. `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` come from the
environment (dev project; `DATABASE_URL` is the dev cloud URL for `snapshot`, the localhost URL for `drill`, which `scripts/local_eval.sh` sets); values are never printed. A snapshot downloads every PDF from the dev bucket (egress); run it sparingly. Keep snapshots outside the repo, on the demo machine; they hold corpus text only (no user or history tables), so no personal data. One snapshot per UTC day: for a second one the same day, use another `--out`.

```
uv run --locked --project api python scripts/demo_snapshot.py snapshot --out <dir outside the repo>
uv run --locked --project api python scripts/demo_snapshot.py verify <dir>/<UTC date>
```

`snapshot` writes `app_tables.sql` (corpus tables only, never `auth.*`), `pdfs/`, `manifest.csv`,
`snapshot.json` (UTC time, git HEAD, manifest hash) and `SHA256SUMS`. A failed run deletes the
partial snapshot. `verify` exits 1 and names the first mismatching or missing file.

Restore drill, local stack only (the script refuses any non-localhost `DATABASE_URL` and a local DB
that already holds corpus rows; use `supabase db reset` and migrate first). Stop the demo API, or use
another port, then start an API against the local stack and drill:

```
bash scripts/local_eval.sh bash -c 'cd api && uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8081'
bash scripts/local_eval.sh uv run --locked --project api python scripts/demo_snapshot.py drill <dir>/<UTC date> --api-url http://127.0.0.1:8081
```

Steps: verify, restore into the local stack, `rebuild_index --version test`,
`sync_check --version test` (exit 0), one smoke question (first item of
`work/questions/eval_v2/smoke.json`) that must end with a `final` event. The report is
`reports/demo-drill-<UTC date>.md`. The drill needs `QDRANT_URL`, `QDRANT_API_KEY`, `EVAL_KEY` in the
environment and uses only the `test__` collection. The drill restores the database dump only: the
PDFs in the snapshot are checksummed but not uploaded to local Storage, and the retrieval index is
still Qdrant Cloud (`test__`), so the drill proves the Supabase side, not a Qdrant outage.

## 4. Fallback on the day

If dev Supabase is unavailable (a suspended Qdrant cluster is fixed by resuming it in the console, not by this fallback) and cannot be recovered in a few minutes: restore the
latest verified snapshot into the local stack (drill steps 1-4), run the API against it via
`scripts/local_eval.sh`, and demo from there.
