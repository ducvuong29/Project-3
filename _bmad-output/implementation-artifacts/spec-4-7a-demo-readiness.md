---
title: 'Story 4.7a — Demo Readiness (localhost demo)'
type: 'feature'
created: '2026-12-09'
status: 'done'
baseline_commit: 'c88beb029b8433ce6bc9182656643f7e06356c3c'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-4-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** NFR-7 needs a pass/fail demo checklist with a rehearsed fallback, but `wake_services.py` only warm-pings (`OK`/`FAIL`), no snapshot/restore tooling exists, and the planning docs still assume a Cloud Run demo with `min-instances=1`.

**Approach:** The demo runs on localhost (API uvicorn + Next.js local) against the Supabase **dev** cloud project and the Qdrant Cloud cluster. Harden `wake_services.py` into the checklist (PASS/FAIL, report, Qdrant recovery), add a local snapshot + restore drill tool, write a demo runbook incl. the T-24h rehearsal, and update planning docs to the localhost decision.

**Owner decisions (2026-12-09):** capacity ACs already delivered by 2.10; `/eval` dashboard split to 4.7b (deferred-work); demo on localhost — no Cloud Run, no prod Supabase, no GCP, no `min-instances`; Supabase dev cloud + Qdrant Cloud; snapshot stored outside the repo; recorded demo video and Cloud Scheduler keep-alive out of scope; planning docs (compass, PRD/addendum NFR-7, ARCHITECTURE-SPINE, epics Story 4.7 ACs) updated in this story, owner reviews the diff before commit. Qdrant: the demo uses the existing `dev__` collections — no new cluster or collection is ever created; a suspended cluster is resumed by the owner in the console (script prints the hint), and `--recover` runs `sync_check --version dev` and only if out of sync/missing runs `rebuild_index --version dev` into the same collection names, then `sync_check` again. Restore drill targets the local Supabase stack (`supabase/`) + `test__` collection, never the dev (demo) DB. Spec kept whole at ~1,900 tokens (owner accepted).

## Boundaries & Constraints

**Always:** one PASS/FAIL line per dependency, exit non-zero on any FAIL; reports carry provenance (UTC date, `git rev-parse HEAD`, corpus fingerprint when available); snapshot has a `SHA256SUMS` file and a `verify` mode; secrets only by env var NAME — never printed, never in reports/snapshots' text output; dev-only targets (`dev__`/`test__` collections, dev DB).

**Never:** touch prod/`live__`/frozen `v*` collections; add GCP/Cloud Run/`min-instances` code; commit snapshot contents (outside repo); dump `auth.*`; edit frozen eval artifacts; touch the uncommitted `web/` changes in the working tree.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| All up | Supabase, Qdrant, local API respond | 3 lines `PASS supabase`/`PASS qdrant`/`PASS api`, exit 0 | — |
| API not started | `localhost:8080/healthz` refused | `FAIL api: <reason>` + hint to start uvicorn, exit 1 | others still checked |
| Qdrant suspended | timeout/5xx/connection error | `FAIL qdrant` + hint "resume cluster in Qdrant Cloud console, then re-run" | exit 1 |
| Collections drifted/missing | `--recover`, Qdrant reachable | `sync_check --version dev` → if non-zero, `rebuild_index --version dev` → `sync_check` again; all three steps + exit codes in report | step failure → stop, exit 1 |
| Snapshot | dev DB + bucket `rag-corpus-store` | `<out>/<UTC date>/`: app-table dump, `pdfs/`, `manifest.csv`, `SHA256SUMS`, `snapshot.json` provenance | partial snapshot deleted, exit 1 |
| Verify tampered | one file changed | names the mismatching file, exit 1 | — |
| Restore drill | valid snapshot, local stack running | restore dump into local Supabase stack (refuse non-localhost DB), `rebuild_index --version test`, `sync_check --version test` exit 0, one smoke question answered | any step fails → exit 1, report says which |

</frozen-after-approval>

## Code Map

- `scripts/wake_services.py` -- `dependencies()` L56-75, `ping()` L78 prints `OK`/`FAIL`, `run()` L103; env names `SUPABASE_URL|SUPABASE_DEV_URL`, `SUPABASE_ANON_KEY|SUPABASE_DEV_ANON_KEY`, `QDRANT_URL`, `QDRANT_API_KEY`, `API_URL|API_BASE_URL` (default `http://localhost:8080`), `--env-file`. Change `OK`→`PASS`; add `--report`, `--recover`.
- `tests/test_wake_services.py` -- 10 tests with real `ThreadingHTTPServer`; update for PASS, add report/recover cases.
- `tests/test_repo_layout.py` -- `REQUIRED_FILES`; add new scripts.
- `scripts/rebuild_index.py`, `scripts/sync_check.py` -- `main(argv, environ, make_index, open_db)`, `--version dev|test`, exit 0 = in sync; reuse via subprocess or `main`. Helpers in `api/rag/index_sync.py`.
- `scripts/capacity_report.py` -- reuse `_git_head` L495, `_utcnow`/`_iso_z` L487-491, `_frozen_versions` L626, `_write_report` L991; report convention `reports/` at repo root.
- `scripts/local_eval_seed.py` -- pg_dump (data-only, corpus tables) via Docker; reuse table list + dump command for snapshot/restore.
- `scripts/restore_corpus.py` -- prod-only Qdrant restore; reuse only its SHA-256 helper pattern; do not change.
- `api/adapters/object_store/supabase.py` -- Storage `connect`; PDFs at `documents/{doc_id}.pdf`, bucket `STORAGE_BUCKET` default `rag-corpus-store` (`sync_check.py:39`).
- `corpus/manifest.csv` -- copied into snapshot.
- `eval/runner/runner.py` -- how `POST /v1/ask` is called with `EVAL_KEY`; reuse for the one smoke question (first item of `work/questions/eval_v2/smoke.json`).
- Planning: `project-compass.md` L218-219, `prds/prd-RAG-2026-10-14/prd.md` L628 (NFR-7) + `addendum.md`, `architecture/.../ARCHITECTURE-SPINE.md` L396 + changelog, `epics.md` L115 + Story 4.7 L4564-4662.

## Tasks & Acceptance

**Execution:**
- [ ] `scripts/wake_services.py` -- PASS/FAIL lines, `--report PATH` (markdown with provenance + each line + timestamp), `--recover` (sync_check → rebuild only if needed → sync_check, dev collections) -- AC1/AC2
- [ ] `tests/test_wake_services.py` -- update + cover matrix rows 1-3 -- regression
- [ ] `scripts/demo_snapshot.py` -- subcommands `snapshot --out`, `verify DIR`, `drill DIR` (local Supabase stack + `test__`, reuse `local_eval_seed.py` Docker pg path) -- AC4
- [ ] `api/tests/test_demo_snapshot.py` -- fakes for DB/Storage/subprocess; checksum, tamper, partial-failure cleanup, drill step failure -- matrix rows 4-6
- [ ] `tests/test_repo_layout.py` -- register new script -- layout guard
- [ ] `reports/demo-runbook.md` -- checklist order, T-24h rehearsal (re-run, all PASS, timestamped report kept, fix-and-rerun), snapshot/drill commands, start commands for API/web -- AC5
- [ ] Planning docs listed in Code Map -- replace Cloud Run/min-instances demo with localhost decision; Story 4.7 ACs: drop capacity (done in 2.10), Cloud Run `/healthz`→local API `/healthz`, drop min-instances AC, Qdrant AC → resume + sync_check/rebuild of existing collections, drill AC → local stack, mark dashboard as 4.7b, optional and not planned (owner 2026-12-17) -- owner decision
- [ ] `_bmad-output/implementation-artifacts/sprint-status.yaml` -- 4-7 status -- tracking

**Acceptance Criteria:**
- Given the env file for dev, when `python scripts/wake_services.py --report reports/demo-check-<date>.md` runs, then the report holds 3 PASS/FAIL lines, UTC timestamp and git HEAD, and exit code matches.
- Given a snapshot directory, when `demo_snapshot.py verify` runs, then every file in `SHA256SUMS` is checked and exit 0 only if all match.
- Given a snapshot, when `demo_snapshot.py drill` runs, then `sync_check --version test` exits 0 and the smoke question returns a terminal answer event, all logged in a report.
- Given the planning docs, when grepped for `min-instances`, then no remaining demo requirement depends on Cloud Run.

## Implementation Notes

- Runbook lives at `scripts/demo-runbook.md`, not `reports/demo-runbook.md`: `reports/` is gitignored (local record), so a runbook there would never be committed. Generated reports still go to `reports/`.
- `--recover` follows the frozen matrix literally: any non-zero `sync_check` triggers `rebuild_index`; it additionally requires Supabase and Qdrant both PASS.
- Drill refuses to restore over a populated local DB (no truncate), uses `--single-transaction`, and expects the API for the smoke question to be started via `scripts/local_eval.sh` (port 8081 suggested).
- Not run live (see report): real snapshot, drill, wake_services against dev.

## Spec Change Log

## Review Triage Log

| Finding | Verdict | Route | Evidence |
|---|---|---|---|
| recover rebuilds on any non-zero sync_check (blind, edge, claim) | medium | carried to owner | Matches frozen matrix text "if non-zero"; left as specified. Owner may narrow to exit 1 only. |
| recover gated by results[1] position; Supabase must also PASS (blind, edge) | medium | patch | Now looks up by name and needs Supabase and Qdrant PASS; tests added. |
| wake_services run_step stderr not scrubbed (edge) | medium | patch | `_scrub` added; test. |
| HINT lines missing from report; no Supabase hint (blind, edge) | low | patch | Hints in report; Supabase hint added; tests. |
| Ctrl-C leaves partial snapshot (blind, edge) | medium | patch | BaseException cleanup; test. |
| Empty bucket accepted; basename collision overwrites (blind, edge, gap) | medium | patch | Empty bucket fails; relative paths kept; tests. |
| verify ignores unlisted files, required entries, uppercase digest, unreadable sums (blind, edge, gap) | medium | patch | Checks added; tests. |
| is_local_dsn bypass by host= query or multi-host (edge) | medium | patch | Rejected; test. |
| restore not atomic (edge) | low | patch | `--single-transaction`. |
| Port 8080 clash in drill runbook; DATABASE_URL ambiguity; PDFs not restored; Qdrant not covered by fallback (blind, edge) | medium | patch (docs) | Runbook uses 8081, explains env, states drill limits. |
| main() wiring, row-count parsing, run_script scrub untested; vacuous secret assertion (gap, blind) | medium | patch | Tests added; assertion fixed. default_smoke/default_store need live services. |
| Runbook path differs from spec (edge claim) | low | carried to owner | reports/ is gitignored; see Implementation Notes. |
| Smoke does not check citation/label; restore-count zero check; run_step kills only wrapper on timeout; report OSError; duplicated helpers; ping structured result; same-day snapshot refusal; smoke.json first item blank | low | defer (rejected as low, fix adds complexity) | Not recorded in deferred-work.md because that file has unrelated uncommitted edits. |

## Verification

**Commands:**
- `python -m pytest -q tests` (repo root) -- expected: pass
- `python -m pytest -q api/tests/test_demo_snapshot.py` -- expected: pass
- `python scripts/wake_services.py --env-file .env` -- expected: 3 PASS/FAIL lines (manual, local API started)

**Manual checks:**
- Real snapshot + verify + drill run once on dev; report saved under `reports/`.
