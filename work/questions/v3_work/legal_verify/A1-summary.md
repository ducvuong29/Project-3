# A1 - Tóm tắt kiểm chứng (Dân sự - HNGĐ và bẫy phiên bản)

Đầu ra: `A1_docs.json` (35 văn bản), `A1_version_items.json` (83 item: 33 `version` + 50 item có `question_date`). `_sel.json` là bản trích trung gian.

## 1. Văn bản (ngày hiệu lực / hết hiệu lực / thay thế so với manifest)
- Trùng khớp hoàn toàn (issued, effective, expiry, replaced_by): 31/35. Ngày ban hành của cả 35 văn bản đều khớp text trong kho.
- Sai lệch về ngày/trạng thái (4):
  1. `100/2015/QH13` (BLHS gốc): manifest effective 2016-07-01, expiry 2017-12-31. Đúng: hiệu lực 2018-01-01 (Luật 12/2017 Điều 2 khoản 2 điểm x, NQ 41/2017/QH14). Bản gốc chưa từng có hiệu lực ở dạng gốc, nên expiry/replaced_by cũng không hợp lý.
  2. `60/2014/QH13` (Hộ tịch): đã có Luật Hộ tịch 03/2026/QH16 (thông qua 2026-04-23, hiệu lực 2027-03-01) bãi bỏ. Đề xuất expiry 2027-02-28, replaced_by 03/2026/QH16. Tại 2026-10-18 vẫn đang hiệu lực. Nguồn phụ (luatvietnam, hethongphapluat).
  3. `03/VBHN-VPQH` và `26/VBHN-VPQH`: effective_date để trống, script lọc theo ngày sẽ lỗi. Đề xuất 2014-01-01 (Cư trú) và 2007-01-01 (Điện ảnh).
- Sai lệch về danh sách sửa đổi (không đổi ngày): `91/2015/QH13` (manifest ghi "không có luật sửa đổi", thực tế Luật 142/2025 Điều 86 khoản 5 đổi cụm từ ở Điều 95, hiệu lực 2026-03-01); `01/VBHN-VPQH` (59/2024 hiệu lực 2026-01-01, không phải 2025-07-01); thiếu sửa đổi `58/2010` (52/2019), `43/2019` (123/2025), `09/2020/TT` (08/2023), `57/2022` (90/2024).
- `text_matches_version_at_2025_06_01 = false`:
  - `58/2010/QH12`: kho là bản gốc, Luật 52/2019/QH14 (hiệu lực 2020-07-01) đã sửa Điều 9.3, 25, 28.2, 29.1, 41, 45.1, 53, 56.2-3, 58.1, 59, 60.
  - `02/2011/QH13`: Chương V (Điều 59, 60 tiếp công dân) hết hiệu lực từ 2014-07-01 (Luật 42/2013 Điều 35) nhưng vẫn nằm trong kho.
  - `09/2020/TT-BLĐTBXH` (Điều 6.2, TT 08/2023), `115/2020/NĐ-CP` (NĐ 85/2023, chưa liệt kê được Điều), `57/2022/NĐ-CP` (Danh mục IIC, NĐ 90/2024), `81/2021/NĐ-CP`. Các Điều mà item trích đều không bị chạm, ngoại trừ ghi chú ở mục 3.
  - Còn lại (BLDS 2015, HNGĐ 2014, BLLĐ 2019, BLHS hợp nhất, Luật Giáo dục, Luật Cư trú, PCMT 2021...) đúng bản hiệu lực tại 2025-06-01; các sửa đổi quan trọng đều có hiệu lực SAU mốc (81/2025: 2025-07-01; 86/2025: 2025-07-01; 123/2025: 2026-01-01; 71/2025: 2026-01-01; 142/2025: 2026-03-01).

## 2. Mismatch quan trọng cần sửa trong manifest
`100/2015` (effective/expiry/replaced_by), `60/2014` (sắp bị thay), `03/VBHN`, `26/VBHN`, và cột amended_by của `91/2015`, `01/VBHN`, `58/2010`, `43/2019`.

## 3. Item (83): keep 58 / fix 24 / drop 1
- Loại bẫy: implicit_current 17, explicit_old_law 3 (civ-ver-013/014/015), past_date 4, not_yet_in_force 5, replaced 4, current 50.
- `drop`: `civ-ver-009` (đồng tính): đáp án như nhau theo cả hai luật, không phân biệt phiên bản.
- `fix` chính:
  - `civ-ver-013/014/015`: thêm ý (2) hết hiệu lực/Version Note; ngày cuối còn hiệu lực BLDS 2005 = 2016-12-31, HNGĐ 2000 = 2014-12-31.
  - `civ-ver-011`: thêm distractor HNGĐ 2000 Đ91.
  - `v2-ver-006`: distractor "24 tháng" là chữ gốc 2010, đã bị Luật 52/2019 thay bằng 02/05 năm trước khi Luật 2025 ra đời.
  - `v2-ver-005`: câu "Luật ANM 2018 ... không nêu thời hạn này" vi phạm quy tắc từ chối; viết lại.
  - `v2-ver-003`, `v2-ver-007`: đổi question_date về 2025-06-01. `v2-ver-014`: cần effective_date cho 03/VBHN.
  - `v2-par-003/005/006/007/008/009/010/011/015/022/023/024`, `v2-cmp-005`, `v2-cov-010`: đổi question_date về 2025-06-01.
- Item phải giữ ngày khác mốc vì ngày có trong câu hỏi hoặc do hiệu lực: toàn bộ `v2-ver-008..020`, `v2-par-014` (2025-08-01), `v2-par-018/019` (2020-03-01, vì kho là bản gốc 58/2010), `v2-cmp-006` (2025-10-01: sau NĐ 238/2025 ngày 2025-09-03 và trước Luật 123/2025), `v2-par-017`, `v2-cmp-002`, `v2-cmp-009`, `v2-exc-005` (2021-06-01), `v2-cov-019/020`, `v2-para-052` (2023-06-01).
- 15 câu `civ-ver-001..015`: mọi quote evidence đều khớp fulltext cache; số liệu, Điều, khoản đã đối chiếu (BLDS, HNGĐ). Đề xuất `question_date = 2025-06-01`.
- `depends_on_text_signal = true` cho các item nêu tên/năm/số hiệu luật (civ-ver-013..015, v2-ver-012..020, các item "Luật ANM 2018", "Luật Giáo dục 2019", "Luật Viên chức 2010", "NĐ 115/2020", "NĐ 12/2022", "NĐ 154/2024", "NĐ 57/2022" ...).
- Mọi item đều có `retrieval_expectation` chấm không cần LLM (`must_include_topk`, `must_not_be_current_in_topk_law_ids`, `answer_must_contain_...` cho item có mốc ngày). Lưu ý: nên chuẩn hóa NFC trước khi so khớp chuỗi, vì cache có lẫn văn bản NFD (ví dụ quote `v2-par-019` Đ27 chỉ khớp sau khi NFC).

## 4. Điểm `confidence: low` / chưa chắc chắn
- `126/2014/NĐ-CP`, `09/2017/QH14`, `168/2017/NĐ-CP`, `135/2020/NĐ-CP`, `154/2024/NĐ-CP` (NĐ 58/2026 chưa xác minh), `115/2020/NĐ-CP` (các Điều bị 85/2023 sửa), `81/2021/NĐ-CP`, `326/2016/UBTVQH14` (PDF scan, không có text layer; tương tự 75/2022/TT-BTC, 53/2022, 105/2021, 74/2024, 28/2026).
- Nhiều sự kiện sửa đổi chỉ có nguồn phụ (luatvietnam, thuvienphapluat qua tìm kiếm): Luật 52/2019, 142/2025 (đã đọc toàn văn bản Word, nhưng không phải Công báo), 03/2026/QH16, NĐ 94/2021, TT 08/2023, NĐ 90/2024. Ngày hiệu lực BLDS 2005 (2006-01-01) chỉ có nguồn phụ vì kho không có Nghị quyết 45/2005.
- Chưa đọc nội dung Nghị quyết 190/2025/QH15 (hiệu lực 2025-02-19, xử lý đổi tên cơ quan) để xem ảnh hưởng cụ thể lên các Luật trong kho.
- Chưa kiểm tra: Luật 118/2025 có chạm Luật Cư trú Điều 38/20/22/24/27/30 hay không (hiệu lực 2026-07-01); Luật 61/2020 đối với Luật Điện ảnh 2006.
- Danh sách Điều bị Luật 86/2025 sửa (BLHS) suy ra từ chú thích VBHN, có thể lệch một Điều.
