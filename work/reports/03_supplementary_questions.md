# 03. Bộ câu hỏi bổ sung tự viết (bản nháp)

Ngày: 2026-10-09. File: `questions/supplementary.draft.json` (30 câu, `sup-001` đến `sup-030`, `split` = null).

## 1. Tóm tắt

| Loại | Số câu | high | medium |
|---|---|---|---|
| table | 8 | 6 | 2 |
| follow_up | 6 (3 hội thoại × 2 lượt hỏi tiếp) | 6 | 0 |
| compare | 6 | 5 | 1 |
| unanswerable | 6 | 0 | 6 |
| alqac-style (2 true_false + 2 multiple_choice) | 4 | 4 | 0 |
| **Tổng** | **30** | **21** | **9** |

Câu unanswerable được ghi medium: chúng chỉ có thể khẳng định là "không có trong corpus" sau khi grep toàn văn các PDF.

**Nguồn và cách kiểm chứng.**
- Shell không truy cập được vbpl.vn, chinhphu.vn hay thuvienphapluat (proxy trả 403). WebFetch cũng thất bại với vbpl.vn (lỗi fetch).
- Vì vậy mọi trích dẫn được đọc qua WebFetch từ: thuvienphapluat.vn (trang toàn văn), hethongphapluat.com (trang từng điều), caselaw.vn, và bản PDF Công báo hoặc văn bản ký số do các trường hoặc cổng tỉnh đăng lại (vnuf.edu.vn, pbgdpl.cantho.gov.vn, legalzone.vn).
- Mỗi đáp án được đối chiếu ở **hai nguồn độc lập**, trừ ba trường hợp: Điều 113 BLLĐ (chỉ một nguồn), cặp NĐ 168/94 (mỗi văn bản một nguồn) và NĐ 74/2024 (chỉ một bản PDF Công báo).
- WebFetch trả về văn bản đã được một mô hình nhỏ tóm lược, nên **mọi trích dẫn phải được so lại trên PDF corpus**.

**Nghị định có bảng được dùng:** 135/2020/NĐ-CP (bảng ở Điều 4, bảng ở Điều 5, Phụ lục I), 145/2020/NĐ-CP (Phụ lục II), 57/2022/NĐ-CP (Phụ lục, Danh mục I), 74/2024/NĐ-CP (bảng ở Điều 3).

**Nghị định đã kiểm tra nhưng KHÔNG có bảng dữ liệu:**
- 62/2021/NĐ-CP: Phụ lục duy nhất là mẫu giấy xác nhận nơi đậu, đỗ phương tiện. Nghị định này cũng đã bị NĐ 154/2024 thay thế.
- 168/2017/NĐ-CP: chỉ có Mẫu 01-03 (biểu mẫu).
- Phụ lục I và III của 145/2020 là biểu mẫu.

## 2. Bảng câu hỏi

| id | loại | câu hỏi | đáp án ngắn | luật / điều hoặc phụ lục | nguồn | conf. |
|---|---|---|---|---|---|---|
| sup-001 | table | Đàn ông nghỉ hưu vào năm 2026 trong điều kiện làm việc bình thường thì tuổi nghỉ hưu là bao nhiêu? | 61 tuổi 6 tháng | 135/2020/NĐ-CP Đ/PL 4 | https://thuvienphapluat.vn/van-ban/Bao-hiem/Nghi-dinh-135-2020-ND-CP-tuoi-nghi-huu-445512.aspx | high |
| sup-002 | table | Lao động nữ nghỉ hưu sớm vào năm 2030 thì tuổi thấp nhất được nghỉ hưu là bao nhiêu? | 53 tuổi 4 tháng | 135/2020/NĐ-CP Đ/PL 5 | https://thuvienphapluat.vn/van-ban/Bao-hiem/Nghi-dinh-135-2020-ND-CP-tuoi-nghi-huu-445512.aspx | high |
| sup-003 | table | Bố tôi sinh tháng 10 năm 1961, làm việc bình thường, thì được hưởng lương hưu từ tháng nào và nghỉ hưu ở tuổi bao nhiêu? | Tuổi nghỉ hưu 60 tuổi 6 tháng; thời điểm hưởng lương hưu tháng 5/2022 | 135/2020/NĐ-CP Đ/PL Phụ lục I | https://thuvienphapluat.vn/van-ban/Bao-hiem/Nghi-dinh-135-2020-ND-CP-tuoi-nghi-huu-445512.aspx | medium |
| sup-004 | table | Mẹ tôi sinh tháng 1 năm 1966, làm việc bình thường. Bà nghỉ hưu ở tuổi bao nhiêu và hưởng lương hưu từ khi nào? | 55 tuổi 4 tháng; hưởng lương hưu từ tháng 6/2021 | 135/2020/NĐ-CP Đ/PL Phụ lục I | https://thuvienphapluat.vn/van-ban/Bao-hiem/Nghi-dinh-135-2020-ND-CP-tuoi-nghi-huu-445512.aspx | medium |
| sup-005 | table | Công ty cho thuê lại lao động có được cho thuê người làm lái xe không? | Có. "Lái xe" nằm trong danh mục công việc được cho thuê lại lao động (Phụ lục II, STT 17). | 145/2020/NĐ-CP Đ/PL Phụ lục II | https://legalzone.vn/wp-content/uploads/legal-sources/labor-insurance/nghi-dinh-145-2020-nd-cp-lao-dong-phan-2.pdf | high |
| sup-006 | table | Pháp luật hiện cho phép cho thuê lại lao động đối với tổng cộng bao nhiêu loại công việc? | 20 công việc | 145/2020/NĐ-CP Đ/PL Phụ lục II | https://legalzone.vn/wp-content/uploads/legal-sources/labor-insurance/nghi-dinh-145-2020-nd-cp-lao-dong-phan-2.pdf | high |
| sup-007 | table | Cần sa thuộc danh mục chất ma túy nào theo Nghị định 57/2022? | Danh mục I (các chất ma túy tuyệt đối cấm sử dụng trong y học và đời sống xã hội), mục … | 57/2022/NĐ-CP Đ/PL Phụ lục - Danh mục I | https://caselaw.vn/van-ban-phap-luat/411652-nghi-dinh-so-57-2022-nd-cp-ngay-25-08-2022-cua-chinh-phu-quy-dinh-cac-danh-muc-chat-ma-tuy-va-tien-chat | high |
| sup-008 | table | Theo Nghị định 74/2024, lương tối thiểu tính theo giờ ở vùng I là bao nhiêu? | 23.800 đồng/giờ | 74/2024/NĐ-CP Đ/PL 3 | https://vnuf.edu.vn/wp-content/uploads/2024/07/2024_787-788_74-2024-ND-CP.pdf | high |
| sup-009 | follow_up | Còn nếu hợp đồng của tôi chỉ ký 1 năm thì sao? | Ít nhất 30 ngày (hợp đồng xác định thời hạn từ 12 tháng đến 36 tháng). | 45/2019/QH14 Đ/PL 35 | https://hethongphapluat.com/bo-luat-lao-dong-2019/dieu-35 | high |
| sup-010 | follow_up | Thế hợp đồng 6 tháng thì phải báo trước mấy ngày? | Ít nhất 03 ngày làm việc. | 45/2019/QH14 Đ/PL 35 | https://hethongphapluat.com/bo-luat-lao-dong-2019/dieu-35 | high |
| sup-011 | follow_up | Vậy đăng ký xong thì được tạm trú tối đa bao lâu? | Tối đa 02 năm và có thể gia hạn nhiều lần. | 68/2020/QH14 Đ/PL 27 | https://hethongphapluat.com/luat-cu-tru-2020/dieu-27 | high |
| sup-012 | follow_up | Còn muốn gia hạn thì phải làm trước khi hết hạn bao lâu? | Trong thời hạn 15 ngày trước ngày kết thúc thời hạn tạm trú đã đăng ký. | 68/2020/QH14 Đ/PL 28 | https://hethongphapluat.com/luat-cu-tru-2020/dieu-28 | high |
| sup-013 | follow_up | Còn với người lao động chưa thành niên thì sao? | 14 ngày làm việc. | 45/2019/QH14 Đ/PL 113 | https://hethongphapluat.com/bo-luat-lao-dong-2019/dieu-113 | high |
| sup-014 | follow_up | Thế người làm nghề đặc biệt nặng nhọc, độc hại thì được mấy ngày? | 16 ngày làm việc. | 45/2019/QH14 Đ/PL 113 | https://hethongphapluat.com/bo-luat-lao-dong-2019/dieu-113 | high |
| sup-015 | compare | Thời hiệu để kiện ra tòa về tranh chấp hợp đồng và thời hiệu khởi kiện theo thủ tục trọng tài thương mại có giống nhau không? | Không. Kiện ra Tòa án về tranh chấp hợp đồng: 03 năm (BLDS 2015 Điều 429). Khởi kiện th… | 91/2015/QH13 Đ/PL 429; 54/2010/QH12 Đ/PL 33 | https://hethongphapluat.com/bo-luat-dan-su-2015/dieu-429 | high |
| sup-016 | compare | Khi chấm dứt hợp đồng lao động không xác định thời hạn, thời gian báo trước của người lao động và của công ty có khác nhau không? | Không khác. Cả hai đều phải báo trước ít nhất 45 ngày (Điều 35 k1 a với người lao động;… | 45/2019/QH14 Đ/PL 35; 45/2019/QH14 Đ/PL 36 | https://hethongphapluat.com/bo-luat-lao-dong-2019/dieu-35 | high |
| sup-017 | compare | Thời gian tập sự của viên chức và thời gian thử việc tối đa với công việc cần trình độ cao đẳng trở lên theo Bộ luật Lao động khác nhau thế nào? | Viên chức tập sự từ 03 tháng đến 12 tháng (Luật Viên chức Điều 27 k2). Thử việc với côn… | 58/2010/QH12 Đ/PL 27; 45/2019/QH14 Đ/PL 25 | https://hethongphapluat.com/luat-vien-chuc-2010/dieu-27 | high |
| sup-018 | compare | Bộ luật Lao động và Nghị định 135/2020 có ghi giống nhau về năm tuổi nghỉ hưu đạt mức cuối cùng (nam 62, nữ 60) không? | Có. Cả hai đều ghi nam đủ 62 tuổi vào năm 2028 và nữ đủ 60 tuổi vào năm 2035, với mốc k… | 45/2019/QH14 Đ/PL 169; 135/2020/NĐ-CP Đ/PL 4 | https://hethongphapluat.com/bo-luat-lao-dong-2019/dieu-169 | high |
| sup-019 | compare | Luật cho phép nghỉ hưu sớm tối đa bao nhiêu tuổi, và theo Nghị định 135 thì từ năm 2028 tuổi nghỉ hưu thấp nhất của nam là bao nhiêu? | BLLĐ Điều 169 k3: được nghỉ hưu ở tuổi thấp hơn nhưng không quá 05 tuổi so với tuổi ngh… | 45/2019/QH14 Đ/PL 169; 135/2020/NĐ-CP Đ/PL 5 | https://hethongphapluat.com/bo-luat-lao-dong-2019/dieu-169 | high |
| sup-020 | compare | Mức ký quỹ kinh doanh lữ hành nội địa theo Nghị định 168/2017 ban đầu và theo Nghị định 94/2021 khác nhau thế nào? | NĐ 168/2017 (Điều 14 k1): 100.000.000 đồng. NĐ 94/2021 (sửa Điều 14): 20.000.000 đồng, … | 168/2017/NĐ-CP Đ/PL 14; 94/2021/NĐ-CP Đ/PL 1 | https://hethongphapluat.com/nghi-dinh-168-2017-nd-cp-ve-huong-dan-luat-du-lich.html | medium |
| sup-021 | unanswerable | Lệ phí đăng ký tạm trú qua mạng hiện nay là bao nhiêu tiền? | Không có thông tin trong tài liệu | — | — | medium |
| sup-022 | unanswerable | Không đăng ký tạm trú thì bị phạt hành chính bao nhiêu tiền? | Không có thông tin trong tài liệu | — | — | medium |
| sup-023 | unanswerable | Học phí đại học công lập năm học 2025-2026 tối đa là bao nhiêu một tháng? | Không có thông tin trong tài liệu | — | — | medium |
| sup-024 | unanswerable | Muốn đổi bằng lái xe Việt Nam sang giấy phép lái xe quốc tế thì cần những giấy tờ gì? | Không có thông tin trong tài liệu | — | — | medium |
| sup-025 | unanswerable | Tiền thưởng Tết có phải đóng thuế thu nhập cá nhân không, tính theo cách nào? | Không có thông tin trong tài liệu | — | — | medium |
| sup-026 | unanswerable | Mức lương cơ sở để tính lương cho viên chức hiện nay là bao nhiêu? | Không có thông tin trong tài liệu | — | — | medium |
| sup-027 | alqac | Con trai 19 tuổi đã đủ tuổi kết hôn theo Luật Hôn nhân và gia đình 2014. Đúng hay sai? | Sai | 52/2014/QH13 Đ/PL 8 | https://hethongphapluat.com/luat-hon-nhan-va-gia-dinh-2014/dieu-8 | high |
| sup-028 | alqac | Người chồng có quyền yêu cầu ly hôn khi vợ đang nuôi con mới 10 tháng tuổi. Đúng hay sai? | Sai | 52/2014/QH13 Đ/PL 51 | https://hethongphapluat.com/luat-hon-nhan-va-gia-dinh-2014/dieu-51 | high |
| sup-029 | alqac | Phim được dán nhãn T16 thì được phổ biến cho người xem từ bao nhiêu tuổi? | B: Từ đủ 16 tuổi trở lên | 05/2022/QH15 Đ/PL 32 | https://hethongphapluat.com/luat-dien-anh-2022/dieu-32 | high |
| sup-030 | alqac | Người nghiện ma túy từ đủ 12 đến dưới 18 tuổi bị đưa vào cơ sở cai nghiện bắt buộc trong thời hạn bao lâu? | B: Từ đủ 06 tháng đến 12 tháng | 73/2021/QH14 Đ/PL 33 | https://hethongphapluat.com/luat-phong-chong-ma-tuy-2021/dieu-33 | high |

Ghi chú: "Đ/PL" là số Điều, hoặc tên Phụ lục/Danh mục với câu table. Ô gồm nhiều URL được rút gọn về URL đầu tiên; danh sách đầy đủ (gồm URL đối chiếu) nằm trong `notes` của từng câu.

## 3. Việc cần kiểm tra trên PDF thật

1. **Số trang.** Mọi `evidence` đang có `file = null` và `start_page/end_page = null`. Cần điền sau khi có `manifest.csv` + `article_pages.py`.
   - Với câu dẫn Phụ lục, `article_id` được ghi là chuỗi "Phụ lục I", "Phụ lục II", "Phụ lục - Danh mục I". Trang phải lấy từ `appendices` trong chỉ mục, vì `map_labels.py` chỉ tra điều.
   - Cần thống nhất cách ghi `article_id` cho phụ lục (ví dụ `PL-I`).
2. **Ô gộp ở Phụ lục I NĐ 135/2020 (sup-003, sup-004).** Tuổi nghỉ hưu là ô gộp kéo dài nhiều dòng tháng sinh. Bản PDF vnuf khi trích văn bản đặt nhãn tuổi lệch dòng.
   - Cần nhìn trực tiếp trang PDF để xác nhận: nam sinh 10/1961 nghỉ hưu ở 60 tuổi 6 tháng, hưởng lương từ 5/2022; nữ sinh 01/1966 nghỉ hưu ở 55 tuổi 4 tháng, hưởng lương từ 6/2021.
   - Đây cũng là ca kiểm thử tốt cho chunking bảng.
3. **Bảng trong thân điều (NĐ 135 Điều 4, Điều 5; NĐ 74 Điều 3).**
   - Kiểm tra `find_tables` có phát hiện được không, và văn bản trích có giữ được cặp năm với tuổi không.
   - Bảng ở Điều 4 và Điều 5 có hai nửa nam/nữ đặt cạnh nhau, nên dễ bị trộn cột.
4. **Danh mục I NĐ 57/2022 (sup-007).** Kiểm tra mục ID, STT 1 và cột mã CAS 8063-14-7. Bảng dài nhiều trang và có tiêu đề cột lặp lại.
5. **Phụ lục II NĐ 145/2020 (sup-005, sup-006).** Xác nhận có đúng 20 dòng, và dòng 17 là "Lái xe".
6. **Phiên bản văn bản trong corpus.**
   - NĐ 57/2022 đã bị **NĐ 28/2026/NĐ-CP** thay thế từ 19/01/2026. Trước đó nó đã được sửa bởi NĐ 90/2024.
   - NĐ 74/2024: mức lương tối thiểu đã được điều chỉnh từ 01/01/2026 (theo báo chí; số hiệu nghị định mới chưa kiểm).
   - BLLĐ Điều 139 đã bị sửa bởi Luật Dân số 2025 (từ 01/7/2026), nên không dùng điều này.
   - Câu hỏi đã ghi rõ số nghị định. Nếu corpus chứa bản mới hơn, phải sửa đáp án hoặc bỏ câu.
7. **Luật Viên chức (sup-017).** Xác nhận PDF trong corpus là bản 2010 gốc hay văn bản hợp nhất có sửa đổi theo Luật 52/2019/QH14. Điều 27 k2 không thấy bị sửa trong các nguồn đã đọc.
8. **sup-020 (NĐ 168/2017 vs NĐ 94/2021).** Câu này chỉ hợp lệ nếu cả hai nghị định có trong corpus. Nếu không, thay bằng câu dự phòng đã kiểm chứng: so sánh thời hạn báo trước khi viên chức đơn phương chấm dứt hợp đồng không xác định thời hạn (Luật VC Đ29 k4: ít nhất 45 ngày; trường hợp ốm đau hoặc tai nạn đã điều trị 06 tháng liên tục: ít nhất 03 ngày) với BLLĐ Đ35 k1 a (45 ngày).
9. **Câu unanswerable.** Grep toàn bộ corpus PDF với các từ khóa: "lệ phí", "phạt tiền", "học phí", "giấy phép lái xe", "thuế thu nhập", "lương cơ sở" để chắc chắn không có đáp án. Nếu nhóm thêm nghị định xử phạt hoặc học phí vào corpus, sup-022 và sup-023 sẽ trở thành trả lời được.

## 4. Kết quả validate (`tools/schema.py`, không sửa schema)

- Chạy `python schema.py --no-split ../questions/supplementary.draft.json` báo 30 lỗi: `field 'split' must be str, got NoneType`. Nguyên nhân là `--no-split` chỉ bỏ qua khi khóa `split` vắng mặt, còn `split: null` vẫn bị báo lỗi.
- Bỏ khóa `split` rồi chạy lại thì còn 90 lỗi, đúng như dự kiến: `evidence[k].file must be str`, `start_page must be int`, `end_page must be int` cho 30 mục evidence (null). Không có lỗi nào khác về enum, đáp án Đúng/Sai, choices, history, compare ≥ 2 điều, hay evidence rỗng ở câu unanswerable.
- `history` dùng định dạng `{question, answer}` theo `schema.py` (bắt buộc có `question`), không dùng `{role, content}` như trong mô tả nhiệm vụ.
- `split.py` gom hội thoại theo tiền tố trước `#` (`conv3#2`). Với id `sup-0xx` theo yêu cầu, các lượt của cùng một hội thoại (sup-009/010, sup-011/012, sup-013/014) có thể bị chia sang hai split khác nhau. Nên đổi id thành `sup-conv1#2`, `sup-conv1#3`, … trước khi chạy split, hoặc xử lý thủ công.
