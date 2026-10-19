# E1 summary (Dân sự: câu ngoại lệ BLDS 2015)

Ngày: 2026-10-18. Mọi item có `question_date = 2025-06-01`, `source = self_written`, `author = claude-draft`, `review_status = pending`, `domain = dan_su`, `question_type = exception`. Không có trường `split` (chưa chia) và không có `date_rationale` — đây là mốc chuẩn 2025-06-01, theo RULES.md chỉ dùng `date_rationale` khi ngày khác mốc. Cách trình bày này theo mẫu `final/W2_exception_final.json`.

## Đầu ra

- `drafts/E1_exception.json`: 8 câu, `e1-001` đến `e1-008`; toàn bộ evidence là BLDS 2015 (`law_id = 91/2015/QH13`, file `core_91-2015-QH13_bo-luat-dan-su.pdf`).
- 8 câu qua `tools/schema.py --no-split`: 0 lỗi.
- Quote check bằng `drafts/_check_quote.py`: **15/15 quote khớp nguyên văn** trong `data/fulltext_cache/core_91-2015-QH13_bo-luat-dan-su.txt` (chuẩn hoá NFC, chỉ bỏ qua khác biệt khoảng trắng), **0 mismatch**.
- 15/15 khoảng trang của evidence trùng đúng `start_page`/`end_page` của Điều trong `data/article_index/core_91-2015-QH13_bo-luat-dan-su.json`.

## Danh sách câu hỏi

| ID | Quy tắc chung | Ngoại lệ (`exception_article`) | Tình huống một dòng |
|---|---|---|---|
| e1-001 | Điều 320 khoản 8 | Điều 321 khoản 4 | Công ty bán phân bón trong kho đã thế chấp cho ngân hàng; ngân hàng đòi lại hàng từ đại lý mua ngay tình. |
| e1-002 | Điều 410 khoản 1 | Điều 411 khoản 1 | Bên mua mất khả năng thanh toán, máy móc bị niêm phong; bên bán có được hoãn giao hàng không. |
| e1-003 | Điều 126 khoản 1 | Điều 126 khoản 2 | Mua đất 100 m2 nhưng thực tế chỉ 96 m2, bên bán hoàn tiền chênh lệch ngay; có được tuyên hợp đồng vô hiệu. |
| e1-004 | Điều 458 khoản 1 | Điều 458 khoản 2 | Bố tặng ô tô, giao xe nhưng chưa sang tên thì qua đời; xe có thuộc di sản thừa kế không. |
| e1-005 | Điều 254 khoản 1 | Điều 254 khoản 3 | Chia thừa kế đất thành ba thửa, thửa trong cùng bị vây bọc; chủ thửa giáp đường đòi tiền đền bù lối đi. |
| e1-006 | Điều 166 khoản 1 | Điều 167 | Thợ sửa tự bán máy ảnh cho người mua ngay tình có trả tiền; chủ sở hữu có đòi lại được không. |
| e1-007 | Điều 584 khoản 1 | Điều 584 khoản 2 | Xe tải bị sạt lở đất do mưa kỷ lục đẩy vào nhà dân; hợp tác xã có phải bồi thường 180 triệu đồng. |
| e1-008 | Điều 59 khoản 1 (câu cuối) | Điều 59 khoản 1 (câu cuối) | Người giám hộ mua đất của cháu 12 tuổi với giá cao hơn thị trường để lấy tiền chữa bệnh, có văn bản đồng ý của người giám sát; giao dịch có vô hiệu. |

Subtype: `exception_same_article` cho e1-003, e1-004, e1-005, e1-007, e1-008 (quy tắc chung và ngoại lệ cùng Điều); `exception_other_article` cho e1-001, e1-002, e1-006 (khác Điều).

## Kiểm tra trùng

- ID `e1-*`: không trùng bất kỳ ID nào trong `questions/eval_v2/master.json` (1.550 item).
- Cặp gold `(law_id, article_id)` của 8 câu không trùng cặp gold của 30 câu `question_type = exception` hiện có (master + `final/W2_exception_final.json`).
- Không có Điều BLDS nào trong evidence của 8 câu trùng với evidence của một câu exception đã có.
- Độ tương đồng 4-gram với 383 câu ALQAC Dân sự – Gia đình: cao nhất 0,20 (e1-006 với `alqac_0341` — câu đúng/sai phát biểu nguyên văn Điều 166, không phải câu tình huống); không có câu ALQAC nào bị chép hay diễn đạt lại.
- Độ tương đồng với 52 câu exception hiện có: cao nhất 0,25 (e1-004 với `w2-exc-018`; chỉ trùng cụm từ chung "mất đột ngột, không để lại di chúc", khác tình huống và Điều gold).

## Điểm chưa chắc chắn (cần reviewer)

1. **e1-003 (Điều 126 khoản 1 vs khoản 2)**: việc bên bán hoàn lại ngay tiền chênh lệch 4 m2 được coi là "có thể khắc phục ngay được sự nhầm lẫn" theo khoản 2. Cách hiểu này sát chữ luật nhưng vẫn có thể tranh luận; nếu reviewer thấy chưa chặt, có thể thay bằng tình huống mục đích giao dịch đã đạt được rõ ràng hơn.
2. **e1-004 (Điều 458 khoản 1 vs khoản 2)**: tiền đề "ô tô là động sản mà luật có quy định đăng ký quyền sở hữu" dựa vào pháp luật về đăng ký xe, không phải một Điều của BLDS. Evidence gold vẫn chỉ là BLDS 2015, nhưng nếu yêu cầu đáp án phải suy ra hoàn toàn từ text BLDS thì nên thay bằng ví dụ khác.
3. **e1-006 (Điều 166 vs Điều 167)**: Điều 167 bị mốc `=====PAGE 48=====` chèn giữa câu, nên quote chỉ lấy đoạn trên trang 48, bắt đầu bằng "trường hợp hợp đồng này là hợp đồng có đền bù...". Quote vẫn nguyên văn và chứa điều kiện ngoại lệ chính; nếu reviewer cần quote trọn câu thì phải tách thành hai evidence (một đoạn trang 47, một đoạn trang 48).
4. **e1-007 (Điều 584 khoản 1 vs khoản 2)**: chuỗi nhân quả đi qua hành vi đánh lái của tài xế. Đáp án dùng ngôn ngữ có điều kiện "không phải bồi thường nếu chứng minh được thiệt hại do sự kiện bất khả kháng"; định nghĩa sự kiện bất khả kháng nằm ở Điều 156 khoản 1 BLDS 2015 (không đưa vào evidence gold).
5. **e1-008 (Điều 59 khoản 1)**: giao dịch người giám hộ mua tài sản của người được giám hộ; ngoại lệ đòi hỏi chứng minh cả hai điều kiện "vì lợi ích của người được giám hộ" và "có sự đồng ý của người giám sát việc giám hộ". Đáp án dùng ngôn ngữ "không đương nhiên vô hiệu" vì việc chứng minh mang tính tình huống.
6. **Định dạng**: không có `split`, `date_rationale`, `inspiration_url` theo mẫu W2. Các tình huống đều tự viết, không chép văn bản từ trang hỏi đáp nào; nếu pipeline cần `split` thì `split_clusters.py` sẽ gán, nếu cần `inspiration_url` thì bổ sung sau.
