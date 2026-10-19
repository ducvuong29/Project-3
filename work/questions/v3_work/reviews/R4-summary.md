# R4 review summary — 16 câu exception của E1/E2

Ngày review: 2026-10-19. Người review: R4.
File chi tiết: `questions/v3_work/reviews/R4-review.json` (object theo id câu, mỗi câu có `verdict`, `issues`, `proposed_fix`; riêng e2-007 có thêm `domain_conclusion`).
Không sửa bất kỳ draft nào của writer; mọi thay đổi chỉ nằm trong `questions/v3_work/reviews/`.

## 1. Thống kê verdict

| Nhóm | Số câu | Tỷ lệ | ID |
|---|---:|---:|---|
| accept | 6 | 37,5% | e1-002, e1-006, e2-002, e2-004, e2-006, e2-007 |
| fix | 9 | 56,25% | e1-001, e1-003, e1-004, e1-005, e1-007, e1-008, e2-003, e2-005, e2-008 |
| drop | 1 | 6,25% | e2-001 |

Tổng: 16 câu.

## 2. Bảng verdict từng câu

| ID | Verdict | Vấn đề chính |
|---|---|---|
| e1-001 | fix | Sự kiện "Tháng 6/2025" nằm sau `question_date = 2025-06-01`; đổi thành tháng 5/2025. Pháp lý đúng. |
| e1-002 | accept | Điều 410 khoản 1 vs Điều 411 khoản 1; lập luận và evidence chắc. |
| e1-003 | fix | Đáp án khẳng định mục đích xây nhà vẫn đạt được nhưng đề không chứng minh 96 m2 đủ điều kiện xây dựng; chi tiết "mua lô khác rẻ hơn" mâu thuẫn với mục đích. Thêm dữ kiện hoặc bỏ chi tiết. |
| e1-004 | fix | Tiền đề "ô tô phải đăng ký quyền sở hữu" không có trong BLDS/corpus; corpus không có văn bản đăng ký xe. Đưa tiền đề vào đề bài như dữ kiện. |
| e1-005 | fix | Ba thửa Phúc–Hòa–Tâm xếp hàng; lối đi trên thửa Phúc không nối được tới thửa Tâm vì Hòa ở giữa. Đổi thứ tự hoặc thêm lối đi qua thửa Hòa. |
| e1-006 | accept | Quote Điều 167 bắt đầu sau dấu chấm phẩy do mốc PAGE 48 chèn giữa; đã đối chiếu nguyên văn, chứa đúng mệnh đề ngoại lệ; theo tiền lệ W2, chấp nhận. |
| e1-007 | fix | Đáp án còn điều kiện "nếu chứng minh được"; căn cứ chưa đúng: xe tải là nguồn nguy hiểm cao độ, phải dùng Điều 601 khoản 1/2/3 điểm b (và Điều 156 khoản 1), không chỉ Điều 584; cần kết luận dứt khoát. |
| e1-008 | fix | Đáp án còn "không đương nhiên vô hiệu"/"nếu chứng minh được" dù đề đã đủ hai điều kiện của ngoại lệ; sửa thành "không vô hiệu" dứt khoát. |
| e2-001 | drop | Gần trùng civ-ev-040 và v2-para-022 (cùng tình huống, cùng Điều 63, cùng đáp án 06 tháng). Chỉ thêm mốc 10/03/2025 và phép tính 10/09/2025. |
| e2-002 | accept | Điều 39 khoản 1/4; khác issue với civ-cmp-007/v2-para-028 (các item compare chỉ hỏi hình thức/thời điểm hiệu lực). |
| e2-003 | fix | Đáp án dựa vào Điều 88 khoản 1 nhưng evidence thiếu Điều 88; thêm quote trang 27. |
| e2-004 | accept | Điều 25 khoản 1; thỏa thuận trước khi kinh doanh + bên thứ ba đã biết; lập luận chắc. |
| e2-005 | fix | Sinh 15/08/2001; tại 2025-06-01 mới 23 tuổi 9 tháng, không phải 24; sửa "24 tuổi" thành "23 tuổi/đã trưởng thành". |
| e2-006 | accept | Điều 24 khoản 4 Luật Nuôi con nuôi; ngoại lệ "thỏa thuận khác" được áp dụng đúng, giới hạn ở quyền quản lý/thu hoa lợi. |
| e2-007 | accept | Điều 7 khoản 1 điểm d vs khoản 2 Luật Hộ tịch; thẩm quyền xã đúng. Domain: giữ `dan_su` (xem mục 4). |
| e2-008 | fix | Nội dung đúng; notes/summary ghi "Điều 11 chưa dùng" là sai vì w2-par-001 p2 đã dùng điểm d khoản 2 Điều 11 cho tình huống hủy kết hôn trái pháp luật. Chỉ sửa notes. |

## 3. Kết quả chạy checker quote/trùng

Script: `questions/v3_work/reviews/_r4_check.py` (chạy với `PYTHONIOENCODING=utf-8`). Checker độc lập, không dùng checker của writer.

### 3.1 Quote và trang

- 16 item, 31 quote (E1: 15, E2: 16).
- **0 quote mismatch** sau chuẩn hoá NFC, thay `Ð/ð` → `Đ/đ`, gộp whitespace.
- **0 quote nằm ngoài khoảng trang của Điều trong `article_index`**.
- **0 trường hợp khoảng trang khai báo vừa không phải khoảng trang của quote vừa không phải khoảng trang của Điều**.
- Lưu ý cách hiểu: E1 khai `start_page/end_page` theo khoảng trang của cả Điều trong `article_index`; E2 khai theo trang chứa quote (một trang con trong khoảng của Điều). Cả hai đều hợp lệ; nên thống nhất quy ước khi merge (khuyến nghị dùng khoảng trang của Điều, hoặc ghi rõ quy ước trong tài liệu pipeline).
- Riêng e1-006: quote Điều 167 bắt đầu bằng "trường hợp hợp đồng này là hợp đồng có đền bù..." — đây là mệnh đề sau dấu chấm phẩy, bị mốc `=====PAGE 48=====` chèn giữa. Quote vẫn nguyên văn, chứa đúng mệnh đề ngoại lệ; không phải quote sai. W2 đã chấp nhận các quote bắt đầu bằng chữ thường/mảnh câu tương tự (w2-exc-002, 006, 007, 008, 009, 012, 014, 020, 023). Nếu muốn đầy đủ, có thể thêm một evidence quote tiêu đề Điều 167 ở trang 47; không bắt buộc.

### 3.2 Hiệu lực văn bản tại 2025-06-01

Tất cả evidence có `law_id` khớp `corpus/manifest.csv` và đều đang hiệu lực tại 2025-06-01:

| File | law_id | effective_date | expiry_date | Kết luận |
|---|---|---|---|---|
| core_91-2015-QH13_bo-luat-dan-su.pdf | 91/2015/QH13 | 2017-01-01 | — | in force |
| core_52-2014-QH13_luat-hon-nhan-va-gia-dinh.pdf | 52/2014/QH13 | 2015-01-01 | — | in force |
| guid_126-2014-ND-CP_huong-dan-luat-hon-nhan-gia-dinh.pdf | 126/2014/NĐ-CP | 2015-02-15 | — | in force (manifest ghi độ tin cậy L; ngày hiệu lực vẫn thoả) |
| dist_52-2010-QH12_luat-nuoi-con-nuoi.pdf | 52/2010/QH12 | 2011-01-01 | — | in force |
| dist_60-2014-QH13_luat-ho-tich.pdf | 60/2014/QH13 | 2016-01-01 | 2027-02-28 | in force |
| guid_326-2016-UBTVQH14_an-phi-le-phi-toa-an.pdf | 326/2016/UBTVQH14 | 2017-01-01 | — | in force |

Không item nào có `distractor_evidence`; "distractor" trong 16 câu là lập luận sai của bên đối lập được đặt trong đề, không phải văn bản hết hiệu lực. Vì vậy kiểm tra hiệu lực của distractor văn bản là không áp dụng.

### 3.3 Trùng ID / gold pair

- Không ID nào trùng với `questions/eval_v2/master.json` (1.550 item), `W2_exception_final.json` (22 item) hay `F2_dropped.json` (5 item).
- Không cặp `exception_article (law_id, article_id)` nào trùng với 30 câu `question_type = exception` hiện có trong master/W2.
- Kiểm thủ công theo Điều: các Điều gold/evidence của 16 câu không trùng evidence pair với exception cũ. Các trường hợp cùng Điều nhưng khác issue:
  - e2-002 dùng Điều 39, trùng Điều với civ-cmp-007/v2-para-028 (compare về hình thức và thời điểm hiệu lực) — khác issue (quyền của người thứ ba theo khoản 4).
  - e2-008 dùng Điều 11 khoản 2 điểm d NQ 326, trùng điểm với w2-par-001 p2 (partial, hủy kết hôn trái pháp luật) — khác tình huống (cấp dưỡng).
  - e1-007 nếu chuyển sang Điều 601 sẽ cùng Điều với w2-par-016 (partial, xe máy trượt bánh sau mưa) — khác tình huống (xe tải, sạt lở, thiệt hại tài sản).

### 3.4 Tương đồng 4-gram

- Cao nhất với master: **0,32** — e2-002 vs civ-cmp-007.
- e1-006 vs alqac_0341: 0,26; vs alqac_0342: 0,28 (các câu đúng/sai phát biểu nguyên văn Điều 166, không phải câu tình huống).
- Cross E1/E2: không cặp nào ≥ 0,40.
- Ngưỡng tự động 0,55 không bắt được trùng paraphrase. **Kiểm thủ công phát hiện e2-001 gần trùng civ-ev-040/v2-para-022** (cùng tình huống, cùng Điều 63, cùng đáp án 06 tháng); đây là lý do e2-001 bị drop.

## 4. Kết luận domain cho e2-007 (Hộ tịch)

Giữ `domain: "dan_su"` cho nhất quán với item mẫu `w2-exc-025` (cùng Luật Hộ tịch, cùng `question_type = exception`) và với đa số item Hộ tịch trong master: w2-par-025, w2-par-026, w2-par-027, w2-exc-024, w2-exc-025 đều để `dan_su`. Manifest ghi `dist_60-2014-QH13_luat-ho-tich.pdf` thuộc `cu_tru`, nhưng đó là phân loại corpus, không phải domain của câu hỏi. Nếu nhóm muốn phân loại theo luật điều chỉnh thì `hon_nhan_gia_dinh` cũng có thể biện luận (vì câu hỏi về đăng ký kết hôn), nhưng sẽ lệch item mẫu; khuyến nghị giữ `dan_su`.

## 5. Vấn đề hệ thống

1. **Thiếu `split` ở cả 16 draft.** `tools/schema.py` yêu cầu `split` nếu không chạy `--no-split`; W2 final có `split`. Pipeline sẽ gán sau; không phải lỗi nội dung, nhưng cần nhớ khi merge.
2. **`date_rationale` không nhất quán.** E1 không có; E2 có dòng "Mốc chung của bộ đánh giá (2025-06-01)." cho cả 8 câu. Không sai schema (optional), nhưng nên thống nhất: hoặc bỏ khi ngày là mốc chuẩn, hoặc thêm cho tất cả.
3. **`inspiration_url` không có ở cả 16 câu.** Là trường optional; W2 final có. Không chặn merge.
4. **Kiểm trùng của writer chưa quét toàn bộ master.** E2 chỉ kiểm exception/ALQAC nên bỏ sót civ-ev-040/v2-para-022 (everyday) khiến e2-001 gần trùng; bỏ sót w2-par-001 p2 (partial) khiến notes e2-008 ghi sai "Điều 11 chưa dùng". Đề nghị lần sau chạy kiểm trùng trên mọi `question_type` và mọi evidence pair, không chỉ exception.
5. **Quy ước trang chưa thống nhất.** E1 dùng khoảng trang của Điều; E2 dùng trang chứa quote. Cả hai hợp lệ; nên chốt một quy ước và ghi vào tài liệu pipeline.
6. **Quote bị mốc trang chèn giữa.** e1-006 là trường hợp duy nhất; đã kiểm nguyên văn và chấp nhận. Các quote khác không bị.
7. **Sai/thiếu căn cứ pháp lý cụ thể.** e1-007 dùng Điều 584 thay vì Điều 601 cho xe tải; e2-003 thiếu Điều 88 trong evidence; e1-004 dựa vào quy định đăng ký xe ngoài corpus. Đây là các fix nội dung chính.
8. **Mốc ngày/tuổi.** e1-001 có sự kiện tháng 6/2025 sau `question_date`; e2-005 ghi 24 tuổi trong khi tại 2025-06-01 mới 23 tuổi 9 tháng. Cần sửa để item nhất quán với mốc đánh giá.
9. **Không có `distractor_evidence`.** Không bắt buộc theo schema; nếu nhóm muốn mỗi câu exception có distractor văn bản riêng thì cần bổ sung, nhưng hiện tại "distractor" nằm trong đề dưới dạng lập luận sai của bên đối lập, phù hợp với kiểu câu tình huống.

## 6. Các câu cần cân nhắc giữ hay bỏ

- **e2-001 — drop.** Đây là câu duy nhất bị drop. Lý do: gần trùng hoàn toàn về tình huống + Điều 63 + đáp án với civ-ev-040 và v2-para-022. Nếu nhóm vẫn muốn có một câu Điều 63 mới, thay bằng nhánh "trừ trường hợp các bên có thỏa thuận khác" (thỏa thuận trước khi ly hôn về thời hạn ở lại), là ngoại lệ thật và không trùng hai item everyday.
- **e1-006 — accept, không cần sửa.** Quote là mảnh câu sau dấu chấm phẩy nhưng nguyên văn và chứa đúng ngoại lệ; theo tiền lệ W2. Nếu muốn đầy đủ, thêm quote tiêu đề Điều 167 trang 47 (optional).
- **e1-007 — fix, không drop.** Là bẫy ngoại lệ thật (trách nhiệm chủ sở hữu nguồn nguy hiểm cao độ vs bất khả kháng). Chỉ cần chuyển căn cứ sang Điều 601 + Điều 156 và kết luận dứt khoát.
- **e2-002 — accept.** Cùng Điều 39 với hai item compare nhưng khác issue; không trùng tình huống.
- **e2-008 — fix notes, không drop.** Cùng điểm d khoản 2 Điều 11 với w2-par-001 p2 nhưng khác tình huống (cấp dưỡng vs hủy kết hôn trái pháp luật); nội dung câu hỏi/đáp án/evidence giữ nguyên.
- **e2-007 — accept.** Domain `dan_su` theo item mẫu; xem mục 4.

## 7. Checklist đã thực hiện

- [x] Đọc RULES.md, E1/E2 drafts + summary, W2_exception_final, F2_dropped, master.json.
- [x] Quote khớp fulltext cache sau NFC/whitespace (31/31).
- [x] Điều/khoản/điểm/trang khớp article_index và nằm trong khoảng trang của Điều.
- [x] Kiểm `exception_article` của cả 16 câu.
- [x] Kiểm bẫy ngoại lệ thật: đọc quy định chung cho đáp án sai/không đủ; đọc ngoại lệ mới ra đáp án đúng.
- [x] Kiểm đáp án suy ra từ text kho; ghi các trường hợp còn phụ thuộc suy đoán (e1-003, e1-004, e1-007).
- [x] Kiểm độ khó/tính thực tế; ghi lỗi vật lý e1-005.
- [x] Kiểm ngày `question_date = 2025-06-01`, hiệu lực văn bản; ghi lỗi e1-001, e2-005.
- [x] Kiểm trùng ID/gold pair/evidence pair với master (mọi item), ALQAC Dân sự – Gia đình, W2, F2, và giữa E1/E2.
- [x] Kiểm format schema, `review_status: pending`, các trường bắt buộc; ghi các vấn đề hệ thống.
- [x] Chỉ ghi trong `questions/v3_work/reviews/`; không sửa draft, master, manifest.
