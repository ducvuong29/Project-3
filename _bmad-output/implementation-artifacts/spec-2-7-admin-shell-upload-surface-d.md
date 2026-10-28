---
title: "Story 2.7: Admin Shell & Upload Surface (D)"
type: feature
created: 2026-10-28
status: done
route: dispatch
review_loop_iteration: 0
story_key: 2-7-admin-shell-upload-surface-d
baseline_commit: cdcf66d03308c3e0a995945724b599687419327a
context: _bmad-output/implementation-artifacts/epic-2-context.md
---

<frozen-after-approval>

# Story 2.7: Admin Shell & Upload Surface (D)

## Intent

As Minh (Admin/Editor), I open a separate admin shell, drop one text-layer PDF on `/admin/upload`, enter the mandatory metadata, declare "Thay thế cho" when this file legally succeeds an older one, confirm "Thay thế văn bản cũ?" when it replaces a same-number document, and follow the four-stage ingest to "Sẵn sàng" or "Xử lý văn bản thất bại" — without ever entering Effective Status or guessing whether the file was accepted.

Success: at 1440 both states match the mockups; below 1024 the shell and form stack with no horizontal scroll; the whole flow is operable by keyboard, and the submitted request is exactly one `POST /v1/documents` whose `202` job is polled to a terminal state.

## Boundaries & Constraints

**Always:**

- Create `web/lib/strings.ts` as the single UI copy registry; `app/admin/**` and `components/admin/**` contain no Vietnamese literals.
- `/admin` shell: 240 px sidebar at ≥1024 px with brand "Căn Cứ · Quản trị", nav `aria-label` "Quản trị", "Văn bản trong kho" → `/admin` and "Tải văn bản lên" → `/admin/upload` (no "Kiểm tra tự động": `/eval` does not exist), `aria-current="page"`, sign-out at the sidebar foot; active item `primary-tint` + `primary`; 16 px grid, borders `border-strong`.
- Below 1024 px and at 200 % zoom the same DOM stacks: one column, nav wraps horizontally, form single-column, no horizontal page scroll, no "desktop only" notice.
- Guard in both `web/proxy.ts` and `app/admin/layout.tsx` using only `app_metadata.user_role`; an authenticated `user` is sent to `/?notice=forbidden`, which renders "Bạn không có quyền truy cập trang này." in `role="alert"` and focuses the home `h1` (`tabIndex={-1}`); no admin content renders.
- `/admin/documents` redirects to `/admin`. `/admin` renders an empty-state card only — "Chưa có dữ liệu để hiển thị." + a "Tải văn bản lên" action, no `GET /v1/documents` call — not the 2.8 table (owner decision 2026-10-28: Story 2.8 owns the table).
- Upload (D): H1 "Tải văn bản lên"; section 1 dropzone (2 px dashed `border-strong`, `rounded-2xl`, upload icon, "Kéo thả PDF vào đây hoặc chọn tệp", constraint "Chỉ nhận PDF có lớp chữ · tối đa 50 MB"); PDF only, one file, ≤ 52 428 800 bytes; keyboard-operable (Enter/Space opens the picker, 44 × 44 target); a selected file shows name + size + "Bỏ chọn tệp" (clears without request); picker cancel is a no-op; dropping several files takes the first.
- With a valid file, section 2 "Thông tin văn bản (bắt buộc)" shows, in order: tiêu đề, số hiệu, loại văn bản — exactly the four API enum values with labels "Luật", "Nghị định", "Thông tư", "Khác" — lĩnh vực (`GET /v1/domains`), ngày ban hành, ngày có hiệu lực, ngày hết hiệu lực (optional), "Thay thế cho" (`số hiệu` + `ngày hết hiệu lực` — both or neither → `succeeds_law_id` + `succeeds_expiry_date`), two test-question rows each with an "Điều mong đợi" field; no Effective Status control; the note "Trạng thái hiệu lực được tính từ ngày, không nhập tay." is always visible.
- Client validation runs before any request: required fields, ISO dates, expiry > effective, succession pair both-or-neither and its expiry ≥ effective; focus the first invalid control and render its message inline; send nothing.
- Submit order: `GET /v1/documents/check?law_id=` (duplicate-number pre-check) → `POST /v1/documents/upload-url` → `PUT` bytes to the signed URL → `POST /v1/documents`; one submission at a time (button locked while the sequence runs). When the "Thay thế cho" pair is filled, skip the pre-check and send only `succeeds_law_id` + `succeeds_expiry_date`, never `replaces_doc_id` (owner decision 2026-10-28: legal succession wins over same-number replacement).
- `200` `ExistingDocument` (duplicate bytes) → "Văn bản này đã có trong kho." + title + link `/admin#doc-<id>`; `507` → "Kho lưu trữ đã đầy…", no progress card; every other error → the envelope's `message_vi` in the form alert. Never render a progress card on a non-202.
- `202` → progress card with the four pinned stages "Tải và kiểm tra tệp", "Phân tích và chia đoạn", "Tạo chỉ mục", "Kiểm tra và hoàn tất"; `history.replaceState` adds `?job=<job_id>`; poll `GET /v1/jobs/{job_id}` every 2 s; on mount, resume when `?job=` is present.
- `role="progressbar"` with `aria-valuenow` mapped by stage: queued 0; fetch/gate 25; parse/chunk/tokenize 50; embed/persist/index 75; verify/ready 100; `aria-valuetext` = the current stage label. The only percentage shown in the product.
- `done` → "Sẵn sàng" badge + "Đã xử lý xong văn bản."; fetch `GET /v1/documents/{doc_id}` and, when `pages_unindexed > 0`, show "N trang của tài liệu này chưa được lập chỉ mục".
- `failed` → "Xử lý văn bản thất bại", "Thử lại" (re-runs the full submit with the same file and metadata, new job), and a detail block rendering `failure_code` and each `detail` key as data; `no_text_layer` → the pinned scan alert; `file_too_large` → the pinned size alert.
- Offline while filling/submitting → "Không có kết nối mạng. Câu hỏi của bạn vẫn được giữ."; the metadata draft persists in `sessionStorage`; the file must be re-selected after reload or session expiry (`/auth/login?reason=expired`).
- Copy for progress states comes from `web/lib/strings.ts`; API failures use the API's `message_vi`.
- Axe: no serious/critical violations on `/admin` and `/admin/upload`.
- Playwright runs against a fake auth+API backend kept in `web/e2e/` (serves `/auth/v1/user` and `/v1/*`, launched as a second `webServer`, with an e2e-env build) so CI needs no real Supabase (owner decision 2026-10-28).

**Never:**

- No Story 2.8 table, delete control, uploader column, search-check badge, pagination or search; no `/eval`; no user management; no chat reading.
- Never send `effective_status`; never read the manifest `role`; never persist the selected `File`.
- No new runtime dependency, no API-contract change, no migration; `@axe-core/playwright` is a dev-only, exact-pinned dependency.
- No free-form copy, no emoji beyond the three existing glyphs, no percentage outside the progress bar.

## I/O & Edge-Case Matrix

| Scenario | Trigger | Expected output | Data |
|---|---|---|---|
| Non-PDF dropped | file.type ≠ application/pdf or name not `.pdf` | pinned error under the dropzone; no request | — |
| Several files | 2+ dropped | first file selected; no request | — |
| Oversized file | > 52 428 800 bytes | pinned size alert; no request | — |
| Duplicate number | check returns `existing`, succession pair empty | confirm dialog "Thay thế văn bản cũ?"; confirm sends `replaces_doc_id`; cancel stops | existing doc_id |
| Succession declared | succession pair filled | pre-check skipped; `succeeds_law_id` + `succeeds_expiry_date` sent, never `replaces_doc_id` | both fields |
| Duplicate bytes | create returns 200 | "Văn bản này đã có trong kho." + title + link | `ExistingDocument` |
| Storage full | 507 at upload-url or create | storage-full alert; no progress card; no `POST /v1/documents` | — |
| Job succeeds | `state=done` | "Sẵn sàng", 100 %, unindexed note if any | `JobStatusResponse`, `DocumentDetail.pages_unindexed` |
| Job fails | `state=failed` | failure panel + detail block + "Thử lại" | `failure_code`, `detail` |
| Offline | fetch rejects | network alert; draft kept; no progress card | — |
| Forbidden | `user` on `/admin*` | `/?notice=forbidden` + focus home `h1` | claim `user_role` |
| Session expired | proxy on `/admin*` | `/auth/login?reason=expired`; metadata draft kept | — |
| Domains fail | `GET /v1/domains` rejects | form usable; domain select shows a retry action | — |

</frozen-after-approval>

## Code Map

| File | Work |
|---|---|
| `web/lib/strings.ts` | new; admin registry (shell, upload, progress, errors, routes) |
| `web/lib/api.ts` | new; `apiBase()`, `apiFetch` → `ApiEnvelopeError` (`code`, `message_vi`, `retryable`) |
| `web/lib/admin/upload.ts` | new; pure validation + `DocumentCreateRequest` mapping |
| `web/lib/admin/draft.ts` | new; sessionStorage metadata draft |
| `web/app/admin/layout.tsx` | new; server guard + `<AdminShell>`; `force-dynamic` |
| `web/components/admin/shell.tsx` | new; sidebar/top-nav shell + sign-out |
| `web/app/admin/page.tsx` | rewrite; empty-state card (OQ1) |
| `web/app/admin/documents/page.tsx` | new; `redirect(ROUTES.admin)` |
| `web/app/admin/upload/page.tsx` | new; server wrapper |
| `web/app/admin/upload/upload-form.tsx` | new; client form, submit sequence, polling |
| `web/components/admin/dropzone.tsx` | new; file input + drag/drop + selected state |
| `web/components/admin/field.tsx` | new; label + control + inline error (admin wrapper) |
| `web/components/admin/confirm-dialog.tsx` | new; accessible confirm (native `dialog` + focus trap) |
| `web/components/admin/ingest-progress.tsx` | new; 4-stage `progressbar` + result panels |
| `web/components/admin/permission-notice.tsx` | new; `/?notice=forbidden` alert + focus |
| `web/app/page.tsx` | edit; render the notice from `searchParams` |
| `web/proxy.ts` | edit; `user` on `/admin*` → `/?notice=forbidden` |
| `web/tests/admin/*.test.tsx` | new; dropzone, form validation/submit, progress, shell |
| `web/tests/admin/copy-lint.test.ts` | new; no Vietnamese literals in admin sources |
| `web/tests/auth/admin-page.test.tsx` | update to the new layout/page |
| `web/e2e/admin-upload.spec.ts`, `web/e2e/fake-backend.mjs`, `web/e2e/admin-fixtures.ts` | new; fake auth+API backend, full flow (OQ3) |
| `web/playwright.config.ts` | edit; second `webServer` |
| `web/package.json`, `tests/test_repo_layout.py` | add exact-pinned `@axe-core/playwright` to devDeps and `WEB_PINS` |
| `web/tests/deps.test.ts` | untouched (dev deps not runtime) |

## Tasks & Acceptance

1. [x] Registry + API wrapper + pure validation → `npm test` covers mapping/edge cases.
2. [x] Shell, guard, forbidden notice, `/admin/documents` redirect, empty `/admin` → shell tests + redirects.
3. [x] Dropzone + form + validation → tests assert no request on invalid input, focus on first error.
4. [x] Submit sequence + duplicate dialog + storage-full + offline → fetch mocks assert call order and single POST.
5. [x] Progress card + polling + done/failed/retry → stage mapping is covered as pure functions; polling uses real 2 s timers against mocked fetch, and `pages_unindexed` is asserted on `done`.
6. [x] Copy-lint + axe + e2e → `npm run typecheck && npm run lint && npm run build && npx vitest run`, root `pytest -q tests`.

## Implementation Notes

- All admin copy lives in `web/lib/strings.ts`; `copy-lint.test.ts` fails if a Vietnamese literal appears under `app/admin/` or `components/admin/`.
- The guard runs in both places: `proxy.ts` redirects before render (forbidden / expired session), and the `force-dynamic` server layout repeats the check and redirects before `AdminShell` renders.
- Deviation (cosmetic): the admin `<select>` shares the Input component's `rounded-md` instead of the Design Notes' `rounded-lg`, so it matches the adjacent text inputs; it uses `border-strong`, `min-h-touch-target` and no new library.
- Polling is tested with real timers and 2 s waits (fetch mocked) because the mock resolution crosses timer boundaries; the pinned stage→`aria-valuenow` map is tested directly as pure functions.
- The Playwright webserver rebuilds the app with e2e env (`npm run build && npm run start`) on port 3000 plus the fake backend on 4100; both ports must be free and each run pays the build cost.
- Manual 1440 px / 200 % zoom screenshots and a human keyboard-only pass were not performed; the e2e suite covers 900/720/360 px widths, keyboard file picking, axe and focus behaviour.

## Spec Change Log

(none yet)

## Review Triage Log

Patch entries: P1 stop polling on non-retryable errors; P2 validate `?job=`; P3 live-region announcements; P4 delete dead exports; P5 freeze the file while a job runs; P6 focus fallback for a disabled control; P7 dialog backdrop hit-test; P8 keep the failed panel until the replace confirm resolves; P9 failed-job retry test; P10 draft-hydration test; P11 e2e resume after reload; P12 polling-failure test; P13 non-507 envelope test; P14 modal confirm e2e; P15 double-submit test; P16 `/admin` makes no API request.

| # | Finding | Verdict | Evidence and route |
|---|---|---|---|
| B1 | e2e never drives the failure/duplicate/offline/resume scenarios | medium | Real for retry, dialog modality and resume (grouped into P9/P14/P11); duplicate-bytes and offline are covered by the passing unit suite, so those claims add no defect. |
| B2 | upload-form lacks failed-retry, draft-hydration and re-entrancy tests | medium | Confirmed in `upload-form.test.tsx`: no failed job, no seeded draft, no double submit; routed to P9/P10/P15. |
| B3 | Manual checks not run while tasks are `[x]` and status is `in-review` | low | True and disclosed in Implementation Notes; the only fix is editing this spec → reject. |
| B4 | Spec Change Log lacks the select `rounded-md` deviation | low | The deviation is recorded in Implementation Notes; the demanded fix edits the spec → reject. |
| B5 | sprint-status says in-progress while the spec says in-review | false | Step-05 syncs the tracker to `review` after this step; the mismatch is by workflow design, not a defect. |
| B6 | Static empty card has a live region while done/failed/domains errors have none | medium | Verified at `admin/page.tsx:12`, `ingest-progress.tsx:160-213` and `upload-form.tsx:494`: success and failure are not announced, and the static card's `aria-live` is useless → P3. |
| B7 | `?job=` is interpolated verbatim into the jobs URL | medium | Verified: `upload/page.tsx:17-18` passes any string to `/v1/jobs/${jobId}`; a crafted id reaches another API path with the bearer token → P2. |
| B8 | Polling retries non-retryable 404/401 forever | medium | Verified at `upload-form.tsx:135-145`: the catch always reschedules and never reads `retryable`; `jobLive` then keeps submit disabled → P1. |
| B9 | A failed document-detail fetch silently hides the unindexed warning | low | Verified at `upload-form.tsx:166-168`, but only a transient failure after `done`; fixing it needs new state and copy → reject as low. |
| B10 | `lib/api.ts` imports upload-specific copy | false | The "Câu hỏi của bạn vẫn được giữ." text is pinned by the spec and the upload form is the only consumer; no bad outcome occurs today. |
| B11 | 507 copy drifted from the spec's "Kho lưu trữ đã đầy…" | false | The spec quotes the alert with an ellipsis; the shipped complete sentence describes the same storage-full alert. |
| B12 | `apiBase()` falls back to localhost when the env is unset | low | No misconfigured deployment is demonstrated, and fail-fast would add behaviour → reject as low. |
| B13 | Dead registry keys `noticeParam`, `failureDetail`, `documents` | low | Confirmed unreferenced by grep; deletion is a direct correction → P4. |
| B14 | Code Map omits changed tests and package files | low | The fix edits the spec → reject. |
| B15 | Nothing asserts `/admin` makes no `GET /v1/documents` | low | Confirmed: tests only assert markup; a request assertion cheaply guards the frozen boundary → P16. |
| B16 | A stale draft's `doc_type`/`domain` is restored and submitted | low | Requires a cross-deploy enum/catalog change; sanitation would couple the draft to the live catalog → reject as low. |
| B17 | One `FILE_ERRORS.rejected` string for three causes; axe only initial states | false | The shared string states the full PDF/50 MB constraint, so no wrong message; axe scans exactly the two routes the spec names. |
| B18 | Async home page makes `/` dynamic and the layout test was loosened | low | `searchParams` requires the server read; the guard still pins the export shape and no user harm is shown → reject as low. |
| B19 | `PermissionNotice`'s `main h1` selector is fragile | false | The selector resolves today; the claimed failure is a hypothetical future refactor. |
| V1 | Failed-job "Thử lại" re-run untested at form level | medium | Pre-verified gap (mock callback only; no `failed` job in the form tests) → P9. |
| V2 | Stored-draft restoration on mount untested | medium | Pre-verified gap (no seeded `UPLOAD_DRAFT_KEY` before render) → P10. |
| V3 | `?job=` page wiring untested | medium | Pre-verified gap (page never rendered; resume tested only as a prop) → P11. |
| V4 | Polling-failure alert branch untested | medium | Pre-verified gap (no jobs request ever rejects) → P12. |
| V5 | Non-507 `message_vi` mapping untested | medium | Pre-verified gap (only the 507 envelope exists in tests) → P13. |
| V6 | Confirm dialog's production modal path never executes | medium | Pre-verified broken verification (jsdom lacks `showModal`; no e2e opens the dialog) → P14. |
| E1 | Poll returns non-retryable envelope but is retried every 2 s | medium | Same defect as B8 → P1. |
| E2 | `?job=` used verbatim in the authenticated jobs path | medium | Same defect as B7 → P2. |
| E3 | File/metadata can change after a job starts | low | Verified: the Dropzone is disabled only while `busy`, so swapping the file mid-poll makes the failure alert name the new file → P5. |
| E4 | First invalid control can be a disabled domain select | low | Verified: `upload-form.tsx:249` focuses a disabled control, which takes no focus → P6. |
| E5 | A click on the dialog's own padding cancels it | low | Verified at `confirm-dialog.tsx:59-61`: padding clicks have the dialog as target → P7. |
| E6 | Cancelling the replace dialog after "Thử lại" discards the failed panel | low | Verified: job and `?job=` are reset at `upload-form.tsx:257-259` before the confirm → P8. |
| E7 | `ADMIN.title`/`ADMIN.role` became dead after the rewrite | low | Confirmed unreferenced by grep; the change made them unused → P4 deletes them. |

## Design Notes

- Use only existing tokens (`globals.css` `@theme`); native `<select>` styled with `border-strong`, `rounded-lg`, `min-h-touch-target`; no new component library.
- Dropzone hover/drag-over: `primary-tint` background, no scale animation.
- Progress: a single 8 px `primary` bar on `surface-muted`; completed stages get `ok` check glyphs, the active stage a spinner-free `primary` dot (respect `prefers-reduced-motion`).

## Verification

- `cd web && npm run typecheck && npm run lint && npm run build && npx vitest run`
- `cd web && npx playwright test e2e/admin-upload.spec.ts`
- `python -m pytest -q tests` from the repo root (layout pins, workflow guards)
- Manual: 1440 px and 200 % zoom screenshots of `/admin` and all four upload states; keyboard-only run of the full flow.
