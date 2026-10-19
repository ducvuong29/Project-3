# A2 - Kiểm chứng ngày hiệu lực (ngoài mảng Dân sự - Gia đình)

Mốc đánh giá: 2025-06-01. Ngày 2026-10-18. File: `A2_docs.json`, `A2_items_affected.json`.

## 1. Văn bản (A2_docs.json): 40 văn bản
- **match: 36** (issued/effective/expiry/replaced_by đều khớp manifest).
- **mismatch: 4**
  - `100/2015/QH13` (BLHS gốc): effective_date manifest 2016-07-01 là SAI về pháp lý. Nghị quyết 41/2017/QH14 lùi hiệu lực sang 2018-01-01, cùng ngày Luật 12/2017 có hiệu lực. Text gốc chưa từng được áp dụng. Đề xuất [2018-01-01, 2017-12-31] (khoảng rỗng) hoặc cờ `never_in_force_text`. Không ảnh hưởng item (không gold nào cite).
  - `03/VBHN-VPQH`, `07/VBHN-VPQH`, `26/VBHN-VPQH`: manifest để TRỐNG effective_date (bộ lọc `effective_date <= D` sẽ lỗi). Đề xuất 2014-01-01, 2017-01-01, 2009-10-01 (ngày bản hợp nhất phản ánh đủ luật sửa); ngày luật gốc là 2007-07-01, 2006-01-01, 2007-01-01.
- Điểm chưa chắc đã giải quyết:
  - Luật Viên chức 58/2010: ngày ban hành 15/11/2010 đúng (NĐ 85/2023 và VBHN Công báo đều ghi 15/11; 29/11 không dùng). 52/2019 hiệu lực 2020-07-01; liệt kê đủ Điều bị sửa.
  - Trọng tài thương mại 54/2010: luật sửa duy nhất là Luật 81/2025/QH15 (24/6/2025, hiệu lực 2025-07-01), chỉ sửa Điều 7 khoản 3 (VBHN 60/VBHN-VPQH, Công báo 1095+1096).
  - NĐ 63/2011: sửa bởi NĐ 124/2018 (19/9/2018, hiệu lực ngay), chỉ chạm Điều 8, 10, 21, 22.
  - NĐ 85/2023 sửa NĐ 115/2020: hiệu lực 2023-12-07, >30 Điều. NĐ 90/2024 (hiệu lực 2024-07-17): chỉ bổ sung Danh mục II, III của NĐ 57/2022. NĐ 94/2021 (hiệu lực 2021-10-28): chỉ sửa Điều 14 NĐ 168/2017. TT 19/2023 (hiệu lực 2024-02-15): thêm danh mục mới (Xây dựng, Vận tải, Thương binh-Xã hội), không sửa TT 11/2020.
  - BLHS: 59/2024 (hiệu lực 2026-01-01) và 86/2025 (hiệu lực 2025-07-01) xác nhận bằng VBHN 135 (Công báo 1351+1352).
  - BLLĐ: chỉ 3 luật sửa, đều sau mốc: 71/2025 (là Luật Công nghiệp công nghệ số, KHÔNG phải Luật Việc làm; 2026-01-01), 124/2025 (GDNN, 2026-01-01), 113/2025 (Dân số, 2026-07-01).
  - Luật Giáo dục 43/2019: chỉ 123/2025 (2026-01-01). Luật Cư trú: 59/2024 (2026-01-01) và 118/2025 (2026-07-01; sửa Điều 2, 7, 12, 20, 21, 24, 26, 29, 30, 31, 33, 36). Luật PCMT 2021: 81/2025 (2025-07-01; chỉ thay "Tòa án nhân dân cấp huyện" bằng "khu vực" ở Điều 33, 34) rồi bị 120/2025 thay từ 2026-07-01 (Điều 55 ghi ngày 01/7/2026, "07/01/2026" trên Công báo chỉ là lỗi định dạng). ANM 2018: bị 116/2025 thay từ 2026-07-01.
- Nguồn Công báo có text layer cho 75/2022, 53/2022, 105/2021, 131/2022, 74/2024, 28/2026 (manifest ghi "không có / no text layer"): URL congbaocdn trong A2_docs.json.

## 2. Item (A2_items_affected.json)
- Luật Viên chức 58/2010 (Luật 52/2019 hiệu lực 2020-07-01 trước mốc): **48 item** có evidence, **21 item** nằm trên Điều bị sửa, 27 item nằm trên Điều không bị sửa.
  - **affected: 3** - `alqac_0430` (Điều 58: bỏ xét chuyển công chức không thi sau 05 năm), `alqac_0172` (Điều 53: thời hiệu 24 tháng -> 02/05 năm), `alqac_0263` (Điều 56 khoản 3: bỏ "giải quyết nghỉ hưu"). Đề xuất: gán question_date 2020-06-01 (hoặc loại).
  - **unclear: 1** - `alqac_0362` (Điều 22.2.b đổi thuật ngữ "cơ sở chữa bệnh" -> "cơ sở cai nghiện bắt buộc..."): cần người đánh giá.
  - **unaffected: 17** (trong đó 4 có `wording_drift`: chỉ đổi câu chữ). `v2-par-018` gold sai tại 2025 (36 -> 60 tháng) nhưng đã ghim 2020-03-01, trước 2020-07-01, nên giữ.
- Các sửa đổi khác trước/đúng mốc (85/2023, 90/2024, 94/2021, 19/2023, 124/2018): không item nào bị ảnh hưởng (xem `other_pre_cutoff_amendment_checks`). Lưu ý: 5 item cite NĐ 115/2020 chỉ an toàn nhờ question_date 2021/2023-06-01; nếu đổi về mốc 2025-06-01 thì phải xét lại.
- **Phát hiện ngoài yêu cầu (quan trọng): 12 item có văn bản gold CHƯA CÓ HIỆU LỰC tại mốc** vì question_date trống:
  - cite NĐ 293/2025 (hiệu lực 2026-01-01): tbl-001, tbl-002, v2-cmp-010, v2-cov-023, v2-cov-024, v2-para-053.
  - cite NĐ 238/2025 (hiệu lực 2025-09-03): tbl-003, tbl-004, tbl-005, v2-cov-030, v2-cov-031, v2-para-056.
  - Bộ lọc hiệu lực sẽ loại văn bản gold -> không trả lời được. Đề xuất gán question_date 2026-10-16. (v2-ver-012..016 "not_yet_in_force" là cố ý.)

## 3. Điểm low confidence
- "Không có văn bản sửa/thay" cho 145/2020, 135/2020, 09/2020, 12/2022, 131/2022, 53/2022, 105/2021, 154/2024, 05/2022, 09/2017, 11/2020: dựa trên tìm kiếm Công báo (bằng chứng vắng mặt). 75/2022/TT-BTC: không xác nhận được "TT 117/2026/TT-BTC" (không tìm thấy), trạng thái giữ `in_force_unverified`.
- 259/2026 và 283/2026: không có trong chỉ mục Công báo; ngày xác nhận từ text kho.
- Điều bị sửa cụ thể của 59/2024 và 86/2025 trong BLHS, 123/2025 trong Luật GD: chưa liệt kê hết (không ảnh hưởng item vì sau mốc).
- Text 26/VBHN-VPQH (Điện ảnh 2013) không phản ánh 35/2018 và 61/2020; Điều 37 (item v2-ver-011) đã đối chiếu, không đổi.
- Quote của 52/2019 lấy từ caselaw.vn (unofficial); hiệu lực 2020-07-01 được xác nhận bởi VBHN Công báo 313+314/2020 (PDF lỗi font nên ghi paraphrase) và Điều 3 của luật.
