# Project-3

## Local demo

Start the API (http://127.0.0.1:8000) and the web UI (http://localhost:3000) with one command:

```bash
bash scripts/dev.sh                                          # Git Bash / Linux / macOS
powershell -ExecutionPolicy Bypass -File scripts/dev.ps1     # PowerShell
```

The launcher loads the repo `.env`, forces `APP_ENV=prod` (only prod may read the `live__`
collections) and stops both servers on Ctrl+C. The API itself never reads `.env`, so tests and
Cloud Run are unaffected. Needed: `.env` with `SUPABASE_URL`, `DATABASE_URL`, `QDRANT_URL`,
`QDRANT_API_KEY`, `DEEPINFRA_API_KEY` (embedding + rerank), `DEEPSEEK_API_KEY` (generation);
`web/.env.local` pointing at the same Supabase project; `npm ci` done in `web/`.
`/healthz` does not check the model keys: ask one question to confirm the full pipeline.
