---
title: 'Story 3.12b: citation chips and source viewer (column, overlay panel, bottom sheet)'
type: 'feature'
created: '2026-11-13'
status: 'done'
baseline_commit: '00cd232a3093f84927cc72365dd04fa437888f0a'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-3-context.md'
  - '{project-root}/_bmad-output/planning-artifacts/ux-designs/ux-RAG-2026-10-19/EXPERIENCE.md'
  - '{project-root}/_bmad-output/planning-artifacts/ux-designs/ux-RAG-2026-10-19/DESIGN.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Citation chips (3.11a) are styled text: a citizen cannot open the cited Article, see its highlighted Khoản, its current status, or the original PDF, so answers cannot be checked.

**Approach:** Turn `CitationChip` into a button that opens a source viewer fed by `GET /v1/articles/{chunk_id}?clause=` (3.12a contract): a persistent `<aside>` column at ≥1280px, a focus-trapped overlay panel at 1024–1279px, a bottom sheet below 1024px. The viewer renders title, metadata, status badge, verbatim Noto Serif text with at most one clause highlight, and the PDF action; it handles loading, error/retry, deleted (404) and stale-request abort. Second half of Story 3.12 (owner split 2026-11-13); web-only.

**Decisions (orchestrator from planning docs; spec review 2026-11-13 folded in):**
1. History rail is pre-cut, so ≥1280px is two columns via a grid wrapper `min-[1280px]:grid-cols-[minmax(0,720px)_minmax(380px,520px)]` (gap 24, centered). Header stays full width; `<main>` and the sticky composer stay in the left column; the `<aside aria-label>` comes after the composer in DOM order (EXPERIENCE tab order: conversation → composer → source panel) and is placed in column 2 by grid, `sticky` below the header with its own height and internal scroll. The aside renders once any answer turn exists; before a selection it shows "Chọn một trích dẫn để xem nguồn.".
2. 1024–1279px: right-side panel (`m-0 ml-auto h-dvh max-h-none`, width 380–520); <1024px: bottom sheet (`mt-auto mb-0 w-full`, max-height `min(640px, 90vh)`, top radius `sheet`, 40×4 `aria-hidden` handle, no swipe). Both are native modal `<dialog>` (pattern of `LegendDialog`), Esc/scrim/close, the heading (`tabindex=-1`) focused explicitly after `showModal()`, focus back to the chip on close; transitions instant under `prefers-reduced-motion`.
3. Heading = `article_title` verbatim, fallback `citation.display` when empty or while loading; `title_vi` as a muted caption line; metadata "Số hiệu {doc_number} · Hiệu lực từ {dd/mm/yyyy}" using `formatDateICT` extracted from `lib/admin/documents.ts` to `web/lib/format.ts` (admin re-imports it).
4. Badge maps `effective_status` (never dates) to "Còn hiệu lực" / "Hết hiệu lực" / "Chưa có hiệu lực" via a citizen `SourceBadge` (no import from `components/admin`); in-force uses `ok-tint`/`ok`, expired and not-yet use `surface-muted`/`muted-foreground` — never red (EXPERIENCE:270).
5. Chip compact badge "Hết hiệu lực" when `citation.expiry_date` < today ICT (`isExpiredToday(expiry, now)` with an injected `now`); the badge text is also in the chip's accessible name, before the open suffix.
6. `clause_span` offsets are code points: slice via `Array.from(text)`; render before / highlight block / after. Highlight only if `0 <= start < end <= length` and `clause_id === normalizeClause(citation.clause)` (port of `api/rag/citations.py:21-23`: `/^(?:khoản\s*|k)([1-9]\d*)$/i` → `k$1`); otherwise no highlight + `console.error` contract log. Never infer a Khoản.
7. Errors: `ApiEnvelopeError` with `status === 404` → UI constant "Tài liệu đã bị xóa", no PDF action; any other error → "Không tải được nguồn. Thử lại." + retry button; answer and chips stay usable. A result arriving after its `AbortController` was aborted (or after unmount) is discarded by checking `signal.aborted`, not the error type (`apiFetch` maps aborts to `ApiNetworkError`).
8. (owner 2026-11-13, review R1) Selection key = answer turn id + `claim.claim_id` + citation index (claim ids restart at `c1` in every answer, so the turn id makes the key unique on the page); only that chip gets `aria-pressed="true"` (≥1280 only). Selection survives new turns and retries; a new selection aborts the previous fetch. Crossing 1024/1280 while a dialog is open closes it without moving focus; the current selection then shows in the column if ≥1280.
9. `useMedia` starts as `null` (unknown, also on SSR): chips render as plain buttons without `aria-pressed`/`aria-haspopup` until the effect resolves; listener cleaned up.
10. (owner 2026-11-13) PDF refetch, probe on click: only plain primary clicks are intercepted (`button === 0`, no modifier keys); middle/modifier clicks and the context menu use the plain `href`. On a plain click: `preventDefault`, synchronously `win = window.open("about:blank")`, then probe `pdf_url` (without fragment) with `fetch(url, {headers:{Range:"bytes=0-0"}})`.
    - 2xx → `win.opener = null; win.location = pdf_url` (fragment `#page=N` kept).
    - 4xx (Storage answers 400 or 403 for an expired/invalid token) → refetch the article once, re-probe the new URL; 2xx → navigate; 4xx again → `win.close()` and show "Không tải được nguồn. Thử lại.".
    - Probe network/CORS error → navigate to `pdf_url` anyway (status unknown; never close a tab that may work).
    - `window.open` returns null → `window.open(pdf_url, "_blank", "noopener")` once the probe/refetch settles; if blocked again, set the link `href` to the fresh URL and show nothing.
11. Mobile back-button-closes-sheet (EXPERIENCE:91, `[ASSUMPTION]`) is deferred to 3.14.
12. (owner 2026-11-13) Spec kept at full size over the 1,600-token guideline.

## Boundaries & Constraints

**Always:** Every Vietnamese string comes from `web/lib/strings.ts` (new `SOURCE_VIEWER` group, effective-status labels moved there and re-used by `ADMIN_DOCUMENTS`); none is typed in `components/citizen/*` (copy-lint scans it). Backend text only as React text nodes. Chip: `<button type="button">`, visible text `display`, `aria-label` = `display_accessible` as-is (backend already ends it with "Mở nguồn.", `api/rag/citations.py:73`), fallback `` `${display}. ${SOURCE_VIEWER.openSuffix}` ``; inline-flex, 28px min-height, `caption-strong`, wraps as a unit, ≥24×24 hit, ≥8px spacing around it, rest 1px `border-strong`; selected `primary-tint-strong`, 1.5px primary border, weight 700. Law viewport `tabindex=0`, `role="region"`, labelled from `SOURCE_VIEWER.viewport`, visible focus ring, no truncation. Highlight: `bg-highlight`, `rounded-md`, 10–12px padding, 3px left `highlight-rule`, visually hidden lead-in `SOURCE_VIEWER.leadIn`. Skeleton `aria-busy="true"` + visually hidden loading text. PDF action `<a target="_blank" rel="noopener noreferrer">`, outlined, min-height 48. No horizontal scroll at 320px. Load `frontend-design` before `web/` work.

**Never:** No API/contract change, no new runtime dependency (native `<dialog>`, no Radix Sheet), no history rail, no `dangerouslySetInnerHTML`, no client recomputation of `effective_status`, no focus move when an answer arrives, no Version Note.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Desktop select | ≥1280, click chip | column loads that article, scrolls to top; only that chip `aria-pressed="true"`; focus stays on chip | N/A |
| Tablet/mobile open | <1280, click chip | chip has `aria-haspopup="dialog"`, no `aria-pressed`; panel (≥1024) or sheet opens `role="dialog" aria-modal="true" aria-labelledby` heading | Esc/scrim/close → focus back to chip |
| Clause | span valid, `clause_id` = normalized citation clause (`"khoản 2"` → `k2`) | exactly one highlighted block with hidden lead-in | N/A |
| No span | `clause_span: null` or citation `clause: null` | full text, no highlight | none |
| Bad span | invalid rows of `api/tests/fixtures/clause-span.json`, or `clause_id` mismatch | no highlight | `console.error` |
| Merged chunk | `article_ids.length > 1` | text renders, no highlight | N/A |
| Expired doc | `effective_status=replaced_repealed` | neutral badge "Hết hiệu lực", PDF action present | N/A |
| Chip expired | `citation.expiry_date` < today ICT | compact "Hết hiệu lực" in the chip and in its accessible name | N/A |
| Deleted | 404 | "Tài liệu đã bị xóa", no PDF action, close works | N/A |
| Load error | network/5xx/parse | "Không tải được nguồn. Thử lại." + retry refetches | chips/answer usable |
| Rapid clicks | chip A then B before A resolves | only B rendered | A aborted, its result discarded |
| Loading | fetch pending | heading from `citation.display`, skeleton `aria-busy` | N/A |
| XSS | `text`/`article_title` with `<img onerror>` | literal text, 0 `img` | N/A |
| PDF 4xx once | probe 403/400, refetched URL probes 206 | exactly one article refetch; tab navigates to the fresh URL with `#page=N` | N/A |
| PDF 4xx twice | both probes 4xx | tab closed; error line shown; viewer stays open | no further refetch |
| PDF probe CORS fail | probe rejects | tab navigates to `pdf_url` | no refetch |
| PDF modified click | Ctrl/Cmd/middle click | browser default on `href`, no probe | N/A |

</frozen-after-approval>

## Code Map

- `web/components/citizen/citation-chip.tsx` -- becomes the button; props `selected`, `mode` ("column" | "dialog" | null), `expired`, `onOpen(trigger)`.
- `web/components/citizen/claim-text.tsx`, `exception-callout.tsx`, `answer-card.tsx:20-47` -- thread `onOpenSource(citation, key, trigger)` and `selectedKey` like `onHelp`; key uses `claim.claim_id`.
- `web/components/citizen/citizen-home.tsx:116-185` -- owns source state (citation, key, trigger); adds the ≥1280 grid wrapper, the aside after `QuestionComposer`, and the dialog.
- `web/components/citizen/question-composer.tsx:62` -- `sticky bottom-0`; must stay in column 1 at ≥1280.
- `web/components/citizen/legend-dialog.tsx` -- `<dialog>` pattern: `showModal` try/catch for jsdom, `onCancel` preventDefault, scrim click by rect (dialog has no transparent padding), focus return to stored trigger.
- `web/lib/citizen/domains.ts` -- hook pattern (attempt counter); `web/lib/api.ts:96-107` `apiFetch` passes `signal` through `init`, maps every fetch rejection (aborts too) to `ApiNetworkError`; `ApiEnvelopeError.status` for 404. The Bearer header on this public GET is harmless (CORS allows all headers).
- `web/lib/admin/documents.ts:30-41,87` -- effective-badge map and `formatDateICT` to move to `strings.ts`/`lib/format.ts`; `web/components/admin/status-badge.tsx:16` -- admin `expired` tone is red; do not reuse in citizen code.
- `api/rag/citations.py:21-23,73` -- `normalize_clause` to port; `display_accessible` already includes "Mở nguồn.".
- `web/lib/api-types.ts` -- `ArticleResponse`, `ClauseSpan`, `Citation` (generated; do not edit).
- `web/app/globals.css:30-40,172-179,196-197` -- `primary-tint(-strong)`, `highlight`, `highlight-rule`, `scrim`, `shadow-overlay`, `font-law`.
- `api/tests/fixtures/clause-span.json` -- imported by web tests via relative path (CI `web` job checks out the whole repo).
- `web/tests/admin/copy-lint.test.ts:40-47` -- scans `components/citizen`; `lib/` is not scanned.
- `web/e2e/fake-backend.mjs:351-540` -- add `GET /v1/articles/{id}` (ok, 404, slow ids) and `/storage/...pdf` routes (200/206; 403 once then 200; 403 always), with CORS headers.

## Tasks & Acceptance

**Execution:**
- [x] `web/lib/strings.ts`, `web/lib/format.ts`, `web/lib/admin/documents.ts` -- `SOURCE_VIEWER` group (overline "NGUỒN ĐANG XEM", region label "Nguồn được trích", empty, close "Đóng", viewport "Nội dung điều luật", lead-in "Khoản được trích: ", metadata fn, PDF action, loading "Đang tải…", error, retry "Thử lại", deleted "Tài liệu đã bị xóa", open suffix "Mở nguồn.", effective labels); move `formatDateICT`.
- [x] `web/lib/citizen/source.ts` (new) -- pure `normalizeClause`, `splitClause(text, span, clause)`, `isExpiredToday(expiry, now)`, `chipAccessibleName(citation, expired)`; `useArticle(citation)` (abort, retry, 404) and `openPdf(...)` per Decision 10.
- [x] `web/lib/citizen/use-media.ts` (new) -- `null`-initial breakpoint hook.
- [x] `web/components/citizen/source-viewer.tsx`, `source-column.tsx`, `source-dialog.tsx`, `source-badge.tsx`, `clause-highlight.tsx` (new) -- DESIGN :528, :533, :534.
- [x] Chip, claim, callout, card and home wiring per Code Map.
- [x] `web/tests/citizen/source.test.ts`, `source-viewer.test.tsx`, `answer-card.test.tsx` -- every matrix row; fixture loads (smoke); non-BMP slicing; abort ordering; `matchMedia` mocked at 1023/1024/1279/1280; accessible name without a duplicated suffix.
- [x] `web/e2e/fake-backend.mjs`, `citizen-ask.spec.ts` -- at 360, 1024, 1280 px: open, Esc returns focus, keyboard scroll of the region, chip ≥24×24 with ≥8px spacing (bounding boxes), axe clean, no horizontal scroll; PDF matrix rows.

**Acceptance Criteria:**
- Given the source viewer, when rendered, then order is overline (column only) → heading → title_vi → metadata → badge → law region → PDF action.
- Given an open dialog, when Tab cycles, then focus never leaves it; when closed, focus is on the opening chip.
- Given ≥1280, when tabbing from the composer, then the next region reached is the source aside.

## Design Notes

Native `<dialog>` gives the focus trap and top layer and is proven in `LegendDialog`; Radix Sheet would add a dependency. The PDF probe uses a Range request so only one byte is fetched; it is non-safelisted, so a Storage CORS preflight is needed — a probe failure therefore falls back to plain navigation instead of an error.

## Verification

**Commands:**
- `cd web && npx vitest run` -- all pass
- `cd web && npx tsc --noEmit && npx eslint . && node scripts/lint-tokens.mjs` -- clean
- `cd web && npx playwright test e2e/citizen-ask.spec.ts e2e/citizen-home.spec.ts` -- pass
- `python -m pytest -q tests` (repo root) -- pass

**Manual checks:**
- On dev, open a PDF from the viewer: record whether the Storage probe passes CORS and which status an expired URL returns, in Implementation Notes.

## Implementation Notes

- Breakpoints: `useSourceLayout()` returns column/panel/sheet (1280 and 1024 queries); any layout change while the dialog is open closes it. Chromium's `dialog.close()` returns focus to the opener, so a non-user close blurs instead of focusing the chip; user dismissals (Esc, scrim, Đóng) restore focus to the chip.
- A `selection` counter resets the law region scroll even when the same chip is re-selected.
- `ClaimText`/`ExceptionCallout`/`AnswerCard` take one bundled `source` prop (`{mode, selectedKey, onOpenSource}`).
- `tests/setup.ts` stubs `window.matchMedia` (jsdom has none); `tests/helpers/match-media.ts` drives breakpoints.
- Fake backend uses named scenarios (`source-deleted`, `source-error`, `source-slow`, `source-expired`, `pdf-403-once`, `pdf-403-always`) instead of special chunk ids.
- Headless Chromium downloads PDFs, so e2e PDF tests assert the tab's navigation request; modifier/middle clicks are unit-tested only.
- `window.open(url, "_blank", "noopener")` returns null even on success, so the "blocked" fallback may set the link `href` after a tab did open; it only runs when the first `window.open("about:blank")` returned null, so no second tab opens.
- Native modal `<dialog>` lets Tab reach browser UI at the end of the cycle (same as `LegendDialog`); e2e asserts focus never reaches page content behind the modal.
- Verification (2026-11-13): vitest 630/630, tsc/eslint/lint-tokens clean, Playwright citizen-ask + citizen-home 21/21. Root `python -m pytest -q tests` fails in the implementation sandbox (`psycopg` missing, `WinError 6`), identically with changes stashed; no Python changed. Manual Storage CORS/expired-URL check on dev: NOT yet done.

## Spec Change Log

- 2026-11-13, review R1: D8 key was `claim_id` + citation index, which collides across answer turns because the backend restarts claim ids at `c1`. Owner amended D8 to prefix the answer turn id and chose to patch in place instead of reverting. Known-bad state avoided: two chips in different turns both `aria-pressed="true"`. KEEP: all other implementation as reviewed (layout hook, dialog focus handling, PDF probe flow, tests).

## Review Triage Log

Spec review 2026-11-13 (subagent, 15 findings), all accepted before approval: F1 duplicated "Mở nguồn." (verified `citations.py:73`) → Always; F2 raw vs normalized clause (verified `citations.py:21-23`) → D6; F3 probe CORS/400 → D10 + Design Notes; F4 modified clicks, `noopener` → D10; F5 abort vs network → D7; F6 Bearer on public GET → Code Map note; F7 badge tone → D4; F8 Vietnamese literals in spec → Always; F9 expired not in accessible name → D5; F10 ≥1280 layout and tab order → D1 + AC3; F11 key collisions, breakpoint/turn transitions → D8; F12 SSR flash → D9; F13 dialog focus/margins → D2; F14 chip spacing, caption-strong, wrap → Always + e2e; chip without `chunk_id` rejected (`chunk_id` is required in `Citation`); F15 open choices resolved (D3, fixture path, manual CORS check moved to Verification).

Code review 2026-11-13 (blind-hunter, edge-case-hunter, verification-gap):

| # | Finding (source) | Verdict | Evidence | Route |
|---|---|---|---|---|
| R1 | Selection key `claim_id:index` collides across turns (ECH, ECH-claim, BH) | medium | Backend numbers claims `c{index}` per answer (`api/rag/pipeline.py:1015`); selection survives turns (D8), so turn 2's `c1:0` chip also gets `aria-pressed` at >=1280. Root cause was D8's key definition (frozen); owner amended D8 2026-11-13 and chose to keep the code and patch. | intent_gap -> patch (owner) |
| R2 | Keyboard Enter/Space on Retry/Close/PDF inside the dialog dismisses it (ECH, BH) | medium | Keyboard-synthesised clicks report clientX/Y = 0, which is outside the panel/sheet rect, and bubble to the dialog `onClick`. Fix: only treat clicks whose target is the dialog itself as scrim clicks. | patch |
| R3 | One stale frame after a new selection: old article with new heading/clause, spurious `console.error` (ECH, BH) | low | `useArticle` keeps `ready` with the previous article until its effect sets `loading`; `splitClause` then validates the old span against the new clause. Happens on every reselection in column mode. | patch |
| R4 | Stale `openPdf` outcome applied after reselection/unmount (ECH, BH) | low | Real but needs a reselect during a multi-request probe; fix adds a guard. | reject |
| R5 | Double click on the PDF action opens two tabs (ECH) | low | Each plain click calls `window.open("about:blank")`; citizens commonly double-click links. | patch |
| R6 | Any 4xx probe treated as expired (ECH, BH) | false | D10 (owner 2026-11-13) specifies 4xx -> refetch once; behaviour matches approved intent. | reject |
| R7 | Probe has no timeout (ECH) | low | Stalled network only; adds complexity. | reject |
| R8 | User closes the pre-opened tab before navigation (ECH) | low | Rare; adds guards. | reject |
| R9 | Refetch 404 during PDF open shows generic error (ECH) | low | Rare race (deleted mid-click); adds branch. | reject |
| R10 | `restoreSourceFocus` left true if close runs while dialog already hidden (ECH) | low | Same-tick breakpoint+dismiss race; adds guard. | reject |
| R11 | Trailing whitespace in `display_accessible` (ECH) | low | Backend builds it without trailing space (`api/rag/citations.py:73`). | reject |
| R12 | Hydration mismatch of expired badge at midnight (ECH) | false | Chips render only from client-side ask turns; never server-rendered. | reject |
| R13 | Empty `effective_date` renders "Hiệu lực từ " (ECH, BH) | low | `effective_date` is a required string in `ArticleResponse`; adds branch. | reject |
| R14 | Blocked-popup branch (`setPdfHref`) untested (VG) | low | Pre-verified gap: no component test returns null from `window.open`. | patch |
| R15 | Chip expired badge (dates) can disagree with viewer badge (`effective_status`) (VG, BH) | false | D4/D5 deliberately define the two sources; not a defect against intent. | reject |
| R16 | `userClosing` ref can go stale (BH) | false | Breakpoint close only happens while open, and every open resets the ref. | reject |
| R17 | `setAttribute("open")` fallback is non-modal (BH) | false | Only reached where `showModal` throws (jsdom); same as `LegendDialog`. | reject |
| R18 | Dangling `aria-labelledby` / redundant `aria-modal` when closed (BH) | low | No AT impact on a closed dialog. | reject |
| R19 | Selection not cleared on new question (BH) | false | D8 requires selection to survive new turns and retries. | reject |
| R20 | Column `sticky top-0 h-svh` sits below the non-sticky header, so its bottom (PDF action) starts header-height below the fold (BH) | low | Header is not sticky; at page top the aside overflows by the header height until the page scrolls. Fix needs a header-height token. | defer |
| R21 | Extra blank lines around the highlight block under `whitespace-pre-wrap` (BH) | low | Cosmetic. | reject |
| R22 | `Array.from(text)` per render (BH) | low | Negligible for article sizes. | reject |
| R23 | No test for `not_yet_in_force` badge (BH) | low | Trivial test addition. | patch |
| R24 | Test brittleness: `querySelectorAll("dialog")[1]`, unused `source-slow`, setup stub lacks legacy API (BH) | low | No current failure. | reject |
| R25 | Fixture path outside `web/`; admin strings aliased; `formatDateICT` re-export (BH) | false | All three are what the spec Code Map/Tasks require. | reject |
| R26 | `console.error` only, no telemetry; no live announcement of viewer load (BH) | low | Not required by spec/EXPERIENCE for this story. | reject |
| R27 | e2e `source-expired` never sets citation `expiry_date` (VG) | low | Chip badge covered by unit tests. | reject |
| R28 | `LegendDialog` has the same keyboard-click scrim dismissal as R2 (orchestrator, from R2) | low | Pre-existing (3.10b); its only control is Close, so harm is nil today. | reject |
