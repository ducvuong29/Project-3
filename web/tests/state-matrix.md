# State matrix

One row per State Patterns row of EXPERIENCE.md (exact state names). `web/tests/state-matrix.test.ts` fails when a state is missing or duplicated, when Injection or Check is empty, or when a cited `path :: test name` does not exist (paths are relative to `web/`; several citations are separated by `<br>`).

| State | Scope | Injection | Check |
|---|---|---|---|
| Cold load — signed in | in | history list request left pending while the shell renders | tests/citizen/history.test.tsx :: shows loading, then the invitation to start the first conversation |
| Cold load — guest | in | render the guest shell with a mocked domains fetch | tests/citizen/home.test.tsx :: renders the shell content and the backend data date |
| New conversation / empty A | in | render the signed-in shell with no turns | tests/citizen/signed-in.test.tsx :: renders the textarea, notices, avatar and the guest empty state |
| Waiting for an answer | in | mocked SSE stream held open between status events | tests/citizen/ask.test.tsx :: sends the trimmed question once the stream opens and runs both phases<br>tests/citizen/ask.test.tsx :: re-announces busy on every press, including with an empty composer |
| Grounded answer | in | AnswerData fixture, variant fully | tests/citizen/answer-card.test.tsx :: renders a fully grounded answer with chips, status line and footer |
| Partial answer | in | AnswerData fixture, variant partial with a gap | tests/citizen/answer-card.test.tsx :: renders partial with interpretation, titled dashed gap-block and notes |
| Refused answer | in | AnswerData fixture, variant refused | tests/citizen/answer-card.test.tsx :: renders refused with an untitled gap-block, collapsed disclosure and no alert |
| Analysis error | in | mocked SSE error terminal | tests/citizen/ask.test.tsx :: renders an error terminal as the failure turn with a cause line, not backend text |
| Offline | in | fetch rejected with a network error | tests/citizen/ask.test.tsx :: shows the offline status before the response opens |
| Session expired | in | login page rendered with reason=expired and a held draft | tests/auth/login.test.tsx :: expired with a draft: banner focused, preview shown, draft unchanged |
| Permission denied — `user` hits D/E/F | in | home page rendered with notice=forbidden | tests/page.test.tsx :: notice=forbidden renders the alert and focuses the h1 |
| History empty | in | G6 history-section with an empty list response (also the rail, story 3.15) | tests/account/account.test.tsx :: empty history: empty state and no delete-all<br>tests/citizen/history.test.tsx :: shows loading, then the invitation to start the first conversation |
| History loading / error | in | G6 history-section with a pending, then rejected, list request | tests/account/account.test.tsx :: loading: busy skeleton with hidden text, then the list<br>tests/account/account.test.tsx :: load failure then retry<br>tests/citizen/history.test.tsx :: shows an error with a retry that reloads the list |
| Opening an old conversation | in | stored messages answered by a stubbed API, from a rail click and from the URL | tests/citizen/history.test.tsx :: shows a loading state, then the stored turns, and keeps one h1<br>tests/citizen/history.test.tsx :: opens another conversation from stored messages without asking, and updates the URL<br>tests/citizen/history.test.tsx :: follows the browser back button to the earlier conversation |
| Source not selected | in | answer with a citation at 1300px, nothing chosen: no source column exists (on demand, story 3.15) | tests/citizen/source-breakpoints.test.tsx :: is absent until a citation is chosen, then closes back to full width |
| Source loading | in | article fetch left pending | tests/citizen/source-viewer.test.tsx :: shows the citation heading and an aria-busy panel while loading |
| Source load error | in | article fetch rejected | tests/citizen/source-viewer.test.tsx :: shows an error with a retry that refetches |
| Source deleted (404) | in | article fetch answered 404 | tests/citizen/source-viewer.test.tsx :: shows the deleted note and stored citation header without a PDF action |
| Source expired | in | article payload with a past expiry_date | tests/citizen/source-viewer.test.tsx :: shows a neutral expired badge and keeps the PDF action |
| Citation not found in current answer | in | claim fixture whose citation has an empty chunk_id | tests/citizen/answer-card.test.tsx :: renders a citation without a chunk_id as plain text and logs a contract error |
| Upload idle / selected | in | dropzone with a chosen file | tests/admin/dropzone.test.tsx :: shows the selected file with its size and a 44px clear control |
| Upload rejected — scanned PDF | in | failed job with failure_code no_text_layer | tests/admin/progress.test.tsx :: failed renders the code, each detail key and a working retry |
| Upload rejected — size/type | in | non-PDF file chosen in the upload form | tests/admin/upload-form.test.tsx :: rejects a non-PDF under the dropzone before any request |
| Upload rejected — duplicate | in | create response flagged as duplicate bytes | tests/admin/upload-form.test.tsx :: a 200 duplicate-bytes response shows the title and the document link |
| Upload validation | in | submit with required metadata empty | tests/admin/upload-form.test.tsx :: sends nothing, renders inline errors and focuses the first invalid field |
| Ingest processing | in | job status in an active stage | tests/admin/progress.test.tsx :: renders the four pinned stages and the mapped progressbar |
| Ingest failed | in | job status failed | tests/admin/progress.test.tsx :: failed renders the code, each detail key and a working retry |
| Ingest ready | in | job status done | tests/admin/progress.test.tsx :: done shows Sẵn sàng, the completion note and the unindexed pages |
| Per-document search check stable / warning | in | documents list rows with stable and warn search checks | tests/admin/documents.test.tsx :: renders effective, processing and search-check badges from server data |
| Documents loading / error | in | documents list request pending, then rejected | tests/admin/documents.test.tsx :: shows a busy skeleton and the hidden loading text while in flight<br>tests/admin/documents.test.tsx :: pins the list error, then retries on demand |
| Documents empty | in | documents list response with no rows | tests/admin/documents.test.tsx :: shows the empty state with an upload action |
| Eval empty / loading / error | out: eval surface F moves to Epic 4 | n/a | n/a |
| Auth idle / submitting | in | register form submitted with a pending signUp | tests/auth/register.test.tsx :: Pending: spinner, aria-disabled, second click makes no second call |
| Auth errors | in | mocked Supabase auth errors | tests/auth/login.test.tsx :: wrong credentials: identical DOM for known and unknown emails, focus Email<br>tests/auth/login.test.tsx :: bad link: expired alert with resend focused; resend uses the typed email |
| Resend throttled | in | fake timers advanced through the 60 s window | tests/auth/verify-email.test.tsx :: milestones at 30 s, 50 s and 60 s |
| Forgot-password sent | in | resetPasswordForEmail resolved | tests/auth/forgot-password.test.tsx :: sent: one call with the normalized email and redirectTo, sent status, focus stays |
| Reset link expired | in | login page rendered with error=reset_link | tests/auth/login.test.tsx :: bad reset link: alert with the 'Gửi link mới' link to G4, link focused |
| Delete one conversation | in | G6 history-section row delete confirmed (also the rail, story 3.15) | tests/account/account.test.tsx :: delete one: DELETE by id removes only that row<br>tests/citizen/history.test.tsx :: deletes through the menu and confirm, and leaves the deleted open conversation |
| Focus, reduced motion, long content | in | keyboard Tab walk, emulated reduced motion, a routed long article title and a long question, and history back against the fake backend | e2e/citizen-a11y.spec.ts :: skip link is the first stop and moves focus to main<br>e2e/citizen-a11y.spec.ts :: tab order runs skip link, rail, header, conversation, composer field, filters, send, source<br>e2e/citizen-a11y.spec.ts :: every keyboard stop matches :focus-visible (no outline ring, owner decision 2026-12-20)<br>e2e/citizen-a11y.spec.ts :: reduced motion leaves no infinite animation and no transition over 200ms<br>e2e/citizen-a11y.spec.ts :: a long document name and a long question do not scroll or clip at 320px<br>e2e/citizen-a11y.spec.ts :: back closes the source sheet first and focus returns to the chip |
