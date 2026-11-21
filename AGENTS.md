<!-- bmad:context -->
<!-- Verified 2026-10-19 against 2d7e9d2. Managed by bmad-project-context; edits inside this block are replaced on refresh. Keep anything you want preserved outside the markers. -->

## Vietnamese legal RAG with reliability labels (Project 3, HUST thesis)

Builds a RAG system for Vietnamese law that shows cited claims with an answer-level ✅/⚠️/❌ label; production is `V6` (V3 + abstain prompt) and the Grounding Check runs offline only (eval/monitoring), never on the answer path (sprint change 2026-11-21). Stack (decided, app not built yet): Next.js UI + FastAPI RAG logic + Supabase source of truth + Qdrant search index. Current work is the evaluation corpus and question set under `work/`. Product scope is frozen since 2026-10-16; decisions live in `_bmad-output/planning-artifacts/project-compass.md` (single source), PRD + addendum, and `ARCHITECTURE-SPINE.md` (ADs).

## Policy

- Never commit secrets; `.env*` is gitignored, but `*.key`/`*.pem` are not — add a gitignore entry before adding any such file.
- Development lands on `develop` (direct pushes fine); `main` is production-only and receives merges from `develop` only when CI is green.
- Keep planning docs consistent: when a decision changes, update the compass, PRD/addendum and ADs together. Never edit planning docs or `work/corpus/manifest.csv` without the owner's approval.
- Never modify frozen eval artifacts — `questions/eval_v2/master.json`, `dev.json`, `test.json`, `smoke.json`, `split_manifest.json` — regenerate via `scripts/eval_v2/` and re-freeze instead.
- Never republish or paraphrase ALQAC questions; only self-written questions, scripts and ID mappings may be published (FR-30).
- Tune only on the dev split; the test split runs exactly once, in the final Project 3 run, including retrieval (FR-29) — once per confirmatory experiment/corpus version: the separate thesis-phase experiment on corpus v2 may retrieve over the full pool including the Test side (retrieval-only, no LLM; owner decision 2026-10-21).

## Skills first

Before writing or changing code in these areas, invoke the matching skill via the Skill tool — do not rely on memory:

| Work | Skill |
|---|---|
| SQL migrations, RLS, indexes, Supabase/Postgres (`api/db/migrations/`) | `supabase-postgres-best-practices` |
| Qdrant collections, hybrid search, retrieval quality | `qdrant-search-quality` |
| Python tests (`tests/`, `work/tools/tests/`) | `python-testing-patterns` |
| `web/` UI, layout, styling | `frontend-design` |
| Claude/Anthropic API usage | `claude-api` |

If a skill exists for the task and you skipped it, say why.

## Where things are

- App + CI: `api/` (FastAPI), `web/` (Next.js), `scripts/` (migrate.py, check_contract.py, wake_services.py), `tests/` (root: layout + script + workflow guards), `.github/workflows/ci.yml` (six CI jobs incl. `integration`, which migrates dev and runs `api/integration_tests/`, + two secret-gated deploy jobs on main)
- Corpus tooling: `work/tools/` (CLI tools + pytest tests, README in the folder); pipeline scripts: `work/scripts/eval_v2/`
- Eval question set (frozen): `work/questions/eval_v2/`; working on questions? Read `work/questions/v3_work/RULES.md` first; final numbers live in `work/questions/README_eval_v2.md`
- Data: `work/corpus/manifest.csv`, `work/data/` (caches, gitignored), `work/raw/pdfs/` (gitignored)
- Reports: `work/reports/`; review records: `work/questions/**/reviews/`

## Running and verifying

- Python 3.14; deps: pymupdf, openpyxl, pytest. On Windows, set `PYTHONUTF8=1` before running Python (Vietnamese output).
- Tests: `python -m pytest -q tools/tests` from `work/` (161 tests, ~2 s); root suite: `python -m pytest -q tests` from the repo root.
- Frozen-data gate: `python scripts/eval_v2/verify_freeze.py` from `work/` (canonical LF git-blob hashes).
- Validate data: `python tools/schema.py questions/eval_v2/master.json` (`--no-refs` for smoke) and `python tools/manifest.py validate corpus/manifest.csv --pdf-dir raw/pdfs`.
- Eval runs use the local Supabase stack (`supabase/`, via `bash scripts/local_eval.sh <cmd>`), never the cloud project, to stay inside the egress quota; setup in `eval/README.md`. If Docker is needed and not running, start Docker Desktop yourself without asking.
- After any data change: `python scripts/eval_v2/verify_split.py` (exits 1 on leakage), then `python scripts/eval_v2/check_v3.py` (verbatim quotes + gold currency), then `python scripts/eval_v2/freeze.py`.

## Conventions that differ from defaults

- Effective status is computed from `effective_date`/`expiry_date`/`replaced_by` at `question_date`; never read the `role` column.
- `expiry_date` is the last day in force; in force at D iff `effective_date <= D <= expiry_date`. Default `question_date` for eval items: 2025-06-01; any other date needs `date_rationale`.
- Never write "the law does not regulate"; the refusal text is "Không tìm thấy quy định trong các văn bản đã tra cứu".
- Article text is always checked against `work/data/fulltext_cache/<file>.txt` — never from memory.
- Before implementing anything non-trivial, propose the senior best-practice approach and surface tradeoffs; keep code readable and refactorable.

## Known pitfalls

- `FREEZE.sha256` hashes are canonical LF (git-blob) content — verify with `python scripts/eval_v2/verify_freeze.py` from `work/`, never `sha256sum -c` on a CRLF checkout.
- Evidence pages are the article span from `work/data/article_index/<file>.json`, not the quote's page; quotes must be verbatim from the fulltext cache (NFC), with no page markers (`=====PAGE n=====`) inside.
- A blank `question_date` or gold not in force at that date silently invalidates the item.
- Duplicate/ALQAC checks that scan only one `question_type` miss near-duplicates in the others.
- Corpus facts go stale: 49 documents (not 47); the 6 scanned PDFs now have text layers.

<!-- /bmad:context -->

<!-- codex:secret-access-policy -->
## Secret access: names by default, values by explicit allowlist

- OPENAI_API_KEY and DEEPSEEK_API_KEY values are NEVER allowed in model context, even if someone adds them to an allowlist. Show only their names and set/empty state; no prefix, suffix, length, hash or encoded representation.

- Default: secret values must never enter model context, tool output, chat, logs, artifacts, diffs, or commits. This applies to .env/.env.*, process environments, shell profiles and backups, credential stores, connection strings, URLs containing credentials, authorization headers, and private keys.
- Never open or dump a secret-bearing file with read_file, Get-Content, cat, type, rg/grep, a browser, an MCP tool, or any equivalent. Never dump process environments, shell profiles, request headers, or configuration objects that can contain credentials. Never read raw content into model context and redact it afterward.
- It is permitted to run a local filtering operation that reads a file internally and returns ONLY variable names and present/missing booleans. The operation must discard values before writing stdout/stderr or artifacts, and must not print matching source lines, parse-error excerpts, prefixes, suffixes, hashes, lengths, or encoded versions of secrets. If safe filtering cannot be guaranteed, stop and ask for a sanitized schema/template.
- A value may be returned only when the human explicitly approved that exact variable name for disclosure to the model AND it appears in the current project's .codex/env-value-allowlist.json under allowed_value_names. Missing file or empty list means no values may be disclosed. No wildcard, prefix, NEXT_PUBLIC_ assumption, or automatic approval is permitted. Do not edit the allowlist without an explicit human instruction naming the variables.
- An ordinary request to debug, test, deploy, inspect configuration, or use a provider authorizes no secret disclosure. Permission for a local process to consume a credential does not authorize returning that credential to the model. Keep values inside the local process and report only sanitized success/failure metadata.
- Names may be obtained from a sanitized variable inventory or from a template through a local name-only filter; templates are not automatically approved for value disclosure. For an approved value, filter locally to the exact approved names before any output; never output the rest of the file.
- Do not bypass this policy using other tools, subprocesses, backups, alternate files, environment expansion, encoding, network requests, or sandbox escalation. If access is denied or a task requires exposing an unapproved value, stop that operation and request only the needed variable NAME approval, never ask the human to paste its value.
- Before returning diagnostic output, ensure exceptions, tracebacks, verbose HTTP output and generated files cannot contain credentials. Do not send secrets to subagents or external services except the explicitly authorized provider call that consumes them locally.
- In F:\RAG use only the sanitized viewer: python "F:/RAG/.codex/hooks/protect_env.py" --view ".env". The guard must be reviewed/trusted in Codex before relying on its blocking and output filtering. Do not disable or bypass it; unsupported dotenv syntax fails closed.
<!-- /codex:secret-access-policy -->