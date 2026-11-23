# Rà soát UI/UX web/ (2026-11-23)

Chỉ rà soát, chưa sửa code. Hai báo cáo chi tiết (có file:line, giá trị token, ảnh chụp):

- `audit-visual.md`: giao diện theo skill unslop + frontend-design; ảnh trong `screenshots/visual/`
- `audit-ux.md`: luồng sử dụng + accessibility (WCAG 2.2, axe); ảnh và log trong `screenshots/ux/`

## Kết luận

- Mức "AI slop" nhẹ: không gradient, glow hay copy hype; token kỷ luật; axe 0 lỗi trên 6 trang.
- Trông xấu vì không có nét riêng (shadcn mặc định), chi tiết không đồng bộ (4 kiểu bo góc, thiếu hover, emoji ✅⚠️❌, viền xám đậm quanh mọi control) và luồng hụt (reload mất hội thoại, mobile chỉ còn ~47% màn cho nội dung).

## Danh sách ưu tiên

| # | Mức | Việc | Effort |
|---|---|---|---|
| 1 | P0 | Thay emoji ✅⚠️❌ (`lib/strings.ts:299-311`) bằng lucide `CircleCheck` / `Contrast` / `CircleSlash` kèm chữ, đúng DESIGN.md | M |
| 2 | P0 | Đưa câu phạm vi của nhãn ra cạnh nhãn, để ✅ không bị hiểu là "đúng pháp lý" | S |
| 3 | P0 | Header và nội dung chung một lưới; giữ chỗ cột nguồn ở ≥1280 để bố cục không nhảy | M |
| 4 | P0 | Lịch sử hội thoại mở lại được + nút "Cuộc trò chuyện mới" (tính năng, tách story riêng) | L |
| 5 | P0 | Tự cuộn tới câu trả lời mới (`scrollIntoView`); lỗi gửi hiện cạnh composer | S |
| 6 | P1 | Một `<Button>` radius 10; bỏ `transition-all` (`ui/button.tsx:7`); bỏ shadow Card/Input | M |
| 7 | P1 | Hover/active cho chip, câu hỏi mẫu, chip trích dẫn, nút gửi; sửa focus ring navy trên nền navy | S |
| 8 | P1 | Bỏ viền xám ở nút chữ, giữ cho input/composer (lệch DESIGN.md, cần owner duyệt) | S |
| 9 | P1 | Admin upload: lỗi cạnh nút + focus, thanh tiến độ, khóa gửi trùng, nút xóa disabled trông khác | M |
| 10 | P1 | Giảm 9 cỡ chữ còn ~5, weight tối đa 600, đưa giá trị lẻ về lưới 4px | S |

## Direction đề xuất

Đánh bóng, không thêm tính năng. Tính cách: điềm đạm, chính xác, có trách nhiệm. Chất liệu: văn bản pháp luật in, giấy công văn. Điểm nhấn riêng: chip điều luật "Điều 81 · khoản 2" dùng nhất quán mọi chỗ trích dẫn; cột nguồn font serif có highlight đoạn được trích.

## Ngoài UI

- `web/e2e/fake-backend.mjs:158` phát `schema_version: 4`, `web/lib/sse.ts:16` đòi 5, nên e2e hỏi đáp có thể đang hỏng.
- Next 16.4.2 có cảnh báo lỗ hổng bảo mật; nâng cấp như một việc riêng.

## Tiến độ sửa

### Phase 1 — xong (2026-11-23, chưa commit)

UI primitives (Button radius 10 `rounded-control`, biến thể `chip`, không `transition-all`, bỏ shadow Card/Input), focus ring đọc được trên mọi nền, thang chữ 12/14/16/20/24 tối đa weight 600, trang auth (brand mark, nút hiện mật khẩu trong ô, link một hàng, lỗi 429 riêng), fake backend lên schema v5, lint-tokens cảnh báo thêm. Kiểm tra: typecheck, lint, lint:tokens OK; vitest 740/740; e2e 77/77 (trước đó 37/77).

### Phase 2a, 2b, 3 — xong (2026-11-24, chưa commit)

Đã làm toàn bộ checklist bên dưới, trừ các mục ghi "Chưa làm". Kiểm tra cuối: typecheck, lint OK; `lint:tokens` strict, 0 cảnh báo; vitest 749/749; e2e 87/87. Ảnh sau khi sửa: `screenshots/after/`. Mobile 390x844: vùng nội dung 66% (trước ~47%).

Chưa làm:
- Thanh lịch sử 280px ở desktop (DESIGN.md); hiện mở lại hội thoại qua `/account` và `/?c=<id>`
- Admin: menu mobile cao ~150px, tìm kiếm/lọc danh sách (F4), nhãn slug lĩnh vực (F5), thuật ngữ trong form upload (F8), radius `rounded-2xl`/`rounded-xl` trên thẻ admin
- Giới hạn API: câu trả lời mở lại không có tiêu đề phần và danh sách văn bản đã tra; retry lượt lỗi cũ hỏi lại với lĩnh vực "Tất cả"

### Checklist ban đầu

Phase 2a, phía người dân (`components/citizen/**`):
- [x] #1 Thay emoji ✅⚠️❌ (`lib/strings.ts:299-311`, `trust-label.tsx`, `trust-legend.tsx`) bằng lucide `CircleCheck` / `Contrast` / `CircleSlash`; bỏ emoji trong `SMALL_TALK.advice`
- [x] #2 Câu phạm vi của nhãn đặt cạnh nhãn
- [x] #3 Header và nội dung chung lưới; giữ chỗ cột nguồn ở ≥1280
- [x] #5 `scrollIntoView` câu trả lời mới; lỗi gửi hiện cạnh composer
- [x] Enter gửi, Shift+Enter xuống dòng, không gửi khi đang gõ IME (`question-composer.tsx:47-53`); cập nhật test liên quan
- [x] #7 Chuyển chip lĩnh vực, câu hỏi mẫu, chip trích dẫn, nút "?", nút đóng sang `<Button variant="chip|ghost|icon">`; hover/active cho nút gửi
- [x] #8 Bỏ viền xám ở nút chữ; sửa e2e `citizen-a11y.spec.ts` ("chips carry a border-strong border")
- [x] #10 Gỡ nợ lint: `font-bold`, `border-[1.5px]` ở `citation-chip.tsx`; `[18px]` ở `corpus-disclosure`, `exception-callout`, `gap-block`; `animate-pulse` thiếu `motion-reduce` ở `domain-filter`
- [x] Mobile: giảm chiều cao header + bộ lọc + composer (hiện còn ~47% màn cho nội dung); footer 3 gạch đầu dòng lặp ở mọi câu trả lời

Phase 2b, admin (`components/admin/**`, `app/admin/**`):
- [x] #9 Lỗi submit cạnh nút + chuyển focus; thanh tiến độ upload; cuộn tới tiến trình ingest trên mobile; khóa gửi trùng và có bước tiếp theo khi xong; nút xóa disabled trông khác
- [x] Bỏ `shadow-xs` ở `upload-form.tsx:48,51`; copy lỗi mạng riêng cho trang tải văn bản

Phase 3, lịch sử hội thoại (frontend; API `/v1/conversations/{id}/messages` đã có):
- [x] #4 Mở lại hội thoại từ `/account` (hiện 0 link), không mất hội thoại khi reload, nút "Cuộc trò chuyện mới"
- [x] `animate-pulse`/`animate-spin` thiếu `motion-reduce` ở account forms và confirm-dialog

Dọn dẹp cuối:
- [x] Gỡ token chữ tạm (`title-lg`, `title-md`, `title-sm`, `title-xs`, `body-md`, `caption-strong`, `overline`) trong khối TEMP của `globals.css`, `tests/tokens.test.ts` (TYPE_ALIASES), `lib/utils.ts`
- [x] Bật `lint:tokens --strict` khi hết cảnh báo
- [x] Phase 4: chạy lại toàn bộ test, chụp màn hình 1440/390 và so với audit

Cần owner quyết:
- [ ] Cập nhật `EXPERIENCE.md` (Enter gửi thay vì Ctrl+Enter) và `DESIGN.md` (nút chữ không viền, thang chữ mới, radius 10) cho khớp code
- [ ] Nâng cấp Next 16.4.2 (cảnh báo lỗ hổng), làm như một việc riêng
- [ ] Nhãn "(bắt buộc)" ở mọi field auth: giữ hay đổi

## Giới hạn

`/admin` và `/account` chỉ đánh giá qua code (không có phiên đăng nhập); thẻ câu trả lời xem qua fake backend và mockup; chưa test screen reader thật.
