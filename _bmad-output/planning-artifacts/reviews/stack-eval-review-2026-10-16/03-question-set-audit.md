# 03. Kiểm toán bộ câu hỏi đánh giá (2026-10-16)

Phạm vi: `work/questions/` so với PRD §4, §5 (FR-24..FR-33), §11 (SM-*). Số liệu do script Python chỉ-đọc đếm trực tiếp từ JSON.

**Kết luận ngắn:** đủ cho phần truy xuất và câu hỏi đời thường. Mỏng hoặc thiếu ở đúng các tầng làm nên luận điểm chính (từ chối, "một phần", bẫy phiên bản, ngoại lệ, paraphrase). Cách chia dev/test hiện tại vi phạm FR-30 (rò rỉ cụm Điều, hai cách chia mâu thuẫn nhau).

## 1. Kiểm kê (số thật)

### 1.1 Theo tệp

| Tệp | Số câu | Ghi chú |
|---|---:|---|
| `pdf_set.json` | 1.091 | dev 360 / test 731; 1.064 ALQAC + 27 tự viết (`sup-*`); 12 luật lõi; 0 nhãn thiếu trang |
| `alqac_core` / `noncore` / `pool` / `unverified` | 1.066 / 364 / 1.430 / 429 | `noncore` và `unverified` ngoài 12 luật lõi, không dùng |
| `supplementary.json` | 30 | 8 table, 6 follow-up, 6 compare, 6 unans, 4 alqac-style; 3 câu tạm giữ (`on_hold.json`: sup-008, 021, 023) |
| `civil/civil_dev.json` | 197 | 120 ALQAC + 77 mới (20 everyday, 23 lượt follow-up, 18 unans, 8 compare, 8 version) |
| `civil/civil_test.json` | 306 | 235 ALQAC + 71 mới (20, 20, 17, 7, 7). README ghi "FROZEN" |
| `civil/civil_smoke.json` | 50 | 30 ALQAC + 20 mới (trùng với dev) |
| `civil/probe_table.json` | 15 | 8 `tbl-*` + 7 `sup-*`, không thuộc dev/test |
| `civil/new_*` (nguồn) | 83 + 55 + 23 | Bản `reviewed` loại 5 câu unans (civ-un-021/028/029/030/032); `new_version_table` (15 version + 8 table) **chưa soát** |

### 1.2 Phân rã theo tiêu chí

| Tiêu chí | pdf_set (dev/test) | civil dev / test | Ghi chú |
|---|---|---|---|
| ALQAC | 1.064 thật (+4 alqac-style tự viết) | 120 / 235 (+30 smoke) | civil chỉ BLDS 2015 và HNGĐ 2014 |
| Tự viết | 27 | 77 / 71 | Tổng duy nhất khoảng **186** = 148 mới + 8 table + 27 sup + 3 tạm giữ |
| Có đáp án | 1.087 (358/729) | 179 / 289 | |
| Không có căn cứ | 4 (2/2) | 18 / 17 | civil 35 (20 out_of_corpus, 15 near_miss) + 4 pdf_set = **39** (PRD nói "35 hiện có") |
| Follow-up | 6 (2/4) | 23 / 20 lượt, 15 hội thoại (7x3, 5x2, 3x4 lượt) | 43/43 có `standalone_rewrite`; 28/43 có history khác rỗng |
| Compare (>=2 Điều) | 6 (2/4) | 8 / 7 | ALQAC chỉ 14/1.068 câu nhiều Điều |
| Version-trap | 0 | 8 / 7 (=15) | 12/15 là "hiện nay" (không tín hiệu), 3/15 nêu rõ luật cũ; bẫy chỉ dùng BLDS 2005 (7), HNGĐ 2000 (6), 2 chéo |
| Ngoại lệ | không có nhãn | không có nhãn | Chỉ ước bằng từ khóa: 25/148 đáp án mới nhắc "trừ/ngoại lệ". Không có trường gold Điều ngoại lệ |
| Table | 7 (2/5) | probe 15 | Chỉ phục vụ baseline `probe_table` |
| "Một phần" (partly answerable) | 0 | 0 | Không có câu nào gắn nhãn |
| Paraphrase | 0 | 0 | Chưa có |
| Nhiều vế (SM-10) | không nhãn | không nhãn | Heuristic: 29/55 câu everyday+compare có dạng nhiều vế; không có gold theo vế |
| Nhãn bằng chứng | 100% có file + trang | 100% | 6 dòng `unmapped_evidence.csv` (xem 3.3) |
| Tác giả / ngày viết | không có trường | không có trường | FR-30 yêu cầu ghi |
| Đáp án vàng | `answer` đủ 1.091 | `answer` + `key_facts` cho 121/121 câu mới có đáp án | ALQAC free_text là nguyên văn luật, chưa tách ý |

### 1.3 Luật và độ cân bằng miền

- pdf_set theo luật: BLDS 301, BLHS (VBHN 01) 159, An ninh mạng 112, HNGĐ 93, BLLĐ 90, Trọng tài 86, Giáo dục 50, PCMT 47, Viên chức 45, Cư trú 42, Điện ảnh 38, Du lịch 37, 3 nghị định 9.
- civil dev+test: BLDS 366 tham chiếu, HNGĐ 142, NĐ 126/2014 x3, BLDS 2005 x2, HNGĐ 2000 x1.
- Kho 47 văn bản (12 core, 18 guidance, 17 distractor): chỉ **18/47** có ít nhất 1 câu. Cả 12 core có; guidance chỉ 4/18; distractor chỉ 2/17 được dùng làm bẫy (33/2005, 22/2000).
- PRD nói "tập trung Dân sự - HNGĐ", nhưng 679/1.064 câu ALQAC trong pdf_set nằm ngoài hai luật này. PRD không nói chúng có thuộc "Dev Set" hay không.

## 2. Ma trận độ phủ

| Chỉ số / tầng PRD | Cần | Có | Khoảng trống | Trạng thái |
|---|---|---|---|---|
| FR-33 Smoke (~20 câu dev) | ~20 | 50 (30 ALQAC + 20 mới) | Lệch "~20"; 17/30 ALQAC smoke là `test` trong pdf_set | cần sửa |
| FR-33 Dev | 1 tập dev khóa | 2 định nghĩa: pdf_set dev 360 và civil_dev 197 | Mâu thuẫn (3.1) | thiếu quyết định |
| FR-33 Retrieval gate ~780 | ~780 | Không tái dựng được "780" từ tệp nào | pdf_set 1.087 answerable, civil 468; chưa có danh sách | thiếu định nghĩa |
| FR-33 Test (chạy 1 lần) | khóa | civil_test 306 hoặc pdf_set test 731 | 74 câu ALQAC trong civil_test là `dev` ở pdf_set | thiếu quyết định |
| FR-30 chia theo cụm Điều | 0 Điều chung | pdf_set: 130 Điều chung (194/360 câu dev, 269/731 câu test chạm); civil ALQAC 33; câu mới 21 | Chia theo câu, không theo cụm | **sai** |
| SM-2 từ chối (~60, 4 tầng) | ~60 | 39 | Thiếu ~21-25. Tầng "nghị định không có trong kho" và "version-trap" chưa tách; out-of-domain thật rất ít (đa số out_of_corpus vẫn là chủ đề dân sự) | **thiếu** |
| SM-2 ma trận 3x3 | có lớp "một phần" | 0 | Không dựng được hàng giữa | **thiếu** |
| SM-C1 từ chối nhầm <=10% | nhiều answerable | 1.087 / 468 | Đủ | OK |
| SM-4 Recall@5 | answerable dev | civil_dev 179; pdf_set dev 358 | Đủ (CI +-6 điểm) nhưng bị rò rỉ cụm | OK, cần chia lại |
| SM-6 = 0 | ~15 | 15 (8 dev / 7 test) | Xem 2.1 | **mỏng** |
| SM-7 sót ngoại lệ | compare/exception | 15 mới + 6 sup (dev 8) | Không có nhãn "Điều ngoại lệ" | **mỏng + thiếu nhãn** |
| SM-8 chính xác theo nhãn | answerable | đủ | Gold answer có | OK |
| SM-10 tách vế | câu nhiều vế có gold-part | 0 gold-part | Phải viết | **thiếu** |
| SM-11 báo thiếu nhầm | gold theo vế | 0 | Cùng thiếu với SM-10 | **thiếu** |
| SM-12 claim recall | gold fact | 121 câu có `key_facts`; ALQAC thì không | ALQAC free_text chưa tách ý | mỏng |
| FR-27 ngưỡng ngắn/dài | đặt sau V0 | chưa có | — | chưa kiểm được |
| FR-30 paraphrase | chưa chốt cỡ | 0 | Thiếu hoàn toàn | **thiếu** |
| FR-19 follow-up (sau V4) | báo cáo | 43 lượt / 15 hội thoại | Chỉ mô tả | mỏng (chấp nhận) |
| FR-25 Eval Mode | 248 | 290 TF + 220 MC (ALQAC lõi) | Đủ | OK |
| Probe bảng | baseline | 15 | Đủ để mô tả | OK |
| FR-28 chấm tay; B1 20-30 | mẫu | rút từ các tập trên | Việc của người, không thiếu câu hỏi | OK |
| Kiểm tra tổng quát (quy chế trường) | ~20 | 0 | Thesis phase | thiếu (đã hoãn) |
| Bộ công khai (tự viết) | đủ để gọi là bộ đánh giá công khai | ~186, gần như chỉ dân sự/HNGĐ | Xem 3.5 | mỏng |

### 2.1 Độ đủ thống kê (Wilson 95%)

| Tình huống | n | Ước lượng | CI 95% | Độ rộng | Nhận xét |
|---|---:|---|---|---:|---|
| SM-2 gộp dev+test | 60 | 48/60 = 80% | 68%-88% | 20 điểm | Khớp "+-10" của PRD |
| SM-2 chỉ test (nửa) | ~30 | 80% | ~63%-90% | ~27 điểm | Chỉ mô tả, không kết luận so V3/B0 |
| SM-2 hiện có (dev 18 / test 17) | 17-18 | 85% | ~64%-95% | ~31 điểm | Không đủ |
| ~25 câu no-grounding | 25 | 80% | 61%-91% | 30 điểm | Chỉ thấy khác biệt rất lớn (>35 điểm) |
| SM-6 = 0/15 | 15 | 0 | 0%-20% (luật ba: 3/15) | 20 điểm | Không chứng minh được "xấp xỉ 0" |
| SM-6 chỉ 12 câu không tín hiệu | 12 | 0 | 0%-24% | 24 điểm | Bẫy thật nằm ở 12 câu này |
| SM-6 chỉ test | 7 | 0 | 0%-43% | 43 điểm | Không có ý nghĩa thống kê |
| Muốn chặn trên <=5% | >=60 câu bẫy | — | 3/n <= 0,05 | — | Không khả thi, phải đổi cách phát biểu |

Hệ quả SM-6: chỉ nên tuyên bố "0 trích dẫn luật hết hiệu lực trong toàn bộ trích dẫn (kiểm bằng script) và 0/n trên tầng bẫy, chặn trên khoảng 3/n". Chặn trên 10% cần >=30 câu bẫy.

### 2.2 Chênh lệch nhỏ nhất phát hiện được giữa hai bậc

Ghép cặp (McNemar), power 80%, alpha 0,05, xấp xỉ 2,8 x sqrt(pd/n), pd là tỷ lệ cặp bất đồng.

| Tập | n | MDE khi pd = 15% | pd = 30% |
|---|---:|---:|---:|
| Smoke 20 | 20 | 24 điểm | 34 |
| Tầng nhỏ (compare/version dev 8) | 8 | >35 | >45 |
| 25 no-grounding | 25 | 22 | 31 |
| 60 refusal gộp | 60 | 14 | 20 |
| ALQAC civil dev | 120 | 10 | 14 |
| civil_dev | 197 | 8 | 11 |
| civil_test | 306 | 6 | 9 |
| pdf_set dev | 360 | 6 | 8 |
| pdf_set test | 731 | 4 | 6 |

- Mỗi bậc thang thường chỉ cải thiện vài điểm. Chỉ cổng truy xuất trên 1.000+ câu mới phân biệt được bậc kề nhau. Trên civil_dev/test chỉ thấy bước nhảy lớn (V0 vs V5, so với B0/B2).
- Hiệu ứng cụm: 1.091 câu chỉ còn 609 cụm Điều liên thông (385 câu ALQAC civil còn 245 cụm), nên cỡ mẫu hiệu dụng nhỏ hơn khoảng 40%. Dùng bootstrap theo cụm, không theo câu.
- SM-1 đo trên ý: 50-100 câu chấm tay cho khoảng 200-400 ý. Nếu tỷ lệ thật 3% thì chặn trên Wilson khoảng 5-6%. Muốn "xác nhận <=5%" cần tỷ lệ thật <=2% hoặc >=600 ý. Đây là vấn đề lượng chấm hơn là số câu, nhưng ảnh hưởng cách phát biểu.

## 3. Rủi ro chất lượng

### 3.1 Rò rỉ dev/test và hai cách chia mâu thuẫn (nghiêm trọng)

- `pdf_set.json`: chia theo `question_type` + seed 42 (`split.py`), **không theo cụm Điều**. 130 Điều xuất hiện ở cả dev lẫn test. Có 609 thành phần liên thông (lớn nhất 15 câu), 384 câu đơn lẻ, nên chia theo cụm là khả thi.
- `civil/*`: chia lại độc lập (stratify theo file x answer_type, seed 42). ALQAC civil: 33 Điều chung (48/120 dev, 66/235 test chạm). Câu mới: 21 Điều chung (34/77 dev, 36/71 test). Điều 468 (lãi suất) xuất hiện ở everyday, follow-up và version.
- **Mâu thuẫn:** `civil_dev` có 78/120 câu ALQAC mà pdf_set ghi là `test`; `civil_test` có 74/235 câu là `dev` ở pdf_set; smoke ALQAC có 17/30 là `test` ở pdf_set. Tinh chỉnh trên "dev" của tệp này là đã chạm test của tệp kia.
- Cặp gần trùng trong ALQAC (Jaccard từ >= 0,85): 81 cặp, **43 cặp nằm hai phía dev/test**.
- `schema.py` chỉ cho `SPLITS = {dev, test}` nên `smoke`, `probe`, `null` trong tệp civil sẽ bị validator báo lỗi.

### 3.2 Trùng lặp

- Tự viết so với ALQAC: 0 cặp Jaccard >= 0,5. Tốt cho quy tắc không công bố lại ALQAC.
- Trùng chuẩn hóa chính xác: chỉ 2 cặp, đều giữa các id ALQAC/`sup`; không có trong câu civil mới.
- Cụm nội dung lặp: đề tài lãi suất 20%/năm lặp ở everyday, follow-up (civ-conv01) và version, phải tính là một cụm khi chia.

### 3.3 Lỗi nhãn / bằng chứng

- `reports/unmapped_evidence.csv` có 6 dòng: sup-005/006/007 (phụ lục, không có Điều), sup-008 và sup-021 (nguồn scan), sup-020 (`no_file`).
- **sup-020** (so sánh ký quỹ lữ hành NĐ 168/2017 và 94/2021) đang gắn bằng chứng **sai**: Viên chức Điều 29 và BLLĐ Điều 35, không liên quan. Câu vẫn nằm trong `pdf_set`.
- 4 câu unanswerable trong pdf_set (sup-022, 024, 025, 026) mới xác nhận bằng grep, độ tin cậy "medium". Cần grep lại khi đóng băng, nhất là sau OCR 6 file scan (OQ6). Các câu về lệ phí, án phí, học phí có thể trở nên trả lời được (sup-023 đã bị giữ lại vì NĐ 238/2025).
- 20 câu `out_of_corpus` đã grep trên 45 PDF (ghi trong `notes`). Phải chạy lại với corpus v1 đóng băng (47 văn bản, 6 file scan chưa lập chỉ mục).
- Review `review_v1.json`: 118 ok, 15 sửa, 5 loại (đã loại). Version/table (23 câu) chưa soát. Mọi lần soát hiện nay do Claude, chưa có người duyệt (OQ5, `civil_review.xlsx` đang chờ).
- Nhãn Điều của ALQAC do bên thứ ba, chưa kiểm lại. SM-4 chấm theo Điều nên cần ghi vào hạn chế.

### 3.4 Đáp án vàng cho chấm đúng/sai nội dung

- ALQAC: đủ (TF/MC/nguyên văn luật). Không có "ý chính" tách sẵn cho SM-12 ở 577 câu free_text.
- Tự viết: `answer` + `key_facts` đủ cho 121 câu có đáp án; unanswerable có đáp án mẫu nhưng không có `key_facts`.
- Thiếu: gold theo vế (SM-10/11), nhãn Điều ngoại lệ (SM-7), lớp "một phần".
- Ngưỡng ngắn/dài cho LLM judge (FR-27) chưa đặt được vì chưa có V0.

### 3.5 Bộ tự viết có đủ làm "public evaluation set"?

- Quy mô khoảng 186 câu (khoảng 147 có đáp án, 39 không có căn cứ), gần như chỉ BLDS 2015 + HNGĐ 2014 (trừ 27 câu `sup-*` về lao động, cư trú, du lịch). Đủ làm **bộ pilot**. **Chưa đủ** để gọi là bộ đo trung thực tiếng Việt có sức nặng: tầng từ chối, bẫy phiên bản, "một phần" đều dưới ngưỡng ở 2.1.
- Thiếu `author`/`created` (FR-30) và thiếu soát người. Tệp `civil_*` trộn ALQAC với tự viết, nên script công bố phải lọc `source == self_written` và loại cả `quote` lấy từ ALQAC.
- Khuyến nghị công bố >=300 câu tự viết, gồm >=75 unanswerable, >=30 version, >=30 compare/ngoại lệ, >=25 một phần, >=60 paraphrase.
- Quy tắc ALQAC: paraphrase để công bố **chỉ lấy từ câu tự viết**. Paraphrase câu ALQAC (nếu làm) chỉ dùng nội bộ, không đưa vào tệp công khai.

## 4. Danh sách cần viết / sửa (ưu tiên)

Ký hiệu: H = chỉ người làm; C+H = Claude soạn nháp, người duyệt; C = Claude làm, người xem nhanh.

### P0: sửa trước khi chạy V0

| # | Việc | Số lượng | Công | Ai |
|---|---|---|---|---|
| 1 | Chọn **một** định nghĩa Dev/Test; chia lại **theo cụm Điều** (thành phần liên thông + gom 81 cặp gần trùng + cụm lãi suất) cho cả ALQAC và tự viết; ghi seed, hash; smoke chỉ rút từ dev | ~1.250 câu | 0,5-1 ngày | C viết script; H quyết định phạm vi (chỉ civil hay cả 12 luật) |
| 2 | Định nghĩa "cổng ~780" thành danh sách có hash (hoặc đổi số theo thực tế); chốt smoke ~20 hay 50 | 2 tệp | 2 giờ | H quyết, C làm |
| 3 | Sửa nhãn sup-020, quy ước đơn vị chấm cho sup-005..007; cho `schema.py` chấp nhận `smoke`/`probe` | 6-8 câu | 2 giờ | C+H |
| 4 | Thêm `author`, `created`, `reviewed_by` và `stratum` cho câu tự viết | ~190 câu | 3 giờ | C điền, H xác nhận |
| 5 | Soát người 23 câu version/table chưa soát + mẫu 20% của 148 câu mới (xlsx đã có) | ~50 câu | 1 ngày | H |

### P1: viết thêm để đủ cho các chỉ số chính

| # | Việc | Số lượng | Luật | Công | Ai |
|---|---|---:|---|---|---|
| 6 | **Unanswerable:** PRD nói thêm ~25; nên thêm 40 để tổng ~75-80, test >=35. Đủ tầng: nghị định không có trong kho (10), out-of-domain thật (10), near-miss cùng miền (10), hỏi nội dung chỉ có trong luật cũ đã bị thay (10) | +40 | BLDS, HNGĐ, 10 câu lao động/cư trú | 2-3 ngày (grep từng câu) | C+H |
| 7 | **Một phần:** nhiều vế, một vế có căn cứ, một vế không; gold `parts[]` với `answerable` (kiểu UJ-1 câu 3) | +30 (>=12 test) | BLDS, HNGĐ | 2 ngày | C+H |
| 8 | **Version-trap:** tăng 15 lên >=30 (>=20 câu "hiện nay"); dùng thêm các file distractor (hiện mới 2/17) | +15 đến +20 | BLDS 2005/2015, HNGĐ 2000/2014, thêm cặp luật khác nếu trong phạm vi | 2 ngày (đối chiếu 2 PDF) | C+H |
| 9 | **Compare/ngoại lệ:** thêm `exception_article`, `exception_text`; tổng >=30, >=15 ở test; gắn nhãn 27 câu cũ | +15 mới | BLDS, HNGĐ | 1,5 ngày | C+H |
| 10 | **Gold theo vế** cho ~30 câu nhiều vế sẵn có (SM-10) | ~30 | — | 1 ngày | C+H |
| 11 | **Paraphrase** từ câu tự viết (không từ ALQAC), giữ cùng cụm Điều và split | >=60 | — | 1 ngày | C soạn, H lấy mẫu 20% |
| 12 | Tách ý (`key_facts`) cho ALQAC free_text: toàn bộ dev + 150 câu test (giữ nội bộ) | ~300 | — | 1 ngày + 0,5 ngày duyệt | C+H |

### P2: thesis phase / tùy chọn

| # | Việc | Số lượng | Công | Ai |
|---|---|---:|---|---|
| 13 | Kiểm tra tổng quát từ quy chế đào tạo của một trường | 20 | 1-2 ngày | C+H |
| 14 | Grep lại toàn bộ unanswerable sau OCR (corpus v2) | 39+ | 0,5 ngày | C+H |
| 15 | Thêm hội thoại follow-up cho đánh giá V4 | +10 hội thoại | 1 ngày | C+H |
| 16 | Người chấm thứ hai ~30 câu (kappa); mẫu B1 20-30 câu hỏi tay | — | — | H |
| 17 | README công bố: script lọc `source == self_written`, mapping ID ALQAC; kiểm giấy phép ViLegalExpert | — | 0,5 ngày | C+H |

Tổng P1: khoảng 160-180 câu và nhãn, **~10-12 ngày công** nếu Claude soạn nháp, trong đó khoảng 6 ngày là phần duyệt của người. P0 khoảng 2 ngày. Làm P0 trước, vì mọi số liệu từ V0 trở đi phụ thuộc cách chia.

## 5. Khuyến nghị cách phát biểu kết quả

1. Chỉ gọi là **xác nhận** các chỉ số SM-1, SM-4, SM-5, SM-C1, SM-2 gộp, đo trên Test khóa. Mọi thứ theo tầng (compare, version, một phần, follow-up) là **mô tả**: báo k/n và CI, không so bậc.
2. So bậc kề nhau chỉ ở cổng truy xuất (>=1.000 câu, bootstrap theo cụm Điều). Trên civil chỉ báo các bước nhảy lớn.
3. SM-6: phát biểu "0 trên N, chặn trên khoảng 3/N" thay cho "bằng 0".
4. SM-2: trình bày gộp dev+test sau khi viết thêm (~75-80 câu, CI khoảng +-9), kèm bảng 3x3 có hàng "một phần".
5. Hạn chế cần ghi: nhãn Điều ALQAC do bên thứ ba; bộ tự viết do Claude soạn nháp và một người duyệt; chỉ dân sự/HNGĐ có bẫy phiên bản.

## 6. Tóm tắt trạng thái

- **OK:** số câu truy xuất (1.087 answerable), Eval Mode (290 TF, 220 MC), nhãn có file + trang 100%, không trùng tự viết với ALQAC, đáp án vàng và `key_facts` cho câu tự viết, probe bảng.
- **Mỏng:** unanswerable (39 so với ~60), version (15; 7 ở test), compare/ngoại lệ (21), bộ công khai (~186, chỉ dân sự), follow-up (43 lượt).
- **Thiếu:** câu "một phần", gold theo vế, nhãn ngoại lệ, paraphrase, `author/created`, định nghĩa cổng 780, kiểm tra tổng quát.
- **Sai:** dev/test không theo cụm Điều (130 Điều chung ở pdf_set), hai cách chia mâu thuẫn (78 + 74 câu đảo phía), 43 cặp gần trùng nằm hai phía, nhãn sup-020.
