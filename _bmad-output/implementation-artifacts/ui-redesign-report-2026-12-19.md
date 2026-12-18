# Báo cáo redesign UI — 2026-12-19 (chạy qua đêm)

Commits trên `develop` (chưa push):
`a3dfb4b` (checkpoint thay đổi có sẵn của bạn), `e81e320` (nền tảng), `7621aff` (các màn), `c674304` (QA).
Backup trước khi sửa: git ref `refs/backup/pre-ui-redesign`.
Ảnh chụp app thật (1440 / 1280 / 390 px, có bản giảm chuyển động `rm-*`):
`C:\Users\PC\AppData\Local\Temp\claude\c96979984c3a64ce\63abbd73-f982-45e8-b07b-c3db1aadbaf4\scratchpad\screens\`
(thư mục tạm, có thể bị dọn sau khi khởi động lại; muốn giữ thì copy ra chỗ khác).

## Kiểm tra đã chạy (sau cùng)
- `tsc --noEmit` sạch, `eslint .` sạch, `lint:tokens` OK.
- Vitest 857/857.
- Playwright 97/97, kể cả axe.
- Root pytest 130 pass. Bỏ qua 2 file vì môi trường: `test_run_pending_ingest.py` thiếu `psycopg`, `test_docker_image.py` lỗi OSError khi collect.

## 1. Nền tảng
- **Type scale:** hero 48 desktop / 32 mobile, tiêu đề màn 28, đọc 17/1.65.
- **Trích dẫn:** utility `legal-quote` (Noto Serif + viền xanh mực).
- **Motion tokens:** 120 / 200 / 240 / 160 ms, cùng một easing, có `prefers-reduced-motion` toàn cục.
- **Primitives:** Button có phản hồi nhấn và 44px trên cảm ứng. Input cao 48px.
- **Thư viện mới:** `motion` 15.0.1, `vaul` 1.1.2, `shadcn` CLI 4.24.1.
- **Magic UI:** blur-fade, border-beam, number-ticker, dot-pattern, màu đã map về token.
- **shadcn MCP:** đã cấu hình trong `.mcp.json`, cần khởi động lại Claude Code và cho phép thì mới dùng được.
- **File chính:** `web/app/globals.css`, `web/lib/motion.ts`, `web/components/ui/*`.

## 2. PasswordField, dialog xóa, Tài khoản
- **PasswordField dùng chung** (`components/ui/password-field.tsx`) cho đăng nhập, đăng ký, đặt lại và đổi mật khẩu:
  - eye 44×44, không xê dịch khi có lỗi;
  - mỗi ô có tên tiếp cận riêng, autocomplete đúng;
  - "Quên mật khẩu?" cùng hàng với label.
- **Màn Tài khoản:** 3 nhóm. Nhóm "Mật khẩu" có nút đóng/mở (`aria-expanded`) và hiệu ứng mở có chuyển động.
- **Dialog "Xóa cuộc trò chuyện?":**
  - preview tiêu đề 2 dòng; focus vào Hủy; Escape đóng; focus quay về đúng chỗ;
  - nút xếp dọc trên mobile.

## 3. Trang tra cứu và đối chiếu nguồn
- **Header khách:** logo trái, "Đăng nhập" phải.
- **Bố cục:** headline, composer và câu hỏi mẫu cùng trục 720px. Các phần hiện dần lần lượt, nền chấm mờ, viền sáng khi focus composer.
- **Lĩnh vực:** gom thành một nút "Lĩnh vực · Tất cả" ở chân composer, mở menu radio dùng được bằng bàn phím và cảm ứng.
- **Sidebar lịch sử:** dịu hơn, tiêu đề tối đa 2 dòng, ngày tương đối, menu theo hàng, highlight trượt giữa các hàng.
- **Trích dẫn → nguồn:**
  - desktop: panel nguồn trượt vào cạnh câu trả lời;
  - dưới 1280px: drawer `vaul` (bottom sheet trên mobile);
  - cuộn tới đúng khoản và nháy highlight nhẹ;
  - bấm trích dẫn khác thì panel cập nhật tại chỗ, câu trả lời không bị nhảy.

## 4. Đăng nhập và đăng ký
- **Layout 50/50:** form 384px ở vị trí cố định.
- **Panel minh họa động:** câu hỏi tự gõ → câu trả lời có nhãn "Đủ căn cứ" → thẻ điều luật. Đoạn trích là Điều 113 BLLĐ, đã đối chiếu với fulltext cache.
- **Chuyển màn:** fade + dịch 8px trong 200ms.
- **Mobile:** một cột, chỉ có form.

## 5. Kho văn bản và upload
- **Đầu trang:** dùng chung page header cho cả hai màn admin.
- **Toolbar:** ô tìm kiếm cùng 3 bộ lọc: hiệu lực, trạng thái xử lý, lĩnh vực.
- **Bảng:** số hiệu nằm dưới tên văn bản. Hiệu lực và xử lý là 2 cột riêng. Lệnh xóa nằm trong menu ⋯ cuối hàng.
- **Trạng thái bảng:** đủ loading, rỗng, không có kết quả, lỗi. Màn hẹp hiển thị dạng thẻ.
- **Upload:**
  - có drop zone và nút "Chọn tệp", hiện ngay giới hạn thực (PDF, 50 MB);
  - lỗi sai định dạng và quá dung lượng có thông báo riêng;
  - các bước: đã tải → đang xử lý → sẵn sàng tra cứu;
  - chỉ hiện % khi có dữ liệu tiến độ thật.

## 6. Motion
- Mọi màn dùng chung timing và easing.
- Ở chế độ giảm chuyển động chỉ còn fade hoặc không có hiệu ứng, kể cả drawer vaul. Đã kiểm tra bằng ảnh `rm-*`.

## Còn phụ thuộc dữ liệu/API hoặc cần bạn quyết
- `GET /v1/documents` không có tham số lọc hay phân trang, nên đang lọc phía client. Chưa có `doc_type` nên không có bộ lọc loại văn bản.
- `ArticleResponse` không có ngày hết hiệu lực. Ngoài `pdf_url` không có link nguồn gốc khác.
- `job.progress` có thể null ở đầu, lúc đó thanh tiến độ hiển thị dạng "đang xử lý".
- Lĩnh vực trong admin hiện mã thô (`trong_tai`, `khac`) với những domain chưa có nhãn.
- Không có API đổi tên hội thoại, nên menu hàng chỉ có Xóa.
- `components/auth/password-toggle.tsx` không còn dùng trong app, nhưng `tests/test_repo_layout.py` bắt buộc file này tồn tại. Cần sửa guard đó trước khi xóa.
- Ô nhập trong composer có focus ring riêng nên trông như viền đôi. Muốn đổi sang ring ở khung ngoài thì phải sửa e2e.
- Lệch tài liệu UX/planning:
  - lĩnh vực chuyển xuống chân composer;
  - dialog xóa dùng heading cố định;
  - planning docs CHƯA được cập nhật (cần bạn duyệt theo AGENTS.md).
- Có một `next start` cũ (PID 34632, build ngày 12/12) giữ cổng 3000. Playwright có thêm biến tùy chọn `E2E_PORT` / `E2E_REUSE`.
