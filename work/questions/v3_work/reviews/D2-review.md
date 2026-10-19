# D2 — Review chéo PRD ↔ addendum ↔ architecture ↔ README

**Ngày:** 2026-10-19
**Reviewer:** D2
**Phạm vi:** PRD `prd-RAG-2026-10-14/prd.md`, `addendum.md`, `architecture-RAG-2026-10-16/ARCHITECTURE-SPINE.md` + `.memlog.md`, `work/questions/README_eval_v2.md`.
**Đối chiếu gốc:** `questions/eval_v2/{master,dev,test,smoke}.json`, `corpus/manifest.csv`, `reports/civil_review.xlsx`, backup `v3_work/backup_2026-10-19_phase2/docs/addendum.md`.
**Nguyên tắc:** không sửa tài liệu nào; chỉ ghi nhận xét và yêu cầu sửa.

---

## 0. Kết luận

**Verdict: NEEDS-FIX.**

Số liệu lõi (1.566; 527/1.039/24; CF 672 = 231/441; 16/24, 15/23, 16/22, 16/22, 9/18; key_facts 214 = 70/144; §E5 tổng 60,2/26,7; reserve 75,3/33,4) **đều khớp** giữa các tài liệu và khớp dữ liệu đóng băng. Không có số cũ thuộc nhóm trước re-split (1.550/524/1.026/25/828...) còn nằm trong mô tả hiện trạng của PRD/architecture/README v3; các số 75–80, 35 và ±9 vẫn là lỗi hiện trạng riêng, nêu ở D2-02 đến D2-04.

Tuy nhiên còn **6 chỗ current-state phải sửa** và **1 quyết định ngân sách chưa chốt**:

| ID | Mức | Vị trí | Vấn đề | Hướng sửa |
|---|---|---|---|---|
| D2-01 | Cao | PRD FR-3:214; addendum §A3:106 | Vẫn ghi "exact eval Document set: not yet decided" | Đã chốt 49 manifest Documents ngày 2026-10-18; chỉ ngày đóng băng còn mở |
| D2-02 | Cao | PRD FR-30:491 | Kể kế hoạch cũ "39 + khoảng 40 sẽ soạn", target 75–80 | Đã đóng băng 106 toàn bộ (43/63), 40 CF (16/24); việc soạn đã xong |
| D2-03 | Cao | PRD §13:824 | "about 35 unanswerable items on the Test side" | Test thực tế 63 toàn bộ, 24 trong slice CF |
| D2-04 | Cao | PRD SM-2:734,737; addendum §E2:290; glossary:131 | Cỡ mẫu SM-2 vẫn 75–80, CI ±9 | LLM eval chỉ trên CF Test 24; CI thực tế ±14, hoặc phải mở rộng phạm vi (cần người dùng chọn) |
| D2-05 | Cao | README:270 | Chỉ nêu 117 + 7 mục chưa review | Master có 166 `pending`; 49 mục nằm ngoài cả hai sheet review |
| D2-06 | Trung bình | addendum §E5:324–340 | Row D note vs giá trị; 0,013 vs 0,0127; base của R; A/B/E1/E2 không tái lập được | Ghi rõ cột Optimized, dùng 0,0127, nêu base R, bổ sung basis cho các row còn lại |
| D2-07 | Cao (cần người dùng) | PRD NFR-3:595; addendum §E5:340 | Ngân sách 20–30 USD, nhưng optimized + reserve = 33,4 | Tăng ngân sách, giảm reserve, hoặc cắt phạm vi |
| D2-08 | Thấp | Architecture AD-9:117 vs Consistency:265 | Collection 3 segment vs 2 segment | Sửa convention thành `{version}__{layout}__{tokenizer}` |
| D2-09 | Thấp | PRD FR-36:552; README:270 | Nói `review_status` nằm "trong sheet v3_review" | Trạng thái nằm trong `master.json`; sheet không có cột này |
| D2-10 | Thông tin | `project-compass.md`:54,55,227 | Còn "bộ văn bản eval: chưa chốt" và "Kho 47 văn bản" | Ngoài 4 tài liệu được giao; cập nhật nếu compass còn duy trì |
| D2-11 | Thông tin | `.memlog.md`:39,42 | Log lịch sử, không phải mô tả hiện trạng | Không cần sửa; có thể chú thích "superseded by AD-18" |

---

## 1. Bảng đối chiếu số liệu chuẩn

Ký hiệu: `FR-x:y` = PRD dòng y; `E1/E2/E5` = addendum; `OQ-x` = architecture; `CL` = changelog; `—` = tài liệu không nêu số đó. `KHỚP` = đúng giá trị chuẩn; `LỆCH` = có chỗ sai.

| # | Số liệu chuẩn | PRD | Addendum | Architecture | README v3 | Kết luận |
|---|---|---|---|---|---|---|
| 1 | Tổng 1.566 item | FR-30:496, FR-33:517, OQ16:801, CL:840 | E1:248, CL:399 | OQ-8:414, CL:454 | 265 | KHỚP |
| 2 | Dev 527 | FR-30:496, FR-33:514-517, OQ16:801 | E1:242-243,248 | OQ-8:414 | 265 | KHỚP |
| 3 | Test 1.039 | FR-30:496, FR-33:516-517, OQ16:801 | E1:244,248 | OQ-8:414 | 265 | KHỚP |
| 4 | Smoke 24 (toàn bộ CF) | FR-30:496, FR-33:513,517, OQ16:801 | E1:241,248 | OQ-8:414 | 265,266 | KHỚP |
| 5 | CF 672 | FR-30:496, OQ16:801 | E1:246,248 | OQ-8:414 | 265 | KHỚP |
| 6 | CF Dev 231 | FR-30:496, FR-33:514, OQ16:801 | E1:242,246,248 | OQ-8:414 | 265 | KHỚP |
| 7 | CF Test 441 | FR-30:496, FR-33:516, OQ16:801 | E1:244,246,248 | OQ-8:414 | 265 | KHỚP |
| 8 | Unanswerable 16/24 | FR-30:496, FR-36:547, OQ16:801 | E1:246,248 | — | 265 | KHỚP |
| 9 | Partial 15/23 | FR-30:496, FR-36:544, OQ16:801 | E1:246,248 | — | 265 | KHỚP |
| 10 | Exception 16/22 | FR-30:496, FR-36:546, OQ16:801 | E1:246,248 | — | 265 | KHỚP |
| 11 | Version 16/22 | FR-30:496, FR-36:545, OQ16:801 | E1:246,248 | — | 265 | KHỚP |
| 12 | Compare 9/18 | FR-30:496, FR-36:546, OQ16:801 | E1:246,248 | — | 265 | KHỚP |
| 13 | Everyday 20/43 | FR-30:496, FR-36:543, OQ16:801 | E1:248 | — | 265 | KHỚP |
| 14 | Follow-up 14/29 | FR-30:496, FR-36:543, OQ16:801 | E1:248 | — | 265 | KHỚP |
| 15 | ALQAC 125/260 | FR-30:496, FR-36:542, OQ16:801 | E1:248 | — | 265 | KHỚP |
| 16 | key_facts 214 (70/144) | FR-36:542,551, OQ16:801 | — | — | 267 | KHỚP |
| 17 | Chi phí A–R 60,2/26,7 | FR-34:527, NFR-3:595, CL:840 | E5:339, CL:399 | — | — | KHỚP (đã tính lại; xem §3) |
| 18 | Reserve 75,3/33,4 | FR-34:527, NFR-3:595 | E5:340, CL:399 | — | — | KHỚP số; ngân sách LỆCH (D2-07) |
| 19 | 16 exception mới, pending | FR-36:552 | — | — | 262,269 | KHỚP dữ liệu |
| 20 | Sheet `v3_review` 117 dòng | FR-36:552 | — | — | 269 | KHỚP dữ liệu |
| 21 | 49 văn bản; 17 `replaced_by`; 32 không expiry | FR-37:563, OQ5:790, OQ11:796 | A3:106 (câu eval-set, không phải số) | OQ-4:410 | — | KHỚP số; câu eval-set LỆCH (D2-01) |
| 22 | 13 domain value; `khac` = 2 văn bản | OQ5:790 (chỉ nêu exception 100/2015) | — | OQ-4:410 | — | KHỚP (arch); caveat còn mở |
| 23 | OQ-4 resolved | OQ5:790 | — | OQ-4:410 | — | KHỚP |
| 24 | OQ-16 resolved | OQ16:801 | — | — | 265 | KHỚP |
| 25 | 845 gold Article; 3.156 item; pytest 161 | — | — | — | 269 | Chỉ README; D2 không tái chạy `verify_split`/pytest trong lượt này |
| 26 | 1.517 item dùng 2025-06-01; 49 item ngày khác | FR-39:578 (mọi item có ngày, không nêu split) | E1:246 (mọi item có ngày) | — | 262 | KHỚP dữ liệu (1.517 + 49 = 1.566) |

**Kiểm tra bổ sung cột "Current" của FR-36 (số toàn bộ):**

| Hạng mục | PRD FR-36 | `master.json` | Kết luận |
|---|---|---|---|
| ALQAC toàn bộ | 1.068 (343/725) | 1.068 (343/725) | KHỚP |
| Unanswerable toàn bộ | 106 (43/63) | 106 (43/63) | KHỚP |
| Table toàn bộ | 15 (5/10) | 15 (5/10) | KHỚP |
| Paraphrase | 58 toàn bộ (32 CF) | 58 (32 CF) | KHỚP |
| Everyday CF | 63 (20/43) | 63 (20/43) | KHỚP |
| Follow-up CF | 43 (14/29) | 43 (14/29) | KHỚP |
| Compare CF | 27 (9/18) | 27 (9/18) | KHỚP |
| Exception CF | 38 (16/22) | 38 (16/22) | KHỚP |
| Partial CF | 38 (15/23) | 38 (15/23) | KHỚP |
| Version CF | 38 (16/22) | 38 (16/22) | KHỚP |

Smoke kiểm trực tiếp: 24 item, toàn bộ Civil–Family (17 `dan_su` + 7 `hon_nhan_gia_dinh`), đúng như mô tả "smoke drawn from the Civil–Family Dev slice".

---

## 2. Chi tiết các lỗi và cách sửa

### D2-01 — [Cao] Bộ văn bản eval vẫn ghi "chưa chốt" ở hai chỗ

**Hiện tại:**
- PRD FR-3, dòng 214:
  `Eval corpus = the current Corpus Documents. Freeze timing and the exact eval Document set: not yet decided (chưa chốt), see §12.`
- Addendum §A3, dòng 106:
  `Freeze timing and the exact eval Document set: not yet decided (chưa chốt), PRD OQ11.`

**Mâu thuẫn với:**
- PRD OQ11, dòng 796: "partly resolved 2026-10-18. The eval set ... uses all 49 manifest Documents ... Still open: the freeze date itself."
- Architecture OQ-1, dòng 407: "The eval Document set and legal reference date were decided on 2026-10-18: all 49 manifest Documents ... The mechanism is fixed."

**Sửa:** thay cả hai câu bằng:

> Eval corpus = all 49 manifest Documents (decided 2026-10-18, PRD OQ11/FR-39). The freeze date itself is still open (OQ15).

Nếu muốn giữ câu ngắn ở addendum, ghi: "Eval Document set: all 49 manifest Documents (decided 2026-10-18); freeze timing open."

---

### D2-02 — [Cao] FR-30 vẫn kể kế hoạch cũ thay vì số đã đóng băng

**Hiện tại:** PRD FR-30, dòng 491:

> It is enlarged to about 75–80 Questions. There are 39 existing unanswerable Questions (35 civil and 4 in `pdf_set.json`); about 40 more will be drafted by an agent and reviewed by a human.

**Đúng:** set đã đóng băng có **106 unanswerable toàn bộ (Dev 43 / Test 63)**, trong đó **40 thuộc slice Civil–Family (Dev 16 / Test 24)**. Việc soạn đã xong; target 75–80 đã bị vượt.

**Sửa:**

> The frozen v3 set has 106 unanswerable Questions (Dev 43 / Test 63); 40 are in the Civil–Family LLM slice (Dev 16 / Test 24). The original target was about 75–80; drafting is complete and that target is superseded.

Giữ nguyên hai bullet subtype và version bên dưới.

---

### D2-03 — [Cao] §13 ghi "about 35 unanswerable items on the Test side"

**Hiện tại:** PRD §13, dòng 824:

> FR-30 — the near-duplicate threshold (token Jaccard ≥ 0.85), merging of repeated topics, and about 35 unanswerable items on the Test side; FR-36 — the target counts, including about 60 paraphrases.

**Đúng:** **63** unanswerable toàn bộ Test (43 Dev / 63 Test), trong đó **24** thuộc slice CF Test. "35" là ước lượng cũ từ target 75–80 chia đôi.

**Sửa:**

> ... and 63 unanswerable items on the Test side (24 in the Civil–Family LLM slice); FR-36 — the target counts (paraphrase target ≈ 60; frozen 58 whole-set, 32 in the CF slice).

---

### D2-04 — [Cao] SM-2 vẫn dùng cỡ mẫu 75–80 và CI ±9, trong khi phạm vi LLM là CF Test 24

**Hiện tại:**
- PRD SM-2, dòng 734: `SM-2 Correct refusal on the Unanswerable Set (≈ 75–80, FR-30, FR-36)`.
- PRD SM-2, dòng 737: `Even at n ≈ 75–80, the CI is about ±9 points`.
- Addendum §E2, dòng 290: `Unanswerable at about 75–80 items gives a CI of about ±9 points`.
- Glossary, dòng 131: `Unanswerable Set — the stratified set of about 75–80 Questions`.

**Mâu thuẫn:** FR-39 (dòng 583) giới hạn LLM evaluation vào slice Civil–Family và yêu cầu "about 20–30 Test items each for unanswerable, partial, exception and version". Số thực tế là **24 CF Test**. Với n = 24, Wilson 95% tại p ≈ 0,85 là **0,66–0,94, nửa rộng ≈ 14 điểm**, không phải ±9. Với n = 63 (toàn bộ Test) thì CI ≈ ±9, nhưng muốn báo trên 63 phải chạy LLM ngoài slice CF, trái FR-39 và làm tăng chi phí.

**Sửa — chọn một trong hai, cần người dùng quyết (xem §4):**

(a) Giữ phạm vi CF (khuyến nghị, đúng FR-39):

> SM-2 is reported on the 24 Civil–Family Test unanswerable items (16 Dev items for tuning). At n = 24 the Wilson 95% CI at p ≈ 0.85 is about ±14 points, so SM-2 is descriptive only and is not used to separate close Rungs.

Đồng thời sửa glossary dòng 131 thành: "target ≈ 75–80; frozen set 106 whole-set (40 in the CF slice)" và §E2 dòng 290 theo cùng n.

(b) Mở rộng SM-2 ra toàn bộ 63 Test unanswerable: khi đó phải sửa FR-39 (phạm vi LLM), tính lại §E5 (chi phí tăng), và ghi đây là quyết định mới. Không nên làm ngầm.

---

### D2-05 — [Cao] README chỉ liệt kê 117 + 7 mục chưa review, bỏ sót 49 mục `pending`

**Hiện tại:** README, dòng 270:

> **Not yet human-reviewed:** the 117 items in `v3_review` (`review_status = pending`) and the 7 `needs_human` items.

**Kiểm tra `master.json`:** có **166** item `review_status = pending`, không phải 117. Trong đó:
- 117 nằm trong sheet `v3_review` (101 cũ + 16 exception mới);
- **49 nằm ngoài cả `v3_review` lẫn `v2_review_sample`**: table 15, version 14, follow_up 6, compare 6, unanswerable 4, ALQAC 4;
- 7 item `needs_human` là nhóm riêng.

**Sửa:**

> **Not yet human-reviewed:** 166 items with `review_status = pending` in `master.json` — 117 in `v3_review` and 49 outside both review sheets (table 15, version 14, follow-up 6, compare 6, unanswerable 4, ALQAC 4) — plus the 7 `needs_human` items.

Nếu 49 mục này được miễn review (ví dụ đã duyệt ở vòng trước nhưng chưa cập nhật trạng thái), phải ghi rõ lý do; nếu không, đưa vào sheet trước khi freeze. Đây là mục cần người dùng quyết (xem §4).

---

### D2-06 — [Trung bình] §E5: row D note vs giá trị; 0,013 vs 0,0127; base của R; các row A/B/E1/E2 không tái lập được

**Hiện tại (các dòng liên quan):**
- Dòng 324: "Per question, the ladder ... costs ≈ 0.022 USD at list price and ≈ 0.013 USD optimized."
- Dòng 331: `| D | LLM smoke, 100 runs | 14.0 | 4.5 | 24-question smoke; 60 runs retrieval-only or cached |`
- Dòng 338: `| R | Retries for JSON or empty output (about 8% of LLM spend) | 3.4 | 1.4 | |`

**Phân tích:**
1. **Row D:** 14,0 = 24 × 100 × 0,005833, tức 100 lượt đầy đủ ở đơn giá V5b (khớp row W: 3,5 = 6 × 100 × 0,005833). Note "60 runs retrieval-only or cached" chỉ khớp cột Optimized: 4,5 ≈ 24 × 40 × 0,00469. Vậy note phải ghi rõ "optimized column: 60 runs retrieval-only or cached". Nếu note áp cho cả hai cột thì D phải là **5,6/1,8**, tổng **51,8/24,0**, reserve **64,8/30,0**. Cần chốt D là "upper bound 100 full runs" hay "kế hoạch 60 cached".
2. **0,013 vs 0,0127:** C optimized 5,0 và F optimized 5,6 chỉ tái lập với **0,0127**:
   - C: 231 × 1,7 × 0,0127 = 4,99 → 5,0 (với 0,013 là 5,1);
   - F: 441 × 0,0127 = 5,60 → 5,6 (với 0,013 là 5,7).
   Ghi 0,0127 (hoặc "0,013 rounded; calculations use 0.0127") để người đọc tính lại được.
3. **Base của R:** 3,4/1,4 = 8% × (C + D + F + W + P). Nêu rõ base này; "8% of LLM spend" hiện không nói vì sao loại A/B/E1/E2/BL.
4. **A/B/E1/E2:** không có đơn giá trong bảng nên không thể tái lập độc lập. Chấp nhận là estimate top-down, nhưng nên thêm một dòng basis (giá model, số lượt, batch discount) hoặc ghi "top-down estimate, not reproducible from the table".

**Sửa:** cập nhật note row D, đổi 0,013 → 0,0127 (hoặc chú thích), thêm base cho R, thêm basis cho A/B/E1/E2. Không cần đổi tổng nếu chỉ làm rõ; nếu chốt D = 5,6/1,8 thì phải đổi tổng và reserve.

---

### D2-07 — [Cao, cần người dùng quyết] Ngân sách NFR-3 20–30 USD không còn chứa phương án tối ưu

**Hiện tại:**
- PRD NFR-3, dòng 595: "The model API budget for Project 3 is about 20–30 USD ... The optimized evaluation plan comes to ≈ 27–33 USD including a 25% reserve, against ≈ 60–75 USD unoptimized."
- Addendum §E5, dòng 340: "PRD budget 20–30 USD: unoptimized is over; optimized is 26.7 before the reserve and 33.4 with it."

**Vấn đề:** 33,4 > 30. Bảng cũ (backup) có reserve 29,0 và ghi "optimized fits just under the ceiling"; số đếm mới đẩy qua trần. Ngay cả khi đưa row D về basis cũ (4,0 optimized), reserve vẫn ≈ 32,8 > 30. Vì vậy đây không phải lỗi riêng của row D.

**Các lựa chọn (cần người dùng chốt):**
1. Nâng ngân sách lên **35 USD** và ghi 33,4 là estimate có reserve.
2. Giữ trần 30 USD nhưng giảm reserve (ví dụ 10% → 29,4) — đánh đổi rủi ro vượt giá.
3. Cắt phạm vi (LLM smoke, weekly regression, số pass Dev) để reserve xuống dưới 30.
4. Chấp nhận 33,4 và ghi rõ đây là ngoại lệ có kiểm soát.

D1 đã làm đúng khi không tự quyết; cần user chọn để PRD NFR-3 và §E5 nói cùng một con số.

---

### D2-08 — [Thấp] Architecture: tên collection 2 segment vs 3 segment

- AD-9, dòng 117: `{version}__{layout}__{tokenizer}` (3 segment; ví dụ `live__article_bc__word`).
- Consistency Conventions, dòng 265: `collections {version}__{layout}` (2 segment).

**Sửa:** dòng 265 thành `collections {version}__{layout}__{tokenizer}`. Lỗi có từ trước, không do D1; không ảnh hưởng số liệu.

---

### D2-09 — [Thấp] "review_status = pending in the v3_review sheet" không đúng cấu trúc sheet

- PRD FR-36, dòng 552: "the 16 new exception items ... are `review_status: pending` in the `v3_review` sheet".
- README, dòng 270: "the 117 items in `v3_review` (`review_status = pending`)".

Sheet `v3_review` có các cột: `id`, `split`, `type`, `subtype`, `domain`, `question_date`, `question`, `answer`, `key_facts`, `evidence`, `decision (ok / sửa / loại)`, `ghi chú`, `người duyệt`, `ngày` — **không có cột `review_status`**. Trạng thái nằm trong `master.json`; cả 117 dòng sheet đang để trống `decision`.

**Sửa:** "`review_status: pending` in `master.json`, listed in the `v3_review` sheet". Không đổi số.

---

### D2-10 — [Thông tin] `project-compass.md` còn số cũ (ngoài 4 tài liệu được giao)

- Dòng 54 và 227: "Thời điểm đóng băng kho và bộ văn bản eval: chưa chốt" — cùng lỗi D2-01.
- Dòng 55: "Kho 47 văn bản" — manifest hiện 49.

Nếu `project-compass.md` còn được duy trì như tài liệu định hướng, cập nhật; nếu chỉ là bản nháp lịch sử, ghi rõ trạng thái.

### D2-11 — [Thông tin] `.memlog.md` dòng 39 và 42 là log lịch sử

- Dòng 39 nói FR-18 chỉ dùng khi không có `question_date` (assumption) — đã bị AD-18/FR-18 hiện hành thay thế.
- Dòng 42 là câu hỏi mở về việc có nên bỏ `question_date` ở một số version item.

Đây là log quyết định lịch sử, không phải mô tả hiện trạng; không cần sửa. Nếu muốn tránh nhầm khi đọc, thêm "(superseded by AD-18)" ở dòng 39.

---

## 3. Kiểm tra độc lập bảng chi phí §E5

Giả định đã nêu: 0,022 USD/item cho 11 cấu hình (list), 0,0127 USD/item optimized (doc ghi ≈0,013); LLM rows dùng CF Dev 231 / Test 441; smoke 24; test một lần; 25% reserve.

| Row | Công thức từ giả định | Tính lại | Bảng | Kết luận |
|---|---|---|---|---|
| C unoptimized | 231 × 3 pass × 0,022 | 15,25 | 15,2 | KHỚP (3 full pass, không cache) |
| C optimized | 231 × (1 + 0,35 + 0,35) × 0,0127 | 4,99 | 5,0 | KHỚP (với 0,0127; 0,013 cho 5,1) |
| F unoptimized | 441 × 0,022 | 9,70 | 9,7 | KHỚP |
| F optimized | 441 × 0,0127 | 5,60 | 5,6 | KHỚP (với 0,0127; 0,013 cho 5,7) |
| BL unoptimized | (15,2/3 + 9,7) / 11 | 1,34 | 1,3 | KHỚP |
| BL optimized | (5,0/3 + 5,6) / 11 | 0,66 | 0,7 | KHỚP |
| W unoptimized | 6 × 100 × 0,005833 | 3,50 | 3,5 | KHỚP |
| W optimized | 6 × 100 × 0,0045 | 2,70 | 2,7 | KHỚP |
| D unoptimized | 24 × 100 × 0,005833 | 14,00 | 14,0 | KHỚP nếu là 100 full run |
| D optimized | 24 × 40 × 0,00469 | 4,50 | 4,5 | KHỚP nếu 60 run cached |
| R unoptimized | 0,08 × (15,2 + 14,0 + 9,7 + 3,5 + 0,7) | 3,45 | 3,4 | KHỚP |
| R optimized | 0,08 × (5,0 + 4,5 + 5,6 + 2,7 + 0,3) | 1,45 | 1,4 | KHỚP |
| **Tổng A–R** | cộng 11 row | **60,2 / 26,7** | **60,2 / 26,7** | KHỚP |
| **Reserve 25%** | 60,2 × 1,25; 26,7 × 1,25 | **75,25 / 33,375** | **75,3 / 33,4** | KHỚP |

**Kết luận §E5:** phần số học cốt lõi đúng; không có row nào cộng sai. Các điểm cần làm rõ:
- Row D phụ thuộc cách hiểu "60 runs retrieval-only or cached" (D2-06).
- 0,013 trên dòng 324 là số làm tròn; giá trị dùng để tính là 0,0127.
- R dùng base C+D+F+W+P; cần ghi rõ.
- A/B/E1/E2 là estimate top-down, không tái lập được từ bảng; cần basis hoặc nhãn "estimate".

---

## 4. Mâu thuẫn cần người dùng quyết

1. **Ngân sách 20–30 USD vs reserve 33,4** (D2-07). Chọn: nâng lên 35, giảm reserve, cắt phạm vi, hay chấp nhận ngoại lệ. Đây là quyết định lớn nhất vì nó ảnh hưởng NFR-3, FR-34 và §E5.
2. **Phạm vi báo SM-2** (D2-04): báo trên 24 CF Test (CI ±14, đúng FR-39) hay mở rộng ra 63 Test unanswerable (CI ±9, phải sửa FR-39 và chi phí). Cần chốt trước khi sửa SM-2/§E2/glossary.
3. **Phạm vi rerank sweep của row B:** hiện sweep trên 231 CF Dev, trong khi dòng 324 nói "retrieval stages run on the full Dev side (527)". D1 đã cost alternative 527 là B ≈ 8,4/3,2, tổng ≈ 63,7/27,9. Cần chốt: tune rerank trên 231 (tiết kiệm, chỉ đại diện CF) hay 527 (đại diện mọi domain, tốn thêm ≈3,5/1,2).
4. **49 item `pending` ngoài hai sheet review** (D2-05): có cần con người duyệt trước freeze không, hay được miễn và chỉ cần ghi lý do. Quyết định này ảnh hưởng README và kế hoạch review.
5. **`khac` — domain value thứ 13** (2 văn bản): seed như một filter value hay map sang domain khác. Architecture OQ-4 đang ghi `[ASSUMPTION]`, chưa chốt.
6. **`100/2015/QH13` — nominal text window 2016-07-01 đến 2017-12-31**: giữ nguyên cửa sổ danh nghĩa (không item nào cite) hay sửa manifest theo thực tế văn bản gốc chưa từng có hiệu lực. Architecture OQ-4 đang ghi caveat, chưa chốt.

Ngoài ra, nếu chọn D = 5,6/1,8 (honor 60 cached cho cả hai cột), tổng thành 51,8/24,0 và reserve 64,8/30,0 — vừa chạm trần 30. Đây là phương án đáng cân nhắc khi quyết mục 1.

---

## 5. Quyết định/giả định mới của D1 (ngoài handoff)

1. **Row B sweep trên 231 CF Dev thay vì 527 full Dev.** Đây là lựa chọn phương pháp mới, không có trong handoff; D1 đã ghi ở note row B và coordination note 2, kèm alternative 527 (B ≈ 8,4/3,2; tổng ≈ 63,7/27,9). Cần user xác nhận (mục 4.3).
2. **Basis của row D** (100 full run vs 60 cached) chưa được chốt rõ; đây là giả định chi phí mới/không rõ, ảnh hưởng tổng và ngân sách.
3. **NFR-3 được sửa thành 27–33/60–75** — ngoài danh sách task hiện thực của handoff, nhưng là lan truyền nhất quán từ §E5; không phải quyết định thiết kế mới.
4. **OQ-4 caveats** (`khac` 13 domain value; `100/2015/QH13` nominal window) được ghi nhận nhưng chưa giải quyết; đây là các giả định mở cần user chốt.
5. **`key_facts` 214 (70/144)** dùng split đóng băng thay vì snapshot K1 68/146, và loại `alqac_0541` — D1 ghi nhận dữ liệu đóng băng, không phải quyết định thiết kế mới; khớp canonical.
6. Không có thay đổi hành vi AD nào; chỉ điền số, sửa câu, và cập nhật changelog/`updated`.

---

## 6. Những điểm đã kiểm và đạt

- Toàn bộ số lõi trong bảng §1 khớp giữa PRD/addendum/architecture/README và khớp `master/dev/test/smoke`.
- Smoke 24 toàn bộ CF (17 `dan_su` + 7 `hon_nhan_gia_dinh`), đúng mô tả.
- 16 item exception mới (`e1-001…e1-008`, `e2-001…e2-008`) có đủ trong master và sheet `v3_review`, đều `pending`.
- `master.json`: 1.566 item; 1.517 item dùng `question_date = 2025-06-01`; 49 item ngày khác; key_facts 214 (70/144); paraphrase 58 toàn bộ (32 CF).
- `manifest.csv`: 49 dòng; 17 dòng có `replaced_by`; 32 dòng không có `expiry_date`; 13 domain value; `khac` = 2; `100/2015/QH13` đúng như OQ-4 mô tả.
- OQ-4 và OQ-16 resolved, nhất quán giữa PRD OQ5/OQ16 và architecture OQ-4/OQ-8; 49-document eval set nhất quán ở OQ11/OQ-1 (chỉ còn hai câu FR-3/A3 stale — D2-01).
- Các số cũ chỉ còn trong lịch sử, không tính lỗi:
  - README dòng 12–255 là snapshot 2026-10-18; dòng 260 ghi rõ "These figures supersede...".
  - Addendum dòng 41 "47 files" nằm trong §A1 đã đánh dấu "SUPERSEDED 2026-10-16 ... original record".
  - Addendum dòng 340 "was 51.1 / 23.2..." là lịch sử; PRD changelog 2026-10-18 cũng là lịch sử.
- 6 file scan/OCR: đã thay bằng text-layer copies; nhất quán ở PRD FR-3:215, architecture:424/457, README:264, memlog:46. Không còn mô tả hiện trạng "scan/OCR".
- 5 coordination note của D1 đã kiểm:
  1. key_facts 214 (70/144) frozen vs K1 68/146 — đúng.
  2. Row B alternative 527 → B ≈ 8,4/3,2, tổng ≈ 63,7/27,9 — số học đúng.
  3. README giữ bảng cũ làm lịch sử — đúng, có câu supersede.
  4. `alqac_0541` bị loại → 214 không phải 215 — đúng dữ liệu.
  5. NFR-3 đã cập nhật 27–33/60–75 — đúng, nhưng tạo ra D2-07.
- Không sửa file nào; chỉ đọc và chạy kiểm tra.

---

## 7. Phụ lục — vị trí số cũ chỉ còn trong lịch sử (không tính lỗi)

| Vị trí | Nội dung | Vì sao chấp nhận |
|---|---|---|
| README:12–255 | 1.550, 524, 1.026, 25, 828... | Snapshot 2026-10-18; dòng 260 tuyên bố superseded |
| README:266 | "Smoke: 24 ids (was 25)" | Lịch sử thay đổi |
| Addendum:41 | "47 files" | §A1 đã đánh dấu superseded/original record |
| Addendum:340 | "was 51.1 / 23.2, reserve 63.9 / 29.0" | Lịch sử tính lại |
| Addendum:402 | 51,1/23,2 | Changelog lịch sử |
| PRD changelog 2026-10-18 | ≈23–29 / ≈51–64 | Lịch sử |

Không tìm thấy số cũ thuộc nhóm 1.550/524/1.026/25/828 trong mô tả hiện trạng của PRD, architecture, hay README v3. Các số 75–80 (FR-30/glossary/SM-2), 35 (§13) và ±9 (SM-2/§E2) là lỗi hiện trạng riêng, đã nêu ở D2-02 đến D2-04.
