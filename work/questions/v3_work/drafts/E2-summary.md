# E2 - Câu hỏi ngoại lệ (exception) - bản nháp

## Kết quả

- 8 câu, ID `e2-001` đến `e2-008`, file `questions/v3_work/drafts/E2_exception.json`.
- Phân bố nguồn: 4 câu HNGĐ 2014 (Điều 63, 39, 93, 25); 1 câu NĐ 126/2014 (Điều 36); 1 câu Luật Nuôi con nuôi 52/2010 (Điều 24); 1 câu Luật Hộ tịch 60/2014 (Điều 7); 1 câu NQ 326/2016 (Điều 11).
- Tất cả là câu ngoại lệ thật: quy định chung cho đáp án sai hoặc không đủ, phải đọc thêm điều/khoản/điểm ngoại lệ mới ra đáp án đúng. Mỗi item có `exception_article` và `key_facts` nêu rõ ngoại lệ.

| ID | Quy định chung | Điều/khoản ngoại lệ | Tình huống một dòng |
|---|---|---|---|
| e2-001 | Điều 63 HNGĐ: nhà riêng đã dùng chung vẫn thuộc sở hữu riêng khi ly hôn | Điều 63 HNGĐ: vợ/chồng khó khăn về chỗ ở được lưu cư 06 tháng, trừ khi có thỏa thuận khác | Nhà riêng của chồng đã ở chung 8 năm; ly hôn, vợ không có chỗ ở, hai bên không có thỏa thuận; hỏi thời hạn lưu cư |
| e2-002 | Điều 39 khoản 1 HNGĐ: việc chia tài sản chung có hiệu lực theo thỏa thuận ghi trong văn bản | Điều 39 khoản 4 HNGĐ: quyền, nghĩa vụ với người thứ ba phát sinh trước thời điểm chia có hiệu lực vẫn có giá trị pháp lý, trừ khi các bên có thỏa thuận khác | Chia tài sản có hiệu lực 01/10/2024; ngân hàng đã nhận thế chấp từ 20/06/2024; hỏi quyền của ngân hàng có còn |
| e2-003 | Điều 89 khoản 1 và Điều 88 HNGĐ: xác định cha, mẹ theo huyết thống/chung sống | Điều 93 khoản 3 HNGĐ: người cho tinh trùng, noãn, phôi không phát sinh quan hệ cha, mẹ và con | Con sinh bằng IVF với tinh trùng của người bạn; người cho tinh trùng đòi xác định cha bằng kết quả ADN |
| e2-004 | Điều 25 khoản 1 HNGĐ: vợ, chồng kinh doanh chung là người đại diện hợp pháp của nhau | Điều 25 khoản 1 HNGĐ: trừ trường hợp trước khi tham gia quan hệ kinh doanh vợ chồng có thỏa thuận khác | Vợ chồng kinh doanh chung, có văn bản thỏa thuận trước chỉ chồng đại diện; vợ ký hợp đồng, công ty đã biết thỏa thuận |
| e2-005 | Điều 36 khoản 1 điểm b NĐ 126: tại thời điểm kết hôn phải tuân theo điều kiện kết hôn của pháp luật Việt Nam | Điều 36 khoản 1 điểm b NĐ 126: vi phạm vẫn được công nhận nếu hậu quả đã khắc phục hoặc việc công nhận có lợi cho phụ nữ và trẻ em | Kết hôn ở Trung Quốc khi vợ 17 tuổi; nay 24 tuổi, có con chung, xin ghi vào sổ kết hôn; huyện từ chối |
| e2-006 | Điều 24 khoản 4 Luật Nuôi con nuôi: cha mẹ đẻ mất quyền chăm sóc, cấp dưỡng, đại diện, quản lý, định đoạt tài sản riêng của con nuôi | Điều 24 khoản 4 Luật Nuôi con nuôi: trừ trường hợp cha mẹ đẻ và cha mẹ nuôi có thỏa thuận khác | Cho con làm con nuôi; có thỏa thuận mẹ đẻ tiếp tục quản lý đất riêng của con; cha mẹ nuôi phủ nhận |
| e2-007 | Điều 7 khoản 2 Luật Hộ tịch: UBND cấp huyện đăng ký hộ tịch có yếu tố nước ngoài | Điều 7 khoản 1 điểm d Luật Hộ tịch: kết hôn của công dân Việt Nam thường trú khu vực biên giới với công dân nước láng giềng thường trú khu vực biên giới thuộc thẩm quyền xã | Kết hôn Việt - Trung, cả hai thường trú khu vực biên giới; huyện trả hồ sơ, hướng dẫn xuống xã |
| e2-008 | Điều 37 khoản 1 NQ 326: người yêu cầu giải quyết việc dân sự chịu lệ phí sơ thẩm | Điều 11 khoản 2 điểm d NQ 326: cơ quan, tổ chức, cá nhân có thẩm quyền yêu cầu cấp dưỡng không phải nộp tạm ứng lệ phí, không phải chịu lệ phí | Hội LHPN xã yêu cầu Tòa buộc cha cấp dưỡng; Tòa yêu cầu nộp tạm ứng lệ phí và chịu lệ phí |

## Kiểm chứng

- Quote: `PYTHONIOENCODING=utf-8 python questions/v3_work/drafts/_check_quote_e2.py` -> 8 items, 16 quotes, **0 mismatches**, 0 errors, 0 warnings. Mọi quote khớp nguyên văn trong `data/fulltext_cache/<file>.txt` sau chuẩn hóa NFC và gộp khoảng trắng; khoảng trang khai báo đã được kiểm tra lại và khớp.
- Schema: `python tools/schema.py questions/v3_work/drafts/E2_exception.json --no-split --no-refs` -> 8 questions, **0 errors**.
- Trùng ID: 0 (không ID nào trùng `questions/eval_v2/master.json`).
- Trùng gold pair: 0. Các cặp `(law_id, article_id)` của `exception_article`: 52/2014/QH13-63, 52/2014/QH13-39, 52/2014/QH13-93, 52/2014/QH13-25, 126/2014/NĐ-CP-36, 52/2010/QH12-24, 60/2014/QH13-7, 326/2016/UBTVQH14-11. Không cặp nào đã dùng trong 30 câu exception hiện có; không cặp evidence nào trùng evidence của exception cũ hoặc câu ALQAC Dân sự - Gia đình.
- Không dùng BLDS 2015 làm gold. Không chép/diễn đạt lại câu ALQAC.

## Điểm chưa chắc chắn

1. **e2-001**: ngày quan hệ hôn nhân chấm dứt lấy theo ngày bản án phúc thẩm có hiệu lực 10/03/2025; nếu mốc thực tế khác thì ngày hết hạn lưu cư 10/09/2025 thay đổi tương ứng.
2. **e2-002**: giả định hợp đồng thế chấp do cả hai vợ chồng ký và đã đăng ký hợp lệ; đáp án chỉ xét hiệu lực của việc chia tài sản đối với quyền của ngân hàng, không xét các căn cứ vô hiệu khác.
3. **e2-003**: giả định cháu sinh trong thời kỳ hôn nhân và giấy khai sinh ghi người chồng là cha; nếu quan hệ cha con đã được xác định theo cách khác thì kết quả có thể khác.
4. **e2-005**: cụm "hậu quả của vi phạm đã được khắc phục" không được định nghĩa trong văn bản; đáp án chỉ yêu cầu cơ quan đăng ký xem xét ngoại lệ, không khẳng định đương nhiên phải công nhận.
5. **e2-006**: hiệu lực và phạm vi thỏa thuận phụ thuộc nội dung văn bản và lợi ích của con; đáp án chỉ cho mẹ đẻ quản lý, thu hoa lợi trong phạm vi thỏa thuận, không cho định đoạt đất.
6. **e2-007**: phải giữ đúng điều kiện cả hai bên "thường trú" ở khu vực biên giới; nếu một bên không thường trú thì thẩm quyền thuộc UBND cấp huyện. Item đang để `domain: dan_su` theo item Hộ tịch mẫu `w2-exc-025`, dù manifest ghi Hộ tịch thuộc `cu_tru` - cần reviewer xác nhận.
7. **e2-008**: giả định Hội Liên hiệp Phụ nữ xã là tổ chức có thẩm quyền theo khoản 2 Điều 119 HNGĐ 2014; đã dẫn chứng trực tiếp điều này trong evidence.
8. **date_rationale**: các item 2025-06-01 trong master phần lớn không có trường này; bản nháp ghi dòng chuẩn "Mốc chung của bộ đánh giá (2025-06-01)." theo các item có ghi rationale. Nếu quy ước cuối là bỏ trống thì có thể xóa.
9. **split**: không ghi `split` trong bản nháp, giống `W2_exception_final.json`; schema được chạy với `--no-split`. Pipeline chia split sau.
10. `_check_quote.py` trong thư mục drafts đã được agent E1 dùng cho bộ E1; checker của E2 là `_check_quote_e2.py` (không sửa file của E1).
