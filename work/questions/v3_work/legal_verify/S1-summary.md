# S1-summary — Tổng hợp kết quả kiểm chứng pháp lý

**Người thực hiện:** S1 (legal-verification agent)
**Ngày:** 2026-10-18/19
**Phạm vi:** Phần 2a (NQ 326/2016), 2b (NĐ 238/2025), 2c (`w2-par-028`).
**Đã tuân thủ:** chỉ ghi vào `questions/v3_work/legal_verify/` và `questions/v3_work/final/`; không sửa `master.json`, `dev.json`, `test.json`, `manifest.csv`, tài liệu PRD/architecture. Không sửa fulltext cache (không cần), nên không tạo `backup_txt/`.

---

## 0. Kết luận tổng quát

| Phần | Kết quả | Có phải sửa master? | Có phải sửa manifest? |
|---|---|---|---|
| 2a — NQ 326/2016 | Bản text trong kho **trung thành** với bản chính thống và bản scan Công báo; không có sai lệch nội dung | Không | Chỉ thêm `note_append` xác nhận kiểm chứng (không đổi text) |
| 2b — NĐ 238/2025 | **Cả 6 item giữ nguyên đáp án và ngày 2025-10-01**; chỉ sửa `date_rationale` sai | Có — 6 entry `date_rationale` | Có — đề xuất sửa `amended_by` lỗi thời (bonus) |
| 2c — `w2-par-028` | Phép tính đúng: **16.666.667 đồng ≈ 16,7 triệu/người**, tổng ≈ 50 triệu/3 người; giữ nguyên câu hỏi và `key_facts` | Có — chỉ sửa nhãn `article_id` Danh mục ("II.1.1.3" → "A.II.1.3") trong evidence/parts/notes | Không |

**Không có item nào bị drop, không đổi `question_date`, không đổi đáp án.**

---

## 1. Phần 2a — NQ 326/2016/UBTVQH14 (án phí, lệ phí Tòa án)

### 1.1. Nguồn chính thống đã tìm được

- **vbpl.vn:** `https://vbpl.vn/van-ban/chi-tiet/--119086`
  - Trạng thái: "**Còn hiệu lực**"; "**Ngày có hiệu lực: 01/01/2017**"; "**Ngày cập nhật: 17/04/2026**".
  - Đã tải toàn văn HTML: `legal_verify/vbpl_326_text.txt` (66.314 ký tự) và `vbpl_326_innertext.json`.
- **Bản scan Công báo 125 + 126 ngày 07-02-2017:** 28 trang, `raw/pdfs/_scans_original/guid_326-2016-UBTVQH14_an-phi-le-phi-toa-an.pdf`; ánh xạ `scan_p01 = Công báo tr.10` … `scan_p28 = Công báo tr.37`.
- **Hiệu lực (Điều 47 khoản 1, trích nguyên văn):** "Nghị quyết này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2017."
- Không phát hiện văn bản sửa đổi, bổ sung, thay thế hoặc bãi bỏ một phần; vbpl ghi "Còn hiệu lực" tại ngày kiểm.

### 1.2. Phương pháp và kết quả

- Render **cả 28/28 trang** scan bằng PyMuPDF dpi 150 (`legal_verify/scan326/scan_p01.png` … `p28.png`) và đọc thị giác toàn bộ. Scan **không có lớp text thân văn bản** (chỉ có dòng header "CÔNG BÁO/Số 125 + 126/Ngày 07-02-2017" và số trang).
- Diff tự động cache ↔ vbpl.vn: 14.672 token vs 14.680 token; 33 opcode khác nhau, **tất cả là định dạng/trích xuất hoặc 1 lỗi nhãn HTML**; không có câu pháp lý nào khác nghĩa.
- Diff riêng Danh mục: **117 token số/ngày/%**, hiệu đa tập bằng rỗng (khớp hoàn toàn).
- Đối chiếu thị giác các trang then chốt: p01-p05 (Điều 1-11), p08-p10 (Điều 16-19), p15 (Điều 27.2), p18 (Điều 27.7.a), p20-p25 (Điều 32-48), p26-p28 (Danh mục A+B).
- **Điều 11 khoản 2 điểm d** khớp nguyên văn (Công báo tr.14, scan p05); **Điều 27 khoản 7 điểm a** khớp nguyên văn (Công báo tr.27, scan p18); **Điều 43** (lệ phí ủy thác tư pháp của Tòa án nước ngoài, Công báo tr.32, scan p23) và **Điều 44** (lệ phí ủy thác tư pháp ra nước ngoài, Công báo tr.33, scan p24) khớp nguyên văn, đúng mức Danh mục B.II.7 = 1.000.000 đồng và B.II.8 = 200.000 đồng; **Điều 47 khoản 1** khớp (Công báo tr.33, scan p24).

### 1.3. Kết luận 2a

- **Không có sai lệch nội dung** giữa bản text trong kho và bản chính thống/scan.
- **Không sửa fulltext cache; không cần backup.**
- Chỉ ghi `note_append` vào `manifest_patch_v3b.json` để lưu dấu kiểm chứng; `source_kind` của NQ 326 **giữ `unofficial`** vì file text gốc vẫn là bản mirror vplsdms.vn (`https://vplsdms.vn/upload/post/NQ_326_2016.pdf`), dù nội dung đã được kiểm với nguồn chính thống.

---

## 2. Phần 2b — NĐ 238/2025/NĐ-CP (06 item, `question_date = 2025-10-01`)

### 2.1. Trạng thái văn bản gold

- NĐ 238/2025/NĐ-CP ký ngày **03-9-2025**; Điều 29 khoản 1: "Nghị định này có hiệu lực kể từ ngày ký ban hành …" → **hiệu lực 2025-09-03**, trước `question_date = 2025-10-01`.
- vbpl.vn: "**Còn hiệu lực**"; "**Ngày có hiệu lực: 03/09/2025**"; "**Ngày cập nhật: 30/03/2026**".
- Công báo: `https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-238-2025-nd-cp-46152/58861.htm`.

### 2.2. Task (a) — Luật 123/2025/QH15

- Tên: "**Luật sửa đổi, bổ sung một số điều của Luật Giáo dục**", Luật số 123/2025/QH15, thông qua **10-12-2025**, ký Trần Thanh Mẫn.
- Nguồn: `https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/01/luat123-2025.pdf` (18 trang, **không có lớp text**; đã đọc ảnh p01, p12, p16, p17).
- Hiệu lực: Điều 2 khoản 1 — "**Luật này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2026**, trừ trường hợp quy định tại khoản 2 Điều này …"; khoản 2 liệt kê các ngoại lệ hiệu lực **01-7-2026** (điểm b khoản 1, khoản 4, khoản 13, khoản 15, điểm b khoản 23 và quy định miễn phí sách giáo khoa tại khoản 8 Điều 1). **Khoản 24 Điều 1 không thuộc ngoại lệ** → hiệu lực 2026-01-01.
- Nội dung: khoản 24 Điều 1 sửa **Điều 99 Luật Giáo dục 2019**; khoản 3 mới: "Trẻ em mầm non, học sinh phổ thông, người học chương trình giáo dục phổ thông trong cơ sở giáo dục công lập được miễn học phí. …"
- **Không sửa NĐ 238/2025; không quy định mức học phí cụ thể; hiệu lực sau question_date.** → **Không ảnh hưởng đáp án.**
- Lý do cũ trong `date_rationale` của 06 item ("sửa đổi Điều 15 cho năm học 2026-2027") là **sai**; đã sửa trong `master_patch_v3b.json`.

### 2.3. Task (b) — Các văn bản sửa đổi NĐ 238 trước 2026-10-18

- **NĐ 347/2025/NĐ-CP** (29-12-2025; hiệu lực **2026-01-01**, áp dụng từ năm ngân sách 2026):
  - Điều 16 khoản 1: "Nghị định này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2026 và áp dụng từ năm ngân sách 2026."
  - Điều 16 khoản 3: "Bãi bỏ … khoản 2 Điều 20 Nghị định số 238/2025/NĐ-CP … kể từ ngày Nghị định này có hiệu lực thi hành."
  - Chỉ bãi bỏ **khoản 2 Điều 20** (thủ tục hồ sơ qua Kho bạc), không chạm Điều 8, 9, 10, 15, 17.
- **NĐ 66/2026/NĐ-CP** (02-03-2026; hiệu lực **2026-03-15**):
  - Điều 13 khoản 1: "Nghị định này có hiệu lực thi hành từ ngày 15 tháng 3 năm 2026."
  - Điều 13 khoản 4: "Sửa đổi, bổ sung quy định tại điểm b khoản 3 Điều 4 Nghị định số 238/2025/NĐ-CP …" (thẩm quyền UBND tỉnh trình HĐND quyết định mức học phí/hỗ trợ).
  - Chỉ sửa **điểm b khoản 3 Điều 4**, không chạm Điều 8, 9, 10, 15, 17.
- **Không tìm thấy văn bản nào khác** sửa đổi NĐ 238 trước 2026-10-18.
- **NĐ 176/2026/NĐ-CP** (19-5-2026, hiệu lực 07-7-2026) là nghị định **độc lập** về ưu đãi nhân lực điện hạt nhân, **không phải sửa đổi NĐ 238**; không ảnh hưởng 06 item.
- **Dự thảo sửa đổi NĐ 238** của Bộ GD&ĐT **chưa ban hành**, không có hiệu lực.

### 2.4. Task (c) — Kết luận từng câu

| Item | Đáp án | Căn cứ đã kiểm | Kết luận |
|---|---|---|---|
| `tbl-003` | 2.090 nghìn đồng/người học/tháng | Điều 10.1.a, hàng 5, cột 2026-2027 = 2.090 (tr.10) | **Giữ đáp án + ngày** |
| `tbl-004` | Từ 100 đến 650 nghìn đồng/người học/tháng | Điều 8.2.a, cột THPT = 100-650 (tr.6); Điều 15.1 miễn học phí | **Giữ đáp án + ngày** |
| `tbl-005` | 2.400 nghìn đồng/người học/tháng | Điều 9.1.a, hàng 3, cột 2026-2027 = 2.400 (tr.8) | **Giữ đáp án + ngày** |
| `v2-cov-030` | Có, được miễn học phí | Điều 15.3 (tr.16-17) | **Giữ đáp án + ngày** |
| `v2-cov-031` | Có, được hỗ trợ chi phí học tập | Điều 17.1 (tr.18-19) | **Giữ đáp án + ngày** |
| `v2-para-056` | Có, được miễn học phí | Điều 15.3 (tr.16-17) | **Giữ đáp án + ngày** |
| `v2-cmp-006` | Cả hai cháu không phải đóng | Luật GD 2019 Điều 99.3, 99.5 (tr.42-43); NĐ 238 Điều 15.1 | **Giữ đáp án + ngày; không patch** |

### 2.5. Riêng "năm học 2026-2027" — NĐ 238 có lộ trình cụ thể không?

- **Giáo dục nghề nghiệp:** Điều 9 khoản 1 điểm a có tiêu đề "Năm học 2025 - 2026 và năm học 2026 - 2027", quy định **mức cụ thể**; hàng "Kỹ thuật và công nghệ thông tin" = **2.400** cho 2026-2027. Từ 2027-2028 mới điều chỉnh theo CPI (điểm b).
- **Giáo dục đại học:** Điều 10 khoản 1 điểm a có tiêu đề tương tự; hàng 5 (CNTT, …) = **2.090** cho 2026-2027. Từ 2027-2028 mới điều chỉnh theo CPI.
- **Giáo dục mầm non, phổ thông:** Điều 8 khoản 2 điểm a chỉ quy định **2025-2026**; điểm b chỉ đặt **trần điều chỉnh ≤ 7,5%/năm** cho 2026-2027 đến 2035-2036, **không ấn định con số cụ thể**. Không item nào trong 06 item hỏi con số phổ thông 2026-2027 (`tbl-004` hỏi 2025-2026).
- **Kết luận:** NĐ 238 **có lộ trình cụ thể cho 2026-2027** ở giáo dục nghề nghiệp và đại học; với phổ thông chỉ có trần điều chỉnh, không có con số cố định.

---

## 3. Phần 2c — `w2-par-028` (án phí chia di sản)

### 3.1. Phép tính

| Bước | Phép tính | Kết quả |
|---|---|---|
| Giá trị nhà | Đề cho "khoảng 2 tỷ" | 2.000.000.000 đồng |
| Phần vợ (Điều 66.2 LHNGĐ 2014) | 2.000.000.000 × 1/2 | 1.000.000.000 đồng |
| Di sản (Điều 66.2) | 2.000.000.000 − 1.000.000.000 | 1.000.000.000 đồng |
| Số người thừa kế hàng 1 (Điều 651.1.a BLDS) | vợ + 2 con; bố mẹ chồng đã mất | 3 người |
| Phần mỗi người (Điều 651.2) | 1.000.000.000 ÷ 3 | 333.333.333,33 đồng |
| Khung án phí (A.II.1.3.b) | 6.000.000 < 333.333.333,33 ≤ 400.000.000 → 5% | 5% |
| Án phí mỗi người (Điều 27.7.a) | 333.333.333,33 × 5% | **16.666.666,67 đồng ≈ 16,7 triệu** |
| Tổng 3 người (kiểm tra) | 16.666.666,67 × 3 | ≈ 50.000.000 đồng |

- **Kiểm tra chéo:** Nếu tính 5% trên toàn bộ di sản 1 tỷ theo A.II.1.3.d thì 36.000.000 + 3% × 200.000.000 = 42.000.000 đồng, chia 3 = 14.000.000 đồng/người. **Sai**, vì Điều 27.7.a yêu cầu mỗi bên chịu theo "giá trị phần tài sản mà họ được chia, được hưởng" — mỗi người chỉ được 333.333.333 đồng, không phải toàn bộ 1 tỷ.
- **Đủ dữ liệu:** Đề đã có giá trị nhà, quan hệ hôn nhân, thời điểm mua, không thỏa thuận chế độ tài sản, không di chúc, bố mẹ chồng đã mất, hai con thành niên, vợ còn sống, và đã tách nửa nhà của vợ. Không cần sửa câu hỏi; không cần đổi `key_facts` thành nguyên tắc không kèm số.
- **Độ ổn định:** Khung 5% giữ nguyên khi mỗi phần thừa kế trong 6-400 triệu, tức nhà trong khoảng 36 triệu-2,4 tỷ; "khoảng 2 tỷ" nằm chắc trong khoảng này.

### 3.2. Thay đổi

- Giữ nguyên `question`, `answer`, `key_facts`, `question_date = 2025-06-01`, `parts[0]`, `parts[1].answer`, `parts[2]`.
- Sửa nhãn `article_id` của Danh mục từ **"Danh mục án phí - mục II.1.1.3 (…)"** thành **"Danh mục án phí - mục A.II.1.3 (…)"** ở cả `evidence` cấp item và `parts[1].evidence`; sửa `notes` tương ứng ("mục II.1.1.3" → "mục A.II.1.3").
- Lý do: cấu trúc đúng của Danh mục là **A** (án phí) → **II** (dân sự) → **1** (sơ thẩm) → **1.3** (dân sự/HNGĐ có giá ngạch); nhãn cũ thừa một tầng "1".

---

## 4. Danh sách sai lệch NQ 326/2016 (chi tiết ở `S_nq326.md`, mục 3)

**Không có sai lệch nội dung nào.** Bảng đầy đủ 11 dòng gồm cả khác biệt định dạng với bản HTML vbpl. Tóm tắt:

| # | Vị trí | Khác biệt | Kết luận |
|---|---|---|---|
| 1 | Điều 27 khoản 2, mục thứ hai | Cache và scan Công báo (tr.24): "**b)**"; HTML vbpl: "**a)**" | **Lỗi HTML vbpl**; cache đúng, không sửa |
| 2 | Danh mục A.II.1.3.c | Cache: "20.000. 000 đồng" (khoảng trắng trong số); scan: "20.000.000 đồng" | **Artifact trích xuất**; giá trị đúng, không sửa |
| 3 | Toàn bộ Danh mục A+B | 117 token số | **Khớp hoàn toàn** giữa cache và vbpl; khớp scan tr.35-37 |
| 4 | Lời nói đầu | "262/BC-UBTCNS 14" vs "262/BC-UBTCNS14" | Khác khoảng trắng; không phải nội dung pháp lý |
| 5 | Header/tiêu đề | "HÒA", "NGHỊ QUYẾT" vs "HOÀ", "Nghị quyết" | Khác định dạng/chính tả; không đổi nghĩa |
| 6 | Nhiều vị trí | "án phí", "hợp lệ", "quyết định" vs "ánphí", "hợplệ", "quyếtđịnh" | **Lỗi thiếu khoảng trắng của HTML vbpl**; cache đúng |
| 7 | Dấu câu | "án", "hữu,", "quyết này." vs "án.", "hữu", "quyếtnày." | Khác dấu câu/khoảng trắng; không đổi nghĩa |
| 8 | Bảng Danh mục | Cách đặt số thứ tự/ô "800.000 đồng" khác nhau | Khác trình bày; **giá trị khớp** |

**Kết luận:** bản text trong kho là bản sao trung thành; **không sửa cache, không cần backup**.

---

## 5. Điểm chưa chắc chắn / độ tin cậy thấp

1. **Đối chiếu scan NQ 326 là thị giác, không OCR.** Scan 28 trang chỉ có lớp text header (1.764 ký tự), không có text thân văn bản; đã đọc ảnh 150 dpi cả 28 trang. Độ tin cậy **cao**, nhưng S2 nên kiểm lại ảnh các trang then chốt: `scan326/scan_p05.png` (Điều 11.2.d), `p15.png` (Điều 27.2), `p18.png` (Điều 27.7.a), `p24.png` (Điều 47), `p26-p28.png` (Danh mục).
2. **Luật 123/2025/QH15 và NĐ 66/2026/NĐ-CP:** PDF không có lớp text; trích dẫn đọc từ ảnh (`luat123_pages/p12.png`, `p16.png`; `nd66_pages/p18.png`). Độ tin cậy **cao**, nhưng nên đối chiếu lại ảnh.
3. **NĐ 176/2026/NĐ-CP:** chỉ có nguồn báo chí/Báo Chính phủ, chưa đối chiếu toàn văn trên vbpl/datafiles. Kết luận "không phải sửa đổi NĐ 238" có độ tin cậy **cao** (tiêu đề và phạm vi là ưu đãi điện hạt nhân); chi tiết mức ưu đãi có độ tin cậy **trung bình**. Không ảnh hưởng 06 item.
4. **Tab lịch sử vbpl của NĐ 238 chưa hiển thị NĐ 66/2026** (kiểm 2026-10-19), nhưng PDF ký chính thức trên datafiles.chinhphu.vn xác nhận việc sửa đổi. Độ tin cậy **cao**.
5. **Dự thảo sửa đổi NĐ 238 chưa ban hành**; nếu sau 2026-10-18 được ban hành, cần kiểm lại.
6. **"Khoảng 2 tỷ" trong `w2-par-028`** là xấp xỉ; kết quả 5% ổn định cho nhà trong 36 triệu-2,4 tỷ, nên không cần thêm dữ liệu. Nếu đề bài muốn con số chính xác tuyệt đối, có thể thay "khoảng 2 tỷ" bằng "đúng 2 tỷ", nhưng không cần thiết.
7. **Số trang trong master evidence của NQ 326** là số trang của **PDF 19 trang trong kho**, không phải số trang Công báo. Đã kiểm: Điều 11.2.d ở tr.4 PDF/tr.14 Công báo; Điều 27.7.a ở tr.12 PDF/tr.27 Công báo; Danh mục ở tr.17 PDF/tr.35 Công báo. Các số trong master là đúng theo quy ước corpus.

---

## 6. Nguồn không chính thống đã dùng

### 6.1. Dùng làm bản text gốc của corpus (bắt buộc, đã đánh dấu)
- **vplsdms.vn** — `https://vplsdms.vn/upload/post/NQ_326_2016.pdf` (NQ 326/2016; manifest `url_kind=unofficial_mirror`; `source_kind=unofficial`). Nội dung đã được kiểm với vbpl.vn và scan Công báo; không dùng làm căn cứ duy nhất cho bất kỳ kết luận nào.

### 6.2. Chỉ dùng để phát hiện văn bản, không dùng làm căn cứ pháp lý
- Các bài về dự thảo sửa đổi NĐ 238: sggp.org.vn, giaoduc.net.vn, giaoducthoidai.vn, lsvn.vn.
- Các bài về NĐ 176/2026/NĐ-CP: vietnam.vn, luatvietnam.vn, laodong.vn, congdoanvietnam.vn, mst.gov.vn.
- `thuvienphapluat.vn` chỉ xuất hiện trong `inspiration_url` có sẵn của `w2-par-028` (nguồn cảm hứng tình huống, không dùng cho nội dung pháp lý).

**Không kết luận pháp lý nào chỉ dựa trên nguồn không chính thống.** Mọi kết luận về hiệu lực/sửa đổi/nội dung đều có nguồn chính thống kèm URL và trích dẫn.

---

## 7. File đã ghi

### Deliverables
- `F:\RAG\work\questions\v3_work\legal_verify\S_nq326.md` — Phần 2a + 2c chi tiết.
- `F:\RAG\work\questions\v3_work\legal_verify\S_nd238.md` — Phần 2b chi tiết.
- `F:\RAG\work\questions\v3_work\final\master_patch_v3b.json` — 7 entry (6 NĐ 238 + `w2-par-028`).
- `F:\RAG\work\questions\v3_work\final\manifest_patch_v3b.json` — 2 entry (NQ 326 note; NĐ 238 `amended_by`/note).
- `F:\RAG\work\questions\v3_work\legal_verify\S1-summary.md` — file này.

### File hỗ trợ / bằng chứng (trong `legal_verify/`)
- `vbpl_326_text.txt`, `vbpl_326_innertext.json` — toàn văn vbpl.vn NQ 326.
- `scan326/scan_p01.png` … `scan_p28.png` — ảnh scan Công báo 125+126 (dpi 150).
- `luat123_2025.pdf`, `luat123_2025.txt`, `luat123_pages/p01.png` … `p18.png` — Luật 123/2025.
- `nd66_2026.pdf`, `nd66_2026.txt`, `nd66_pages/p15.png` … `p30.png` — NĐ 66/2026.
- `vbpl_347_page.json`, `vbpl_238_page.json`, `vbpl_238_history.json` — metadata/trích xuất vbpl.
- `_items_2b_2c.json` — bản dump các item master dùng để đối chiếu.

### Không ghi / không sửa
- Không sửa `master.json`, `dev.json`, `test.json`, `manifest.csv`, tài liệu PRD/architecture.
- Không sửa fulltext cache; không tạo `legal_verify/backup_txt/` (không cần).

---

## 8. Sửa sau S2 (2026-10-19)

S2 đã CONFIRMED nội dung 2a/2b/2c và `master_patch_v3b.json`. Hai lỗi metadata nhỏ đã sửa:

1. **`final/manifest_patch_v3b.json` — bỏ `source_kind` (no-op).** `manifest.csv` không có cột `source_kind`; `apply_v3b.py` chỉ áp `effective_date`, `expiry_date`, `replaced_by`, `amended_by`, `note_append`. Đã bỏ trường này ở cả 2 entry. Thông tin nguồn được chuyển vào `note_append`:
   - Entry `326/2016/UBTVQH14`: nêu rõ file text là bản mirror `vplsdms.vn` (`url_kind=unofficial_mirror` trong manifest.csv), không phải nguồn chính thống; kết luận dựa trên đối chiếu với vbpl.vn và bản scan Công báo. Đồng thời bổ sung câu trích nguyên văn Điều 47 khoản 1 ("Nghị quyết này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2017.") theo S2 mục 5.2 và ghi rõ cách đếm 117 token (S1) / 111 token (S2, sau khi bỏ marker trang/footer — cùng kết quả khớp) theo S2 mục 5.5.
   - Entry `238/2025/NĐ-CP`: thêm câu xác nhận nguồn kiểm là vbpl.vn và PDF ký chính thức trên datafiles.chinhphu.vn (nguồn chính thống).
   - Sau sửa, mỗi entry chỉ còn các trường mà `apply_v3b.py` xử lý; `master_patch_v3b.json` không đổi.
2. **`legal_verify/S_nq326.md` — sửa dẫn trang Điều 44:** từ "tr.32 (scan p23)" thành **"tr.33 (scan p24)"** (Điều 43 bắt đầu cuối tr.32/scan p23; Điều 44 nằm đầu tr.33/scan p24). Sửa cùng lỗi tại mục 1.2 của file này.

Không đụng file nào khác.
