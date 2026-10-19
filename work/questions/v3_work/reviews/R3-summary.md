# R3 (đối chiếu pháp lý) - Tóm tắt

Kết quả chi tiết (nguồn, trích nguyên văn, lý do từng item) nằm trong `R3-legal.json` (`doc_decisions` 12 văn bản, `item_decisions` 49 item).

## Việc 1 - Giải quyết mâu thuẫn
1. **Luật 71/2025/QH15** là Luật Công nghiệp công nghệ số (A2 đúng về tên). Luật này **có sửa BLLĐ 2019** (A1 đúng ở điểm này): chỉ bổ sung khoản 8a Điều 154 theo khoản 4 Điều 49, hiệu lực 2026-01-01. Luật Việc làm là 74/2025, không sửa BLLĐ. Nguồn: VBHN 18/VBHN-VPQH, Công báo số 131 (28-02-2026). 113/2025 (Luật Dân số, 2026-07-01) cũng sửa BLLĐ: Điều 139 khoản 1. 124/2025 (Luật GDNN, 2026-01-01) sửa Điều 59.2.a và Điều 61.3. Cả ba đều sau mốc 2025-06-01.
2. **Luật 142/2025/QH15**: Điều 86 khoản 5 chỉ thay cụm từ chung "pháp luật về phá sản" bằng "pháp luật về phục hồi, phá sản" tại "các luật, nghị quyết của Quốc hội" (hiệu lực 2026-03-01), đã trích nguyên văn từ Công báo số 44. Luật không nêu tên BLDS, nên cả hai đợt kiểm tra trước đều đúng một phần. Cụm từ này nằm ở BLDS Điều 95 và Điều 96.1.b. Đề xuất ghi `amended_by` là "không sửa trực tiếp; thay cụm từ chung 142/2025 Đ86.5". Không ảnh hưởng item nào.
3. **Quy ước VBHN**: `effective_date` = ngày hiệu lực của luật sửa đổi gần nhất mà VBHN đã hợp nhất. Ngày luật gốc ghi vào `original_law_effective_date`. Áp dụng: 03/VBHN = **2014-01-01**, 07/VBHN = **2017-01-01** (Luật phí và lệ phí 97/2015), 26/VBHN = **2009-10-01** (A2 đúng, A1 sai ở 26). Quy ước này khớp dòng 01/VBHN (2018-01-01).
4. **BLDS 2005**: hiệu lực 2006-01-01 theo Nghị quyết 45/2005/QH11 mục 1 (datafiles.chinhphu.vn, file RTF). Điều 777 trong kho không có câu này. Hết hiệu lực 2016-12-31 theo Điều 689 BLDS 2015.
5. **Luật Hộ tịch 03/2026/QH16** có thật: ban hành 2026-04-23, hiệu lực 2027-03-01, Điều 29 bãi bỏ Luật 60/2014 (Công báo và xaydungchinhsach.chinhphu.vn). Đặt `expiry_date` của 60/2014 là 2027-02-28.
6. **Luật 52/2019**: hiệu lực 2020-07-01, trích nguyên văn Điều 3 trong Công báo 313+314/2020. Đã đọc trực tiếp các Điều 22.2.b, 53, 56, 58 sau sửa đổi. **NĐ 90/2024**: ngày hiệu lực 2024-07-17 xác nhận bằng metadata chính thống, nhưng PDF là bản scan nên không trích được điều khoản (confidence medium, không item nào dùng).
7. **100/2015/QH13**: đặt `effective_date` 2018-01-01 và `expiry_date` 2017-12-31, tức khoảng hiệu lực rỗng, kèm cờ `never_in_force_as_enacted`. Bản gốc chưa từng áp dụng nguyên văn. Nếu để `expiry_date` trống thì bộ lọc coi nó là hiện hành song song với 01/VBHN. Script lọc phải chấp nhận `effective_date` > `expiry_date`.

## Việc 2 - Item
- **A1, 24 fix + 1 drop**: đồng ý drop `civ-ver-009`. Đồng ý các fix còn lại. **Không đồng ý** ngày 2025-06-01 cho `civ-ver-013/014/015`: gold là BLDS 2005 / HNGĐ 2000 đã hết hiệu lực nên bộ lọc ngày sẽ loại gold, trái RULES và tiền lệ `v2-ver-010`. Đề xuất 2016-06-01, 2014-06-01 và 2016-06-01. Nếu muốn giữ nhánh "hỏi luật đã hết hiệu lực" thì giữ 2025-06-01 kèm cờ miễn lọc ngày cho gold; coordinator quyết định. Các item `v2-par`, `v2-cmp-005`, `v2-cov-010`, `v2-ver-003/007`: chốt 2025-06-01. `v2-ver-004/005/006`: giữ 2026-10-16 (gold hiệu lực 2026-07-01); đã đối chiếu quote 24 giờ/03 giờ, 24/36 tháng, 05/10 năm trong kho. `v2-ver-014`: giữ 2021-03-01.
- **A2, 3 affected + 1 unclear**: `alqac_0430/0172/0263` đồng ý ngày 2020-06-01. `alqac_0362` (unclear) chốt 2020-06-01, vì Công báo xác nhận thuật ngữ "cơ sở chữa bệnh" đã bị thay.
- **NĐ 293/2025 (6 item)**: đồng ý 2026-10-16.
- **NĐ 238/2025 (6 item)**: **không đồng ý** 2026-10-16, đề xuất **2025-10-01** (cùng `v2-cmp-006`). Lý do: Luật 123/2025 hiệu lực 2026-01-01 và có dự thảo sửa Điều 15 NĐ 238 cho năm học 2026-2027, chưa kiểm được nội dung. `tbl-004`: nên thêm vào answer ý THPT công lập được miễn học phí (Đ15.1). `v2-cmp-006`: giữ 2025-10-01.

## Việc thêm - 7 item liên quan 6 file mới có chữ
Đã tìm lại trong NĐ 53/2022, NĐ 105/2021, TT 75/2022, NQ 326/2016, NĐ 28/2026, NĐ 74/2024. **Cả 7 item đều giữ được nguyên câu hỏi và đáp án**: `v2-par-008/009/010/011`, `v2-un-006`, `civ-un-024`, `v2-un-036`. Không file nào chứa mức phạt hành chính, ngưỡng ng/mL, độ tuổi tạo tài khoản, chi phí giám định, lệ phí hộ tịch hay "VPN". Việc cần làm: bỏ tag `image_only_pdf_unsearched` và sửa lại notes "6/47 PDF không có text". Riêng `civ-un-024`: đổi câu answer "Tài liệu không có căn cứ..." thành câu từ chối chuẩn. `v2-par-011`: ND 105 Điều 39 nói kinh phí xét nghiệm, không phải giám định, nên cần đảm bảo đáp án không nhầm.

## Điểm chưa chắc
- Nội dung Luật 123/2025 liên quan học phí và có hay không NĐ sửa NĐ 238 trước 2026-10-16: chưa xác minh (trang thuvienphapluat bị 403).
- BLDS có được tính là "luật" theo Điều 86.5 của 142/2025 hay không: chưa có VBHN sau 2026, confidence medium.
- Văn bản NĐ 90/2024 chỉ có metadata, PDF scan chưa OCR.
- Distractor `v2-ver-004` (73/2021 Đ30.2) không cùng loại với gold; nên bổ sung Đ31 nhưng chưa đọc.
- Nguồn bản Công báo của BLLĐ hợp nhất và Luật 52/2019 là bản sao lưu trên legalzone và sonoivu.daklak.gov.vn (nội dung Công báo có chữ ký số); chưa tìm được trang congbao.chinhphu.vn tương ứng.
