---
title: 'Story 3.15 — History rail/drawer, conversation URLs and on-demand source panel'
type: 'feature'
created: '2026-12-02'
status: 'done'
baseline_commit: '4e356ae'
route: 'owner-direct'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-3-context.md'
  - '{project-root}/_bmad-output/planning-artifacts/ux-designs/ux-RAG-2026-10-19/EXPERIENCE.md'
  - '{project-root}/_bmad-output/planning-artifacts/ux-designs/ux-RAG-2026-10-19/DESIGN.md'
---

## Intent

**Problem:** A signed-in citizen can only start a new conversation; there is no way to reopen an old one from the home (only the rows on /account). At >= 1280px an empty "source" column is shown before any chat, which splits the empty home and reads as an unexplained open panel.

**Approach:** Restore the history rail (>= 1024px) and drawer (< 1024px) of UX-DR10 on the signed-in home, reopen stored conversations in place (URL `/?c=<id>`), and render the source column only while a citation is open.

## Owner decisions

- 2026-12-02: reverses pre-cut slip #5 of 2026-10-22 (FR-20 history list and old-answer replay UI). Slips 3, 4 and 6 stand. Compass, PRD, addendum, epics, EXPERIENCE and DESIGN are updated together.
- 2026-12-02: the source panel opens on demand (citation click), never reserved; an answer with citations does not open it by itself.

## Never

- No change to `api/`, the contract or `openapi.json`; no new dependency; no edit to `work/` or frozen eval artifacts.
- Opening a stored conversation never calls `/v1/ask`.
- No second entry point per breakpoint: the rail owns "Cuộc trò chuyện mới" from 1024px, the in-thread button below it (the drawer repeats it, never visible together).
- Guest home has no rail, drawer or account menu.
- No user-visible string outside `web/lib/strings.ts`.

## Acceptance criteria

- Signed in at >= 1024px: `nav "Lịch sử hội thoại"` (280px) with the new-conversation button, newest-first items (title over two lines, date, last-answer label), `aria-current="page"` and a 3px primary rule on the active one, a ⋯ menu with "Xóa cuộc trò chuyện" (confirm dialog), 20-item "Xem thêm", loading skeleton, empty state, error with retry, privacy line at the foot.
- Below 1024px: ☰ in the header opens the same list as a Radix dialog drawer (scrim, focus trap, Esc, 44px close); a selection closes it and moves focus to the conversation heading; a plain dismissal returns focus to ☰.
- Selecting an item (or Back/Forward to its `/?c=<id>`) loads the stored messages, shows them, updates the URL (push for selection and "new", replace after delete) and announces the opening. An unknown id shows the existing not-found notice. Asking in an opened conversation appends to it. The list refreshes after each finished ask.
- Deleting the open conversation leaves it (new conversation, `/`).
- No source column before a citation is opened; at >= 1280px it opens as the third column (380–520px, conversation >= 512px), has a close button (Esc also closes), returns focus to the chip and gives the width back. 1024–1279 overlay and < 1024 sheet are unchanged.
- No horizontal scroll at 320/360/768/1024/1280/1440; axe clean on the new states.

## Execution notes

- New: `components/citizen/history-nav.tsx` (list, shared by rail and drawer), `history-drawer.tsx`, `lib/citizen/use-conversation-list.ts`, `lib/citizen/conversation-id.ts`.
- `citizen-home.tsx` owns `loadId` (what to load) and `openConversation(id, url)` (the one way to switch; also used by popstate and delete). `useReopen` now reloads when the id changes. A popstate that leaves the URL on the open conversation (the source overlay's own history entry) is ignored.
- `--header-h` (measured by `PageHeader`) bounds the sticky rail and source column so their last rows are visible before the first scroll.
- Not done here: "Trả lời ngày … · dữ liệu đến …" and "Hỏi lại với dữ liệu mới" on answers that predate the corpus (EXPERIENCE, opening an old conversation); needs per-answer `corpus_as_of` in the drafts. Collapse toggle for the rail; search; first answer pushes (not replaces) the `/?c=` entry.
- Tests: `tests/citizen/history.test.tsx` (rail states, active item, paging, open, back, delete), `source-breakpoints.test.tsx` (column on demand), e2e in `citizen-history.spec.ts` / `citizen-ask.spec.ts` / `citizen-a11y.spec.ts`; fake backend gains the `history-many` scenario.
