# F3 - Bản vá pháp lý (tóm tắt)

## Đầu ra
- `final/master_patch.json`: 1450 mục, dạng `{item_id: {set, drop, reason, source}}`. Mọi giá trị trong `set` là nội dung ghi thẳng được vào item.
  - 1 item drop: `civ-ver-009` (A1+R3).
  - 1348 mục chỉ gán `question_date` 2025-06-01 (source `coordinator`). 102 mục còn lại do A1/A2/R3 (A1 57, A1+R3 23, A2+R3 16, A1+R3+coordinator 3, R3+coordinator 3).
  - A1: 83 item đều nhận `depends_on_text_signal` và `retrieval_expectation`. Item version nhận thêm `expected_behavior`. Item có ngày khác 2025-06-01 nhận `date_rationale`.
  - 24 fix của A1 đã áp dụng. Nội dung đã viết cụ thể: `civ-ver-011/013/014/015`, `v2-ver-004/005/006`, key_facts của các item còn lại.
  - `civ-ver-013/014/015`: giữ 2025-06-01 và `depends_on_text_signal: true`. Answer và key_facts có ý hết hiệu lực. BLDS 2005 hết hiệu lực sau 31/12/2016, thay bởi BLDS 2015 (91/2015/QH13), hiệu lực 01/01/2017. HNGĐ 2000 hết hiệu lực sau 31/12/2014, thay bởi HNGĐ 2014 (52/2014/QH13), hiệu lực 01/01/2015. `version_note` của A1 ghi vào `version_diff`, vì schema không có trường `version_note`.
  - `alqac_0430/0172/0263/0362`: 2020-06-01. 6 item NĐ 293/2025: 2026-10-16. 6 item NĐ 238/2025: 2025-10-01, theo R3. `tbl-004` thêm ý Đ15.1 miễn học phí.
  - 7 item bổ sung của R3: bỏ tag `image_only_pdf_unsearched` (chỉ `v2-un-006` có tag này), thay ghi chú "6/47 PDF không có text" bằng kết quả tìm lại, `civ-un-024` đổi sang câu từ chối chuẩn, `v2-par-011` thêm cảnh báo near-miss xét nghiệm/giám định (Đ39 NĐ 105).
  - `v2-ver-004`: đã đọc Đ31.1 Luật 73/2021 trong kho. Quote khớp, đã thêm làm distractor.
  - `v2-ver-005`: đã viết lại câu "không nêu thời hạn này". `v2-ver-006`: đã bỏ khẳng định "24 tháng là luật cũ", Version Note ghi 02 năm hoặc 05 năm theo Luật 52/2019.
- `final/manifest_patch.json`: 19 văn bản.
  - Đổi ngày: `100/2015/QH13` (effective 2018-01-01, expiry 2017-12-31, replaced_by 01/VBHN-VPQH, note `never_in_force_as_enacted`), `60/2014` (expiry 2027-02-28, replaced_by 03/2026/QH16), `03/VBHN` 2014-01-01, `07/VBHN` 2017-01-01, `26/VBHN` 2009-10-01. Ngày luật gốc của VBHN nằm trong `note_append` (`original_law_effective_date`).
  - Đổi `amended_by`: 45/2019, 91/2015, 58/2010, 57/2022, 01/VBHN, 43/2019, 09/2020/TT.
  - Chỉ `note_append`: 33/2005 và các file có bản Công báo mới (75/2022, 53/2022, 105/2021, 131/2022, 74/2024, 28/2026).
  - Với `100/2015` tôi giữ cả `expiry_date` và `replaced_by` dù trùng giá trị cũ, theo yêu cầu ghi rõ. Các văn bản khác chỉ ghi trường thay đổi.
  - `52/2019/QH14` có trong `doc_decisions` của R3 nhưng không có dòng trong manifest, nên không vá.
- Script trong `final/_f3_src/`: `build_manifest_patch.py`, `build_master_patch.py`, `simulate_check.py`. Kết quả mô phỏng ở `simulate_result.json`.

## Kiểm tra mô phỏng (việc 3)
Áp cả hai patch lên bản sao trong bộ nhớ: 1449 item (sau drop). Mọi item có `question_date`. `schema.validate_question` không báo lỗi nào.
- Gold nằm ngoài hiệu lực tại `question_date` (không tính item `depends_on_text_signal`): 0 vi phạm.
- Gold ngoài hiệu lực nhưng được miễn vì `depends_on_text_signal`: 8 item. `civ-ver-013/014/015` (luật cũ), `v2-ver-012` (BLLĐ 2019 chưa hiệu lực), `v2-ver-013` (01/VBHN chưa hiệu lực), `v2-ver-014` (68/2020), `v2-ver-015`, `v2-ver-016`. Đây đều là bẫy cố ý.
- Distractor đang có hiệu lực tại ngày hỏi: 3 vi phạm, đều thuộc nhóm `explicit_old_law`.

| item | distractor | hiệu lực |
|---|---|---|
| civ-ver-013 | 91/2015/QH13 Đ590 | từ 2017-01-01 |
| civ-ver-014 | 52/2014/QH13 Đ38 | từ 2015-01-01 |
| civ-ver-015 | 91/2015/QH13 Đ468 | từ 2017-01-01 |

Đây là hệ quả trực tiếp của quyết định giữ 2025-06-01: luật hỏi đã hết hiệu lực, luật mới (distractor) đang hiệu lực. Tôi không sửa. Nếu bộ lọc ngày bật, distractor này là chunk hợp lệ về ngày. Điều phối nên miễn kiểm tra distractor cho `explicit_old_law`, hoặc chấp nhận 3 ngoại lệ.

Để đối chứng, nếu ép mọi item về 2025-06-01 thì 38 cặp gold ngoài hiệu lực sẽ xuất hiện (NĐ 293/238, Luật 116/120/129 năm 2025, 26/VBHN, 10/2012, 33/2005). Detector hoạt động đúng, và các ngày đã chốt loại hết các lỗi này.

## Điểm chưa chắc
- 12 item NĐ 293/238: confidence medium (R3). Chưa kiểm được nội dung Luật 123/2025 liên quan học phí và có hay không NĐ sửa NĐ 238.
- `v2-un-005` và `v2-un-007` còn tag `image_only_pdf_unsearched` và `needs_human`. R3 không rà hai item này nên tôi không vá. Cần kiểm tương tự.
- `review_status` của 7 item bổ sung giữ nguyên. R3 yêu cầu người duyệt đọc lại `v2-un-006` trước khi đổi.
- `v2-cov-032`: A1 đổi ngày 2023-06-01 thành 2025-06-01 và tôi đã áp dụng. A1 cho rằng NĐ 90/2024 chỉ bổ sung Danh mục II, III, không chạm Danh mục I.
- Ghi chú "6/47 PDF không có text" còn trong notes của nhiều item khác ngoài 7 item này (các item `v2-par`, `v2-un` khác). Tôi chỉ sửa 7 item theo yêu cầu.
- `91/2015` `amended_by` (142/2025 Đ86.5): confidence medium theo R3. BLDS 2005 hiệu lực 2006-01-01 chỉ có nguồn ngoài kho (NQ 45/2005).
- Phần tóm tắt dùng "02 năm hoặc 05 năm" cho Đ53 Luật Viên chức sau 52/2019 mà không gán từng mức, vì tôi chưa đọc trực tiếp Công báo. R3 đã đọc.
