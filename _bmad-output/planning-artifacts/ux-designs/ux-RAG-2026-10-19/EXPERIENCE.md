---
name: Vietnamese Legal RAG with Trust Labels
description: "Behavioral spine for a Vietnamese legal Q&A product: trust labels, refusal language, data freshness and state coverage; behavioral delta over shadcn/ui."
status: final
created: 2026-10-19
updated: 2026-11-21
sources:
  - _bmad-output/planning-artifacts/prds/prd-RAG-2026-10-14/prd.md
  - _bmad-output/planning-artifacts/prds/prd-RAG-2026-10-14/addendum.md
  - _bmad-output/planning-artifacts/architecture/architecture-RAG-2026-10-16/ARCHITECTURE-SPINE.md
  - _bmad-output/forge/vn-legal-rag-trust/forged-idea.md
  - _bmad-output/planning-artifacts/project-compass.md
  - _bmad-output/planning-artifacts/ux-designs/ux-RAG-2026-10-19/.memlog.md
---

# Căn Cứ — Experience Spine

The experience is a calm legal reference that shows its work. It answers in Vietnamese, labels every answer by how well it is grounded, surfaces the exact provisions behind each claim, and refuses without guessing when the corpus has nothing. This file records only the behavioral delta over shadcn/ui and the sources above; `DESIGN.md` owns the visual layer. When the two spines disagree, the visual layer follows DESIGN.md and the behavioral layer follows EXPERIENCE.md; each document wins in its own domain.

## Foundation

Stack, deployment and service boundaries are fixed by `ARCHITECTURE-SPINE.md` (see `sources`); this spine records only behavior. The backend owns retrieval, generation, citation resolution, labels, citations, gap statements and version notes. The grounding check runs offline only and never changes what the UI shows (sprint change 2026-11-21, `sprint-change-proposal-2026-11-21.md`).

- **The backend owns content; the UI renders it.** The web app never rewrites, reorders, summarizes, hides, or "improves" an answer, a claim, a trust label, a citation, a gap statement or a version note (AD-2, FR-32). Answer text is released to the UI only after generation, deterministic citation resolution and composition; every shown claim carries a citation that resolved, and no claim carries a per-claim trust badge (only its clickable citation chip). The grounding check is not on this path.
- **The UI owns chrome and operational copy.** Loading steps, auth errors, empty states, confirmations and navigation labels are UI-owned, but they follow the locked language contract below.
- **Vocabulary maps to the PRD.** The PRD's **Answer Status** (Fully grounded / Partially grounded / Refused) is rendered as the **trust label** header; its visible Vietnamese rendering is the label plus supporting sentence. A **Gap Statement** renders in the neutral dashed `gap-block`; a **Version Note** is its own component. Canonical-term mapping: **Trust Summary** → `trust-label`; **Question Part** → `interpretation-box` items / `parts` events; **Grounded Claim** → claim rows; **Searchable Documents** → `corpus-disclosure` items. UI names are not new domain terms.
- **Streaming is progress, not prose.** The client consumes `meta`, `status`, `parts`, `retrieved`, `claim`, `gap`, `final`, `debug`, `error`. `status` carries codes only: `split`, `retrieve`, `rerank`, `generate`, `check`. The UI maps them to two visible phases: **"Đang tra cứu"** then **"Đang soạn câu trả lời"**. No claim or gap is rendered before the second phase completes.
- **Auth is mandatory to ask.** Supabase Auth email + password. `profiles.role` is `user` (self-sign-up), `editor` or `admin` (granted). After sign-in, `user` lands on the Q&A screen; `editor`/`admin` land on `/admin`. `[ASSUMPTION]` The architecture names `/`, `/admin` and `/eval`; the remaining route paths are proposed in the IA table.
- **The server is the source of truth for conversations.** Supabase tables `conversations` and `messages`, scoped by `user_id`. Postgres RLS has per-user policies (`auth.uid() = user_id`) for the `authenticated` role; the service-role API mediates all other access. Each message stores its label, citations and `corpus_as_of`. The client stores no conversation history locally; it may keep a question draft across an auth redirect. `[ASSUMPTION]` The draft is held in `sessionStorage` and cleared after a successful send.
- **One answer slot per question.** A conversation is created when its first question is sent successfully; its title is the first question truncated for the rail. `[ASSUMPTION]` Title truncation is 80 characters with an ellipsis. Inside the conversation the same question is the page `<h1>`, shown in the slim top bar (single line, ellipsis, `title` attribute with the full text; no second title above the thread; full text also in the first bubble) and the tab title **"<câu hỏi> · Căn Cứ"** (owner 2026-12-04).
- **Sources are addressable.** A citation chip carries the `chunk_id`; the source viewer fetches `GET /articles/:chunk_id`. A 404 for a deleted document shows **"Tài liệu đã bị xóa"** and no PDF action.
- **The answer API error codes are operational, not trust labels.** `grounding_unavailable` (not reachable in `prod` since 2026-11-21: no checker is on the answer path), `generation_failed`, `corpus_mismatch` and `internal` all produce the same visible failure state — **"Chưa trả lời được, thử lại"** — never ❌. `[ASSUMPTION]` Each may add one neutral cause line, listed under State Patterns.
- **No offline answers, no PWA.** The product never serves cached legal answers. Offline is a failure state with the draft preserved.
- **Admin is designed for desktop and reflows below 1024px.** Citizen Q&A is first-class on both web and mobile (memlog). Below 1024px the admin sidebar collapses, the upload form stacks single-column and the document table becomes stacked cards; there is no "unavailable" notice. This is the canonical admin-reflow statement; other sections reference it.

## Information Architecture

**Composition reference:** the full list of imports, mockups, text wireframes and React reference code lives in `DESIGN.md`'s preamble. `imports/Desktop.html` shows the Q&A + source pair only; its two-column arrangement is not the desktop column count.

| ID | Surface | Route | Access | Job | Visual reference |
|---|---|---|---|---|---|
| **A** | Hỏi đáp — conversation | `/` | Signed-in `user`, `editor`, `admin`; guests see the public variant | Ask a question, read the labeled answer, ask a follow-up in the same conversation | `Main.html`, `Desktop.html` |
| **B** | Thẻ câu trả lời — ✅ / ⚠️ / ❌ + Version Note | state of A | Signed-in | Render one grounded answer with its label, claims, citations, exception or gap | `AnswerFull.html`, `AnswerPartial.html`, `AnswerRefused.html` |
| **C** | Panel / bottom sheet nguồn | overlay on A; desktop right column | Signed-in | Read the cited article, the highlighted clause, effective status and the original PDF | `SourceSheet.html`, `Desktop.html` |
| **D** | Admin — Tải văn bản lên | `/admin/upload` | `editor`, `admin` | Upload a text-layer PDF with mandatory metadata and an optional test question | `AdminUpload.html` |
| **E** | Admin — Văn bản trong kho | `/admin` | `editor`, `admin` | Browse the corpus, watch ingest status, see per-document search-check badges, delete a document | `AdminDocs.html` |
| **F** | Trang kết quả đánh giá — optional | `/eval` | `editor`, `admin`; optional | Read-only evaluation runs and metrics | `AdminDocs.html` search-check badge detail |
| **H** | Lịch sử trò chuyện | rail/drawer on A; no separate route; the open conversation is `/?c=<id>` | Signed-in | Resume or delete conversations; show label and corpus date per item | none — modeled from memlog |
| **G1** | Đăng ký | `/auth/register` | Public | Create an email + password account | none |
| **G2** | Kiểm tra email | `/auth/verify-email` | Public | Explain confirmation and resend the link | none |
| **G3** | Đăng nhập | `/auth/login` | Public | Sign in and return to the intended question | none |
| **G4** | Quên mật khẩu | `/auth/forgot-password` | Public | Request a reset link without revealing whether the email exists | none |
| **G5** | Đặt mật khẩu mới | `/auth/reset-password` | Public (valid link) | Set a new password | none |
| **G6** | Tài khoản | `/account` | Signed-in | Change password, sign out or delete history | none |

`[ASSUMPTION]` The auth routes above are proposed; the memlog names the screens but not their URLs. E is `/admin` (the architecture's name); `/admin/documents` redirects to `/admin` so old links keep working.

```mermaid
flowchart TD
  GH["Guest home<br/>brand · data date · sample questions · label legend"]
  AUTH{"G1–G5 auth<br/>email + password"}
  ASK["A · Hỏi đáp"]
  ANS["B · Answer card<br/>✅ / ⚠️ / ❌ + Version Note"]
  SRC["C · Source viewer<br/>panel or bottom sheet"]
  HIST["H · Lịch sử<br/>rail or drawer"]
  ACC["G6 · Tài khoản"]
  ADM["E · Văn bản trong kho"]
  UPL["D · Tải văn bản lên"]
  EVAL["F · Kết quả đánh giá<br/>optional"]

  GH -->|"tap a sample or the composer"| AUTH
  AUTH -->|"success · user"| ASK
  AUTH -->|"success · editor/admin"| ADM
  AUTH -->|"failure · stay and retry"| AUTH
  AUTH -->|"return to the exact question, prefilled"| ASK
  ASK -->|"send"| ANS
  ANS -->|"tap a citation chip"| SRC
  ASK <-->|"open / new conversation"| HIST
  HIST -->|"open an old answer"| ANS
  ASK -->|"account menu"| ACC
  ACC -->|"sign out"| GH
  ADM --> UPL
  ADM -.->|"optional"| EVAL
```

Navigation rules:

- **Guest home is the public face of A.** It shows the brand, the tagline, the data-freshness line, the heading **"Bạn muốn tra cứu điều gì?"**, the four sample questions, the label legend and, above the composer input, the domain filter (the same compact row as signed in, so the filter has one place on every audience). There is no history rail and no account menu; the top bar carries a **"Đăng nhập"** link. The guest composer is the real textarea, not a fake field and not a login button: the user writes the question first, and auth is deferred to the moment of sending (the ChatGPT/Claude pattern). Pressing send (or Enter) while signed out writes `{question, domain, returnTo}` to `sessionStorage` and goes to G3; the question is never sent before sign-in. After success the user returns to the same screen, sees the question prefilled and focused, and sends it themselves — no auto-send. Tapping a sample only prefills and focuses the composer; sending it takes the same deferred-auth path, so the user can edit it first.
- **Auth return-to is lossless.** The intended question (or empty composer focus) and the selected domain survive the auth round trip. A failed sign-in keeps the intended question. An expired session during typing keeps the draft and returns to G3. After auth with a held question, focus moves to the composer with the caret at the end and the prefilled text is scrolled into view; with no question, focus lands on the surface's `<h1>`. `editor`/`admin` landing on E get focus on the E `<h1>`.
- **A conversation is the unit of history.** A follow-up stays in the same conversation; **"Cuộc trò chuyện mới"** starts a new one. Opening an old conversation loads its stored messages and never re-runs a query. The open conversation is reflected in the URL as `/?c=<id>` on the same route (a new one clears it), so reload and Back/Forward reopen it; an unknown or deleted id shows the not-found notice instead of a thread. Asking in an opened conversation appends to it.
- **Overlays close before navigation.** On mobile, browser/hardware back closes the source sheet, history drawer or dialog first; a second back navigates. `[ASSUMPTION]`
- **Admin and citizen are separate shells.** The admin sidebar has **"Văn bản trong kho"**, **"Tải văn bản lên"** and, if F ships, **"Kiểm tra tự động"**. It never links to user conversations. There is no admin chat-reading screen.
- **Editor and admin have identical rights** (architecture spine). Role changes are not a product screen in Project 3: the admin grants roles in the Supabase dashboard (owner decision 2026-10-19). No user-management surface exists in A–H.
- **PRD UJ-3 (operator evaluation harness)** has no product journey; F is an optional read-only admin view and the harness itself is scripts (see Key Flows).

## Trust and Refusal Language

This is the product's core contract. The backend supplies the label, the supporting sentence, the claims, the citations and the gap text; the UI renders them verbatim and never softens or strengthens them.

| Label | Glyph | Exact label | Supporting sentence source | Surface |
|---|---|---|---|---|
| Grounded | circle-check | **"Đủ căn cứ"** | Backend: for example **"Mỗi ý dưới đây kèm điều luật được trích để bạn tự đối chiếu."**, followed by the scope note **"✅ nghĩa là tìm thấy văn bản được trích dẫn; không bảo đảm kết luận pháp lý đúng cho trường hợp của bạn"** (exact wording for UX; added 2026-11-21) | `ok-tint` / `ok` |
| Partial | half-filled circle | **"Một phần"** | Backend: for example **"Có căn cứ về tiền nuôi con. Chưa tìm thấy quy định về án phí."** | `warn-tint` / `warn` |
| Refused | circle-slash | **"Không đủ căn cứ"** | Backend: a scoped not-found sentence using the locked refusal sentence | `refuse-tint` / `refuse` |

Rules:

- **The label is always icon + text.** Never color alone, never a bare dot, never an emoji standing in for text. The glyph is decorative to assistive tech (`aria-hidden="true" focusable="false"`); the visible label text is an `<h2>` in the answer card and is the accessible name. Legend and help rows hide their glyphs the same way.
- **Only three labels exist.** No "trung bình", "khá", "cao", "72%", "độ tin cậy", star ratings or score bars. There is no numeric confidence anywhere in the answer UI.
- **"Đủ căn cứ" means every claim is backed by a cited provision,** not that the answer is legally correct for the user's situation (FR-22). The one-tap explanation must say this. `[ASSUMPTION]` Proposed help copy: **"Đủ căn cứ nghĩa là mọi ý trong câu trả lời đều có điều luật được trích làm căn cứ. Nhãn này không có nghĩa là câu trả lời đúng cho mọi trường hợp của bạn."**
- **The label explanation is one tap away.** The top-bar "?" control and the guest legend open the same explanation dialog with the full dialog contract (`role="dialog"`, `aria-modal="true"`, `aria-labelledby`, focus trapped, initial focus on the dialog heading or close button, Esc/scrim/close, return focus to the trigger). It lists the three labels with the explanations used in the mockups:
  - **"Đủ căn cứ — mọi ý đều có trong điều luật được trích."**
  - **"Một phần — có phần chưa tìm thấy căn cứ, được nêu rõ."**
  - **"Không đủ căn cứ — hệ thống không đoán, chỉ gợi ý nên hỏi ở đâu."**
- **A partial answer uses "Một phần", not "Trả lời được một phần".** `imports/AnswerPartial.html` and `imports/Desktop.html` use the longer header; the legend and PRD use **"Một phần"**. The canonical label is the shorter one; the longer phrase, if used at all, belongs in the supporting sentence, not the label. (Conflict resolved in favor of the canonical label vocabulary.)
- **A gap block is neutral, dashed and never red.** Heading **"Chưa tìm thấy căn cứ"**, search-minus icon, `surface-muted` fill, 1.5px dashed `gap-border`. Body must contain the locked refusal sentence, optionally scoped: **"Không tìm thấy quy định trong các văn bản đã tra cứu về án phí ly hôn. Hệ thống không đưa ra con số khi không có căn cứ."** Then **"Nên hỏi:"** and the suggested place. The block never contains a ❌ glyph; the ❌ glyph belongs only to the refused label header.
- **A refused answer is not an error.** It is a successful, grounded outcome: the corpus was searched and nothing supported an answer. It uses the neutral refusal surface, shows what was searched, suggests where to ask, and never shows a number.
  - Header supporting sentence: **"Không tìm thấy quy định trong các văn bản đã tra cứu về thuế, phí khi chuyển nhượng đất."** `[ASSUMPTION]` The mockup's **"Các văn bản hiện có không quy định về thuế, phí khi chuyển nhượng đất."** is normalized to the scoped locked sentence.
  - Body: **"Không tìm thấy quy định trong các văn bản đã tra cứu, nên hệ thống không đưa ra câu trả lời hay con số nào cho câu hỏi này."**
  - Suggestions: **"Bạn nên hỏi"** followed by **"Chi cục thuế hoặc văn phòng đăng ký đất đai nơi có đất"** and **"Luật sư hoặc công chứng viên khi làm hợp đồng chuyển nhượng"**.
  - Disclosure: **"Hệ thống đã tra những văn bản nào?"** opens a list of searched documents; each row is a document title plus a short scope note. `[ASSUMPTION]` The scope note is backend-supplied; the UI does not summarize.
- **An error is not a refusal.** Network failure, timeout or LLM failure produce the neutral inline failure turn **"Chưa trả lời được, thử lại"** with a retry button (a failed grounding check can occur only in evaluation runs, never in `prod`). It never shows ❌ and never shows uncited content. The failed turn is saved in history and remains retryable.
- **Numbers need grounds.** Every money amount, deadline, or numeric threshold in an answer sits next to a citation chip, or inside a gap block that explicitly gives no number. The UI never computes, rounds or adds a number.
- **The word "Chính xác" does not appear in product copy.** Verbatim statute text is exempt.
- **Citations are visible, not footnotes.** Each claim carries one or more chips in the claim's own paragraph. The chip text is supplied by the backend in the form **"Điều 81 · Luật HNGĐ 2014"**; when a clause matters it may read **"Điều 81 k2 · Luật HNGĐ 2014"**. `[ASSUMPTION]` Clause notation is backend-formatted; the UI does not build citation strings.
- **No fear, no urgency.** No red alert styling, no "khẩn cấp", no countdowns, no "câu trả lời này có thể sai" banner. Calm disclosure is the trust device.

## Voice and Tone

The product speaks Vietnamese, in the second person, at a kitchen-table volume. It is direct about what it knows and quiet about what it does not. It never performs empathy, never celebrates, never sells, and never sounds like a chatbot.

**Voice rules**

- Address the reader as **"bạn"**. Never "quý khách", "người dùng" or "bạn thân mến".
- Use short declarative sentences. One idea per sentence. No exclamation marks.
- Prefer **"căn cứ"**, **"điều luật được trích"**, **"văn bản đã tra cứu"**. Avoid "bằng chứng", "nguồn tham khảo", "AI", "mô hình".
- Never say **"Chính xác"**, **"chắc chắn"**, **"đáng tin cậy"** or any synonym of certainty about an answer. The only positive label is **"Đủ căn cứ"**.
- Never say **"luật không quy định"**, **"không có luật"**, **"pháp luật không quy định"** or any closed-world variant. The only absence sentence is **"Không tìm thấy quy định trong các văn bản đã tra cứu"**.
- Never give a money amount, a deadline, or a numeric legal threshold without a cited provision next to it. If there is no ground, say so and give no number.
- Use Vietnamese date format `dd/mm/yyyy` and Vietnamese number grouping (`1.000.000 đồng`).
- All product copy is Vietnamese, admin included. The only Latin-script exceptions are loanwords such as "Email" and "PDF", plus document numbers and URLs.
- Verbatim law may contain the word "chính xác"; that is the law speaking, not a product claim. Never edit the quote to remove it.
- No emoji decoration. The three trust glyphs are semantic icons, not decoration and not a mood.

| Do | Don't |
|---|---|
| "Hỏi bằng lời của bạn. Mỗi ý trả lời đều kèm điều luật để bạn tự kiểm tra." | "Vui lòng nhập truy vấn để hệ thống AI phân tích." |
| "Một phần — có phần chưa tìm thấy căn cứ, được nêu rõ." | "Độ tin cậy: 72%." |
| "Không tìm thấy quy định trong các văn bản đã tra cứu." | "Luật không quy định vấn đề này." |
| "Hệ thống không đưa ra con số khi không có căn cứ." | "Án phí khoảng 3 triệu đồng." |
| "Nên hỏi: bộ phận tiếp nhận đơn của Tòa án nơi bạn nộp đơn." | "Bạn nên tự tìm luật sư." |
| "Dữ liệu pháp luật cập nhật đến 01/10/2026." | "Dữ liệu mới nhất, cập nhật liên tục." |
| "Lịch sử của bạn chỉ bạn xem được. Bạn có thể xóa bất cứ lúc nào." | "Chúng tôi có thể xem lịch sử để cải thiện dịch vụ." |
| "Chưa trả lời được, thử lại." | "Đã xảy ra lỗi không xác định. Mã lỗi 500." |

**String registry**

One canonical list of product strings. Other sections reference rows here instead of restating copy.

| Context | Exact string | Placement |
|---|---|---|
| Brand tagline | **"Hỏi luật, biết rõ phần nào có căn cứ"** | Top of the history rail (signed in, ≥1024px) or the header (guest, below 1024px); guest home |
| Trust label — grounded | **"Đủ căn cứ"** | Answer-card trust header; legend; label-help dialog |
| Trust label — partial | **"Một phần"** | Answer-card trust header; legend; label-help dialog |
| Trust label — refused | **"Không đủ căn cứ"** | Answer-card trust header; legend; label-help dialog |
| Refusal sentence | **"Không tìm thấy quy định trong các văn bản đã tra cứu"** | Gap-block body; refused supporting sentence (optionally scoped); refused status line |
| Full disclaimer | **"Thông tin pháp luật, không phải tư vấn pháp lý."** | Composer disclaimer; answer-card footer |
| Extended answer disclaimer | **"Thông tin pháp luật, không phải tư vấn pháp lý. Tình huống cụ thể có thể có ngoại lệ khác — nên hỏi luật sư trước khi quyết định."** | Answer-card footer when an exception or Version Note applies |
| Analysis error | **"Chưa trả lời được, thử lại"** | Inline failure turn heading |
| Privacy line | **"Lịch sử của bạn chỉ bạn xem được. Bạn có thể xóa bất cứ lúc nào."** | Foot of the history drawer/rail; account history section |
| In-force badge | **"Còn hiệu lực"** | Source-viewer metadata; in-force document rows |
| Expired badge | **"Hết hiệu lực"** | Citation chip (compact); source-viewer metadata; admin document rows |
| Not-yet-in-force badge | **"Chưa có hiệu lực"** | Source viewer; admin document rows |
| Processing badge | **"Đang xử lý…"** | Processing column, D and E |
| Ready badge | **"Sẵn sàng"** | Processing column, D and E |
| Failed badge | **"Xử lý lỗi"** | Processing column, D and E; operational only |
| Global data date | **"Dữ liệu pháp luật cập nhật đến 01/10/2026"** | Top bar of the guest home and the signed-in home |
| Compact data date | **"Dữ liệu đến 01/10/2026"** | Compact mobile answer header |
| Old-answer date line | **"Trả lời ngày … · dữ liệu đến …"** | In the footer of every answer card loaded from history, above the disclaimer line, with the answer's own date (dd/mm/yyyy, Asia/Ho_Chi_Minh) and its stored `corpus_as_of` (the date part is omitted when none was stored). Answers produced in the current session carry no such line |
| Re-ask action | **"Hỏi lại với dữ liệu mới"** | In the same card footer, beside the date and disclaimer lines (wraps below them at narrow widths; 44px target, outlined), only when the answer's `corpus_as_of` is older than the current corpus build date (the top-bar data date). Starts a new turn with the same question in the current conversation and all domains; the old answer stays |
| Version Note title | **"Câu trả lời dựa trên văn bản đã hết hiệu lực"** `[ASSUMPTION]` | Inside the answer card, above the body |
| Version Note body | **"Văn bản [tên văn bản] hết hiệu lực từ [ngày]. Văn bản hiện hành là [tên văn bản]."** `[ASSUMPTION]` | Version Note body; fact values come from the backend |
| Version Note action | **"Hỏi lại với luật hiện hành"** `[ASSUMPTION]` | Outlined button inside the Version Note |
| Source metadata | **"Số hiệu 52/2014/QH13 · Hiệu lực từ 01/01/2015"** | Source-viewer header |
| PDF action | **"Mở PDF gốc tại trang của điều này"** | Source-viewer footer |
| Sample question 1 | **"Ly hôn thì con 5 tuổi ở với ai?"** | Guest home; empty signed-in state |
| Sample question 2 | **"Nhà mua trước khi cưới có phải chia khi ly hôn không?"** | Guest home; empty signed-in state |
| Sample question 3 | **"Cho bạn vay tiền không có giấy tờ thì có đòi được không?"** | Guest home; empty signed-in state |
| Sample question 4 | **"Bố mất không để lại di chúc thì tài sản chia thế nào?"** | Guest home; empty signed-in state |
| Destructive confirmation | **"Không thể hoàn tác"** | `confirm-dialog` body; every destructive action |
| First-question data notice | **"Câu hỏi được xử lý qua một số dịch vụ bên thứ ba ngoài Việt Nam và được lưu lại để đánh giá chất lượng. Đừng nhập thông tin cá nhân của người khác."** | Under the composer input on A while the conversation is empty (before the first question), and always inside the label-help dialog; never a blocking modal |

The first-question data notice is required by FR-23a. Owner decision 2026-10-19: inline, never a blocking modal. Owner decision 2026-12-04 narrows "persistent": it is shown under the composer input only on an empty conversation, so the composer stays one disclaimer line tall on every later turn; its full text is always available in the label-help dialog. It is informational, not a consent gate.

## Data Freshness and Version Notes

Every answer carries the corpus date it was grounded in, and every old answer carries its own date forever. Exact copy and placement live in the Voice and Tone string registry; this section owns the temporal rules.

Rules:

- **The header date is the current corpus build date; the answer date is the stored `corpus_as_of`.** Never substitute today's date into an old answer. If the two differ, show both with the old-answer date line.
- **A Version Note appears when the answer relies on a document that is no longer in force, or when the user explicitly asks under old law.** The backend decides; the UI renders. It states the expiry date and the successor when one exists. If no successor exists, say only the expiry fact; do not invent a successor. `[ASSUMPTION]` In that case the body ends after the expiry sentence.
- **An expired citation is still openable.** The chip and source page show the expired badge; the article text remains readable with its historical metadata.
- **Old answers never auto-refresh.** Opening a conversation does not re-run retrieval or generation. The re-ask action sends the same question as a new turn in the same conversation, keeps the old answer in place as history, and grounds the new answer in the current corpus. `[ASSUMPTION]` The old answer is not replaced.
- **The user is never told an answer is "current" or "updated" unless the answer's own `corpus_as_of` matches the header.** No "mới nhất" claims.
- **Date semantics:** `dd/mm/yyyy` everywhere in the UI; `question_date` remains the legal effective-date reference, while `corpus_as_of` describes the data snapshot. They are different concepts and may differ. `[ASSUMPTION]` `question_date` is not displayed unless an answer or Version Note explicitly references it.
- **The demo/eval dates are different artifacts.** The memlog and mockups display the corpus date **01/10/2026**; PRD FR-39's **01/06/2025** is the evaluation reference date. This spine treats 01/10/2026 as the UI data date and keeps 01/06/2025 for evaluation. See Open Questions.

## Component Patterns

Every visual component in `DESIGN.md` has a behavioral row here. Base components are shadcn/ui unless marked custom.

| Component | shadcn base | Use | Behavioral rules |
|---|---|---|---|
| **page-header** | custom header | Global chrome on A, guest home and account | A slim top bar, one row, never taller than the 44px controls plus padding.<br>Signed in, ≥1024px: data date, "?" help and the account avatar; the brand and tagline live at the top of the history rail instead. Below 1024px, and for guests: ☰ history (signed in), brand + tagline, data date, "?" help, avatar. Guests see a 44px **"Đăng nhập"** link to G3 in place of the avatar; it is the always-visible escape hatch, while the deferred-auth gate at send stays the primary path.<br>The ☰ opens the history drawer; the avatar opens a 44×44 menu trigger with **"Tài khoản"** and **"Đăng xuất"**. The "?" opens the label explanation.<br>The bar is not sticky; `--header-h` is still measured so the sticky source column stops above the viewport bottom. Admin uses its own sidebar shell, not this header. |
| **domain-filter** | `ToggleGroup` single | A and guest home, inside the composer | A compact row directly above the composer input (it scopes the next question, like a model or tool picker). Wrapped in `role="group"` with `aria-label="Lĩnh vực pháp luật"`; the **"Lĩnh vực"** caption precedes the chips from 768px and is visually hidden below (the group name remains). Default **"Tất cả"**. Options: **"Dân sự – Gia đình"**, **"Lao động"**, **"Hình sự"**, **"Cư trú"**.<br>Selection applies to the next question; it never re-runs or filters an answer already on screen. Changing it mid-conversation keeps the current answer and scopes the next turn.<br>`aria-pressed` reflects state; arrow keys move within the group. Below 768px the chips form one horizontally scrolling row inside the group (the page itself never scrolls sideways; focused chips scroll into view); from 768px they wrap. Resting chip outlines use `border-strong` (≥3:1). |
| **sample-question-button** | `Button` outline | Guest home and empty signed-in state | Tapping fills and focuses the composer with the exact question; it never sends. On the guest home, sending it takes the deferred-auth path (draft held, G3, return, prefilled, **not auto-sent**). Signed-in: same prefill, no auth. The four fixed strings are in the Voice and Tone string registry. Never truncate them. |
| **question-composer** | `Textarea` + `Button` | A, guest home (same real control, auth deferred to send) | Top to bottom: domain filter, input row, then **one** disclaimer line.<br>The textarea's label **"Câu hỏi của bạn"** is visually hidden but is its accessible name (WCAG 1.3.1/4.1.2; 3.3.2 is met by the name plus the visible placeholder and the send button — the field is the only text input on the page and its purpose is evident from context); the outline uses `border-strong` (≥3:1). The keyboard hint **"Enter để gửi, Shift+Enter để xuống dòng"** is visually hidden and is the textarea's `aria-describedby`.<br>Guests type in the same textarea. Send/Enter while signed out writes the draft and goes to G3 (deferred auth); nothing is sent and no login button sits inside the input. A visible hint under the composer says the question and domain will be held. The send control's accessible name becomes **"Đăng nhập để gửi câu hỏi"** for guests.<br>Enter or the send button sends; Shift+Enter inserts a newline; an Enter that confirms an IME composition (`isComposing` or keyCode 229, Telex/VNI) never sends. Trim whitespace; empty is not sendable.<br>The third-party data notice appears under the input only while the conversation is empty and only when signed in. The counter shows from 1,800 characters.<br>One in-flight question at a time; the canonical send-button rule is in Interaction Primitives · One request at a time.<br>Buttons use `min-height`, never a fixed `height`, so long Vietnamese labels wrap. `[ASSUMPTION]` Maximum 2,000 characters. Clear on send; preserve the draft on network failure or session expiry. The disclaimer is always below the composer. |
| **user-bubble** | custom | A conversation | Render the question exactly as sent, wrapped, never truncated. Right-aligned. No edit or delete control on the bubble; deletion is at conversation level. The bubble is not a button. |
| **answer-card** | `Card` | B | One card per answer. Order: trust-label header → version-note (if any) → body claims with chips → exception callout (if any) → gap block (if any) → disclaimer footer. The card is an `<article aria-labelledby="…">` pointing at the trust-label heading; the conversation has one stable `<h1>` (the screen title or conversation title) that never disappears when an answer arrives. Numbered answer section titles are `<h3>` (or the next level below the trust heading), so an active conversation has a real heading outline. The card never shows a timestamp in the body; freshness lives in the status/freshness line. |
| **trust-label** | custom | B header | Exactly three variants. Render the backend's label text and supporting sentence verbatim. The visible label is an `<h2>`; the glyph is `aria-hidden="true" focusable="false"` and decorative. The "?" help control is a 44×44 hit area (the visual icon may be smaller), `aria-label="Nhãn này nghĩa là gì?"`; on wide screens it may render as a text button with that visible label. If the label payload is missing or not one of the three, do not guess: render the failure turn from the Voice and Tone string registry and log a contract error. Never add a percentage. |
| **trust-legend** | `Card` | Guest home; label-help dialog | Three rows with the same glyphs and the explanations used in the mockups. Every glyph is `aria-hidden="true" focusable="false"`; the row's text carries the meaning. The guest legend is persistent, not dismissible. The help version lives in the label-help dialog and is dismissible. Both are static text; no interactive filtering. |
| **citation-chip** | `Button` / `Link` | B claims, exception callout | Inline-flex inside the claim paragraph; opens the source viewer for that `chunk_id`. Persistent 1px `border-strong` (≥3:1) in the rest state, so the boundary is not color-only.<br>Desktop (≥1280px): opens the source column (it does not exist before) or selects within it and scrolls it to the top; only here does the selected chip carry `aria-pressed="true"`, and it loses it when the column closes. Mobile: a plain button/link with `aria-haspopup="dialog"` and no pressed state.<br>The accessible name is the full citation plus the action, for example **"Điều 81 k2, Luật Hôn nhân và gia đình 2014. Mở nguồn."**; every citation name ends **"Mở nguồn"**.<br>Focus returns to the chip when the sheet closes. If the chunk 404s, open the source viewer in a **"Tài liệu đã bị xóa"** state with no PDF button. Chip text is backend-supplied; never rebuilt from IDs. |
| **gap-block** | `Alert` neutral | ⚠️ body; ❌ body | Neutral, dashed, never red. Heading **"Chưa tìm thấy căn cứ"** (partial) or the refusal body (refused). Render backend text verbatim; never insert a number, a guessed range or an apology. **"Nên hỏi:"** suggestions are backend-supplied. No ❌ glyph inside a partial card. Never make the block collapsible; the absence must be visible. |
| **corpus-disclosure** | native `<details>` | ❌ body | Collapsed by default; summary **"Hệ thống đã tra những văn bản nào?"**; list of searched documents supplied by the backend. Native keyboard behavior; no fetch on expand because the answer payload already carries the list `[ASSUMPTION]`. Not shown for ⚠️ answers. |
| **suggestion-list** | custom | B3 "Bạn nên hỏi" | **"Bạn nên hỏi"** plus curated destinations (Tòa án, luật sư…); static text, not buttons, because they are not product actions. Render only when the backend supplies them. No follow-up question suggestions — owner decision 2026-10-19. |
| **exception-callout** | `Alert` | ✅ body | Qualifies the answer. Heading **"Ngoại lệ cần lưu ý"**, warning glyph in `warn`, body and citation chips. It is not a gap: it does not use the dashed border and does not repeat the ✅ label. Render only when the backend supplies it; the UI never decides or states applicability. |
| **source-viewer** | `Sheet` mobile / `Card` + `ScrollArea` desktop | C | Mobile: `role="dialog"`, `aria-modal="true"`, `aria-labelledby` the article title, focus trapped, initial focus on the dialog heading (`tabindex="-1"`) or the close button, Esc/scrim/close button dismiss, 640px max height, drag handle, swipe-down dismiss allowed but never required.<br>Desktop (≥1280px): right column that exists only while a citation is open, with a visible close button (Esc also closes it; focus returns to the chip); selecting another chip updates it.<br>Content order: overline **"NGUỒN ĐANG XEM"** (desktop), article title as the dialog/region heading, metadata + status badge, legal body with one highlighted clause, PDF action.<br>The law-text viewport is a focusable scroll region: `tabindex="0"`, `role="region"`, `aria-label="Nội dung điều luật"`, visible focus ring, PageUp/PageDown/arrow scrolling; the desktop column uses the same contract.<br>Never truncate the text. One source at a time. |
| **clause-highlight** | custom | C | Highlight exactly the clause the backend marks. Precede it with a visually hidden **"Khoản được trích: "**. Do not infer a clause from the citation number; if no span is supplied, highlight nothing and show the article normally. The 3px `highlight-rule` keeps the clause boundary visible without relying on the pale fill. The highlight is not an interactive element. |
| **answer-status-line** | custom | B, above the card | Format: **"Đã tra N điều luật · Dựa trên N điều luật được trích"**. Refused variant: **"Đã tra N đoạn trong M văn bản · Không tìm thấy quy định trong các văn bản đã tra cứu"**. Values come from the backend; never computed client-side. No confidence value. `[ASSUMPTION]` Zero-retrieval variant: **"Không tìm thấy văn bản nào liên quan trong kho đã tra cứu."** |
| **interpretation-box** | custom | B, partial answer header | Renders the backend's numbered interpretation after bold **"Hiểu câu hỏi là:"**. Static text; not editable, no caret, no "sửa" affordance. Omit when the backend does not supply it. Never used to excuse a gap. |
| **step-progress** | custom / `Progress` | Waiting state of B | Two visible phases: **"Đang tra cứu"** → **"Đang soạn câu trả lời"**. Map `split`/`retrieve`/`rerank`/`generate` status codes to the first phase; `check` to the second. `[ASSUMPTION]` This mapping is a UI simplification; codes are never shown.<br>Only the two phase strings live in the `role="status" aria-live="polite"` region; retrieved-article chips under **"Điều luật đang được xem xét"** are `aria-live="off"` and announce nothing on insertion.<br>Answer-ready and error announcements use the persistent visually hidden polite region outside this block (see Interaction Primitives).<br>Skeleton blocks are neutral, never fake answer prose. No artificial delay. In reduced-motion mode the spinner is replaced by a static processing glyph or text while the phase text remains. If an error arrives, replace the block with the failure turn. |
| **version-note** | `Alert` | B, above the body | Render only when supplied by the backend. Persistent within the answer (not dismissible). Shown for an expired/old instrument or an explicit old-law question. The action starts a new turn with the current corpus; it does not mutate the old answer. Never replace the normal trust label; the Version Note is additional context. |
| **data-freshness-line** | custom | Top bar, compact answer header, old answers | Always render the stored `corpus_as_of`, never today's date. Global, compact and old-answer forms are in the Voice and Tone string registry. It is caption text at 12px minimum (`{typography.caption}`), may wrap, and is never tooltip-only. The re-ask button sits next to the old-answer line and only when that answer's corpus is older than the current build. |
| **history-rail** | `Sheet` mobile / flush column desktop | H | Mobile: left drawer opened by ☰, scrim, focus trap, Esc/scrim close, 44px close button. Desktop (≥1024px): a persistent full-viewport-height column on the left edge of the signed-in home (width in `DESIGN.md` §Layout and Spacing), flush with a 1px right border, not a card.<br>Top to bottom: brand **"Căn Cứ"** with its tagline, **"Cuộc trò chuyện mới"**, the list, the privacy line at the foot. The landmark name **"Lịch sử trò chuyện"** is a visually hidden heading. Each item: first question truncated to two lines, date, last-answer label; the active item uses `primary-tint` + 3px left rule **and** `aria-current="page"` on its link/button. ⋯ menu with **"Xóa cuộc trò chuyện"** (confirm).<br>Opening an item loads stored messages and never re-runs. Selecting an item closes the drawer on mobile, moves focus to the conversation heading and announces the loaded state; return-to-trigger applies only when the drawer is dismissed without a selection. Sorted newest first. While an answer is streaming, items and "Cuộc trò chuyện mới" are `aria-disabled`, do not navigate, and expose the busy reason; switching conversations must never silently abort an in-flight answer.<br>`[ASSUMPTION]` Load-more pagination of 20. Search by title appears once there are at least 8 conversations, with a visible label, a result count and a "Xóa từ khóa" no-results action. A collapse toggle for the rail is deferred. |
| **auth-card** | `Card` | G1–G6 | Shared shell for all auth screens: brand, `<h1>` title, form, primary action, secondary links. Inline text links are underlined by default and have descriptive accessible names. Email + password only; no OAuth, no 2FA.<br>G3 layout: **"Quên mật khẩu?"** is a right-aligned link on the password label row (after the input in tab order); **"Chưa có tài khoản? Đăng ký"** is its own line below the submit button. G1 carries no disclaimer line (the sentence appears only in the composer and the answer-card footer).<br>Submit shows a pending state and uses `aria-disabled` so focus is not dropped. Errors are inline and never reveal whether an email exists (except where the memlog explicitly permits the generic forgot-password line).<br>Field errors use `aria-describedby`; the generic sign-in credential error is attached to the form or both fields with `role="alert"` and moves focus to the first field; an expired-link error includes a **"Gửi link mới"** action to G4.<br>On success, `user` → A; `editor`/`admin` → E; focus follows the post-auth rule in Navigation. Preserve the intended question across the flow. When a draft exists, G3 shows a preview of the held question and domain, states that it will be restored (not auto-sent), and offers **"Bỏ câu hỏi đã giữ"** to clear it. |
| **form-field** | `Input`, `Select`, `Label` | Auth, admin upload, account | Visible label above the field; placeholder is an example, not the label. `min-height` 44px, never a fixed height that clips at 200% text. The control outline is `border-strong` (≥3:1 on white and canvas). Required fields marked in text. Error text plus icon, `aria-describedby`; focus the first invalid field on submit. Passwords get the right `autocomplete` (`current-password` for G3 and the G6 current-password field, `new-password` for G1/G5/G6 new password) and a labeled show/hide control. `[ASSUMPTION]` Show/hide toggle is included. |
| **admin-dropzone** | custom | D | Click or drag-and-drop; one file at a time. Accept PDF only. Client checks extension/MIME; server checks the text layer and size. Rejection shows the error alert and keeps the dropzone available. The dropzone boundary uses `border-strong` (≥3:1), so it is discoverable without reading the placeholder. Show selected file name and size. Limit is 50 MB, no page cap (PRD FR-6; owner decision 2026-10-19). The mockup's 20 MB/300-page copy is superseded. |
| **ingest-progress** | `Progress` + list | D, E | Four stages: **"Đọc PDF, kiểm tra lớp chữ"**, **"Đang tách theo Chương / Điều / Khoản…"**, **"Tạo chỉ mục tìm kiếm"**, **"Kiểm tra tự động khâu tìm kiếm"**. Active stage at weight 600; completed `ok`; pending muted.<br>`role="progressbar"` with `aria-valuenow`/`aria-valuetext`; the percentage is allowed here only.<br>`[ASSUMPTION]` Poll the ingest status every 2s while the card is visible; stop on ready/failed. On failure: **"Xử lý văn bản thất bại"** + **"Thử lại"**; the document is not usable for answers. |
| **document-table** | `Table` | E | Columns: **"Văn bản"**, **"Số hiệu"**, **"Lĩnh vực"**, **"Hiệu lực từ"**, **"Trạng thái hiệu lực"**, **"Xử lý"**, and a visually hidden **"Thao tác"**.<br>Each row also carries the per-document search-check badge (for example **"Kiểm tra tìm kiếm: 3/4 đạt"**; warning variant **"cần kiểm tra"**) attached to the document row/status area; there is no global stability banner.<br>Above the table: a search field with the visible label **"Tìm văn bản"** (matches normalized title and law id), a live result count, and a no-results state with **"Xóa từ khóa"**. Search is a recovery aid, not a replacement for scanning the corpus.<br>Rows show status badges and a 44×44 trash button (20px visual icon) whose accessible name includes the title, for example **"Xóa văn bản [tên]"**. Delete opens `confirm-dialog`; on success the row disappears and citations to that document later 404. Empty state when no documents. Newest first.<br>The scroll wrapper is focusable (`tabindex="0"`, `role="region"`, `aria-label="Bảng văn bản"`, visible focus ring). Below 1024px the table becomes stacked cards that keep the same row content, the search-check badge and the 44×44 trash target; the focusable region role stays on the stacked list.<br>`[ASSUMPTION]` No filter, sorting, bulk actions or pagination in Project 3. Search by title/law id only. |
| **status-badge** | `Badge` | Source viewer, E, F | One variant set; text is always present, never a bare dot. The effective-status and processing strings, with their token mapping, are in the Voice and Tone string registry and `DESIGN.md`. Values are computed from dates/status by the backend; an admin never types effective status. |
| **eval-table** | `Table` | F, optional | Read-only runs with date, split, corpus version and metrics. No row actions, no re-run button, no editing. Empty state when no runs. `editor` and `admin`; below 1024px the table becomes stacked cards like E. `[ASSUMPTION]` Column set is a placeholder until the evaluation owner confirms the report schema. |
| **account-panel** | `Card` | G6 | Shows the signed-in email (read-only), **"Đổi mật khẩu"**, **"Đăng xuất"** and a history section with the privacy line and **"Xóa toàn bộ lịch sử trò chuyện"**. There is no account-deletion control (cut 2026-11-13). **"Đổi mật khẩu"** opens a form with **"Mật khẩu hiện tại"**, **"Mật khẩu mới"** and **"Nhập lại mật khẩu mới"**; a wrong current password shows **"Mật khẩu hiện tại không đúng"** bound to that field with `aria-describedby` and `role="alert"`. Every destructive action opens `confirm-dialog`, which carries the non-reversible line from the Voice and Tone string registry. No email-change flow in Project 3. `[ASSUMPTION]` |
| **confirm-dialog** | `AlertDialog` | History, account, admin delete | Title states the object; body states the consequence and the non-reversible line from the Voice and Tone string registry. Buttons: **"Hủy"** and the destructive action. Focus starts on **"Hủy"**; Esc cancels; focus returns to the trigger. Never auto-confirm and never use a toast as the only confirmation. `[ASSUMPTION]` No type-to-confirm in Project 3. |
| **empty-state** | custom | History, documents, eval | Plain text, no illustration. History: **"Chưa có cuộc trò chuyện nào."** `[ASSUMPTION]`. Documents: **"Chưa có văn bản nào trong kho."** Eval: **"Chưa có lượt đánh giá nào."** `[ASSUMPTION]` Each offers at most one action. |
| **error-alert** | `Alert` | Auth, upload, admin, account | Operational errors only. Exact strings in State Patterns. Never used for a refused answer; never shows the ❌ trust glyph. Field errors live in `form-field`; page-level failures use this alert. |

## State Patterns

| State | Surface | Treatment |
|---|---|---|
| **Cold load — signed in** | A | Shell + header render immediately; history rail shows skeleton rows; the conversation area shows a neutral skeleton. Each skeleton region has `aria-busy="true"` and a visually hidden **"Đang tải…"** status. No full-page spinner. |
| **Cold load — guest** | Guest home | Static content renders immediately; no skeleton needed. |
| **New conversation / empty A** | A | Heading **"Bạn muốn tra cứu điều gì?"**, subline **"Hỏi bằng lời của bạn. Mỗi ý trả lời đều kèm điều luật để bạn tự kiểm tra."**, the four samples and the legend; the third-party data notice shows under the composer input when signed in. If history exists, the rail is populated. |
| **Waiting for an answer** | B | `step-progress`: **"Đang tra cứu"** → **"Đang soạn câu trả lời"**; retrieved chips under **"Điều luật đang được xem xét"** (`aria-live="off"`); neutral skeleton. No claim, gap or prose. The user may type; the send button stays enabled with `aria-disabled="true"`, announces **"Đang xử lý câu trả lời trước"**, and focus stays in the textarea. |
| **Grounded answer** | B | ✅ **"Đủ căn cứ"**; supporting sentence and the ✅ scope note ("Nhãn nghĩa là tìm thấy văn bản được trích dẫn, không bảo đảm kết luận pháp lý đúng cho trường hợp của bạn" — "Nhãn" replaces the ✅ glyph so screen readers do not spell the emoji; owner chốt 2026-12-12, F6 manual QA); body claims with citation chips and no per-claim badge; exception callout if supplied; disclaimer. Announce **"Đã có câu trả lời. Nhãn: Đủ căn cứ."** through the persistent visually hidden polite region; do not steal focus from the composer. |
| **Partial answer** | B | ⚠️ **"Một phần"**; `interpretation-box` if supplied (**"Hiểu câu hỏi là: …"**); body for the grounded part; dashed neutral `gap-block` for the rest; **"Nên hỏi:"** suggestions. No ❌ glyph. Announce **"Đã có câu trả lời. Nhãn: Một phần."** through the persistent polite region. |
| **Refused answer** | B | ❌ **"Không đủ căn cứ"**; scoped not-found supporting sentence; refusal body in the neutral dashed `gap-block`; **"Bạn nên hỏi"** suggestions; `corpus-disclosure`. Neutral surface, no red. Announce **"Đã có câu trả lời. Nhãn: Không đủ căn cứ."** through the persistent polite region. |
| **Analysis error** | B | Inline failure turn with `role="alert"`: heading **"Chưa trả lời được, thử lại"**, retry button **"Thử lại"**, and at most one neutral cause line. The persistent polite region also announces the failure. Never ❌. Saved in history; retry updates the same answer slot rather than duplicating the user question `[ASSUMPTION]`. `[ASSUMPTION]` Cause lines: `grounding_unavailable` (not reachable in `prod`; eval runs only) → **"Chưa kiểm tra được căn cứ của câu trả lời."**; `generation_failed` → **"Không tạo được câu trả lời."**; `corpus_mismatch` → **"Kho văn bản vừa thay đổi trong lúc trả lời."**; `internal` → no extra line. All remain neutral. |
| **Offline** | A, B, H, admin | Composer submit is blocked with **"Không có kết nối mạng. Câu hỏi của bạn vẫn được giữ."** `[ASSUMPTION]` announced in a `role="status"` region; focus stays in the composer and the draft stays. Existing loaded content stays readable. A retry becomes available when connectivity returns. Never show ❌ or a cached answer. |
| **Session expired** | Any signed-in | Redirect to G3 with **"Phiên đăng nhập đã hết hạn. Đăng nhập lại để tiếp tục."** `[ASSUMPTION]` in a `role="alert"` banner; focus moves to the banner (or the G3 `<h1>`). Preserve the draft and selected domain and carry `next=<current path+search>`; after login return to the same screen state (`landingFor` prefers the draft over `next`) and apply the post-auth focus rule. |
| **Permission denied — `user` hits D/E/F** | D, E, F | Redirect to A without rendering admin content, with **"Bạn không có quyền truy cập trang này."** `[ASSUMPTION]` announced in a `role="alert"`/`role="status"` region; move focus to the A `<h1>` after navigation; no toast. `[ASSUMPTION]` No 403 page. |
| **History empty** | H | **"Chưa có cuộc trò chuyện nào."** plus **"Cuộc trò chuyện mới"**. `[ASSUMPTION]` |
| **History loading / error** | H | Skeleton rows with `aria-busy="true"` and a visually hidden **"Đang tải…"**; on failure **"Không tải được lịch sử. Thử lại."** `[ASSUMPTION]` in a `role="alert"`; existing conversation remains readable. |
| **Opening an old conversation** | A, H | Load stored messages, labels, citations and `corpus_as_of`; do not re-run. Loading shows a neutral skeleton with `aria-busy="true"` and a visually hidden **"Đang tải…"**. On failure show **"Không tải được cuộc trò chuyện. Thử lại."** with a retry that keeps the history rail and the selected item; the last readable conversation stays visible until the retry succeeds. On success move focus to the conversation heading and announce the loaded state. Each stored answer shows **"Trả lời ngày … · dữ liệu đến …"**, and the **"Hỏi lại với dữ liệu mới"** action when the answer predates the current corpus. Scroll to the last message. |
| **Source not selected** | C desktop | The source column is not rendered (owner 2026-12-02): the conversation keeps the full width until a citation is opened, and gets it back when the column is closed. No placeholder. |
| **Source loading** | C | Header renders from the citation; body shows neutral skeleton lines with `aria-busy="true"` and a visually hidden **"Đang tải…"**; no fake law text. |
| **Source load error** | C | **"Không tải được nguồn. Thử lại."** `[ASSUMPTION]` with a retry control; the answer and citation chip remain usable; close still available. |
| **Source deleted (404)** | C | **"Tài liệu đã bị xóa"**; no PDF button; close still available. |
| **Source expired** | C | Article renders with **"Hết hiệu lực"** badge; no red; PDF still available. |
| **Citation not found in current answer** | B | Never happens by design; if a chip has no `chunk_id`, render it as plain text and log a contract error. `[ASSUMPTION]` |
| **Upload idle / selected** | D | Dropzone; selected file name, size, remove control; metadata form enabled. |
| **Upload rejected — scanned PDF** | D | Error alert: **"[tên file] không dùng được. File là bản scan, không có lớp chữ. Hãy dùng bản PDF có chữ, ví dụ tải từ Công báo."** The file name is dynamic; the rest is locked. |
| **Upload rejected — size/type** | D | `[ASSUMPTION]` **"[tên file] không dùng được. Chỉ nhận PDF có lớp chữ, tối đa 50 MB."** |
| **Upload rejected — duplicate** | D | The content hash matches an existing document: **"Văn bản này đã có trong kho."** plus the existing title and a link to its row in E `[ASSUMPTION]`. The file is not stored again (FR-9). |
| **Upload validation** | D | Required metadata missing → inline field errors, focus the first missing field. **"Văn bản chỉ được dùng để trả lời sau khi xử lý xong."** remains visible. |
| **Ingest processing** | D, E | `ingest-progress`; row status **"Đang xử lý…"**; the document is not searchable until ready. `[ASSUMPTION]` The admin may navigate away; progress continues server-side. |
| **Ingest failed** | D, E | **"Xử lý văn bản thất bại"** + **"Thử lại"**; status **"Xử lý lỗi"**; not usable for answers. `[ASSUMPTION]` |
| **Ingest ready** | D, E | Row **"Sẵn sàng"**; success message `[ASSUMPTION]` **"Đã xử lý xong văn bản."**; the row's search-check badge updates after the check. |
| **Per-document search check stable / warning** | E | The document row's badge shows **"Kiểm tra tìm kiếm: 3/4 đạt"** with check icon, or **"Kiểm tra tìm kiếm: 3/4 cần kiểm tra"** with warn icon; the counts stay visible on the row. There is no global banner. `[ASSUMPTION]` No automatic rollback. |
| **Documents loading / error** | E | Skeleton rows inside the table card with `aria-busy="true"` and a visually hidden **"Đang tải…"**; on failure **"Không tải được danh sách văn bản. Thử lại."** `[ASSUMPTION]` The upload action remains available. |
| **Documents empty** | E | **"Chưa có văn bản nào trong kho."** + **"Tải văn bản lên"**. `[ASSUMPTION]` |
| **Eval empty / loading / error** | F | **"Chưa có lượt đánh giá nào."** / skeleton rows with `aria-busy="true"` and a visually hidden **"Đang tải…"** / **"Không tải được kết quả đánh giá. Thử lại."** `[ASSUMPTION]` |
| **Auth idle / submitting** | G1–G6 | Button shows a spinner and `aria-disabled="true"`, keeping focus; fields remain visible; no layout shift. |
| **Auth errors** | G1–G6 | Exact visible strings: **"Email hoặc mật khẩu không đúng"**, **"Email chưa được xác nhận, gửi lại link?"**, **"Link đã hết hạn, yêu cầu link mới"**, **"Mật khẩu cần ít nhất 8 ký tự"**, **"Mật khẩu hiện tại không đúng"** (G6, bound to the current-password field). The generic credential error is attached to the form or both fields with `role="alert"` and moves focus to the first field; the expired-link error carries a **"Gửi link mới"** action to G4. Other errors are inline and associated with fields. No email enumeration. `[ASSUMPTION]` Generic sign-up failure: **"Không tạo được tài khoản. Kiểm tra email hoặc đăng nhập."** |
| **Resend throttled** | G2, G3 | Resend button uses `aria-disabled="true"` for 60 seconds with a visible countdown; the status region announces milestones (for example 30s and 10s) and, when it re-enables, **"Có thể gửi lại"**. After 60 seconds the label becomes **"Gửi lại link"**. Server-side rate limit mirrors the UI. |
| **Forgot-password sent** | G4 | Always: **"Nếu email tồn tại, chúng tôi đã gửi link đặt lại mật khẩu."** `[ASSUMPTION]` This copy completes the memlog's **"Nếu email tồn tại…"** rule. Never confirm existence. |
| **Reset link expired** | G3, G5 | **"Link đã hết hạn, yêu cầu link mới"** + a **"Gửi link mới"** button/link to G4; the error is a `role="alert"` and focus moves to the action. |
| **Delete one conversation** | H | Dialog **"Xóa cuộc trò chuyện này?"** with **"Không thể hoàn tác"**; on success remove the item, keep the current conversation if it was another one. `[ASSUMPTION]` |
| **Focus, reduced motion, long content** | All, B, C, E, F | Specifications live in Accessibility Floor (focus ring, motion) and Interaction Primitives (scrolling, focusable wrappers); no separate state rules remain here. |

## Interaction Primitives

- **Tap first, hover never required.** Every action works with touch and keyboard. Hover only changes tone; it never reveals an action. The ⋯ menu is visible (low-emphasis) on touch, not hover-only.
- **44×44 minimum hit area.** All controls meet 44×44px, including the account-menu trigger and the document trash button (20px visual icon). Filter pills keep 44×44. Inline citation chips may use the WCAG 2.5.8 minimum of 24×24px with ≥8px spacing where a 44px hit area would overlap adjacent prose lines. Icon-only controls carry an `aria-label`.
- **Links are identifiable without color.** Inline text links are underlined by default; hover may remove the underline only if another non-color cue remains. Citation chips carry a persistent 1px `border-strong` boundary. Generic link text gets a descriptive accessible name, for example **"Xem chi tiết kiểm tra tìm kiếm"**.
- **Keyboard.** Tab moves in DOM order: skip link → history rail (desktop; brand, new conversation, list) → top bar → conversation → domain filter → composer → source panel. Citation chips are in the Tab order. The source law-text viewport is in the Tab order and scrolls with PageUp/PageDown/arrows. Enter/Space activate buttons and chips. Enter sends (Ctrl/Cmd+Enter too); for a guest it opens G3 with the draft held instead of calling the API; Shift+Enter is a newline; Enter during IME composition never sends (owner 2026-12-04, the Claude/ChatGPT convention). Esc closes sheet/dialog/drawer. Arrow keys move within the domain `ToggleGroup`, which is a labeled `role="group"`.
- **Overlays.** Source sheet, history drawer and label-help dialog trap focus, close on Esc/scrim/close button, and return focus to the trigger; on open, focus moves to the dialog heading (`tabindex="-1"`) or the close button, and every overlay is labeled by its visible title. The source sheet may be dragged down; dragging is never the only close path. No edge-swipe to open the history drawer, to avoid conflicting with OS back gestures. `[ASSUMPTION]`
- **Scrolling.** On send, scroll the new user bubble and progress block into view. When the answer arrives, keep the top of the answer card in view; do not jump to the bottom of a long answer. On mobile, the composer stays pinned above the keyboard and safe area. Answer and law text scroll normally; tables scroll horizontally inside their focusable wrapper; no content is clipped.
- **No optimistic answer.** The user bubble appears immediately; the answer card appears only after the answer is composed (citations resolved; the grounding check is offline since 2026-11-21). There is no preview, no typing indicator with fake text, no "thinking…" bubble containing prose.
- **One persistent announcement channel.** A single visually hidden `aria-live="polite"` region lives outside the conversation slot and survives the wait block being replaced by the answer card. It announces answer readiness (**"Đã có câu trả lời. Nhãn: …"**) and failures; the wait block announces only its two phase strings, and retrieved chips are `aria-live="off"`. Operational changes use `role="alert"` where they interrupt (session expiry, permission redirect, analysis failure) and `role="status"` where they are informational (offline, resend milestones, loading).
- **One request at a time.** While a turn is processing the send button stays enabled with `aria-disabled="true"` and announces **"Đang xử lý câu trả lời trước"**; the textarea remains editable and focus stays in it. When the answer (or failure) arrives, the send button returns to its normal state. `[ASSUMPTION]`
- **Retry.** The retry button re-sends the same question. The failed answer slot is replaced; the user bubble is not duplicated. If the retry also fails, the slot remains retryable. `[ASSUMPTION]`
- **Copy and selection.** Answer text, law text and citations are selectable. The UI does not provide its own "copy answer" or "share" buttons in Project 3; users rely on the OS screenshot/share sheet (memlog Journey 1 ends with a screenshot). `[ASSUMPTION]`
- **Toasts.** Sonner only for admin/account confirmations (document deleted, password changed). Trust and answer states are never toasts; they live in the conversation. `[ASSUMPTION]` Sonner defaults apply: bottom-right on desktop, bottom-center on mobile, about 4 seconds, dismissible, never covering the composer. There is no custom toast component in `DESIGN.md`; this bullet is the behavioral spec, cross-linked from both spines.
- **Dates and numbers.** Render `dd/mm/yyyy`; render Vietnamese grouping; never localize a legal document number.
- **No dead ends.** Every error state offers retry, back or a clear next step. Every empty state names the next action.
- **No gamification.** No streaks, points, progress rings for asking, badges, confetti, celebratory copy or "bạn đã hỏi 5 câu".
- **No dark mode in Project 3.** No auto dark switch.

## Privacy and Deletion

- **Per-user RLS is the boundary.** Conversations and messages are scoped to `user_id`; the storage mechanism is specified in Foundation and `ARCHITECTURE-SPINE.md`. There is no admin chat-reading screen, by design, and that absence is a point to state to the thesis committee.
- **What is stored.** Each message stores the question/answer content, trust label, citations, `corpus_as_of` and timestamps. Conversations store `user_id` and a title derived from the first question. The UI never stores a full conversation in `localStorage`.
- **What admins can see.** Admins/editors see the corpus, ingest state and search-quality metrics. They do not see user conversations. Evaluation/debug logs are separate from conversations and are not exposed in the citizen UI.
- **Deleting one conversation.** From the rail's ⋯ menu, **"Xóa cuộc trò chuyện"**; the confirmation mechanics are in Component Patterns (`confirm-dialog`). Deletes the conversation and its messages.
- **Deleting all history.** In **"Tài khoản"**, **"Xóa toàn bộ lịch sử trò chuyện"**; the same dialog mechanics apply. This removes all conversations and messages for that user.
- **No account deletion.** Self-service account deletion is cut from Project 3 (owner decision 2026-11-13). Deleting a conversation or all history removes it on every device; otherwise history syncs across devices.
- **Logs.** Scoring/debug logs are separate from user conversations. When the user deletes history or the account, related logs are deleted or anonymized, and the policy says so. `[ASSUMPTION]` Proposed policy line: **"Khi bạn xóa lịch sử, nhật ký chấm điểm và gỡ lỗi liên quan cũng được xóa hoặc ẩn danh."** The architecture spine also requires pipeline-log purge after thesis defense and on request by `request_id`.
- **No email enumeration.** Forgot-password always returns the generic line. Sign-up and login errors do not confirm whether an account exists. `[ASSUMPTION]` Duplicate sign-up uses a generic failure.
- **Data notice.** Before and during use, the user is told that questions are processed by third-party APIs outside Vietnam and logged for evaluation, and is told not to include other people's personal data (FR-23a). Owner decision 2026-10-19: inline, never a modal; owner decision 2026-12-04: shown under the composer input on an empty conversation and always in the label-help dialog. The exact copy lives in the Voice and Tone string registry.
- **Privacy line placement.** The privacy line from the Voice and Tone string registry appears at the foot of the history drawer/rail and in the account history section.
- **No analytics beyond the above.** No advertising pixels, no third-party session replay, no cross-site tracking. `[ASSUMPTION]` Only operational logs required by the architecture.

## Accessibility Floor

Target: WCAG 2.2 AA. Text contrast is ≥4.5:1 and non-text/control contrast is ≥3:1; verified ratios live in `DESIGN.md`'s Accessibility tokens table.

- **Semantics.** `<html lang="vi">`. One `<h1>` per surface — the conversation or screen title — on A (inside a conversation it is the conversation's first question, in the top bar on one line with an ellipsis (on screens below 1024px it replaces the brand text there), and `document.title` is **"<câu hỏi> · Căn Cứ"**; the empty conversation keeps **"Bạn muốn tra cứu điều gì?"**), each auth screen, D, E, F and G6. The top bar uses `<header>`, history uses `<nav aria-label="Lịch sử trò chuyện">` (the brand above it is outside the landmark), answer area is `<main>`, source panel is `<aside aria-label="Nguồn được trích">`. Each answer card is an `<article aria-labelledby="…">` whose trust label is an `<h2>`; numbered answer section titles are `<h3>`; the source article title is the dialog/region heading.
- **Labels, not color.** All three trust states carry icon + text; status badges carry text; form errors carry text + icon. Inline text links are underlined by default; citation chips carry a persistent 1px `border-strong` boundary; the selected desktop chip adds border, weight and `aria-pressed`. Color is never the only channel.
- **Touch targets.** ≥44×44px for all interactive controls, including the account-menu trigger and the document trash button (20px visual icon). Filter pills keep 44×44. Inline citation chips may use the WCAG 2.5.8 minimum of 24×24px with ≥8px spacing where a 44px hit area would overlap adjacent prose lines.
- **Focus.** Visible 2px focus ring with 2px offset; logical DOM order; focus returns to the trigger after sheet/dialog/drawer closes; focus is never trapped behind or clipped by the sticky composer. Opening a dialog moves focus to its heading (`tabindex="-1"`) or close button; selecting a history item moves focus to the conversation heading or last answer heading; the post-auth focus rule applies. A control that keeps focus is `aria-disabled`, never truly `disabled`. A skip link **"Bỏ qua điều hướng"** `[ASSUMPTION]` targets the main content.
- **Screen-reader announcements.** Only the two waiting phases use the `role="status" aria-live="polite"` region; retrieved chips are `aria-live="off"`. A persistent visually hidden polite region announces **"Đã có câu trả lời. Nhãn: …"** and failures. Errors use `role="alert"`. Session expiry, offline and permission redirects are announced and receive focus. Resend milestones and **"Có thể gửi lại"** are announced without counting every second. Skeletons are `aria-busy="true"` with a visually hidden **"Đang tải…"**. Do not announce every streamed token (there are none before the check). Answer arrival does not steal focus.
- **Dialogs and sheets.** Every overlay, including the label-help dialog, uses `role="dialog"`, `aria-modal="true"`, `aria-labelledby` the visible title, trapped focus, initial focus inside, Esc close, a 44×44 close button, and a scrim that is not focusable. The drag handle is `aria-hidden` and not the only close mechanism.
- **Progress.** Ingest progress uses `role="progressbar"` with `aria-valuemin`, `aria-valuemax`, `aria-valuenow` and `aria-valuetext` naming the current stage. The two-phase answer wait uses a status list, not a fake percentage. Under reduced motion the spinner becomes a static processing glyph.
- **Tables.** Real `<table>` with `<caption>`, `<th scope="col">`, and a visually hidden action column header. The scroll wrapper is `tabindex="0" role="region" aria-label="Bảng văn bản"` with a visible focus ring; below 1024px the stacked-card reflow keeps that region role. Row actions have accessible names including the document title, for example **"Xóa văn bản [tên]"**. `[ASSUMPTION]` The visible label stays **"Xóa văn bản"**; the accessible name appends the title.
- **Forms.** Every input has a visible `<label>`; required state is text; field errors use `aria-describedby` and focus moves to the first invalid field; password show/hide is a labeled button; autocomplete hints are correct. The generic credential error is attached to the form or both fields with `role="alert"`; G6 has a current-password field with **"Mật khẩu hiện tại không đúng"**; an expired link offers **"Gửi link mới"**.
- **Citation chips.** Accessible name includes the full citation and the action, for example **"Điều 81 k2, Luật Hôn nhân và gia đình 2014. Mở nguồn."** `[ASSUMPTION]` The visible chip text remains the short form. `aria-pressed` is desktop-only; mobile uses `aria-haspopup="dialog"`.
- **Clause highlight.** A visually hidden **"Khoản được trích: "** precedes the highlighted clause; the 3px `highlight-rule` keeps the clause boundary visible, so the clause is not conveyed by the pale background alone.
- **Images and icons.** Decorative icons and all three trust glyphs are `aria-hidden="true" focusable="false"`; the logo has a text alternative through the adjacent brand text; every icon-only button has a label.
- **Reflow and zoom.** 320px is the supported reflow floor; no horizontal page scroll at 320px or at 200% zoom; long law text wraps; tables and the source law text scroll inside focusable containers, with no content clipping. Below 1024px, admin follows the Foundation reflow statement; test 360×640 at 200% text with the keyboard open.
- **Motion.** `prefers-reduced-motion` respected; no flashing, no auto-playing motion, no continuous spinner under reduced motion; skeleton shimmer becomes static and sheet/dialog transitions become instant; transitions under 200ms.
- **Language of law.** Verbatim law stays Vietnamese; do not mark it as a different language. Document numbers are read as text.
- **Error recovery.** Every error names what to do next; no dead end; retry controls are keyboard reachable and announced; focus moves to the relevant notice or heading after a redirect.

## Responsive and Platform

The visual layer of each screen follows `DESIGN.md`. This section records only the experience at each width and the test behavior.

| Width | Citizen experience | Admin experience |
|---|---|---|
| 320–359px (reflow floor) | Supported fluid single column; gutters may reduce to 12px; the top bar and the filter row wrap or scroll; no fixed minimum widths; no horizontal page scroll | Same stacked admin layout; no unavailable notice |
| 360–767px (design target 360) | Single column; slim top bar (☰, brand, "?", avatar); horizontally scrolling domain filter row above the composer; ☰ history drawer; composer pinned; source bottom sheet; samples full width; 16px gutters | Sidebar collapsed; D stacked form; E/F stacked cards |
| 768–1023px | Single reading column; history drawer; source bottom sheet; same content order | Same reflow; still no desktop-only notice |
| 1024–1279px | Full-height history rail + Q&A at the DESIGN minimums; source opens as an overlay panel with the same sheet contract as mobile | Sidebar + content; E table with focusable scroll wrapper |
| ≥1280px | History and Q&A; the source column joins as a third column only while a citation is open, sized by `DESIGN.md` §Layout and Spacing; answer reading width stays capped | Sidebar + content, sized by `DESIGN.md` §Layout and Spacing |
| ≥1440px | An open source column reaches its maximum width; answer reading width stays capped | Content stays capped |

- **Column arithmetic and reading widths are owned by `DESIGN.md` §Layout and Spacing.** This table records only the experience at each width; Q&A never drops below its DESIGN minimum, and the source column has its own minimum and maximum there.
- **Regression widths.** Test 320, 360, 768, 1024, 1280, 1366 and 1440px: no horizontal page scroll; at ≥1280 the three columns honour the DESIGN minimums; at 1024–1279 the source stays an overlay; at 320px every header and filter row wraps.
- **Admin zoom.** Verify admin at 200% zoom on a 1366px and a 1920px screen (effective widths of 683 and 960 CSS px): the sidebar collapses, D stacks and E/F become stacked cards.
- **320px is the reflow floor; 360px is the design target.** No citizen surface sets a fixed minimum width. At 320px everything wraps; no horizontal page scroll.
- **Both citizen surfaces are first-class.** The memlog explicitly rejects mobile-only: desktop and mobile are both primary Q&A experiences. The mobile mockups at 390px inform the smaller surface; the desktop 3-column layout is the memlog decision, not the 2-column mockup.
- **Orientation.** Portrait and landscape both work; the source sheet caps at 90vh and scrolls; the composer respects safe areas.
- **Fonts.** Font stacks, self-hosting, subsetting, preloading and the browser floor are specified in `DESIGN.md` §Typography.
- **Performance.** The shell and header render before data; history and source fetch independently; no layout shift when the answer arrives; no answer text before composition. Skeletons reserve the final card's approximate height. Test on a low-end 360px Android device.
- **Browsers.** Supported browsers and the minimum floor are specified in `DESIGN.md` §Typography. Test a low-end 360px Android device and 360×640 at 200% text zoom with the keyboard open.
- **No PWA, no offline mode, no push notifications.** The product never caches legal answers.
- **No native apps in Project 3.** Responsive web only.

## Key Flows

The two journeys below cover PRD UJ-1 and UJ-2. PRD UJ-3 (the operator evaluation harness) has no product surface and therefore no product flow.

### Flow 1 — Chị Lan asks at 10 p.m. (UJ-1: "Chị Lan finds out which parts of her divorce questions the law actually answers.")

**Protagonist:** Chị Lan, 35, on an old Android phone with a small screen, at 22:00, after a difficult day. She wants to know who the children will live with. She is not a lawyer. She will screenshot the answer and take it to a lawyer.

The memlog's earlier line "Không đăng nhập" is superseded by the later auth decision: Lan must sign in. Her path now includes a short auth step, but the rest of her journey is unchanged. See Open Questions.

1. Lan opens the site while logged out. She sees **"Căn Cứ"**, the tagline, **"Dữ liệu pháp luật cập nhật đến 01/10/2026"**, the heading **"Bạn muốn tra cứu điều gì?"**, four sample questions and the legend.
2. She taps **"Ly hôn thì con 5 tuổi ở với ai?"**. Because she is logged out, G3 opens. She signs in with her email and password; the sample question is held.
3. She returns to A with the question prefilled, edits it to her real situation — **"Ly hôn thì 2 đứa con 5 tuổi và 9 tuổi của tôi ở với ai?"** — and sends.
4. The composer clears, her bubble appears, and the answer area shows **"Đang tra cứu"** then **"Đang soạn câu trả lời"**. Retrieved article chips appear. No answer prose appears yet. The wait is about eight seconds; the steps make it legible.
5. The card appears with ✅ **"Đủ căn cứ"**, **"Mỗi ý dưới đây kèm điều luật được trích để bạn tự đối chiếu."**, a status line **"Đã tra 4 điều luật · Dựa trên 3 điều luật được trích"**, and claims with **"Điều 81 k2 · Luật HNGĐ 2014"**. An **"Ngoại lệ cần lưu ý"** block explains the under-36-month rule with **"Điều 81 k3 · Luật HNGĐ 2014"**.
6. She taps the chip. The bottom sheet opens with **"Điều 81 · Luật Hôn nhân và gia đình 2014"**, **"Số hiệu 52/2014/QH13"**, **"Hiệu lực từ 01/01/2015"**, **"Còn hiệu lực"**, the full article in Noto Serif, and clause 2 highlighted. She can open **"Mở PDF gốc tại trang của điều này"**.
7. She closes the sheet and asks a follow-up in the same conversation: **"Thế anh ấy phải đưa bao nhiêu tiền nuôi con, nộp đơn tốn bao nhiêu?"** The answer shows **"Hiểu câu hỏi là: (1) mức cấp dưỡng nuôi con sau ly hôn; (2) án phí khi nộp đơn ly hôn."**
8. **Climax:** the card is ⚠️ **"Một phần"**. The child-support question is answered with citations; the court-fee question lands in a neutral dashed block: **"Chưa tìm thấy căn cứ"**, **"Không tìm thấy quy định trong các văn bản đã tra cứu về án phí ly hôn. Hệ thống không đưa ra con số khi không có căn cứ."**, **"Nên hỏi: bộ phận tiếp nhận đơn của Tòa án nơi bạn nộp đơn."** Nothing is red. Nothing is invented. Lan understands which half she can rely on.
9. She asks about property bought before marriage. She gets ✅ with an **"Ngoại lệ cần lưu ý"** block. She screenshots the two answers to discuss with a lawyer.
10. She opens the ☰ history drawer and sees the conversation title, date and last label; she can return later. The privacy line sits at the foot: **"Lịch sử của bạn chỉ bạn xem được. Bạn có thể xóa bất cứ lúc nào."**

**Failure path.** Wrong password → **"Email hoặc mật khẩu không đúng"**, retry, question still held. Unconfirmed email → **"Email chưa được xác nhận, gửi lại link?"**. Network drops during the wait → **"Chưa trả lời được, thử lại"**, never ❌; the turn is saved and retryable. Session expires mid-draft → G3 with **"Phiên đăng nhập đã hết hạn. Đăng nhập lại để tiếp tục."**, draft preserved.

### Flow 2 — Anh Minh adds a decree (UJ-2: "Vượng, as Admin, adds a new decree the Corpus does not have yet.")

**Protagonist:** Anh Minh, legal-affairs admin, on a laptop during office hours. He maintains the corpus and must be able to prove the index still works after a load.

1. Minh signs in; his `editor`/`admin` role lands him on E, **"Văn bản trong kho"**. He sees the corpus table, statuses, per-document search-check badges and **"Tải văn bản lên"**.
2. He opens D and drops a scanned PDF. It is rejected: **"nghi-dinh-scan.pdf không dùng được. File là bản scan, không có lớp chữ. Hãy dùng bản PDF có chữ, ví dụ tải từ Công báo."** The dropzone stays available.
3. He chooses a text-layer PDF from Công báo. The mandatory form appears: **"2. Thông tin văn bản (bắt buộc)"** with **"Tên văn bản"**, **"Số hiệu"**, **"Loại văn bản"**, **"Lĩnh vực"**, **"Ngày ban hành"**, **"Ngày có hiệu lực"**, an optional **"Ngày hết hiệu lực"**, an optional **"Thay thế cho"** and two optional test-question rows, **"Câu kiểm thử 1"** and **"Câu kiểm thử 2"**. He does not type an effective status; the system computes it. He fills **"Thay thế cho"** because the decree replaces an older one.
4. He saves. The progress card runs **"Đọc PDF, kiểm tra lớp chữ"** → **"Đang tách theo Chương / Điều / Khoản…"** → **"Tạo chỉ mục tìm kiếm"** → **"Kiểm tra tự động khâu tìm kiếm"**. It takes about a minute. He can navigate away; the row stays **"Đang xử lý…"**.
5. **Climax:** the old document's row changes to **"Hết hiệu lực"** automatically, with the effective dates he entered. He never typed the status. The new document becomes **"Sẵn sàng"**, and its row's search-check badge updates: **"Kiểm tra tìm kiếm: 3/4 đạt"**. There is no global banner.
6. He enters two test questions (**"Câu kiểm thử"** with a known target article) and checks the result. `[ASSUMPTION]` The test-question run is part of the ingest check and its result is visible in the per-document check detail; the exact result UI is unresolved.
7. He opens the citizen Q&A as a user and asks a question about the old law on purpose. The answer carries a Version Note: **"Câu trả lời dựa trên văn bản đã hết hiệu lực"**, **"Văn bản [tên cũ] hết hiệu lực từ [ngày]. Văn bản hiện hành là [tên mới]."**, and an action **"Hỏi lại với luật hiện hành"**. The citation chip and source viewer show **"Hết hiệu lực"**.
8. He confirms the new document answers a fresh question and that the old answer was not silently rewritten.

**Failure path.** Scanned file → rejection with Công báo guidance (step 2). Missing mandatory metadata → inline field errors, focus on the first missing field, the document is not saved. Ingest failure → **"Xử lý văn bản thất bại"** + **"Thử lại"**; the document is not searchable. Search-check warning → the document row's badge shows **"cần kiểm tra"** with the metric; the product does not auto-rollback. `[ASSUMPTION]` The owner decides whether a warning blocks future uploads; this spine does not.

## Open Questions and Assumptions

### Conflicts resolved in this spine

1. **Mandatory auth vs. PRD "signed in or not" / UJ-1 "does not sign in".** The later memlog auth decision wins: sign-in is required to ask. The PRD, UJ-1 and the earlier "Không đăng nhập" journey line are superseded. Owner should update the PRD/compass so the documents agree.
2. **Server-side synchronized history vs. PRD FR-20 browser history.** The later memlog history decision wins: Supabase conversations/messages scoped by `user_id`, synced across devices. FR-20's browser-only history is superseded; the RLS mechanism is in Foundation and `ARCHITECTURE-SPINE.md`, and AD-12 is being updated in parallel.
3. **Desktop 3 columns vs. `imports/Desktop.html` 2 columns.** The memlog wins: history | Q&A | source. The mockup is used only for the Q&A + source composition.
4. **Partial label: "Một phần" vs. mockup "Trả lời được một phần".** Canonical label is **"Một phần"**; the longer phrase is not the label.
5. **Refused copy: mockup "Các văn bản hiện có không quy định…" vs. locked refusal sentence.** Normalized to **"Không tìm thấy quy định trong các văn bản đã tra cứu về …"**. The mockup's status line **"Không đoạn nào nói về…"** is likewise normalized.
6. **Exception block colors `#F5F1E6` / `#5C4A1E` vs. fixed palette.** Normalized to `warn-tint` / `warn`. The fixed palette wins; no new brand hue.
7. **AdminUpload "Trạng thái hiệu lực" select vs. computed status.** The mockup field is removed. Effective status is computed from dates; the admin never types it.
8. **AdminUpload "20 MB và 300 trang" vs. PRD 50 MB / no page cap.** Resolved 2026-10-19 (owner): 50 MB, no page cap (PRD FR-6). The mockup copy is superseded.
9. **AdminUpload missing fields vs. memlog "Thay thế cho" and PRD expiry/replaced_by.** The wireframe and form add **"Ngày hết hiệu lực"** and **"Thay thế cho"**. This is gap-filling from sources/memlog, not a new feature.
10. **Dark mode in principle 7 vs. the later light-only palette decision.** Light only in Project 3; dark mode deferred to after Project 3.
11. **Data date 01/10/2026 (mockups/memlog) vs. PRD FR-39 01/06/2025.** The UI data date is 01/10/2026; 01/06/2025 remains the evaluation reference date. FR-39's date is superseded for UI copy; owner should confirm the demo corpus date (the exact string is in the Voice and Tone string registry).
12. **PRD UJ-2 protagonist "Vượng" vs. memlog "Anh Minh".** The memlog name is used; the journey content is the same person.
13. **PRD UJ-3 operator harness.** Resolved: no third product journey; F is optional and read-only (the memlog limits journeys to two; see Key Flows).
14. **`imports/AnswerRefused.html` uses a solid neutral paragraph for the refusal body; memlog principle 5 requires a neutral dashed block.** The memlog wins: the refusal body renders inside the neutral dashed gap block. No red, no solid alert.
15. **Mockup supporting tones outside the fixed palette** (`#ECEEEA` interpretation box, `#CFE3D7`/`#EED9AE` supporting borders, `#17573F` badge text, `#5B6460` tagline caption). Normalized to `surface-muted`, `border`/`ok-tint`/`warn-tint`, `ok`/`warn`, and `subtle-foreground` `#59625E` (darkened so every caption pair clears the text-contrast floor). Sentence-case table headers stay 12px/600 rather than using the uppercase `overline` token.
16. **AdminUpload shows one "Câu kiểm thử" textarea; the memlog says the admin enters two test questions.** Two optional rows, **"Câu kiểm thử 1"** and **"Câu kiểm thử 2"**, are specified. Resolved 2026-10-19: test questions run automatically after ingest and feed the per-document search-check badge; detailed results live in F.
17. **`reconcile-mockui.md` recommended promoting the admin frozen-eval banner and the exception applicability verdict; the memlog explicitly declined both.** The spines follow the later memlog decision: E carries a per-document search-check badge only (no global banner, no frozen-eval copy), and `exception-callout` has no applicability verdict. The move to 32 components reflects the removal.

### Open questions — resolved 2026-10-19 (owner)

- **Admin nav "Kiểm tra tự động":** links to F for `admin`/`editor`. No new screen.
- **Role-grant UI:** Supabase dashboard only; no user-management screen in Project 3.
- **Test-question behavior:** run automatically after ingest; feed the per-document search-check badge; details in F.
- **Upload limits:** 50 MB, no page cap (PRD FR-6).
- **Search-check warning behavior:** warn + detail only; a recall drop over 3 points never blocks uploads.
- **Deletion/log policy wording:** one sentence matching the architecture (pipeline-log purge after thesis defense and on request); UI copy states logs are deleted or anonymized when history is deleted.
- **Email confirmation route:** G2 + a confirmation link that lands on G3 with a success message.
- **Password policy:** Supabase defaults; the locked minimum stays 8 characters.
- **Session-expiry warning:** redirect with draft preservation; no pre-expiry warning.
- **First-question data notice (FR-23a):** inline under the composer input while the conversation is empty, always in the label-help dialog; never a modal (owner 2026-12-04).
- **F evaluation schema:** placeholder until the evaluation owner confirms the report schema; F is optional.
- **History pagination and search:** load-more of 20, no search.
- **Composer limits:** 2,000 characters, counter from 1,800, Enter to send (Shift+Enter newline; IME Enter never sends).
- **Toast policy:** Sonner for admin/account confirmations only, never for answers.
- **Product name:** **"Căn Cứ"** is the confirmed surface name; the project/artifact name remains "Vietnamese Legal RAG with Trust Labels".
- **Privacy — analytics:** no analytics or session-replay tools beyond operational logs.
- **Admin document deletion semantics:** deleting a document leaves old answers readable; opening such a citation shows **"Tài liệu đã bị xóa"** with no PDF action.
- **`question_date` display:** internal legal-effective-date concept; never surfaced unless a note references it.

### Assumption summary

All inferences not present in the memlog, imports or sources are tagged `[ASSUMPTION]` inline. They cluster around: proposed routes; post-auth prefill behavior; draft persistence; conversation title/pagination; status-code-to-UI mapping; error cause lines; Version Note copy; source empty state; account/confirm/empty/offline/session copy; upload limit normalization and ingest polling; eval schema; log-policy wording; skip-link and citation accessible names; toast and composer behavior; and the working product name.
