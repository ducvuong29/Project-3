---
title: 'One Data Contract'
type: 'feature'
created: '2026-10-23'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 2630e228c7c1593fae3b646b76dcf94145509f80
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-1-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** No contract module exists, so web (Epic 3) and eval (Epic 4) have nothing generated to build against; CI's `contract` job is a placeholder (`scripts/check_contract.py`) that fails the moment a contract file appears.

**Approach:** Define every `/v1/ask` model once in `api/rag/contracts.py` (AskRequest, ten events, shared models, a stream-grammar validator), export a deterministic `api/openapi.json`, generate `web/lib/api-types.ts` with openapi-typescript 7.13.0, and turn the `contract` job into a real regen check + oasdiff breaking/version gate, plus an ESLint rule that keeps contract names in the generated file.

## Decisions

- **History** — client-sent, authoritative (PRD FR-19, owner 2026-10-22), not provisional. Turn `{question, answer?}`; `answer` is display/rewrite context only, never a grounding source (model docstring).
- **Length caps (owner 2026-10-23, spec review)** — `question` ≤ 2000 chars, history `question` ≤ 2000, history `answer` ≤ 8000; over-length → 422.
- **PR contract base (owner 2026-10-23, code review)** — on `pull_request` the gate compares against `merge-base(PR base SHA, HEAD)`, not the base tip, so a base branch that moved on cannot fail the PR spuriously; push/unreachable rules unchanged.
- **Spec review pass (2026-10-23)** — revisions A1–A16 applied; rejected by design: error-after-claim (AD-3/AD-4), eval-field gating in the contract (AD-12, route in 3.9), enum `domain`/`corpus_version` (data-driven).

## Boundaries & Constraints

**Always:**
- Pydantic 2.14.1, `extra="forbid"` on every model, snake_case. Every text field (nested too) uses an `NfcStr` alias (NFC-normalize, then strip where non-blank is required).
- Enums: `rung` ∈ {B0, B2, V0, V1a, V1a_nofeat, V1b, V2, V2_syl, V3, V4, V5a, V5b, V5a_v4, V5b_v4, B_thr, B_prompt, prod}; `stop_after` ∈ {retrieve, rerank, context}; `verdict` ∈ {grounded, unsupported, unchecked}; `question_date_source` ∈ {request, today}; `status.step` ∈ {split, retrieve, rerank, generate, check}; `answer_status` ∈ {fully, partial, refused, null}; claim `kind` ∈ {answer, exception}; gap `kind` ∈ {part_not_found, claim_dropped, domain_limited, pages_unindexed}; error `code` ∈ {grounding_unavailable, generation_failed, corpus_mismatch, layout_unavailable, internal}; Citation `source` ∈ {checker, generator} default checker. Payload fields exactly as spine Contract table; `usage.timings_ms` = AD-17 keys (`lang_check … total`, `time_to_first_status_ms`), each `int|None`.
- `AskRequest`: `question` required non-blank; `history: list[Turn]` default `[]`, ≤3, null → 422; `domain: str|None=None`; `rung="prod"`; `corpus_version="live"`; `question_date` — before-validator accepts only `str` matching `^\d{4}-\d{2}-\d{2}$` then `date.fromisoformat`; `debug=False`; `eval_mode: EvalMode{options: list[NfcStr]}|None`; `stop_after|None`; `stage_cache=False`.
- Events `AskEventMeta … AskEventError`: `type` literal, `schema_version: Literal[SCHEMA_VERSION]` (=1; owner in module docstring), `request_id: UUID`, `seq: StrictInt ≥1`. `AskEvent` = `RootModel` discriminated on `type` (a named component).
- `validate_stream(events)` accepts dicts or models (dicts via `TypeAdapter`; failure → `StreamError` naming the rule) and enforces: non-empty; `seq` = 1..n; one `request_id`/`schema_version`; `meta` first and unique (pre-stream failures are HTTP 4xx/409, never events); `status`/`parts`/`retrieved` only before the first `claim`/`gap`; `parts` before `retrieved`; ≤1 `retrieved`, ≤1 `debug`; exactly one terminal ∈ {final, clarify, error}, last; `debug` immediately before the terminal; no `error` after a `claim`; a `clarify` stream has no `claim`/`gap`; a `final` with `stopped_after` has `answer_status=null` and no `claim`/`gap`.
- `scripts/export_openapi.py`: a FastAPI instance = `create_app(Settings(...defaults))` routes + a documentation-only `POST /v1/ask` router (body `AskRequest`; 200 `text/event-stream` → `$ref AskEvent`; `$defs` hoisted into `components.schemas`), `separate_input_output_schemas=False`, `info.version = str(SCHEMA_VERSION)`. The served app never mounts the docs router. Writes `json.dumps(sort_keys=True, indent=2, ensure_ascii=False)+"\n"`, `newline="\n"`; `--check` exits 1 on drift or missing file.
- `gen:types` = `openapi-typescript ../api/openapi.json -o lib/api-types.ts --root-types --root-types-no-schema-prefix`. `.gitattributes`: both generated files `text eol=lf`.
- `contract` job (`fetch-depth: 0`): `uv sync --locked --project api` → export → setup-node + `npm ci` → `gen:types` → `git status --porcelain -- api/openapi.json web/lib/api-types.ts` must be empty → `check_contract.py --base <ref>`. Base = PR base SHA; on push `github.event.before`, all-zeros → merge-base with `origin/main`; unreachable base → fail with message.
- `check_contract.py`: oasdiff 1.34.1 (tarball sha256-verified) `breaking --format json`; ERR+WARN count as breaking; tool error → exit 2. Versions compared as `int`: non-integer, head < base, corrupt base JSON, or base-has-file/head-missing → exit 1; breaking without head > base → exit 1 listing changes; bump without breaking allowed; base lacking `api/openapi.json` → printed SKIP, exit 0. A structural `components.schemas` diff covers whichever of the four epic cases (field/event removed, type changed, enum value removed, required added) the spike shows oasdiff misses.
- ESLint 10.13.0 + typescript-eslint 8.72.0 flat config (no eslint-config-next): `no-restricted-syntax` errors on declaring (interface/type/class/enum) or importing/re-exporting (incl. `import type`, `export … from`, `export *`) names `/^(AskRequest|AskEvent\w*|Citation|Part|Usage)$/` unless the source is `@/lib/api-types` or a relative `lib/api-types`; `lib/api-types.ts` and `.next/**` ignored. `npm run lint` in unit job; `tsc --noEmit` green.
- SSE-parser rule (reject unknown `schema_version`) recorded in the contracts.py docstring with the bump procedure (Literal + regen + fixture); implementation is Epic 3.

**Never:**
- Hand-written TS contract types or alias files; a served `/v1/ask` (Story 3.9); timestamps/unsorted keys in `openapi.json`; `sys.path` hacks; editing planning docs or frozen eval artifacts.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected | Error Handling |
|----------|--------------|----------|----------------|
| Minimal body | `{"question":"…"}` | defaults applied, `history=[]` | N/A |
| Bad body | rung `X`; stop_after `foo`; 4 turns; `history:null`; no/blank/2001-char question; unknown key; question_date `01/06/2025`, `20250601`, `2025-02-30`, `2025-06-01T00:00`, int | 422 each | FastAPI validation |
| Non-NFC text | decomposed Vietnamese in question/turn | stored NFC | N/A |
| Valid streams | full answer; stop_after=retrieve (+debug); clarify after status; meta+error | pass | N/A |
| Grammar breaks | empty; error after claim; two terminals; debug after final; seq gap/0; claim in clarify stream; unknown type | `StreamError` naming rule | test asserts message |
| Export twice | no change | byte-identical | N/A |
| No regen | contracts.py changed only, or new generated file untracked | porcelain non-empty → red | job red |
| Breaking, no bump / with bump / bump only | field removed v1→v1 / v1→v2 / no change v1→v2 | exit 1 / 0 / 0 | lists changes |
| Bad versions | head < base, `"x"`, corrupt base, head file deleted | exit 1 | message |
| First contract PR | base lacks api/openapi.json | SKIP, exit 0 | N/A |
| oasdiff crash | bad binary/spec | exit 2 | message |

</frozen-after-approval>

## Code Map

- `api/app/main.py` `create_app(settings)` — reuse for export with explicit default `Settings`; served app unchanged. `api/config/settings.py` — all fields have defaults (verified).
- `api/pyproject.toml` — fastapi 0.159.1 / pydantic 2.14.1; dev group has pytest; `pythonpath=["."]` (imports `rag.contracts`).
- `scripts/check_contract.py` + `tests/test_check_contract.py` — placeholder + tests: replace wholesale (keep stdlib-only, path-loaded test style).
- `.github/workflows/ci.yml:83-101` `contract` job; unit job web steps (add lint) and an eval step after api tests: `uv run --locked --project api pytest -q eval/tests`. `tests/test_ci_workflow.py` asserts job ids + timeouts (`contract: 10` — raise if needed).
- `tests/test_repo_layout.py` `REQUIRED_FILES` — add new paths.
- `web/package.json` — openapi-typescript 7.13.0 present; peers verified: typescript-eslint 8.72.0 accepts eslint ^10 and TS <6.1.
- `eval/` — README + `.gitkeep` dirs only; add `eval/pytest.ini` (`pythonpath = ../api`) and `eval/tests/`.
- Spine Contract table (~L248–261), AD-3/AD-4/AD-17/AD-18 — field source.

## Tasks & Acceptance

**Execution:**
- [x] Spike: oasdiff 1.34.1 Windows binary on four fixture pairs (epic breaking cases, response-side) -- record detected levels in Implementation Notes -- sizes the structural fallback
- [x] `api/rag/contracts.py` -- models, `NfcStr`, `SCHEMA_VERSION`, `AskEvent`, `validate_stream`, docstring rules -- AC 1–2
- [x] `api/app/routes/contract_docs.py` -- docs-only router -- AD-3
- [x] `scripts/export_openapi.py` + `api/openapi.json` + `.gitattributes` -- deterministic export, `--check` -- AC 1
- [x] `web/package.json`, `web/package-lock.json`, `web/eslint.config.mjs`, `web/lib/api-types.ts` -- scripts, pinned deps, rule, generated types -- AC 1, 3
- [x] `scripts/check_contract.py` -- gate per Boundaries, injectable runner -- AC 3
- [x] `.github/workflows/ci.yml` -- real contract job; lint + eval step in unit -- AC 3
- [x] `api/tests/test_stream_contract.py` -- request matrix, discriminator, envelope, meta provenance, `final.usage`, clarify/error shape, component names exact, served app lacks `/v1/ask`, export determinism -- AC 1–2
- [x] `eval/scripts/make_fixture.py` + `eval/tests/fixtures/*.sse` + `eval/tests/test_contract.py` -- fixtures built from models; parse SSE (`event:` == `type`), validate via contracts + jsonschema of openapi.json, grammar cases -- AC 2
- [x] `tests/test_check_contract.py`, `tests/test_ci_workflow.py`, `tests/test_repo_layout.py`, `web/tests/contract-lint.test.ts` -- gate matrix with fake oasdiff, workflow steps, layout, ESLint violations + non-violations -- AC 3

**Acceptance Criteria:**
- Given the repo, when export runs twice and `gen:types` runs, then nothing changes, and `tsc --noEmit` + `npm run lint` pass.
- Given a PR touching contracts.py, when CI runs, then the contract job fails on missing regen or an unbumped breaking change and passes otherwise.

## Spec Change Log

## Review Triage Log

Spec review (2026-10-23, adversarial + edge-case-hunter, 41 findings): A1 root types/event names, A2 input/output split, A3 SSE schema hoisting, A4 oasdiff spike + structural fallback, A5 base ref/fetch-depth, A6 int version gate, A7 tool error/checksum, A8 CRLF `.gitattributes`, A9 untracked files, A10 strict ISO date, A11 grammar predicates, A12 ESLint selectors, A13 enums listed, A14 NFC/seq/history types, A15 generated fixtures, A16 eval pytest config — applied. Rejected: error-after-claim (by design), eval gating in models (route), domain/corpus enums (data-driven), create_app needs env (false — defaults), job rename breaks checks (no protection; ids unchanged).

Code review pass 1 (2026-10-23) — blind-hunter (BH), edge-case-hunter (EC), verification-gap (VG):

- VG-1/BH-3 duplicate meta/retrieved/debug rules untested; seq-zero case matches any "seq" — medium (pre-verified) → patch (four grammar cases + exact message).
- BH-2/VG-1b schema_version-identical check is dead (Literal rejects first) — low — verified → patch (delete).
- EC-7 [parts, retrieved, parts] passes (only first index compared) — low — verified → patch.
- BH-12 question_date rejects `date` instances from Python callers — medium — verified (before-validator accepts str only) → patch (accept date, reject datetime).
- VG-2/BH-8/EC-6 structural diff ignores anyOf/items/additionalProperties/const and required removal — medium — verified (e.g. citations items $ref swap unreported) → patch.
- EC-1/BH-9 PR compares against base tip, not merge-base — medium — verified; frozen decision amended by owner 2026-10-23 → patch (merge-base).
- EC-2/BH-9 force-push `before` unreachable → job red — low — reject: frozen decision "unreachable base → fail with message"; develop force-pushes are not part of the workflow.
- VG-other-2 stray `application/json: {}` on documented 200 — low — verified in openapi.json; Epic 3 consumers would meet it in api-types.ts → patch.
- EC-15 export ModuleNotFoundError hint misleads for non-api modules — low — verified → patch (direct correction).
- VG-3/BH-10/EC-13/EC-14 ESLint rule covers only the AC's five names; local `export { X as Part }`, var declarations, .js files, loose source regex — medium (pre-verified, filed defer) → defer (no web consumer yet; derive names from api-types.ts before Epic 3 UI).
- BH-4/EC-9/EC-10 semantic consistency (fully with zero claims, grounded claim without citations, unknown part_id, duplicate claim_id, citation not retrieved) — low — reject: the AC fixes the grammar invariants; answer-status/citation semantics belong to `status.compute`/`compose` (AD-4, Stories 3.6/3.8).
- EC-8/VG-other-1 final answer_status=null without stopped_after passes — maybe-false — reject: the spine allows null without naming every case (e.g. `message_vi` non-Vietnamese turn); would only be low.
- BH-6 eval/debug fields in the public request — false: gating is the route's job (AD-12, Story 3.9), rejected at spec review.
- BH-1 `Literal[SCHEMA_VERSION]` with a Final variable — low — reject: pydantic resolves it at runtime; no static type checker runs on api/.
- BH-5 fixture coverage thin; full_answer pairs fully with a domain_limited gap — low — reject: domain_limited is a note, not a gap (AD-4), and its text must begin with the refusal sentence (spine); more fixtures arrive with the Epic 3 emitter.
- BH-7 numeric fields lack ge=0, untyped stat dict keys — low — reject: unlikely to be met; values are server-produced.
- BH-10b SSE framing/4xx undocumented — low — reject: 422 is documented (HTTPValidationError component); framing parser is Epic 3 (docstring rule).
- BH-9b export/make_fixture `--check` not run in CI — false: the porcelain step catches export drift and `test_fixture_is_current` runs in the unit job.
- BH-9c gate on unpinned system python3; workflow tests are substring-based — low — reject: stdlib-only script; tests pin step order and key flags.
- EC-3/EC-4/EC-5 git OSError, cat-file other errors, malformed oasdiff JSON give exit 1 tracebacks — low — reject: unlikely in CI (git present, rev-parse verified first, pinned oasdiff); job still fails red.
- EC-11 `_coerce` trusts pre-built models (model_construct) — low — reject: constructing invalid models deliberately bypasses validation by design.
- EC-12 discriminator `type` absent from JSON-schema `required` — low — reject: Pydantic requires it on input and the generated TS marks `type` non-optional (verified api-types.ts:208,272).
- EC-16 Usage dict keys not NFC — low — reject: keys are ASCII stage names.

## Design Notes

- Validator lives in contracts.py so eval reuses it (AD-3); api tests cover schema, eval tests cover streams.
- `schema_version: Literal[1]` makes eval reject foreign versions now; a bump changes the Literal, `info.version`, regenerated files and fixtures together.

## Verification

**Commands:**
- `uv run --project api python scripts/export_openapi.py --check` -- exit 0
- `cd web && npm run gen:types && git status --porcelain -- lib/api-types.ts && npm run typecheck && npm run lint && npm test -- --run` -- empty status, green
- `uv run --project api pytest -q api/tests eval/tests` + `uv run --with pytest==9.1.1 python -m pytest -q tests` -- green
- oasdiff binary: check_contract on a removed-field copy (exit 1) and with bump (exit 0)

## Implementation Notes

**oasdiff 1.34.1 spike (Windows binary, response-side, fixtures derived from `api/openapi.json`):**

| Epic breaking case | oasdiff `breaking` | Covered by |
|---|---|---|
| field removed (`AskEventFinal.degraded`) | ERR (level 3) `response-required-property-removed` | oasdiff + structural |
| type changed (`seq` integer -> string) | ERR (level 3) `response-property-type-changed` | oasdiff + structural |
| enum value removed (`Verdict.unchecked`) | not reported | structural diff |
| required added (new required event field) | not reported | structural diff |
| event removed (`AskEventGap` + union member + mapping key) | not reported | structural diff |

`check_contract.py` therefore keeps a structural `components.schemas` diff (removed schema, union member, discriminator value, property; changed `type`/`$ref`/`format`; removed enum value; added required).

**Deviations / notes**
- `api/` is not an installed package and "no sys.path hacks" applies, so `scripts/export_openapi.py` and `eval/scripts/make_fixture.py` need `PYTHONPATH=api` (the CI contract step sets it). The Verification command `uv run --project api python scripts/export_openapi.py --check` works only with `PYTHONPATH=api`.
- Root `pyproject.toml` gained `[tool.pytest.ini_options] pythonpath = ["api"]` so `pytest api/tests eval/tests` in one run resolves imports (two args make the root the rootdir).
- `jsonschema==4.26.0` added to the api dev group (eval tests validate fixtures against openapi.json); `.gitattributes` also pins `eval/tests/fixtures/*.sse` to LF.
- Assumed shapes not in the spine table: `AskEventClaim.kind` (default `answer`), `EvalResult.choice: str`, `Usage.tokens/parse_failures/cache_hits: dict[str,int]`.
- ESLint selector regexes use `.` for `/` (esquery cannot parse a slash in a regex), so the allowed-source pattern is slightly loose.
- Orchestrator verification (2026-10-23): the first pass drifted from the spine Contract table — fixed: `clarify.question` -> `question_vi`; `trust_summary` gains `label`; `final` gains `message_vi?`, `status_counts?` (`StatusCounts`), `interpretation?` (`Interpretation{intro, items}`), `documents_searched[]?` and required `corpus_as_of` (timezone-aware datetime, = `corpus_versions.built_at`). openapi.json, api-types.ts and the four fixtures regenerated; tests added for the new fields. Re-verified: export/fixture `--check` clean, api+eval 133 passed / 2 skipped (Postgres migrations), eval alone 28, root 68 / 1 skipped (docker), web typecheck + lint + 22 tests, `gen:types` byte-stable across two runs.
- Code review pass 1 patches (2026-10-23): PR base = merge-base (owner decision); dead schema_version check removed; parts-after-retrieved rejected; `question_date` accepts `date` (not `datetime`); four more grammar cases (+ seq-starts-at-2; seq=0 is rejected by the model first, so that case still matches "seq"); structural diff now compares `anyOf`/`items`/`additionalProperties`/`const` and reports required removals (adding `anyOf`, e.g. nullable, counts as breaking — conservative); documented 200 carries only `text/event-stream`; export hint only for app/rag/config imports. Re-verified: export/fixture `--check` clean, api+eval 139 passed / 2 skipped, eval 33, root 73 / 1 skipped, web typecheck + lint + 22 tests, `gen:types` stable; real oasdiff 1.34.1 end-to-end in a scratch repo: citations `items` swap unbumped → exit 1, bumped → exit 0, unchanged → exit 0.
