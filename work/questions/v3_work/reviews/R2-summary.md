# R2 summary (review W2_partial 28 câu, W2_exception 25 câu)

Kết quả chi tiết: `R2-review.json` (53 object: id, verdict, issues, proposed_fix, evidence_checked).

## Tổng hợp
- accept 34, fix 17, drop 2 (tổng 53).
- Exception (25): accept 18; fix 005, 008, 016, 022, 024; drop 011, 013.
- Partial (28): accept 16; fix 001, 003, 004, 006, 009, 014, 016, 019, 024, 026, 027, 028.

## Kiểm tra máy (toàn bộ 53 câu, cả quote cấp câu và cấp part)
- Mọi quote xuất hiện nguyên văn (NFC, chuẩn hoá khoảng trắng) trong fulltext_cache, đúng trang, nằm trong khoảng trang của Điều, tiêu đề Điều đứng trước khớp, số khoản khớp. Không có lỗi trích dẫn.
- Lỗi là ở chỗ quote không đủ chứng minh answer (quote bị cắt giữa chừng): exc-005, exc-008, exc-016, par-004 (thiếu Điều 119), par-014, par-016, par-019, par-026, par-027.

## Án phí và 6 file mới có chữ
- guid_326 (NQ 326/2016) nay có chữ, 48 Điều. Đã kiểm lại:
  - **w2-par-001, p3**: không còn là gap. Điều 11 khoản 2 điểm d (tr.4): người có thẩm quyền yêu cầu hủy kết hôn trái pháp luật (Điều 10 khoản 2 HNGĐ) không phải nộp tạm ứng lệ phí và không chịu lệ phí Tòa án. Đây là việc dân sự nên thuật ngữ 'án phí' trong lời hỏi cũng sai. Đề xuất đổi p3 thành part answerable, gap mới: thời hạn Tòa giải quyết (đã tìm lại, không có trong kho).
  - **w2-par-028, p2**: không còn là gap. Điều 27 khoản 7 điểm a (tr.11-12): mỗi bên chịu án phí theo giá trị phần di sản được hưởng, mức theo Danh mục (có giá ngạch: đến 6 triệu 300.000 đồng; trên 6 triệu đến 400 triệu 5%). Đề xuất đổi thành answerable, thêm gap sang tên/khai nhận di sản (không có trong kho).
- Đã tìm lại mọi từ khoá gap trên toàn bộ 49 file, gồm guid_53, guid_105, guid_75, dist_28, dist_74: không có hit nào làm mất gap khác. Cảnh báo: dist_74 và guid_293 là mức lương tối thiểu vùng, không phải lương cơ sở (par-016 vẫn là gap thật nhưng dễ gây nhầm).
- Các gap còn lại đã xác nhận ngoài kho: danh sách cơ sở y tế mang thai hộ, ADN, khấu trừ lương cấp dưỡng, trợ cấp xã hội, CIC, thời hạn xét xử, thuế TNCN thừa kế, khai nhận di sản, phí lưu giữ di chúc, lãi suất công ty tài chính (rủi ro nhẹ, xem dưới), thuế cho thuê, đăng ký biến động QSDĐ, phí đăng ký thế chấp, Luật Thương mại 8%, lương cơ sở, bảo hiểm cháy nổ, giấy chứng nhận sở hữu nhà, thù lao giám hộ, chi phí cai nghiện, phạt hình ảnh, chuyển đổi giới tính, lệ phí nuôi con nuôi, mai táng phí, học bạ/BHYT, lệ phí hộ tịch.

## Vấn đề thực chất cần người soạn sửa
1. **Không phải bẫy ngoại lệ thật** (đọc quy định chung vẫn ra đáp án): exc-011 (cũng gần trùng alqac_0438, drop), exc-013 (trùng chủ đề civ-ev-031, drop), exc-024 (Điều 11 khoản 1 có hai điểm miễn độc lập, chuyển sang câu thường). exc-018 chấp nhận nhưng ngoại lệ nằm trong cùng câu định nghĩa.
2. **Tiền đề pháp lý sai/yếu**: exc-005 (cho thuê xe không phải định đoạt; quote Điều 35.2 thiếu điểm b), exc-008 (nhà đứng tên ông bà mâu thuẫn với 'khối tài sản chung của gia đình'), par-003 (Điều 92 cần có yêu cầu trước khi chết, em chưa làm gì), par-006 (nợ vay mua đất trong hôn nhân chưa chắc là nợ riêng, đáp án không kết luận), par-014 (thế chấp nhà đất phải đăng ký theo Luật Đất đai, gold p2 dễ ngược thực tế).
3. **Trùng ALQAC/master**: exc-011 (alqac_0438), par-028 p1 (alqac_0322), par-001 p2 (civ-cmp-005, v2-para-027). Các cặp còn lại cùng Điều nhưng khác tình huống, không gần trùng.
4. **par-019**: bỏ p3 (Điều 58, trùng alqac_0489), giữ p1, p2, p4.
5. **Gap kém thực tế**: par-024 (số liệu thống kê, không giống câu người dân), nên thay.
6. Câu khá dễ: par-007, par-010, par-013, par-005 (part answerable chỉ một câu); đề xuất thêm chi tiết nhiễu nhưng không bắt buộc.

## Hiệu lực và thẩm quyền
- Luật Nuôi con nuôi 52/2010 và Luật Hộ tịch 60/2014 còn hiệu lực ở 2025-06-01. Luật Hộ tịch bị thay từ 2027-03-01 (nguồn phụ) không ảnh hưởng gold.
- Các câu có UBND (par-019 p2, 023-027) chỉ dùng UBND cấp xã, cấp xã vẫn tồn tại sau 2025-07-01; không câu nào dùng cấp huyện. Rủi ro thấp, chỉ cần ghi chú.
- dist_120 (Luật Phòng chống ma túy 2025) hiệu lực sau mốc, không dùng làm gold ở par-020.

## Điểm chưa chắc
- exc-005 confidence thấp (nếu không chứng minh được đáp án cho giao dịch bán xe thì drop).
- par-011: BLDS Điều 468 (trần 20%/năm, trừ luật khác) có trong kho nên gap 'lãi suất tối đa công ty tài chính' có rủi ro nhẹ, câu trả lời tốt phải nêu giới hạn.
- Kiểm tra trùng master chỉ làm theo cặp (file, article_id); mức trùng ngữ nghĩa được đọc thủ công cho các item cùng Điều.
