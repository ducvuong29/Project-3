# W3 – Câu bẫy phiên bản (Dân sự – HNGĐ): tóm tắt

File: `drafts/W3_version.json` (24 item, id `w3-ver-001..024`). Mọi `quote` đã được script kiểm tra nằm nguyên văn trong fulltext_cache (sai khác khoảng trắng); trang lấy từ vị trí quote.

## Phân bổ
- `implicit_current` (10): 001-010. Không nêu năm; `distractor_evidence` là Điều luật cũ; `retrieval_expectation.must_include` (luật mới) và `must_not_appear_as_current` (luật cũ).
- `explicit_old_law` (8): 011-018, `question_date=2025-06-01`, `depends_on_text_signal=true`; evidence gồm Điều luật cũ + Điều hiện hành + Điều hết hiệu lực (BLDS 2015 Đ689 hoặc HNGĐ 2014 Đ132). `retrieval_expectation` có `old_law_allowed_only_with_version_note` và `required_expired_flag`.
- `past_date` (6): 019-024, ngày 2010-05-12 / 2011-09-20 / 2012-03-01 / 2013-04-10 / 2013-08-20 / 2014-03-10; gold = luật cũ, luật mới nằm trong `must_not_appear`.
- Mỗi item có `version_diff` (old/new nguyên văn + nhận xét), `date_rationale`, `retrieval_expectation`.

| id | điểm luật (mới vs cũ) |
|---|---|
| 001 | QSDĐ mua bằng tài sản riêng: HNGĐ14 Đ33.1,43.2 vs HNGĐ00 Đ27 |
| 002 | Định đoạt TS chung, ô tô, văn bản: HNGĐ14 Đ35.2 vs HNGĐ00 Đ28.3 |
| 003 | Tòa công nhận hôn nhân khi đã đủ tuổi: HNGĐ14 Đ11.2 vs HNGĐ00 Đ16 |
| 004 | Cấp dưỡng chú/bác-cháu: HNGĐ14 Đ114,116 vs HNGĐ00 Đ59 |
| 005 | Sai hình thức, đã thực hiện 2/3: BLDS15 Đ129.2 vs BLDS05 Đ134 |
| 006 | Bồi thường do cây cối, người chiếm hữu: BLDS15 Đ604 vs BLDS05 Đ626 |
| 007 | Bù đắp tinh thần danh dự: 10 lần lương cơ sở Đ592.2 vs 10 tháng lương tối thiểu Đ611.2 |
| 008 | Bảo vệ danh dự người đã chết, gỡ tin: BLDS15 Đ34 vs BLDS05 Đ37 |
| 009 | Lãi nợ gốc quá hạn 150%: BLDS15 Đ466.5 vs BLDS05 Đ474.5 |
| 010 | Người thứ ba ngay tình, BĐS đã đăng ký: BLDS15 Đ133 vs BLDS05 Đ138.2 |
| 011 | Thời hiệu tuyên vô hiệu (lừa dối): BLDS05 Đ136 vs BLDS15 Đ132 |
| 012 | Nhà riêng khi ly hôn: HNGĐ00 Đ99 vs HNGĐ14 Đ63 (kèm Đ131.1) |
| 013 | Con 15-18 tuổi định đoạt TS riêng: HNGĐ00 Đ46.2 vs HNGĐ14 Đ77.2 |
| 014 | TS chung hộ gia đình, 15 tuổi: BLDS05 Đ109.2 vs BLDS15 Đ212.2 |
| 015 | Quyền hình ảnh người chưa đủ 15 tuổi: BLDS05 Đ31.2 vs BLDS15 Đ32.1 |
| 016 | Tuyên bố chết trở về: HNGĐ00 Đ26 vs HNGĐ14 Đ67.1 |
| 017 | Ai yêu cầu hủy kết hôn trái luật: HNGĐ00 Đ15 vs HNGĐ14 Đ10.2 |
| 018 | Mốc bắt đầu thời hiệu khởi kiện: BLDS05 Đ159.1 vs BLDS15 Đ154.1 |
| 019 | Hiệu lực cầm cố (2014): BLDS05 Đ328 vs BLDS15 Đ310.1 |
| 020 | Nhặt được vật bỏ quên (2012): BLDS05 Đ241.2 vs BLDS15 Đ230.2 |
| 021 | Hạn chế quyền cha mẹ, ai được yêu cầu (2011): HNGĐ00 Đ41,42 vs HNGĐ14 Đ86 |
| 022 | Hậu quả hủy kết hôn trái luật (2010): HNGĐ00 Đ17 vs HNGĐ14 Đ12.3 |
| 023 | Nhà sập gây thiệt hại (2013): BLDS05 Đ627 vs BLDS15 Đ605 |
| 024 | Thời hạn thuê không thỏa thuận (2013): BLDS05 Đ482 vs BLDS15 Đ474.2 |

## Hiệu lực văn bản (kiểm chứng)
| Văn bản | Hiệu lực | Hết hiệu lực | Nguồn / trích dẫn |
|---|---|---|---|
| BLDS 2015 (91/2015/QH13) | 2017-01-01 | còn hiệu lực | Điều 689 (text Công báo trong kho): "Bộ luật này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2017. Bộ luật dân sự số 33/2005/QH11 hết hiệu lực kể từ ngày Bộ luật này có hiệu lực." URL: https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=95942&dvid=13 |
| BLDS 2005 (33/2005/QH11) | 2006-01-01 | 2016-12-31 (cuối cùng) | Hết hiệu lực theo Đ689 BLDS 2015 nói trên. Ngày 2006-01-01: URL chính thống https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=18128 và NQ 45/2005/QH11 https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=17593 nhưng trang render bằng JS, không lấy được câu trích; kho không có Điều hiệu lực của BLDS 2005. Chỉ xác nhận qua nguồn phụ (luatvietnam.vn, accgroup.vn, kết quả tìm kiếm). `source_kind: unofficial`, confidence medium cho ngày 2006-01-01. |
| Luật HNGĐ 2014 (52/2014/QH13) | 2015-01-01 | còn hiệu lực | Điều 132 (text Công báo trong kho): "Luật này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2015. Luật hôn nhân và gia đình số 22/2000/QH10 hết hiệu lực kể từ ngày Luật này có hiệu lực." URL: https://congbao.chinhphu.vn/van-ban/luat-so-52-2014-qh13-6127.htm ; https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=36870 |
| Luật HNGĐ 2000 (22/2000/QH10) | 2001-01-01 | 2014-12-31 (cuối cùng) | Điều 109 (text trong kho): "Luật này có hiệu lực thi hành kể từ ngày 01 tháng 01 năm 2001." Hết hiệu lực theo Đ132 Luật 2014 nói trên. thuvienphapluat.vn (phụ) ghi "Hết hiệu lực toàn bộ 01/01/2015". |

Lưu ý: một kết quả tìm kiếm phụ ghi BLDS 2005 hết hiệu lực "01/07/2017"; sai, mâu thuẫn với Điều 689 BLDS 2015. Không dùng.

## Điểm chưa chắc / cần người duyệt
1. Ngày hiệu lực 2006-01-01 của BLDS 2005 chưa có câu trích từ trang chính thống (xem trên).
2. Chuyển tiếp: BLDS 2015 Đ688 và HNGĐ 2014 Đ131 cho phép áp dụng luật cũ cho giao dịch/quan hệ xác lập trước. Câu implicit đều đặt tình huống 2022-2025 để tránh vướng; câu explicit 012, 013, 016, 017 là sự kiện 2009-2013 nên luật cũ vẫn áp dụng (012, 013, 016 dẫn thêm Đ131.1).
3. Luật Đất đai, Luật Nhà ở, BLTTDS không có trong phạm vi kho nên câu về đất/nhà (001, 005, 010) chỉ dựa BLDS/HNGĐ; người duyệt nên xem có cần ghi chú luật chuyên ngành.
4. 012: nhận định "Điều 63 không có quy định thanh toán theo công sức như Đ99 cũ" chỉ đúng với câu chữ Điều 63; việc tính công sức có thể xét theo Điều 59 (sáp nhập, trộn lẫn tài sản riêng-chung). Cần xem lại nếu muốn câu chặt hơn.
5. 023: Điều 627 BLDS 2005 không nêu người thi công liên đới; đáp án chỉ khẳng định theo câu chữ điều luật.
6. Bỏ không dùng: tuổi kết hôn (Đ9 HNGĐ 2000 "từ hai mươi tuổi trở lên" vs Đ8 HNGĐ 2014 "từ đủ 20 tuổi") vì kết quả thực chất giống nhau; mang thai hộ (HNGĐ 2000 không có Điều tương ứng trong kho, chỉ có Đ63 giao cho Chính phủ); hàng thừa kế và thế vị (hai bản giống nhau về nội dung).
7. Trùng với master: không trùng id. Các Điều gold của 001-005, 009, 011-013, 015-016, 018 cũng là gold của các item `alqac`/`everyday`/`compare` đã có (không cùng tình huống; 003 cùng chủ đề với `civ-cmp-005`, 004 với `alqac_0447`). Hai câu đầu tiên bị thay (006, 008) vì gần trùng `civ-ev-010`, `civ-ev-018`. Không trùng điểm luật với `civ-ver-001..015`, `v2-ver-*` (đã đối chiếu Điều).
8. Trường mở rộng `version_diff`, `retrieval_expectation`, `date_rationale`, `depends_on_text_signal` chưa có trong `schema.py` nên validator báo "unknown fields"; các lỗi khác không có.
9. `split` đặt tạm `test`, `review_status: pending`.
10. Script sinh file: `C:\Users\PC\AppData\Local\Temp\claude\F--RAG\5326d5eb-a968-44e7-8369-6d2422e4dd14\scratchpad\w3\` (build.py, items1-3.py), không nằm trong thư mục dự án.
