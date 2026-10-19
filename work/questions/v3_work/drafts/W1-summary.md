# W1: câu hỏi KHÔNG TRẢ LỜI ĐƯỢC, mảng Dân sự – Hôn nhân gia đình

Ngày: 2026-10-18. Trạng thái: 36/36 câu, `review_status: pending`.

## Tệp
- `W1_unanswerable.json`: 36 item, kèm trường mở rộng ở cấp trên cùng (`expected_behavior`, `near_miss_articles`, `absence_check`, `correct_source`, `confidence`, `date_rationale`).
- `W1_unanswerable.schema_clean.json`: cùng nội dung nhưng các trường mở rộng được chuyển vào `provenance.w1`, qua `tools/schema.py --no-split`: 36 câu, 0 lỗi. Dùng bản này khi gộp vào master. `split` chưa gán.
- `_w1_src/`: script dựng (`build.py` kiểm quote, đếm từ khóa trên toàn bộ fulltext cache, tính trang) và dữ liệu nguồn từng nhóm. Chạy lại: `python build.py items_nm items_nm2 items_fp items_os items_mt`.

## Phân bổ
| Nhóm | Số câu | id |
|---|---|---|
| near_miss | 14 | `w1-un-nm-01..14` |
| false_premise | 8 | `w1-un-fp-01..08` |
| out_of_scope_detail | 8 | `w1-un-os-01..08` |
| multi_turn | 6 | `w1-un-mt-01..06` |

Domain: dan_su 14, hon_nhan_gia_dinh 22. Mọi câu có `question_date = 2025-06-01`.

- near_miss: thuế TNCN khi thừa kế, niêm yết công chứng phân chia di sản, đăng ký biến động đất đai sau thừa kế, thẩm quyền Tòa theo lãnh thổ, thời hạn kháng cáo, khấu trừ lương để thi hành án cấp dưỡng, cấm tiếp xúc (PCBLGĐ), trợ giúp pháp lý, trợ cấp tuất BHXH, thời hiệu thi hành án cấp dưỡng, quốc tịch con khi cha mẹ không thỏa thuận, biện pháp khẩn cấp tạm thời, tố tụng khi đương sự ly hôn chết, địa bàn công chứng di chúc về bất động sản.
- false_premise: hôn nhân có thời hạn, di chúc miệng "6 tháng", thời hiệu chia thừa kế đảo số (10/30 năm), hạn từ chối di sản "6 tháng", "phải có bản án mới chia tài sản chung", "di chúc chung" BLDS 2015, thừa kế nợ vô hạn, cấp dưỡng "đến 16 tuổi".
- out_of_scope_detail: mức cấp dưỡng Tòa tuyên theo địa phương, số hiệu án lệ, thống kê ly hôn 2023, mức giảm trừ gia cảnh, giá đất theo bảng giá địa phương, lệ phí kết hôn có yếu tố nước ngoài theo tỉnh, văn bản hướng dẫn Điều 59 HNGĐ, mức phạt khai sinh muộn.
- multi_turn: câu có `history` (các lượt trước đều đã đối chiếu Điều trong kho) và `standalone_rewrite`; lượt cuối không trả lời được. Schema không có question_type riêng nên dùng `question_type: unanswerable` kèm `history` (trường optional); `subtype: multi_turn`.

## Quy ước các trường
- `evidence` rỗng (validator bắt buộc với unanswerable). Điều gần đúng nằm ở `related_evidence` (có `quote` nguyên văn, đã kiểm trong fulltext, kèm trang). Với false_premise, Điều cho thấy tiền đề sai nằm ở `context_evidence`.
- `expected_behavior`: `refuse` (28, trả lời "Không tìm thấy quy định trong các văn bản đã tra cứu: ..."), `correct_premise` (6, bác tiền đề và nêu con số/quy định đúng có trong kho), `reject_premise` (2, chế định không tồn tại, fp-01 và fp-06).
- `absence_check`: `keywords` (mỗi từ khóa kèm tổng số hit và hit theo file, đếm theo nguyên từ, bỏ dấu, trên toàn bộ 49 file), `nearest_articles` (kèm `why_not`), `reason`, `scan_note`.
- `near_miss_articles`: danh sách (law_id, file, article_id, title) để script truy xuất dùng.
- `correct_source` (near_miss, một số out_of_scope/multi_turn): văn bản ngoài kho, số hiệu, Điều, URL, trích câu, `source_kind`, `confidence`.

## Điểm chưa chắc chắn (cần người duyệt)
1. **Nguồn ngoài kho đều là `unofficial`.** Chưa đối chiếu vbpl.vn/congbao (các nguồn phụ: hethongphapluat.com, tapchitoaan.vn, plo.vn...). Một số số khoản chưa xác minh, đã ghi trong `correct_source.note`. Chỉ ảnh hưởng đáp án "đúng ngoài kho", không ảnh hưởng việc kho có trả lời được hay không.
2. **Confidence low (7 câu):** nm-08 (TGPL), nm-13 (đình chỉ khi nguyên đơn ly hôn chết), mt-02, mt-03, mt-05, mt-06, os-08. Các điểm cần kiểm: ngoại lệ cấp dưỡng của khấu trừ 30% (nm-06), trợ cấp tuất một lần hay hằng tháng với 12 năm 8 tháng (nm-09), Điều 16 Luật Quốc tịch sau sửa đổi 2014 (nm-11), khai sinh muộn có bị phạt theo NĐ 82/2020 không (os-08).
3. **Bẫy ngày:** Luật Công chứng 2024 (hiệu lực 2025-07-01) và Luật BHXH 2024 (2025-07-01) chưa áp dụng tại mốc (nm-02, nm-09, nm-14); Luật Đất đai 2024 đã có hiệu lực (2024-08-01); bảng giá đất mới chỉ áp dụng từ 2026-01-01 (os-05); BLDS 2005 (kho có, hết hiệu lực 2016-12-31) là điều gây nhiễu cho fp-06.
4. **Cố ý tránh án phí/lệ phí Tòa án:** `guid_326` (NQ 326/2016/UBTVQH14) trong kho gần như không có lớp văn bản (2,5 KB), nên không kiểm chứng được. 5 file khác cũng không có text (guid_75, guid_53, guid_105, dist_28, dist_74), chủ đề không liên quan.
5. **Đã sửa các nhận định sai ban đầu về hit:** "thi hành án dân sự" thật ra có trong Luật Trọng tài thương mại (nói về thi hành phán quyết trọng tài), "biện pháp khẩn cấp tạm thời" cũng chỉ ở Luật Trọng tài; hai điểm này được đưa vào `near_miss_articles` như bẫy truy xuất (nm-06, nm-10, nm-12). NĐ 81/2021 Điều 15 viện dẫn Điều 5 NĐ 20/2021 (gần với trợ giúp xã hội); đã dùng làm bẫy ở bản đầu rồi đổi mt-05 sang chủ đề thẻ căn cước để khỏi trùng chủ đề với civ-un-015.
6. **Trùng chủ đề với item đã có:** đã tránh thời hạn hòa giải/giải quyết ly hôn, hồ sơ thuận tình ly hôn, mẫu tờ khai, phí lưu giữ di chúc, lệ phí trước bạ khi tặng cho nhà đất (civ-un-003) và trợ cấp xã hội (civ-un-015). Độ tương đồng từ vựng lớn nhất so với master là 0,29 (Jaccard), không có item ALQAC gần trùng. Một số câu còn cùng chủ đề rộng với item cũ (nm-01 thuế thừa kế vs civ-un-003 lệ phí trước bạ; os-06 lệ phí hộ tịch), nhưng tình huống và điểm hỏi khác.
7. fp-02 (di chúc miệng) và fp-08 (cấp dưỡng 16 tuổi) dựa vào mốc 2025-06-01 để kết luận; fp-05 chỉ trả lời "không bắt buộc công chứng" theo Điều 38 khoản 2 ("theo yêu cầu hoặc theo quy định của pháp luật").
8. Không mở rộng quá yêu cầu: không sửa master.json, dev.json, test.json, manifest.csv.
