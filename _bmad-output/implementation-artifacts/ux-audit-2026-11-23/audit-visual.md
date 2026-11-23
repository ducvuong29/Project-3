# Audit giao diện web/ (Căn Cứ) theo quy trình unslop

Ngày: 2026-11-23. Chỉ audit, không sửa file dự án. Giới hạn: /admin, /admin/documents, /admin/upload, /account redirect về /auth/login (không có phiên đăng nhập, không có backend), nên các màn đó chỉ đánh giá qua code. Màn trả lời (answer card) cũng không render được thật (không có backend); đối chiếu qua code + mockup HTML trong DESIGN.md.

## 1. Kết luận (5 dòng)

1. Mức slop: LIGHT (nhẹ). Không có gradient, glow, blob, chữ gradient, pulse trang trí, uppercase tracking. Hệ token (lint-tokens, Tailwind palette bị xóa) rất kỷ luật.
2. Nhưng "xấu" vì ngược lại: giao diện là shadcn mặc định + bảng màu gần như xám/trắng, KHÔNG có đặc trưng riêng ("template check" fail: đổi tên sản phẩm là dùng được cho app khác). Không logo/mark, không "khoảnh khắc" nào.
3. Lỗi lớn nhất và thật sự là slop: nhãn tin cậy dùng EMOJI hệ điều hành (✅ ⚠️ ❌, trust-label.tsx:31, strings.ts:299-311) trong khi DESIGN.md quy định icon line circle-check / half-circle / circle-slash. Đây là điểm nhận diện chính của sản phẩm mà lại render như emoji chat.
4. Bố cục desktop: header rộng 1360 nhưng nội dung 720 giữa màn hình trên nền 1440, thanh Lĩnh vực hiện cả khi lỗi, composer là dải trắng dính đáy; trông như app mobile phóng to, không có "chủ thể".
5. Lệch DESIGN.md nhiều chỗ (không có brand mark scales, đồng hồ data-date, 700 weight, bảng màu "?" bằng chữ, shadow trên Card auth, v.v.); bản thân DESIGN.md cũng yếu (xem mục 5).

## 2. Ảnh chụp

Thư mục: `screenshots/visual/` (cạnh file này)
- home-d.png (1440), home-m.png (390), login-d.png, login-m.png, register-d.png, register-m.png
- admin/account: không có ảnh (bị redirect về login khi không có phiên), chỉ đánh giá qua code
- mock-answer-full.png, mock-answer-partial.png: mockup thiết kế gốc (để so với code)
- Chỉ light mode (DESIGN.md cấm dark mode ở Project 3). Badge cam "N 1 Insight" trong ảnh là overlay của Next dev, không phải app.
- Dev server đã dừng.

## 3. Bảng audit theo signs.md

| # | Nhóm | Dấu hiệu | Vị trí | Mức |
|---|---|---|---|---|
| 1 | Icons | Emoji ✅⚠️❌ làm glyph nhãn tin cậy (answer header 24px, legend 18px) | lib/strings.ts:299,305,311; components/citizen/trust-label.tsx:31-41; trust-legend.tsx:14-19 | Cao |
| 2 | Icons | Emoji trong copy small-talk "advice" | lib/strings.ts (SMALL_TALK.advice) | Thấp |
| 3 | Icons | Nút "?" là ký tự chữ trong vòng tròn 44px, không phải icon (2 nơi) | strings.ts:191; page-header.tsx:47-55; trust-label.tsx:50-58 | Trung |
| 4 | Icons | Kích thước/stroke lucide lộn xộn: size-3.5, 4, 5, 8, [18px]; mặc định stroke 2 (DESIGN nói 1.8-2.2, unslop nói 1.5) | documents-table.tsx:43,93; dropzone.tsx:69; gap-block.tsx:19; exception-callout.tsx:22; shell.tsx:39,60; avatar-menu.tsx:22,36,44 | Trung |
| 5 | Logo | Không có brand mark; "Căn Cứ" chỉ là text 19px/700 ở citizen; admin dùng `Scale` icon nhưng citizen thì không (DESIGN: mark scales ở cả hai) | page-header.tsx:35; shell.tsx:39 | Trung |
| 6 | Type | Weight 700 cho display/title (24/19/18/17px) và `font-bold` | globals.css:96-111 (--text-display--font-weight: 700, title*), citation-chip.tsx:34 | Trung |
| 7 | Type | Quá nhiều size: 12,13,14,15,16,17,18,19,24 + text-lg(18)/text-base/text-sm của shadcn lẫn vào | globals.css @theme; account/page.tsx:45,52; confirm-dialog (account):51; history-section.tsx:113; upload-form.tsx:48-51 | Trung |
| 8 | Type | Overline 12px/600/tracking 0.04em ("Lĩnh vực", "Câu hỏi thường gặp"); không uppercase nhưng vẫn là label-trên-nội-dung kiểu template | domain-filter.tsx:65; empty-state.tsx:30; globals.css:--text-overline | Thấp |
| 9 | Type | `text-caption` 12px dùng cho disclaimer/meta dài (data notice 2 câu) -> khó đọc | question-composer.tsx:66,113; answer-card.tsx:111-121 | Trung |
| 10 | Type | Không có tabular-nums cho số (counter, ngày, tiến độ) | question-composer.tsx:108; documents-table.tsx; ingest-progress.tsx:157 | Thấp |
| 11 | Spacing | Giá trị lẻ ngoài lưới 4: `p-3.5` (14), `py-2.5` (10), `gap-1.5` (6), `px-2 py-0.5` (2), `m-1` quanh chip, `size-[18px]`, `pl-[18px]`, `min-h-7` (28) | trust-legend.tsx:34; clause-highlight.tsx:18; answer-status-line.tsx:5; citation-chip.tsx:32; gap-block.tsx:19; corpus-disclosure.tsx:16 | Thấp (một phần do DESIGN ghi 14px) |
| 12 | Spacing | Header: brand + tagline + "?" + thanh Lĩnh vực nằm trong cùng khối 1 màu, gap-y-1/mt-3 sát nhau; khối header cao ~150px chiếm gần 1/6 viewport, nội dung chỉ bắt đầu ở y=160 | page-header.tsx:32-64; home-d.png | Trung |
| 13 | Spacing | Khoảng cách giữa các nhóm không phân cấp: empty state dùng gap-6 giữa mọi khối, đoạn "scope" 3 dòng sát subline (mt-2) | empty-state.tsx:14-41 | Thấp |
| 14 | Color | Bảng màu neutral hợp lệ (xanh-xám nhạt #F4F5F2 + trắng) nhưng quá phẳng: nền, surface, border chỉ cách nhau vài %, thẻ trắng trên nền xám cùng sáng độ, trông "trống" | globals.css:13-34; home-d.png | Trung |
| 15 | Color | Quá nhiều text role: foreground, muted #4A534F, subtle #59625E (hai tông gần giống nhau 7.95 vs 6.30), cộng border-strong, gap-border, divider | globals.css:28-31 | Thấp |
| 16 | Color | Accent navy #1F4E79 dùng ở: user bubble, domain chip active, citation chip, link, nút gửi, step active, retrieved chips => không "hiếm" | user-bubble.tsx:8; domain-filter.tsx:19; citation-chip.tsx; question-composer.tsx:26 | Thấp |
| 17 | Color | Border xám thép #767F7B 1px quanh MỌI control (chip, sample, input, nút "?", nút đóng, PDF) làm trang trông như wireframe | domain-filter.tsx:20; sample-question-button.tsx:18; trust-label.tsx:54; source-viewer.tsx:118,146,180 | Cao (nguyên nhân chính của vẻ "thô") |
| 18 | Color | Trust-label dùng 3 màu band toàn chiều rộng (xanh/vàng/xám) + viền 30% => 3 mảng pastel nhạt; xám cho ❌ nhìn như "disabled" | trust-label.tsx:4-8 | Trung |
| 19 | Surfaces | Hỗn hợp elevation: Card shadcn có `shadow-sm` + `rounded-xl` trên auth/account (DESIGN: no shadow, 2xl); Input `shadow-xs` | ui/card.tsx:9; ui/input.tsx:10; upload-form.tsx:48,51; login-d.png (đổ bóng thấy rõ) | Trung |
| 20 | Details | Radius không lồng nhau: answer card 16 -> trust band (không bo) -> exception callout 12 -> inner trắng 6 (`rounded-md` ở padding 16); gap block 12 trong card 16 padding 16 (nên 0-4 hoặc 8) | answer-card.tsx:41; exception-callout.tsx:17,26; gap-block.tsx:15 | Trung |
| 21 | Details | Bốn radius cho "nút": pill 9999 (domain, "?", avatar), 8 (shadcn button), 12 (rounded-lg ở nav, nút đóng, retry), 14 (rounded-xl: composer, send, failure retry) -- nút cùng vai trò, bo khác nhau | domain-filter.tsx:17; ui/button.tsx:7; shell.tsx:54; question-composer.tsx:26,29; failure-turn.tsx:44 | Cao |
| 22 | Details | Hai hệ nút song song: `<Button>` shadcn (h-9, rounded-md, text-sm 14px/500) và nút viết tay với class dài lặp lại ở ~8 nơi | ui/button.tsx; source-viewer.tsx:118,146,180; failure-turn.tsx:44; sample-question-button.tsx | Trung |
| 23 | Details | Hover/active gần như không có ở phần citizen: chip domain, sample question, citation chip, nút "?", nút gửi không có `hover:`/`active:` (chỉ admin nav, dropzone, shadcn Button có) | domain-filter.tsx:15-22; sample-question-button.tsx; citation-chip.tsx:32; question-composer.tsx:26 | Cao |
| 24 | Details | Focus: một outline toàn cục 2px navy offset 2px (tốt, giữ), nhưng không phân biệt trên nền navy (nút gửi, user bubble, chip active): ring navy trên navy | globals.css (:focus-visible) | Trung |
| 25 | Details | Active nav admin: nền + weight 600, không có hairline highlight; nav row cao 44 (touch) thay vì 32-36 | shell.tsx:53-58 | Thấp |
| 26 | Details | Disabled-send "aria-disabled" không có kiểu nhìn khác khi busy (không `aria-disabled:` style, composer) | question-composer.tsx:93 | Trung |
| 27 | Layout | Desktop: header content-max 1360 canh trái, main max-w-reading 720 canh giữa => brand lệch khỏi cột nội dung 320px; ~620px trống mỗi bên ở 1440 | page-header.tsx:33; citizen-home.tsx:217; home-d.png | Cao |
| 28 | Layout | Composer sticky = dải trắng full-width + border-top, ôm một ô 720; nhìn như footer, không như bề mặt chính của app hỏi đáp | question-composer.tsx:62-63 | Trung |
| 29 | Layout | Mobile: composer sticky + disclaimer + scroll-padding chiếm ~140px; header ~150px; trên 844px chỉ còn ~550px cho nội dung | home-m.png | Trung |
| 30 | Layout | Cột nguồn (>=1280) chỉ hiện khi có answer; lúc đó layout đổi từ 1 cột sang lưới 720+380..520 => nhảy bố cục khi câu trả lời đầu tiên về | citizen-home.tsx:209-214 | Trung |
| 31 | Layout | Auth: thẻ trắng 420 giữa nền xám trống 1440x900; tiêu đề "Đăng nhập" cách field ~60px (khoảng trống lạ dưới H1), nút "Hiện mật khẩu" lạc dòng riêng, 2 link xếp dọc không phân cấp | login-d.png; auth-card.tsx:7-8; login-form.tsx | Trung |
| 32 | Layout | Admin: sidebar 240 (đúng), nhưng nội dung max-w-content 1360 canh giữa; brand "Căn Cứ · Quản trị" chuỗi nối dấu chấm giữa; bảng min-w 820 | shell.tsx:36-71; strings.ts:14 | Thấp |
| 33 | Copy | Không có dấu chấm than (tốt). Chuỗi nối "·" trong brand admin và status line ("Đã tra 4 điều luật · Dựa trên …") | strings.ts:14, ANSWER_CARD.statusLine | Thấp |
| 34 | Copy | Dấu chấm cuối ở nhãn ngắn/lỗi: "Chưa tải được danh sách lĩnh vực.", "Chưa gửi được văn bản. Thử lại.", "Thông tin pháp luật, không phải tư vấn pháp lý." (đây là câu, chấp nhận) | strings.ts:~185, 255, 342 | Thấp |
| 35 | Copy | Đoạn "scope" 3 câu ở empty state dài và giọng "Mình" xen lẫn "Bạn"; tagline OK, tiêu đề "Bạn đang gặp chuyện gì?" OK nhưng generic (greeting style) | strings.ts:CITIZEN_HOME.scope | Thấp |
| 36 | Copy | Placeholder dài "Nhập câu hỏi, ví dụ: Tôi muốn ly hôn thì cần làm gì?" và label "Email (bắt buộc)"; nên "Bắt buộc" dạng text nhỏ | strings.ts CITIZEN_COMPOSER.placeholder; login-d.png | Thấp |
| 37 | Copy | Metadata nhãn <title> "Vietnamese Legal RAG" bằng tiếng Anh, tên dự án chứ không phải tên sản phẩm | app/layout.tsx:27 | Thấp |
| 38 | Motion | `transition-all` trên shadcn Button (mọi nút `<Button>`) | ui/button.tsx:7 | Trung |
| 39 | Motion | `animate-pulse` trên skeleton: domain filter (không có motion-reduce), source viewer, history, step-progress (có motion-safe) | domain-filter.tsx:112; source-viewer.tsx:133; history-section.tsx:130; step-progress.tsx:86-87 | Thấp (skeleton hợp lý, nhưng thiếu reduce ở 1 nơi) |
| 40 | Motion | Không có transition cho chip/sample/citation hover (vì không có hover) và không có entrance cho answer card; thay đổi trạng thái là "cắt" | answer-card.tsx; citation-chip.tsx | Thấp |
| 41 | Motion | Không có easing/duration token; corpus-disclosure dùng duration-150 mặc định | corpus-disclosure.tsx:12 | Thấp |
| 42 | Visuals | Không có visual nào; empty state là danh sách nút + hộp legend. Legend là chỗ có thể làm "khoảnh khắc" nhưng đang là danh sách emoji | empty-state.tsx; trust-legend.tsx | Cao |
| 43 | Template | Template check FAIL: Be Vietnam Pro + shadcn + xám trắng + navy; đổi "Căn Cứ" thành bất kỳ tên nào vẫn khớp | toàn app | Cao |
| 44 | Token | Lint token bắt hex literal nhưng KHÔNG bắt: arbitrary px (`[18px]`, `[820px]`, `[1.5px]`), spacing ngoài lưới, emoji trong strings, class shadcn mặc định (text-lg/text-sm/shadow-sm). Nên lint "xanh" mà UI vẫn lệch | scripts/lint-tokens.mjs | Trung |

Dấu hiệu KHÔNG có (xác nhận sạch): gradient/glow/blob, chữ gradient, badge "New/PRO/✨", greeting "Welcome!", stat card sparkline, hype copy, hover:scale, parallax, entrance bay loạn, icon nhiều màu.

### Kiểm tra bổ sung

- Lưới 4px: token spacing đúng; vi phạm ở mục 11 (chủ yếu 14, 10, 6, 2, 18, 28).
- Neutral ramp / text roles / accent: xem 14-16; contrast chữ đạt (DESIGN đã bảng AA, có test contrast.test.ts). Control border 3.77-4.12:1 đạt non-text nhưng quá nặng về thị giác (xem 17).
- Icon set: lucide (nhất quán về bộ), nhưng trust glyph là emoji, nút "?" là chữ, kích thước lộn xộn.
- Type scale/weights: 9 size, weight 400/600/700, có font-semibold lẻ bên cạnh token; legal text Noto Serif đúng ý.
- Radii: xem 20-21.
- Focus/hover: focus tốt (1 outline toàn cục), hover thiếu (23).
- Motion: xem 38-41.
- Nhãn ✅/⚠️/❌ và citation: label là band tint 3 màu + emoji + h2 + câu backend + nút "?" 44px tròn viền xám; trong cùng một thẻ có thêm: status line trên, interpretation box, exception callout (warn-tint), gap block (đứt nét), disclaimer + gạch đầu dòng ở footer => 5-6 kiểu "hộp" khác nhau trong một thẻ. Citation chip: viền xám 1px + nền primary-tint + chữ navy 12px/600, `m-1` quanh chip làm hở dòng chữ không đều. Chip hết hiệu lực thêm chữ xám cạnh nhau. Nhất quán về màu (ok/warn/refuse), nhưng glyph là emoji nên màu của glyph (xanh lá sáng, vàng, đỏ hồng) PHÁ vỡ bảng màu trầm của band và còn vi phạm quy tắc "❌ không được đỏ" của DESIGN.md (emoji ❌ đỏ tươi).

## 4. Lệch so với DESIGN.md

1. Trust glyph: DESIGN = circle-check / half-filled circle / circle-slash (line icon, "không phải emoji, không có emoji nào khác trong UI"); code = emoji ✅⚠️❌ (strings.ts:299-311). Mockup xác nhận icon line. LỆCH NẶNG.
2. Brand mark scales-of-justice màu primary ở header: citizen không có (page-header.tsx:35 chỉ text); mockup có.
3. data-freshness-line cần icon đồng hồ và nằm cạnh mark; code: text caption không icon (page-header.tsx:41-45), và khi domains lỗi (không có backend) cả dòng biến mất.
4. Nút "?": DESIGN "44x44 hit area (32-36px visual)", visual chữ trong vòng tròn; code visual 44px (size-11) tròn viền xám, to hơn thiết kế và là chữ "?" không icon.
5. DESIGN "Depth is carried by borders, not shadows / Card no shadow": ui/card.tsx `shadow-sm`, Input `shadow-xs`, shadcn outline Button `shadow-xs`; login-d.png thấy bóng.
6. Auth card radius 2xl: AuthCard override rounded-2xl (ok) nhưng class gốc rounded-xl + shadow-sm còn lại.
7. domain-filter: DESIGN min-height 44 (đã), 14px padding ngang; code px-4 (16). Nhỏ.
8. citation-chip: DESIGN `rounded.sm` 8, 28px; code đúng nhưng thêm `m-1` (không trong spec) và `font-bold` (700) ở trạng thái chọn.
9. Sample-question: DESIGN "Button outline" 48 min-h; code ok.
10. trust-label: DESIGN "22-24px glyph, label h2 title/title-sm, optional text button 'Nhãn này nghĩa là gì?' when width allows"; code luôn chỉ nút tròn "?".
11. Typography: DESIGN dùng 700 cho display/title (đúng code) nhưng lại viết "intentional weights" - code thêm `text-lg font-semibold` (18/600) cho H2 account/history không có trong token (account/page.tsx:45,52; history-section.tsx:113; account confirm-dialog:51).
12. Focus ring: DESIGN 2px primary offset 2; code đúng (globals.css). Tuy vậy ring navy trên nền navy không đọc được (mục 24).
13. Desktop three-column (history 280 | Q&A | source): code chỉ có 2 cột (Q&A + source); KHÔNG có history rail ở trang chủ (history chỉ ở /account). Đây là khác biệt chức năng, flag cho owner, không phải style.
14. Elevation level 2 `0 -8px 32px` (upward) dùng cho cả dialog giữa màn hình (legend-dialog, admin confirm) => bóng hướng lên cho dialog nổi không hợp lý (chỉ hợp cho bottom sheet).
15. Dark mode: không có (đúng DESIGN). Nhưng `color-scheme` không được khai báo; OS dark không ảnh hưởng form control native (nhỏ).
16. Dropzone: DESIGN 2px dashed `rounded.2xl`, 32px padding; code có thêm p-2 + inner `rounded-xl` nested (đúng toán radius 16-8=8? thực tế 12, lệch).

## 5. DESIGN.md tự thân yếu (chỉ flag, không đề xuất sửa tài liệu)

- Bảng màu "paper + navy + ba trust tint" hợp lý về ý tưởng nhưng chỉ định border-strong #767F7B cho MỌI control: ép vẻ "wireframe" để đạt 3:1; mâu thuẫn với "calm printed handbook". Có cách đạt 3:1 mà vẫn dịu (nền control tint/viền đậm hơn chỉ ở focus, hoặc input có nền xám-nhạt thay vì viền, chấp nhận WCAG 1.4.11 chỉ cần với ranh giới cần thiết để nhận diện control).
- 9 text style + 3 title tầng 17/18/19 gần nhau; quá nhiều bậc, ít tương phản.
- "Paper" chỉ là #F4F5F2: không có chất liệu nào khác (không serif ở chrome, không rule, không số điều); Noto Serif chỉ dùng cho điều luật trong cột nguồn => thương hiệu lại nằm ở nơi người dùng thấy sau cùng.
- Quy định "nhãn tin cậy là band tint toàn chiều rộng" tạo 3 màu pastel gần nhau; glyph circle-check/half/slash cùng kích cỡ, không có kích hoạt "trọng lượng" riêng.
- Không có hướng dẫn hover/active cho chip/button (chỉ "đổi tone border/background"), nên code bỏ qua.
- Không định nghĩa icon size/stroke chuẩn (nói 1.8-2.2 trong khi lucide mặc định 2 và unslop khuyến nghị 1.5); không định nghĩa spacing token cho 14px (ghi "14px padding" nhiều chỗ, ngoài lưới 4).
- Không có motion tokens.
- Tagline & headline "Bạn đang gặp chuyện gì?" là mẫu greeting chung.

## 6. Phân loại slop

LIGHT slop. Lý do: ngôn ngữ thị giác là "shadcn + token riêng"; không có tín hiệu AI-trang-trí (gradient, glow, ✨, blob, uppercase tracking, pulse); copy tiếng Việt kiềm chế, không dấu chấm than, không hype. Các dấu hiệu còn lại: emoji trust glyph (1 sign nặng), `transition-all`, 700 weight, vài giá trị ngoài lưới, shadow shadcn trái spec, radius nút không thống nhất, hover thiếu. Theo skill: chế độ Polish, giữ palette/type/layout nền; ý tưởng lớn (khoảnh khắc, brand mark) đi vào đề xuất, không thay đổi toàn bộ. Tuy nhiên "xấu" mà chủ sở hữu cảm nhận chủ yếu đến từ lỗi "template look" (mục 43) và sự phẳng lì + viền xám dày + emoji, tức là cần thêm quyết định thiết kế chứ không chỉ gỡ slop. Tôi đề xuất polish + 2 "moment" nhỏ trong code, không đổi sản phẩm.

## 7. Direction đề xuất

- Product: Căn Cứ giúp người dân Việt Nam hỏi về pháp luật bằng lời thường và đọc câu trả lời mà từng ý đều kèm điều luật để tự kiểm tra, kèm nhãn nói thẳng phần nào có căn cứ.
- Character: điềm đạm, chính xác, có trách nhiệm (trang nghiêm nhưng không lạnh); kiểu "công báo đọc được", không phải chatbot.
- World: văn bản pháp luật in, giấy công văn, con dấu/đóng dấu "đã tra cứu", mục lục Điều-Khoản-Điểm. Chất liệu: giấy văn bản hơi ấm-xám, mực xanh đen, gạch chân/ngắt khoản.
- Moments (tối đa 2):
  1. Thẻ trả lời: nhãn tin cậy dưới dạng "dấu xác nhận" (icon line trong khối nhỏ) + chip điều luật dạng "Điều 81 · khoản 2" như tham chiếu in; đây là phần giàu nhất của màn.
  2. Cột nguồn: điều luật Noto Serif với đoạn được trích highlight, như trang văn bản đang mở; phải thật đẹp (leading 1.75, số điều, tên văn bản).
- Signature: ký hiệu tham chiếu Điều/Khoản (ví dụ "Đ.81 k.2") làm một "chip điều luật" thống nhất (viền mảnh, chữ Be Vietnam Pro tabular) dùng ở mọi nơi có trích dẫn (answer, step-progress "điều luật đang xem xét", legend, cột nguồn). Một chi tiết, dùng nhất quán.

Palette đề xuất (giữ gốc DESIGN, tinh chỉnh): nền #F4F5F2 giữ; thêm một bậc nền thứ ba giữa nền và surface để thẻ nhận ra (xem Pass 2). Accent giữ navy #1F4E79 (brand thật theo DESIGN). Không đổi hue trust.

Lựa chọn và đánh đổi (theo CLAUDE.md "tradeoffs"):
- A) Chỉ polish (đổi emoji -> icon, thống nhất radius, bỏ shadow, thêm hover). Ưu: rẻ, đúng DESIGN, ít rủi ro test (có layout.test, contrast.test). Nhược: vẫn "đúng nhưng nhạt".
- B) Polish + 2 moment (đề xuất). Ưu: có nhận diện, vẫn không thêm tính năng. Nhược: sửa answer-card/trust-label/chip, cần cập nhật test.
- C) Redesign (đổi font/palette/serif display). Ưu: khác biệt mạnh. Nhược: vi phạm "product scope frozen" và DESIGN fixed palette; cần owner duyệt DESIGN.
- Khuyến nghị: B.

## 8. Đề xuất theo 9 pass

Ghi chú chung: mọi chỉnh sửa token đi qua globals.css (`--cc-*`) và tests/contrast.test.ts; phần đề xuất dưới đây KHÔNG yêu cầu sửa tài liệu kế hoạch (nhưng một số khác DESIGN.md; xin duyệt owner trước, theo AGENTS.md "Never edit planning docs without approval").

### Pass 1 Spacing (P2, S)
- Thay các giá trị lẻ: `p-3.5` -> `p-4` (trust-legend.tsx:34); `py-2.5` -> `py-3` (clause-highlight.tsx:18); `gap-1.5` -> `gap-2` (answer-status-line.tsx:5); `size-[18px]` -> `size-5` (gap-block.tsx:19, exception-callout.tsx:22); `pl-[18px]` -> `pl-5` (corpus-disclosure.tsx:16); `min-h-7` -> `min-h-8` (citation-chip 28 -> 32; vẫn >= 24 WCAG; flag: lệch DESIGN 28px).
- Citation chip: bỏ `m-1`, thay bằng `mx-0.5 my-0.5` không; đề xuất `align-baseline` + `mx-1` và `leading-[1.6]` trên đoạn chứa chip để dòng không bị đẩy; dùng `py-0.5`.
- Header (page-header.tsx:32-64): `py-4` -> `py-3` + tách hàng 2 (domain filter) bằng `border-t border-border pt-3 mt-3` để đọc là hai hàng riêng, brand hàng 1 cao 44.
- Empty state (empty-state.tsx): giữ gap-6 giữa các nhóm lớn (tiêu đề+mô tả / mẫu / legend) nhưng gap trong nhóm 8; đoạn scope: `mt-3`.
- Trong thẻ trả lời: `p-4` -> `p-5` (20) trên md (DESIGN nói 16-20); gap-4 -> gap-5 giữa các claim; footer `px-5 py-3`.

### Pass 2 Color (P0, M)
- Giữ toàn bộ hue. Thay đổi giá trị cụ thể:
  - Bỏ nặng viền control: thêm token `--cc-color-control-border: #8B948F`? KHÔNG: contrast 3:1 trên trắng cần >= #949494-ish; #767F7B (4.12:1) có thể giảm xuống `#8A938F` (~3.2:1 trên #FFFFFF, ~2.95 trên #F4F5F2: dưới 3). Khuyến nghị an toàn hơn: giữ #767F7B cho input/textarea/composer (cần nhận diện) và BỎ viền ở các nút không phải form (sample-question, domain chip resting, nút "?", nút đóng/PDF) thay bằng nền `surface` + viền `border` (#E2E5E1) + hover `primary-tint`. Nút vẫn nhận diện được nhờ nhãn chữ và vùng bấm (WCAG 1.4.11 không bắt buộc viền khi có văn bản làm cue). Đây là quyết định lệch DESIGN.md ("Every control boundary uses border-strong") -> cần owner duyệt. Tradeoff: ít nặng hơn nhiều, nhưng giảm "ranh giới 3:1" ở các nút văn bản.
  - Tách lớp nền: giữ `--cc-color-background: #F4F5F2` nhưng đổi `--cc-color-surface-muted` #F7F8F6 -> `#EEF0EC` (đậm hơn nền một chút, dùng cho gap-block, interpretation, skeleton) để vùng "trong" thẻ trắng và vùng "ngoài" xám có 3 bậc rõ: #F4F5F2 (nền) / #FFFFFF (thẻ) / #EEF0EC (chìm). Contrast chữ foreground trên #EEF0EC ~14.5:1 vẫn đạt.
  - Thu text role về 3: primary `foreground` #1B1F1D, secondary `muted-foreground` #4A534F, muted `subtle-foreground` #59625E -> gộp subtle vào muted (dùng #4A534F cho cả hai, hoặc nâng subtle lên #5F6965 chỉ cho meta). Khuyến nghị: gộp, giảm một biến.
  - Trust band: giảm cường độ band toàn chiều rộng; thay bằng nền thẻ trắng + dải nhãn nhỏ: giữ tint nhưng bỏ `border-b` màu 30% (dùng border hairline trung tính) và đổi glyph thành icon line cùng màu chữ (xem Pass 3). ❌ giữ xám (đúng DESIGN), không đỏ.
- Chú ý: không thêm hue mới; không gradient.

### Pass 3 Icons (P0, M)
- Thay emoji bằng lucide (đúng DESIGN): ok = `CircleCheck`, warn = `CircleDashed`? DESIGN nói half-filled circle: lucide `CircleDot`? Không có half-fill chuẩn; dùng SVG nội tuyến 20px (nửa tô bằng `<path>`), hoặc `CircleHalf`-tương đương `Contrast` (lucide `Contrast` = hình tròn nửa tô). refuse = `CircleSlash` (lucide `CircleSlash` hoặc `CircleOff`). Kích thước 20 (trong band) và 16 (legend), stroke 1.75 (DESIGN 1.8-2.2: chọn 2 để khớp spec hoặc 1.5 theo unslop -> khuyến nghị 1.75, ghi rõ). Màu = màu chữ của band (text-ok/warn/refuse).
- Sửa: strings.ts TRUST_LEGEND.rows[].glyph đổi thành khóa icon (`"check" | "half" | "slash"`) hoặc để component map theo `tone`; trust-label.tsx:31-41 và trust-legend.tsx:14-19 render icon. SMALL_TALK.advice: bỏ emoji, thay bằng tên nhãn dạng text (hiện đang gõ "✅ Đủ căn cứ").
- Nút "?": thay chữ "?" bằng lucide `CircleHelp` 20px, vùng bấm 44 giữ, bỏ viền xám tròn (ghost, hover `bg-primary-tint`). Hoặc nút chữ "Nhãn này nghĩa là gì?" khi đủ rộng (đúng DESIGN).
- Một bộ cỡ: 16 (inline, nhãn nhỏ), 20 (band, nút), stroke thống nhất 1.75; bỏ 3.5/[18px]/size-8 (dropzone.tsx:69 -> size-6).
- Brand mark: `Scale` 20px màu primary đặt cạnh "Căn Cứ" ở page-header.tsx:35 (đã có ở admin).

### Pass 4 Copy (P2, S)
- Bỏ chấm cuối ở chuỗi ngắn: "Chưa tải được danh sách lĩnh vực" ; "Chưa gửi được văn bản, thử lại" (tách thành thông báo + nút Thử lại).
- Brand admin: "Căn Cứ · Quản trị" -> "Căn Cứ" + nhãn nhỏ "Quản trị" ở hàng dưới (không dấu chấm giữa).
- Status line: "Đã tra 4 điều luật · Dựa trên 3 điều luật được trích" -> hai cụm ngắn tách bằng khoảng cách (không dấu ·), hoặc "Đã tra 4 điều luật, trích 3".
- Đoạn scope empty state rút còn 2 câu; bỏ "Mình" xen "Bạn" (chọn một xưng hô; tốt nhất "Bạn").
- Placeholder composer rút: "Mô tả tình huống của bạn"; label "(bắt buộc)" thành "Bắt buộc" nhỏ muted, hoặc bỏ dấu sao (cả form).
- <title>: "Căn Cứ" (layout.tsx:27), description giữ tagline.
- Không đụng vào chuỗi backend/nhãn tin cậy (spec cấm re-word).

### Pass 5 Type (P1, M)
- Giữ Be Vietnam Pro (đã chọn có chủ ý, hỗ trợ tốt dấu Việt) và Noto Serif cho luật. Không đổi họ font (tránh redesign C).
- Giảm bậc: gộp title-lg/title-md/title (19/18/17) thành 1 bậc `title` 18/1.4/600; display 24 -> 26/1.3/600 (400-500 theo unslop gây yếu với font này; 600 là chấp nhận được, ghi chú lệch skill). Bỏ weight 700 toàn bộ (globals.css:96-111, citation-chip.tsx:34). Chip chọn: 600 + viền primary thay vì bold.
- Thang chốt: 12 caption / 14 body-sm / 15 body / 16 body-md / 18 title / 26 display; bỏ 13 label (dùng 14/500) và 17/19. label 14/500.
- Loại `text-lg font-semibold` lẻ (account/page.tsx:45,52; history-section.tsx:113; account/confirm-dialog.tsx:51) -> dùng token `text-title`.
- Overline "Lĩnh vực"/"Câu hỏi thường gặp": giữ sentence case, bỏ tracking 0.04em, đổi sang `text-label text-muted-foreground`.
- Disclaimer composer/answer: tăng 12 -> 13? DESIGN cấm <12; khuyến nghị giữ 12 nhưng rút dài và tăng leading 1.5 -> 1.6; dataNotice 2 câu giữ.
- `tabular-nums` cho counter, ngày, % tiến độ, "Điều 81".
- Law text: `legal-body` 15/1.75 giữ; thêm `max-w-[68ch]`.

### Pass 6 Layout (P0, M)
- Căn header cùng cột với nội dung: bỏ `max-w-content` 1360 canh giữa ở header khi chưa có cột nguồn; dùng cùng container với main (`max-w-reading` 720 + px-4) ở <1280. Ở >=1280 khi có answer: container = `grid-cols-[minmax(0,720px)_minmax(380px,520px)] gap-6` căn giữa, header cùng cột (citizen-home.tsx:209-214; page-header.tsx:33).
- Desktop empty state (home-d.png trống 620px mỗi bên): đặt cột nguồn rỗng ngay từ đầu (DESIGN: "source column always present") với trạng thái trống đẹp + legend chuyển sang đó (hoặc ngay dưới ô hỏi) => bố cục không nhảy khi có answer (mục 30) và legend (một moment) có chỗ riêng. Flag: đổi nhẹ so với code hiện tại nhưng đúng DESIGN.
- Composer: bỏ dải trắng full-width; thay bằng thẻ nổi trong cột 720 (surface, border, rounded-2xl, padding 12), nằm sticky `bottom-4` với nền trong suốt phía sau (fade từ nền `from-background` là gradient trung tính, được phép) -- hoặc giữ dải nhưng thu hẹp. Giảm chiều cao mobile ~40px bằng cách chuyển dataNotice/disclaimer thành một dòng dưới ô.
- Header mobile: một hàng (brand + mark + "?" + avatar), hàng 2 chip lĩnh vực cuộn ngang? DESIGN cấm cuộn ngang; thay bằng `wrap` nhưng mặc định hiển thị "Lĩnh vực: Tất cả" dạng một nút mở sheet/popover (giảm ~60px). Flag: thay đổi tương tác nhỏ, cần owner.
- Auth: giảm khoảng trống dưới H1 (login-d.png ~60px); đưa "Hiện mật khẩu" thành nút icon trong ô mật khẩu; hai link thành một hàng căn hai đầu: "Quên mật khẩu?" trái, "Đăng ký" phải; thêm brand mark + tên ở trên thẻ. Giữ 420.
- Admin: giữ 240 sidebar; nav row cao 40, active = nền `surface-muted` + viền hairline; nội dung `max-w-[1200px]` (DESIGN nói 1200) thay vì 1360; bảng bỏ `rounded-2xl overflow-x-auto` bọc 2 lớp.

### Pass 7 Details (P1, M)
- Radius theo vai trò (đúng DESIGN): control 10 (`rounded-md` = --radius-md 10) cho MỌI nút + input + composer (14 -> 10); card 16; chip điều luật 8 -> 6; chip lĩnh vực: giữ pill (DESIGN ghi) hoặc 10 (khuyến nghị 10 để thống nhất; flag lệch DESIGN); nút avatar/help: vuông bo 10, không tròn.
- Radius lồng: thẻ 16 ngoài; exception callout 12 -> trong thẻ padding 20 thì 16-20<0 nên dùng 8 (rounded-sm?) đặt callout `rounded-lg` (12) và khối trắng bên trong `rounded-md` (8) -> hiện là 6 (`rounded-md` shadcn đã bị remap? kiểm tra), cần `rounded-sm` = 8 trong token này. Gap-block 12 -> 8.
- Thống nhất nút: tạo một cva (đã có ui/button.tsx) và thay 8 nút viết tay bằng `<Button variant="outline">` với size `default` (h-10, px-4, rounded-md, text-body-sm font-medium). Bỏ `shadow-xs` và `transition-all` khỏi button.tsx:7/outline; thêm `transition-colors duration-150`.
- Hover/active (cho mọi nút citizen): outline: `hover:bg-surface-muted`; chip lĩnh vực resting `hover:bg-primary-tint`, active `hover:bg-primary/90`; sample question `hover:bg-primary-tint hover:border-primary/40`; citation chip `hover:bg-primary-tint-strong`; nút gửi `hover:bg-primary/90 active:scale-[0.98]`; trạng thái `aria-disabled` của nút gửi: `aria-disabled:opacity-50 aria-disabled:cursor-not-allowed`.
- Focus: giữ outline toàn cục; trên nền navy dùng `outline-color: var(--cc-color-primary-foreground)` + `box-shadow` hairline: thêm `.on-primary:focus-visible { outline-color: #fff }` qua class, hoặc dùng `outline-offset: 2px` với `outline` đôi (white inner) cho nút gửi/bubble/chip active.
- Citation chip (signature): `inline-flex items-baseline gap-1 rounded-[6px] border border-primary/25 bg-primary-tint px-2 py-0.5 text-caption-strong tabular-nums text-primary hover:bg-primary-tint-strong`; chọn = `border-primary bg-primary-tint-strong`.
- Thẻ trả lời: đơn giản hóa số "hộp": gộp status line + interpretation vào trên thẻ (một dòng muted), exception callout dùng border-left 3px warn + nền warn-tint không bo thêm; footer: disclaimer + reminders thành một đoạn muted 12px, bỏ list-disc nếu 1-2 mục.
- Shadow: bỏ `shadow-sm` ở Card (ui/card.tsx:9) và `shadow-xs` ở Input; dialog giữa màn hình dùng `0 8px 24px rgba(20,24,22,0.12)`, bottom sheet giữ `0 -8px 32px`. Cần tách token: `--cc-shadow-dialog` (cần thêm vào globals.css; lint-token cho phép hex ở đó).
- Admin: nhãn StatusBadge giữ pill (đúng DESIGN); ingest progress bar 8px -> 6px.
- Lint: mở rộng scripts/lint-tokens.mjs cấm `\[\d+(\.\d+)?px\]` trừ allowlist, cấm emoji (\p{Extended_Pictographic}) trong strings (trừ whitelist copy SMALL_TALK nếu giữ), cấm `transition-all`, `shadow-(xs|sm|md)`, `font-bold`.

### Pass 8 Visuals (P1, M)
- Không sinh ảnh. App này không cần hero image; moment lấy từ nội dung:
  1. Legend "Cách đọc nhãn" ở empty state được dựng thành "mẫu thẻ thu nhỏ": ba hàng, mỗi hàng là một band trust thật (icon line + nhãn + một dòng) ở scale 0.9 với đúng màu band; người dùng thấy đúng cái sẽ gặp (đây là "show the product", dữ liệu thật từ TRUST_LEGEND).
  2. Cột nguồn trống: thay hộp viền đứt "Chưa chọn nguồn" (source-column.tsx:27) bằng trạng thái trống có một trang giấy mô phỏng (surface, border, 2-3 dòng serif Noto mờ, một dòng highlight) kèm câu hướng dẫn; chỉ CSS, không ảnh. Tránh text giả giống nội dung thật: dùng thanh xám `bg-surface-muted` thay chữ.
- Không thêm blob, grid, ảnh stock.

### Pass 9 Motion (P2, S)
- Bỏ `transition-all` (ui/button.tsx:7) -> `transition-colors duration-150 ease-[cubic-bezier(0.22,1,0.36,1)]`.
- Thêm `motion-reduce:animate-none` cho skeleton ở domain-filter.tsx:112, source-viewer.tsx:133, history-section.tsx:130 (đã có motion-safe ở 2 nơi, thiếu ở 1).
- Một entrance duy nhất: answer card khi về: fade + rise 8px, 300ms, cùng easing, `motion-safe:`; không stagger.
- Hover là đổi nền/viền 150ms; press `active:scale-[0.98]` chỉ ở nút gửi.
- Không dùng loop trang trí; spinner chỉ ở trạng thái chờ thật (đã đúng).

## 9. Top 10 sửa theo ưu tiên

| # | Việc | Pass | Pri | Effort | Ghi chú |
|---|---|---|---|---|---|
| 1 | Thay emoji ✅⚠️❌ bằng icon line (CircleCheck / Contrast / CircleSlash) ở trust-label + legend; bỏ emoji ở SMALL_TALK.advice | 3 | P0 | M | Đúng DESIGN; cần sửa test snapshot/strings |
| 2 | Căn header cùng cột với nội dung, bỏ khoảng trống 620px; cột nguồn luôn hiện ở >=1280 (không nhảy bố cục) | 6 | P0 | M | |
| 3 | Bỏ viền xám 1px #767F7B khỏi nút chữ (chip, sample, "?", đóng, PDF); giữ cho input/composer. Cần owner duyệt vì lệch DESIGN | 2/7 | P0 | S | Giảm "wireframe" nhất |
| 4 | Thống nhất nút: radius 10, một component `<Button>`, thay 8 nút viết tay | 7 | P0 | M | |
| 5 | Thêm hover/active/aria-disabled cho chip, sample, citation chip, nút gửi, "?" | 7 | P1 | S | |
| 6 | Bỏ shadow shadcn ở Card/Input, bỏ `transition-all`, thêm motion token | 7/9 | P1 | S | |
| 7 | Thêm brand mark Scale cạnh "Căn Cứ"; header 2 hàng rõ ràng, data-date có icon đồng hồ | 3/6 | P1 | S | Khớp mockup |
| 8 | Chuẩn hóa thang chữ (bỏ 700, gộp 17/18/19 -> 18, text-lg lẻ -> token), tabular-nums | 5 | P1 | M | |
| 9 | Làm "chip điều luật" signature + đơn giản hóa số hộp trong thẻ trả lời; legend dựng bằng band thật | 7/8 | P1 | M | Moment chính |
| 10 | Mở rộng lint-tokens (arbitrary px, emoji, transition-all, shadow, font-bold) và dọn giá trị lẻ 14/10/6/18 | 1/7 | P2 | S | Ngăn tái phát |

## 10. Rủi ro / cần owner quyết

- Đề xuất #3 và radius 10 cho chip lĩnh vực lệch DESIGN.md (ranh giới control 3:1). Cần duyệt; phương án an toàn là giữ border-strong, chỉ làm dịu bằng nền và hover.
- Đề xuất "source column always present" (DESIGN đã có) và 3 cột kèm history rail (DESIGN) KHÔNG phải style; history rail chưa có trong code; không đưa vào list sửa style.
- Admin và account chưa được xem bằng mắt (cần đăng nhập + backend); đánh giá chỉ qua code; nên chụp lại khi có tài khoản seed.
- Answer card thật chưa được xem bằng mắt (cần API); nên chụp lại với dữ liệu mẫu trước khi chốt Pass 7.
- Test hiện có (layout.test.ts, contrast.test.ts, lint-tokens.test.ts, các test strings) sẽ cần cập nhật khi đổi token/emoji.

Credit: quy trình theo unslop (heydamir, CC BY 4.0).
