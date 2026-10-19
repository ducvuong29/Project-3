# F2 summary (áp dụng R2 cho W2_partial 28 câu, W2_exception 25 câu)

Đầu ra: `W2_partial_final.json` (28), `W2_exception_final.json` (22), `F2_dropped.json` (3 câu + 2 part bị bỏ). Mọi item `review_status: pending`, `question_date: 2025-06-01`.

## Số lượng
- Partial 28 vào, 28 ra. Giữ nguyên 15 (par-002, 005, 007, 008, 010, 012, 013, 015, 017, 018, 020, 021, 022, 023, 025; par-020 chỉ thêm `counter_note`). Sửa 13: par-001, 003, 004, 006, 009, 011, 014, 016, 019, 024, 026, 027, 028 (par-011 là chỉnh nhẹ của F2, R2 để accept).
- Exception 25 vào, 22 ra. Giữ nguyên 18. Sửa 3 (exc-008, 016, 022). Chuyển exc-024 thành `question_type: everyday` (`subtype: coverage`, bỏ `exception_article`). Drop 3: exc-005, 011, 013.
- Kiểm máy sau khi sửa: mọi quote (cấp item và cấp part) có nguyên văn trong fulltext_cache (NFC, chuẩn hoá khoảng trắng) và nằm trong khoảng trang của Điều theo article_index. `schema.validate_question` không báo lỗi (khi bỏ `counter_note` và thêm `split` tạm). So khớp từ vựng với master.json: không có item nào vượt ngưỡng trùng đáng kể (xem điểm lưu ý).

## Án phí / NQ 326/2016 (guid_326)
- **par-001**: p2 cũ (Điều 12.1, trùng civ-cmp-005/v2-para-027) bị bỏ. Nay 3 part: p1 quyền yêu cầu hủy (Điều 10.2.a); p2 trả lời được từ NQ 326 Điều 11 khoản 2 điểm d (tr.4) cộng câu dẫn khoản 2 (tr.3): người có thẩm quyền yêu cầu hủy kết hôn trái pháp luật không phải nộp tạm ứng lệ phí và không chịu lệ phí Tòa án; đáp án nêu rõ đây là việc dân sự nên là lệ phí, không phải án phí; p3 gap mới: thời hạn Tòa giải quyết yêu cầu hủy kết hôn (đã tìm lại trên 49 file, không có).
- **par-028**: p2 chuyển thành part trả lời được: NQ 326 Điều 27 khoản 7 điểm a (tr.11-12) + Danh mục án phí mục II.1.1.3 (tr.17; từ trên 6 triệu đến 400 triệu: 5% giá trị tài sản có tranh chấp). Thêm giá trị nhà 2 tỷ, hai con chung, bố mẹ chồng đã mất: di sản 1 tỷ chia 3, mỗi người khoảng 333 triệu, án phí khoảng 16,7 triệu. Giả định nửa nhà của vợ đã tách riêng, chỉ tranh chấp nửa di sản. p1 thêm Điều 651 (hàng thừa kế thứ nhất, chia đều) để khác alqac_0322. Gap mới: lệ phí trước bạ khi sang tên nhà (0 hit trên toàn kho). Danh mục án phí là phụ lục nên `article_id` ghi dạng "Danh mục án phí - mục II.1.1.3 ..." như các phụ lục khác trong master.

## Các sửa khác (theo R2)
- par-003: đổi tình huống (em đã nộp đơn yêu cầu xác định cha rồi chết) cho đủ điều kiện Điều 92; thêm Điều 3 khoản 19 (người thân thích).
- par-004: thêm Điều 119 khoản 1, 2 vào p2. par-006: đổi dữ kiện thành nợ cá độ có trước hôn nhân, p1 kết luận được nợ riêng (Điều 45 khoản 1, 3). par-009: bỏ "cho thuê".
- par-014: đổi sang ô tô; p2 thành tác dụng của đăng ký (hiệu lực đối kháng, Điều 298.2, 297.2); nối quote p1.
- par-016: thêm Điều 601.1, nối đủ điểm a, b khoản 3. par-019: bỏ p3, thêm Điều 52 khoản 2, nêu rõ anh cả đủ điều kiện.
- par-024: thay gap thống kê bằng gap "trợ cấp hằng tháng cho người nhận nuôi" (tìm 'tro cap': chỉ có hit trong NĐ học phí); p1 dùng Điều 14 khoản 1 b, c + khoản 3 (dì ruột được miễn hai điều kiện) và tách part người phải đồng ý (Điều 21.1).
- par-026: nối quote Điều 28 khoản 2; thêm part đồng ý của người từ đủ chín tuổi. par-027: nối quote Điều 25 khoản 2, thêm khoản 1 (các bên phải có mặt).
- exc-008: nối quote Điều 61 khoản 1, thêm khoản 2; đổi tình huống sang khối tài sản chung của gia đình không xác định được phần từng người. exc-016: nối quote Điều 661 tới phần gia hạn. exc-022: đổi 2013 thành 2018, bỏ "trong mọi trường hợp".

## Drop
- exc-011: trùng alqac_0438 (đã đọc trong master) và không phải bẫy thật.
- exc-013: không phải bẫy thật (Điều 651 đã đủ) và gần civ-ev-031.
- exc-005: không chứng minh được đáp án từ text. Dù là bản cho thuê hay bản bán xe theo gợi ý R2, kết luận đều phụ thuộc cách hiểu "giao dịch liên quan đến tài sản chung đó" (Điều 36) so với Điều 35 khoản 2 điểm b, c; thỏa thuận ở Điều 36 là thỏa thuận đưa tài sản vào kinh doanh, không rõ có gồm quyền bán. Theo chỉ thị thì drop.
- Hai part bị bỏ: par-001 p2 (trùng), par-019 p3 (trùng alqac_0489).

## Điểm không đồng ý hoặc lệch so với R2 (đều ghi `counter_note` trong item)
- par-026: R2 ghi nguồn "BLDS Điều 27" cho đồng ý từ chín tuổi; text kho cho thấy là BLDS Điều 28 khoản 2.
- par-028: không dùng gap "khai nhận/sang tên" R2 gợi ý vì trùng gap p2 của par-009; dùng lệ phí trước bạ.
- par-001: bỏ hẳn p2 thay vì thay bằng ý khác của Điều 10.
- par-011: R2 accept; F2 giữ gap nhưng ghi giới hạn 20%/năm của Điều 468 vào đáp án gap.
- exc-005: R2 cho phép sửa hoặc drop; F2 chọn drop.
- exc-022: chỉ đổi mốc năm, không chuyển thành bẫy phiên bản.
- par-020 (R2 accept): kiểm lại gap cai nghiện, Luật Phòng chống ma túy 2021 có nêu "được thu các khoản chi phí liên quan" nhưng không có mức tiền mỗi tháng, giữ nguyên.

## Điểm cần người duyệt lưu ý
- `counter_note` không có trong `OPTIONAL` của `schema.py`; cần bỏ trường này khi gộp vào master (validate sẽ báo unknown field).
- Thiếu `split` ở mọi item (như bản nháp); sẽ do bước build gán.
- Gần trùng chủ đề nhưng khác Điều/tình huống: par-007 với v2-para-037 (unanswerable về thời hạn hòa giải ly hôn), exc-012 với alqac_0435 (BLDS Điều 73 vs HNGĐ Điều 67), par-024 với exc-023 (cùng ngoại lệ Điều 14 khoản 3 Luật Nuôi con nuôi, khác tình huống và mục đích câu hỏi).
- par-027 (hỏi các bên phải có mặt) và exc-025 (Luật Hộ tịch Điều 6, 18) chạm cùng ý "phải có mặt" nhưng khác thủ tục (nhận cha, mẹ, con và kết hôn).
- Tính 16,7 triệu ở par-028 dựa trên suy luận số học từ Danh mục (5% của khoảng 333 triệu) và giả định chỉ tính trên phần di sản; người duyệt nên xác nhận cách trình bày.
- Nhầm lẫn thao tác: khi tạo file tạm trong thư mục scratchpad chung (`h.py`, `fix.py`, `e001.py` ở gốc scratchpad), F2 có thể đã ghi đè file cùng tên của phiên khác; công cụ của F2 nằm ở `scratchpad\f2\`.
