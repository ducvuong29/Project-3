# F4 summary — áp dụng review R4 cho 16 câu exception của E1/E2

Ngày thực hiện: 2026-10-19. Agent: F4. Phạm vi ghi: chỉ `questions/v3_work/final/`.

## 0. Kết quả nhanh

- **16/16 item được giữ**, không item nào bị loại. `F4_dropped.json` = `[]`.
- R4 cho: 6 `accept`, 9 `fix`, 1 `drop`.
- F4 đã làm: 6 accept giữ nguyên; 8 fix áp đúng `proposed_fix`; 1 fix (e1-005) áp phương án b của R4 kèm `counter_note`; 1 drop (e2-001) **viết lại theo đúng nhánh ngoại lệ R4 gợi ý** và giữ lại, kèm `counter_note`.
- Mọi item có `question_date = 2025-06-01`, `question_type = "exception"`, `review_status = "pending"` (theo W2), có `exception_article`, không có `split`, không có `review_note`.
- Đầu ra:
  - `final/E_exception_final.json`: list 16 item, `ensure_ascii=False`, `indent=2`, 74.894 bytes.
  - `final/F4_dropped.json`: `[]`.
  - `final/F4-summary.md`: file này.
  - `final/_f4_check.py` + `final/_f4_check_output.txt`: checker và output đầy đủ, giữ để audit.

## 1. Bảng verdict — hành động

| ID | R4 verdict | Hành động của F4 | `counter_note` (trường thực tế trong file) |
|---|---|---|---|
| e1-001 | fix | Áp: "Tháng 6/2025" → "Ngày 20/5/2025"; giữ nguyên pháp lý | `R4 fix đã áp` |
| e1-002 | accept | Giữ nguyên | `R4 accept` |
| e1-003 | fix | Áp: thêm dữ kiện 96 m2 đủ quy hoạch + đã được cấp phép xây dựng; đổi "mua lô khác rẻ hơn" → "tiếc khoản tiền chênh lệch" | `R4 fix đã áp` |
| e1-004 | fix | Áp: đưa tiền đề "ô tô là tài sản phải đăng ký quyền sở hữu" vào đề như dữ kiện; giữ Điều 458 khoản 1/2 | `R4 fix đã áp` |
| e1-005 | fix | Áp **phương án b** của R4: giữ thứ tự Phúc–Hòa–Tâm, thêm bà Hòa đồng ý lối đi qua thửa mình; lối đi qua cả Hòa và Phúc; kết luận không đền bù | `counter_note: Dùng phương án b của R4 (thêm lối đi qua thửa bà Hòa ở giữa); phương án a của R4 (đặt ông Tâm ở giữa) làm ông Tâm không còn bị vây bọc, mâu thuẫn với đề.` |
| e1-006 | accept | Giữ nguyên; quote là mảnh câu sau dấu chấm phẩy do mốc trang chèn giữa, đã đối chiếu nguyên văn | `R4 accept (quote Điều 167 là mảnh câu sau dấu chấm phẩy do mốc trang chèn giữa; đã đối chiếu nguyên văn).` |
| e1-007 | fix | Áp: gold chuyển sang Điều 601 khoản 1/2/3.b + Điều 156 khoản 1 + Điều 597; bỏ Điều 584; đáp án dứt khoát | `R4 fix đã áp` |
| e1-008 | fix | Áp: đáp án dứt khoát "Không"; nêu rõ hai điều kiện ngoại lệ đã thỏa mãn; thêm key_fact | `R4 fix đã áp` |
| e2-001 | drop | **Viết lại theo nhánh "trừ trường hợp các bên có thỏa thuận khác"** (thỏa thuận 12 tháng thay mốc 06 tháng), giữ item; thêm evidence Điều 57 khoản 1 | `counter_note: R4 đề nghị drop; tôi viết lại theo đúng nhánh "trừ trường hợp các bên có thỏa thuận khác" do R4 gợi ý (thỏa thuận 12 tháng thay mốc 06 tháng), nên giữ lại. Không trùng tình huống/đáp án civ-ev-040 và v2-para-022 (hai item đó không có thỏa thuận, đáp án 06 tháng).` |
| e2-002 | accept | Giữ nguyên | `R4 accept` |
| e2-003 | fix | Áp: thêm evidence Điều 88 khoản 1 (trang 27); giữ 89.1, 93.1, 93.3 | `R4 fix đã áp` |
| e2-004 | accept | Giữ nguyên | `R4 accept` |
| e2-005 | fix | Áp: 24 → 23 tuổi; đáp án "hiện nay chị đã 23 tuổi, đã trưởng thành"; key_fact mốc 01/6/2025 | `R4 fix đã áp` |
| e2-006 | accept | Giữ nguyên | `R4 accept` |
| e2-007 | accept | Giữ nguyên; giữ `domain = dan_su` | `R4 accept (giữ domain dan_su theo kết luận của R4 và item mẫu w2-exc-025).` |
| e2-008 | fix | Áp: chỉ sửa `notes` về việc Điều 11 khoản 2 điểm d đã dùng trong w2-par-001 p2; không đổi question/answer/evidence | `R4 fix đã áp` |

## 2. Chi tiết các thay đổi

### 2.1. e1-001 — fix ngày

- Vấn đề: sự kiện "Tháng 6/2025" không nhất quán với `question_date = 2025-06-01`.
- Đã sửa: "Tháng 6/2025, ngân hàng kiểm tra kho" → "Ngày 20/5/2025, ngân hàng kiểm tra kho".
- Không đổi question/answer/evidence/key_facts khác. Điều 320 khoản 8 vs Điều 321 khoản 4 giữ nguyên.

### 2.2. e1-003 — fix dữ kiện mục đích

- Vấn đề: đáp án khẳng định mục đích xây nhà vẫn đạt được nhưng đề không chứng minh 96 m2 đủ điều kiện xây dựng; chi tiết "mua lô khác rẻ hơn" mâu thuẫn với lập luận.
- Đã sửa theo đúng `proposed_fix`:
  - Thêm: "96 m2 vẫn đủ theo quy hoạch và bà Lan đã được cấp giấy phép xây dựng căn nhà dự định trên diện tích thực tế đó."
  - Đổi: "vì bị nhầm lẫn và muốn mua lô khác rẻ hơn" → "vì bị nhầm lẫn và tiếc khoản tiền chênh lệch".
  - Giữ Điều 126 khoản 1/2, số liệu 4 m2 / 42 triệu/m2 / 168 triệu đồng.
- Đáp án vẫn là "Không chắc chắn, và trong tình huống này Tòa án có căn cứ để không tuyên vô hiệu" — đúng với Điều 126 khoản 2.

### 2.3. e1-004 — đưa tiền đề vào đề

- Vấn đề: "ô tô là động sản phải đăng ký quyền sở hữu" là quy định ngoài BLDS/corpus, nếu để ngầm thì bẫy Điều 458 khoản 2 không vận hành chắc chắn.
- Đã sửa: đưa vào đề thành dữ kiện: "chiếc xe có giấy chứng nhận đăng ký xe đứng tên ông Quang và theo quy định của pháp luật về đăng ký xe, ô tô là tài sản mà luật quy định phải đăng ký quyền sở hữu".
- Giữ nguyên Điều 458 khoản 1/2 làm evidence gold; kết luận "Có, xe thuộc di sản" vì chưa đăng ký sang tên trước khi ông Quang mất.

### 2.4. e1-005 — counter_note: chọn phương án b, không chọn phương án a

- R4 nêu đúng lỗi vật lý: Phúc (giáp đường) – Hòa (giữa) – Tâm (trong cùng); lối đi chỉ trên thửa Phúc không nối được tới thửa Tâm.
- R4 đưa hai phương án:
  - (a) đổi thứ tự thành Phúc – Tâm – Hòa;
  - (b) giữ thứ tự và thêm lối đi qua thửa Hòa.
- **Tôi chọn (b)** vì (a) làm thửa Tâm ở giữa, tiếp giáp trực tiếp với thửa Phúc giáp đường — khi đó Tâm **không còn bị vây bọc**, phá vỡ chính tiền đề của câu hỏi (Điều 254 khoản 1 chỉ áp dụng cho bất động sản bị vây bọc). Muốn (a) đúng thì phải đổi cả người bị vây bọc sang bà Hòa và viết lại toàn bộ câu, không còn là fix nhỏ.
- Đã sửa theo (b): "bà Hòa đồng ý để lối đi qua thửa của mình"; đáp án nêu "lối đi cần thiết qua thửa bà Hòa và ông Phúc phải được dành lại mà không có đền bù"; kết luận ông Phúc không có quyền đòi 300 triệu đồng theo Điều 254 khoản 3.
- Đây là `counter_note` duy nhất về nội dung fix (ngoài e2-001).

### 2.5. e1-007 — fix căn cứ pháp lý

- Vấn đề: đáp án còn điều kiện "nếu chứng minh được"; dùng Điều 584 chung chung, thiếu Điều 601 (nguồn nguy hiểm cao độ) và Điều 156 khoản 1 (định nghĩa bất khả kháng).
- Đã sửa:
  - Evidence gold: Điều 601 khoản 1, khoản 2, khoản 3 điểm b (trang 149–150); Điều 156 khoản 1 (trang 44–45); Điều 597 (trang 148, trách nhiệm của pháp nhân do người của mình gây ra). Tổng 5 evidence.
  - Bỏ Điều 584 khỏi evidence.
  - Đáp án dứt khoát: "Không. Hợp tác xã không phải bồi thường 180 triệu đồng cho ông Tư." Lập luận: xe tải là nguồn nguy hiểm cao độ; chủ sở hữu phải bồi thường cả khi không có lỗi, trừ bất khả kháng/tình thế cấp thiết; mưa kỷ lục + sạt lở bất thường không cảnh báo trước là bất khả kháng theo Điều 156 khoản 1; việc tài xế đánh lái để tránh không làm mất tính bất khả kháng.
  - Thêm key_fact về Điều 601 khoản 1, Điều 601 khoản 2/3, Điều 156 khoản 1 và kết luận bất khả kháng.
- Lưu ý trùng Điều: Điều 601 cũng xuất hiện trong w2-par-016 (xe máy trượt bánh sau mưa) — khác tình huống (xe tải, sạt lở, thiệt hại tài sản), đã kiểm tra, không trùng câu hỏi.

### 2.6. e1-008 — đáp án dứt khoát

- Đã sửa câu mở và kết luận thành "Không. ... giao dịch không vô hiệu theo Điều 59 khoản 1."
- Nêu rõ hai điều kiện của ngoại lệ đã thỏa mãn: (i) vì lợi ích của người được giám hộ (lấy tiền chữa bệnh, lo cho cháu ăn học, giá cao hơn thị trường 150 triệu); (ii) có sự đồng ý của người giám sát việc giám hộ (bà Nội, văn bản có công chứng).
- Thêm key_fact thứ tư: "Hai điều kiện của ngoại lệ đã được thỏa mãn...". Evidence vẫn chỉ 1 quote Điều 59 khoản 1, chứa cả quy tắc chung và mệnh đề ngoại lệ trong cùng câu.

### 2.7. e2-001 — counter_note: viết lại và giữ, không drop

- **Đã kiểm lại lập luận trùng của R4**: đúng. `civ-ev-040` và `v2-para-022` (bản không dấu của cùng câu) đều là tình huống "sau ly hôn, nhà là tài sản riêng của chồng, vợ không có chỗ ở khác, hỏi có được lưu cư không", cùng Điều 63, cùng đáp án 06 tháng. Draft cũ của e2-001 chỉ thêm mốc bản án 10/03/2025 và phép tính 10/09/2025 — đúng là gần trùng.
- **Nhưng R4 tự đề xuất một nhánh thay thế**: "trừ trường hợp các bên có thỏa thuận khác". Tôi đã viết lại e2-001 đúng theo nhánh này:
  - Tình huống: trước khi ly hôn, vợ chồng lập văn bản thỏa thuận người vợ được ở thêm 12 tháng kể từ ngày bản án ly hôn có hiệu lực (10/03/2025).
  - Câu hỏi: người vợ được ở đến khi nào, có bị giới hạn 06 tháng không.
  - Đáp án: được ở đến 10/03/2026 theo thỏa thuận; 06 tháng chỉ là mốc mặc định khi không có thỏa thuận khác.
  - Evidence: Điều 63 (quote chứa cả mệnh đề "trừ trường hợp các bên có thỏa thuận khác") + Điều 57 khoản 1 (quan hệ hôn nhân chấm dứt từ ngày bản án ly hôn có hiệu lực) để tính mốc.
- **Vì sao không trùng**: hai item everyday không có thỏa thuận và đáp án là 06 tháng; item này hỏi hiệu lực của thỏa thuận khác và đáp án là 12 tháng. Đây là một ngoại lệ thật trong chính Điều 63, không phải paraphrase của tình huống cũ. Độ tương đồng 4-gram với civ-ev-040 chỉ 0,0186; với v2-para-022 là 0,0 (bản không dấu).
- **Nếu điều phối viên vẫn muốn drop**: chỉ cần xóa e2-001 khỏi file final và thêm bản ghi vào `F4_dropped.json`; không item nào khác phụ thuộc. Khi đó bộ còn 15 item, vẫn đủ theo yêu cầu "15 item là đủ".

### 2.8. e2-003 — thêm evidence Điều 88

- Thêm evidence: `core_52-2014-QH13_luat-hon-nhan-va-gia-dinh.pdf`, law_id `52/2014/QH13`, article_id `88`, clause `1`, trang 27, quote "Con sinh ra trong thời kỳ hôn nhân hoặc do người vợ có thai trong thời kỳ hôn nhân là con chung của vợ chồng."
- Giữ nguyên Điều 89 khoản 1, Điều 93 khoản 1, Điều 93 khoản 3. Chuỗi lập luận nay được evidence chống đỡ đầy đủ: 88.1 → 89.1 → 93.1/93.3.

### 2.9. e2-005 — sửa tuổi

- Sinh 15/08/2001; tại 2025-06-01 là 23 tuổi 9 tháng, chưa tròn 24.
- Đã sửa: "Nay tôi 24 tuổi" → "Nay tôi 23 tuổi"; đáp án "đến năm 2025 chị đã 24 tuổi" → "hiện nay chị đã 23 tuổi, đã trưởng thành".
- Cách viết "hiện nay" được chọn thay vì "đến năm 2025" để tránh cách hiểu "trong năm 2025, lúc tròn 24 tuổi" — vì tại `question_date` chị chưa tròn 24.
- Thêm key_fact: "Tại thời điểm 01/6/2025 người vợ 23 tuổi, đủ tuổi kết hôn, hai bên tự nguyện chung sống".
- Giữ ngày sinh 15/08/2001 để bảo toàn dữ kiện 17 tuổi khi kết hôn năm 2018.

### 2.10. e2-008 — chỉ sửa notes

- Đã thay câu notes sai bằng nội dung R4 yêu cầu: Điều 11 khoản 2 điểm d NQ 326 chưa dùng làm `exception_article`, nhưng điểm d này đã xuất hiện trong w2-par-001 p2 (yêu cầu hủy kết hôn trái pháp luật); tình huống cấp dưỡng của item này khác nên không trùng.
- Không đổi question/answer/evidence/key_facts.

## 3. Kết quả các script check bắt buộc

Checker: `questions/v3_work/final/_f4_check.py`, chạy bằng:

```
PYTHONIOENCODING=utf-8 python questions/v3_work/final/_f4_check.py --target questions/v3_work/final/E_exception_final.json
```

Output đầy đủ lưu tại `questions/v3_work/final/_f4_check_output.txt`.

### 3.1. Quote khớp fulltext nguyên văn (NFC + whitespace-insensitive)

```
ITEMS 16
QUOTES 36 MISMATCH 0 PAGEBAD 0 SPAN 0 ART_MISSING 0
```

- 36 quote (E1: 18, E2: 18).
- Chuẩn hoá: Unicode NFC; thay `Ð/ð` → `Đ/đ`; gộp mọi khoảng trắng.
- **0 mismatch**: mọi quote đều là chuỗi con của fulltext đã chuẩn hoá.
- **0 PAGEBAD**: quote tìm thấy trên ít nhất một trang trong `[start_page, end_page]` đã khai; khoảng trang khai nằm trong khoảng trang của Điều theo `article_index`.
- **0 SPAN**: không quote nào bị mốc `=====PAGE N=====` chèn giữa làm mất tính liên tục (e1-006 là mảnh câu sau dấu chấm phẩy nhưng nằm trọn trên trang 48, không bị chèn giữa trong đoạn quote).
- **0 ART_MISSING**: mọi `article_id` có trong `article_index`.

Ghi chú e1-006: quote Điều 167 bắt đầu bằng "trường hợp hợp đồng này là hợp đồng có đền bù..." — đây là mệnh đề sau dấu chấm phẩy, do mốc `=====PAGE 48=====` chèn giữa câu của Điều 167 trong fulltext. Quote vẫn nguyên văn, chứa đúng mệnh đề ngoại lệ; theo tiền lệ W2, chấp nhận.

### 3.2. Schema

```
PYTHONIOENCODING=utf-8 python tools/schema.py questions/v3_work/final/E_exception_final.json --no-split --no-refs
SCHEMA_RC 0
16 questions, 0 errors
```

- `--no-split` vì file final **không có** trường `split` — theo đúng quy ước của `W2_exception_final.json` (pipeline sẽ gán split sau). Nếu chạy không có `--no-split`, schema sẽ báo thiếu `split`; đây là lựa chọn format có chủ ý, không phải lỗi nội dung.
- `--no-refs` chỉ tắt kiểm tra `paraphrase_of` (file không có item paraphrase); không ảnh hưởng kiểm tra trường bắt buộc.

### 3.3. Trùng ID / gold pair / tình huống

```
DUP_IDS_WITH_MASTER_W2_F2 [] DUP_SELF []
GOLD_PAIR_COLLISIONS NONE
EVIDENCE_ARTICLE_ALSO_IN_EXCEPTION_ELSEWHERE {}
```

- Không ID nào trùng với `questions/eval_v2/master.json` (1.550 item), `W2_exception_final.json` (22 item) hay `F2_dropped.json` (5 item); không ID nào lặp trong file final. Đã kiểm thêm: không trùng với bất kỳ item nào trong 13 file JSON của `final/`.
- 16 cặp gold `exception_article`:
  - `91/2015/QH13`: 321, 411, 126, 458, 254, 167, 601, 59
  - `52/2014/QH13`: 63, 39, 93
  - `126/2014/NĐ-CP`: 36
  - `52/2010/QH12`: 24
  - `60/2014/QH13`: 7
  - `326/2016/UBTVQH14`: 11
- **Không cặp nào trùng** với 30 câu `question_type = exception` trong master hoặc 21 câu có `exception_article` trong W2.
- Không cặp evidence `(law_id, article_id)` nào của final trùng với gold/evidence pair của một câu exception khác.
- Các trường hợp **cùng Điều nhưng khác issue** (đã kiểm thủ công, không phải trùng):
  - e2-002 dùng Điều 39 khoản 1/4 — civ-cmp-007/v2-para-028 là câu compare về hình thức và thời điểm hiệu lực của việc chia tài sản chung; khác issue (quyền của người thứ ba ngay tình theo khoản 4).
  - e2-008 dùng Điều 11 khoản 2 điểm d NQ 326 — w2-par-001 p2 dùng cùng điểm cho yêu cầu hủy kết hôn trái pháp luật; khác tình huống (cấp dưỡng).
  - e1-007 dùng Điều 601 — w2-par-016 dùng Điều 601 cho xe máy trượt bánh sau mưa; khác tình huống (xe tải, sạt lở, thiệt hại tài sản) và khác câu hỏi.
- Không trùng tình huống với ALQAC Dân sự – Gia đình: xem 3.5.

### 3.4. Hiệu lực văn bản tại 2025-06-01

```
LAW 126/2014/NĐ-CP eff 2015-02-15 exp - IN_FORCE True status in_force
LAW 326/2016/UBTVQH14 eff 2017-01-01 exp - IN_FORCE True status in_force
LAW 52/2010/QH12 eff 2011-01-01 exp - IN_FORCE True status in_force
LAW 52/2014/QH13 eff 2015-01-01 exp - IN_FORCE True status in_force
LAW 60/2014/QH13 eff 2016-01-01 exp 2027-02-28 IN_FORCE True status in_force
LAW 91/2015/QH13 eff 2017-01-01 exp - IN_FORCE True status in_force
```

- Cả 6 `law_id` có trong `corpus/manifest.csv` và đều đang hiệu lực tại 2025-06-01.
- **Không item nào có `distractor_evidence`**. "Distractor" trong 16 câu là lập luận sai của bên đối lập đặt trong đề (ví dụ: "luật chỉ cho lưu cư tối đa 06 tháng", "giao dịch đương nhiên vô hiệu"), không phải một văn bản hết hiệu lực. Vì vậy kiểm tra hiệu lực của văn bản distractor là **không áp dụng**.

### 3.5. Tương đồng 4-gram và kiểm trùng tình huống

- Corpus so sánh: 1.577 item (master 1.550 + W2 22 + F2 dropped 5; một số item W2 cũng nằm trong master nên được tính ở cả hai nguồn — không ảnh hưởng kết luận).
- Metric: Jaccard trên tập word 4-gram (lowercase, Unicode NFC). Đây **không phải cùng công thức R4 dùng**, nên giá trị tuyệt đối thấp hơn nhiều (R4 báo cao nhất 0,32); thứ hạng tương đối và kết luận khớp nhau.
- Kết quả cao nhất:
  - e1-006 vs `alqac_0341`: **0,060** — câu đúng/sai phát biểu nguyên văn Điều 166, không phải câu tình huống.
  - e2-002 vs `civ-cmp-007`: **0,053** — câu compare về hình thức/thời điểm hiệu lực chia tài sản chung; khác issue.
  - e2-005 vs `alqac_0011`: **0,031** — câu đúng/sai về chung sống như vợ chồng không đăng ký; khác issue.
  - e2-001 vs `civ-ev-040`: **0,0186**; vs `v2-para-022`: **0,0** (bản không dấu) — đã kiểm thủ công, khác tình huống/đáp án sau khi viết lại.
  - e1-007 vs `w2-par-016`: **0,008** — cùng Điều 601 nhưng khác tình huống.
- Không có cặp nào gần trùng về tình huống. Các match ALQAC cao nhất đều là câu đúng/sai hoặc câu hỏi thủ tục, không phải câu tình huống ngoại lệ.
- Kiểm thủ công bổ sung: đọc lại question của các item top-match (`alqac_0341`, `alqac_0342`, `alqac_0011`, `civ-cmp-007`, `civ-ev-040`, `v2-para-022`, `w2-par-001`, `w2-par-016`) và so với 16 câu final — không câu nào cùng tình huống + cùng đáp án + cùng issue.

### 3.6. Kiểm lại bẫy ngoại lệ (đọc fulltext lần cuối)

Đã đọc lại fulltext của: BLDS 2015 Điều 320/321, 126, 458, 254, 166/167, 601, 156, 597, 59; Luật HNGĐ 2014 Điều 63, 57, 39, 88, 89, 93; Nghị định 126/2014/NĐ-CP Điều 36; NQ 326/2016/UBTVQH14 Điều 37 và Điều 11. Kết luận từng item:

| ID | Quy tắc chung (bẫy nếu chỉ đọc điều này) | Ngoại lệ quyết định đáp án |
|---|---|---|
| e1-001 | Điều 320 khoản 8: không được bán tài sản thế chấp | Điều 321 khoản 4: hàng hóa luân chuyển được bán |
| e1-002 | Điều 410 khoản 1: hoãn giao hàng khi bên mua mất khả năng thanh toán | Điều 411 khoản 1: bên bán phải giao hàng nếu có bảo lãnh/đặt cọc |
| e1-003 | Điều 126 khoản 1: nhầm lẫn thì có quyền yêu cầu tuyên vô hiệu | Điều 126 khoản 2: mục đích đã đạt hoặc khắc phục ngay |
| e1-004 | Điều 458 khoản 1: tặng cho động sản có hiệu lực khi nhận tài sản | Điều 458 khoản 2: động sản phải đăng ký thì hiệu lực từ khi đăng ký |
| e1-005 | Điều 254 khoản 1: lối đi qua có đền bù | Điều 254 khoản 3: chia bất động sản thành nhiều phần, lối đi không đền bù |
| e1-006 | Điều 166 khoản 1: chủ sở hữu có quyền đòi lại tài sản | Điều 167: hợp đồng có đền bù + ngay tình + nhận bằng tiền/không phải đăng ký → không đòi lại |
| e1-007 | Điều 601 khoản 2: chủ nguồn nguy hiểm cao độ bồi thường cả khi không lỗi | Điều 601 khoản 3 điểm b + Điều 156 khoản 1: bất khả kháng |
| e1-008 | Điều 59 khoản 1: giao dịch giám hộ với người được giám hộ đều vô hiệu | Chính khoản 1: vì lợi ích người được giám hộ + đồng ý của người giám sát |
| e2-001 | Điều 63: lưu cư 06 tháng | Chính Điều 63: "trừ trường hợp các bên có thỏa thuận khác" → 12 tháng |
| e2-002 | Điều 39 khoản 1: chia tài sản chung phải bằng văn bản | Điều 39 khoản 4: bảo vệ người thứ ba ngay tình |
| e2-003 | Điều 88 khoản 1: con sinh trong thời kỳ hôn nhân là con chung | Điều 93 khoản 3: người cho tinh trùng không phát sinh quan hệ cha con |
| e2-004 | Điều 25 khoản 1: đăng ký tài sản kinh doanh | Chính khoản 1: thỏa thuận trước khi kinh doanh + bên thứ ba đã biết |
| e2-005 | Điều 36 khoản 1 điểm b NĐ 126: phải tuân theo điều kiện kết hôn Việt Nam tại thời điểm kết hôn | Chính điểm b: hậu quả đã khắc phục hoặc có lợi cho phụ nữ/trẻ em |
| e2-006 | Điều 24 khoản 4 Luật Nuôi con nuôi: cha mẹ nuôi quản lý tài sản riêng của con nuôi | Chính khoản 4: cha mẹ nuôi có thể thỏa thuận khác về quản lý/thu hoa lợi |
| e2-007 | Điều 7 khoản 1 điểm d Luật Hộ tịch: thẩm quyền đăng ký kết hôn | Điều 7 khoản 2: ủy ban xã nơi cư trú của một bên |
| e2-008 | Điều 37 khoản 1 NQ 326: người yêu cầu chịu lệ phí sơ thẩm | Điều 11 khoản 2 điểm d NQ 326: tổ chức yêu cầu cấp dưỡng không phải nộp/chịu lệ phí |

Tất cả 16 item vẫn là bẫy ngoại lệ thật: nếu chỉ áp quy tắc chung sẽ ra đáp án sai, phải đọc đúng ngoại lệ mới ra đáp án đúng.

## 4. Điểm chưa chắc chắn / quyết định cần biết

1. **`review_note` → `counter_note` (deviation có chủ ý).** Task yêu cầu mỗi item có `review_note`, nhưng `tools/schema.py` **không cho phép** trường này: `validate_question` chỉ chấp nhận các trường trong `REQUIRED`/`OPTIONAL`, và `review_note` không nằm trong danh sách; `counter_note` thì có trong `OPTIONAL`. Nếu thêm `review_note`, bước "chạy schema.py → 0 lỗi" sẽ fail. Vì vậy tôi dùng `counter_note` với đúng nội dung mà `review_note` lẽ ra phải có (`R4 accept` / `R4 fix đã áp` / `counter_note: ...`). Nếu coordinator muốn tên trường khác, cần sửa `schema.py` trước.
2. **e2-001 giữ hay drop.** Tôi giữ vì R4 tự gợi ý nhánh thay thế và nhánh đó không trùng; nhưng đây là quyết định có thể tranh luận. Nếu ưu tiên an toàn tuyệt đối về trùng lặp, drop e2-001 và bộ còn 15 item (vẫn đủ). `F4_dropped.json` hiện là `[]`.
3. **e1-005 phương án b.** Phương án a của R4 không khả thi về logic (Tâm hết bị vây bọc); nếu coordinator muốn dùng a thì phải viết lại toàn bộ tình huống, không chỉ đổi thứ tự.
4. **e1-003 thêm dữ kiện.** Việc thêm "96 m2 đủ quy hoạch + đã được cấp phép xây dựng" làm ngoại lệ rõ hơn nhưng cũng làm câu dễ hơn (dữ kiện dẫn thẳng tới kết luận). Đây là đúng `proposed_fix` của R4; nếu muốn giữ độ khó, có thể chỉ giữ một trong hai dữ kiện.
5. **e1-004 tiền đề đăng ký xe.** Đáp án chỉ suy ra được từ corpus vì tiền đề "ô tô phải đăng ký quyền sở hữu" đã được đưa vào đề như dữ kiện. Đây là cách R4 đề xuất; không có văn bản đăng ký xe trong corpus.
6. **e1-007 dùng Điều 601, không dùng Điều 584.** Điều 601 chính xác hơn cho nguồn nguy hiểm cao độ; Điều 597 được thêm để giải thích trách nhiệm của hợp tác xã với hành vi của tài xế. Cùng Điều 601 với w2-par-016 nhưng khác tình huống.
7. **e1-006 quote mảnh câu.** Quote bắt đầu sau dấu chấm phẩy do mốc trang; R4 đã chấp nhận và W2 có tiền lệ. Nếu nhóm muốn quote trọn câu, phải tách thành hai evidence (trang 47 + trang 48) và kiểm lại.
8. **e2-005 tuổi.** "Hiện nay chị đã 23 tuổi" là cách viết chính xác tại 2025-06-01; nếu coordinator muốn nêu rõ "sang tháng 8/2025 tròn 24" thì thêm vào đề, nhưng không cần cho kết luận pháp lý.
9. **`date_rationale` không nhất quán.** E1 không có; E2 có dòng "Mốc chung của bộ đánh giá (2025-06-01)." Tôi giữ nguyên theo từng draft (surgical changes). Schema không bắt buộc; nếu muốn thống nhất, hoặc bỏ ở E2 hoặc thêm cho E1.
10. **`inspiration_url` không có ở cả 16 item.** Trường optional; W2 final có. Không chặn merge.
11. **`split` không có.** Theo W2 convention; pipeline gán sau. Schema phải chạy với `--no-split`.
12. **`review_status = "pending"`.** Theo W2; không tự nâng lên `ai_verified`/`human_verified`.
13. **Metric 4-gram khác R4.** Giá trị tuyệt đối không so sánh trực tiếp được với báo cáo R4 (R4 cao nhất 0,32; checker này cao nhất 0,060). Kết luận "không trùng" dựa trên kiểm thủ công tình huống, không chỉ ngưỡng số.
14. **`F4_dropped.json` rỗng.** Đúng format `F2_dropped.json` (list object), nhưng không có phần tử nào. Nếu coordinator cần ít nhất một bản ghi cho e2-001, xem mục 4.2.

## 5. File và lệnh

- `questions/v3_work/final/E_exception_final.json` — 16 item, list, `ensure_ascii=False`, `indent=2`.
- `questions/v3_work/final/F4_dropped.json` — `[]`.
- `questions/v3_work/final/F4-summary.md` — file này.
- `questions/v3_work/final/_f4_check.py` — checker (quote/page/index/ID/gold pair/manifest/4-gram/schema).
- `questions/v3_work/final/_f4_check_output.txt` — output đầy đủ của lần chạy cuối.

Lệnh đã chạy:

```
PYTHONIOENCODING=utf-8 python questions/v3_work/final/_f4_check.py --target questions/v3_work/final/E_exception_final.json
PYTHONIOENCODING=utf-8 python tools/schema.py questions/v3_work/final/E_exception_final.json --no-split --no-refs
```

Không sửa file nào ngoài `questions/v3_work/final/`.

## 6. Checklist theo yêu cầu

- [x] Đọc RULES.md, draft E1/E2 + summary, R4 review + summary, W2 final, F2 dropped, master.
- [x] 6 accept giữ nguyên.
- [x] 9 fix: 8 áp đúng proposed_fix; e1-005 áp phương án b kèm counter_note.
- [x] e2-001: kiểm lại lập luận trùng, viết lại theo nhánh R4 gợi ý, giữ item, có counter_note.
- [x] Quote: 36/36 khớp nguyên văn sau NFC/whitespace; 0 mismatch; 0 page bad; 0 span; 0 article missing.
- [x] Schema: 16 questions, 0 errors.
- [x] Không trùng ID với master/W2/F2 và giữa các file final.
- [x] Không trùng gold pair `(law_id, article_id)` với exception cũ; không trùng tình huống ALQAC Dân sự – Gia đình.
- [x] Gold còn hiệu lực tại 2025-06-01; không có distractor văn bản nên kiểm tra hết hiệu lực của distractor là N/A.
- [x] Đọc lại fulltext, xác nhận cả 16 item vẫn là bẫy ngoại lệ thật.
- [x] Chỉ ghi trong `questions/v3_work/final/`.
- [x] Lưu file final sau khi hoàn tất; file luôn ở trạng thái dùng được.
