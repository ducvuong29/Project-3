<!-- bmad:context -->
<!-- Verified 2026-10-19 against 2d7e9d2. Managed by bmad-project-context; edits inside this block are replaced on refresh. Keep anything you want preserved outside the markers. -->

## Vietnamese legal RAG with reliability labels (Project 3, HUST thesis)

Builds a RAG system for Vietnamese law that only shows grounded claims, with ✅/⚠️/❌ reliability labels. Stack (decided, app not built yet): Next.js UI + FastAPI RAG logic + Supabase source of truth + Qdrant search index. Current work is the evaluation corpus and question set under `work/`. Product scope is frozen since 2026-10-16; decisions live in `_bmad-output/planning-artifacts/project-compass.md` (single source), PRD + addendum, and `ARCHITECTURE-SPINE.md` (ADs).

## Policy

- Never commit secrets; `.env*` is gitignored, but `*.key`/`*.pem` are not — add a gitignore entry before adding any such file.
- Push straight to `main` is fine (solo project, dev phase).
- Keep planning docs consistent: when a decision changes, update the compass, PRD/addendum and ADs together. Never edit planning docs or `work/corpus/manifest.csv` without the owner's approval.
- Never modify frozen eval artifacts — `questions/eval_v2/master.json`, `dev.json`, `test.json`, `smoke.json`, `split_manifest.json` — regenerate via `scripts/eval_v2/` and re-freeze instead.
- Never republish or paraphrase ALQAC questions; only self-written questions, scripts and ID mappings may be published (FR-30).
- Tune only on the dev split; the test split runs exactly once, in the final Project 3 run, including retrieval (FR-29) — once per confirmatory experiment/corpus version: the separate thesis-phase experiment on corpus v2 may retrieve over the full pool including the Test side (retrieval-only, no LLM; owner decision 2026-10-21).

## Where things are

- Corpus tooling: `work/tools/` (CLI tools + pytest tests, README in the folder); pipeline scripts: `work/scripts/eval_v2/`
- Eval question set (frozen): `work/questions/eval_v2/`; working on questions? Read `work/questions/v3_work/RULES.md` first; final numbers live in `work/questions/README_eval_v2.md`
- Data: `work/corpus/manifest.csv`, `work/data/` (caches, gitignored), `work/raw/pdfs/` (gitignored)
- Reports: `work/reports/`; review records: `work/questions/**/reviews/`

## Running and verifying

- Python 3.14; deps: pymupdf, openpyxl, pytest. On Windows, set `PYTHONUTF8=1` before running Python (Vietnamese output).
- Tests: `python -m pytest -q tools/tests` from `work/` (161 tests, ~2 s).
- Validate data: `python tools/schema.py questions/eval_v2/master.json` (`--no-refs` for smoke) and `python tools/manifest.py validate corpus/manifest.csv --pdf-dir raw/pdfs`.
- After any data change: `python scripts/eval_v2/verify_split.py` (exits 1 on leakage), then `python scripts/eval_v2/check_v3.py` (verbatim quotes + gold currency), then `python scripts/eval_v2/freeze.py`.

## Conventions that differ from defaults

- Effective status is computed from `effective_date`/`expiry_date`/`replaced_by` at `question_date`; never read the `role` column.
- `expiry_date` is the last day in force; in force at D iff `effective_date <= D <= expiry_date`. Default `question_date` for eval items: 2025-06-01; any other date needs `date_rationale`.
- Never write "the law does not regulate"; the refusal text is "Không tìm thấy quy định trong các văn bản đã tra cứu".
- Article text is always checked against `work/data/fulltext_cache/<file>.txt` — never from memory.
- Before implementing anything non-trivial, propose the senior best-practice approach and surface tradeoffs; keep code readable and refactorable.

## Known pitfalls

- `FREEZE.sha256` checks out with CRLF on Windows: `sha256sum -c` fails on all entries until `\r` is stripped.
- Evidence pages are the article span from `work/data/article_index/<file>.json`, not the quote's page; quotes must be verbatim from the fulltext cache (NFC), with no page markers (`=====PAGE n=====`) inside.
- A blank `question_date` or gold not in force at that date silently invalidates the item.
- Duplicate/ALQAC checks that scan only one `question_type` miss near-duplicates in the others.
- Corpus facts go stale: 49 documents (not 47); the 6 scanned PDFs now have text layers.

<!-- /bmad:context -->
