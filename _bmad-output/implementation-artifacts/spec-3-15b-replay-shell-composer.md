---
title: 'Story 3.15b — Replay line, Claude-style shell and one-line composer'
type: 'feature'
created: '2026-12-04'
status: 'done'
baseline_commit: '3442d6d'
route: 'owner-direct'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/spec-3-15-history-rail-on-demand-source-panel.md'
  - '{project-root}/_bmad-output/planning-artifacts/ux-designs/ux-RAG-2026-10-19/EXPERIENCE.md'
  - '{project-root}/_bmad-output/planning-artifacts/ux-designs/ux-RAG-2026-10-19/DESIGN.md'
---

## Intent

**Problem:** After story 3.15 the signed-in home still spends its first screen on chrome: a 155px full-width header (brand and domain chips), a floating rail card below it, and about 190px of composer notes. A stored answer says nothing about when it was given or how current its data was (3.15 left the replay line open), the h1 never says which conversation is open, and the rail's last-answer label looked inconsistent with the opened answer.

**Approach:** A Claude-style shell (full-height flush rail with the brand, slim top bar), the domain filter moved to sit with the input it scopes, a composer trimmed to one disclaimer line, the conversation's first question as h1 and tab title, and the replay line with a re-ask action on stored answers.

## Owner decisions

- 2026-12-04: Enter sends, Shift+Enter inserts a newline (Claude/ChatGPT convention); this replaces the Ctrl/Cmd+Enter wording in EXPERIENCE, UX-DR13 and the epics ACs. An Enter that confirms an IME composition never sends.
- 2026-12-04: signed in at >= 1024px the history rail is a full-viewport-height flush column (surface background, 1px right border) with the brand and tagline at its top, "Cuộc trò chuyện mới", the list and the privacy line; the main area gets a slim top bar (data date, "?", avatar). Below 1024px the bar holds ☰, brand, "?" and the avatar.
- 2026-12-04: the domain filter leaves the header and sits directly above the composer input as one compact row (it scopes the next question). Guests get the same row above their composer button (one place on every audience; the empty-state copy points at "hàng phía trên ô nhập câu hỏi").
- 2026-12-04: under the input only the disclaimer line stays. The third-party data notice (FR-23a) shows only while the conversation is empty and is always in the label-help dialog. The field label and the keyboard hint are visually hidden but programmatic.
- 2026-12-04: inside a conversation the h1 and `document.title` ("<câu hỏi> · Căn Cứ") are its first question; the empty conversation keeps "Bạn đang gặp chuyện gì?".
- 2026-12-04: stored answers show "Trả lời ngày … · dữ liệu đến …" and, when older than the current corpus, "Hỏi lại với dữ liệu mới" (a new turn, old answer kept).
- 2026-12-04: unchanged on purpose: the first answer uses `replaceState` for `/?c=<id>`; no rail collapse toggle (deferred).

## Never

- No change to `api/`, the contract or `openapi.json`; no new dependency; no edit to `work/` or frozen eval artifacts.
- A re-ask never re-runs the stored answer; it is a fresh `/v1/ask` turn of the same conversation. Opening a stored conversation still never calls `/v1/ask`.
- No second brand in the accessibility tree: the top-bar brand is `display: none` at >= 1024px when signed in.
- No user-visible string outside `web/lib/strings.ts`.
- The rail is not a card again (no radius, no outer border).

## Acceptance criteria

- Replay line: every stored answer shows "Trả lời ngày dd/mm/yyyy · dữ liệu đến dd/mm/yyyy" (ICT date of the message; the data part only when `corpus_as_of` is stored). "Hỏi lại với dữ liệu mới" shows only when `corpus_as_of` < the header's current corpus date (date part compared); pressing it sends the stored question with `domain: null` and the conversation id, appends a bubble and a new answer, keeps the old answer, and answers a busy turn with the existing busy announcement. Live answers carry no replay line.
- Shell at >= 1024px: rail 280px, `position: sticky`, viewport height, 1px right border, brand above the nav landmark; the top bar starts at the rail edge, is under 80px tall and holds the date, "?" and avatar only. Below 1024px the bar shows ☰, brand, "?" and avatar. No horizontal scroll at 320/360/768/1024/1280/1440; axe clean.
- Domain filter: inside the composer region, before the textarea in DOM and visually; `role="group"`, arrow/Home/End keys, one scrolling row on mobile, wrapping from 768px; the chosen domain is sent with the next ask. Not in the header at any width.
- Composer: filter, input row, then the disclaimer (one instance). Data notice only before the first question; hint (`aria-describedby`) and label (`sr-only`) kept for assistive tech. Enter/Shift+Enter/IME as above.
- Title: h1 text = first user turn (whitespace-collapsed, `line-clamp-2`), `document.title` follows and resets on a new conversation; focus rules that target the heading still hold.
- Tab order: skip link → rail → top bar → conversation → domain filter → composer → source panel.
- Rail label consistency: the item label and the opened answer label agree (see execution notes).

## Execution notes

- New: `components/citizen/replay-line.tsx`, `components/citizen/conversation-heading.tsx` (the clamp lives here because the copy-lint forbids `line-clamp` in `citizen-home.tsx`, where the sample questions render). `lib/citizen/history.ts` gains `isStaleAnswer` and `messagesToDrafts` now fills `AnswerData.replay` (`question`, `answeredAt`, `corpusAsOf`) from `created_at` and `corpus_as_of`.
- `citizen-home.tsx` builds the shell (rail wrapper, then the right column with `PageHeader` and the body grid), owns `handleReask`, the title and `document.title` effect. `PageHeader` no longer renders `DomainFilter` and exports `Brand` (used in the header and at the top of the rail). `QuestionComposer` takes `filter` (a slot) and `showDataNotice`. `HistoryNav`'s heading is `sr-only` (the rail has no visible title); delete now returns focus to the visible "new" button.
- `--header-h` is still measured by `PageHeader`; the source column stays sticky at `top-0` with `max-height: 100svh - header-h`. The bar is not sticky, so there is no `scroll-padding-top` to maintain.
- The mobile disclaimer under the composer was `hidden md:block`; it is now always visible (EXPERIENCE: "always below the composer").
- Item 3 finding: the "Một phần" vs "Đủ căn cứ" mismatch was fixture-only. `e2e/fake-backend.mjs` listed the `history-many` second conversation with `last_answer_status: "partial"` while its stored assistant message is `answer_status: "fully"` with the "Đủ căn cứ" payload. The API derives `last_answer_status` from the newest assistant message's `answer_status` (`api/app/conversations.py` `_SUMMARY_SQL`) and the web maps `fully/partial/refused` to the legend labels, so real data cannot disagree. The fixture now says `fully`; the label mapping stays covered by `history.test.tsx`.
- WCAG for the hidden label (3.3.2): the textarea keeps a programmatic label ("Câu hỏi của bạn"), a visible placeholder with an example and a named send button; it is the only text field on the page and its purpose is evident from context. No visible label exists to conflict with 2.5.3. Risk accepted: a visible label would help some cognitive-load users; reversible by removing `sr-only`.
- Tests: `tests/citizen/replay.test.tsx` (draft plumbing, stale rule, line and re-ask), `tests/citizen/shell.test.tsx` (filter above input and sent, one disclaimer, hint/label, notice only while empty and in the dialog, IME Enter, h1/title), e2e in `citizen-history.spec.ts` (replay line with the `corpus-newer` scenario, no re-ask on the current corpus, h1/title switch), `citizen-ask.spec.ts` (rail geometry, composer chrome), `citizen-a11y.spec.ts` (tab order, filter zone). Existing tests changed only where the h1 now repeats the first question (they target the bubble) and for the moved filter and rail.
- Not done: rail collapse toggle, rail search, storing the domain per question (a re-ask searches all domains).

## Follow-up 2026-12-04 (owner approved)

- The conversation h1 moved from the content into the slim top bar (Claude.ai pattern): one line, ellipsis, `title` attribute with the full text, `text-label`, still the single h1 with `tabIndex={-1}` and a visible focus ring (`data-focus-ring` opts out of the global "no ring on script-focused headings" rule). Loading ("Đang mở cuộc trò chuyện") uses the same slot. The empty conversation keeps its hero h1 in the content and the bar shows nothing there. `document.title` unchanged. Below 1024px the title replaces the brand text in the bar (brand is `display: none` while a conversation is open): it reuses the one flexible slot between the menu button and the "?" so nothing wraps or overflows at 360px, and the brand adds nothing once inside a conversation.
- The replay line and "Hỏi lại với dữ liệu mới" moved into the answer card footer beside the disclaimer (`ReplayDate`, `ReaskButton` in `replay-line.tsx`); the footer wraps the button below the text at narrow widths. Nothing replay-related sits between the bubble and the card. The mobile-only "Cuộc trò chuyện mới" button stays in the content, right-aligned.
