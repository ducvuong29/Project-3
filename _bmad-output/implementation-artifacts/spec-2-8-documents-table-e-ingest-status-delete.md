---
title: "Story 2.8: Documents Table (E), Ingest Status & Delete"
type: feature
created: 2026-10-28
status: done
route: dispatch
review_loop_iteration: 0
story_key: 2-8-documents-table-e-ingest-status-delete
baseline_commit: 5cff7bbb99df9f11e7a62131a08c5af9ba9e7917
context: _bmad-output/implementation-artifacts/epic-2-context.md
---

<frozen-after-approval>

# Story 2.8: Documents Table (E), Ingest Status & Delete

## Intent

As Minh (Admin/Editor), I open `/admin` to see every live Document newest-first with its computed Effective Status, processing state, uploader, unindexed pages, search-check badge and a confirmed delete.

**Problem:** `/admin` is still the Story 2.7 empty-state placeholder; an admin cannot inspect the corpus, catch a load that dropped an expected Article from top-5, or delete safely.

**Approach:** Replace it with a client-fetched screen reusing the admin shell, `apiFetch`, `ConfirmDialog` and the registry; a real table at ≥1024 px and stacked cards below; all status values come from the server.

## Boundaries & Constraints

**Always:**

- `/admin` renders E (`/admin/documents` still redirects). Data comes from `GET /v1/documents` in server order; domain labels from `GET /v1/domains`, raw value if that fails. Effective Status is never computed client-side.
- Real `<table>` with visually hidden `<caption>` "Văn bản trong kho" (the H1 shows it), `th scope="col"` for "Văn bản", "Số hiệu", "Lĩnh vực", "Hiệu lực từ", "Trạng thái hiệu lực", "Xử lý", "Người tải lên", and visually hidden "Thao tác"; wrapper `tabIndex={0} role="region" aria-label="Bảng văn bản"`; row `id={"doc-" + doc_id}`. The header always has H1 plus the "Tải văn bản lên" action, and the subline "Kho sản phẩm · dữ liệu pháp luật tính đến {corpus_as_of}." from `GET /v1/domains` (just "Kho sản phẩm" when `corpus_as_of` is null).
- "Người tải lên" shows `uploaded_by` verbatim plus `uploaded_at` as dd/mm/yyyy in Asia/Ho_Chi_Minh. "Lĩnh vực" shows the domain label.
- Effective badge: `in_force` → "Còn hiệu lực" (known), `replaced_repealed` → "Hết hiệu lực" (expired), `not_yet_in_force` → "Chưa có hiệu lực" (not-yet). "Xử lý": `processing` → "Đang xử lý…" (processing) linking to `/admin/upload?job=<latest_job_id>` (plain badge if the id is null); `ready` → "Sẵn sàng" (ready); `replaced` → blank. "Xử lý lỗi" never appears.
- First cell: `pages_unindexed > 0` → "N trang của tài liệu này chưa được lập chỉ mục"; `search_check` null → nothing; `stable` → "Kiểm tra tìm kiếm: {hits}/{total} đạt ✓ ổn định" with check icon; `warn` → "Kiểm tra tìm kiếm: {hits}/{total} cần kiểm tra" with warn icon. No global banner.
- Delete: 44×44 with name "Xóa văn bản [tên]"; `aria-disabled` and description "Văn bản đang được xử lý, chưa thể xóa." while `status=processing` or after a 409. Dialog: "Xóa văn bản “[tên]”?", body contains "Không thể hoàn tác", buttons "Hủy" + "Xóa văn bản", focus starts on "Hủy", Esc/scrim cancels, focus returns to the trigger.
- One DELETE per confirmation. 204 → remove the row (empty state if it was last) and a `sonner` toast "Đã xóa văn bản." with Sonner defaults (~4 s, dismissible, bottom-right desktop / bottom-center mobile); `<Toaster />` mounts in the admin layout. 409 `job_running` → refresh, re-disable that row, alert "Văn bản đang được xử lý, chưa thể xóa."; other errors → `message_vi` alert, row stays.
- States: loading skeleton `aria-busy="true"` plus visually hidden "Đang tải…"; empty "Chưa có văn bản nào trong kho." + "Tải văn bản lên"; error "Không tải được danh sách văn bản. Thử lại." + retry (offline folds into this state; no separate offline copy); the upload action stays available.
- Below 1024 px and at 200 % zoom, stacked cards (definition-list form) keep content, badges, the 44×44 delete and the region role; no horizontal page scroll.
- All copy lives in `web/lib/strings.ts`.

**Never:**

- No pagination, search, sort, filter or bulk actions; no failed row or "Xử lý lỗi"; no global search-check banner; no recall/percentage copy.
- No client-side Effective Status computation; no API-contract change; no migration; no freeze/tombstone UI.
- No Vietnamese literal under `app/admin/**` or `components/admin/**`.

## I/O & Edge-Case Matrix

| Scenario | Trigger | Expected output | Data |
|---|---|---|---|
| List succeeds | Rows returned | Table/cards newest-first with badges, uploader, date | `DocumentSummary[]` |
| List empty / pending / fails | `[]` / in flight / network or HTTP error | Empty state + upload / skeleton + hidden "Đang tải…" / pinned error + retry | — |
| Processing row | `status=processing` | "Đang xử lý…" link to `/admin/upload?job=<latest_job_id>`; delete disabled + description | `latest_job_id` |
| Ready / replaced row | `status=ready` / `replaced` | "Sẵn sàng" / blank "Xử lý" cell; effective label and delete still present | — |
| Search check | `stable` / `warn` / `null` | Pinned stable text + check icon / pinned warn text + warn icon / blank | `SearchCheckSummary` |
| Unindexed pages | `pages_unindexed > 0` | Pinned line under the title | count |
| Delete cancel | Cancel / Esc / scrim | No request; focus returns to trash | — |
| Delete succeeds | 204 | Row removed; toast "Đã xóa văn bản." | — |
| Delete blocked | 409 `job_running` | List refreshed; row re-disabled + alert | envelope |
| Delete other error | 500 / network | `message_vi` alert; row stays | envelope / network |
| Domains fail | `GET /v1/domains` rejects | Raw domain values still render; subline shows only "Kho sản phẩm" | — |
| Narrow viewport | <1024 px / 200 % zoom | Stacked cards keep content, badges, 44×44 target, region role; no horizontal scroll | — |

</frozen-after-approval>

## Code Map

- `web/app/admin/page.tsx` — replace the placeholder with the Documents screen (server wrapper + client view).
- `web/components/admin/documents-table.tsx` — new; fetch, table/cards, badges, delete orchestration.
- `web/components/admin/status-badge.tsx` — new; variants for effective, processing and search-check badges.
- `web/lib/admin/documents.ts` — new; pure helpers: badge text/variant, dd/mm/yyyy ICT, domain-label map, delete-disabled reason.
- `web/lib/strings.ts` — add `ADMIN_DOCUMENTS` (columns, subline, badges, states, dialog, toast).
- `web/app/admin/layout.tsx` — mount `<Toaster />` (Sonner defaults, client component).
- `web/tests/admin/documents.test.tsx` — new; helper matrix, states, delete 204/409/other.
- `web/tests/auth/admin-page.test.tsx` — update the 2.7 empty-state-only expectation.
- `web/e2e/fake-backend.mjs` — add `GET /v1/documents`, `DELETE /v1/documents/{id}`, a `job_running` scenario, DELETE in CORS.
- `web/e2e/admin-documents.spec.ts` — new; table, badges, delete, 409 race, responsive, axe.
- `web/e2e/admin-upload.spec.ts` — drop the 2.7 no-table/zero-document-call assertions.
- `web/package.json`, `web/package-lock.json`, `tests/test_repo_layout.py`, `web/tests/deps.test.ts` — add exact-pinned `sonner` and update `WEB_PINS` plus the runtime allowlist.

## Tasks & Acceptance

**Execution:**
- [x] `web/lib/strings.ts` + `web/lib/admin/documents.ts` — registry and pure helpers — keep copy and mapping unit-testable.
- [x] `web/package.json` + pins + `web/app/admin/layout.tsx` — add exact-pinned `sonner`, update `WEB_PINS`/allowlist, mount `<Toaster />` — enable the success toast.
- [x] `web/components/admin/documents-table.tsx` + `web/app/admin/page.tsx` — load documents + domains, render table/cards and states — AC semantics and reflow.
- [x] Delete flow — dialog, one DELETE, 204/409/other, toast — AC delete behaviour.
- [x] `web/tests/admin/documents.test.tsx` — cover the I/O matrix.
- [x] Fake backend + `web/e2e/admin-documents.spec.ts`; update `web/e2e/admin-upload.spec.ts` and `web/tests/auth/admin-page.test.tsx`.
- [x] Run verification; record manual checks or their absence.

**Acceptance Criteria:**
- Given `/admin` with rows, when it renders, then caption, scoped headers, hidden "Thao tác", focusable region, row ids and delete names are present.
- Given `corpus_as_of`, when the header renders, then the subline shows the ICT date (or only "Kho sản phẩm" when null).
- Given processing, ready and replaced rows, when "Xử lý" renders, then the link/badge/blank rules hold and no "Xử lý lỗi" exists.
- Given stable, warn and absent search checks, when the badge renders, then the pinned text/icon or a blank cell appears.
- Given a row, when the delete dialog opens, cancels or confirms, then focus, Esc/scrim behaviour and the single-request rule match.
- Given 204, when the response lands, then the row disappears and "Đã xóa văn bản." is announced.
- Given 409 `job_running`, when the response lands, then the list refreshes, the row is disabled with its description, and the alert appears.
- Given <1024 px, when E renders, then there is no horizontal page scroll and the cards keep content, badges, 44×44 target and region role.
- Given copy-lint, when it runs, then only registry strings appear under admin sources.
- Given Playwright with queued/running fixtures, when the suite runs, then delete and the 409 race pass and axe reports no serious/critical violations.

## Design Notes

- Load both resources concurrently but independently (`Promise.allSettled` or a caught domains promise): documents decide the main state, domains only enrich labels and the header subline. No polling.
- Two renderings from one row model: the table at ≥1024 px and a `<dl>` card list below; the inactive one is `display:none`, so assistive tech sees one. Loading renders a generic skeleton list (divs) at both breakpoints.
- Badge placement follows the wireframe's "document/status area": title, then the unindexed line and search-check badge in the first cell. Badges use DESIGN.md variants and existing tokens; icons come from the existing `lucide-react` dependency (`Trash2`, `Check`, `TriangleAlert`), decorative and `aria-hidden`. The delete toast uses Sonner defaults.

## Verification

**Commands:**
- `cd web && npm run typecheck && npm run lint && npm run lint:tokens && npm run build && npm test -- --run` — expected: all pass.
- `cd web && npx playwright test e2e/admin-documents.spec.ts e2e/admin-upload.spec.ts` — expected: pass; ports 3000/4100 free.
- `python -m pytest -q tests` from the repo root — expected: layout/workflow guards pass.

**Manual checks:**
- 1440 px and 200 % zoom screenshots of `/admin`; keyboard-only delete dialog; 900/720/360 px stacked cards.

## Implementation Notes

- Verification (2026-10-28): `npm run typecheck`, `lint`, `lint:tokens`, `build` all pass; vitest 32 files / 478 tests; Playwright 26/26 (`admin-documents` + `admin-upload` + full suite); root guards 124 passed / 1 skipped (Docker) via the CI-style uv invocation; axe clean (no serious/critical) on table, empty, dialog and responsive layouts; copy check clean.
- Manual checks (1440 px / 200 % zoom screenshots, keyboard-only pass) were not performed; Playwright covers the 1440 px table, 900/720/360 px cards with zero page overflow, 44×44 targets, dialog focus/Esc/focus-return, and the 720 px viewport approximates 200 % zoom at 1440 px.
- Deviation: `web/playwright.config.ts` sets `workers: 1` (outside the Code Map). The fake backend holds one mutable scenario/jobs/documents state per process, so parallel spec files reset it mid-poll. Cost: the full e2e suite serializes (~31 s) instead of running files concurrently.
- Host note: bare `python -m pytest -q tests` does not collect on this Windows host (system Python 3.14 lacks `psycopg`/`fontTools`; pytest 9 fd capture hits WinError 6); the CI-equivalent uv invocation passes.

## Spec Change Log

## Review Triage Log

Patch entries: P1 delete orphaned ADMIN_PAGES copy keys; P2 focus the visible list region after a successful delete; P3 close the dialog when a second confirm arrives mid-DELETE; P4 reconcile the local `blocked` set on refresh (clear ids whose refreshed row is not `processing`) and test the refresh-failure path; P5 filter locally deleted ids out of stale refresh results; P6 capture the trigger element from the click, not `document.activeElement`; P7 announce the list-load error via `AlertMessage`; P8 wrap the loading skeleton in a `role="status"` container; P9 drop the unused `documents-error`/`delete-error` fake-backend scenarios; P10 unit-test the null-`latest_job_id` plain badge and the replaced-row enabled delete; P11 assert a fetched domain label in a rendered row; P12 pin the empty-state assertions to the empty block (two links); P13 test the disabled-delete click suppression; P14 test the zero-unindexed omission; P15 extend the responsive e2e with card-scoped assertions; P16 reorder fake fixtures newest-first; P17 destructive variant for the delete confirm.

| # | Finding | Verdict | Evidence and route |
|---|---|---|---|
| E1 | Unknown `effective_status` crashes the table | false | `EffectiveStatus` is a pinned 3-value OpenAPI enum computed in `api/rag/effective.py` with exactly three outcomes; a fourth value is a contract violation and a loud crash is correct there. Rejected on refutation. |
| E2 | Focus falls to body after a successful delete | medium | Verified: `confirmDelete` closes the dialog before the DELETE resolves; native `close()` restores focus to the trigger, then row removal detaches it. The pinned focus-return contract (EXPERIENCE.md:244) is unsatisfiable once the row is gone → P2. |
| E3 | Second confirm silently ignored mid-DELETE | medium | Verified: the `deletingRef` early-return happens before `setDeleteTarget(null)`, leaving the second dialog open with no feedback until manual cancel → P3. |
| E4 | `blocked` set never cleared by a ready refresh | low | Verified: the 409 branch adds the id and refresh never removes it; a job finishing between 409 and refresh leaves a "Sẵn sàng" row with a disabled delete and wrong description until reload → P4. |
| E5 | Stale 409 refresh resurrects a deleted row | low | Verified: an in-flight refresh can land after a 204 and re-add the removed row → P5. |
| E6 | Invalid date-only string renders garbage | false | Pydantic `date` fields only ever emit valid ISO dates; "2026-13-45" is unreachable from the pinned contract. Rejected on refutation. |
| E7 | Orphaned `ADMIN_PAGES` copy keys | low | Confirmed by grep: `documentsTitle`/`empty`/`emptyAction` have zero consumers after the page replacement; fix is a deletion → P1. |
| B1 | FR-29 subline sentence missing from E | reject | The owner approved the exact subline in OQ2 and the frozen block pins it; the demanded fix edits the frozen spec. Rejected. |
| B2 | Duplicated admin copy declarations | low | Same zero-consumer defect as E7 (`ADMIN_SHELL`/`ADMIN_DOCUMENTS` keys with the same value are separate registries by design) → grouped with E7 (P1). |
| B3 | List-load error not announced | low | Verified: `loadError` renders in a plain `<p>` while delete errors use `AlertMessage` (`role="alert"`) → P7. |
| B4 | Loading state inert for assistive tech | low | Verified: `aria-busy` on a roleless div plus a static sr-only label is never announced → P8. |
| B5 | Focus lost after successful delete | medium | Same defect as E2 → grouped (P2). |
| B6 | Focus-return target captured from `document.activeElement` | low | Verified: Safari does not focus buttons on mouse click, so cancel-focus-restore silently fails there → P6. |
| B7 | Second delete confirmation silently ignored | medium | Same defect as E3 → grouped (P3). |
| B8 | Local `blocked` contradicts refreshed server state | low | Same defect as E4 → grouped (P4). |
| B9 | Dead `documents-error`/`delete-error` fake scenarios | low | Verified unused; the matrix rows they target are covered by unit tests that ran and passed → P9 (delete the dead scenarios). |
| B10 | Fake DELETE cannot fail on an unknown id | low | No matrix row or test needs a 404 delete; adding guards for an unreachable fixture path is more than a direct correction. Rejected. |
| B11 | Null-job-id badge and replaced-row delete untested | low | Verified both branches exist and no test asserts them; fix is test additions only → P10. |
| B12 | Domain fallback never asserted in e2e | low | Same root cause as V1 (label wiring unobserved in a rendered row); the unit side is the stronger gap → grouped with V1 (P11). |
| B13 | Delete confirm uses the primary style, not destructive | low | Verified at `confirm-dialog.tsx:87-93` (no variant); EXPERIENCE.md:244 requires the destructive action to read destructive → P17. |
| B14 | `checked_at` fetched and discarded | reject | Surfacing the date changes the owner-approved badge copy; the fix edits the frozen spec. Rejected. |
| B15 | Stable badge shows two checkmarks | reject | The AC pins both the ✓-containing string and the check icon; the fix edits the frozen spec. Rejected. |
| B16 | sprint-status/frontmatter bookkeeping mismatch | false | Workflow design: the tracker syncs to `review` in a later step (Story 2.7 precedent B5). Rejected on refutation. |
| B17 | 200 % zoom has no real verification | low | The 720 px viewport is the standard WCAG 1.4.10 proxy and the responsive e2e asserts zero overflow at 900/720/360; a real-browser zoom pass is a human check, disclosed in Implementation Notes; 1024–1200 px internal scroll is the DESIGN.md contract. Rejected. |
| B18 | Superseded wireframe recall copy unrecorded | low-defer | The outdated wireframe/EXPERIENCE copy is a planning artifact; updating it needs owner approval → deferred (D2). |
| B19 | A stuck `processing` document is undeletable | low-defer | Verified: failure cleanup deletes the documents row (`stages.py:1341`), so the wedge needs cleanup's own DB delete to fail — a rare pre-existing API-side condition; the UI faithfully implements the frozen rule. The recovery path is an owner decision → deferred (D1). |
| V1 | Fetched domain labels never observed in a rendered row | gap | Pre-verified regression gap: deleting the label wiring leaves the whole suite green → P11. |
| V2 | The 409 local block is unobserved | gap | Pre-verified: both 409 tests refresh an already-processing row, so the `blocked` fallback is never exercised → grouped with E4 (P4 adds the missing refresh-failure test). |
| V3 | Empty-state action tests are vacuous | gap | Pre-verified: `links[0]`/`.last()` resolve the always-present header link; removing the empty-state link keeps both tests green → P12. |
| V4 | Disabled-delete click suppression untested | gap | Pre-verified: `aria-disabled` is not a native `disabled`; removing the onClick guard keeps all tests green → P13. |
| V5 | Zero-unindexed omission untested | gap | Pre-verified: changing `<= 0` to `< 0` keeps all tests green → P14. |
| V6 | Card rendering below 1024 px only partially observed | gap | Pre-verified: table-scoped assertions only; card metadata and the card's disabled state are unobserved → P15. |
| V7 | Fake fixtures not in newest-first order | low | The client is a pass-through renderer, but the fake backend should serve contract-conforming order and no test asserts rendered order → P16. |
| V8 | Orphaned `ADMIN_PAGES` copy keys | low | Same defect as E7 → grouped (P1). |
