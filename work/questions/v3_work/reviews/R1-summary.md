# R1: review W1_unanswerable (36 câu) và W3_version (24 câu)

Kết quả chi tiết: `R1-review.json` (60 object: `id`, `verdict`, `issues[]`, `proposed_fix`, `evidence_checked`, kèm `duplicate_of`, `risk_scanned_doc` khi có).

| | accept | fix | drop |
|---|---|---|---|
| W1 | 18 | 10 | 8 |
| W3 | 12 | 10 | 2 |

## Cách kiểm
- Quote: script riêng, chuẩn hoá NFC, tìm trong từng file cache, so Điều và trang. Toàn bộ quote khớp, trừ một lỗi: `w1-un-os-07` ghi Điều 59 khoản 6 ở trang 6, thực tế trang 18 (trang 6 là Điều 11, cùng câu).
- Không-trả-lời-được (W1): quét lại bằng từ khoá bỏ dấu và từ đồng nghĩa trên toàn 49 file. Đã quét lại sau khi 6 file scan có chữ (guid_326 có 48 Điều, guid_53, guid_105, guid_75, dist_28, dist_74). Không có câu nào trở thành trả lời được nhờ 6 file này. Hai câu bị chạm: nm-13 (guid_326 Điều 18.2 nhắc đình chỉ vụ án dân sự theo Điều 217 BLTTDS, chỉ về tiền tạm ứng án phí; `risk_scanned_doc: medium`, `fix`) và nm-12 (guid_326 có lệ phí yêu cầu BPKCTT liên quan trọng tài; `low`, giữ). nm-05 và os-01 chỉ có hit liền kề (án phí phúc thẩm, án phí vụ cấp dưỡng), không trả lời điểm hỏi.
- W3: đọc nguyên văn từng cặp Điều cũ/mới. Mọi `past_date` có ngày trong thời kỳ luật cũ (2010-2014); mọi `implicit_current` là sự kiện sau 2015/2017 nên không vướng Điều 688 BLDS 2015 hay Điều 131 HNGĐ 2014.
- Trùng master: TF-IDF cộng đọc tay và đối chiếu Điều gold.

## Phát hiện chính

**W1: trùng master (8 câu drop/fix vì lý do này)**
- Drop vì trùng điểm hỏi: nm-01 (civ-un-001, thuế TNCN thừa kế), nm-02 (civ-un-002, niêm yết công chứng), nm-05 (civ-un-017, hạn kháng cáo ly hôn), nm-08 (civ-un-014, TGPL người nghèo ly hôn), os-04 (v2-un-025, giảm trừ gia cảnh), os-08 (civ-un-024, khai sinh quá hạn), mt-05 (civ-un-020, thẻ căn cước trẻ em).
- Drop fp-03: gần trùng civ-ev-019 (đất + xe máy, Điều 623.1), và Điều 623 đã là gold của 8 item. fp-04 và fp-05 (`fix`): Điều 620 và Điều 38 HNGĐ đã được 4 item dùng, tình huống gần civ-ev-018 và civ-ver-014.
- Tổng drop W1: 8 (nm-01, 02, 05, 08, fp-03, os-04, os-08, mt-05).

**W1: thực ra trả lời được một phần (cần sửa)**
- mt-01: ND 126/2014 Điều 12 khoản 2-3 (có trong kho) trả lời một phần 'nộp ở cơ quan nào, giấy tờ gì' khi đổi/cấp lại giấy chứng nhận sau chia tài sản vợ chồng. Đề xuất đổi lượt cuối sang thời hạn giải quyết hồ sơ và lệ phí cấp lại.
- mt-02: vế 'nhờ cơ quan nào buộc cấp dưỡng' được trả lời (Tòa án, HNGĐ Đ107.2, Đ119); chỉ vế ủy thác tư pháp sang Hàn Quốc là không có.
- os-02: nội dung xử lý góp tài sản riêng vào mua tài sản chung có đáp án ở HNGĐ Đ59.4, chỉ phần số hiệu án lệ là không có. Nên chuyển sang `partial` (W2).
- os-06: vế 'có được miễn lệ phí không' có thể đọc ra từ Luật Hộ tịch Đ11.1; thêm dữ kiện '1 triệu ở Hà Nội và TP.HCM' chưa xác minh.
- os-03: quá dễ (thống kê năm 2023).
- fp-01, fp-07: tiền đề sai lộ liễu, độ khó thấp, giữ nhưng có gợi ý làm khó hơn.
- Tất cả 36 câu W1 có `key_facts` rỗng; với các câu `correct_premise` (fp-02, 03, 04, 05, 07, 08) và fp-06 cần bổ sung `key_facts` (đã đề xuất cụ thể).

**W3**
- Drop w3-ver-020: Điều 241.2 BLDS 2005 và Điều 230.2 BLDS 2015 khác nhau chỉ ở từ ngữ (lương tối thiểu / lương cơ sở), đáp án như nhau, không phân biệt được lọc phiên bản.
- Drop w3-ver-024: khác biệt Điều 482.2 / 474.2 chỉ kích hoạt khi không xác định được thời hạn theo mục đích; 'thuê máy cày làm một vụ lúa' thì xác định được (khoản 1 giống nhau). Sửa cho kích hoạt thì thành civ-ev-005.
- Quy định chuyển tiếp: w3-ver-011 và w3-ver-018 bỏ sót Điều 688.1.d BLDS 2015 ('Thời hiệu được áp dụng theo quy định của Bộ luật này'). w3-ver-018 cũng quá trừu tượng, sát alqac_0501.
- Trùng tình huống master: w3-ver-005 với v2-exc-008 (Điều 129.2, điều kiện 2/3), w3-ver-013 với civ-ev-008 (16 tuổi bán xe máy), w3-ver-023 với civ-ev-023 (tường nhà đổ), w3-ver-003 trùng gold Điều 11.2 với civ-cmp-005.
- Đáp án hoặc đề thiếu dữ kiện: w3-ver-002 (ô tô 'phải đăng ký' không suy ra từ kho), w3-ver-003 (thiếu tuổi chồng), w3-ver-004 (ông bà nội còn hay mất), w3-ver-012 (câu phủ định 'Điều 63 không có quy định thanh toán công sức' không an toàn, còn Điều 59.2.b và 59.4), w3-ver-015 (khác biệt thật sự là bỏ câu cha mẹ đồng ý cho người dưới 15 tuổi, không phải thù lao), w3-ver-023 (người thợ vẫn có thể phải bồi thường theo Điều 604 BLDS 2005).
- Mẫu thay thế đề xuất cho 020/024: quyền yêu cầu xác định cha, mẹ cho con chưa thành niên (HNGĐ 2000 Điều 66 và HNGĐ 2014 Điều 102.3), diff đã kiểm; lưu ý cùng mẫu 'bỏ Viện kiểm sát' với 017 và 021.

## Điểm chưa chắc chắn của reviewer
- Nguồn ngoài kho (Luật Quốc tịch, PCBLGĐ, THADS, Đất đai, BHXH...) chỉ để chọn nhãn và tìm trùng; không xác minh lại trên nguồn chính thống. Đáp án ngoài kho của W1 vẫn là `unofficial`.
- Đã quét lại 6 file mới bằng từ khoá và đọc các hit liên quan; không đọc toàn văn guid_105, guid_53, dist_28, dist_74, nhưng chủ đề (ma túy, an ninh mạng, lương tối thiểu) không giao với câu nào của W1.
- Loại trùng master dựa TF-IDF kết hợp đọc tay các item gần nhất; các item cùng họ chủ đề nhưng khác Điều (ví dụ họ lãi suất, họ 'lương tối thiểu -> lương cơ sở') được giữ `accept` kèm ghi chú.
