# Story 3.4 localhost integration verification

Date: 2026-11-03 (Asia/Saigon).

Application source: `4561ad458b254d5c29908f0f4d504f070cc2bf11`; this follow-up adds server test cases and verification documentation. The subsequent `cef19611435f7ce610236c841a486fed09d6d75e` commit only changes ignore rules; application/test sources were unchanged by it.

## Result

- Full API/eval suite: **2039 passed, 2 skipped**, 2 warnings, 580.67 seconds.
- Focused search adapter and SQL hydration suite: **149 passed, 0 skipped**, 1 warning, 52.53 seconds.
- The two full-suite skips are optional live-provider calls: `test_deepseek_live_generation_returns_text` and `test_openai_checker_live_structured_output_parses`. Provider API keys were not loaded.
- No test skipped for missing `DATABASE_URL` or `QDRANT_URL`.
- OpenAPI and generated TypeScript types remain unchanged.

The tests include unit and in-process integration coverage as well as actual PostgreSQL and Qdrant server operations. This is not an end-to-end run against external model providers or the full Supabase Auth stack.

## Actual local services

| Container | Image (matches CI) | Host endpoint | Observed version |
| --- | --- | --- | --- |
| `codex-rag-story34-postgres` | `pgvector/pgvector:0.8.7-pg16` | `127.0.0.1:55434` | PostgreSQL 16.15, pgvector 0.8.7 |
| `codex-rag-story34-qdrant` | `qdrant/qdrant:v1.19.2` | `http://127.0.0.1:56334` | Qdrant 1.19.2 |

Both containers bind only to loopback and were left running for inspection and reruns. They contain disposable test data; the application's `.env` was not changed or loaded into this run.

The `.env` file does contain database and Qdrant URLs, but they point to remote services. Earlier pytest runs read `os.environ` without loading `.env`; that caused the service tests to skip. Missing process variables did not mean the project lacked configuration. Local overrides avoid running migration/test fixtures against the remote application database.

## Story-specific server coverage

- All 12 date-boundary fixtures execute through Qdrant's HTTP server and agree with `effective_status_at`.
- V0/V3 with no domain or a specific domain verify date-window behavior together with lifecycle filtering. V0 retains an expired matching-domain document; V3 excludes it. Staging documents remain excluded.
- Existing Qdrant server tests cover payload indexes, metadata, snapshots/restoration, and typed missing-collection errors.
- The PostgreSQL hydration round trip executes the real SQL join and checks both a non-null expiry date and a null expiry date.

## Rerun from the repository root (PowerShell)

The password below is a disposable local test credential, matching CI.

```powershell
docker start codex-rag-story34-postgres codex-rag-story34-qdrant
docker exec codex-rag-story34-postgres pg_isready -U app -d app
Invoke-WebRequest http://127.0.0.1:56334/readyz

$env:PYTHONUTF8 = "1"
$env:DATABASE_URL = "postgresql://app:p@127.0.0.1:55434/app"
$env:QDRANT_URL = "http://127.0.0.1:56334"
$env:APP_ENV = "test"
$env:CI = "true"
Remove-Item Env:QDRANT_API_KEY -ErrorAction SilentlyContinue

uv run --locked --project api pytest -q -rs api/tests/test_search_index.py api/tests/test_chunks.py --junitxml=work/data/story-3-4-local-focused.xml
uv run --locked --project api pytest -q -rs api/tests eval/tests --junitxml=work/data/story-3-4-local-full.xml
```

The Codex Windows sandbox required approved execution outside the sandbox for Docker access and Python asyncio socketpair creation. Those runs used the normal user temporary directory, with `UV_CACHE_DIR` set to `F:/RAG/work/data/uv-cache`. A workspace-contained `TEMP` must not be used for the full suite because Git-discovery tests deliberately expect a directory outside the repository.

JUnit evidence from this run is available locally in the two `work/data/` files named above (gitignored).
