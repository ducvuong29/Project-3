# Căn Cứ — Textual Wireframes

Supporting artifact for `DESIGN.md` and `EXPERIENCE.md`. Region-by-region layout only; the spines win on conflict. All UI strings are Vietnamese and quoted. `[ASSUMPTION]` marks layout or copy inferred beyond the memlog, imports and sources. Mockups are 390px light-mode references; 360px is the design target and 320px is the reflow floor.

**How to read**

- Region names are structural, not visual: `header`, `left rail`, `main`, `right aside`, `footer`, `drawer`, `sheet`, `dialog`.
- "Desktop" means ≥1280px, three columns. "Two columns" means 1024–1279px: history + Q&A, with the source as an overlay panel. "Mobile" means 360–767px, one column; 320–359px is the supported reflow floor. Tablet (768–1023px) is the mobile structure with a 720px reading column.
- Admin is designed for desktop but reflows below 1024px; there is no desktop-only notice.
- Exact strings are the contract. Strings tagged `[ASSUMPTION]` are proposed copy, not yet approved.
- Component names match the Component Patterns tables in both spines.

**Global chrome**

- Desktop `header`: brand mark + **"Căn Cứ"**; tagline **"Hỏi luật, biết rõ phần nào có căn cứ"**; clock icon + **"Dữ liệu pháp luật cập nhật đến 01/10/2026"**; "?" help button (`aria-label="Giải thích các nhãn tin cậy"`); account menu button 44×44. Second row: domain filters under a visible **"Lĩnh vực"** overline.
- Mobile `header`: ☰ history button (`aria-label="Lịch sử trò chuyện"`), brand **"Căn Cứ"**, compact date **"Dữ liệu đến 01/10/2026"**, "?" help, account menu 44×44. Second row: domain filters. Below ~480px only one compact row (brand, ☰, account) is sticky; the date and filters scroll away.
- Domain filters: group `role="group"` with `aria-label="Lĩnh vực pháp luật"`; **"Tất cả"** (default, active), **"Dân sự – Gia đình"**, **"Lao động"**, **"Hình sự"**, **"Cư trú"**. `aria-pressed` on each. Wraps to multiple rows below ~480px; no horizontal-scroll-only row.
- Account menu: **"Tài khoản"**, **"Đăng xuất"**.
- Guest header adds a **"Đăng nhập"** text link, underlined by default. `[ASSUMPTION]`
- Toasts (admin/account only): bottom-center mobile, bottom-right desktop, Sonner defaults (~4s, dismissible). Never used for answers.

---

## Screen A — Hỏi đáp

Route `/`; signed-in `user`, `editor`, `admin`. Guest sees variant A0. References: `imports/Main.html`, `imports/Desktop.html`.

### A0 — Guest home (logged out)

**Desktop ≥1280**
- `header`
  - brand mark + **"Căn Cứ"** + tagline **"Hỏi luật, biết rõ phần nào có căn cứ"**
  - clock icon + **"Dữ liệu pháp luật cập nhật đến 01/10/2026"**
  - **"Đăng nhập"** text link, underlined by default `[ASSUMPTION]`
  - "?" help button: **"Giải thích các nhãn tin cậy"** (`aria-label`)
  - domain filters row under a visible **"Lĩnh vực"** overline (`role="group"` `aria-label="Lĩnh vực pháp luật"`)
- `main` (centred, max 720px)
  - H1 **"Bạn muốn tra cứu điều gì?"**
  - subline **"Hỏi bằng lời của bạn. Mỗi ý trả lời đều kèm điều luật để bạn tự kiểm tra."**
  - overline **"CÂU HỎI THƯỜNG GẶP"**
  - four sample buttons:
    - **"Ly hôn thì con 5 tuổi ở với ai?"**
    - **"Nhà mua trước khi cưới có phải chia khi ly hôn không?"**
    - **"Cho bạn vay tiền không có giấy tờ thì có đòi được không?"**
    - **"Bố mất không để lại di chúc thì tài sản chia thế nào?"**
  - legend card `trust-legend`
    - title **"Cách đọc nhãn ở đầu mỗi câu trả lời"**
    - row ✅ **"Đủ căn cứ — mọi ý đều có trong điều luật được trích."**
    - row ⚠️ **"Một phần — có phần chưa tìm thấy căn cứ, được nêu rõ."**
    - row ❌ **"Không đủ căn cứ — hệ thống không đoán, chỉ gợi ý nơi nên hỏi."**
- `footer` composer
  - the same real `<textarea>` as signed in, with the domain filter above it; no login button inside the input
  - send button 52×52, `aria-label="Đăng nhập để gửi câu hỏi"`; pressing it (or Enter) writes the draft and opens G3 — no API call before auth
  - hint under the input: **"Câu hỏi và lĩnh vực bạn chọn sẽ được giữ lại sau khi đăng nhập."**
  - disclaimer **"Thông tin pháp luật, không phải tư vấn pháp lý."**
  - after auth with a held question, return to A with the composer focused, caret at the end, prefilled text scrolled into view; with no question, focus the H1. `[ASSUMPTION]`
  - tapping a sample fills and focuses the composer; sending it takes the same deferred-auth path; after auth it is prefilled, **not auto-sent**. `[ASSUMPTION]`

**Mobile 320–767 (360 target)**
- `header`
  - row 1: brand **"Căn Cứ"**; **"Đăng nhập"** underlined link; "?" help
  - row 2: **"Dữ liệu pháp luật cập nhật đến 01/10/2026"** (can wrap)
  - row 3: domain filters, wrapping to multiple rows below ~480px
- `main` same order: H1, subline, **"CÂU HỎI THƯỜNG GẶP"**, samples, legend.
- `footer` pinned composer + disclaimer.
- No ☰, no account menu, no history.
- At 320px no horizontal page scroll; gutters may reduce to 12px.

### A1 — Signed-in conversation

**Desktop ≥1280 (3 columns: 280 + 512 min + 380 source + 2×24 gutters = 1220, inside content-max 1360)**
- `header` (global, signed in)
  - brand + tagline + date; domain filters; "?" help; account menu
  - no ☰ on desktop
- `left rail` 280px (`history-rail`, persistent)
  - heading **"Lịch sử trò chuyện"**
  - primary-outline button **"Cuộc trò chuyện mới"**
  - conversation list, newest first:
    - first question truncated to two lines
    - date `dd/mm/yyyy`
    - last-answer label: **"Đủ căn cứ"** / **"Một phần"** / **"Không đủ căn cứ"**
    - active item: `primary-tint` background, 3px left primary rule, `aria-current="page"`
    - ⋯ button 44×44 (`aria-label="Tùy chọn cuộc trò chuyện"`) `[ASSUMPTION]`
    - menu **"Xóa cuộc trò chuyện"**
  - privacy line at foot: **"Lịch sử của bạn chỉ bạn xem được. Bạn có thể xóa bất cứ lúc nào."**
  - empty state **"Chưa có cuộc trò chuyện nào."** `[ASSUMPTION]`
- `main` (min 512, reading max 720)
  - empty conversation state: H1 **"Bạn muốn tra cứu điều gì?"**, subline, **"CÂU HỎI THƯỜNG GẶP"**, four samples, legend
  - active conversation:
    - stable H1 (screen or conversation title); trust label is H2; numbered answer sections are H3
    - user bubble (right, primary): question text
    - `answer-status-line` above card: **"Đã tra 4 điều luật · Dựa trên 3 điều luật được trích"**
    - answer card (see Screen B)
    - older turns stacked in order, latest at the bottom
  - composer:
    - textarea placeholder **"Hỏi tiếp…"** (input on desktop)
    - button **"Gửi"** (mobile icon button with `aria-label="Gửi câu hỏi"`)
    - while processing, send stays enabled with `aria-disabled="true"` and announces **"Đang xử lý câu trả lời trước"**; focus stays in the textarea
    - disclaimer **"Thông tin pháp luật, không phải tư vấn pháp lý."**
- `right aside` 380px, growing to 520px only at ≥1440px (`source-viewer`, persistent)
  - empty: **"Chọn một trích dẫn để xem nguồn."** `[ASSUMPTION]`
  - selected: see Screen C

**Two columns 1024–1279**
- `left rail` 280px + `main` min 512px; no persistent source column.
- The source opens as an overlay panel with the same sheet contract as mobile (focus-trapped, Esc/scrim/close, focus returns to the chip).
- Header and content behave as desktop; the reading column keeps its 720px cap.

**Mobile 320–767 (360 target)**
- `header` global with ☰, brand, compact date, "?", account; only one compact row sticky below ~480px
- `main` single column:
  - history is not shown inline; ☰ opens the drawer (Screen H)
  - empty state or conversation as above
  - user bubble max 85%
  - status line
  - answer card
  - composer pinned at the bottom; 48×48 send; disclaimer below
- overlays: history drawer from the left; source bottom sheet; dialogs
- tapping a citation chip opens the bottom sheet; closing returns focus to the chip
- at 320px: fluid single column, wrapping header/filter rows, no fixed minimum widths, no horizontal page scroll

**A2 — Waiting state**
- user bubble appears immediately
- `step-progress` card:
  - step 1 active: **"Đang tra cứu"** (spinner; static processing glyph under reduced motion)
  - step 2 pending: **"Đang soạn câu trả lời"**
  - only these two phase strings are in the `role="status" aria-live="polite"` region
  - below: overline **"ĐIỀU LUẬT ĐANG ĐƯỢC XEM XÉT"** `[ASSUMPTION]`
  - retrieved chips `aria-live="off"`: e.g. **"Điều 81 · Luật HNGĐ 2014"**, **"Điều 82 · Luật HNGĐ 2014"**, **"Điều 116 · Luật HNGĐ 2014"**
  - neutral skeleton lines, no fake prose
- composer editable; send stays enabled with `aria-disabled="true"`, announces **"Đang xử lý câu trả lời trước"**, and focus stays in the textarea
- no claim, gap or answer text anywhere
- the persistent visually hidden polite region announces **"Đã có câu trả lời. Nhãn: …"** when the card arrives

**A3 — Analysis error turn**
- user bubble remains
- inline neutral failure block with `role="alert"` (inside the conversation, not a toast):
  - heading **"Chưa trả lời được, thử lại"**
  - optional cause line: **"Chưa kiểm tra được căn cứ của câu trả lời."** / **"Không tạo được câu trả lời."** / **"Kho văn bản vừa thay đổi trong lúc trả lời."** `[ASSUMPTION]`
  - button **"Thử lại"**
- the persistent polite region also announces the failure
- never a ❌ label, never red trust styling
- turn persists in history

---

## Screen B — Thẻ câu trả lời (3 variants + Version Note)

State of A; no separate route. References: `imports/AnswerFull.html`, `imports/AnswerPartial.html`, `imports/AnswerRefused.html`, `imports/Desktop.html`.

### B1 — ✅ Đủ căn cứ

**All widths**
- `answer-status-line`: check icon + **"Đã tra 4 điều luật · Dựa trên 3 điều luật được trích"**
- `answer-card` (article, `aria-labelledby` the trust heading)
  - `trust-label` header, `ok-tint`:
    - ✅ circle-check glyph (18–24px, `aria-hidden="true" focusable="false"`) + **"Đủ căn cứ"** as an H2
    - supporting sentence **"Mỗi ý dưới đây kèm điều luật được trích để bạn tự đối chiếu."**
    - "?" help button 32–36px visual / 44px hit, `aria-label="Nhãn này nghĩa là gì?"`
  - body paragraphs, 15px/1.6:
    - claim text + citation chip **"Điều 81 k2 · Luật HNGĐ 2014"** (persistent 1px control border)
    - claim text + citation chip **"Điều 82 k2 · Luật HNGĐ 2014"**
  - `exception-callout` (when supplied), `warn-tint`:
    - warning glyph
    - heading **"Ngoại lệ cần lưu ý"**
    - body, e.g. the under-36-month rule with citation chip **"Điều 81 k3 · Luật HNGĐ 2014"** on white
  - footer disclaimer **"Thông tin pháp luật, không phải tư vấn pháp lý. Tình huống cụ thể có thể có ngoại lệ khác — nên hỏi luật sư trước khi quyết định."**
- composer: **"Hỏi tiếp…"** + send

**Desktop**
- the selected citation chip is `aria-pressed="true"` and the right source column shows the cited article
- cards max 720px in the main column
- each citation chip's accessible name includes the full citation and ends **"Mở nguồn"**

**Mobile**
- citation chip is a plain button/link with `aria-haspopup="dialog"` and no pressed state; opens the bottom sheet
- all content full width; no horizontal scroll

### B2 — ⚠️ Một phần

**All widths**
- user bubble: **"Thế anh ấy phải đưa bao nhiêu tiền nuôi con, nộp đơn tốn bao nhiêu?"**
- interpretation box, `surface-muted`:
  - **"Hiểu câu hỏi là:"** (600) + **" (1) mức cấp dưỡng nuôi con sau ly hôn; (2) án phí khi nộp đơn ly hôn."**
- status line: **"Đã tra 6 điều luật · Dựa trên 3 điều luật được trích"**
- `answer-card`
  - `trust-label` header, `warn-tint`:
    - half-circle glyph (`aria-hidden="true" focusable="false"`) + **"Một phần"** as an H2 (canonical; the mockup's **"Trả lời được một phần"** is normalized to this label)
    - supporting sentence **"Có căn cứ về tiền nuôi con. Chưa tìm thấy quy định về án phí."**
    - "?" help button
  - section 1 heading H3: **"1. Tiền nuôi con (cấp dưỡng)"**
    - claim + chip **"Điều 82 k2 · Luật HNGĐ 2014"**
    - claim + chip **"Điều 116 k1 · Luật HNGĐ 2014"**
    - claim + chip **"Điều 116 k2 · Luật HNGĐ 2014"**
  - section 2 heading H3: **"2. Án phí khi nộp đơn ly hôn"**
    - `gap-block`, neutral, 1.5px dashed:
      - search-minus glyph + **"Chưa tìm thấy căn cứ"**
      - **"Không tìm thấy quy định trong các văn bản đã tra cứu về án phí ly hôn. Hệ thống không đưa ra con số khi không có căn cứ."**
      - **"Nên hỏi:"** (600) + **"bộ phận tiếp nhận đơn của Tòa án nơi bạn nộp đơn."**
      - no ❌ glyph, no red
  - footer disclaimer (extended)
- composer: **"Hỏi tiếp…"** + send

**Desktop**
- status line and interpretation box share the compact metadata row when space allows: **"Hiểu câu hỏi là: … · Đã tra 6 điều luật · Dựa trên 3 điều luật được trích"**
- source column shows the selected article (e.g. **"Điều 116 · Luật Hôn nhân và gia đình 2014"**) with the cited clause highlighted

**Mobile**
- interpretation box and status line stack above the card
- citation chips wrap as units; the bottom sheet opens on tap

### B3 — ❌ Không đủ căn cứ

**All widths**
- user bubble: **"Bán mảnh đất nông nghiệp thì phải nộp những loại thuế, phí nào?"**
- status line: **"Đã tra 6 đoạn trong 3 văn bản · Không tìm thấy quy định trong các văn bản đã tra cứu"** (the mockup's **"Không đoạn nào nói về thuế, phí này"** is normalized)
- `answer-card`
  - `trust-label` header, `refuse-tint`:
    - circle-slash glyph (`aria-hidden="true" focusable="false"`) + **"Không đủ căn cứ"** as an H2
    - supporting sentence **"Không tìm thấy quy định trong các văn bản đã tra cứu về thuế, phí khi chuyển nhượng đất."**
    - "?" help button
  - `gap-block`, neutral, 1.5px dashed (refusal body; memlog rule 5):
    - search-minus glyph + **"Không tìm thấy quy định trong các văn bản đã tra cứu, nên hệ thống không đưa ra câu trả lời hay con số nào cho câu hỏi này."**
    - no ❌ glyph, no red
  - suggestions block, neutral:
    - heading **"Bạn nên hỏi"**
    - **"Chi cục thuế hoặc văn phòng đăng ký đất đai nơi có đất"**
    - **"Luật sư hoặc công chứng viên khi làm hợp đồng chuyển nhượng"**
  - disclosure `<details>`:
    - summary **"Hệ thống đã tra những văn bản nào?"**
    - list:
      - **"Bộ luật Dân sự 2015 — các điều về hợp đồng mua bán tài sản"**
      - **"Luật Hôn nhân và gia đình 2014 — tài sản chung, tài sản riêng"**
      - **"Luật Cư trú 2020"**
  - footer disclaimer **"Thông tin pháp luật, không phải tư vấn pháp lý."**
- composer: **"Hỏi câu khác…"** + send

**Desktop**
- no source column is auto-selected because there is no citation; the aside keeps its empty state

**Mobile**
- same stack; no bottom sheet unless a citation exists

### B4 — Version Note (inside B1/B2/B3)

Shown when the backend grounds the answer in an expired/old instrument, or the user explicitly asks under old law.

**All widths**
- `version-note`, `warn-tint`, 3px left rule:
  - title **"Câu trả lời dựa trên văn bản đã hết hiệu lực"** `[ASSUMPTION]`
  - body **"Văn bản [tên văn bản] hết hiệu lực từ [ngày]. Văn bản hiện hành là [tên văn bản]."** `[ASSUMPTION]`; values backend-supplied
  - button **"Hỏi lại với luật hiện hành"** `[ASSUMPTION]`
- the trust label remains whatever the backend assigned; Version Note does not replace it
- citation chip for the old document carries **"Hết hiệu lực"**; source viewer metadata carries **"Hết hiệu lực"**
- the note is persistent, not dismissible

---

## Screen C — Panel / bottom sheet nguồn

Overlay on A; desktop right column. References: `imports/SourceSheet.html`, `imports/Desktop.html`.

### C1 — Desktop right column

**Layout**
- `right aside` 380px at ≥1280, growing to 520px only at ≥1440; white, 1px border, radius 16:
  - header, 16–20px padding:
    - overline **"NGUỒN ĐANG XEM"**
    - title **"Điều 81 · Luật Hôn nhân và gia đình 2014"** as the region heading
    - metadata line: **"Số hiệu 52/2014/QH13"** · **"Hiệu lực từ 01/01/2015"** + status badge **"Còn hiệu lực"**
  - body scroll region: `tabindex="0"`, `role="region"`, `aria-label="Nội dung điều luật"`, visible focus ring, PageUp/PageDown/arrow scrolling; Noto Serif 15px/1.75:
    - article heading **"Điều 81. Việc trông nom, chăm sóc, nuôi dưỡng, giáo dục con sau khi ly hôn"**
    - clause 1
    - clause 2 with `clause-highlight`: **"Khoản được trích: "** visually hidden, then clause text on `highlight` with 3px `highlight-rule` inset rule
    - clause 3
  - footer: outlined button **"Mở PDF gốc tại trang của điều này"**
- empty state: **"Chọn một trích dẫn để xem nguồn."** `[ASSUMPTION]`
- deleted state: **"Tài liệu đã bị xóa"**, no PDF button
- expired state: badge **"Hết hiệu lực"**, article still readable
- selecting another chip updates the column and scrolls it to the top
- at 1024–1279px the source is an overlay panel with the C2 sheet contract, not a persistent column

### C2 — Mobile bottom sheet

**Layout**
- scrim `rgba(20,24,22,0.45)`
- `sheet` from the bottom, max 640px / 90vh, radius 20 20 0 0:
  - drag handle 40×4, `aria-hidden`
  - header:
    - title **"Điều 81 · Luật Hôn nhân và gia đình 2014"** as the dialog heading (`tabindex="-1"` for initial focus)
    - close button 44×44, `aria-label="Đóng"`
    - metadata **"Số hiệu 52/2014/QH13"** · **"Hiệu lực từ 01/01/2015"** + **"Còn hiệu lực"**
  - scrollable body focusable (`tabindex="0"`, `role="region"`, `aria-label="Nội dung điều luật"`, PageUp/PageDown/arrows), Noto Serif, same article and highlighted clause
  - footer button **"Mở PDF gốc tại trang của điều này"** 48px
- `role="dialog"`, `aria-modal="true"`, `aria-labelledby` the title; initial focus on the dialog heading (`tabindex="-1"`) or the close button; focus trapped; Esc/scrim/close dismiss; swipe down allowed but not required; focus returns to the chip
- deleted 404: **"Tài liệu đã bị xóa"** in place of the body, no PDF
- expired: **"Hết hiệu lực"** badge, no red

---

## Screen D — Admin: Tải văn bản lên

Route `/admin/upload`; `editor`/`admin`; designed for desktop, reflows below 1024px. Reference: `imports/AdminUpload.html`.

**Desktop shell**
- `left sidebar` 240px:
  - brand **"Căn Cứ · Quản trị"**
  - nav item **"Văn bản trong kho"** → E
  - nav item **"Tải văn bản lên"** active (`primary-tint` background, primary text)
  - nav item **"Kiểm tra tự động"** `[ASSUMPTION]` → F if it ships; otherwise disabled with no destination (open question)
  - no link to user conversations
- `main` max 1200:
  - H1 **"Tải văn bản lên"**
  - subline **"Bạn chịu trách nhiệm về thông tin khai báo. Văn bản chỉ được dùng để trả lời sau khi xử lý xong."**
  - section **"1. Chọn file"**
    - `admin-dropzone`:
      - upload icon
      - **"Kéo thả PDF vào đây hoặc bấm để chọn"**
      - constraint line **"Chỉ nhận PDF có lớp chữ · tối đa 50 MB"** (normalized from the mockup's 20 MB/300 pages; page cap unresolved)
    - selected-file row: file name, size, **"Bỏ chọn"** `[ASSUMPTION]`
    - rejected-file `error-alert`:
      - **"[tên file] không dùng được. File là bản scan, không có lớp chữ. Hãy dùng bản PDF có chữ, ví dụ tải từ Công báo."**
    - duplicate-file `error-alert` (when the content hash matches an existing document):
      - **"Văn bản này đã có trong kho."** + the existing document title and a link to its row in E `[ASSUMPTION]`
  - `ingest-progress` card (after save):
    - stages:
      - **"Đọc PDF, kiểm tra lớp chữ"**
      - **"Đang tách theo Chương / Điều / Khoản…"**
      - **"Tạo chỉ mục tìm kiếm"**
      - **"Kiểm tra tự động khâu tìm kiếm"**
    - progressbar with `aria-valuetext` naming the active stage
    - failure: **"Xử lý văn bản thất bại"** + **"Thử lại"**
    - success: **"Đã xử lý xong văn bản."** `[ASSUMPTION]`
  - section **"2. Thông tin văn bản (bắt buộc)"**
    - **"Tên văn bản"** — text, required
    - **"Số hiệu"** — text, required
    - **"Loại văn bản"** — select: **"Nghị định"**, **"Luật / Bộ luật"**, **"Thông tư"**, **"Nghị quyết"**, **"Văn bản hợp nhất"**
    - **"Lĩnh vực"** — select: **"Lao động"**, **"Dân sự – Gia đình"**, **"Hình sự"**, **"Cư trú"**, **"Khác"**
    - **"Ngày ban hành"** — date, required
    - **"Ngày có hiệu lực"** — date, required
    - **"Ngày hết hiệu lực"** — date, optional; helper **"Ngày cuối cùng văn bản còn hiệu lực."** `[ASSUMPTION]`
    - **"Thay thế cho"** — optional select/text of an existing document `[ASSUMPTION]`; memlog Journey 2 requires the field, the mockup omits it
    - **"Câu kiểm thử"** — two optional rows, **"Câu kiểm thử 1"** and **"Câu kiểm thử 2"**, each text; helper **"(tùy chọn — câu hỏi kèm Điều đúng, dùng cho kiểm tra tự động)"**; placeholder **"Ví dụ: Lương tối thiểu vùng II là bao nhiêu? → Điều 3"** (memlog requires two test questions; the mockup shows one textarea)
    - no **"Trạng thái hiệu lực"** field: status is computed from the dates (mockup field removed)
  - actions: **"Hủy"** (outlined) and **"Lưu và xử lý"** (primary)
- error state: inline field errors; focus the first invalid field; the form stays filled
- **Mobile/narrow (below 1024px):** sidebar collapsed; upload form stacks single-column; no desktop-only notice; usable at 320px and at 200% zoom

---

## Screen E — Admin: Văn bản trong kho

Route `/admin`; `/admin/documents` redirects here. `editor`/`admin`; designed for desktop, reflows below 1024px. Reference: `imports/AdminDocs.html`.

**Desktop shell**
- `left sidebar` same as D; **"Văn bản trong kho"** active
- `main` max 1200:
  - H1 **"Văn bản trong kho"**
  - subline **"Kho sản phẩm · dữ liệu pháp luật tính đến 01/10/2026."**
  - primary button **"Tải văn bản lên"**
  - `document-table`:
    - columns: **"Văn bản"**, **"Số hiệu"**, **"Lĩnh vực"**, **"Hiệu lực từ"**, **"Trạng thái hiệu lực"**, **"Xử lý"**, visually hidden **"Thao tác"**
    - the scroll wrapper is focusable: `tabindex="0"`, `role="region"`, `aria-label="Bảng văn bản"`, visible focus ring
    - each processed row shows its per-document search-check badge in the document/status area: **"Kiểm tra tìm kiếm: Recall 0,82 → 0,81 ✓ ổn định"**, or **"cần kiểm tra"** `[ASSUMPTION]`; there is no global search-check banner
    - rows, e.g.:
      - **"[Nghị định mới tải lên]"** · **"—"** · **"Dân sự – Gia đình"** · **"—"** · **"Chưa có hiệu lực"** · **"Đang xử lý…"** · trash disabled `[ASSUMPTION]`
      - **"Bộ luật Dân sự 2015"** · **"91/2015/QH13"** · **"Dân sự – Gia đình"** · **"01/01/2017"** · **"Còn hiệu lực"** · **"Sẵn sàng"** · trash
      - **"Luật Hôn nhân và gia đình 2014"** · **"52/2014/QH13"** · **"Dân sự – Gia đình"** · **"01/01/2015"** · **"Còn hiệu lực"** · **"Sẵn sàng"** · trash
      - **"Nghị định hướng dẫn Luật HNGĐ"** · **"126/2014/NĐ-CP"** · **"Dân sự – Gia đình"** · **"15/02/2015"** · **"Còn hiệu lực"** · **"Sẵn sàng"** · trash
      - **"Bộ luật Lao động 2019"** · **"45/2019/QH14"** · **"Lao động"** · **"01/01/2021"** · **"Còn hiệu lực"** · **"Sẵn sàng"** · trash
      - **"Bộ luật Dân sự 2005"** · **"33/2005/QH11"** · **"Dân sự – Gia đình"** · **"01/01/2006"** · **"Hết hiệu lực"** · **"Sẵn sàng"** · trash
      - **"Luật Hôn nhân và gia đình 2000"** · **"22/2000/QH10"** · **"Dân sự – Gia đình"** · **"01/01/2001"** · **"Hết hiệu lực"** · **"Sẵn sàng"** · trash
    - trash button 44×44 (20px visual icon), accessible name includes the title, e.g. **"Xóa văn bản [tên]"** `[ASSUMPTION]`
  - `confirm-dialog` on delete:
    - title **"Xóa văn bản này?"** `[ASSUMPTION]`
    - body **"Văn bản sẽ không còn được dùng để trả lời. Không thể hoàn tác."** `[ASSUMPTION]`
    - buttons **"Hủy"**, **"Xóa văn bản"**
  - empty state **"Chưa có văn bản nào trong kho."** + **"Tải văn bản lên"** `[ASSUMPTION]`
  - loading: skeleton rows with `aria-busy="true"` and visually hidden **"Đang tải…"**
  - error: **"Không tải được danh sách văn bản. Thử lại."** `[ASSUMPTION]`
- **Mobile/narrow (below 1024px):** the table becomes stacked cards with the same columns, per-row check badge and 44×44 trash; the focusable region role stays on the stacked list; no desktop-only notice

---

## Screen F — Optional: Trang kết quả đánh giá

Route `/eval`; `editor`/`admin`; designed for desktop, reflows below 1024px; optional. Read-only. Reference: `imports/AdminDocs.html` (table styling and per-row check badge only; there is no global stability block). `[ASSUMPTION]` The whole screen is a placeholder until the evaluation owner confirms the report schema.

**Desktop shell**
- `left sidebar`; **"Kiểm tra tự động"** active
- `main`:
  - H1 **"Kết quả đánh giá"**
  - subline **"Chỉ đọc. Số liệu từ các lần chạy đánh giá gần nhất."** `[ASSUMPTION]`
  - `eval-table`:
    - columns `[ASSUMPTION]`: **"Lần chạy"**, **"Bộ"**, **"Phiên bản kho"**, **"Ngày"**, **"Recall@5"**, **"Groundedness"**, **"Trạng thái"**
    - the scroll wrapper is focusable: `tabindex="0"`, `role="region"`, `aria-label="Bảng kết quả đánh giá"`, visible focus ring
    - rows example: **"eval-2026-10-19-01"** · **"test"** · **"—"** · **"19/10/2026"** · **"0,81"** · **"—"** · **"Hoàn tất"**
  - no run, edit, delete or export actions
  - empty state **"Chưa có lượt đánh giá nào."**
  - loading: skeleton rows with `aria-busy="true"` and visually hidden **"Đang tải…"**; error **"Không tải được kết quả đánh giá. Thử lại."**
- **Mobile/narrow (below 1024px):** the table becomes stacked cards with the same fields; the focusable region role stays on the stacked list; no desktop-only notice

---

## Screen H — Lịch sử trò chuyện

Rail/drawer on A, no separate route. Reference: memlog only.

### H1 — Desktop left rail

- width 280, white, 1px right border
- header **"Lịch sử trò chuyện"**
- button **"Cuộc trò chuyện mới"**
- item anatomy:
  - first question, max two lines, ellipsis
  - date `dd/mm/yyyy`
  - last-answer label **"Đủ căn cứ"** / **"Một phần"** / **"Không đủ căn cứ"**
  - active: `primary-tint`, 3px left primary rule, `aria-current="page"` on the active item button/link
  - selecting an item moves focus to the conversation heading and announces the conversation title in the persistent polite region
  - ⋯ 44×44, `aria-label="Tùy chọn cuộc trò chuyện"` `[ASSUMPTION]`
  - menu **"Xóa cuộc trò chuyện"**
- list sorted newest first; `[ASSUMPTION]` load more in pages of 20
- privacy line at foot: **"Lịch sử của bạn chỉ bạn xem được. Bạn có thể xóa bất cứ lúc nào."**
- empty state **"Chưa có cuộc trò chuyện nào."** `[ASSUMPTION]`
- loading: skeleton rows with `aria-busy="true"` and visually hidden **"Đang tải…"**
- error loading the list: **"Không tải được lịch sử. Thử lại."** `[ASSUMPTION]`
- error loading a conversation: **"Không tải được cuộc trò chuyện. Thử lại."** with a retry button; the history rail and the selected item stay in place while retrying

### H2 — Mobile drawer

- opened by ☰ in the header
- `sheet` from the left, full height, max 320px wide, scrim
- close button 44×44, `aria-label="Đóng lịch sử"` `[ASSUMPTION]`
- same header, new-conversation button, items, privacy line
- `role="dialog"`, `aria-modal="true"`, `aria-labelledby` the **"Lịch sử trò chuyện"** heading; focus trapped; initial focus on the heading or the close button; Esc/scrim closes; selecting an item closes, returns to A, and moves focus to the conversation heading
- no edge-swipe to open (avoids OS back-gesture conflict) `[ASSUMPTION]`
- delete confirmation:
  - title **"Xóa cuộc trò chuyện này?"** `[ASSUMPTION]`
  - body **"Cuộc trò chuyện và các câu trả lời sẽ bị xóa. Không thể hoàn tác."** `[ASSUMPTION]`
  - buttons **"Hủy"**, **"Xóa cuộc trò chuyện"**

### H3 — Old answer opened from history

- messages load from Supabase; no query re-runs
- above an answer whose `corpus_as_of` predates the current corpus:
  - **"Trả lời ngày 01/10/2026 · dữ liệu đến 01/10/2026"**
  - button **"Hỏi lại với dữ liệu mới"**
- the old answer keeps its original label and citations
- **"Hỏi lại với dữ liệu mới"** adds a new turn; the old answer remains `[ASSUMPTION]`

---

## Screen G1 — Đăng ký

Route `/auth/register`; public. Centred card, max 420px; same desktop and mobile.

**Layout**
- brand mark + **"Căn Cứ"**
- H1 **"Đăng ký"**
- subline **"Tạo tài khoản để lưu lịch sử và hỏi tiếp."** `[ASSUMPTION]`
- fields:
  - **"Email"** — `autocomplete="email"`
  - **"Mật khẩu"** — `autocomplete="new-password"`, helper **"Ít nhất 8 ký tự."**
  - **"Nhập lại mật khẩu"** — `autocomplete="new-password"`
- checkbox: **"Thông tin pháp luật, không phải tư vấn pháp lý"**
- primary button **"Tạo tài khoản"**
- link **"Đã có tài khoản? Đăng nhập"**
- errors:
  - **"Mật khẩu cần ít nhất 8 ký tự"**
  - **"Mật khẩu nhập lại không khớp."** `[ASSUMPTION]`
  - **"Email không hợp lệ."** `[ASSUMPTION]`
  - **"Không tạo được tài khoản. Kiểm tra email hoặc đăng nhập."** `[ASSUMPTION]` (no email enumeration)
  - field errors use `aria-describedby` and `role="alert"`; focus moves to the first invalid field
- submitting: button spinner and `aria-disabled="true"`, focus stays on the button; fields remain visible, no layout shift
- success → G2

---

## Screen G2 — Kiểm tra email

Route `/auth/verify-email`; public. Centred card, max 420px.

**Layout**
- H1 **"Kiểm tra email của bạn"**
- body **"Chúng tôi đã gửi link xác nhận đến [email]."** `[ASSUMPTION]`
- instruction **"Mở link trong email để hoàn tất đăng ký."** `[ASSUMPTION]`
- button **"Gửi lại link"**; while throttled `aria-disabled="true"` with countdown **"Gửi lại sau 60s"** `[ASSUMPTION]`; the status region announces milestones at 30s and 10s, then **"Có thể gửi lại"** when the label returns to **"Gửi lại link"**; server-side rate limit mirrors the UI
- link **"Đổi email"** → G1 `[ASSUMPTION]`
- link **"Về trang đăng nhập"**
- confirmed-link landing: G3 with **"Email đã được xác nhận. Đăng nhập để tiếp tục."** `[ASSUMPTION]`, announced in the persistent polite region
- resend error: **"Chưa gửi lại được. Thử lại sau."** `[ASSUMPTION]`, `role="alert"`

---

## Screen G3 — Đăng nhập

Route `/auth/login`; public. Centred card, max 420px.

**Layout**
- H1 **"Đăng nhập"**
- fields:
  - **"Email"** — `autocomplete="email"`
  - **"Mật khẩu"** — `autocomplete="current-password"`, show/hide button `[ASSUMPTION]`
- primary button **"Đăng nhập"**
- link **"Quên mật khẩu?"** → G4
- link **"Chưa có tài khoản? Đăng ký"** → G1
- errors:
  - credential error **"Email hoặc mật khẩu không đúng"** attached to the form/both fields with `role="alert"` and `aria-describedby`; focus moves to the first field (Email)
  - **"Email chưa được xác nhận, gửi lại link?"** with action → G2
  - **"Link đã hết hạn, yêu cầu link mới"** as a `role="alert"` with a **"Gửi link mới"** action → G4; focus moves to the action
  - session-expired banner: **"Phiên đăng nhập đã hết hạn. Đăng nhập lại để tiếp tục."** `[ASSUMPTION]` as `role="alert"`; focus moves to the H1 on arrival
- return-to notice when a question is held: **"Đăng nhập để tiếp tục câu hỏi của bạn."** `[ASSUMPTION]`, announced in the persistent polite region; the card previews the held question and domain and offers **"Bỏ câu hỏi đã giữ"**
- after success: `user` → A with focus in the composer (held question) or on the H1 (no draft); `editor`/`admin` → E with focus on the H1
- no OAuth, no 2FA buttons

---

## Screen G4 — Quên mật khẩu

Route `/auth/forgot-password`; public. Centred card, max 420px.

**Layout**
- H1 **"Quên mật khẩu"**
- body **"Nhập email đã đăng ký. Chúng tôi sẽ gửi link đặt lại mật khẩu."** `[ASSUMPTION]`
- field **"Email"** — `autocomplete="email"`
- primary button **"Gửi link đặt lại"**
- success (always, whether or not the email exists): **"Nếu email tồn tại, chúng tôi đã gửi link đặt lại mật khẩu."** `[ASSUMPTION]` completion of the memlog's **"Nếu email tồn tại…"** rule; announced in the persistent polite region
- link **"Về trang đăng nhập"**
- error: **"Chưa gửi được link. Thử lại."** `[ASSUMPTION]`, `role="alert"`; never confirm existence

---

## Screen G5 — Đặt mật khẩu mới

Route `/auth/reset-password`; public with a valid link. Centred card, max 420px.

**Layout**
- H1 **"Đặt mật khẩu mới"**
- field: **"Mật khẩu mới"** — `autocomplete="new-password"`, helper **"Ít nhất 8 ký tự."**; no confirm field (the epics allow none on G5; owner-approved 2026-10-23)
- primary button **"Đặt mật khẩu mới"**
- success → G3 with **"Đã đặt mật khẩu mới. Đăng nhập để tiếp tục."** `[ASSUMPTION]`, announced in the persistent polite region
- expired/invalid link: **"Link đã hết hạn, yêu cầu link mới"** as a `role="alert"` with a **"Gửi link mới"** button/link to G4; focus moves to the action
- password under 8 characters: **"Mật khẩu cần ít nhất 8 ký tự"** attached to the field with `aria-describedby`; focus moves to the field
- no email field; the token identifies the account

---

## Screen G6 — Tài khoản

Route `/account`; signed-in. Desktop max 640px; mobile full width.

**Layout**
- `header` global signed-in
- H1 **"Tài khoản"**
- `account-panel`:
  - section **"Email"**: value read-only; helper **"Email dùng để đăng nhập."** `[ASSUMPTION]`
  - section **"Mật khẩu"**: button **"Đổi mật khẩu"** → inline form or G5-style form `[ASSUMPTION]`
    - fields **"Mật khẩu hiện tại"** (`autocomplete="current-password"`), **"Mật khẩu mới"** (`autocomplete="new-password"`), **"Nhập lại mật khẩu mới"** (`autocomplete="new-password"`)
    - button **"Lưu mật khẩu"** `[ASSUMPTION]`
    - success **"Đã đổi mật khẩu."** `[ASSUMPTION]`, announced in the persistent polite region
    - wrong current password: **"Mật khẩu hiện tại không đúng"** attached to the current-password field with `aria-describedby` and `role="alert"`; focus moves to that field
  - section **"Lịch sử trò chuyện"**:
    - privacy line **"Lịch sử của bạn chỉ bạn xem được. Bạn có thể xóa bất cứ lúc nào."**
    - button **"Xóa toàn bộ lịch sử trò chuyện"**
    - dialog: title **"Xóa toàn bộ lịch sử trò chuyện?"** `[ASSUMPTION]`; body **"Tất cả cuộc trò chuyện và câu trả lời sẽ bị xóa. Không thể hoàn tác."**; buttons **"Hủy"**, **"Xóa toàn bộ"**
  - section **"Đăng xuất"**: button **"Đăng xuất"**
  - danger zone:
    - heading **"Xóa tài khoản"**
    - body **"Tài khoản, lịch sử trò chuyện và dữ liệu liên quan sẽ bị xóa. Không thể hoàn tác."** `[ASSUMPTION]`
    - button **"Xóa tài khoản"** (outlined destructive)
    - dialog: title **"Xóa tài khoản?"**; body repeats the consequence + **"Không thể hoàn tác"**; buttons **"Hủy"**, **"Xóa tài khoản"**
    - on success: sign out, redirect to guest home
    - on failure: **"Chưa xóa được tài khoản. Thử lại."** `[ASSUMPTION]`
- link **"Quay lại hỏi đáp"** `[ASSUMPTION]`
- no email-change, no OAuth, no 2FA in Project 3

---

## Cross-screen overlays and notices

### Label help (`trust-legend` in a dialog/sheet)

- title **"Các nhãn tin cậy"** `[ASSUMPTION]`
- three rows (glyphs `aria-hidden="true" focusable="false"`; the label text carries the meaning):
  - ✅ **"Đủ căn cứ — mọi ý đều có trong điều luật được trích."**
  - ⚠️ **"Một phần — có phần chưa tìm thấy căn cứ, được nêu rõ."**
  - ❌ **"Không đủ căn cứ — hệ thống không đoán, chỉ gợi ý nơi nên hỏi."**
- explanatory line `[ASSUMPTION]`: **"Đủ căn cứ nghĩa là mọi ý trong câu trả lời đều có điều luật được trích làm căn cứ. Nhãn này không có nghĩa là câu trả lời đúng cho mọi trường hợp của bạn."**
- full dialog/sheet contract on any surface: `role="dialog"`, `aria-modal="true"`, `aria-labelledby` the **"Các nhãn tin cậy"** heading, trapped focus, initial focus on the heading (`tabindex="-1"`) or close button, Esc/scrim closes, focus returns to the trigger
- close 44×44, `aria-label="Đóng"`

### Offline notice

- inline text: **"Không có kết nối mạng. Câu hỏi của bạn vẫn được giữ."** `[ASSUMPTION]` in `role="status"` (or the persistent polite region); it does not steal focus
- retry appears when online; the retry button is the next normal focus target and focus never leaves the composer draft
- never a ❌ or a cached legal answer

### Session-expired notice

- on G3: **"Phiên đăng nhập đã hết hạn. Đăng nhập lại để tiếp tục."** `[ASSUMPTION]` in `role="alert"`; on arrival focus moves to the H1
- draft restored after sign-in and announced in the persistent polite region

### Permission-denied notice

- when a signed-in `user` opens an admin route (D/E/F): **"Bạn không có quyền truy cập trang này."** `[ASSUMPTION]` in `role="alert"`
- redirect to A (signed-in `user`) or G3 (signed out); focus moves to the destination H1; the notice is not repeated as a toast

### Confirm dialog anatomy

- `AlertDialog`, 45% scrim, white card, radius 16
- title `title` 17/700; body `body` 15/400; consequence line **"Không thể hoàn tác"** where destructive
- buttons right-aligned: **"Hủy"** (outlined), destructive action (solid `destructive`)
- focus starts on **"Hủy"**; Esc cancels; focus returns to trigger
- no auto-confirm, no type-to-confirm `[ASSUMPTION]`

### Empty states

- history: **"Chưa có cuộc trò chuyện nào."**
- source column: **"Chọn một trích dẫn để xem nguồn."**
- documents: **"Chưa có văn bản nào trong kho."**
- eval: **"Chưa có lượt đánh giá nào."**
- all `[ASSUMPTION]`; no illustrations; at most one action
