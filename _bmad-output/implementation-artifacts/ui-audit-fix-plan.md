# UI audit fix plan — approved decisions and parallel workstreams

Date: 2026-12-11
Status: approved by the owner ("chốt theo đề xuất", "Fix hết theo các hướng đề xuất").
Scope: `web/` UI/UX audit fixes plus the two API touch points in workstream D.
Not in scope: new product features, auth provider changes, eval artifacts, corpus data.

## 1. Decisions carried into the fix

1. **Keep the uncommitted redesign** already in the working tree (shell, composer shell,
   conversation title in the bar, replay line, one-line composer). Fix it against
   DESIGN/EXPERIENCE instead of reverting it.
2. **Guest flow = deferred authentication ("gate at send").** Guests get the real
   textarea and send control. On submit, the browser holds
   `{ question, domain, returnTo }` in `sessionStorage` (`auth.draft`) and navigates to
   `/auth/login`; after login the user returns to `returnTo`, sees the question
   prefilled and focused, and nothing is sent automatically. No fake disabled field,
   no login button inside the input, no anonymous quota.
3. **Header carries a visible "Đăng nhập" CTA for guests** (44px), plus the existing
   help control. Signed-in header keeps the account menu.
4. **Filter sits above the textarea** again, inside the composer shell
   (story 3.15b contract). The composer keeps one send control and the visible arrow.
5. **Hero stays as redesigned, but on the type scale:** add named `hero-sm` (30/1.2,
   weight 600) and `hero` (48/1.1, weight 600) steps. Restore the trust-promise
   subline. The trust legend stays visible on the empty state (not collapsed).
6. **Citation chips get a dedicated `citation` button variant** from DESIGN: primary
   tint fill, 1px `border-strong` at rest, selected `border-150` + `primary-tint-strong`
   + check icon. Weight never exceeds 600 (tokens lint).
7. **Every destructive confirmation shares one Radix component**
   (`components/ui/confirm-dialog.tsx`); the per-area files stay as thin adapters so
   the component inventory remains stable.
8. **Search is labelled and recoverable:** admin search always visible with a visible
   label, count and no-result state with "clear"; history search appears only when
   there are at least 8 conversations. This replaces the undocumented redesign
   behavior (always-on icon search) and will be recorded in DESIGN/EXPERIENCE.
9. **Busy answers lock conversation switching** instead of silently aborting the
   request: history links/new-conversation are disabled while an answer streams, with
   the busy announcement.
10. **The test result is the acceptance gate.** Agents update the tests that currently
    lock the audited drift; no test is weakened to hide a defect.

## 2. Non-negotiables for every workstream

- Tokens and copy come from `web/app/globals.css` and `web/lib/strings.ts` only.
  **Do not edit either file** (Phase 0 owns them). Auth copy stays in
  `web/lib/auth/strings.ts` (workstream A2 owns it).
- No color literals, no `transition-all`, no shadows except `shadow-overlay`, no
  weight above 600, no arbitrary px off the 4px grid (`npm run lint:tokens --strict`).
  Use the new `border-150` utility for the selected citation border.
- Never edit files owned by another workstream. If a shared file needs a change,
  report it; do not improvise.
- Do not commit, do not push, do not open a PR, do not touch frozen eval artifacts,
  `work/corpus/manifest.csv`, planning docs, or `.env*`.
- Do not send secrets anywhere. Never read/dump secret-bearing files.
- Do not run `next build`, `next dev`, or the full Playwright suite; run only targeted
  `npx vitest run <paths>` and report. The integrator runs the full gate.
- Every new interactive state must be keyboard reachable, announced when it changes,
  and at least 44×44 px on pointer-coarse devices unless it is an inline text link.
- Vietnamese copy: sentence case, no chatbot persona, no "trợ lý", refusal text stays
  verbatim: "Không tìm thấy quy định trong các văn bản đã tra cứu".

## 3. Phase 0 shared contract (done first, single writer)

Files changed by the integrator before agents start:

- `web/app/globals.css`
  - type tokens `--text-hero-sm` (30/1.2/600/-0.01em), `--text-hero`
    (48/1.1/600/-0.02em), `--text-overline` (12/1.4/600/0.04em);
  - `legal-body` 15px/1.75/400 (DESIGN value);
  - `--cc-space-admin-max: 1200px` + `--spacing-admin-max` + `--container-admin`;
  - `@utility border-150 { border-width: 1.5px; }`.
- `web/components/ui/button.tsx`
  - `citation` variant; `<Button variant="citation" size="xs">` is the chip.
- `web/lib/strings.ts`
  - all new/changed copy (header sign-in, guest hint, terminology, shared dialog and
    admin/upload additions, app-level 404/error copy). Agents must read it before
    writing UI.
- `web/components/ui/confirm-dialog.tsx` (new): Radix AlertDialog; props
  `open`, `onOpenChange`, `title`, `body`, `cancelLabel`, `actionLabel`,
  `confirmVariant`, `pending`, `onConfirm`, `trigger`, `returnFocus`.
- `web/lib/auth/focus.ts` (new): `markLandingFocus()` / `takeLandingFocus()` using
  `sessionStorage` key `auth.focusLanding`. A2 marks before the post-login redirect;
  A1 (citizen) and D (admin) take it and focus the destination `<h1>`.
- `web/components/ui/brand-mark.tsx`: recognizable scales-of-justice glyph
  (lucide `Scale`), still `aria-hidden`.
- `web/app/not-found.tsx` + `web/app/error.tsx`: Vietnamese 404 and error boundary
  (`'use client'`, props `{ error, retry }`, use `retry`).
- `web/tests/tokens.test.ts`: hero/overline/legal-body expectations.

Cross-workstream interfaces (fixed, do not renegotiate):

| Interface | Producer | Consumer |
|---|---|---|
| `auth.draft` shape `{question, domain, returnTo}` | A1 (guest submit) | A2 (login preview + `landingFor`) |
| `markLandingFocus()` before redirect | A2 | A1 (home h1), D (admin h1) |
| `busy` prop on `HistoryDrawer`/`HistoryNav` | A1 passes | E implements |
| `aria-controls="source-dialog"` on a chip in dialog mode; `id="source-dialog"` on the dialog | B / C | B writes the attribute, C sets the id |
| `ConfirmDialog` from `components/ui/confirm-dialog` | Phase 0 | D, E (old files become adapters) |
| Updated `CITIZEN_HISTORY`/`ACCOUNT` strings | Phase 0 | A1, E |

## 4. Workstreams (parallel, disjoint file ownership)

### A1 — Citizen shell, guest flow, home, composer

Owns:
`web/components/citizen/citizen-home.tsx`, `page-header.tsx`, `empty-state.tsx`,
`question-composer.tsx`, `sample-question-button.tsx`, `domain-filter.tsx`,
`web/app/page.tsx`, and tests `web/tests/citizen/home.test.tsx`, `shell.test.tsx`,
`signed-in.test.tsx`, `header.test.tsx`, `domain-filter.test.tsx`,
`web/e2e/citizen-home.spec.ts`.

Tasks:
1. Remove the guestEntry button branch. Guests type in the real textarea; send stays a
   real enabled control with the accessible name `CITIZEN_COMPOSER.sendGuestLabel`.
2. Guest submit (legal question): write `auth.draft` with the trimmed question, the
   selected domain and `returnTo = window.location.pathname + window.location.search`,
   then `router.push(ROUTES.login)`. Empty input is a no-op. Small talk still answers
   locally without auth.
3. Guest header: add the 44px "Đăng nhập" link to `/auth/login`; keep help. Header
   inner width matches the page column (`max-w-reading` guest, `max-w-content`
   signed-in) so the left edges align.
4. Composer: filter row above the textarea; guest hint line below the composer
   explaining the draft is kept; send icon visible for guests too; data notice stays
   signed-in only.
5. After login (`takeLandingFocus()`), focus the empty-state `<h1>`; with a restored
   draft, focus the textarea (existing behavior) and do not auto-send.
6. Scroll to the new user bubble/wait block on submit (remove the `lastTurnKind ===
   "user"` skip), respecting reduced motion.
7. Busy: `openConversation`/new while `ask.busy` must not call `ask.reset`; announce
   `CITIZEN_ASK.busy` and pass `busy` to `HistoryDrawer` (E renders the disabled state).
8. Breakpoint crossing: do not close an open source or the drawer on every layout
   change; the source stays open across 1280 (dialog ↔ column), and the drawer only
   closes when the rail becomes available.
9. Hero uses `text-hero-sm sm:text-hero`; subline from strings; keep `<TrustLegend />`
   visible under the samples.
10. Sample question for a guest fills and focuses the composer (no auto-send), with
    the hint that the question will be sent after sign-in.

Verify: `npx vitest run tests/citizen/home.test.tsx tests/citizen/shell.test.tsx
tests/citizen/signed-in.test.tsx tests/citizen/header.test.tsx
tests/citizen/domain-filter.test.tsx`.

### A2 — Auth screens and session redirects

Owns:
`web/app/auth/**`, `web/components/auth/**`, `web/lib/auth/**`, `web/proxy.ts`,
`web/tests/auth/**`, `web/e2e/platform.spec.ts`.

Tasks:
1. Held-question preview on the login card when `auth.draft` exists: show the question
   and the domain, with a "Bỏ câu hỏi đã giữ" action that clears the draft; make clear
   it will be restored after sign-in, never auto-sent.
2. On successful login/register, call `markLandingFocus()` then navigate immediately
   using `landingFor(role, draft, next)` — remove artificial delays; pending state on
   the submit button; no double submit.
3. Password visibility toggle on login, register, reset-password (reuse
   `PasswordToggle`); `autocomplete` values correct; email autofocus on first paint.
4. Recovery dead ends: reset-password and verify-email screens offer "Về đăng nhập"
   and, where applicable, "Gửi lại email"; expired/invalid link copy explains what to
   do next.
5. All recovery/back links are 44px minimum; the auth brand link has an accessible
   name that says it returns to the Q&A page.
6. `proxy.ts`: expired-session redirect to login includes `next=<current path+search>`
   (safe, same-origin); keep admin/account guards.
7. Focus the confirmation/instruction heading after an email is sent (or move focus to
   the alert), so screen readers hear the outcome.
8. Keep the auth card, fields and alerts on existing tokens; no new copy outside
   `lib/auth/strings.ts`.

Verify: `npx vitest run tests/auth`.

### B — Answer card, trust signals, legend, citation chip

Owns:
`web/components/citizen/answer-card.tsx`, `answer-status-line.tsx`, `trust-label.tsx`,
`trust-legend.tsx`, `citation-chip.tsx`, `claim-text.tsx`, `gap-block.tsx`,
`step-progress.tsx`, `replay-line.tsx`, `web/lib/citizen/answer.ts`,
`web/lib/citizen/source.ts`, and tests `web/tests/citizen/answer.test.tsx`,
`answer-card.test.tsx`, `replay.test.tsx`, `legend.test.tsx`, `source.test.tsx`.

Tasks:
1. Citation chips use `variant="citation"`; 28px min height; rest 1px border-strong;
   selected `border-150` + tint + check; container uses `flex flex-wrap gap-2` (remove
   the per-chip `m-1`); the chip wraps as a unit; expired badge keeps its label.
   In dialog mode set `aria-controls="source-dialog"`.
2. Status line: icon + text per tone (not color-only); do not count exception claims
   in "Dựa trên N điều luật được trích"; keep the refused line verbatim.
3. Scope note placement: fully-grounded answers get it beside the label; partial and
   refused answers use the section-level disclaimers instead of repeating it.
4. Trust legend: always visible on the empty state as a compact 3-row legend; the help
   dialog still opens from the label and returns focus to the trigger.
5. Step progress: correct phase copy and an `aria-live` announcement without
   double-announcing the final status; respects reduced motion.
6. Gap/exception blocks: heading semantics (`h3`), readable list structure, no raw
   backend ids.
7. Replay line and re-ask control: one sentence, not a button inside a button; the
   re-ask action stays 44px and announces busy.
8. Answer card heading hierarchy (`h2` for the answer region, `h3` inside).

Verify: `npx vitest run tests/citizen/answer.test.tsx tests/citizen/answer-card.test.tsx
tests/citizen/replay.test.tsx tests/citizen/legend.test.tsx tests/citizen/source.test.tsx`.

### C — Source viewer, dialog, column

Owns:
`web/components/citizen/source-viewer.tsx`, `source-dialog.tsx`, `source-column.tsx`,
`web/lib/citizen/use-article.ts`, tests `web/tests/citizen/source-viewer.test.tsx`,
`source-breakpoints.test.tsx`, `web/e2e/citizen-a11y.spec.ts`.

Tasks:
1. Overline uses `text-overline`; legal text uses `legal-title`/`legal-body` (15px);
   the cited clause highlight gets the 3px rule; metadata line uses the two dates.
2. Dialog: `id="source-dialog"`, `max-h-[90dvh]`, safe-area padding, sticky header
   with close (44px); focus moves into the dialog on open and returns to the chip on
   close; Escape closes; body scroll locked.
3. Remove the fake drag handle (or implement a real gesture — removal preferred).
4. Announce loading, loaded, error and deleted states in one polite live region; the
   panel is `aria-busy` while loading.
5. PDF action: opens the original in a new tab with `noopener noreferrer`; failure
   shows a Vietnamese message instead of a dead link; the action keeps 44px.
6. Deleted document note: explain that the excerpt is the stored copy; keep the text
   viewable, hide the dead PDF action.
7. Keep an open source across the dialog/column breakpoint (A1 stops closing it);
   re-selecting the same chip scrolls the cited passage back into view.
8. Column: height uses `--header-h`, no horizontal scroll; close control visible on
   keyboard focus.

Verify: `npx vitest run tests/citizen/source-viewer.test.tsx
tests/citizen/source-breakpoints.test.tsx`.

### D — Admin shell, documents, upload, ingest search check

Owns:
`web/components/admin/**`, `web/app/admin/**`, `web/lib/admin/**`,
`web/lib/api-types.ts`, `api/rag/contracts.py`, `api/rag/documents_admin.py`,
`api/rag/ingest/stages.py`, `api/rag/pipeline.py`, `api/tests/**` (or the existing
API test location — find it), `web/tests/admin/**`.

Must invoke the `python-testing-patterns` skill before editing Python tests.

Tasks:
1. Admin shell: `max-w-admin` (1200px) and a skip link to `#main`; `main` has the
   matching id.
2. Documents: visible search label, count, no-results state with "Xóa từ khóa";
   processing badge link gets `aria-label` with the document title; failed/queued
   states are visible and recoverable; delete is blocked only for a genuinely running
   job, and a failed job no longer wedges delete forever (add `latest_job_status` to
   the API summary if needed, and update the generated types consistently).
3. Delete alert: keep the message near the action and `role="alert"`; use the shared
   `ConfirmDialog` (adapter keeps its current props) with a pending state and focus
   return.
4. Upload: after submit the form is non-interactive (`fieldset disabled` or equivalent)
   until the outcome; a new file chosen after done/failed starts a clean job card;
   submit button shows `UPLOAD.submitting`; validation errors focus the first invalid
   field; date error copy matches the visible date format.
5. Expected article: normalize both sides with the existing `norm_article_id`
   (`api/rag/text.py`) before comparing, so "Điều 15" and "15" match; add the hint and
   placeholder from `UPLOAD.labels`/strings.
6. Search check badge uses the shortened copy; stable/warn tones keep icon + text.
7. `takeLandingFocus()` on admin mount after login focuses the documents `<h1>`.
8. Dropzone: visible drag-active state, keyboard path intact, clear-file control 44px.

Verify: `npx vitest run tests/admin` and the targeted pytest files for the ingest and
documents modules (always `PYTHONUTF8=1`).

### E — History rail, drawer, account

Owns:
`web/components/citizen/history-nav.tsx`, `history-drawer.tsx`,
`web/components/account/**`, `web/app/account/**`,
`web/lib/citizen/history.ts`, `web/lib/citizen/use-conversation-list.ts`,
tests `web/tests/citizen/history.test.tsx`, `web/tests/account/**`.

Tasks:
1. Terminology: `CITIZEN_HISTORY.railLabel` "Lịch sử trò chuyện" everywhere; the rail,
   drawer and account use the same heading and delete copy.
2. Delete dialog title includes the conversation title (`ACCOUNT.deleteOneTitle(title)`);
   use the shared `ConfirmDialog` (account file becomes an adapter) with pending state
   and trigger focus return; failure toast uses the per-item failure copy.
3. `busy` prop from A1: while an answer is streaming, history items and "new
   conversation" are `aria-disabled`, do not navigate, and expose the reason.
4. History search only when `items.length >= 8`; visible label, count, no-results state
   with "Xóa từ khóa"; keep the 20-item window.
5. 401 from history/account: redirect to login with `next=<current path+search>` (and a
   draft when the current conversation matters), not a bare login page.
6. Empty rail: an invitation to ask the first question (same voice as the account
   empty state), not a bare paragraph.
7. Account: H1 focus after navigation, password visibility toggle on the change form,
   success/error `role="status"`/`role="alert"`, clear password fields after success,
   sign-out pending feedback.
8. Account history and rail use the same row/status vocabulary; no duplicate strings.

Verify: `npx vitest run tests/citizen/history.test.tsx tests/account`.

## 5. Integration protocol

- Agents run in the same working tree; disjoint ownership is the merge strategy.
  There are no commits and no worktrees, so the uncommitted redesign stays intact.
- Each agent reports: files changed, tests run with results, strings/contracts it
  needed but did not own, and anything it could not finish.
- After all agents finish, the integrator:
  1. resolves any interface mismatch (busy prop, focus helper, dialog adapter);
  2. updates `web/tests/component-inventory.ts` only if a component file moved;
  3. runs `npm run typecheck`, `npm run lint`, `npm run lint:tokens --strict`,
     `npx vitest run`, then Playwright `npm run e2e` (with the fake backend);
  4. fixes leftovers and re-runs until green;
  5. updates `DESIGN.md`, `EXPERIENCE.md` and the wireframe in
     `_bmad-output/planning-artifacts/ux-designs/ux-RAG-2026-10-19/` to match the
     approved decisions (guest deferred auth, hero steps, filter above input, one send
     control, visible legend, citation variant, search scope, admin 1200px,
     legal-body 15px, overline token, shared confirm dialog);
  6. reports the final command results faithfully, including any failure.

## 6. Acceptance checklist

- [ ] Guest can type, press send, land on login with the question held, return to `/`,
      see it prefilled and focused, and send it with no retyping.
- [ ] Header shows "Đăng nhập" for guests at 44px; account menu for signed-in users.
- [ ] No login control inside the composer; one send control with a visible arrow.
- [ ] Citation chips are visibly interactive at rest and unmistakably selected.
- [ ] Every answer/trust statement is icon + text, never color-only.
- [ ] An open source survives the dialog/column breakpoint and the chip focus returns.
- [ ] Busy answers cannot be silently orphaned by history navigation.
- [ ] Admin upload cannot submit twice or attach a new file to an old job card.
- [ ] Expected-article checks accept "Điều 15" and "15" interchangeably.
- [ ] 404 and error boundaries are Vietnamese and offer a way back.
- [ ] `typecheck`, `lint`, `lint:tokens --strict`, `vitest run`, Playwright and the
      targeted pytest files pass (or the remaining failure is reported explicitly).
