---
title: 'Story 3.14a — Copy-lint, state matrix, component inventory & NFR-2 timing keys (static CI guards)'
type: 'chore'
created: '2026-11-13'
status: 'done'
baseline_commit: 'ed869e01d33c128e371ce13598c6c4367f2481be'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-3-context.md'
  - '{project-root}/_bmad-output/planning-artifacts/ux-designs/ux-RAG-2026-10-19/EXPERIENCE.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Story 3.14's static guarantees are unenforced: copy-lint only bans Vietnamese literals in some web dirs (no forbidden terms, glyph whitelist, date/number rules, no backend registry); there is no state → injection → check matrix, no 32/32 component inventory, and NFR-2 timing keys are checked only on the model, not on a served `final` event.

**Approach:** Four vitest/pytest guards that run in the existing CI `unit` job: extended copy-lint over both registry homes and all JSX; `web/tests/state-matrix.md` plus a guard test; a component inventory test against DESIGN.md/EXPERIENCE.md; one `/v1/ask` fake-provider test for the timing key set. Fix the few violations the guards surface. Browser checks are Story 3.14b.

## Boundaries & Constraints

**Always:**
- Copy-lint scope: registries `web/lib/strings.ts`, `web/lib/auth/strings.ts`, `api/rag/messages_vi.py`; JSX = every `.ts/.tsx` under `web/app` and `web/components`. Excluded: tests, fixtures, `web/e2e`, law text (`work/`, fulltext caches), and `web/lib/**` logic files other than the registries.
- Rules: (1) no Vietnamese literal in JSX scope (existing rule, widened); (2) registries contain none of "luật không quy định", "Chính xác"/"chính xác", "Độ tin cậy"/"độ tin cậy", "%", "mới nhất"; (3) `\p{Extended_Pictographic}` glyphs in scope are only ✅ ⚠️ ❌ (U+FE0F ignored), plus an explicit owner-approved allowlist array with a reason per entry; (4) display dates go through `formatDateICT` (`web/lib/format.ts`): any other `toLocaleDateString`/`toLocaleString`/`Intl.DateTimeFormat`/`Intl.NumberFormat` in scope must use `"vi-VN"` or be in a file-scoped allowlist with a reason (`lib/citizen/source.ts` en-CA = ISO comparison, not display); (5) `SAMPLE_QUESTIONS` has exactly 4 entries and the sample/home components use no `truncate`/`line-clamp`/`text-ellipsis`.
- Unit assertions: `formatDateICT` → `dd/mm/yyyy` (date-only and UTC-instant inputs, ICT day boundary); `formatFileSize` uses Vietnamese grouping/decimal (e.g. `1.234,5 MB`).
- State matrix: one Markdown table row per State Patterns row of EXPERIENCE.md (exact state names), columns `State | Scope | Injection | Check`. Scope is `in` or an out-of-scope reason citing its owner decision (history rail/old-conversation replay pre-cut 2026-10-22; account deletion cut 2026-11-13; eval F → Epic 4; focus/motion row → Story 3.14b). An `in` Check cites `path :: test name`; the guard fails when a state is missing or duplicated, Injection/Check is empty, the path does not exist, or the test name string is not in that file. In-scope states without a test get one (vitest, mocked SSE/network/fixtures per existing patterns). G6 history-section tests cover "History empty" and "History loading / error".
- Component inventory: a typed map of all 32 DESIGN.md component names → `{ files: string[] }` or `{ notBuilt: reason }`. The test asserts DESIGN.md Components and EXPERIENCE.md Component Patterns name sets are identical and size 32, the map keys equal that set, every file exists, and for each built citizen component every `{colors.X}` token named in its DESIGN.md row appears as a Tailwind token utility (`-X` boundary) in one of its files — or the token is listed with a reason in a per-component exceptions entry.
- Timing test (`api/tests/test_stream_contract.py`, reuse `_read_stream` and fake ports): a served V5b/`prod` ask's `final` raw JSON `usage.timings_ms` has exactly the 15 AD-17 keys plus `time_to_first_status_ms`, every value an int ≥ 0 (no null); `run_pipeline`'s default clock is `time.perf_counter` and `time.get_clock_info("perf_counter").monotonic` is true.
- Fixes found by the guards are mechanical moves only: auth `page.tsx` metadata titles move into registries with their current text (verify-email title "Kiểm tra email" becomes a new key; existing keys reused where text is identical); `components/account/history-section.tsx` uses `formatDateICT`.
- Owner decisions 2026-11-13: (1) the root `app/layout.tsx` meta description becomes the approved tagline "Hỏi luật, biết rõ phần nào có căn cứ" (reuse registry key `tagline`, no new copy). (2) "ℹ️" in `api/rag/messages_vi.py` (neutral `trust_summary.emoji`) is the one owner-approved glyph allowlist entry, reason: payload-only, never rendered by the web; `messages_vi.py` is not changed.

**Never:** No Playwright/axe/viewport/keyboard work (3.14b). No contract or `openapi.json` change. No new user-visible copy without owner approval. No edits to planning docs, frozen eval artifacts or `messages_vi.py` text. No new dependency.

</frozen-after-approval>

## Code Map

- `web/tests/admin/copy-lint.test.ts` -- existing lint (`VIETNAMESE`, `SOURCE_DIRS`, `sourceFiles`); extend in place, widen dirs to `app` + `components`.
- `web/lib/strings.ts:190,211` -- `tagline`, `SAMPLE_QUESTIONS`; `:71` "✓" (U+2713) is not Extended_Pictographic → passes.
- `web/lib/auth/strings.ts:3,42,71,83` -- titles identical to page metadata; `:26` differs ("Kiểm tra email của bạn").
- `web/app/auth/*/page.tsx:5,9`, `web/app/layout.tsx:25` -- current Vietnamese metadata literals.
- `web/lib/format.ts:12` `formatDateICT`; `web/lib/admin/upload.ts:209` `formatFileSize` (vi-VN); `web/lib/citizen/source.ts:53` en-CA ISO; `web/components/account/history-section.tsx:17-21` own en-GB formatter → replace.
- `_bmad-output/planning-artifacts/ux-designs/ux-RAG-2026-10-19/DESIGN.md:514-552` Components table (`| **name** |`), `EXPERIENCE.md:209-247` Component Patterns, `:248-291` State Patterns (`| **State** |`). Tracked in git; read via repo-relative path like `web/tests/contrast.test.ts`.
- Built components: `web/components/{citizen,admin,auth,account,ui}/*`; not built: `version-note`, `history-rail` (pre-cut), `eval-table` (Epic 4). `suggestion-list`/`data-freshness-line`/`account-panel` live inside other files (`answer-card.tsx`, `page-header.tsx`, `app/account/page.tsx`) — map them there.
- Known token gaps from a prototype run: `page-header`/`question-composer` lack `subtle-foreground`, `empty-state` lacks `divider` — fix the class or record a reasoned exception.
- `api/tests/test_stream_contract.py:298` model-only key test; `:706` `_read_stream`; `:620-645` fake ports wiring; `api/rag/pipeline.py:95-111` `_TIMING_FIELDS`, `:1062` default clock; `api/tests/test_pipeline.py:1171-1240` existing int/≥0 tests (do not duplicate).

## Tasks & Acceptance

**Execution:**
- [x] `web/lib/strings.ts`, `web/lib/auth/strings.ts`, `web/app/layout.tsx`, `web/app/auth/*/page.tsx`, `web/components/account/history-section.tsx` -- registry moves + `formatDateICT` (skill: frontend-design).
- [x] `web/tests/admin/copy-lint.test.ts` -- rules 1–5 + allowlists; `web/tests/format.test.ts` (new or extend existing) -- date/number assertions.
- [x] `web/tests/state-matrix.md` (new) + `web/tests/state-matrix.test.ts` (new) -- matrix and guard; add missing state tests under `web/tests/**`.
- [x] `web/tests/component-inventory.ts` + `web/tests/component-inventory.test.ts` (new) -- map and checks; token fixes in the listed components.
- [x] `api/tests/test_stream_contract.py` -- served timing key-set + monotonic clock test (skill: python-testing-patterns).

**Acceptance Criteria:**
- Given a forbidden term, a non-whitelisted pictograph, a Vietnamese JSX literal, or an unapproved locale formatter is added in scope, when `npm test` runs, then copy-lint fails naming file:line.
- Given a State Patterns row is removed from `state-matrix.md` or its Check names a missing test, when `npm test` runs, then the state-matrix test fails.
- Given the inventory map, when the test runs, then it reports 32/32 components and passes.
- Given the fake-provider `/v1/ask`, when the stream completes, then `final.usage.timings_ms` has exactly the 16 keys, all ints ≥ 0.

## Implementation Notes

- Implemented by a Sonnet subagent; verified by the orchestrator against the diff (vitest 685/685, typecheck, lint, lint:tokens; api 291 passed). Build + service-role check reported passing by the subagent.
- Behavior added so in-scope states have something to test: G6 history loading skeleton (`aria-busy`, hidden `ACCOUNT.loading` = existing registry text "Đang tải…") and `role="alert"` on its load error; `claim-text.tsx` renders a citation with empty `chunk_id` as plain text and logs a contract error (EXPERIENCE.md "Citation not found").
- New registry key `VERIFY.metaTitle` ("Kiểm tra email", unchanged text); root description = `CITIZEN_HEADER.tagline`.
- Token fixes: `page-header` tagline and `question-composer` placeholder now `subtle-foreground` (DESIGN.md rows). No inventory exceptions needed.
- State matrix: Check cells may hold several citations separated by `<br>`. "Cold load — signed in" is out (its skeleton rows are the pre-cut history rail); "Delete one conversation" is mapped to G6 history-section.
- Inventory: `empty-state` is mapped to `source-column.tsx` (dashed empty box); `components/citizen/empty-state.tsx` is surface A's new-conversation screen. Locale-formatter rule also scans `lib/` with file allowlist `lib/format.ts`, `lib/citizen/source.ts`.

## Spec Change Log

## Review Triage Log

| # | Source | Finding | Verdict | Evidence | Route |
|---|---|---|---|---|---|
| R1 | BH/EC | Glyph allowlist matches `ℹ ::` substring on the whole line; a forbidden emoji before ℹ passes | medium | `bad.join(" ")` + `entry.includes("ℹ ::")` exempts every glyph on that line | patch — fixed |
| R2 | EC/BH | FORMATTER regex misses `toLocaleTimeString`, `Intl.RelativeTimeFormat` | low | `toLocaleString` does not match `toLocaleTimeString`; one-regex correction | patch — fixed |
| R3 | BH/EC | Forbidden terms matched without NFC normalization | low | NFD input bypasses `/chính xác/i`; direct `.normalize("NFC")` | patch — fixed |
| R4 | BH/EC/VG | State-matrix check accepts a test name by substring (skip/todo/comment pass); in-scope `n/a` injection accepted | medium | `readFileSync(file).includes(name)`; the matrix would claim coverage of a skipped test | patch — fixed |
| R5 | BH/EC/VG | `hasTokenUtility` has no left boundary; `-foreground` matches `text-muted-foreground` | medium | regex `"-"+token+"(?!…)"`; the clause-highlight row names `{colors.foreground}` | patch — fixed |
| R6 | BH/EC/VG | History skeleton sr-only text not in a status region; load-error `role="alert"` unasserted | low | EXPERIENCE.md asks for a hidden "Đang tải…" status; the test finds text only | patch — fixed |
| R7 | BH/EC | Formatter rule is per line (multi-line calls, comment with "vi-VN") | low | current sources pass; robust parsing adds complexity, unlikely in practice | reject |
| R8 | BH | `/%/` flags `%`-format placeholders in messages_vi.py | false | `messages_vi.py` uses `str.format`; scan is clean | reject |
| R9 | BH/EC | Sample truncation test scans 3 hard-coded files / misses nowrap | low | a missing file throws loudly; spec asks no `truncate`/`line-clamp`/`text-ellipsis` in those components | reject |
| R10 | BH/EC | `console.error` in render repeats; fallback key; whitespace/empty `display`/`chunk_id` | low | contract `chunk_id`/`display` are required strings; dedupe adds state for a never-by-design path | reject |
| R11 | BH | "Citation not found" row tests a different condition | false | EXPERIENCE.md defines that state as "chip has no `chunk_id` → plain text + contract error" | reject |
| R12 | EC | Markdown rows split on a spaced pipe; missing heading unguarded | false | no cell contains a spaced pipe; a missing heading yields 0 rows and the count assertions fail loudly | reject |
| R13 | EC | `{colors.X}` regex skips digits; `accounted === 32` tautological | low | DESIGN tokens are `[a-z-]`; key-set equality already covers the count | reject |
| R14 | EC | Token check skips mixed-directory components | false | spec scopes the token check to built citizen components | reject |
| R15 | BH | `subtle-foreground` contrast/utility unproven | false | token defined in DESIGN.md and covered by `tokens.test.ts`/`contrast.test.ts`; the DESIGN rows name it | reject |
| R16 | EC | `formatDateICT` accepts out-of-range date-only strings; ICU dependency | low | pre-existing helper; the API emits valid ISO dates; Node ships full ICU | reject |
| R17 | BH/EC | Timing test finds final by substring; StopIteration; only prod rung | low | `_read_stream` already asserts exactly one terminal; spec asks for the served prod path | reject |
| R18 | BH/EC/VG | Clock test only checks the default | low | the only non-test caller `api/app/routes/ask.py:182` passes no clock (VG verified) | reject |
| R19 | BH | English `<title>` in layout; `metaTitle` naming; lib/** literals unscanned | false | not Vietnamese copy; `lib/**` was never in scope (spec Always) | reject |
| R20 | EC | Spec says "mechanical moves only" but diff adds behavior | low | spec also requires tests for in-scope states; additions recorded in Implementation Notes | reject |
| R21 | EC | `TRUST_GLYPHS` holds bare ⚠ not ⚠️; unicode escapes | false | U+FE0F is not Extended_Pictographic, so ⚠️ scans as ⚠; no escaped emoji in scope | reject |

## Verification

**Commands:**
- `cd web && npm run typecheck && npm run lint && npm run lint:tokens && npm test -- --run` -- all pass.
- `uv run --locked --project api pytest -q api/tests/test_stream_contract.py api/tests/test_pipeline.py api/tests/test_messages.py` -- pass.
- `cd web && npm run build && cd .. && python scripts/check_service_role.py --build web/.next --source web` -- pass.
