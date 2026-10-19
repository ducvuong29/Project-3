# F1: áp dụng R1 cho W1_unanswerable (36) và W3_version (24)

Đầu ra: `W1_final.json` (23), `W3_final.json` (24), `F1_moved_to_partial.json` (4), `F1_dropped.json` (11: 9 của W1, 2 của W3).
Mọi `review_status` vẫn là `pending`. Mọi quote trong 4 file đã kiểm lại bằng script (NFC, gộp khoảng trắng): khớp nguyên văn trong `fulltext_cache`, trang nằm trong khoảng trang của Điều theo `article_index`. Ba lỗi trang cũ đã sửa (w1-un-os-07 Điều 59.6 từ trang 6 thành 18; w3-ver-021 Điều 86.2 hai chỗ).

## Số liệu

| | Vào | Giữ | Sửa | Chuyển partial | Drop | Thêm mới | Ra |
|---|---|---|---|---|---|---|---|
| W1 | 36 | 18 | 5 | 4 | 9 | 0 | 23 giữ+sửa, 4 sang partial |
| W3 | 24 | 12 | 10 | 0 | 2 | 2 | 24 |

- "Giữ" = không đổi câu hỏi/đáp án; chỉ bổ sung `key_facts`, near_miss, ghi chú ngày, `scan_note`.
- W1 sửa (5): nm-13 (thu hẹp vào thời hạn/nơi gửi đơn khiếu nại), fp-02 (chỉ thêm key_facts, theo R1), fp-05 (viết lại), os-03 (viết lại), os-07 (sửa trang).
- W1 sang partial (4): os-02, os-06, mt-01, mt-02 (`question_type: partial`, `subtype: answerable_plus_gap`, có `parts`; giữ id gốc, thêm `moved_from`).
- W1 drop (9): 8 do R1 (nm-01, nm-02, nm-05, nm-08, fp-03, os-04, os-08, mt-05) và fp-04 (xem mục không đồng ý).
- W3 sửa (10): 002, 003, 004, 005, 011, 012, 013, 015, 018, 023. Giữ (12): 001, 006-010, 014, 016, 017, 019, 021, 022 (001, 017, 021, 022, 009 có bổ sung evidence theo R1).
- W3 thay thế: `w3-ver-025` (thay 020) và `w3-ver-026` (thay 024), đều `past_date`.

## Quy ước ngày (theo chỉ đạo)
- `question_date` 2025-06-01 cho mọi câu, trừ `past_date`.
- 8 câu `explicit_old_law` (011-018): giữ 2025-06-01, `depends_on_text_signal: true`; `key_facts` và `answer` nay nêu ngày cuối còn hiệu lực (BLDS 2005: 2016-12-31; HNGĐ 2000: 2014-12-31) và luật thay thế.
- ver-011 và ver-018: thêm Điều 688 khoản 1 điểm d BLDS 2015 ("Thời hiệu được áp dụng theo quy định của Bộ luật này") vào evidence, key_facts, answer, `must_include`.
- ver-025 (2018-11-12): BLLĐ 2012 hiệu lực 2013-05-01 đến 2020-12-31. ver-026 (2019-06-15): Luật Cư trú VBHN 03 hiệu lực 2014-01-01 (quy ước R3) đến 2021-06-30; Luật Cư trú 2020 hiệu lực 2021-07-01 (Điều 38 khoản 1-2 trong kho).

## Điểm không đồng ý hoặc không áp dụng nguyên văn R1 (đều có `counter_note` trong item)
1. **w1-un-fp-04 (R1 fix, F1 drop).** Hướng sửa của R1 (người thừa kế đang nợ, từ chối di sản để chủ nợ không kê biên) trùng `civ-conv08#3`. Điều 620 đã là gold của alqac_1025, civ-ev-018, civ-conv08#3, v2-para-009; câu gốc cũng trùng civ-ev-018/v2-para-009.
2. **w1-un-fp-05.** R1 gợi ý đổi sang hoa lợi, lợi tức sau khi chia (Điều 40.1), nhưng điểm đó đã là gold của `civ-cmp-006`. Viết lại thành tiền đề "chia tài sản chung thì chủ nợ chỉ đòi trên phần của người gánh nợ" (đáp án: HNGĐ Điều 39.4, 40.2; chia để trốn nợ vô hiệu theo Điều 42.2.d).
3. **w1-un-mt-02.** R1 ghi "ủy thác tư pháp 0 hit" và đề xuất hỏi thêm "có phải trả phí không". Sai với kho hiện tại: `guid_326` (NQ 326/2016, nay có chữ) có 11 hit, Điều 43-44 và Danh mục quy định "lệ phí ủy thác tư pháp ra nước ngoài" (200.000 đồng). Vế "phí" nay trả lời được, nên giữ gap ở thủ tục ủy thác (trình tự, thời gian, có bắt buộc không); Điều 44 vào `context_evidence` của p2 và near_miss. Vế "cơ quan nào buộc cấp dưỡng" = Tòa án (HNGĐ Điều 107.2, 119.1) là p1.
4. **w1-un-os-06.** R1 đề xuất câu thuần unanswerable "đăng ký tại Sở Tư pháp Đồng Nai". Tiền đề "Sở Tư pháp" sai so với Luật Hộ tịch Điều 37.1 (UBND cấp huyện nơi cư trú của công dân Việt Nam), nên bỏ khỏi đề. Theo chỉ đạo chuyển sang partial: p1 = cơ quan (Điều 37.1) và giấy tờ người nước ngoài nộp thêm (Điều 38.1), p2 = mức lệ phí tại Đồng Nai. Bỏ vế "miễn lệ phí" và con số 1 triệu như R1.
5. **w1-un-mt-01.** R1 đề xuất đổi lượt cuối thành thuần unanswerable (thời hạn, lệ phí). Theo chỉ đạo chuyển sang partial: p1 = cơ quan đăng ký tài sản và căn cứ văn bản thỏa thuận (ND 126/2014 Điều 12.3, HNGĐ Điều 38.2), p2 = hồ sơ chi tiết, thời hạn, lệ phí.
6. **w3-ver-005.** Hướng Điều 129 khoản 1 (hợp đồng thuê nhà thiếu chữ ký) cần dữ kiện "pháp luật quy định phải bằng văn bản" mà kho không có (Điều 492 BLDS 2005 đã hết hiệu lực; Luật Nhà ở ngoài kho). Đổi dữ kiện thành chưa đạt ngưỡng 2/3 (trả một nửa giá, bên bán chưa giao đất): kết luận ngược v2-exc-008, thêm Điều 131.2.
7. **w1-un-nm-13:** áp dụng R1; ghi chú thêm rằng thời hạn khiếu nại ngoài kho chưa xác minh.
8. **Quét lại:** ngoài nm-13 và nm-12 (R1 đã nêu), tôi thấy guid_326 còn chạm mt-02 (ủy thác tư pháp), nm-06 (Điều 10), os-01 (Điều 27.6). Không câu nào bị trả lời, đã đưa vào near_miss.

## Câu thay thế cho w3-ver-020 và w3-ver-024
Không dùng hướng HNGĐ 2000 Điều 66 / 2014 Điều 102.3 vì cùng mẫu "bỏ Viện kiểm sát" với 017 và 021. Hai điểm khác biệt đã đối chiếu hai bản text trong kho:
- **w3-ver-025** (BLLĐ 2012 Điều 106.2.b: tối đa 30 giờ/tháng; BLLĐ 2019 Điều 107.2.b: 40 giờ/tháng), question_date 2018-11-12, tình huống kế toán tăng ca 40 giờ/tháng đã đồng ý. Giả định công việc không thuộc nhóm được 300 giờ/năm do Chính phủ quy định (ghi trong notes).
- **w3-ver-026** (Luật Cư trú VBHN 03 Điều 22.1 không có căn cứ xóa đăng ký thường trú do vắng mặt; Luật Cư trú 2020 Điều 24.1.d có, từ 12 tháng), question_date 2019-06-15, tình huống công nhân vào Nam chưa đăng ký tạm trú. Đáp án đảo ngược theo thời điểm. Khác v2-par-007 (partial, luật 2020).
Cả hai chưa có trong master (đã kiểm: BLLĐ chỉ có alqac_1045-1047 và v2-cov về làm thêm giờ với Điều 107 BLLĐ 2019 làm gold, đây là distractor).

## Điểm chưa chắc chắn
- Đáp án ngoài kho của W1 (Luật Đất đai, THADS, BHXH, Quốc tịch, Công chứng, BLTTDS...) vẫn là nguồn phụ `unofficial`; `os-03` mới có `correct_source` confidence low (số hiệu văn bản báo cáo thống kê hộ tịch chưa xác minh).
- ver-015: dẫn Điều 21.3 BLDS 2015 như suy luận đối chiếu (hình ảnh của người chưa đủ 15 tuổi cần người đại diện), diễn đạt thận trọng, `key_facts` ghi "đối chiếu".
- ver-026 dựa ngày hiệu lực VBHN 03 theo quy ước R3 (2014-01-01); ver-007 cùng họ "tháng lương tối thiểu / lương cơ sở" với civ-ver-005 và civ-ver-013 (R1 để hội đồng cân nhắc).
- Các thư mục cùng cấp có file của agent khác (F2, F3); tôi không sửa các file đó.
