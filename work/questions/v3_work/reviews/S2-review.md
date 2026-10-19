# S2 — Kiểm chứng độc lập kết luận S1

- Người thực hiện: verifier S2
- Ngày kiểm: 2026-10-19
- Phạm vi: NQ 326/2016/UBTVQH14 (2a), NĐ 238/2025/NĐ-CP và các văn bản sửa đổi (2b), item `w2-par-028` (2c), `master_patch_v3b.json` (7 entry), `manifest_patch_v3b.json` (2 entry).
- Nguyên tắc: kiểm độc lập, không tin kết luận S1; **không sửa** `master.json`, `dev.json`, `test.json`, `manifest.csv`, PRD/kiến trúc hay bất kỳ file patch nào. Mọi file tôi tạo chỉ nằm trong `F:\RAG\work\questions\v3_work\reviews\`.
- Tài liệu đã đối chiếu: `RULES.md`, `legal_verify\S_nq326.md`, `legal_verify\S_nd238.md`, `legal_verify\S1-summary.md`, `final\master_patch_v3b.json`, `final\manifest_patch_v3b.json`, `final\master_patch.json`, `final\manifest_patch.json`, `questions\eval_v2\master.json`, `corpus\manifest.csv`, fulltext cache và article_index liên quan, scan Công báo NQ 326, các PDF gốc NĐ 238/NĐ 66/Luật 123.

## 0. Kết luận tổng quát

| Phần | Verdict | Ghi chú ngắn |
|---|---|---|
| 2a — NQ 326/2016/UBTVQH14 | **CONFIRMED** | Không sai lệch nội dung; cache không cần sửa; nhãn HTML `a)` tại Điều 27.2 là lỗi của vbpl, cache đúng `b)`. Có 1 lỗi dẫn trang trong tài liệu S1 (Điều 44), không nằm trong patch. |
| 2b — NĐ 238/2025/NĐ-CP | **CONFIRMED** | 6 item giữ nguyên đáp án và `question_date`; chỉ sửa `date_rationale`; các kết luận về Luật 123/2025, NĐ 66/2026, NĐ 347/2025 đều đúng; không ảnh hưởng đáp án. |
| 2c — `w2-par-028` | **CONFIRMED** | Tính lại đúng 16.666.667 đồng/người; nhãn `A.II.1.3` đúng cấu trúc; quote khớp cache; sau patch 0 lỗi quote. |
| `master_patch_v3b.json` | **CONFIRMED** | 7 entry đúng schema gốc; 6 entry chỉ đổi `date_rationale`; `w2-par-028` chỉ đổi 2 nhãn `article_id` + 1 chỗ `notes`; không đổi `question`, `answer`, `key_facts`, `question_date`. |
| `manifest_patch_v3b.json` | **CONFIRMED về nội dung; NEEDS-FIX metadata nhỏ** | `note_append`/`amended_by` chính xác, không đổi ngày bừa bãi. Nhưng `source_kind` không được `apply_v3b.py` ghi vào manifest và `manifest.csv` không có cột này — trường này hiện là no-op. Đây là hạn chế của tooling/schema, không phải lỗi nội dung pháp lý. |

**Kết luận thực thi:** có thể áp `master_patch_v3b.json` nguyên trạng. `manifest_patch_v3b.json` áp được và phần `note_append`/`amended_by` có tác dụng; riêng `source_kind` cần sửa tooling hoặc bỏ khỏi kỳ vọng áp dụng (xem mục 5).

---

## 1. Phần 2a — NQ 326/2016/UBTVQH14

### 1.1. Nguồn, trạng thái, ngày hiệu lực

- URL S1 dẫn: `https://vbpl.vn/van-ban/chi-tiet/--119086` — mở đúng trang chi tiết NQ 326/2016/UBTVQH14 trên Cơ sở dữ liệu quốc gia về pháp luật (vbpl.vn).
- vbpl.vn là trang JS-rendered; `WebFetch` chỉ trả về chuỗi "Đang tải dữ liệu...". Tôi đã dùng Chrome DevTools MCP render trang và lấy `document.body.innerText`; lưu tại `questions/v3_work/reviews/_s2_vbpl326_live.json` (khoảng 66.021 ký tự) và `_s2_vbpl326_history.json`.
- Kết quả đọc trực tiếp ngày 2026-10-19:
  - Trạng thái: **"Còn hiệu lực"**.
  - **"Ngày có hiệu lực: 01/01/2017"**.
  - **"Ngày cập nhật: 17/04/2026"**.
  - Tab lịch sử chỉ có một dòng **01/01/2017 — "Văn bản có hiệu lực"**; không có dòng sửa đổi/bãi bỏ/thay thế.
- Điều 47 khoản 1 trong cache: **"Nghị quyết này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2017."** Khớp với scan Công báo tr.33 (scan p24) và bản vbpl.
- Nguồn chính thống/đáng tin:
  - vbpl.vn: cơ sở dữ liệu quốc gia chính thức.
  - Scan Công báo: `raw/pdfs/_scans_original/guid_326-2016-UBTVQH14_an-phi-le-phi-toa-an.pdf`, 28 trang, header **"CÔNG BÁO/Số 125 + 126/Ngày 07-02-2017"**, scan p01 = Công báo tr.10, scan p28 = tr.37.
  - File text trong kho là bản mirror `vplsdms.vn` (`url_kind=unofficial_mirror` trong manifest), **không phải nguồn chính thống**. Tuy nhiên nội dung đã được tôi đối chiếu với vbpl và scan Công báo; không dùng mirror làm căn cứ duy nhất.
- **Lưu ý về `source_kind`:** `corpus/manifest.csv` hiện **không có cột `source_kind`**. Câu "source_kind của manifest vẫn là unofficial" trong `S_nq326.md`/`S1-summary.md` không đúng về mặt dữ liệu đang lưu; xem mục 5.1.

### 1.2. So sánh text cache với vbpl — các Điều khác nhau

Tôi so từng đoạn theo Điều, chuẩn hóa NFC + whitespace (giống `check_v3.py`), và đối chiếu scan. Các Điều có trong evidence của master là 11 và 27; 43/44/47 không có trong evidence master nhưng tôi vẫn kiểm theo yêu cầu.

| Điều | Nội dung kiểm | Cache vs vbpl.vn | Scan Công báo | Kết quả |
|---|---|---|---|---|
| Điều 11 khoản 2 điểm d | Quyền yêu cầu Tòa án hủy việc kết hôn trái pháp luật, thay đổi người trực tiếp nuôi con... | Tỉ lệ khớp ~0,9995; chỉ khác dấu câu/khoảng trắng | p05 = tr.14; đúng nhãn d) | **Khớp nội dung** |
| Điều 27 khoản 2 | Nhãn mục thứ nhất `a)`, mục thứ hai `b)` | vbpl HTML: mục thứ hai ghi **`a)`** (lặp nhãn); cache ghi **`b)`** | p15 = tr.24; bản giấy ghi **`b)`** | **Cache đúng; lỗi HTML của vbpl** |
| Điều 27 khoản 7 điểm a | Mỗi bên đương sự chịu án phí tương ứng phần tài sản/di sản được chia, được hưởng | Tỉ lệ ~0,9998; chỉ khác định dạng | p18 = tr.27; khớp nguyên văn | **Khớp nội dung** |
| Điều 43 | Lệ phí thực hiện ủy thác tư pháp của Tòa án nước ngoài tại Việt Nam | Tỉ lệ 1,0 | p23 = tr.32; **chỉ bắt đầu Điều 43**, không có Điều 44 | **Khớp nội dung** |
| Điều 44 | Lệ phí ủy thác tư pháp ra nước ngoài | Tỉ lệ 1,0 | p24 = tr.33; Điều 44 nằm ở đầu trang | **Khớp nội dung** |
| Điều 47 khoản 1 | Hiệu lực từ 01/01/2017 | Tỉ lệ 1,0 | p24 = tr.33; khớp nguyên văn | **Khớp nội dung** |

Kết luận: **CONFIRMED** kết luận của S1 "không sai lệch nội dung". Khác biệt duy nhất là định dạng/trích xuất và một lỗi nhãn HTML của vbpl tại Điều 27.2. Không cần sửa fulltext cache.

### 1.3. Danh mục án phí — kiểm số liệu

- Tôi so multiset token số giữa cache và vbpl sau khi:
  - lấy phần từ `A. DANH MỤC ÁN PHÍ` đến hết;
  - bỏ marker `=====PAGE n=====` của cache;
  - cắt footer "cơ sở dữ liệu quốc gia về pháp luật..." của vbpl;
  - chuẩn hóa artifact `20.000. 000` → `20.000.000`, NFC, lowercase, gộp whitespace.
- Kết quả: **111 token số mỗi bên; hiệu đa tập bằng rỗng** (`Counter` hai bên bằng nhau). Tỉ lệ `SequenceMatcher` của phần phụ lục ~0,9963 (khác biệt còn lại là tiêu đề/footer/định dạng).
- Con số **117** trong tài liệu S1 không tái lập đúng với cách đếm của tôi; nếu gộp thêm tiêu đề/ngày và marker trang, số đếm có thể thành 117/118 tùy cách tách `326/2016`. Đây là **khác biệt phương pháp đếm**, không phải sai lệch số liệu: không có token số nào thừa/thiếu giữa hai bản sau khi loại marker/footer.
- Spot-check trực quan scan:
  - p26 = tr.35: `A. DANH MỤC ÁN PHÍ` → `II. Án phí dân sự` → `1. Án phí dân sự sơ thẩm` → `1.3`; dòng **b) Từ trên 6.000.000 đồng đến 400.000.000 đồng — 5% giá trị tài sản có tranh chấp**.
  - p26 cũng xác nhận `1.3.a = 300.000 đồng`; `1.3.c = 20.000.000 đồng + 4%`; `1.3.d = 36.000.000 đồng + 3%`; `1.3.đ = 72.000.000 đồng + 2%`; `1.3.e = 112.000.000 đồng + 0,1%`.
  - p28 = tr.37: `B.II.7 = 1.000.000 đồng`; `B.II.8 = 200.000 đồng`; `B.II.9 = 1.500 đồng/trang A4`.
- Kết luận: **không sai lệch số** giữa cache, vbpl và scan; S1 đúng.

### 1.4. Lỗi nhãn HTML Điều 27.2 — xác nhận cụ thể

- Cache (trích nguyên văn):
  - mục 1: `a) Trường hợp tranh chấp ... mà Tòa án không xem xét giá trị ...`;
  - mục 2: `b) Trường hợp tranh chấp ... mà Tòa án phải xác định giá trị ...`.
- vbpl HTML (trích nguyên văn): mục 2 cũng ghi `a)` — **lặp nhãn `a)`**, không có `b)`.
- Scan p15 = Công báo tr.24: mục 1 `a)`, mục 2 `b)`.
- Kết luận: S1 đúng; **cache hiện tại có nhãn đúng `b)`**, không cần sửa cache. Đây là lỗi của bản HTML vbpl.

### 1.5. Lỗi dẫn trang trong tài liệu S1 (không nằm trong patch)

- `S_nq326.md` dòng 89 ghi Điều 44 ở **"tr.32 (scan p23)"**; `S1-summary.md` dòng 39 ghi Điều 43 và Điều 44 **"cùng trang"**.
- Thực tế: scan p23 = Công báo tr.32 **chỉ bắt đầu Điều 43** ở cuối trang; **Điều 44 nằm ở scan p24 = Công báo tr.33** (đầu trang), cùng Điều 45, 46, 47.1.
- Đây là lỗi ghi chú trong tài liệu S1, **không ảnh hưởng nội dung pháp lý và không có trong patch**. Nếu tài liệu S1 được trích dẫn lại, cần sửa thành "Điều 44: tr.33 (scan p24)".

---

## 2. Phần 2b — NĐ 238/2025/NĐ-CP và các văn bản sửa đổi

### 2.1. Trạng thái các văn bản

| Văn bản | Nguồn kiểm | Trạng thái/ngày | Kết quả |
|---|---|---|---|
| NĐ 238/2025/NĐ-CP | `https://vbpl.vn/van-ban/chi-tiet/--183688?tabs=lich-su` | "Còn hiệu lực"; ngày có hiệu lực **03/09/2025**; cập nhật 30/03/2026 | Đúng; Điều 29.1 nói hiệu lực kể từ ngày ký và thay thế NĐ 81/2021/NĐ-CP + NĐ 97/2023/NĐ-CP |
| NĐ 347/2025/NĐ-CP | `https://vbpl.vn/van-ban/chi-tiet/186978` | Ký 29/12/2025; Điều 16.1: hiệu lực **01/01/2026**, áp dụng từ năm ngân sách 2026; metadata "Còn hiệu lực", "Ngày có hiệu lực: --" | Đúng; **đối với NĐ 238** chỉ bãi bỏ **khoản 2 Điều 20** (Điều 16.3). Điều 16.3 cũng bãi bỏ khoản 4 Điều 79 NĐ 186/2025 (không liên quan NĐ 238) |
| NĐ 66/2026/NĐ-CP | PDF ký chính thức `https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/66-cp.signed.pdf` (HTTP 200, 1.153.733 byte); metadata `https://vanban.chinhphu.vn/?pageid=27160&docid=217152&classid=0` | Ban hành 02-03-2026; hiệu lực **15-03-2026**; Điều 13.1 | Đúng; Điều 13.4 chỉ sửa **điểm b khoản 3 Điều 4** NĐ 238 (thẩm quyền UBND/HĐND), không sửa Điều 8/9/10/15/17 |
| Luật 123/2025/QH15 | PDF `https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/01/luat123-2025.pdf` (HTTP 200, 5.109.504 byte), tr.12 và tr.16 | Điều 2.1: hiệu lực **01/01/2026**, trừ các trường hợp tại khoản 2; khoản 24 Điều 1 sửa **Điều 99 Luật Giáo dục 2019**. Luật 123 sửa nhiều điều khác của Luật Giáo dục nhưng **không sửa NĐ 238**; phần Điều 99 mới không có mức học phí cụ thể | Đúng; khoản 24 **không** nằm trong danh sách ngoại lệ hiệu lực 01/07/2026 |

- Các ngoại lệ 01/07/2026 đã đọc trực quan trên PDF Luật 123 tr.16: điểm b khoản 1, khoản 4, khoản 13, khoản 15, điểm b khoản 23 Điều 1, và quy định miễn phí sách giáo khoa tại khoản 8 Điều 1. **Khoản 24 không có trong danh sách này.**
- NĐ 66/2026 **chưa hiện** trong tab lịch sử vbpl của NĐ 238 tại ngày 2026-10-19 (đã kiểm), nhưng PDF ký chính thức và metadata vanban.chinhphu.vn xác nhận. Đây là thiếu sót của vbpl history, không phải văn bản không tồn tại.
- Cả NĐ 66 (15-03-2026), NĐ 347 (01-01-2026) và Luật 123 (01-01-2026) đều **sau** `question_date = 2025-10-01` của các item NĐ 238. Không văn bản nào chạm Điều 8, 9, 10, 15, 17 của NĐ 238; NĐ 347 chỉ bãi bỏ khoản 2 Điều 20 — điều này không được dùng trong các item đang xét. **Không ảnh hưởng đáp án.**

### 2.2. Đọc NĐ 238 trong cache — các điều liên quan

| Điều | Nội dung cache | Đối chiếu | Kết quả |
|---|---|---|---|
| Điều 8.2.a | Bảng năm học 2025-2026: Mầm non 50-540; Tiểu học 50-540; "Trung họccơ sở" 50-650; THPT 100-650 (nghìn đồng/tháng) | Khớp vbpl (khác artifact khoảng trắng "Trung họccơ sở"); đúng scan/PDF | Đúng |
| Điều 8.2.b | Từ 2026-2027 đến 2035-2036: điều chỉnh trần nhưng **không quá 7,5%/năm** | Khớp vbpl | Đúng |
| Điều 8.2.c | Từ 2036-2037: tối đa không quá CPI | Khớp vbpl | Đúng |
| Điều 9.1.a | Bảng "Năm học 2025-2026 và năm học 2026-2027"; dòng "Kỹ thuật và công nghệ thông tin" = 2.040 / **2.400** (nghìn đồng/tháng) | Khớp vbpl | Đúng; `tbl-005` lấy 2.400 cho 2026-2027 |
| Điều 9.1.b | Từ 2027-2028 điều chỉnh theo CPI | Khớp vbpl | Đúng |
| Điều 10.1.a | Bảng cùng hai năm; dòng "Toán, thống kê máy tính, công nghệ thông tin..." = 1.850 / **2.090** | Khớp vbpl | Đúng; `tbl-003` lấy 2.090 cho 2026-2027 |
| Điều 15.1 | Miễn học phí cho trẻ mầm non, học sinh phổ thông, học viên giáo dục thường xuyên... tại cơ sở công lập | Khớp vbpl | Đúng; `tbl-004` dùng |
| Điều 15.3 | "Học sinh, sinh viên trong các cơ sở giáo dục nghề nghiệp và giáo dục đại học là người khuyết tật." | Khớp vbpl | Đúng; `v2-cov-030`, `v2-para-056` dùng |
| Điều 17.1 | "Trẻ em mầm non, học sinh phổ thông, học viên học tại cơ sở giáo dục thường xuyên theo chương trình giáo dục phổ thông mồ côi cả cha lẫn mẹ." | Khớp vbpl | Đúng; `v2-cov-031` dùng |
| Điều 29.1 | "Nghị định này có hiệu lực kể từ ngày ký ban hành và thay thế Nghị định số 81/2021/NĐ-CP ... và Nghị định số 97/2023/NĐ-CP ..." | Khớp vbpl | Đúng |

- **Lưu ý chất lượng nguồn:** vbpl HTML có một lỗi typo ở dòng 6.2 Điều 10.1.a: ghi "77201, **22202**", trong khi cache và PDF Công báo (tr.13) ghi "77201, **77202**". Lỗi này **không liên quan** các item đang xét; cache đúng. Tương tự, artifact "Trung họccơ sở" trong cache là lỗi tách chữ, không phải sai số; `check_v3.py` chuẩn hóa whitespace nên quote vẫn qua.
- Kết luận: S1 đọc đúng Điều 8.2.b, 9.1.a, 10.1.a và các điều 15/17/29. **CONFIRMED.**

### 2.3. Bảy entry trong `master_patch_v3b.json`

Deep-diff với `master.json` hiện tại (script in-memory, không ghi file):

| ID | Trường `set` | Thay đổi thực tế | Đánh giá |
|---|---|---|---|
| `tbl-003` | `date_rationale` | Chỉ `date_rationale` | Đúng; đáp án 2.090 giữ nguyên |
| `tbl-004` | `date_rationale` | Chỉ `date_rationale` | Đúng; đáp án 100-650 giữ nguyên |
| `tbl-005` | `date_rationale` | Chỉ `date_rationale` | Đúng; đáp án 2.400 giữ nguyên |
| `v2-cov-030` | `date_rationale` | Chỉ `date_rationale` | Đúng; đáp án "có" giữ nguyên |
| `v2-cov-031` | `date_rationale` | Chỉ `date_rationale` | Đúng; đáp án "có" giữ nguyên |
| `v2-para-056` | `date_rationale` | Chỉ `date_rationale` | Đúng; đáp án "có" giữ nguyên |
| `w2-par-028` | `evidence`, `parts`, `notes` | Chỉ 2 nhãn `article_id` (`evidence[4]`, `parts[1].evidence[1]`) và 1 chỗ `notes`; không đổi quote/answer/key_facts | Đúng; xem mục 3 |

- Cả 7 entry có `drop: false`, `source: "S1"`, đúng các khóa `set/drop/reason/source` như schema gốc `master_patch.json`.
- Không entry nào đổi `question`, `answer`, `key_facts`, `question_date`; kiểm tự động trả về `bad core fields = []`.
- Nội dung `date_rationale` mới:
  - Chung: NĐ 238 ký/ban hành 03-09-2025, hiệu lực kể từ ngày ký theo Điều 29.1; tại 2025-10-01 đã có hiệu lực.
  - Luật 123/2025/QH15: thông qua 10-12-2025 (theo `manifest_patch.json` gốc và nguồn tra cứu), hiệu lực 01-01-2026; khoản 24 Điều 1 sửa Điều 99 Luật Giáo dục 2019. Luật 123 sửa nhiều điều khác của Luật Giáo dục nhưng không sửa NĐ 238; phần Điều 99 mới không quy định mức học phí cụ thể; khoản 24 không thuộc ngoại lệ 01-07-2026.
  - NĐ 66/2026: hiệu lực 15-03-2026; **đối với NĐ 238** chỉ sửa điểm b khoản 3 Điều 4 (Điều 13.4). Điều 13.2 thay thế NĐ 84/2020/NĐ-CP; Điều 13.3 làm hết hiệu lực một số điều của NĐ 142/2025/NĐ-CP và Điều 6 NĐ 143/2025/NĐ-CP — không liên quan NĐ 238.
  - NĐ 347/2025: hiệu lực 01-01-2026; **đối với NĐ 238** chỉ bãi bỏ khoản 2 Điều 20; Điều 16.3 cũng bãi bỏ khoản 4 Điều 79 NĐ 186/2025 (không liên quan NĐ 238).
  - Các thay đổi đều sau 2025-10-01 và không chạm Điều 8/9/10/15/17 → giữ nguyên đáp án.
  - Kết thúc riêng từng item:
    - `tbl-003`: Điều 10.1.a, năm 2026-2027 = 2.090; NĐ 238 có hiệu lực từ 03-09-2025.
    - `tbl-004`: năm 2025-2026; Điều 8.2.a THPT 100-650; Điều 15.1 miễn học phí.
    - `tbl-005`: Điều 9.1.a, năm 2026-2027 = 2.400.
    - `v2-cov-030` / `v2-para-056`: Điều 15.3 là căn cứ trực tiếp.
    - `v2-cov-031`: Điều 17.1 là căn cứ trực tiếp.
- Các kết luận này **chính xác**; không có lỗi đáp án hay `key_facts`.
- `v2-cmp-006` không có trong patch; `date_rationale` hiện tại đã đúng ("phải sau 2025-09-03 và trước 2026-01-01..."), nên không cần sửa. **CONFIRMED.**

### 2.4. Kiểm tra quote sau patch

- Baseline `scripts/eval_v2/check_v3.py` (trước patch): `items 1550`, `quote_miss 0`, `gold_not_in_force 0`, `distractor_in_force 0`, `unknown laws set()`.
- Tôi mô phỏng áp patch trong bộ nhớ (không ghi `master.json`), kiểm toàn bộ 1550 item, cả `evidence` và `distractor_evidence`, theo đúng hàm chuẩn hóa NFC/whitespace của `check_v3.py`:
  - **694 quote được kiểm; 0 miss.**
  - Không có `article_id` mới nào làm quote không khớp cache.
- Như vậy sau khi áp patch, pipeline vẫn 0 lỗi quote.

### 2.5. Giới hạn của phần 2b

- Các PDF NĐ 66 và Luật 123 trong kho **không có text layer đầy đủ**; tôi đọc trực quan các trang then chốt (NĐ 66 tr.18; Luật 123 tr.12, tr.16) chứ không trích xuất toàn văn tự động.
- NĐ 66 không có trong history tab vbpl (đã nêu); NĐ 176/2026 mà S1 nhắc đến **tôi không kiểm chứng độc lập** (xem mục 6).
- Khẳng định "không còn văn bản nào khác sửa NĐ 238" là kết luận dựa trên tra cứu, không phải chứng minh phủ định tuyệt đối.

---

## 3. Phần 2c — `w2-par-028`

### 3.1. Tính lại độc lập

Tình huống: nhà 2.000.000.000 đồng mua sau khi cưới, không có thỏa thuận chế độ tài sản, chồng chết không di chúc, bố mẹ chồng đã mất, có vợ + 2 con đã thành niên.

1. Căn cứ Điều 66 khoản 2 Luật HNGĐ 2014: khi có yêu cầu chia di sản, tài sản chung vợ chồng được chia đôi (trừ thỏa thuận khác). Nhà là tài sản chung → **vợ giữ 1.000.000.000 đồng**; **di sản của chồng = 1.000.000.000 đồng**.
2. Hàng thừa kế thứ nhất theo Điều 651 khoản 1 điểm a BLDS 2015: vợ, chồng, cha đẻ, mẹ đẻ, cha nuôi, mẹ nuôi, con đẻ, con nuôi. Bố mẹ chồng đã mất → hàng thứ nhất gồm **vợ + 2 con = 3 người**.
3. Điều 651 khoản 2: những người thừa kế cùng hàng hưởng phần bằng nhau → mỗi người = 1.000.000.000 / 3 = **333.333.333,33 đồng**.
4. Điều 27 khoản 7 điểm a NQ 326: mỗi bên đương sự chịu án phí dân sự sơ thẩm **theo mức tương ứng với giá trị phần tài sản mà họ được chia, được hưởng** trong khối di sản.
5. Danh mục A.II.1.3.b (scan tr.35): từ trên 6.000.000 đến 400.000.000 đồng → **5% giá trị tài sản có tranh chấp**. 333.333.333,33 nằm trong khung này.
6. Án phí mỗi người = 333.333.333,33 × 5% = **16.666.666,67 đồng** → làm tròn **16.666.667 đồng/người** (xấp xỉ 16,7 triệu).
7. Tổng 3 người = 3 × 16.666.667 = **50.000.001 đồng** nếu làm tròn từng người; tính chính xác theo phần = 50.000.000 đồng. Đáp án "khoảng 16,7 triệu/người" là đúng.

**Bác bỏ cách tính thay thế:** nếu tính 36.000.000 + 3% × (1.000.000.000 − 800.000.000) = 42.000.000 đồng trên toàn bộ di sản rồi chia 3 = 14.000.000 đồng/người là **sai**, vì Điều 27.7.a yêu cầu tính theo phần di sản mỗi người được hưởng, không tính gộp toàn bộ di sản theo khung lũy tiến. Với phần 333.333.333 đồng, khung đúng là 5% (A.II.1.3.b), không phải khung 36 triệu + 3% (A.II.1.3.d).
- Khoảng ổn định của khung 5%: mỗi phần từ 6.000.000 đến 400.000.000 đồng → di sản từ 18.000.000 đến 1.200.000.000 đồng → nhà từ 36.000.000 đến 2.400.000.000 đồng. Nhà 2 tỷ nằm trong khoảng này, nên kết quả 5% là ổn định.
- Kết luận: **CONFIRMED** phép tính của S1 và đáp án `w2-par-028`.

### 3.2. Nhãn `article_id` `II.1.1.3` → `A.II.1.3`

- Cấu trúc in trên Công báo tr.35 (scan p26):
  - `A. DANH MỤC ÁN PHÍ`
  - `II. Án phí dân sự`
  - `1. Án phí dân sự sơ thẩm`
  - `1.3 Đối với tranh chấp về dân sự, hôn nhân và gia đình có giá ngạch`
  - `b) Từ trên 6.000.000 đồng đến 400.000.000 đồng — 5%...`
- Nhãn đúng là **`A.II.1.3`**. Nhãn cũ `II.1.1.3` thừa một cấp `1` và thiếu `A.`. S1 sửa đúng.
- `data/article_index/guid_326-2016-UBTVQH14_an-phi-le-phi-toa-an.json`:
  - có `articles` (48 Điều) và **`appendices: []`** (rỗng);
  - **không có entry cho Danh mục án phí**, nên **không thể xác minh nhãn qua article_index**. Đây là giới hạn dữ liệu, không phải nhãn sai. Việc xác minh dựa trên cấu trúc in trong Công báo + cache.
- Quote của evidence `w2-par-028` (mục 4) là nguyên văn đoạn `1.3 ... b ... 5%...`; sau khi chỉ đổi `article_id`, quote không đổi. Kiểm NFC/whitespace: **khớp cache**; sau patch toàn bộ 694 quote vẫn 0 miss.
- Trong `parts[1].evidence[1]`, nhãn cũng được đổi thành `A.II.1.3`; `notes` đổi cụm `II.1.1.3` → `A.II.1.3`. Không có thay đổi nào khác.

### 3.3. Entry 7 — `w2-par-028`

- Đây là entry còn lại của patch (6 entry kia là `tbl-003/004/005`, `v2-cov-030/031`, `v2-para-056`).
- Entry chỉ đổi nhãn `article_id` (2 vị trí) và `notes`; giữ nguyên `question`, `answer`, `key_facts`, `question_date`, toàn bộ quote, các `parts` khác.
- Lý do S1 nêu trong `reason` khớp với tính toán và cấu trúc Danh mục. **Hợp lý; CONFIRMED.**
- Phần p3 "lệ phí trước bạ" là câu hỏi không trả lời được: kiểm manifest/corpus không có văn bản nào về "trước bạ"; đáp án "không tìm thấy quy định trong các văn bản đã tra cứu" là phù hợp. Không có patch nào đụng p3.

---

## 4. `manifest_patch_v3b.json` — 2 entry

### 4.1. Entry `326/2016/UBTVQH14`

- Chỉ có `note_append` + `source_kind`; **không đổi** `effective_date`, `expiry_date`, `replaced_by`, `amended_by`.
- Nội dung note: xác nhận đã kiểm với vbpl (URL, "Còn hiệu lực", 01/01/2017, cập nhật 17/04/2026), scan Công báo 28 trang tr.10-37, 117 token số, Điều 11.2.d/27.7.a/47.1, không sửa cache, lỗi HTML `a)` tại Điều 27.2.
- Đánh giá: nội dung đúng; không đổi ngày bừa bãi.
- Thiếu sót nhỏ: note nói "Điều 47.1 hiệu lực khớp" nhưng **không chép nguyên văn câu hiệu lực**. `RULES.md` yêu cầu mỗi sự kiện về ngày hiệu lực phải có URL + quote nguyên văn. `S_nq326.md` có câu đó; nên bổ sung vào note (xem 5.2).
- `source_kind: "unofficial"`: xem 4.3/5.1.

### 4.2. Entry `238/2025/NĐ-CP`

- `amended_by` mới:
  - `347/2025/NĐ-CP (29-12-2025, hiệu lực 2026-01-01: Điều 16 khoản 3 bãi bỏ khoản 2 Điều 20)`
  - `66/2026/NĐ-CP (02-03-2026, hiệu lực 2026-03-15: Điều 13 khoản 4 sửa điểm b khoản 3 Điều 4)`
- `note_append` trích Điều 16.1/16.3 NĐ 347 và Điều 13.1/13.4 NĐ 66; nêu đúng cả hai đều sau 2025-10-01 và không chạm Điều 8/9/10/15/17; ghi rõ history vbpl chưa hiện NĐ 66 nhưng PDF ký xác nhận.
- Không đổi `effective_date`/`expiry_date`/`replaced_by`. Đánh giá: **chính xác, hợp lý**.
- Lưu ý: `amended_by` cũ có cụm "replaces 81/2021/NĐ-CP and 97/2023/NĐ-CP"; giá trị mới thay thế cụm này bằng hai văn bản sửa đổi. Quan hệ thay thế của NĐ 238 vẫn được giữ ở dòng `81/2021/NĐ-CP` (`replaced_by=238/2025/NĐ-CP`); NĐ 97/2023 không có trong manifest. Không mất dữ liệu nghiêm trọng, nhưng có thể bổ sung một câu vào `note_append` để giữ provenance (xem 5.3).

### 4.3. Vấn đề `source_kind`

- `manifest_patch.json` gốc **cũng dùng `source_kind`** (nhiều entry official/unofficial), nên S1 đi đúng format gốc.
- Tuy nhiên:
  - `corpus/manifest.csv` **không có cột `source_kind`** (header 22 cột: file, law_id, title_vi, ..., amended_by, est_pages, domain, effective_status, expiry_date, replaced_by).
  - `tools/manifest.py` đặt `COLUMNS` cố định, `csv.DictWriter(..., fieldnames=COLUMNS, extrasaction="ignore")` — không ghi được trường ngoài.
  - `scripts/eval_v2/apply_v3b.py` (và `apply_v3.py`) chỉ áp `effective_date`, `expiry_date`, `replaced_by`, `amended_by`, `note_append`; **bỏ qua `source_kind`**.
- Hệ quả: `source_kind` trong `manifest_patch_v3b.json` hiện **không có tác dụng lưu trữ**. Câu "source_kind của manifest vẫn là unofficial" là không chính xác về trạng thái dữ liệu; đúng hơn là "patch đề xuất unofficial nhưng applier không ghi".
- Đây là hạn chế của tooling/schema, **không phải lỗi nội dung pháp lý** và không ảnh hưởng đáp án. Xem yêu cầu sửa 5.1.

---

## 5. Yêu cầu sửa cụ thể

### 5.1. `manifest_patch_v3b.json` — `source_kind` (metadata, không ảnh hưởng đáp án)

Chọn một trong hai:

- **Cách A (khuyến nghị nếu chỉ cần nội dung):** bỏ `source_kind` khỏi 2 entry của `manifest_patch_v3b.json`, hoặc ghi rõ trong tài liệu rằng đây là trường thông tin không được áp. Không cần sửa `manifest.csv`.
- **Cách B (nếu muốn trường này có hiệu lực):** thêm `source_kind` vào `COLUMNS` của `tools/manifest.py` và thêm xử lý trong vòng lặp manifest của `apply_v3b.py` (và `apply_v3.py` nếu muốn đồng bộ), rồi điền giá trị cho các dòng hiện có. Việc này ảnh hưởng schema toàn manifest, nên chỉ làm nếu PRD thực sự yêu cầu cột này.

Không sửa `manifest_patch_v3b.json` tại chỗ trong phiên S2 (theo yêu cầu không sửa patch).

### 5.2. Bổ sung quote nguyên văn Điều 47.1 vào note NQ 326

Đề nghị thêm vào `note_append` của entry `326/2016/UBTVQH14` câu:

> "Nghị quyết này có hiệu lực thi hành từ ngày 01 tháng 01 năm 2017."

Lý do: `RULES.md` yêu cầu sự kiện ngày hiệu lực phải có quote nguyên văn; hiện note chỉ nói "khớp" mà không dẫn câu.

### 5.3. (Tùy chọn) Giữ provenance thay thế của NĐ 238

Có thể thêm vào `note_append` của entry `238/2025/NĐ-CP`:

> "NĐ 238/2025/NĐ-CP thay thế NĐ 81/2021/NĐ-CP và NĐ 97/2023/NĐ-CP theo Điều 29 khoản 1."

Không bắt buộc: quan hệ 81 → 238 đã có ở dòng 81 (`replaced_by`); NĐ 97/2023 không có dòng riêng trong manifest. Nếu muốn manifest tự mô tả đầy đủ, thêm câu này.

### 5.4. Sửa lỗi dẫn trang trong tài liệu S1 (không phải patch)

- `legal_verify\S_nq326.md` dòng 89: Điều 44 đang ghi "tr.32 (scan p23)" → sửa thành **"tr.33 (scan p24)"**.
- `legal_verify\S1-summary.md` dòng 39: "Điều 43 ... tr.32, scan p23 và Điều 44 ... cùng trang" → sửa thành Điều 44 **tr.33, scan p24**.
- Đây là lỗi tài liệu, không ảnh hưởng patch hay cache.

### 5.5. Làm rõ con số token 117

- `S_nq326.md`/`S1-summary.md`/`manifest_patch_v3b.json` ghi 117 token số. Cách đếm của tôi (bỏ marker trang/footer, gộp artifact `20.000. 000`) cho **111 token mỗi bên**, multiset rỗng. Nếu giữ marker trang và tiêu đề/ngày, số đếm có thể thành 117/118 tùy cách tách `326/2016`.
- Đề nghị ghi rõ phương pháp đếm hoặc dùng con số 111 kèm điều kiện "sau khi bỏ marker trang/footer". Đây là vấn đề diễn đạt, không phải sai lệch số liệu.

---

## 6. Những điểm KHÔNG xác minh được đầy đủ

Ghi rõ để không suy đoán:

1. **S1 nói đã đọc trực quan toàn bộ 28/28 trang scan NQ 326.** Tôi xác nhận 28 ảnh PNG tồn tại trong `questions/v3_work/legal_verify/scan326/` (và các ảnh tôi render trong `reviews/_s2_scan/`), nhưng tôi chỉ đọc trực quan các trang then chốt: p01, p05, p15, p18, p23, p24, p26, p27, p28. **Không xác minh được** việc S1 đã đọc từng trang còn lại.
2. **Các con số 14.672 / 14.680 token và 33 opcode** trong diff toàn văn của S1: tôi không tái lập nguyên văn phép đếm/opcode; tôi kiểm chọn mẫu 5 Điều NQ 326 (11, 27, 43, 44, 47) + các điều NĐ 238 + multiset số của Danh mục. **Không xác minh được** con số chính xác.
3. **Số ký tự 65.469 / 66.314 / 82.831** trong tài liệu S1: không tái lập độc lập; không ảnh hưởng kết luận.
4. **NĐ 176/2026/NĐ-CP** (S1 nhắc, tự đánh giá confidence medium): tôi **không kiểm chứng** số hiệu, phạm vi, ngày hiệu lực. Không có trong 2 patch.
5. **Số công văn/dự thảo 1858/BGDĐT-KHTC** mà S_nd238 nhắc: **không xác minh được**. Dự thảo chưa có hiệu lực, không ảnh hưởng đáp án.
6. **Ngày thông qua 10-12-2025 của Luật 123/2025/QH15**: tôi đọc PDF tr.12/tr.16 và xác nhận nội dung khoản 24 + hiệu lực 01-01-2026; ngày thông qua khớp `manifest_patch.json` gốc (F3) và nguồn tra cứu, nhưng tôi **không đọc trang bìa/ký** để xác nhận chữ ký ngày. Mốc hiệu lực 01-01-2026 mới là yếu tố quyết định và đã xác nhận.
7. **Khẳng định phủ định "không còn văn bản nào khác sửa NĐ 238"**: dựa trên tra cứu, không phải chứng minh tuyệt đối. **Không xác minh được** tính đầy đủ.
8. **Toàn văn NĐ 66/2026 và Luật 123/2025**: chỉ đọc các trang then chốt (NĐ 66 tr.18; Luật 123 tr.12, tr.16), không đọc toàn bộ 30/18 trang.
9. **Nhãn `A.II.1.3` qua `article_index`**: `appendices` rỗng, nên **không xác minh được qua index**; chỉ xác minh qua cấu trúc in Công báo + cache.
10. **`source_kind`**: không có cột trong manifest.csv và không được applier ghi; **không xác minh được** giá trị này đang được lưu ở đâu (nếu có).

---

## 7. Bằng chứng và artifact

Trong `F:\RAG\work\questions\v3_work\reviews\`:

- `_s2_vbpl326_live.json` — innerText trang vbpl NQ 326 (đã render JS).
- `_s2_vbpl326_history.json` — tab lịch sử NQ 326.
- `_s2_vbpl238_live.json` — innerText trang vbpl NĐ 238.
- `_s2_scan\scan_p01.png`, `scan_p05.png`, `scan_p15.png`, `scan_p18.png`, `scan_p23.png`, `scan_p24.png`, `scan_p25.png`, `scan_p26.png`, `scan_p27.png`, `scan_p28.png`.
- `_s2_scan\nd66_p01.png`, `nd66_p18.png`; `luat123_p01.png`, `luat123_p12.png`, `luat123_p13.png`, `luat123_p16.png`, `luat123_p17.png`.

Kiểm tra tự động đã chạy (không ghi file ngoài reviews):

- `check_v3.py` baseline: 1550 item, `quote_miss 0`, `gold_not_in_force 0`, `distractor_in_force 0`.
- Mô phỏng áp `master_patch_v3b.json` trong bộ nhớ: 694 quote, **0 miss**; `bad core fields = []`.
- Deep-diff 7 entry: 6 entry chỉ `date_rationale`; `w2-par-028` chỉ `evidence`, `parts`, `notes` (2 nhãn article_id + 1 notes).

## 8. Kết luận cuối cùng

- **2a: CONFIRMED.** NQ 326/2016/UBTVQH14 còn hiệu lực, hiệu lực 01/01/2017; cache khớp nội dung vbpl + Công báo; không sửa cache. Lỗi nhãn `a)` là của HTML vbpl, cache đúng `b)`. Chỉ có lỗi dẫn trang Điều 44 trong tài liệu S1 (không trong patch).
- **2b: CONFIRMED.** Sáu item `tbl-003/004/005`, `v2-cov-030/031`, `v2-para-056` giữ nguyên đáp án và `question_date 2025-10-01`; `date_rationale` mới chính xác; Luật 123/2025, NĐ 66/2026, NĐ 347/2025 không ảnh hưởng đáp án.
- **2c: CONFIRMED.** Phép tính 16.666.667 đồng/người đúng; nhãn `A.II.1.3` đúng cấu trúc; quote khớp; entry 7 hợp lý; sau patch 0 lỗi quote.
- **`master_patch_v3b.json`: CONFIRMED**, có thể áp nguyên trạng.
- **`manifest_patch_v3b.json`: CONFIRMED về nội dung, NEEDS-FIX metadata nhỏ** ở `source_kind` (no-op do tooling/schema) và tùy chọn bổ sung quote Điều 47.1 / provenance NĐ 238.
