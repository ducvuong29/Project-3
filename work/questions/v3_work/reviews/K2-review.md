# K2 - Review `key_facts` của K1 (ALQAC free_text, Dân sự - Gia đình)

Ngày: 2026-10-19. Reviewer: K2.
Phạm vi: `questions/v3_work/final/master_patch_v3d.json` (214 mục), đối chiếu
`questions/eval_v2/master.json` và văn bản điều luật trong `data/fulltext_cache/`.
Không sửa patch, không sửa `master.json`/`dev`/`test`/PRD.

## 0. Kết luận

**Verdict: PASS.**

- 214/214 mục đã tách có cấu trúc đúng, bám sát văn bản điều luật trong kho.
- Không phát hiện lỗi pháp lý, không có nội dung bịa, không thiếu fact cốt lõi của gold,
  không có sai lệch con số/thời hạn/điều kiện.
- **Không có id nào cần sửa trong patch**, nên không có `proposed_fix` bắt buộc.
- 1 mục không tách (`alqac_0541`): K1 loại là đúng. Đây là lỗi dữ liệu của chính câu
  ALQAC (gold mâu thuẫn với Điều 232 BLDS 2015 trong kho), không phải lỗi patch.
  Cần điều phối viên quyết định cách xử lý ở tầng dữ liệu — xem mục 5.
- Các quan sát nhỏ về chất lượng (mục 6) không ảnh hưởng verdict, không bắt buộc sửa.

## 1. Input và phương pháp

Input đã đọc:

- `F:\RAG\work\questions\v3_work\RULES.md`
- `F:\RAG\work\questions\v3_work\final\master_patch_v3d.json` (214 mục)
- `F:\RAG\work\questions\v3_work\final\_k1_skipped.json`
- `F:\RAG\work\reviews\K1-summary.md`
- `F:\RAG\work\questions\eval_v2\master.json`
- `F:\RAG\work\questions\README_eval_v2.md` (định nghĩa SM-12)

Phương pháp:

1. Kiểm tra cấu trúc toàn bộ 214 mục bằng script mới (`_k2_structural2.py`), không dùng
   lại kết quả của phiên K2 trước.
2. Đo tự động toàn bộ 214 mục bằng metric viết lại đúng chiều: **gold-recall** = tỷ lệ
   token của gold answer xuất hiện trong bullets (không phải chiều "bullet chứa gold"
   sai của phiên trước), cùng trigram support, numeric support, citation consistency và
   độ trùng với câu hỏi.
3. Đọc thủ công 100 mục khác nhau (46,7% patch): 31 mục mẫu hệ thống + toàn bộ các mục
   bị cờ tự động (citation khác điều, bullet yếu, gold-recall thấp, nhóm trùng bộ
   bullet, numeric) + 18 mục còn lại. Với mỗi mục: đọc câu hỏi ALQAC + gold, bullets,
   và nguyên văn Điều trong `data/fulltext_cache/`.
4. Đọc kỹ riêng `alqac_0541` và Điều 232 BLDS 2015.

## 2. Kiểm tra cấu trúc (script `_k2_structural2.py`)

Nguồn: `F:\RAG\work\questions\v3_work\reviews\_k2_structural2.txt`.

| Hạng mục | Kết quả |
|---|---|
| Tập mục tiêu (ALQAC, free_text, `dan_su`/`hon_nhan_gia_dinh`) | 215 (Dev 69, Test 146) |
| Patch | 214 (Dev 68, Test 146) |
| Skipped | 1 (`alqac_0541`, Dev) |
| Thiếu so với tập mục tiêu | 1 (`alqac_0541`, đúng như K1 khai báo) |
| Thừa / id lạ | 0 / 0 |
| Mục patch sai điều kiện ALQAC/free_text/domain | 0 |
| Sai shape (`set`/`reason`/`source`) | 0 |
| `key_facts` sai kiểu hoặc ngoài 3-6 bullet | 0 |
| Bullet trùng chính xác trong cùng mục | 0 |
| Bullet gần trùng (containment > 0,6) | 0 |
| Bullet không có dẫn chiếu "Điều" | 0 |
| Tổng số bullet | 743 |

Phân bố số bullet: 3 bullet: 132 mục; 4: 68; 5: 9; 6: 5.

Nguồn luật trong `evidence` của 214 mục: BLDS 2015 (`91/2015/QH13`): 208 mục;
Luật HNGĐ 2014 (`52/2014/QH13`): 6 mục. Cộng với `alqac_0541` (BLDS) thì đúng 209 mục
BLDS + 6 mục HNGĐ = 215 mục tiêu, khớp K1-summary.

Kiểm tra chéo bổ sung:

- 46 văn bản bullet trùng chính xác giữa các mục khác nhau. Đã đối chiếu mẫu: đều là
  các mục hỏi biến thể trên cùng một điều/khoản (ví dụ `alqac_0543`/`alqac_1139` cùng
  Điều 229 khoản 2 điểm b; `alqac_0992`/`alqac_0993` cùng Điều 433 khoản 2;
  `alqac_0999`/`alqac_1000` cùng Điều 441 khoản 2). Không phải lỗi copy-paste.
- 2 nhóm có bộ `key_facts` giống hệt nhau: `alqac_1094`/`1095`/`1096` (Điều 158) và
  `alqac_1097`/`1098`/`1099` (Điều 159). Đã đọc: đây là các câu hỏi biến thể trên cùng
  một điều, bộ bullet chung phủ đủ gold của từng mục; hợp lệ.
- 42 cluster có >1 mục (lớn nhất 9 mục); không ảnh hưởng patch.

## 3. Kiểm tra nội dung tự động

Nguồn: `_k2_support.py` + `_k2_metrics2.json`, `_k2_refined.py` + `_k2_refined.json`.

### 3.1. Gold-recall (đúng chiều: token gold nằm trong bullets)

- Đo theo toàn bộ token: 171/214 mục đạt 1,0. 43 mục < 1,0 chủ yếu do gold dài (nguyên
  cả điều) và bullets lược bớt hư từ.
- Đo theo token nội dung (bỏ stopword): **205/214 mục đạt 1,0**. 9 mục còn lại chỉ thiếu
  hư từ/cụm dẫn nhập, không thiếu fact:
  - `alqac_1404`: thiếu tên nước "Cộng hòa xã hội chủ nghĩa Việt Nam" (bullet rút gọn
    thành "Nhà nước"); không đổi nghĩa.
  - `alqac_1021`: thiếu "kể".
  - `alqac_1385`: thiếu "khó", "khăn" (là tên gọi tình trạng trong câu hỏi; định nghĩa
    tại Điều 23 khoản 1 đã được phủ đủ).
  - `alqac_1397`, `alqac_1413`: thiếu "bao gồm" (cụm dẫn nhập).
  - `alqac_1423`, `alqac_1424`: thiếu "sau đây" (cụm dẫn nhập).
  - `alqac_1425`: thiếu "chịu", "mình", "xác lập", "sau đây" — đây là các token của
    mệnh đề dẫn trong câu hỏi; bullets đã liệt kê đủ 3 căn cứ trả lời.
  - `alqac_1411`: thiếu "công nhận", "đủ", "kiện", "sau", "đây" — cụm dẫn nhập
    "được công nhận là pháp nhân khi có đủ các điều kiện sau đây"; bullets đã liệt kê
    đủ 4 điều kiện.
- Kết luận: không mục nào thiếu fact cốt lõi của gold.

### 3.2. Độ khớp nguyên văn và support

- `gold_verbatim` = True: 121/214. Các mục False là do bullets tách nhỏ gold và thêm
  hậu tố dẫn chiếu "(Điều ...)", không phải sai nội dung.
- Trigram support của bullets so với điều được dẫn: 17 mục đạt 0,9+; 86 mục 0,8+;
  97 mục 0,6+; 14 mục < 0,6.
- 25/743 bullet có trigram support so với toàn văn luật < 0,6. Đã đọc thủ công toàn bộ:
  đều là bullet diễn giải/tóm tắt hợp lệ (ví dụ `alqac_1078` b1 "Thời hiệu tính từ các
  mốc quy định tại các điểm a đến đ khoản 1 Điều 132"; `alqac_1413` b0 "Đất đai"), hoặc
  bullet áp dụng tình huống của `alqac_0492` b2. Không có bullet bịa.
- Numeric support: chỉ 1 cờ (`alqac_1082`, "2 người") và là false positive của regex
  ("khoản 2 Người do Tòa án..." bị bắt qua ranh giới khoản). Điều 136 không có "2 người";
  bullet đúng.
- Trích xuất điều luật: 0/214 lỗi.

### 3.3. Dẫn chiếu điều/khoản/điểm

- 24 mục có bullet dẫn "Điều N" khác điều trong `evidence`. Đã đọc thủ công toàn bộ:
  đều là dẫn chiếu chéo hợp lệ trong cùng văn bản (ví dụ Điều 438 dẫn Điều 468;
  Điều 455 dẫn Điều 430-454; Điều 132 dẫn Điều 123/124/125; Điều 18 dẫn Điều 16;
  Điều 20 dẫn Điều 22/23/24). Không có dẫn chiếu sai.
- 40 cờ "khoản/điểm không thấy trong điều evidence" phần lớn là false positive do dẫn
  chiếu chéo sang điều khác. Đọc mẫu: không có lỗi thật.

### 3.4. Trùng với câu hỏi ALQAC

Metric 3-gram cho 91 mục "leak > 0,25", nhưng đây là nhiễu vì câu hỏi ALQAC thường
trích nguyên câu của điều luật. Đã kiểm tra lại bằng độ trùng chuỗi token liên tiếp dài
nhất (`_k2_leak2.txt`): các đoạn trùng dài nhất (ví dụ 38 token ở `alqac_1358` b0,
37 token ở `alqac_1151` b0, 32 token ở `alqac_1150` b0) đều là **nguyên văn điều luật
mà cả câu hỏi và bullet cùng trích**, không phải bullet diễn đạt lại câu hỏi.

Kết luận: không có bullet nào chép/diễn đạt lại câu hỏi ALQAC. K1 tuân thủ yêu cầu
"không chép hoặc diễn đạt lại câu hỏi".

## 4. Mẫu đọc thủ công

### 4.1. Mẫu hệ thống 31 mục

- Phân bố: Test 21 / Dev 10; BLDS 2015: 27; Luật HNGĐ 2014: 4.
- Danh sách: `alqac_0096`, `0305`, `0401`, `0454`, `0455`, `0992`, `0994`, `1002`,
  `1009`, `1013`, `1019`, `1032`, `1033`, `1089`, `1101`, `1110`, `1112`, `1117`,
  `1130`, `1135`, `1141`, `1361`, `1365`, `1376`, `1383`, `1389`, `1400`, `1406`,
  `1415`, `1420`, `1426`.
- Đã đối chiếu từng bullet với nguyên văn điều trong cache. **0 lỗi**.

### 4.2. Đọc bổ sung có chủ đích

- 24 mục citation khác điều: đọc toàn bộ, 0 lỗi.
- 24 mục có bullet yếu (trigram < 0,6 so với toàn luật): đọc toàn bộ, 0 lỗi.
- 6 mục thuộc 2 nhóm trùng bộ bullet (`1094`-`1096`, `1097`-`1099`): 0 lỗi.
- 9 mục gold-recall nội dung < 1,0: đọc toàn bộ, 0 lỗi nội dung.
- 18 mục còn lại gồm các mục ngắn/liên quan (`1085`-`1092`, `1144`, `1149`, `1367`,
  `1378`, `1381`, `1385`, `1397`, `1404`, `1423`, `1425`): 0 lỗi.
- Tổng hợp sau khi trừ trùng lặp: **100 mục khác nhau (46,7% của 214), 0 lỗi thực chất**.

Đặc biệt đã kiểm tra các mục 3 bullet (132 mục): không phát hiện mục nào thiếu điểm cốt
lõi; các bộ 3 bullet thường gồm 1 bullet trả lời trực tiếp + 2 bullet ngữ cảnh/điều
kiện, phù hợp định nghĩa SM-12.

### 4.3. Tỷ lệ lỗi

- Trên mẫu hệ thống 31 mục: 0/31 lỗi thực chất (0%).
- Trên 100 mục đọc thủ công: 0/100 lỗi thực chất (0%).
- Không có mục nào cần K1 làm lại; không cần redo toàn bộ.

## 5. `alqac_0541` — kiểm tra độc lập

### 5.1. Dữ liệu gốc

`master.json`:

- `id`: `alqac_0541`, `split`: dev, `domain`: `dan_su`, `answer_type`: `free_text`.
- Câu hỏi: "Sau bao lâu kể từ ngày người bắt được gia cầm của một người bị thất lạc
  thông báo công khai mà không có người đến nhận thì quyền sở hữu đối với gia cầm thuộc
  về người bắt được gia cầm?"
- Gold: **"1 năm"**.
- Evidence: `core_91-2015-QH13_bo-luat-dan-su.pdf`, `article_id`: "232",
  trang 63-64.

### 5.2. Đối chiếu kho

`data/fulltext_cache/core_91-2015-QH13_bo-luat-dan-su.txt`, Điều 232 khoản 1
("Xác lập quyền sở hữu đối với gia cầm bị thất lạc"):

> "Trường hợp gia cầm của một người bị thất lạc mà người khác bắt được thì người bắt
> được phải thông báo công khai để chủ sở hữu gia cầm biết mà nhận lại. **Sau 01 tháng**,
> kể từ ngày thông báo công khai mà không có người đến nhận thì quyền sở hữu đối với
> gia cầm và hoa lợi do gia cầm sinh ra trong thời gian nuôi giữ thuộc về người bắt
> được gia cầm."

Các mốc "1 năm" trong BLDS 2015 nằm ở điều khác, không áp dụng cho gia cầm:

- Điều 230 khoản 2 (tài sản do người khác đánh rơi, bỏ quên): "Sau 01 năm...".
- Điều 231 khoản 1 (gia súc bị thất lạc): "Sau 06 tháng... hoặc sau 01 năm đối với
  gia súc thả rông theo tập quán...".

### 5.3. Kết luận về `alqac_0541`

- **Mâu thuẫn là thật.** Với câu hỏi về **gia cầm** và evidence Điều 232, đáp án đúng
  theo kho là **01 tháng**, không phải "1 năm".
- Gold "1 năm" khớp khái niệm của Điều 230/231 (tài sản đánh rơi/bỏ quên hoặc gia súc
  thả rông), không khớp Điều 232. Câu ALQAC bị lỗi nội bộ (gold hoặc evidence sai).
- K1 **đúng khi không tách** `key_facts` cho mục này: không thể tách bullet vừa đúng
  luật trong kho vừa khớp gold "1 năm". Việc loại khỏi patch và ghi
  `_k1_skipped.json` là xử lý đúng.

### 5.4. Đề xuất xử lý (cho điều phối viên)

ALQAC là dữ liệu đóng băng — **không sửa câu hỏi/gold trong `master.json`**.

Đề xuất mặc định:

1. Giữ `alqac_0541` ngoài patch và ngoài **tử số/mẫu số của SM-12**; ghi nhận là lỗi
   dữ liệu ALQAC trong ghi chú đánh giá (không phải lỗi K1).
2. Khi báo cáo SM-12, nêu rõ mẫu số của lát cắt này là 214 mục đã tách (208 BLDS 2015
   + 6 Luật HNGĐ 2014), thay vì 215; nếu chỉ tính BLDS 2015 thì mẫu số là 208.
3. Nếu sau này điều phối viên quyết định sửa ở tầng dữ liệu (có phê duyệt riêng), đáp án
   đúng theo Điều 232 khoản 1 là "01 tháng"; khi đó mới tách 3 bullet:
   (a) người bắt được gia cầm thất lạc phải thông báo công khai để chủ sở hữu biết mà
   nhận lại; (b) sau 01 tháng kể từ ngày thông báo công khai mà không có người đến nhận;
   (c) quyền sở hữu gia cầm và hoa lợi do gia cầm sinh ra trong thời gian nuôi giữ thuộc
   về người bắt được. **Không thực hiện bước này trong review hiện tại.**

## 6. Quan sát nhỏ (không chặn, không bắt buộc sửa)

Các điểm dưới đây không phải lỗi pháp lý và không ảnh hưởng PASS; chỉ ghi để nếu có bản
revision sau thì cân nhắc:

- `alqac_1020` b2: "Trừ trường hợp quy định tại Điều 236 của Bộ luật này (Điều 581
  khoản 2)" là một mảnh câu (fragment). Nội dung đúng (ngoại lệ của khoản 2), nhưng nếu
  muốn bullet tự đứng được thì thêm chủ ngữ/mệnh đề.
- `alqac_1401` b3: "Ngoài quyền yêu cầu bác bỏ thông tin làm ảnh hưởng xấu đến danh dự,
  nhân phẩm, uy tín (Điều 34 khoản 5)" cũng là fragment; b0-b2 đã phủ đủ gold nên không
  thiếu fact.
- `alqac_1077` b2: "Điều kiện có hiệu lực của giao dịch dân sự được quy định tại Điều
  117 BLDS 2015 (Điều 122)" — nội dung đúng, nhưng câu này không có nguyên văn trong
  Điều 122; nếu muốn chặt dẫn chiếu thì đổi hậu tố thành "(Điều 117)". Không bắt buộc.
- `alqac_1149` b1/b2 lặp lại ý b0 (tiêu dùng/tiêu hủy là căn cứ chấm dứt quyền sở hữu);
  không sai, chỉ dư.
- `alqac_1085`-`1092` b1 là câu diễn đạt lại phần dẫn nhập của Điều 146 khoản 1 (không
  phải một fact riêng); b2 là một mốc quy đổi lân cận. Chấp nhận được, nhưng nếu muốn
  bullet gọn hơn thì có thể bỏ b1.
- `alqac_0492` b2 áp dụng quy tắc vào tình huống của câu hỏi ("anh Nguyễn Văn C thường
  xuyên chung sống với mẹ tại Tuyên Quang..."). Không vi phạm quy tắc "không chép câu
  hỏi" (đây là bullet áp dụng, không phải câu hỏi), nhưng mang chi tiết riêng của đề;
  nếu muốn key_facts thuần luật thì có thể thay bằng bullet quy tắc chung.

## 7. Hạn chế của review

- Đọc thủ công 100/214 mục (46,7%); 114 mục còn lại dựa trên kiểm tra tự động toàn bộ
  (gold-recall, trigram support, numeric support, citation consistency) và không có cờ
  bất thường nào chưa được xử lý.
- Metric tự động là heuristic; đã hiệu chỉnh các false positive đã biết (numeric
  `alqac_1082`; citation chéo điều; overlap do câu hỏi trích luật).
- Không đánh giá mức độ phù hợp của `key_facts` với prompt/threshold của pipeline
  (ngoài phạm vi review này).

## 8. File sinh ra trong review

Tất cả trong `F:\RAG\work\questions\v3_work\reviews\`:

- `_k2_structural2.py`, `_k2_structural2.txt` — kiểm tra cấu trúc.
- `_k2_support.py`, `_k2_metrics2.json`, `_k2_metrics2.txt` — metric gold-recall/support.
- `_k2_refined.py`, `_k2_refined.json`, `_k2_refined.txt` — token nội dung + bullet yếu.
- `_k2_dump2.py`, `_k2_dump2.txt` — dump 31 mục mẫu hệ thống.
- `_k2_dump3.py`, `_k2_dump3.txt` — dump các mục đọc bổ sung.
- `_k2_leak2.py` (inline), `_k2_leak2.txt` — kiểm tra trùng câu hỏi theo chuỗi liên tiếp.
- `K2-review.md` — báo cáo này.

## 9. Hành động đề nghị

1. Điều phối viên: chấp nhận patch 214 mục (PASS), áp dụng theo quy trình hiện có.
2. Điều phối viên: quyết định cách ghi nhận `alqac_0541` (mục 5.4) — mặc định là loại
   khỏi SM-12 và ghi chú lỗi dữ liệu ALQAC; không sửa ALQAC.
3. Không cần K1 sửa hoặc làm lại mục nào.
