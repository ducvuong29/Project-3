---
title: 'Story 3.10a: citizen shell — guest home, header, domain filter, composer input'
type: 'feature'
created: '2026-11-10'
baseline_commit: '4e86df1308911c09f65303f65694409869f0505d'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-3-context.md'
  - '{project-root}/_bmad-output/planning-artifacts/ux-designs/ux-RAG-2026-10-19/EXPERIENCE.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `/` is a placeholder ("Trang chủ đang được xây dựng"); a citizen sees no brand, data date, sample questions, label legend, domain filter or composer, and a guest cannot carry a question into sign-in.

**Approach:** Build the functional default-shadcn citizen shell for screen A (guest and signed-in) from `GET /v1/domains` and registry strings, with a real textarea composer whose send path is gated off until Story 3.10b. Split from Story 3.10 (owner, 2026-11-10): 3.10b owns `web/lib/sse.ts`, submit, user bubble, step progress, announcements, busy/network/session-expired-on-submit handling.

**Owner decisions (2026-11-10):** `MAX_QUESTION_CHARS` drops to 2000 in the API (breaking contract change → bump `info.version`); web holds the same constant, pinned to `openapi.json` by a test. The avatar menu ships now with only "Đăng xuất"; "Tài khoản" stays behind a flag until 3.13.

## Boundaries & Constraints

**Always:** Every UI string lives in `web/lib/strings.ts` (new `CITIZEN*` objects) and is copy-linted. Data date comes only from `corpus_as_of` (no `new Date()`); "01/10/2026" exists only as an unused OD-2 registry placeholder. Domain options come from the API plus a client "Tất cả" (sends `domain=null`). Targets ≥44×44, 320 px reflow with no horizontal page scroll, safe-area padding on the pinned composer. Contract types are imported only from `@/lib/api-types`.

**Never:** No SSE, no `POST /v1/ask`, no user bubble or step progress (3.10b). No full "?" help dialog (3.11), history rail/☰ or "Tài khoản" panel (3.13), no visual polish (pre-cut #6). No new runtime dependency. No edit to DESIGN.md/EXPERIENCE.md or other planning docs.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Guest home | no session, domains OK (`corpus_as_of=2026-09-15`) | brand "Căn Cứ", tagline, h1 "Bạn đang gặp chuyện gì?", subline, 4 sample buttons, legend, header date "15/09/2026"; no avatar, no ☰ | N/A |
| Guest intent | taps sample or types into guest flow | `writeDraft({question, domain, returnTo:"/"})`, navigate to `ROUTES.login`; nothing sent | N/A |
| Return after login | signed-in, `readDraft()` set | textarea prefilled verbatim + focused, domain restored, `clearDraft()`; no auto-send | bad draft → empty composer |
| Domains fail | `/v1/domains` network/5xx | filter disabled/hidden with retry button, date line omitted | retry success restores both |
| `corpus_as_of=null` | no seed yet | date line omitted | N/A |
| Paste overflow | paste makes >2000 chars | value NFC-normalized then clamped to 2000, counter shows | N/A |
| IME Enter | `isComposing` or keyCode 229 | never treated as submit | N/A |

</frozen-after-approval>

## Code Map

- `web/app/page.tsx` -- replace placeholder; keep the `notice=forbidden` `PermissionNotice` + focusable heading path; signed-in check via `getServerSupabase()` (`web/lib/supabase/server.ts:8`) `getClaims`.
- `web/tests/page.test.tsx` -- asserts `>${APP_NAME}</h1>`; update to the new h1, keep forbidden assertions. `APP_NAME` (`web/lib/app.ts`) stays for metadata.
- `web/lib/auth/draft.ts` -- reuse `readDraft`/`writeDraft`/`clearDraft` (`{question, domain, returnTo}`, sessionStorage `auth.draft`); login already returns to `returnTo` with no auto-send.
- `web/lib/api.ts` -- reuse `apiFetch` + `ApiNetworkError`/`ApiEnvelopeError` for `/v1/domains` (public).
- `web/lib/api-types.ts` -- `DomainsResponse{domains:{value,label}[], corpus_as_of?: string|null}` (ISO date).
- `web/components/auth/session-controls.tsx`, `sign-out-button.tsx` -- reuse sign-out inside the avatar menu.
- `web/components/admin/confirm-dialog.tsx` -- native `<dialog>` pattern (jsdom `showModal` guard) to copy for the static legend dialog.
- `web/app/globals.css` -- has `--color-border-strong`, `touch-target` 44, `composer-min` 52; add a 480 px `compact-header-max` breakpoint token and pin it in `web/tests/tokens.test.ts`. `scripts/lint-tokens.mjs` bans raw colors outside globals.css.
- `web/tests/admin/copy-lint.test.ts:13` -- `SOURCE_DIRS` must add `app/page.tsx` and `components/citizen`.
- `web/eslint.config.mjs` / `web/tests/contract-lint.test.ts`, `web/tests/deps.test.ts` -- guards to respect.
- `api/rag/contracts.py:62` -- `MAX_QUESTION_CHARS` 4000 → 2000; regenerate `api/openapi.json` (`scripts/export_openapi.py`) + `web/lib/api-types.ts` (`npm run gen:types`), bump `info.version` so `scripts/check_contract.py` passes; fix any API test using >2000 chars.
- `web/e2e/fake-backend.mjs:200` -- already serves `/v1/domains` (`corpus_as_of: "2026-10-01"`).

## Tasks & Acceptance

**Execution:**
- [x] `api/rag/contracts.py` + generated `api/openapi.json`, `web/lib/api-types.ts` -- limit 2000 and version bump -- owner decision.
- [x] `web/lib/strings.ts` -- `CITIZEN_HOME`, `CITIZEN_HEADER`, `CITIZEN_COMPOSER`, `TRUST_LEGEND`, `SAMPLE_QUESTIONS` (EXPERIENCE.md 186-189 verbatim), data notice, disclaimer, `formatDataDate(iso)` → `dd/mm/yyyy`, OD-2 placeholder -- single registry.
- [x] `web/lib/citizen/limits.ts` -- `MAX_QUESTION_CHARS = 2000`, `COUNTER_FROM = 1800`, `clampQuestion()` (NFC then slice) -- shared composer rule.
- [x] `web/lib/citizen/domains.ts` -- `useDomains()` with load/error/retry state -- header + filter source.
- [x] `web/components/citizen/` -- `page-header`, `domain-filter`, `sample-question-button`, `question-composer` (guest button variant + signed-in textarea; send button rendered only when `ASK_ENABLED` flag is true, default false until 3.10b), `trust-legend`, `empty-state`, `avatar-menu`, `legend-dialog` (static) -- component rows from EXPERIENCE/DESIGN.
- [x] `web/app/page.tsx` -- compose A: header, empty state, data notice above composer, disclaimer below, draft restore.
- [x] `web/tests/citizen/*.test.tsx` (jsdom) + update `page.test.tsx`, `tokens.test.ts`, copy-lint dirs, a test pinning `MAX_QUESTION_CHARS` to `openapi.json` `AskRequest.question.maxLength` -- cover the I/O matrix and the ACs below.
- [x] `web/e2e/citizen-home.spec.ts` -- guest home at 320 px and 1280 px, axe clean, no horizontal scroll.

**Acceptance Criteria:**
- Given the guest composer, when rendered, then it is a `<button type="button">` named "Đăng nhập để đặt câu hỏi" with the send entry second, both in tab order.
- Given signed-in A, when rendered, then a labelled `<textarea>` with `border-strong` outline, inline persistent data notice above it and disclaimer below, avatar 44×44 with "Đăng xuất", and the empty state equal to guest home content.
- Given the textarea, when typing, then Enter inserts a newline, the counter appears only from 1800, input never exceeds 2000.
- Given the domain filter, when rendered, then overline "Lĩnh vực", `role="group" aria-label="Lĩnh vực pháp luật"`, "Tất cả" pressed by default, `aria-pressed` tracks selection, arrow keys move focus, chips wrap below 480 px.
- Given the header, when rendered on mobile, then brand, "?" (opens static legend dialog), data date and filters show; ☰ is absent; on desktop brand+tagline+date share one row with filters below.
- Given any source line in `app/page.tsx` or `components/citizen`, when copy-lint runs, then no Vietnamese literal appears outside the registry.

## Design Notes

- Send gating: 3.10a renders no send button at all for signed-in users (no dead control); 3.10b flips `ASK_ENABLED` and wires submit. The guest variant has both entries (they open login).
- Date format: parse `corpus_as_of` as a plain `YYYY-MM-DD` string (split, no `Date` timezone conversion).
- Skills: load `frontend-design` before `web/` UI work; `python-testing-patterns` only if an API test changes. `supabase-postgres-best-practices`, `qdrant-search-quality` and `claude-api` do not apply.

## Verification

**Commands:**
- `cd web && npx vitest run` -- all pass
- `cd web && npx tsc --noEmit && npx eslint . && node scripts/lint-tokens.mjs` -- clean
- `cd web && npx playwright test e2e/citizen-home.spec.ts` -- pass
- `python scripts/export_openapi.py && python scripts/check_contract.py` -- OK with version bump; `python -m pytest -q api/tests` -- pass

## Implementation Notes

## Spec Change Log

## Review Triage Log

| ID | Finding | Verdict | Evidence |
|---|---|---|---|
| VG-1 | `web/app/page.tsx` signed-in derivation has no claims-present test | medium — patch | Pre-verified: flipping `return Boolean(data?.claims)` to `false` leaves every test green; page.test mocks `getServerSupabase → null`, signed-in tests pass the prop literally, e2e is guest-only. |
| VG-2 | Legend `<dialog>` `showModal`/Escape/backdrop untested in a real browser | medium — patch | Pre-verified: jsdom has no `showModal`/`close`, so legend.test only exercises the catch fallbacks, and no e2e opens the dialog; deleting `showModal` or `onCancel` stays green. |
| VG-3 | `SessionControls` survives only as a test fixture | low — patch | Pre-verified and re-checked: its only imports are its own file and `web/tests/auth/sign-out.test.tsx`; `page.tsx` stopped rendering it, so this change orphaned it. |
| VG-4 | `epics.md:2773` still says 1–4000 characters | low — defer | The owner decision changed the limit to 2000, and `AGENTS.md` forbids editing planning docs without owner approval; the fix is an owner-approved planning sync. |
| EC-1 | Restored `draft.domain` is not validated against `/v1/domains` | low — reject | Drafts are written from the same fetched options, so a stale value needs a cross-deploy rename; the only effect now is no pressed chip, and 3.10b must validate the domain when it wires submit. |
| EC-2 | `clampQuestion` slices UTF-16 units while the API counts code points | low — patch | Real: astral characters count twice on the web and a boundary slice can leave a lone surrogate; fix by clamping code points, matching Pydantic. |
| EC-3 | Native `maxLength` truncates before `clampQuestion` normalizes | low — patch | Real: browser truncation at 2000 UTF-16 units runs before NFC, so a decomposed paste that fits after NFC loses characters; the matrix specifies NFC then clamp. |
| EC-4 | `SessionControls` dead after `page.tsx` drops it | low — patch | Same defect as VG-3; grouped. |
| B-1 | `maxLength` before NFC normalization | low — patch | Same defect as EC-3; grouped. |
| B-2 | UTF-16 slice versus code points | low — patch | Same defect as EC-2; grouped. |
| B-3 | Normalizing inside `onChange` can disrupt IME composition | false | Telex/VNI and mobile Vietnamese keyboards emit precomposed NFC, so `normalize("NFC")` returns the same string and React does not rewrite the field; no demonstrated caret jump. |
| B-4 | Counter hardcodes 2000 and formats without Vietnamese grouping | low — reject | The denominator is guarded by the limits test (constant versus openapi) and the signed-in counter test; deriving it adds a registry-to-limits dependency for no observable defect, and grouping is a copy style choice. |
| B-5 | `isImeEnter` branch is unreachable while `ASK_ENABLED` is false | false | Intentional per the spec: 3.10a renders no signed-in send control; 3.10b owns submit and its IME coverage; the predicate itself is unit-tested. |
| B-6 | Draft domain not in the current options | low — reject | Same defect as EC-1; grouped. |
| B-7 | Guest entry writes an empty draft and overwrites a held question | false | The guest entry is the approved start-fresh flow (EXPERIENCE guest composer); a sample tap also replaces the held question, and no merge behavior is specified. |
| B-8 | Matrix says “types into guest flow” but the guest composer is a button | false | The fix would edit this spec, and the row is satisfied: the entry writes an empty draft and returns to the focused composer, where typing happens after auth. |
| B-9 | Draft restored through `clampQuestion`, not “verbatim” | false | Every draft this app can write is already NFC and ≤2000, so restoration is verbatim; clamping only an impossible out-of-contract draft preserves the input limit. |
| B-10 | Draft restore focus overrides the forbidden notice heading focus | low — patch | Real combo: `PermissionNotice` focuses `main h1`, then the parent draft effect focuses the textarea when a draft exists; gating restore focus on `!forbidden` restores the specified heading path. |
| B-11 | Header actions are not right-aligned when the date is absent | low — reject | Visual-only fallback with no functional or a11y effect; the intent's Never excludes visual polish (pre-cut #6). |
| B-12 | Domain chips use 16px padding and body-sm instead of DESIGN's 14px/label | low — reject | Visual styling delta; the AC (overline, group label, pressed default, arrow focus, wrap) is met, and the intent excludes visual polish. |
| B-13 | Header mobile title size, tagline token and clock icon differ from DESIGN | low — reject | Visual-only delta; the header AC (brand, help, date, filters, no ☰, desktop row) is met; visual polish is excluded by intent. |
| B-14 | Send button is 44×52, not DESIGN's 52×52 with a 48×48 mobile variant | low — reject | The accessibility AC requires ≥44×44 and is met; the size delta is visual polish excluded by intent. |
| B-15 | Outside-click check closes on keyboard-activated clicks reporting 0,0 | false | The only focusable control inside the dialog is the close button, whose activation is meant to close; no other control exists to be wrongly closed. |
| B-16 | Data notice is not in the textarea's `aria-describedby` | false | The notice is a visible persistent paragraph in reading order above the field; the spec requires that placement, and attaching a long privacy notice as a description would announce it on every focus. |
| B-17 | Counter `aria-live` announces every keystroke from 1800 to 2000 | low — patch | Real a11y noise; removing the live attribute keeps the visible counter and stops per-keystroke announcements. |
| B-18 | Domain skeleton is `aria-hidden` without `aria-busy`; retry drops focus | low — reject | The skeleton flash is brief and retry is an error path; announcing loading and restoring focus needs a new effect/string, more than a direct correction for a rare state. |
| B-19 | No “Bỏ qua điều hướng” skip link | low — reject | Story 3.14 owns the keyboard-order and skip-link AC (`epics.md:3635`, `epics.md:3663`); adding it in 3.10a contradicts the story split. |
| B-20 | Sticky composer can clip focus; no `scroll-padding-bottom` | medium — patch | The composer is `sticky bottom-0` and can overlay a just-focused sample near the viewport bottom; EXPERIENCE requires focus never clipped by the sticky composer; add `scroll-padding-bottom`. |
| B-21 | Two stream-contract overlong cases still use 4001 characters | low — patch | Real spec deviation: `test_stream_contract.py:121` and `:986` still use 4001, so the 2001 boundary is untested at the HTTP/stream layer; change to 2001. |
| B-22 | Nothing verifies the regenerated eval fixtures | false | `eval/tests/test_contract.py::test_fixture_is_current` compares each fixture byte-for-byte with `make_fixture.render_all()`, and CI runs the eval tests. |
| B-23 | Spec's `check_contract.py` command lacks `--base` | false | The finding's only fix is editing this spec, which the review must not do; the real invocation and result are recorded in this run's verification output. |
| B-24 | Spec Verification/Code Map omit the root suite and schema bump | false | Same procedural rejection: the fix edits this build's spec; the omitted checks were run and are reported in the build output. |
| B-25 | Implementation Notes and logs are empty | false | Procedural rejection: the fix edits this spec; the triage log is filled by this review, and design deviations are recorded here. |
| B-26 | No positive or error test for the server-side `signedIn()` path | medium — patch | Same defect as VG-1; grouped. |
| B-27 | Orphaned `SessionControls` | low — patch | Same defect as VG-3; grouped. |
| B-28 | `expectNoSeriousAxe` is duplicated a third time in e2e | low — reject | Test-only duplication with no user-facing defect; extracting a shared helper touches three specs, more than a direct correction. |
| B-29 | `sprint-status.yaml` tracks the combined 3-10 key while 3.10a is in review | low — reject | The build workflow maps 3.10a to the combined 3-10 key by numeric equality; representing the split is sprint-planning bookkeeping, not a defect of this change. |
| B-30 | `epics.md` 4000-character text contradicts the shipped contract | low — defer | Same defect as VG-4; grouped, owner approval required. |
| B-31 | `test_messages.py` docstring still attributes the copy to Story 3.9a | low — patch | Real traceability drift: the 3.10a owner decision changed the pinned copy; update the docstring. |
| B-32 | `TONE_CLASS` is typed `Record<string, string>` | low — reject | No current failure: all three registry tones resolve; the proposed union type only guards a hypothetical future typo. |
| B-33 | `platform.spec.ts` exempts the whole backend origin | low — reject | `127.0.0.1:4100` is the configured first-party FastAPI origin; the guard still rejects third-party hosts and fonts, and no leaked non-API request was demonstrated. |
