# Reconcile — 8 hand-built mockups vs `.memlog.md`

- **Workspace:** `F:\RAG\_bmad-output\planning-artifacts\ux-designs\ux-RAG-2026-10-19\`
- **Inputs read in full:** `imports/Main.html`, `AnswerFull.html`, `AnswerPartial.html`, `AnswerRefused.html`, `Desktop.html`, `SourceSheet.html`, `AdminUpload.html`, `AdminDocs.html`; `.memlog.md` (23 entries, updated `2026-10-19T22:56`).
- **Authority rule:** the mockups are the **visual truth**; the memlog is the **behavioral/scope truth**. Where they disagree, **the spines win on conflict**.
- **Method:** every file read fully; all text nodes, `title`, `aria-label`, `placeholder` and `value` strings extracted and deduped; palette audited by hex frequency. Result: **177 distinct short strings / 266 string instances** across the 8 files, excluding the long answer/statutory prose.
- **Reference key:** entries below are positional — **E1** = first bullet in `.memlog.md` (Stakes) through **E23** = last bullet (extra rules a–f). Most relevant: **E2** = 7 principles, **E8** = Journey 1 (Chị Lan), **E9** = Journey 2 (Anh Minh), **E19** = Auth CHỐT, **E20** = Màu CHỐT, **E21** = Lịch sử CHỐT, **E22** = desktop 3 cột, **E23** = extra rules.
- **Scope note:** all mockups are light-only (consistent with **E20**, which supersedes the "dark mode" wording in **E2(7)**). Mobile mockups are fixed 390 px frames; desktop/admin mockups are ~960 px+; no 360 px artifact exists.

---

## 0. Shared visual language (what the 8 files agree on)

**Palette.** The six fixed tokens from **E20** are present and used as intended:

| Token | Value | Where it appears |
|---|---|---|
| App background | `#F4F5F2` | every app frame |
| Body text | `#1B1F1D` | every app frame |
| Primary | `#1F4E79` | brand, primary buttons, send, links, selected chips |
| OK text / tint | `#1E6B50` / `#E7F2EC` | legend icon, ✅ header, "Còn hiệu lực" badge |
| WARN text / tint | `#8A5300` / `#FBF1DC` | ⚠️ header, "Chưa có hiệu lực" badge |
| REFUSE text / tint | `#3D424A` / `#ECEDEF` | ❌ header, "Hết hiệu lực" badge |

The mockups **also introduce a functional palette extension** (not in E20): `#EAF0F6` (citation chip / info badge / current admin nav, 15 uses), `#DCE7F2` (selected citation, 1 use), `#FFF4CF` + `#C99A1C` (highlighted source clause, 2 uses each), `#F5F1E6` + `#5C4A1E` + `#3A321D` (exception callout, 1 use each), `#FCEBEA` + `#F0C4C0` + `#6B1F1A` (admin file-error alert, 1 use each), plus a gray text ramp (`#4A534F`, `#3E4743`, `#2D3532`, `#5B6460`, `#6A726E`, `#22282A`) and a border/surface ramp (`#E2E5E1`, `#C9CFCB`, `#ECEEEB`, `#D5DAD6`, `#DDE1DD`, `#FAFBF9`, `#F7F8F6`, `#ECEEEA`, `#CFE3D7`, `#EED9AE`, `#E3C789`, `#9AA3A0`, `#B8C0BC`, `#D8DADE`, `#C3C7CD`, `#A9CDB9`). `#E9EBE7` is only the letterbox around the 390 px frames (presentation, not a product token).

Some label text uses darker derivatives for contrast on tint: `#17573F` (OK), `#6E4300` (WARN), `#2E3238` (REFUSE), plus `#24453A` and `#4D3814` in sublines. The fixed `#8A5300` and `#3D424A` are still used for icon strokes and legend text.

**Typography.** `Be Vietnam Pro` 400/500/600/700 for UI; `Noto Serif` 400/600 for original legal text (`Desktop` aside and `SourceSheet`). Both are loaded by all consumer files; the two admin files load only Be Vietnam Pro. Sizes observed: brand 16/18/19; h1 24; source title 17; body 14/15; meta 11/12/13; table header 12; table body 14. Legal line-height 1.7–1.75; answer line-height 1.6–1.65.

**Layout / spacing / shape.** Mobile frame 390 px wide, 844 px tall (answer screens 900–1180 px). Desktop content max-width 1360 px, 24 px gutters; center column `flex: 999 1 560px`, source aside `flex: 1 1 380px; max-width: 520px`. Admin sidebar max 260 px; admin main padding 28/32 px. Mobile padding 12–24 px. Card radius 16 px; controls 10–14 px; filter chips 18 px (36 px tall); bottom sheet 20 px top radius. Tap targets: 44 px minimum for icon buttons/nav; 48 px for sample/footer controls; 52 px for the mobile composer/send; 36 px for filter chips.

**Iconography.** Inline SVG only, stroke 1.8–2.2, round caps; no icon library. Brand mark is a scales-of-justice glyph in primary. Icons used: check-circle, half-filled circle, x-circle, clock, search-minus, warning triangle, building/bank, person, upload, trash, chevron/send arrow.

**Accessibility patterns already present (worth lifting into the spines).** `aria-pressed` on filter chips and the selected citation; `aria-current="page"` in admin nav; `aria-label` on every icon button and nav landmark; `role="dialog"` + `aria-modal="true"` + `aria-labelledby` on the source sheet; `role="alert"` on the upload error; `role="progressbar"` with `aria-valuenow/min/max`; screen-reader-only labels for the composer, "Khoản được trích:" and the table action column; native `<details>/<summary>` for the audited-documents disclosure. Reliability labels are always icon + text, never color only — compliant with **E2(4)**.

---

## 1. Per-file inventory

### 1.1 `Main.html` — public / logged-out home (390 × 844)

**Title string:** `Căn Cứ – Trang hỏi đáp`

**Purpose.** Consumer entry screen. It matches almost exactly the logged-out home described in **E19** ("Trang chủ chưa đăng nhập vẫn hiện tên SP + dữ liệu cập nhật + câu hỏi mẫu + chú thích nhãn").

**Layout regions.**
1. White header: brand lockup (scales icon + wordmark + tagline), circular `?` help button, data-freshness row with clock icon, horizontally scrollable domain-filter chips.
2. Scrollable main: h1 + subcopy, 4 sample-question buttons, reliability legend card.
3. White footer: textarea + 52 px primary send button, centered disclaimer.

**Components/patterns.** Brand lockup; 44 px circular help; `aria-pressed` chip row; full-width sample-question buttons; legend card with icon + colored label + explanation; sr-only `<label>`; 2-row textarea; icon-only send; sticky footer.

**Exact UI strings.**
- `Căn Cứ`
- `Hỏi luật, biết rõ phần nào có căn cứ`
- `Giải thích các nhãn tin cậy` (aria-label on `?`)
- `Dữ liệu pháp luật cập nhật đến 01/10/2026`
- Filters: `Tất cả` (selected), `Dân sự – Gia đình`, `Lao động`, `Hình sự`, `Cư trú`
- `Bạn đang gặp chuyện gì?`
- `Hỏi bằng lời của bạn. Mỗi ý trả lời đều kèm điều luật để bạn tự kiểm tra.`
- `Câu hỏi thường gặp`
- `Ly hôn thì con 5 tuổi ở với ai?`
- `Nhà mua trước khi cưới có phải chia khi ly hôn không?`
- `Cho bạn vay tiền không có giấy tờ thì có đòi được không?`
- `Bố mất không để lại di chúc thì tài sản chia thế nào?`
- `Cách đọc nhãn ở đầu mỗi câu trả lời`
- `Đủ căn cứ` — `— mọi ý đều có trong điều luật được trích.`
- `Một phần` — `— có phần chưa tìm thấy căn cứ, được nêu rõ.`
- `Không đủ căn cứ` — `— hệ thống không đoán, chỉ gợi ý nơi nên hỏi.`
- `Câu hỏi của bạn` (sr-only label)
- `Nhập câu hỏi, ví dụ: Tôi muốn ly hôn thì cần làm gì?` (placeholder)
- `Gửi câu hỏi` (aria-label)
- `Thông tin pháp luật, không phải tư vấn pháp lý.`

**Visual details.** Canvas `#F4F5F2`, text `#1B1F1D`, primary `#1F4E79`, white surfaces `#FFFFFF`, borders `#E2E5E1`/`#D5DAD6`/`#DDE1DD`, input surface `#FAFBF9`, input border `#C9CFCB`. Label text colors are the exact fixed values `#1E6B50`, `#8A5300`, `#3D424A`; the legend has **no tinted backgrounds**, only stroke icons on white. Letterbox `#E9EBE7`. Header padding 16/20/12; main 24/20; footer 12/16/16; gaps 20 and 8. Chips 36 px tall, radius 18; sample buttons min 48 px, radius 12; textarea/send 52 px, radius 14; help 44 px circle.

**Notable.** No login/register button, no account icon, no history `☰`, no "Cuộc trò chuyện mới". The composer and all 4 sample buttons look active. The legend calls the middle state `Một phần`, while the answer card calls it `Trả lời được một phần` — internal inconsistency (see C6).

---

### 1.2 `AnswerFull.html` — ✅ answer variant (390 × 1120)

**Title string:** `Câu trả lời – Đủ căn cứ`

**Purpose.** Mobile answer card for a fully grounded answer, with per-statement citations, an exception callout and follow-up suggestions.

**Layout regions.**
1. Compact white header: brand + `Dữ liệu đến 01/10/2026`.
2. Main: right-aligned user bubble; completion status line; answer card; follow-up block.
3. White footer composer.

**Components/patterns.**
- User bubble: right aligned, max 85%, radius `16px 16px 4px 16px`, primary fill.
- Completion provenance line: check icon + `Đã tra … · Đã kiểm tra …`.
- Answer card: white, radius 16, 1 px border; colored label header (icon + label + explanatory subline + 32 px `?` button); body paragraphs with inline clause-level citation pills; exception callout; disclaimer strip.
- Citation pill: link to `SourceSheet.html`, inline-flex, min-height 28 px, radius 8, bg `#EAF0F6`, 12 px semibold.
- Follow-up: two full-width suggestion buttons.

**Exact UI strings.**
- `Căn Cứ`
- `Dữ liệu đến 01/10/2026`
- `Ly hôn thì 2 đứa con 5 tuổi và 9 tuổi của tôi ở với ai?`
- `Đã tra 4 điều luật · Đã kiểm tra căn cứ 3 ý`
- `Đủ căn cứ`
- `Mọi ý dưới đây đều có trong điều luật được trích.`
- `Nhãn này nghĩa là gì?` (aria-label on `?`)
- `Vợ chồng tự thỏa thuận ai trực tiếp nuôi con. Nếu không thỏa thuận được, Tòa án quyết định giao con cho một bên, dựa trên quyền lợi về mọi mặt của con.`
- `Điều 81 k2 · Luật HNGĐ 2014`
- `Con từ đủ 7 tuổi trở lên phải được xem xét nguyện vọng — bé 9 tuổi nhà bạn sẽ được hỏi muốn ở với ai.`
- `Điều 81 k2 · Luật HNGĐ 2014` (second occurrence)
- `Dù con ở với ai, cả bố và mẹ vẫn có quyền và nghĩa vụ trông nom, chăm sóc, nuôi dưỡng, giáo dục con.`
- `Điều 81 k1 · Luật HNGĐ 2014`
- `Ngoại lệ cần lưu ý`
- `Con dưới 36 tháng tuổi được giao cho mẹ trực tiếp nuôi, trừ khi mẹ không đủ điều kiện hoặc bố mẹ có thỏa thuận khác. Hai bé nhà bạn đều trên 36 tháng nên không áp dụng.`
- `Điều 81 k3 · Luật HNGĐ 2014`
- `Thông tin pháp luật, không phải tư vấn pháp lý. Tình huống cụ thể có thể có ngoại lệ khác — nên hỏi luật sư trước khi quyết định.`
- `Có thể bạn muốn hỏi tiếp`
- `Người không nuôi con phải đóng góp tiền nuôi con thế nào?`
- `Sau ly hôn có thể xin đổi người nuôi con không?`
- `Câu hỏi tiếp theo` (sr-only label)
- `Hỏi tiếp…` (placeholder)
- `Gửi câu hỏi` (aria-label)

**Visual details.** ✅ header bg `#E7F2EC`, border `#CFE3D7`, icon `#1E6B50`, label `#17573F`, subline `#24453A`, help border `#A9CDB9`. The exception callout uses **non-palette** `#F5F1E6` bg, `#5C4A1E` heading, `#3A321D` body. Citation pills use **non-palette** `#EAF0F6`. Card border `#E2E5E1`; divider `#ECEEEB`. Spacing: header 12/16, main 20/16, card body 16, gaps 14–16.

**Notable.** Each statement carries its own citation; the exception callout explicitly says it does **not** apply to the user's facts. No version-note/date line (this is treated as a current answer). No source-sheet open state is shown; pills link to it.

---

### 1.3 `AnswerPartial.html` — ⚠️ answer variant (390 × 1180)

**Title string:** `Câu trả lời – Một phần`

**Purpose.** Mobile answer card for a partially grounded answer: one sub-question supported, one not supported.

**Layout regions.**
1. Compact header.
2. Main: user bubble; "Hiểu câu hỏi là:" interpretation strip; completion status line; answer card; footer composer.
3. White footer composer.

**Components/patterns.**
- Right-aligned user bubble.
- Interpretation strip: neutral `#ECEEEA` block, 10/12 padding, radius 10, label `Hiểu câu hỏi là:` + numbered sub-questions.
- Status line.
- ⚠️ answer card: warn header (icon + `Trả lời được một phần` + subline + `?`), numbered sections, citation pills, dashed unsupported block, disclaimer.
- Dashed unsupported block: 1.5 px dashed `#9AA3A0`, bg `#F7F8F6`, radius 12; search-minus icon; heading `Chưa tìm thấy căn cứ`; body; `Nên hỏi:` destination.
- Footer input.

**Exact UI strings.**
- `Căn Cứ`
- `Dữ liệu đến 01/10/2026`
- `Thế anh ấy phải đưa bao nhiêu tiền nuôi con, nộp đơn tốn bao nhiêu?`
- `Hiểu câu hỏi là:`
- `(1) mức cấp dưỡng nuôi con sau ly hôn; (2) án phí khi nộp đơn ly hôn.`
- `Đã tra 6 điều luật · Đã kiểm tra căn cứ 3 ý`
- `Trả lời được một phần`
- `Có căn cứ về tiền nuôi con. Chưa tìm thấy quy định về án phí.`
- `Nhãn này nghĩa là gì?` (aria-label on `?`)
- `1. Tiền nuôi con (cấp dưỡng)`
- `Bố hoặc mẹ không trực tiếp nuôi con có nghĩa vụ cấp dưỡng cho con.`
- `Điều 82 k2 · Luật HNGĐ 2014`
- `Mức cấp dưỡng do hai bên thỏa thuận, dựa trên thu nhập, khả năng thực tế của người cấp dưỡng và nhu cầu thiết yếu của con. Không thỏa thuận được thì yêu cầu Tòa án giải quyết.`
- `Điều 116 k1 · Luật HNGĐ 2014`
- `Khi có lý do chính đáng, mức cấp dưỡng có thể thay đổi theo thỏa thuận hoặc theo quyết định của Tòa án.`
- `Điều 116 k2 · Luật HNGĐ 2014`
- `2. Án phí khi nộp đơn ly hôn`
- `Chưa tìm thấy căn cứ`
- `Không tìm thấy quy định về án phí ly hôn trong các văn bản đã tra cứu. Hệ thống không đưa ra con số khi không có căn cứ.`
- `Nên hỏi:` — `bộ phận tiếp nhận đơn của Tòa án nơi bạn nộp đơn.`
- `Thông tin pháp luật, không phải tư vấn pháp lý. Tình huống cụ thể có thể có ngoại lệ khác — nên hỏi luật sư trước khi quyết định.`
- `Câu hỏi tiếp theo` (sr-only label)
- `Hỏi tiếp…` (placeholder)
- `Gửi câu hỏi` (aria-label)

**Visual details.** ⚠️ header bg `#FBF1DC`, border `#EED9AE`, icon `#8A5300`, label `#6E4300`, subline `#4D3814`, help border `#E3C789`. Unsupported block is neutral, not red — compliant with **E2(5)**. Citation pills `#EAF0F6`. Interpretation strip `#ECEEEA`. Card/divider/borders as above.

**Notable.** Two numbered sections map 1:1 to the two interpreted sub-questions — the interpretation strip and the answer structure reinforce each other. The sentence `Hệ thống không đưa ra con số khi không có căn cứ.` directly implements **E23(d)**. No follow-up suggestions here.

---

### 1.4 `AnswerRefused.html` — ❌ answer variant (390 × 900)

**Title string:** `Câu trả lời – Không đủ căn cứ`

**Purpose.** Mobile refusal card: no grounded answer, suggested places to ask, and an expandable audit of searched documents.

**Layout regions.**
1. Compact header.
2. Main: user bubble; completion status line; refusal card; footer composer.
3. White footer composer.

**Components/patterns.**
- Right-aligned user bubble.
- Status line phrased in retrieval units.
- ❌ answer card: neutral gray header (icon + `Không đủ căn cứ` + subline + `?`), refusal paragraph, `Bạn nên hỏi` box with two icon rows, `<details>` audit disclosure, short disclaimer.
- Footer input with contextual placeholder.

**Exact UI strings.**
- `Căn Cứ`
- `Dữ liệu đến 01/10/2026`
- `Bán mảnh đất nông nghiệp thì phải nộp những loại thuế, phí nào?`
- `Đã tra 6 đoạn trong 3 văn bản · Không đoạn nào nói về thuế, phí này`
- `Không đủ căn cứ`
- `Các văn bản hiện có không quy định về thuế, phí khi chuyển nhượng đất.` **← policy conflict C3**
- `Nhãn này nghĩa là gì?` (aria-label on `?`)
- `Không tìm thấy quy định trong các văn bản đã tra cứu, nên hệ thống không đưa ra câu trả lời hay con số nào cho câu hỏi này.`
- `Bạn nên hỏi`
- `Chi cục thuế hoặc văn phòng đăng ký đất đai nơi có đất`
- `Luật sư hoặc công chứng viên khi làm hợp đồng chuyển nhượng`
- `Hệ thống đã tra những văn bản nào?`
- `Bộ luật Dân sự 2015 — các điều về hợp đồng mua bán tài sản`
- `Luật Hôn nhân và gia đình 2014 — tài sản chung, tài sản riêng`
- `Luật Cư trú 2020`
- `Thông tin pháp luật, không phải tư vấn pháp lý.`
- `Câu hỏi tiếp theo` (sr-only label)
- `Hỏi câu khác…` (placeholder)
- `Gửi câu hỏi` (aria-label)

**Visual details.** ❌ header bg `#ECEDEF`, border `#D8DADE`, icon/label `#3D424A`, label text variant `#2E3238`, help border `#C3C7CD`. No red anywhere — compliant with **E2(5)**. `Bạn nên hỏi` box bg `#F4F5F2` on white; body text `#2D3532`/`#3E4743`. Card border `#E2E5E1`, divider `#ECEEEB`. Short disclaimer (one sentence).

**Notable.** The body uses the mandated refusal phrase verbatim, but the header subline uses `không quy định` (C3). The `<details>` audit list is the only place a mockup exposes what was searched. The listed documents (Civil Code, HNGĐ, Cư trú) are topically unrelated to the land-tax question — treat as filler content, not as a recommended corpus example.

---

### 1.5 `Desktop.html` — desktop ask + source panel (2-column shell)

**Title string:** `Căn Cứ – Desktop`

**Purpose.** Desktop conversation state for the same ⚠️ question, with a persistent source panel showing the selected citation.

**Layout regions.**
1. White global header (max 1360): brand + data date; `aria-label="Lĩnh vực"` filter-chip nav.
2. Content grid (max 1360, padding 24, gap 24): **main** column (min 560) and **aside** source panel (380–520).
3. Main: user bubble (max 70%, right), combined interpretation + status meta line, answer card, composer.
4. Aside: eyebrow `Nguồn đang xem`, source title, metadata + status badge, serif article text with highlighted clause, PDF deep-link button.

**Components/patterns.**
- Global filter chips with `aria-pressed`.
- Combined meta line: `Hiểu câu hỏi là: … · Đã tra … · Đã kiểm tra …` (on mobile these are two separate strips).
- ⚠️ answer card with **text** help button `Nhãn này nghĩa là gì?` (not a 32 px `?`).
- Citation buttons; the active one has `aria-pressed="true"`, 1.5 px primary border, bg `#DCE7F2`, bold.
- Dashed unsupported block.
- Source aside with status badge, Noto Serif article, highlighted clause, outline PDF button.
- Composer with text `Gửi` button (not an icon).

**Exact UI strings.**
- `Căn Cứ`
- `Dữ liệu pháp luật cập nhật đến 01/10/2026`
- `Lĩnh vực` (aria-label)
- Filters: `Tất cả` (selected), `Dân sự – Gia đình`, `Lao động`, `Hình sự`, `Cư trú`
- `Thế anh ấy phải đưa bao nhiêu tiền nuôi con, nộp đơn tốn bao nhiêu?`
- `Hiểu câu hỏi là: (1) mức cấp dưỡng nuôi con sau ly hôn; (2) án phí khi nộp đơn ly hôn · Đã tra 6 điều luật · Đã kiểm tra căn cứ 3 ý`
- `Trả lời được một phần`
- ` — có căn cứ về tiền nuôi con, chưa tìm thấy quy định về án phí.`
- `Nhãn này nghĩa là gì?`
- `1. Tiền nuôi con (cấp dưỡng)`
- `Bố hoặc mẹ không trực tiếp nuôi con có nghĩa vụ cấp dưỡng cho con.`
- `Điều 82 k2 · Luật HNGĐ 2014`
- `Mức cấp dưỡng do hai bên thỏa thuận, dựa trên thu nhập, khả năng thực tế của người cấp dưỡng và nhu cầu thiết yếu của con. Không thỏa thuận được thì yêu cầu Tòa án giải quyết.`
- `Điều 116 k1 · Luật HNGĐ 2014` (active/selected)
- `2. Án phí khi nộp đơn ly hôn`
- `Chưa tìm thấy căn cứ`
- `Không tìm thấy quy định về án phí ly hôn trong các văn bản đã tra cứu.` — `Nên hỏi:` — `bộ phận tiếp nhận đơn của Tòa án nơi bạn nộp đơn.`
- `Thông tin pháp luật, không phải tư vấn pháp lý. Tình huống cụ thể có thể có ngoại lệ khác — nên hỏi luật sư trước khi quyết định.`
- `Câu hỏi tiếp theo` (sr-only label)
- `Hỏi tiếp…` (placeholder)
- `Gửi`
- `Nguồn được trích` (aria-label on aside)
- `Nguồn đang xem`
- `Điều 116 · Luật Hôn nhân và gia đình 2014`
- `Số hiệu 52/2014/QH13`
- `Hiệu lực từ 01/01/2015`
- `Còn hiệu lực`
- `Điều 116. Mức cấp dưỡng`
- `Mở PDF gốc tại trang của điều này`

**Content sample.** The aside reproduces the full text of Điều 116 (clauses 1–2), clause 1 highlighted. Do not copy law text from the mockup; source it from `work/data/fulltext_cache/<file>.txt` per project convention.

**Visual details.** Warn header `#FBF1DC`/`#EED9AE`; icon `#8A5300`; label `#6E4300`; subline `#4D3814`. Source badge `#E7F2EC`/`#17573F`. Citation chips `#EAF0F6`/`#1F4E79`; active chip `#DCE7F2` + 1.5 px `#1F4E79` border. Source highlight `#FFF4CF` with inset 3 px `#C99A1C` bar (non-palette). Aside text `#22282A`, Noto Serif, 15 px/1.75. Dashed block `#9AA3A0` on `#F7F8F6`.

**Notable.** **Only two columns** — no history column, no "Cuộc trò chuyện mới", no account/avatar (C1/C2). The mockup's main+aside are a good template for the right two columns of the mandated 3-column shell. The active citation state is one of the strongest interaction ideas in the set (D4).

---

### 1.6 `SourceSheet.html` — mobile source bottom sheet (390 × 844)

**Title string:** `Xem nguồn – Điều 81`

**Purpose.** Mobile modal source sheet: full article span with the cited clause highlighted, plus a PDF deep link.

**Layout regions.**
1. Dimmed background (answer screen at 60% opacity) + `rgba(20,24,22,0.45)` scrim.
2. Bottom sheet 640 px tall, white, top radius 20, drag handle.
3. Header: article title, 44 px close button, metadata row + status badge.
4. Scrollable serif article body (full span, clauses 1–3) with clause 2 highlighted.
5. Footer: full-width outline `Mở PDF gốc tại trang của điều này`.

**Components/patterns.** `role="dialog"`, `aria-modal="true"`, `aria-labelledby="src-title"`; drag handle; close `aria-label="Đóng"`; status badge; sr-only `Khoản được trích:` before the highlighted clause; Noto Serif body; full-width outline link button.

**Exact UI strings.**
- `Điều 81 · Luật Hôn nhân và gia đình 2014`
- `Đóng` (aria-label)
- `Số hiệu 52/2014/QH13`
- `Hiệu lực từ 01/01/2015`
- `Còn hiệu lực`
- `Điều 81. Việc trông nom, chăm sóc, nuôi dưỡng, giáo dục con sau khi ly hôn`
- `Khoản được trích:` (sr-only)
- `Mở PDF gốc tại trang của điều này`

The body contains verbatim clauses 1–3 of Điều 81; clause 2 is the highlighted one. Again, do not treat the mockup as the source of truth for law text — use the fulltext cache.

**Visual details.** Sheet white; handle `#C9CFCB`; header border `#E2E5E1`; badge `#E7F2EC`/`#17573F`; article `#22282A` Noto Serif 15/1.7; highlight `#FFF4CF` + left bar `#C99A1C`; footer border `#E2E5E1`; outline button border `#C9CFCB`, text primary. Scrim and dimmed backdrop are presentation-only. Title 17/1.4, close 44 px.

**Notable.** This is the only mockup that demonstrates the **article-span evidence page** the project rules require. It only shows the `Còn hiệu lực` state — no `Hết hiệu lực` badge variant. The sr-only `Khoản được trích:` is a good accessibility detail not in the memlog.

---

### 1.7 `AdminUpload.html` — admin upload (screen D, desktop)

**Title string:** `Admin – Tải văn bản lên`

**Purpose.** Admin upload form with file validation, processing progress and mandatory metadata.

**Layout regions.**
1. White sidebar (max 260): brand `Căn Cứ · Quản trị`; nav `Văn bản trong kho`, `Tải văn bản lên` (current, `aria-current="page"`), `Kiểm tra tự động`.
2. Main (padding 28/32): page header; two-column flex-wrap workspace — left file/progress section, right metadata form card.

**Components/patterns.**
- Sidebar nav with primary-tint current state.
- Dropzone: 2 px dashed `#B8C0BC`, 180 px min height, upload icon, primary text, constraints, hidden file input.
- `role="alert"` error card.
- Processing card: filename + `[N] trang`; 4-step ordered list with done (green check), active (primary dashed spinner), pending (gray circle) states; 6 px progress bar at 40%.
- Metadata form: 2-column grid, full-width name and test-question fields, 44 px controls, radius 10.
- Footer actions: `Hủy` (outline) + `Lưu và xử lý` (primary).

**Exact UI strings.**
- `Căn Cứ · Quản trị`
- `Quản trị` (aria-label on nav)
- `Văn bản trong kho`
- `Tải văn bản lên`
- `Kiểm tra tự động`
- `Tải văn bản lên` (h1 — same string as nav item)
- `Bạn chịu trách nhiệm về thông tin khai báo. Văn bản chỉ được dùng để trả lời sau khi xử lý xong.`
- `1. Chọn file`
- `Kéo thả PDF vào đây hoặc bấm để chọn`
- `Chỉ nhận PDF có lớp chữ · tối đa 20 MB và 300 trang`
- `nghi-dinh-scan.pdf không dùng được.` + `File là bản scan, không có lớp chữ. Hãy dùng bản PDF có chữ, ví dụ tải từ Công báo.`
- `[ten-van-ban].pdf`
- `[N] trang`
- `Đọc PDF, kiểm tra lớp chữ`
- `Đang tách theo Chương / Điều / Khoản…`
- `Tạo chỉ mục tìm kiếm`
- `Kiểm tra tự động khâu tìm kiếm`
- `Tiến trình xử lý` (aria-label on progressbar)
- `2. Thông tin văn bản` + `(bắt buộc)`
- `Tên văn bản`; value placeholder `[Tên đầy đủ của văn bản]`
- `Số hiệu`; value placeholder `[Số]/[Năm]/NĐ-CP`
- `Loại văn bản`; options `Nghị định`, `Luật / Bộ luật`, `Thông tư`, `Nghị quyết`, `Văn bản hợp nhất`
- `Lĩnh vực`; options `Lao động`, `Dân sự – Gia đình`, `Hình sự`, `Cư trú`, `Khác`
- `Trạng thái hiệu lực`; options `Tự tính theo ngày hiệu lực`, `Hết hiệu lực`
- `Ngày ban hành`
- `Ngày có hiệu lực`
- `Câu kiểm thử` + `(tùy chọn — câu hỏi kèm Điều đúng, dùng cho kiểm tra tự động)`
- `Ví dụ: Lương tối thiểu vùng II là bao nhiêu? → Điều 3` (placeholder)
- `Hủy`
- `Lưu và xử lý`

**Visual details.** Sidebar white, border `#E2E5E1`; current nav bg `#EAF0F6`, text primary, 600. Primary buttons `#1F4E79`/white. Done step `#1E6B50`; active step primary; pending `#6A726E`; progress track `#E2E5E1`. Error alert bg `#FCEBEA`, border `#F0C4C0`, text `#6B1F1A` — **non-palette red**. Inputs 44 px, radius 10, border `#C9CFCB`; form card radius 14; dropzone radius 14; section gaps 12–20.

**Notable.** No `Thay thế cho` (`replaced_by`) field and no `Ngày hết hiệu lực` (`expiry_date`) field; instead a manual `Trạng thái hiệu lực` select (C4). Only one `Câu kiểm thử` textarea, while E9 says "nhập 2 câu kiểm thử" (minor divergence). Only the in-progress state (40%) is shown; no success/completion state.

---

### 1.8 `AdminDocs.html` — admin document list (screen E, desktop)

**Title string:** `Admin – Văn bản trong kho`

**Purpose.** Admin corpus inventory with a retrieval-health banner and per-document status.

**Layout regions.**
1. Same sidebar; `Văn bản trong kho` is current.
2. Main: page header + primary CTA; green retrieval-health banner; horizontally scrollable table.

**Components/patterns.**
- Sidebar nav with `aria-current="page"`.
- Page header with subtitle and `Tải văn bản lên` CTA (plus icon).
- Health banner: green check, headline, recall detail, `Xem chi tiết` link.
- Table: 7 columns; status badges; row-level delete icon button.
- Badge vocabulary: green `Còn hiệu lực`, warn `Chưa có hiệu lực`, gray `Hết hiệu lực`, blue `Sẵn sàng`, warn `Đang xử lý…`.

**Exact UI strings.**
- `Căn Cứ · Quản trị`
- `Quản trị` (aria-label)
- `Văn bản trong kho` (nav + h1 — same string)
- `Tải văn bản lên` (nav + CTA — same string)
- `Kiểm tra tự động`
- `Kho sản phẩm · dữ liệu pháp luật tính đến 01/10/2026. Bộ đánh giá dùng bản đóng băng riêng, không bị ảnh hưởng khi thêm văn bản.`
- `Kiểm tra tìm kiếm sau lần tải lên gần nhất: ổn định`
- `Recall@5 trên bộ kiểm tra: [0,82] → [0,81] · ngưỡng cảnh báo: giảm quá 3 điểm`
- `Xem chi tiết`
- Table headers: `Văn bản`, `Số hiệu`, `Lĩnh vực`, `Hiệu lực từ`, `Trạng thái hiệu lực`, `Xử lý`, `Thao tác` (sr-only)
- Row 1: `[Nghị định mới tải lên]`, `[Số]/[Năm]/NĐ-CP`, `Lao động`, `[dd/mm/yyyy]`, `Chưa có hiệu lực`, `Đang xử lý…`
- Row 2: `Bộ luật Dân sự 2015`, `91/2015/QH13`, `Dân sự – Gia đình`, `01/01/2017`, `Còn hiệu lực`, `Sẵn sàng`
- Row 3: `Luật Hôn nhân và gia đình 2014`, `52/2014/QH13`, `Dân sự – Gia đình`, `01/01/2015`, `Còn hiệu lực`, `Sẵn sàng`
- Row 4: `Nghị định hướng dẫn Luật HNGĐ`, `126/2014/NĐ-CP`, `Dân sự – Gia đình`, `15/02/2015`, `Còn hiệu lực`, `Sẵn sàng`
- Row 5: `Bộ luật Lao động 2019`, `45/2019/QH14`, `Lao động`, `01/01/2021`, `Còn hiệu lực`, `Sẵn sàng`
- Row 6: `Bộ luật Dân sự 2005`, `33/2005/QH11`, `Dân sự – Gia đình`, `01/01/2006`, `Hết hiệu lực`, `Sẵn sàng`
- Row 7: `Luật Hôn nhân và gia đình 2000`, `22/2000/QH10`, `Dân sự – Gia đình`, `01/01/2001`, `Hết hiệu lực`, `Sẵn sàng`
- `Xóa văn bản` (aria-label on each row delete button; 7 occurrences)

**Visual details.** Badges: `#E7F2EC`/`#17573F` (Còn hiệu lực), `#FBF1DC`/`#6E4300` (Chưa có hiệu lực, Đang xử lý…), `#ECEDEF`/`#3D424A` (Hết hiệu lực), `#EAF0F6`/`#1F4E79` (Sẵn sàng, non-palette info tint). Health banner: white, border `#CFE3D7`, icon `#1E6B50`, headline `#17573F`, detail `#3E4743`. Table header bg `#F7F8F6`; row borders `#ECEEEB`; outer border `#E2E5E1`, radius 14. Table min-width 820 px inside `overflow-x:auto`. Delete buttons 40 × 40, outline.

**Notable.** No pagination, search, filter or sort controls. Delete is a single icon with no confirmation (risk). The health banner and the `Kiểm tra tự động` nav item are the only hints of screen **F**. The governance microcopy about the frozen evaluation set is a strong addition (D5).

---

## 2. Adoption map

### 2.1 Mockup → spine section / screen

| Mockup | Primary screen(s) | Spine section(s) it should inform | Adopt as-is / adapt |
|---|---|---|---|
| `Main.html` | **A** Hỏi đáp (mobile, logged-out/home) | EXPERIENCE: Journey 1 entry, Voice & Tone, home flow; DESIGN: header, chips, legend, composer | Adopt layout, tagline, legend and sample-question pattern. **Add** login/register CTA and auth gate; do **not** adopt "active composer while logged out" verbatim. |
| `AnswerFull.html` | **B** ✅ variant; **C** trigger | DESIGN: answer-card anatomy, label header, citation pill, exception callout; EXPERIENCE: grounded-answer reading flow | Adopt card anatomy, per-statement citations, exception verdict. Decide whether to promote follow-up suggestions. |
| `AnswerPartial.html` | **B** ⚠️ variant | DESIGN: warn header, numbered sections, dashed unsupported block; EXPERIENCE: multi-part interpretation | Adopt interpretation strip and dashed neutral block. Resolve canonical WARN label. |
| `AnswerRefused.html` | **B** ❌ variant | DESIGN: neutral refuse header, suggestion box, `<details>` audit; EXPERIENCE: refusal flow | Adopt layout and audit disclosure; **rewrite** the header subline (`không quy định` → mandated phrase). |
| `Desktop.html` | **A** desktop; **B** ⚠️ desktop; **C** desktop | DESIGN: desktop shell, source aside, citation active state; EXPERIENCE: desktop reading flow | Adopt the center + right columns and the active-citation behavior. **Add** the left history column mandated by E22. |
| `SourceSheet.html` | **C** mobile | DESIGN: bottom-sheet anatomy, evidence highlight, source metadata; EXPERIENCE: source inspection | Adopt full-article span + clause highlight + close/scrim + PDF button. Add `Hết hiệu lực` state. |
| `AdminUpload.html` | **D** Admin Upload | DESIGN: admin shell, form grid, dropzone, progress checklist; EXPERIENCE: Journey 2 upload flow | Adopt shell, dropzone, error guidance, processing pattern. **Add** `Thay thế cho` + `Ngày hết hiệu lực`; revisit manual status select. |
| `AdminDocs.html` | **E** Admin document list; hint for **F** | DESIGN: table, badges, health banner; EXPERIENCE: corpus governance | Adopt table/badges/banner. Add empty state, search/filter, pagination if in scope. |

### 2.2 Screen coverage matrix (memlog A–H, G1–G6)

| Screen | Memlog name | Mockup coverage | Verdict |
|---|---|---|---|
| **A** | Hỏi đáp (chính) | `Main.html`, `Desktop.html`, `AnswerFull/Partial/Refused.html` | **Strong** for home + 3 answer states; waiting/error states absent |
| **B** | Thẻ câu trả lời 3 biến thể + Version Note | `AnswerFull`, `AnswerPartial`, `AnswerRefused` | **3 variants strong; Version Note absent** |
| **C** | Panel/bottom sheet nguồn | `SourceSheet.html` (mobile), `Desktop.html` aside (desktop) | **Strong**; expired-document state absent |
| **D** | Admin Upload | `AdminUpload.html` | **Strong layout; data-model fields missing** |
| **E** | Admin Danh sách văn bản | `AdminDocs.html` | **Strong**; no empty/search/filter/pagination |
| **F** | (optional) Trang kết quả đánh giá | none | **None**; only the AdminDocs banner + `Kiểm tra tự động` nav hint |
| **G1** | Đăng ký | none | **None** |
| **G2** | Kiểm tra email | none | **None** |
| **G3** | Đăng nhập | none | **None** |
| **G4** | Quên MK | none | **None** |
| **G5** | Đặt MK mới | none | **None** |
| **G6** | Tài khoản | none | **None** |
| **H** | Lịch sử | none | **None**; Desktop lacks the third column, mobile lacks `☰` |

---

## 3. Conflicts with the memlog

> Every conflict below is resolved in favor of the spines. The mockups are evidence of intent, not authority over a CHỐT decision.

### C1 — Desktop is 2 columns; memlog mandates 3
- **Mockup:** `Desktop.html` has exactly two content columns: a main conversation column (`flex: 999 1 560px`) and a source aside (`flex: 1 1 380px; max-width: 520px`). There is no history column, no "Cuộc trò chuyện mới" button, no conversation list.
- **Memlog:** **E22** — "Desktop đổi 2 cột → 3 cột: lịch sử | hỏi đáp | nguồn." **E21** specifies the history column anatomy (first question truncated + date + last label; `Cuộc trò chuyện mới`; old-answer version note).
- **Impact:** high — desktop shell architecture and the H screen.
- **Resolution:** **spines win.** Build 3 columns; reuse `Desktop.html` for the center conversation and right source panel only. Add a left history column (~260–300 px) and specify how the 1360 px max width is re-budgeted.

### C2 — Mandatory auth has no UI anywhere
- **Mockup:** no login, register, account, avatar, logout or user-menu affordance in **any** of the 8 files. `Main.html` shows the logged-out home content and an active composer/sample buttons with no gate. `Desktop.html` and the answer screens have no account entry point. No mobile `☰` history entry.
- **Memlog:** **E19** — login is mandatory to ask; after login, user → Q&A, editor/admin → `/admin`; logged-out home still shows product name + data date + sample questions + label legend; clicking a sample question or the input → login/register then return to the exact question. **E22** adds "Auth hiển thị tốt cả hai." **E21** adds the mobile `☰` drawer and desktop history column.
- **Impact:** high — affects every screen and the G1–G6 flow.
- **Resolution:** **spines win.** Keep `Main.html` as the logged-out home *shell*, but add a visible `Đăng nhập` / `Đăng ký` CTA; gate sample questions and the composer, preserving the typed question through auth; add an account menu/avatar on desktop and mobile; add the history entry points.

### C3 — Refusal header uses forbidden "không quy định" wording
- **Mockup:** `AnswerRefused.html` header subline: `Các văn bản hiện có không quy định về thuế, phí khi chuyển nhượng đất.`
- **Memlog:** **E2(3)** — never write "luật không quy định"; the only allowed refusal text is `Không tìm thấy quy định trong các văn bản đã tra cứu`. This is also a hard project rule in `AGENTS.md`.
- **Impact:** high — product/legal policy violation, not a style preference. The card body already uses the correct phrase; only the header subline is wrong.
- **Resolution:** **spines win.** Rewrite the header subline to the mandated phrase (e.g., `Không tìm thấy quy định về thuế, phí khi chuyển nhượng đất trong các văn bản đã tra cứu.`) and add a lint/review check for the forbidden phrase in all microcopy.

### C4 — Admin upload cannot express the effective-status data model
- **Mockup:** `AdminUpload.html` has no `Thay thế cho` (`replaced_by`) field and no `Ngày hết hiệu lực` (`expiry_date`) field. It instead offers a manual `Trạng thái hiệu lực` select with `Tự tính theo ngày hiệu lực` / `Hết hiệu lực`.
- **Memlog / conventions:** **E9** — the upload form is mandatory and includes an ô `Thay thế cho`. The project convention computes effective status from `effective_date` / `expiry_date` / `replaced_by` at `question_date`; it never reads a stored status/role column. **E23** also requires expired documents to show `Hết hiệu lực`.
- **Impact:** high — the admin form cannot create the data needed for correct effective-status computation or replacement chains.
- **Resolution:** **spines win.** Add `Ngày hết hiệu lực` and `Thay thế cho`; derive status from dates/replacement and show it read-only (or keep `Tự tính theo ngày hiệu lực` as the default with no manual override unless the data model explicitly allows one).

### C5 — Palette extension beyond the fixed E20 palette
- **Mockup:** the six fixed tokens are honored, but the mockups add `#EAF0F6` (citation/info/current-nav, 15 uses), `#DCE7F2` (selected citation), `#FFF4CF` + `#C99A1C` (source highlight), `#F5F1E6` + `#5C4A1E` + `#3A321D` (exception callout), `#FCEBEA` + `#F0C4C0` + `#6B1F1A` (admin error), and a large gray/border ramp.
- **Memlog:** **E20** — "Màu (CHỐT)" lists only bg, text, primary and the three label tint/text pairs. Any other color is a deviation.
- **Impact:** medium — token governance and AA verification. The exception callout's beige is visually close to the WARN tint `#FBF1DC` and could be misread as a reliability signal; the red admin error is not a reliability label but is outside the palette.
- **Resolution:** **spines win.** Either (a) promote the functional accents to named tokens in DESIGN.md with explicit AA checks (`--info-tint #EAF0F6`, `--info-tint-strong #DCE7F2`, `--citation-highlight #FFF4CF` / `--citation-highlight-bar #C99A1C`, `--note-tint #F5F1E6`, `--error-tint #FCEBEA`), or (b) replace them with palette derivatives. Do not let the exception callout compete semantically with the WARN label.

### C6 — WARN label is named two different ways
- **Mockup:** `Main.html` legend says `Một phần`; `AnswerPartial.html` and `Desktop.html` headers say `Trả lời được một phần`; the `AnswerPartial.html` tab title says `Câu trả lời – Một phần`.
- **Memlog:** **E2(2)** fixes only the positive label (`Đủ căn cứ`) and prohibits `Chính xác`; it does not choose the WARN/REFUSE strings. **E1** and **E8** use ✅/⚠️/❌ informally.
- **Impact:** medium — the same reliability state must be named identically in the legend, answer header, history item and accessibility labels.
- **Resolution:** **spines decide.** Pick one canonical WARN string and use it everywhere; keep `Chưa tìm thấy căn cứ` as the *sub-block* heading (a different concept from the card-level label).

### C7 — "2 câu kiểm thử" vs one textarea
- **Mockup:** `AdminUpload.html` has a single `Câu kiểm thử` textarea (rows 3) with one example.
- **Memlog:** **E9** — "nhập 2 câu kiểm thử".
- **Impact:** low–medium — affects the automated retrieval-check input shape.
- **Resolution:** **spines win.** Specify either two explicit test-question fields or a repeatable list; do not rely on a single free-text area if the check expects two pairs.

### Minor divergences (not full conflicts)
- **Citation granularity.** **E8** describes the chip as `[Điều 81 · Luật HNGĐ 2014]` (article-level); mockups use clause-level `Điều 81 k2 · Luật HNGĐ 2014`. The clause-level chip pairs well with the article-span source sheet and should be confirmed as the canonical format.
- **Dark mode.** **E2(7)** mentions dark mode, but **E20** CHỐT is light-only until after Project 3. Mockups are light-only; treat E20 as superseding.
- **360 px.** **E2(7)/E22** require 360 px support; mockups are fixed 390 px. This is a coverage gap, not a contradiction.
- **Domain filter chips.** The `Tất cả / Dân sự – Gia đình / Lao động / Hình sự / Cư trú` chip row is not in the memlog; it is an addition, not a contradiction.
- **Recall numbers.** `Recall@5 0,82 → 0,81` in AdminDocs is an admin diagnostic, not a user-facing confidence percentage, so it does not violate **E2(2)**. Keep it out of consumer screens.

### Positive compliance notes (no action needed)
- Admin mockups contain **no user-chat reading screen** — matches **E21** ("Admin KHÔNG có màn hình đọc chat người dùng", the point to tell the panel).
- Admin mockups are **desktop-only** — matches **E22** ("Admin chỉ desktop").
- No user-facing percentage confidence and no `Chính xác` wording — matches **E2(2)**.
- All three answer headers and the home legend use **icon + text**, never color alone — matches **E2(4)**.
- The unsupported blocks are **neutral/dashed, never red** — matches **E2(5)**. The only red is the admin file-error alert, which is not a reliability label.
- The refusal **body** uses the mandated phrase verbatim; only the header subline does not (C3).

---

## 4. Dropped qualitative ideas (present in mockups, not captured in the memlog)

Use these as a promotion menu. ★ marks the five with the highest product value. "Disposition" is a suggestion only; the owner decides.

### 4.1 Microcopy and trust signals

| ID | Idea / exact text | Source | Why it matters | Suggested disposition |
|---|---|---|---|---|
| **D1 ★** | `Hiểu câu hỏi là:` + numbered decomposition of a multi-part question | `AnswerPartial.html`, `Desktop.html` | Makes the system's interpretation visible, so a partial answer is understandable rather than surprising; directly supports multi-part questions in the corpus. | **Promote** to EXPERIENCE (answer-reading flow) and the answer-card spec. |
| **D2 ★** | Completion provenance line `Đã tra 4 điều luật · Đã kiểm tra căn cứ 3 ý` (and the refusal variant `Đã tra 6 đoạn trong 3 văn bản · Không đoạn nào nói về thuế, phí này`) | `AnswerFull`, `AnswerPartial`, `Desktop`, `AnswerRefused` | Gives a concrete, non-percentage account of work done; reinforces trust without violating **E2(2)**. | **Promote** as a standard answer meta line; define exact counts per variant. |
| **D3 ★** | `Hệ thống đã tra những văn bản nào?` expandable audit list with per-document scope notes | `AnswerRefused.html` | Makes a refusal auditable and falsifiable; stronger than a generic apology. | **Promote** to the refusal card, with document names/scopes generated from the retrieval trace. |
| D4 | `Ngoại lệ cần lưu ý` callout with an explicit applicability verdict (`Hai bé nhà bạn đều trên 36 tháng nên không áp dụng.`) | `AnswerFull.html` | The memlog mentions "✅ kèm Ngoại lệ" (E8), but not the verdict that tells the user whether the exception applies. | **Promote** the verdict pattern; decide whether the beige treatment gets its own note token. |
| D5 | `Bạn nên hỏi` escalation box with concrete destinations and icons (`Chi cục thuế hoặc văn phòng đăng ký đất đai…`, `Luật sư hoặc công chứng viên…`) | `AnswerRefused.html`, `AnswerPartial.html` | Turns a dead end into a next step; the memlog's "gợi ý nơi nên hỏi" is a principle, not a component. | **Promote** as a component; keep destination content curated. |
| D6 | Home tagline `Hỏi luật, biết rõ phần nào có căn cứ`; h1 `Bạn đang gặp chuyện gì?`; subcopy `Hỏi bằng lời của bạn. Mỗi ý trả lời đều kèm điều luật để bạn tự kiểm tra.` | `Main.html` | Sets a calm, non-legalistic tone consistent with **E1/E2(1)**. | **Promote** to Voice & Tone; it is the clearest expression of the product promise. |
| D7 | Two disclaimer lengths: short `Thông tin pháp luật, không phải tư vấn pháp lý.` vs long `…Tình huống cụ thể có thể có ngoại lệ khác — nên hỏi luật sư trước khi quyết định.` | short: `Main`, `AnswerRefused`; long: `AnswerFull`, `AnswerPartial`, `Desktop` | Placement rule is unclear in the memlog; the long form belongs under substantive answers, the short form on home/refusal. | **Promote** a placement rule; keep the signup checkbox string short (**E19**). |
| D8 | Contextual composer placeholders: `Nhập câu hỏi, ví dụ: Tôi muốn ly hôn thì cần làm gì?` / `Hỏi tiếp…` / `Hỏi câu khác…` | `Main`, answer screens, `AnswerRefused` | The refusal screen invites a *different* question rather than a follow-up — a small but deliberate recovery cue. | **Promote** as microcopy variants. |
| D9 | `Có thể bạn muốn hỏi tiếp` with two suggested follow-up questions | `AnswerFull.html` | Keeps the user moving after a successful answer; not in the memlog. | **Promote** if question suggestions can be generated safely; otherwise defer. |
| D10 | `Nguồn đang xem` eyebrow and source metadata `Số hiệu 52/2014/QH13` · `Hiệu lực từ 01/01/2015` · badge `Còn hiệu lực` | `Desktop.html`, `SourceSheet.html` | Makes the source panel self-explanatory and gives provenance at a glance. | **Promote** to the source-panel spec. |

### 4.2 Interaction and behavior

| ID | Idea | Source | Why it matters | Suggested disposition |
|---|---|---|---|---|
| **D11 ★** | Citation chip active/selected state: `aria-pressed="true"`, 1.5 px primary border, `#DCE7F2` bg, bold; the source panel switches to the selected article | `Desktop.html` | Clear cause-and-effect between a statement and its source; the memlog only says a source panel exists. | **Promote** as the desktop citation interaction. |
| D12 | Source sheet details: drag handle, 40 px grabber, 640 px height, scrim `rgba(20,24,22,0.45)`, 44 px close, sr-only `Khoản được trích:` | `SourceSheet.html` | Completes the mobile source-inspection pattern; the sr-only label is an accessibility win. | **Promote** to the source-sheet spec. |
| D13 | Responsive help affordance: 32 px `?` icon on mobile vs text button `Nhãn này nghĩa là gì?` on desktop | answer screens vs `Desktop.html` | Keeps the label explanation discoverable without wasting mobile width. | **Promote** as a responsive rule. |
| D14 | Domain filter chip row with `aria-pressed`; horizontally scrollable on mobile, inline on desktop | `Main.html`, `Desktop.html` | Implies a browse/filter mode that the memlog does not define. | **Decide scope**; if not in scope, remove the chips rather than shipping dead controls. |
| D15 | `<details>` disclosure for the audited-document list | `AnswerRefused.html` | Native, accessible, no JS; good default for secondary transparency. | **Promote** with D3. |
| D16 | Admin upload progress checklist with done/active/pending states + `role="progressbar"` at 40% | `AdminUpload.html` | Makes the ~1-minute processing wait legible; matches E9's pipeline stages. | **Promote**; add the completion state. |

### 4.3 Admin content and governance

| ID | Idea | Source | Why it matters | Suggested disposition |
|---|---|---|---|---|
| **D17 ★** | `Kho sản phẩm · dữ liệu pháp luật tính đến 01/10/2026. Bộ đánh giá dùng bản đóng băng riêng, không bị ảnh hưởng khi thêm văn bản.` | `AdminDocs.html` | Explains the corpus-vs-frozen-eval separation (FR-29) directly in the UI; protects the owner's thesis claim. | **Promote** to admin copy and the E screen. |
| D18 | Health banner `Kiểm tra tìm kiếm sau lần tải lên gần nhất: ổn định` + `Recall@5 … ngưỡng cảnh báo: giảm quá 3 điểm` + `Xem chi tiết` | `AdminDocs.html` | Turns the Journey 2 recall badge into a persistent operational signal. | **Promote**; confirm the 3-point threshold. |
| D19 | Status badge vocabulary: `Còn hiệu lực`, `Chưa có hiệu lực`, `Hết hiệu lực`, `Sẵn sàng`, `Đang xử lý…` | `AdminDocs.html` | A complete, reusable status language; the memlog only mentions `Hết hiệu lực`. | **Promote** as admin status tokens (separate from reliability labels). |
| D20 | Upload responsibility line `Bạn chịu trách nhiệm về thông tin khai báo. Văn bản chỉ được dùng để trả lời sau khi xử lý xong.` | `AdminUpload.html` | Sets an editor-accountability expectation before the form. | **Promote** to Voice & Tone (admin). |
| D21 | PDF constraints `Chỉ nhận PDF có lớp chữ · tối đa 20 MB và 300 trang` | `AdminUpload.html` | Concrete acceptance criteria absent from the memlog; needed for validation. | **Promote** (confirm the numbers with the corpus owner). |
| D22 | Test-question example format `Ví dụ: Lương tối thiểu vùng II là bao nhiêu? → Điều 3` | `AdminUpload.html` | Shows the expected question→article pairing format. | **Promote** as helper text. |
| D23 | Admin nav label `Kiểm tra tự động` and its position as a third nav item | `AdminUpload.html`, `AdminDocs.html` | The only concrete hint at screen **F**; may indicate an intended admin check page. | **Decide** whether F is in scope; if not, remove the nav item. |
| D24 | Table column order `Văn bản · Số hiệu · Lĩnh vực · Hiệu lực từ · Trạng thái hiệu lực · Xử lý` and row-level delete icon | `AdminDocs.html` | A concrete first-pass information architecture for E. | **Adopt with review**: add confirmation, search/filter and an empty state. |

### 4.4 Layout, token and accessibility details

| ID | Idea | Source | Suggested disposition |
|---|---|---|---|
| D25 | Desktop max 1360 px; center 560 px min; source aside 380–520 px; 24 px gutters | `Desktop.html` | **Promote** as layout tokens; re-budget for the third history column. |
| D26 | Mobile tap-target scale: 44 px icon buttons, 48 px primary actions, 52 px composer, 36 px chips | all mobile files | **Promote** to DESIGN.md. |
| D27 | Shape scale: 16 px cards, 14 px inputs/composer, 12 px buttons/cards, 10 px admin controls, 18 px filter chips, 20 px sheet | all files | **Promote** to DESIGN.md. |
| D28 | Inline SVG icon system, stroke 1.8–2.2, scales-of-justice brand mark | all files | **Promote** as the icon direction (Lucide-compatible shapes). |
| D29 | Accessibility specification set: `aria-pressed`, `aria-current`, `aria-modal`, `role="alert"`, `role="progressbar"`, sr-only labels, `<details>` | all files | **Promote** to EXPERIENCE.md as mandatory patterns. |
| D30 | Functional color tokens outside E20 (`#EAF0F6`, `#DCE7F2`, `#FFF4CF`/`#C99A1C`, `#F5F1E6`, error red, gray ramp) | all files | **Decide**: promote deliberately with AA checks or replace (see C5). |

---

## 5. Gaps (memlog decisions with no mockup coverage)

### 5.1 Screen-level gaps
- **F — Trang kết quả đánh giá (optional):** no mockup. Only the `AdminDocs.html` health banner (`Xem chi tiết`) and the `Kiểm tra tự động` nav item imply it.
- **G1 — Đăng ký:** no mockup. Needs email, password ≥ 8 chars, repeat, checkbox `Thông tin pháp luật, không phải tư vấn pháp lý`, email-confirmation step (**E19**).
- **G2 — Kiểm tra email:** no mockup. Needs resend with a 60-second wait (**E19**).
- **G3 — Đăng nhập:** no mockup. Needs email/password, forgot-password link, register link (**E19**).
- **G4 — Quên MK:** no mockup. Needs the non-disclosure message `Nếu email tồn tại…` (**E19**).
- **G5 — Đặt MK mới:** no mockup (**E19**).
- **G6 — Tài khoản:** no mockup. Needs change password, logout, delete account + all history via the service-role API, and `Không thể hoàn tác` confirmation (**E19**, **E21**).
- **H — Lịch sử:** no mockup. Missing the mobile `☰` drawer, the desktop left column, `Cuộc trò chuyện mới`, the item anatomy (first question + date + last label), the `⋯` per-conversation delete, the privacy line `Lịch sử của bạn chỉ bạn xem được. Bạn có thể xóa bất cứ lúc nào.`, and the old-answer version note (**E21**, **E23(f)**).

### 5.2 State-level gaps (within covered screens)
- **Waiting/processing state:** no mockup of `Đang tra cứu → Đang kiểm tra căn cứ`; no proof that no text streams before verification (**E2(6)**, **E23(a)**).
- **Error state:** no mockup of `Chưa trả lời được, thử lại`; no proof that ❌ is never used for infrastructure errors, and no retry affordance on a saved failed turn (**E23(b)**).
- **Version Note:** no mockup of `Trả lời ngày ... · dữ liệu đến ...` or `Hỏi lại với dữ liệu mới` on an old answer (**E21**).
- **Expired-document state:** only `Còn hiệu lực` is shown. Missing the `Hết hiệu lực` badge on the citation chip and in the source sheet (**E23(c)**).
- **Auth error/security microcopy:** none of `Email hoặc mật khẩu không đúng`, `Email chưa được xác nhận, gửi lại link?`, `Link đã hết hạn, yêu cầu link mới`, `Mật khẩu cần ít nhất 8 ký tự`; no session-expiry return-to-login preserving the draft (**E19**, **E23(e)**).
- **History deletion / account deletion:** no confirmation surfaces (**E21**, **E19**).
- **Logged-out gating flow:** no mockup of sample/input → login/register → return to the exact question (**E19**).
- **360 px:** no artifact proves the 360 px minimum (**E2(7)**, **E22**).
- **Admin upload completion/success, empty, duplicate and replacement states:** only the 40% in-progress state is shown; no completed state, no duplicate detection, no replacement chain visualization (**E9**, **C4**).
- **Admin role management:** no UI for assigning `user` / `editor` / `admin` (**E19**).
- **Admin docs empty/search/filter/pagination:** no states (**E** screen completeness).
- **Hover/focus-visible states:** the mockups define only link hover `#163A5C`; no button hover, focus ring, disabled state or loading state. These must be specified in the spines.
- **Dark mode:** not a gap under **E20** (light-only CHỐT), but note **E2(7)** still says dark mode; keep the supersession explicit in the spines.

---

## 6. Owner decisions surfaced by this reconciliation

1. **Desktop shell:** confirm the 3-column budget (history | chat | sources) and the width of the history column; `Desktop.html` only proves the right two columns.
2. **Auth entry points:** where `Đăng nhập` / `Đăng ký` / account menu live on mobile and desktop, and how the return-to-question flow is presented.
3. **Canonical WARN label:** `Một phần` or `Trả lời được một phần` (C6).
4. **Admin data model:** add `Thay thế cho` and `Ngày hết hiệu lực`; decide whether the manual `Trạng thái hiệu lực` select survives (C4).
5. **Palette:** promote the functional accents (`#EAF0F6`, `#DCE7F2`, `#FFF4CF`/`#C99A1C`, `#F5F1E6`, error red) to named tokens with AA checks, or replace them (C5).
6. **Promotion menu:** decide on D1–D5 first (`Hiểu câu hỏi là`, provenance line, audited-documents disclosure, exception verdict, `Bạn nên hỏi`), then the rest of section 4.
7. **Citation format:** clause-level (`Điều 81 k2`) vs article-level (`Điều 81`) chips.
8. **Scope:** are the domain filter chips and the optional F screen in scope, or should they be removed from the spines?
