---
title: 'Story 3.14b — Browser responsive, keyboard & accessibility checks (Playwright + axe)'
type: 'feature'
created: '2026-11-13'
status: 'done'
baseline_commit: 'b63dbc10740d72da84ba4478201ffa3a3109fcb9'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-3-context.md'
  - '{project-root}/_bmad-output/planning-artifacts/ux-designs/ux-RAG-2026-10-19/EXPERIENCE.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Story 3.14's browser-level ACs are only partly checked: e2e covers 320/1280 only, axe runs without the WCAG 2.2 AA tag set and is copy-pasted per spec, and four behaviors are missing — skip link, mobile back closing overlays, the 2px primary + 2px offset focus ring, and a motion-safe rule for `corpus-disclosure`.

**Approach:** Build the four missing behaviors, then add one Playwright spec `web/e2e/citizen-a11y.spec.ts` (plus a shared axe helper) covering the viewport matrix, layout bands, tab order, keyboard, back, focus, landmarks, live regions, touch targets and reduced motion against the existing fake backend. Turn the state-matrix "Focus, reduced motion, long content" row in-scope.

## Boundaries & Constraints

**Always:**
- Viewports 320, 360, 768, 1024, 1280, 1366, 1440 on guest home and on a signed-in answered turn with the source open: `document.documentElement.scrollWidth <= innerWidth`. At 320 the header and filter rows wrap (no clipped child). 1024–1279: source opens as the panel dialog; <1024: sheet with height ≤ 90vh; ≥1280: `aside` "Nguồn được trích" width 380–520 and `main` width ≤ 720 and ≥ 512.
- Owner decision 2026-10-22 (history rail pre-cut) stands: no `nav "Lịch sử hội thoại"`, no 280px column, no history drawer — tests assert the two-column layout above, not three.
- Skip link "Bỏ qua điều hướng" (text fixed by the epic AC; new registry key in `web/lib/strings.ts`) is the first focusable element, visually hidden until focused, targets `main` (`tabindex="-1"`). Tab order on home at ≥1280 with source open: skip link → header → domain filters → conversation → composer → source.
- Mobile back: opening the source sheet/panel or the legend dialog pushes one history entry; `popstate` closes the overlay (focus returns to trigger); closing by Esc/close/scrim pops that entry so a later back navigates normally. One shared hook, no router change.
- Focus ring: `focus-visible` = `outline: 2px solid primary; outline-offset: 2px` (a real outline, not box-shadow, so it survives forced-colors mode) via one global `:focus-visible` rule in `globals.css`. Remove the `ring-[3px] ring-ring/50` and `outline-none` pattern wherever it would suppress it (citizen, auth, account; shared `ui/*` too, so admin inherits the same ring).
- `corpus-disclosure` transition gets an explicit duration < 200ms and `motion-reduce:transition-none`.
- Axe: one shared helper `web/e2e/axe.ts` using `.withTags(["wcag2a","wcag2aa","wcag21a","wcag21aa","wcag22aa"])`, failing on any critical/serious violation not in an exported allowlist (empty now; every entry needs an owner-approved reason). Existing specs switch to it. Run it on guest home, signed-in answered turn, source open (sheet, panel, column), account page, auth sign-in.
- Assertions (in `citizen-a11y.spec.ts`, reusing what `citizen-ask.spec.ts` already proves rather than duplicating it): `html[lang=vi]`; exactly one `h1` per surface; `header`, `main`, `aside` (≥1280) landmarks; answer `article[aria-labelledby]` with trust label `h2` and section `h3`; during a stream the `role=status` region holds only phase strings and focus stays in the composer; the polite announcer gets "Đã có câu trả lời. Nhãn: …"; failure uses `role="alert"`; busy composer submit is `aria-disabled`, not `disabled`; Ctrl+Enter submits, Enter inserts a newline; ArrowRight/Left move within the domain ToggleGroup; every visible interactive element is ≥ 44×44 except citation chips (≥ 24×24, ≥ 8px apart); inline links are underlined and chips have a `border-strong` border; focused element's computed `outline-width` is 2px and `outline-offset` 2px in the primary colour; with `reducedMotion: "reduce"` no element has a running infinite animation and every computed `transition-duration` < 200ms.
- A long-content test: at 320px a very long document name and a very long question cause no horizontal scroll or clipped text.
- `web/tests/state-matrix.md` row "Focus, reduced motion, long content" becomes `in` with Check citations of non-looped `test("…")` names in the new spec (guard needs a literal title at line start).
- Every new e2e test starts with `reset(request, scenario)` (single shared fake-backend state).

**Never:** No 200% zoom, CLS or reduced-motion polish beyond the rules above (pre-cut #6). No history rail/nav/drawer. No contract, `openapi.json`, API or fake-backend route change beyond what a test needs. No new dependency. No user-visible copy other than the skip-link key. No planning-doc edits.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Back with sheet open | 390px, source sheet open, `page.goBack()` | Sheet closes, URL unchanged, focus on chip; second back leaves page | N/A |
| Close then back | Sheet closed via Esc, then back | Navigates away (no phantom entry) | N/A |
| Breakpoint change with overlay | Panel open, resize to ≥1280 | Existing close-on-band-change still works; history entry removed | N/A |
| Skip link | Tab once, Enter | Focus on `main` | N/A |
| Axe violation | New serious violation | Spec fails, listing rule id + nodes | Allowlist only with owner reason |

</frozen-after-approval>

## Code Map

- `web/playwright.config.ts` -- one chromium project, workers 1, fake backend :4100; keep.
- `web/e2e/fake-backend.mjs` -- `POST /__reset {scenario}` :375; ask scenarios `ask-error-then-ok`, `ask-partial`, `ask-non-vi`; article scenarios `source-*`. No conversations route.
- `web/e2e/citizen-ask.spec.ts` -- ask flow (`getByLabel("Câu hỏi của bạn")`, button "Gửi câu hỏi" :20-25), source open via `/Mở nguồn\.$/` (~:250-330), PageDown/Tab trap/Esc/band change (~:283-326, :441-463), reduced-motion spinner :49, chip spacing ~:332 — reuse, don't duplicate. Local `expectNoSeriousAxe` in this file, `citizen-home.spec.ts:7`, `admin-documents.spec.ts`, `admin-upload.spec.ts` → replace with `e2e/axe.ts`.
- `web/e2e/admin-fixtures.ts:58` `signInAs(context, "user")`; `web/e2e/requests.ts` `reset`.
- `web/components/citizen/citizen-home.tsx:90-102,191,196` -- band-change close, focus return, grid, `main max-w-reading`; skip-link target.
- `web/lib/citizen/use-media.ts:8,20-23` -- bands (<1024 sheet, 1024–1279 panel, ≥1280 column).
- `web/components/citizen/source-dialog.tsx:67-68` (sheet `max-h-[min(640px,90vh)]`, panel), `legend-dialog.tsx:45,56` -- native `<dialog>` `onCancel`; attach back hook here.
- `web/components/citizen/source-column.tsx:15` aside; `page-header.tsx:32` header; `answer-card.tsx:40`; `step-progress.tsx:56,69`; `ask-announcer.tsx:27`; `failure-turn.tsx:30,42`; `question-composer.tsx:48-58,93`; `domain-filter.tsx:32-61`; `citation-chip.tsx:32`; `corpus-disclosure.tsx:12`.
- `web/app/layout.tsx:32` html lang; skip link goes in the citizen page shell (not admin).
- Focus ring: 21 `focus-visible:ring` occurrences under `web/components`, `web/app`; `web/app/globals.css` tokens (`--primary`, touch target :65, reading :60).
- `web/tests/state-matrix.md:45`, guard `web/tests/state-matrix.test.ts:13-14,63-88`.
- CI: `.github/workflows/ci.yml:100-108` (`unit` job runs `npm run e2e`) — no change needed.

## Tasks & Acceptance

**Execution:**
- [x] `web/lib/strings.ts`, citizen shell (`citizen-home.tsx` or `app/page.tsx`) -- skip link + `main tabindex=-1` (skill: frontend-design).
- [x] `web/lib/citizen/use-overlay-back.ts` (new) + `source-dialog.tsx`, `legend-dialog.tsx` -- history entry / popstate close; vitest for the hook under `web/tests/citizen/`.
- [x] `web/app/globals.css`, `web/components/ui/*`, remaining `focus-visible:ring` / `outline-none` sites -- global 2px primary outline + 2px offset.
- [x] `web/components/citizen/corpus-disclosure.tsx` -- duration < 200ms + motion-reduce.
- [x] `web/e2e/axe.ts` (new) + existing four specs -- shared WCAG 2.2 AA helper and allowlist.
- [x] `web/e2e/citizen-a11y.spec.ts` (new) -- all browser assertions above.
- [x] `web/tests/state-matrix.md` -- focus/motion row in-scope.
- [x] Fix any violation the new spec surfaces in the component that owns it; stop and report if a fix needs new copy or a design change.

**Acceptance Criteria:**
- Given the 7-width matrix, when `npm run e2e` runs, then no surface scrolls horizontally and each band shows its source mode.
- Given axe with WCAG 2.2 AA tags on the listed surfaces, when it runs, then 0 critical/serious violations with an empty allowlist.
- Given keyboard only, when tabbing from page load, then order is skip → header → filters → conversation → composer → source, and every focused control shows the 2px offset primary ring.
- Given an open overlay on mobile, when back is pressed, then the overlay closes first and focus returns to its trigger.
- Given the state-matrix guard, when `npm test` runs, then the focus/motion row is `in` and its cited tests exist.

## Implementation Notes

- Back hook: `history.pushState` with own state (Next 16.4.2 integrates pushState; spike with the e2e back test first). Must push once under Strict Mode, ignore the `popstate` caused by its own `history.back()` on Esc/close/scrim/band-change close, and cover all three in vitest.
- Measure the 1280px `main` width before pinning 512–720; if the numbers cannot hold, stop and report rather than loosen silently.

## Spec Change Log

## Review Triage Log

| Finding | Verdict | Route | Evidence |
|---|---|---|---|
| Close-then-reopen race in `useOverlayBack`; `ignorePop` not pinned by tests (VG, BH, EC) | medium | patch (done) | Reopen before own pop pushed a new entry that the pending `back()` popped. Hook now defers the push to `handlePop`; new unit test covers it. |
| Global `:focus-visible` outlines whole `main`/headings focused by script (BH, EC) | medium | patch (done) | Rule `:is(main,h1,h2,h3)[tabindex="-1"]:focus-visible { outline: none }`; narrow on purpose so roving-tabindex controls keep the ring. |
| `history.state` clobbers Next router state (BH) | false | rejected | Back e2e tests show answer state and focus survive the pop on Next 16.4.2. |
| Skip link only on citizen home (BH, EC) | false | rejected | Spec scopes it to the citizen shell. |
| Chip 8px spacing not in touch-target test (EC) | false | rejected | Spec reuses `citizen-ask.spec.ts` chip-spacing test. |
| Reduced-motion check uses `>= 200` (BH) | false | rejected | Fails at 200ms or more, which is the spec's `< 200ms`. |
| Skip target hidden under sticky header (EC) | false | rejected | `page-header.tsx` has no sticky/fixed positioning. |
| Button `link` variant underline only on hover (EC) | low | rejected | No `variant="link"` usage in `components` or `app`; fix adds nothing seen. |
| Dead `aria-invalid:ring-*` classes (BH) | low | rejected | Cosmetic; invalid state still has `border-destructive`. |
| Unmount while open leaves an orphan entry; Forward onto closed entry; cross-instance popstate (EC) | low | rejected | Rare; fixes add branching to the hook and the unmount fix would fight a real navigation. |
| Status-phase assertions may flake against fast fake backend (BH, EC) | maybe-false | deferred | Passed 77/77 twice; settle by running the spec repeatedly (`--repeat-each`). |
| Contrast of primary ring on `bg-primary`/tint, forced-colors untested (BH) | maybe-false | deferred | Needs a contrast check per surface; not in spec AC. |
| Axe misses moderate violations and other auth pages, dark mode (BH) | low | rejected | Spec fixes critical/serious and the listed surfaces. |
| Other test-brittleness and coverage notes (BH, EC: bounds, mocks, 1366/1440 distinct coverage, matrix lists 6 tests) | low | rejected | Matrix and pins come from the spec; no named harm. |

## Verification

**Commands:**
- `cd web && npm run typecheck && npm run lint && npm run lint:tokens && npm test -- --run` -- all pass.
- `cd web && npm run e2e` -- all pass (includes existing specs).
- `cd web && npm run build && cd .. && python scripts/check_service_role.py --build web/.next --source web` -- pass.
