# Audit UX — Căn Cứ (F:\RAG\web)

Phạm vi: hành vi, kiến trúc thông tin, trạng thái, a11y, responsive. Chỉ audit, không sửa file dự án.
Bằng chứng: đọc code (app/, components/, lib/), đọc EXPERIENCE.md + review-accessibility.md, và chạy thật `next dev` trỏ vào `e2e/fake-backend.mjs` (không đụng .env/secret), dùng Playwright + axe ở 1440x900 và 390x844. Ảnh: `screenshots/ux/*.png`; log: `screenshots/ux/walk2-log.txt`. Đã tắt server sau khi xong; `git status` sạch.

Giới hạn: dữ liệu answer là của fake backend (chuỗi trích dẫn, label text không đại diện backend thật); không test được đăng nhập thật, SR thật (NVDA/VoiceOver), 360x640 + 200% zoom (chỉ tính toán từ số đo 390x844).

---

## 1. Kết luận (5 dòng)

1. Nền tảng a11y tốt hơn mức trung bình: axe (wcag2a/aa/22aa) sạch 0 vi phạm trên 6 trang x 2 viewport, focus ring thật, dialog native có trả focus, `lang="vi"`, aria-live một kênh, không tràn ngang ở 390px.
2. Cảm giác "kém" chủ yếu đến từ luồng sản phẩm, không phải lỗi a11y: hội thoại chỉ nằm trong bộ nhớ (reload là mất), "Lịch sử" ở /account chỉ liệt kê và xóa, không mở lại được, không có nút "Cuộc trò chuyện mới".
3. Mobile là điểm yếu lớn nhất: header + bộ lọc lĩnh vực (~230px) + composer dính (~215px, gồm thông báo dữ liệu 3 dòng chữ 12px) chiếm ~53% màn 390x844; ở 360x640 (viewport mục tiêu của spec) chỉ còn ~30% cho nội dung. Câu trả lời mới không tự cuộn vào tầm nhìn.
4. Admin upload thiếu phản hồi ở đúng chỗ người dùng đang nhìn: lỗi submit hiện ở đầu trang trong khi nút ở cuối form (focus rơi về BODY), tiến trình ingest hiện phía trên form (ngoài viewport trên mobile), upload file 50MB không có chỉ báo, xong không có bước tiếp theo.
5. Nhãn tin cậy dùng emoji (✅⚠️❌) thay vì glyph SVG như spec, lời giải thích ý nghĩa "Đủ căn cứ" chỉ nằm sau nút "?"; rủi ro người dân hiểu ✅ = "đúng pháp lý". Có drift đáng kể giữa spec và code (mục 4).

---

## 2. Phát hiện theo luồng

Mức: P0 = chặn/đánh lừa người dùng; P1 = ma sát đáng kể; P2 = hoàn thiện. Effort: S < nửa ngày, M 1-2 ngày, L > 2 ngày.

### 2.1 Lần đầu / trang chủ khách / trạng thái rỗng

| # | Mức | Vấn đề | Bằng chứng | Cách sửa chuẩn | Effort |
|---|---|---|---|---|---|
| A1 | P1 | Khách không thể thử sản phẩm: mọi ô nhập và mẫu câu hỏi đều dẫn tới đăng nhập. Giá trị chưa thấy đã đòi tài khoản. (Quyết định của spec, nhưng là rào cản chuyển đổi lớn nhất.) | citizen-home.tsx:131-147, question-composer.tsx:117-139 | Cho khách 1-3 câu hỏi miễn phí (rate-limit theo IP/cookie) hoặc hiển thị 1 câu trả lời mẫu thật, tĩnh, kèm nhãn + nguồn ngay trên trang chủ để chứng minh giá trị trước khi đăng ký. Nếu giữ login-wall thì nói rõ ngay trên composer: "Đăng nhập miễn phí để hỏi". | M |
| A2 | P1 | Empty state quá dài so với màn hình, bị composer dính che: h1, 2 đoạn mô tả, 4 mẫu, bảng giải thích nhãn. Ở 1440x900 bảng giải thích nhãn bị cắt dưới composer; ở 390 chỉ thấy 3/4 mẫu. Đoạn "Mình chỉ tìm trong... Bạn giúp được gì?" dài và viết như thông báo hệ thống. | empty-state.tsx:14-42; strings.ts:207-208; ảnh d-03, m-01 | Rút còn: h1 + 1 câu phụ + 4 mẫu. Dời legend vào dialog "?" (đã có) hoặc thu gọn thành 1 dòng "Nhãn: Đủ căn cứ / Một phần / Không đủ căn cứ" có link "Xem giải thích". Bỏ câu "Bạn giúp được gì?" (gợi ý ẩn trong copy, ít người dùng). | S |
| A3 | P2 | Bộ lọc "Lĩnh vực" nằm trên header, cách xa ô nhập; người dùng không thấy phạm vi đang áp dụng khi gõ câu hỏi. Hết hàng chip trên mobile chiếm 2 dòng vì "Dân sự" tràn xuống. Không có hiển thị "Đang tìm trong: Lao động" cạnh composer hay trong bubble câu hỏi. | page-header.tsx:103-107, domain-filter.tsx:174-227 | Hiển thị phạm vi đã chọn ngay trên composer (chip nhỏ "Lĩnh vực: Tất cả"), lưu phạm vi vào user bubble của lượt đó. Trên mobile dùng 1 hàng chip cuộn ngang có fade hoặc select. (Spec cấm hàng chỉ-cuộn-ngang; vậy dùng `<select>`/sheet.) | M |
| A4 | P2 | Header và nội dung lệch trục trái trên desktop: header căn theo max-w 1360, cột đọc 720 căn giữa, nên logo ở x=40 còn h1 ở x=376. Khi cột nguồn mở, h1 nhảy sang x=104. Bố cục "trôi" khi mở/đóng nguồn. | citizen-home.tsx:209-217; ảnh d-03 vs d-07 | Cố định lưới 2 cột ngay từ đầu (cột nguồn trống có placeholder) hoặc căn header theo cùng container với cột đọc. | M |
| A5 | P2 | Nút "?" trên header chỉ là glyph "?", không chữ; người dân không đoán được nó giải thích nhãn. Tên a11y tốt ("Giải thích các nhãn tin cậy") nhưng người thấy chỉ có dấu hỏi. | page-header.tsx:91-99 | Nút có chữ: "Cách đọc nhãn" (ẩn chữ chỉ dưới 360px). Quy tắc chung: icon-only cho hành động không phổ quát là anti-pattern. | S |
| A6 | P2 | `<title>` mặc định tiếng Anh "Vietnamese Legal RAG" cho trang chủ; mọi trang khác có title tiếng Việt. | layout.tsx:25-28 | Title "Căn Cứ - Hỏi luật, biết rõ phần nào có căn cứ" + `title.template`. | S |

### 2.2 Luồng hỏi - chờ - câu trả lời

| # | Mức | Vấn đề | Bằng chứng | Cách sửa chuẩn | Effort |
|---|---|---|---|---|---|
| B1 | P1 | Mobile: vùng đọc quá nhỏ. Composer dính gồm thông báo bên thứ ba (3 dòng, 12px) + nhãn + textarea + disclaimer. Đo 390x844: header ~230 + composer ~215 → ~400px cho nội dung; 360x640 còn ~195px. Textarea bị 3 lớp chữ phụ bao quanh. | question-composer.tsx:62-116; ảnh m-03, m-06 | Thu composer: bỏ `<label>` hiển thị (giữ `aria-label`/sr-only vì placeholder đã đủ), chuyển thông báo dữ liệu bên thứ ba thành 1 dòng + link "Chi tiết" (mở dialog) hoặc hiển thị 1 lần ở lần hỏi đầu rồi thu gọn; bỏ disclaimer lặp (đã có trong footer mỗi câu trả lời). Header thu còn 1 hàng ở mobile, bộ lọc vào nút "Lĩnh vực" mở sheet. Mục tiêu composer <= 96px. (FR-23a yêu cầu hiển thị thường trực: giữ nhưng 1 dòng.) | M |
| B2 | P1 | Câu trả lời mới không được đưa vào tầm nhìn. Sau khi có answer scrollY = 0, đầu card chỉ lộ một phần trên mobile (ảnh m-06); trong hội thoại dài, khối chờ và câu trả lời xuất hiện dưới nếp gấp mà không ai cuộn. Spec yêu cầu cuộn bubble + khối chờ vào view, giữ đầu card trong view. Code không có `scrollIntoView`/`scroll-margin` nào (grep trống). | citizen-home.tsx:227-262 (không có ref/scroll) | Khi gửi: `scrollIntoView({block:"start"})` cho user bubble (đặt `scroll-mt` = chiều cao header dính nếu có). Khi final: scroll tới `<article>` của câu trả lời với `scroll-margin-top`. Tôn trọng `prefers-reduced-motion` (behavior:"auto"). Không cướp focus khỏi textarea. | S |
| B3 | P1 | Lỗi trước khi mở stream (mất mạng, 4xx) hiện ở ĐẦU `<main>` dưới dạng `role="status"` 14px màu muted, xa composer và biến mất khỏi tầm nhìn khi hội thoại dài; không có nút thử lại; không phải alert. Người dùng bấm gửi và thấy "không có gì xảy ra". | citizen-home.tsx:219-223; use-ask.ts:307-316 | Hiển thị lỗi ngay trên composer (inline, `role="alert"`, icon + chữ, có nút "Gửi lại"); xóa khi người dùng gõ tiếp. Giữ câu hỏi trong textarea (đã đúng). | S |
| B4 | P1 | Không có "Dừng" khi đang chờ; chờ RAG 10-30s nhưng chỉ có 2 bước + skeleton 2 thanh cố định, không có ước lượng, không có timeout UI, không cho hủy hay sửa câu hỏi. Nielsen #3 (user control). | step-progress.tsx:54-90; use-ask.ts (abortRef chỉ abort khi unmount) | Nút "Dừng" trong khối chờ (gọi `abortRef.abort()`, đặt câu hỏi lại vào textarea). Sau 20-30s hiện "Câu hỏi đang mất nhiều thời gian hơn bình thường" + Dừng/Chờ thêm. | M |
| B5 | P2 | Nút gửi khi bận chỉ `aria-disabled` không đổi giao diện: người thấy bấm không phản hồi (thông báo "Đang xử lý câu trả lời trước" chỉ cho SR). | question-composer.tsx:25-26, 89-102; use-ask.ts:243-246 | Style `aria-disabled:opacity-50 aria-disabled:cursor-not-allowed` + tooltip/text nhỏ "Đang xử lý..." hiển thị. | S |
| B6 | P1 | Enter xuống dòng, chỉ Ctrl/Cmd+Enter gửi và KHÔNG có gợi ý nào trên giao diện (grep "Ctrl" chỉ có trong comment). Người dùng phổ thông gõ Enter, thấy xuống dòng, không biết cách gửi bằng phím. (Đã xác nhận: Enter -> "abc\n".) | question-composer.tsx:47-59; strings.ts:251-261 | Chuẩn chat: Enter gửi, Shift+Enter xuống dòng (đã dùng ở ChatGPT/Zalo); nếu giữ spec thì thêm gợi ý hiển thị "Ctrl+Enter để gửi" (ẩn trên cảm ứng). Trên mobile, bàn phím ảo đã có nút gửi nên ổn. | S |
| B7 | P2 | `<h1>` "Bạn đang gặp chuyện gì?" vẫn nằm trên cùng sau khi đã hỏi (là câu mời, không phải tiêu đề hội thoại); chiếm ~60px mobile và gây hiểu nhầm là câu hỏi. | citizen-home.tsx:228-233 | Sau lượt đầu: h1 thành `sr-only` ("Hội thoại") hoặc tiêu đề = câu hỏi đầu rút gọn. | S |
| B8 | P1 | Mỗi câu trả lời kèm footer 1 disclaimer + 3 gạch đầu dòng dài (~230px mobile), lặp y nguyên ở mọi lượt, cộng thêm disclaimer ở composer: tổng 3 lần nhắc "không phải tư vấn pháp lý". Pha loãng chính cảnh báo cần đọc (ngoại lệ, giới hạn kho). | answer-card.tsx:255-266; strings.ts:340-346; question-composer.tsx:113-115 | Giữ 1 dòng disclaimer ở footer + 1 link "Giới hạn của câu trả lời" mở dialog chứa 3 ý; chỉ hiển thị mở rộng khi có ngoại lệ (đã có logic). Bỏ disclaimer thứ hai ở composer khi đã đăng nhập. | S |
| B9 | P2 | Skeleton chờ luôn 2 thanh 2/3 và 1/2 chiều rộng, không phản ánh kích thước card; chuyển sang answer gây giật bố cục (spec: skeleton giữ chiều cao xấp xỉ). | step-progress.tsx:85-88 | Skeleton cao tương đương card trung bình (min-height ~160px) để giảm layout shift. | S |
| B10 | P2 | Đơn thoại tiếp theo/"hỏi tiếp" không có chỉ báo ngữ cảnh: `history: []` luôn rỗng, chỉ `conversation_id` phía server giữ ngữ cảnh. Người dùng không biết câu sau có nối với câu trước hay không; không có nút "Cuộc trò chuyện mới" để reset. | use-ask.ts:262-270 | Thêm nút "Cuộc trò chuyện mới" (xem C1) và chữ nhỏ "Hỏi tiếp trong cuộc trò chuyện này". | S |

### 2.3 Nhãn tin cậy, trích dẫn, nguồn

| # | Mức | Vấn đề | Bằng chứng | Cách sửa chuẩn | Effort |
|---|---|---|---|---|---|
| C0 | P1 | Nhãn dùng emoji hệ điều hành (✅⚠️❌), không phải glyph SVG như DESIGN/EXPERIENCE quy định (circle-check, half circle, circle-slash). Hệ quả: hình dạng và màu phụ thuộc nền tảng (Windows/Android/iOS khác nhau); ❌ đỏ chói trong band "refuse" xám-trung tính mâu thuẫn nguyên tắc "refusal không phải lỗi, không đỏ"; màu `text-ok/warn/refuse` áp lên emoji vô tác dụng (LegendRows). Về hình dạng, ✅/❌ vốn khác biệt nên không phụ thuộc màu: điểm cộng, nhưng ⚠️ dễ đọc là "cảnh báo lỗi" hơn "một phần". | trust-label.tsx:300-311; strings.ts:296-316; trust-legend.tsx:7-21 | Thay bằng 3 SVG lucide (CircleCheck, CircleDashed/Contrast, CircleSlash) đúng token màu; giữ nhãn chữ làm kênh chính. Phần ✅/⚠️/❌ trong chữ SMALL_TALK (strings.ts:240) cũng nên bỏ. | S |
| C1 | P1 | Spec yêu cầu nhãn "Đủ căn cứ" luôn đi kèm câu phạm vi "✅ nghĩa là tìm thấy văn bản được trích dẫn; không bảo đảm kết luận pháp lý đúng cho trường hợp của bạn". Trên card, UI chỉ hiển thị `trust_summary.text` của backend (ở fake chỉ là "Mỗi ý dưới đây kèm điều luật..."); lời giải thích đầy đủ chỉ nằm sau nút "?". Người dân dễ đọc band xanh + dấu tick là "câu trả lời đúng". Cần kiểm tra trên backend thật xem text có chứa câu phạm vi không; nếu không, UI phải tự thêm (đây là chrome do UI sở hữu). | trust-label.tsx:312-319; strings.ts:294-295; EXPERIENCE.md "Trust and Refusal Language" | Hiển thị 1 dòng cố định dưới supporting sentence của variant `fully`: "Nhãn này cho biết có điều luật được trích, không bảo đảm đúng với trường hợp của bạn." | S |
| C2 | P2 | Citation chip cao 28px (desktop) / 38px mobile, nằm trong đoạn văn; đạt 24px của WCAG 2.5.8 nhưng thấp hơn mục tiêu 44px trong spec; chip dài (tên điều đầy đủ) xuống dòng làm đoạn văn khó đọc. Trên thiết bị cảm ứng dễ bấm nhầm khi 2 chip liền nhau. | citation-chip.tsx:311; ảnh m-06 | Chip hiển thị dạng ngắn "Điều 36 · BLLĐ 2019" (backend nên cấp `short_display`); cho `min-h-9` trên cảm ứng và khoảng cách >= 8px giữa chip; hoặc xếp chip dưới đoạn claim thành 1 hàng. | M |
| C3 | P2 | Bottom sheet nguồn vẽ "tay nắm" kéo nhưng không kéo được (chỉ `aria-hidden` trang trí): affordance giả. Trong sheet 90vh, nội dung điều luật cuộn trong vùng con trong khi sheet cũng có thể cuộn, dễ lồng cuộn. | source-dialog.tsx:269-272 | Bỏ tay nắm hoặc cài kéo-để-đóng thật (có nút Đóng thay thế - đã có). Đảm bảo chỉ một vùng cuộn. | S |
| C4 | P2 | Cột nguồn desktop trống ("Chọn một trích dẫn để xem nguồn.") cho tới khi bấm; không tự chọn trích dẫn đầu tiên nên 40% màn hình trống ở trạng thái mặc định, đồng thời nút "Mở PDF gốc tại trang của điều này" mở tab mới qua `window.open("about:blank")` + thăm dò, dễ bị chặn popup (đã có xử lý "blocked"). | source-column.tsx:22-31; source-viewer.tsx:344 | Tự mở trích dẫn đầu tiên khi có answer (không cướp focus) để cột nguồn có nội dung ngay; hoặc làm PDF link thật `href` với `target=_blank` khi URL có sẵn, chỉ probe khi 403. | M |
| C5 | P2 | Overline "NGUỒN ĐANG XEM" in hoa, thừa (cột đã là `aside` có nhãn). | strings.ts:26; source-viewer.tsx:367-371 | Bỏ hoặc sentence case. | S |
| C6 | P2 | Thông điệp thất bại hiển thị cause line kỹ thuật ("Chưa kiểm tra được căn cứ của câu trả lời" cho `grounding_unavailable`): spec nói mã này không xảy ra ở prod; nếu lọt sẽ gợi ý "lỗi hệ thống kiểm tra" làm người dùng nghi ngờ mọi câu trả lời. Heading "Chưa trả lời được, thử lại" ghép hành động vào tiêu đề. | failure-turn.tsx:11-23, 408-410; strings.ts:281-285 | Gộp thành 1 câu "Chưa có câu trả lời. Câu hỏi của bạn đã được giữ lại." + nút "Thử lại"; bỏ cause line `grounding_unavailable` khỏi registry prod. | S |

### 2.4 Lịch sử hội thoại và tài khoản

| # | Mức | Vấn đề | Bằng chứng | Cách sửa chuẩn | Effort |
|---|---|---|---|---|---|
| D1 | P0/P1 | "Lịch sử trò chuyện" ở /account là danh sách chỉ-đọc kiểu nhật ký: title + ngày + nút xóa; KHÔNG có link mở lại (`section[aria-labelledby=history-heading] a` = 0), và trang chủ không tải hội thoại cũ (state chỉ trong bộ nhớ: use-ask.ts:101-103, reload -> 0 `article`). Người dùng được hứa "Lưu lịch sử và hỏi tiếp" (register subline) nhưng không thể xem lại câu trả lời đã nhận, trong khi người dân cần quay lại căn cứ pháp lý. Có thể coi là P0 về tính lừa người dùng (copy hứa lưu lịch sử). | history-section.tsx:217-241; strings.ts (REGISTER.subline: "Tạo tài khoản để lưu lịch sử và hỏi tiếp."); use-ask.ts:101-103 | Làm đúng luồng H của spec: route `/c/[id]` hoặc `?c=` tải messages (không chạy lại), rail/drawer trên trang chủ, nút "Cuộc trò chuyện mới". Tối thiểu: đổi mỗi dòng ở /account thành link mở hội thoại. Nếu hoãn: sửa copy đăng ký/tài khoản để khỏi hứa. | L |
| D2 | P2 | Trang /account là một route tách riêng, khác hẳn shell trang chủ (không header, không thương hiệu); mật khẩu, lịch sử, đăng xuất gộp trong 1 Card; "Đăng xuất" nằm cuối trang dưới danh sách lịch sử có thể dài. | app/account/page.tsx:35-63 | Giữ nhưng thêm header/brand thống nhất và đưa "Đăng xuất" lên đầu hoặc đã có trong avatar menu (nên bỏ khỏi cuối trang). | S |
| D3 | P2 | Xóa tất cả lịch sử: hộp thoại xác nhận có `Không thể hoàn tác`, nhưng nút kích hoạt dùng `variant="outline"` (trông vô hại) và nằm ngay cạnh danh sách. | history-section.tsx:244-265 | Nút kích hoạt dùng chữ đỏ/destructive-outline; giữ dialog (autofocus nên ở nút Hủy). | S |

### 2.5 Đăng nhập / đăng ký / quên mật khẩu / xác minh

| # | Mức | Vấn đề | Bằng chứng | Cách sửa chuẩn | Effort |
|---|---|---|---|---|---|
| E1 | P1 | Lỗi 429 (đăng nhập quá nhiều lần) được hiển thị như mất mạng: "Không kết nối được. Kiểm tra mạng và thử lại." — sai nguyên nhân, người dùng sẽ thử đi thử lại và bị khóa lâu hơn. | login-form.tsx:154 | Tách 429: "Bạn đã thử quá nhiều lần. Đợi vài phút rồi đăng nhập lại hoặc đặt lại mật khẩu." | S |
| E2 | P1 | Lỗi "Email hoặc mật khẩu không đúng" không kèm đường thoát: không có link "Quên mật khẩu?" bên trong alert (link nằm cuối form, dưới nút). Focus chuyển về ô Email, không về alert. | login-form.tsx:116, 235-237, 283-296 | Đặt link "Quên mật khẩu?" cạnh nhãn Mật khẩu (vị trí chuẩn) và/hoặc là `action` trong alert (AlertMessage đã hỗ trợ `action`). | S |
| E3 | P2 | Mỗi trường đều gắn " (bắt buộc)" (kể cả email/mật khẩu trên form đăng nhập): nhiễu thị giác; thực hành tốt là chỉ đánh dấu trường tùy chọn. | form-field.tsx:322-325 | Bỏ hậu tố; dùng `required`/`aria-required` + ghi "(không bắt buộc)" cho trường tùy chọn (admin Field đã làm vậy). | S |
| E4 | P2 | Trang đăng nhập nháy: render chỉ có h1 trong card cho tới khi `getClaims()` xong rồi mới hiện form (đổi chiều cao card, layout shift). Không có brand/đường về trang chủ trên login (register có `APP_NAME`, login thì không). | login-form.tsx:189-195, 209-213 | Render form ngay, chỉ ẩn khi đã có session; thêm brand "Căn Cứ" + link "Về trang hỏi đáp" vào AuthCard. | S |
| E5 | P2 | Màn xác minh email khi mở trực tiếp/ tab mới (không có pending email) chỉ còn h1 "Kiểm tra email của bạn" và 2 link: không giải thích, không nút gửi lại: ngõ cụt nhẹ. | verify-email-panel.tsx:269-311 | Khi thiếu email: "Nhập email để gửi lại link xác nhận" + ô email + nút gửi, hoặc link về đăng ký. | S |
| E6 | P2 | Các link văn bản độc lập cao 22px (Quên mật khẩu, Đăng ký, Về đăng nhập, Đổi email...) < mục tiêu 44px của spec (đạt WCAG 2.5.8 nhờ khoảng cách nhưng thấp trên cảm ứng). | đo walk-log: "Quên mật khẩu? 308x22" | `min-h-touch-target inline-flex items-center` cho các link này. | S |
| E7 | P2 | Giọng văn không nhất quán: trang hỏi dùng "Mình"/"bạn", auth dùng "Chúng tôi", từ "link" lẫn tiếng Anh ("Gửi link mới", "Gửi lại link"). | strings.ts (auth) 28, 77; SMALL_TALK | Chọn 1 ngôi ("chúng tôi" cho hệ thống, bỏ "Mình"), dùng "đường dẫn" hoặc "liên kết" nhất quán. | S |
| E8 | P2 | Spinner `animate-spin` ở nút đăng nhập/gửi lại không có `motion-reduce` thay thế (khối chờ của hỏi đáp thì có): spec yêu cầu glyph tĩnh dưới reduced-motion. Skeleton chip lĩnh vực `animate-pulse` cũng không có `motion-reduce:animate-none`. | login-form.tsx:279; resend-button.tsx:67; domain-filter.tsx:223 | Thêm `motion-reduce:animate-none` (+ chữ "Đang xử lý..."). | S |

### 2.6 Admin: kho văn bản và tải lên

| # | Mức | Vấn đề | Bằng chứng | Cách sửa chuẩn | Effort |
|---|---|---|---|---|---|
| F1 | P1 | Lỗi khi gửi (kho đầy, mạng, 4xx) hiện ở ĐẦU trang trong khi nút "Lưu và xử lý" nằm CUỐI form dài: không cuộn tới, không focus (đo: alert ngoài viewport ở cả 1440 và 390, `activeElement` = BODY vì nút bị `disabled` native lúc busy). Người dùng thấy nút tắt rồi sáng lại mà không có gì. | upload-form.tsx:333-373 (catch chỉ setAlert), 694-708 (`disabled={busy||jobLive}`), 363 `shownAlert` | Sau `setAlert`: focus + `scrollIntoView` alert (đã có `AlertMessage` focusable `tabIndex=-1`); dùng `aria-disabled` thay `disabled` để giữ focus; hiện lỗi cả gần nút gửi. | S |
| F2 | P1 | Tiến trình ingest nằm trong cột "1. Chọn tệp" phía trên form; trên mobile sau khi bấm gửi, scrollY = 1515 và khối tiến trình ngoài viewport (đo). Upload tệp tới 50MB (`putFile`) và hash SHA-256 không có chỉ báo/phần trăm; nút chỉ tắt. | upload-form.tsx:400-408, 301-316 | Sau submit: cuộn + focus tiêu đề "Tiến trình xử lý"; thêm bước "Đang tải lên 37%" bằng XHR progress; hoặc đặt tiến trình dính (sticky) cạnh nút gửi. | M |
| F3 | P1 | Hoàn tất không có bước tiếp: hiển thị "Sẵn sàng" nhưng form vẫn đầy dữ liệu, nút "Lưu và xử lý" lại bật (đo: enabled sau done) -> dễ bấm lại tạo trùng; không có "Xem trong kho" hay "Tải văn bản khác". | upload-form.tsx:129-141 (chỉ clearDraft), 694-708 | Khi done: ẩn/khóa form, hiện 2 hành động "Xem trong kho" (link `/admin#doc-...`) và "Tải văn bản khác" (reset state). Toast sonner theo spec. | S |
| F4 | P1 | Dòng văn bản đang xử lý: nút xóa `aria-disabled` nhưng giao diện y hệt nút hoạt động (opacity 1, đo), lý do chỉ ở `sr-only`: bấm không phản hồi với người nhìn. | documents-table.tsx:80-97 | `aria-disabled:opacity-50`, hiện tooltip/chú thích dòng "Đang xử lý, chưa thể xóa". | S |
| F5 | P2 | Danh sách kho không có tìm kiếm/lọc/sắp xếp/phân trang; 8 cột ở 1440 làm badge "Đang xử lý…" và "Chưa có hiệu lực" bị ngắt dòng; với 49+ văn bản sẽ khó dùng. Không có cách xem chi tiết hoặc thay thế văn bản ngoài xóa. Cột "Lĩnh vực" hiển thị slug thô khi thiếu map ("trong_tai", "khac" trong ảnh). | documents-table.tsx (không có search/sort); ảnh d-11 | Thêm ô lọc theo tên/số hiệu + lọc trạng thái; fallback nhãn lĩnh vực = "Khác" thay vì slug; rút bớt cột (gộp "Người tải lên" vào chi tiết). | M |
| F6 | P2 | Biểu mẫu tải lên dài (11+ trường) và đánh dấu mâu thuẫn: tiêu đề mục "2. Thông tin văn bản (bắt buộc)" nhưng chứa trường tùy chọn "Thay thế cho" và 2 "Câu kiểm thử" (không có chú "không bắt buộc"). Từ chuyên môn nội bộ lộ ra: "Câu kiểm thử", "Điều mong đợi", "Kiểm tra tìm kiếm: 2/2 đạt". Ngày dùng `type=date` hiển thị mm/dd/yyyy theo trình duyệt còn thông báo lỗi nói "YYYY-MM-DD"; spec yêu cầu dd/mm/yyyy. Metadata (tên, số hiệu...) nhập tay hoàn toàn dù PDF có thể trích tự động. | upload-form.tsx:429-700; strings.ts:98, 117-123, 163; ảnh m-16 | Nhóm "Tùy chọn nâng cao" (gập) cho succession + test question, giải thích "Câu hỏi kiểm tra sau khi lập chỉ mục (để đo chất lượng tìm kiếm)"; tiền điền tên/số hiệu từ trang đầu PDF; hiển thị định dạng ngày nhất quán. | M |
| F7 | P2 | Màn lỗi ingest in thẳng `failure_code` và các cặp khóa/giá trị `detail` thô (JSON) cho quản trị viên. | ingest-progress.tsx:59-70, 188-207 | Map mã -> hướng dẫn hành động ("PDF không có lớp chữ...") và gập chi tiết kỹ thuật vào "Chi tiết kỹ thuật". | S |
| F8 | P2 | `UPLOAD_ALERTS.network` dùng lại câu của luồng hỏi: "Không có kết nối mạng. Câu hỏi của bạn vẫn được giữ." hiện trên trang tải lên văn bản (không có "câu hỏi"). | strings.ts:179-181, 287 | Tách câu riêng: "Không có kết nối mạng. Dữ liệu đã nhập vẫn được giữ." | S |
| F9 | P2 | Shell admin không có đường sang giao diện người dân (để thử hỏi sau khi nạp văn bản); thương hiệu không phải link. Trên mobile, nav + "Đăng xuất" chiếm ~150px đầu trang. | shell.tsx:36-69 | Thêm link "Mở trang hỏi đáp" (target _blank) và gom nav thành 1 hàng. | S |

---

## 3. Phát hiện a11y (WCAG 2.2 AA)

Đã đạt: axe 0 vi phạm (6 trang x 2 viewport); focus ring `:focus-visible` 2px outline (không bị xóa); skip link; `lang="vi"`; một h1 mỗi bề mặt; dialog native (`showModal`) với focus vào "Đóng" và trả focus về trigger (đo: Esc -> trở về nút "?"); sheet nguồn: focus vào heading, Esc trả focus về chip; bảng admin có caption/scope; ingest có `role=progressbar` + `aria-valuetext`; `aria-live` một kênh; không tràn ngang ở 390px.

Chưa đạt hoặc đáng lo:

| # | Mức | Vấn đề | Bằng chứng | Sửa | Effort |
|---|---|---|---|---|---|
| X1 | P1 | WCAG 2.4.3/3.3.1 cho lỗi submit admin: focus rơi BODY, alert ngoài viewport (F1). | đo walk2 | Xem F1 | S |
| X2 | P1 | Kích thước đích: link độc lập 22px, nút "Gửi link mới" 78x18 (reset-password), chip trích dẫn 28px; spec cam kết 44px. Đạt 2.5.8 (24px/khoảng cách) nhưng không đạt cam kết của chính dự án. | đo walk-log | `min-h-touch-target` | S |
| X3 | P2 | Tab order trùng lặp: khách có 2 điểm dừng cùng hành động (ô "Đăng nhập để đặt câu hỏi" + nút "Gửi câu hỏi"); chip lĩnh vực: Tab dừng ở cả 4 chip lẫn mũi tên (không roving tabindex) -> +4 phím Tab trước mỗi lần tới nội dung. | walk-log tab order; domain-filter.tsx:140-172 | Roving tabindex (1 điểm dừng cho nhóm); khách: gộp vào 1 nút. | S |
| X4 | P2 | Skip link chỉ nhảy tới `<main>`; người dùng bàn phím vẫn đi qua 7 điểm dừng header/lọc trước composer; không có skip tới ô nhập. | citizen-home.tsx:196-201 | Thêm skip "Tới ô nhập câu hỏi" hoặc để `autofocus` hợp lý sau khi tải khi đã đăng nhập (spec cấm cướp focus thì dùng skip link thứ hai). | S |
| X5 | P2 | Thông tin "đã tra X điều luật · dựa trên Y" (AnswerStatusLine) ngoài `<article>` nên SR đọc như đoạn mồ côi trước card; chữ 12px muted. | answer-card.tsx:182-193 | Đưa vào trong article (sau heading) hoặc `aria-describedby`. | S |
| X6 | P2 | Cỡ chữ nhỏ: thông báo bên thứ ba, disclaimer, trạng thái 12px (`text-caption`) trên nền trắng, độ tương phản đạt nhưng dài và quan trọng pháp lý (FR-23a) -> khó đọc cho người lớn tuổi; không có điều chỉnh khi zoom chữ 200% (composer dính chiếm gần hết viewport: chưa đo, cần kiểm 360x640@200%). | question-composer.tsx:66-68, 113 | Tối thiểu 14px cho nội dung pháp lý; cho phép composer không dính khi viewport thấp (`@media (max-height: 500px) {position: static}`). | S |
| X7 | P2 | Emoji nhãn đọc bởi SR phụ thuộc nền tảng (đã `aria-hidden` nên ổn) nhưng ngoài trường hợp đó, các chuỗi SMALL_TALK chứa ✅⚠️❌ trong văn bản sẽ được SR đọc "dấu tick xanh"... | strings.ts:240 | Bỏ emoji khỏi văn bản. | S |
| X8 | P2 | Mô-đun e2e a11y chạy trên fake backend bị lệch hợp đồng, nên có thể đang hỏng, mất lưới an toàn (xem mục 4). | fake-backend.mjs:158 vs lib/sse.ts:16 | Cập nhật fake backend; chạy `npm run e2e` trong CI. | S |

---

## 4. Drift giữa spec và triển khai

(Không đề xuất sửa tài liệu kế hoạch; chỉ liệt kê.)

1. Rail/drawer lịch sử (bề mặt H) và nút "Cuộc trò chuyện mới": không có. Spec: `<nav aria-label="Lịch sử hội thoại">`, mở lại hội thoại cũ không chạy lại truy vấn. Thực tế: /account chỉ liệt kê và xóa; không có link mở. Layout 3 cột ≥1280 (history + Q&A + nguồn) thực chất là 2 cột. Đây là drift lớn nhất.
2. Nhãn: spec = glyph SVG (circle-check/half/slash) `aria-hidden`; code = emoji.
3. Câu phạm vi của ✅ ("nghĩa là tìm thấy văn bản được trích dẫn; không bảo đảm...") bắt buộc cùng card; code chỉ hiển thị text của backend, câu giải thích đầy đủ nằm sau "?".
4. Cuộn: spec yêu cầu cuộn bubble/khối chờ vào view và giữ đầu card; code không có cuộn nào.
5. Offline: spec = chặn gửi + `role="status"` + giữ focus + retry khi có mạng; code = đặt `status` ở đầu main, không retry, không tự phục hồi.
6. Phiên hết hạn: có chuyển về login và giữ draft (khớp); nhưng không thấy focus vào banner `role=alert` (login focus vào email/heading tùy nhánh).
7. Nút đang bận: spec = `aria-disabled`, không `disabled`. Chat đúng; admin upload submit dùng `disabled` native (mất focus), Dropzone cũng `disabled` native.
8. Search-check: spec "Recall 0,82 → 0,81 ✓ ổn định"; code "Kiểm tra tìm kiếm: 2/2 đạt ✓ ổn định".
9. Thông báo hết hạn tạm: spec "Gửi lại" đếm 60s có mốc 30s/10s: code có (khớp).
10. Cỡ vùng bấm: spec 44x44 cho mọi điều khiển; link văn bản độc lập, "Gửi link mới", chip 28px chưa đạt.
11. Không dùng chữ in hoa cho nhãn (DESIGN): "NGUỒN ĐANG XEM" in hoa trong strings.ts:26; overline "Lĩnh vực/Câu hỏi thường gặp" dùng `text-overline` (tracking).
12. Bảng admin dưới 1024px: spec = thẻ xếp chồng giữ `role=region`: đã đúng (ảnh m-11).
13. Test hạ tầng: `e2e/fake-backend.mjs:158` phát `schema_version: 4` còn `lib/sse.ts:16` đòi 5 -> mọi e2e "hỏi" của fake backend sẽ thất bại (đã tái hiện: "stream contract error: expected schema_version 5, got 4"). Axe e2e vì vậy có thể đã không chạy xanh.
14. `/eval` (F) và ngôn ngữ "Kiểm tra tự động": không có (tùy chọn theo spec; ghi nhận).

---

## 5. Top 10 khuyến nghị theo thứ tự ưu tiên

1. **Cho phép mở lại hội thoại cũ** (D1, drift #1): link từ /account + route tải messages; nút "Cuộc trò chuyện mới". Nếu chưa kịp: sửa copy "lưu lịch sử" để khỏi hứa quá. (L / S)
2. **Thu gọn chrome mobile của trang hỏi** (B1, A2): composer <= ~96px, lọc lĩnh vực thành 1 điều khiển gọn, bỏ nhãn hiển thị + disclaimer lặp, empty state ngắn. (M)
3. **Cuộn và phản hồi khi gửi/nhận câu trả lời** (B2, B3, B5): scrollIntoView bubble/answer, lỗi gửi inline gần composer có `role=alert`, nút gửi bận có style rõ. (S)
4. **Sửa phản hồi lỗi + tiến trình ở tải lên admin** (F1, F2, F3): focus/scroll tới lỗi, `aria-disabled`, tiến trình tải lên, bước tiếp sau khi xong, chặn gửi lại. (M)
5. **Nhãn tin cậy**: thay emoji bằng SVG theo spec, thêm câu phạm vi cho ✅ trên card; kiểm chứng text backend thật (C0, C1). (S)
6. **Giảm lặp disclaimer** thành 1 dòng + link "Giới hạn của câu trả lời" (B8). (S)
7. **Cho người dùng quyền kiểm soát khi chờ**: nút "Dừng", thông điệp khi lâu, Enter gửi (hoặc gợi ý Ctrl+Enter) (B4, B6). (M)
8. **Sửa lỗi đăng nhập dễ gây hiểu sai**: tách 429, thêm "Quên mật khẩu?" vào alert/nhãn, bỏ "(bắt buộc)" thừa, thêm brand/đường về trang chủ (E1-E4). (S)
9. **Khôi phục lưới an toàn kiểm thử**: cập nhật `fake-backend.mjs` `schema_version` -> 5, chạy `npm run e2e` (axe) trong CI; thêm test cho các mục trên (drift #13, X8). (S)
10. **Admin kho văn bản**: tìm/lọc, nhãn lĩnh vực không lộ slug, nút xóa vô hiệu trông vô hiệu, copy mạng đúng ngữ cảnh, giảm từ chuyên môn trong form (F4, F5, F6, F8). (M)

Ghi chú vận hành: trong `next dev` có một thông báo tự đề xuất "next upgrade --agent=security" (phiên bản Next 16.4.2 bị cảnh báo lỗ hổng bảo mật). Đó là cảnh báo của công cụ, không phải yêu cầu của chủ dự án; đề xuất owner tự cân nhắc nâng cấp Next riêng, ngoài phạm vi audit UX này.
