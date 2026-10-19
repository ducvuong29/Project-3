# V4 — Báo cáo kiểm độc lập bộ câu ngoại lệ

- **Vai trò:** V4, verifier độc lập (không phải E1/E2, R4 hay F4). Không sửa file final; chỉ ghi báo cáo.
- **File kiểm:** `F:\RAG\work\questions\v3_work\final\E_exception_final.json`
- **Phạm vi:** 16 câu `e1-001` … `e2-008` (8 câu BLDS 2015 + 8 câu HNGĐ/NĐ 126/Nuôi con nuôi/Hộ tịch/NQ 326).
- **Ngày kiểm:** 2026-10-19.
- **Script tạm (trong `reviews/`):** `_v4_check.py` (quote/trang), `_v4_dup.py` (trùng lặp), `_v4_dump.txt`, `_v4_articles.txt`, `_v4_related.txt`.

## 1. Kết quả script quote/trang

Đã kiểm **100% quote** (evidence; file này không có `distractor_evidence`) với fulltext cache `data/fulltext_cache/<file>.txt`, sau chuẩn hóa NFC + `Ð/ð → Đ/đ` + gộp khoảng trắng; kiểm thêm:
- quote là substring của toàn văn;
- quote xuất hiện trên trang nằm trong `[start_page, end_page]` đã khai (có fallback ghép 2 trang khi mốc `=====PAGE=====` rơi giữa quote);
- `start_page/end_page` nằm trong khoảng trang của Điều theo `data/article_index/<file>.json`;
- quote nằm trong đúng segment của Điều (từ heading `Điều N.` đến heading `Điều N+1.`).

| Chỉ số | Kết quả |
|---|---|
| Số item | 16 |
| Tổng số quote | **36** |
| Quote mismatch | **0** |
| Quote không nằm trong khoảng trang đã khai | **0** |
| Khoảng trang khai báo nằm ngoài khoảng trang của Điều | **0** |
| Quote không nằm trong segment của Điều | **0** |
| Article không có trong article_index | **0** |
| File fulltext/index thiếu | **0** |

Số quote theo item: e1-001 2, e1-002 2, e1-003 2, e1-004 2, e1-005 2, e1-006 2, e1-007 5, e1-008 1, e2-001 2, e2-002 2, e2-003 4, e2-004 1, e2-005 2, e2-006 1, e2-007 2, e2-008 4 — tất cả `bad = 0`.

## 2. Bảng 16 câu

| ID | Verdict | Lý do ngắn |
|---|---|---|
| e1-001 | **PASS** | Bẫy thật: Điều 320 khoản 8 cấm bán tài sản thế chấp, nhưng Điều 321 khoản 4 cho phép bán hàng hóa luân chuyển; kho phân bón nhập xuất liên tục thuộc ngoại lệ; ngân hàng chỉ có quyền trên tiền bán 600 triệu. Suy ra chắc chắn từ text kho. |
| e1-002 | **PASS** | Bẫy thật: Điều 410 khoản 1 cấm hoãn với lý do bên kia chưa thực hiện, nhưng Điều 411 khoản 1 cho bên thực hiện trước hoãn khi khả năng bên kia giảm sút nghiêm trọng; B ngừng sản xuất, máy bị niêm phong, thừa nhận mất khả năng thanh toán. |
| e1-003 | **PASS** | Bẫy thật: Điều 126 khoản 1 cho quyền yêu cầu tuyên vô hiệu do nhầm lẫn, nhưng khoản 2 loại trừ khi mục đích đã đạt được hoặc khắc phục ngay được; 96 m² vẫn đủ quy hoạch, đã có giấy phép xây dựng, ông Hưng đề nghị hoàn 168 triệu. Số liệu 100 m² × 42 triệu = 4,2 tỷ; 4 m² × 42 = 168 triệu — khớp. |
| e1-004 | **PASS** | Bẫy thật: Điều 458 khoản 1 nói tặng cho động sản có hiệu lực khi nhận tài sản, nhưng khoản 2 yêu cầu đăng ký với động sản phải đăng ký quyền sở hữu; xe chưa sang tên trước khi ông Quang mất nên vẫn là di sản. Tiền đề “ô tô phải đăng ký quyền sở hữu” đã nêu rõ trong đề (cần vì corpus không có văn bản về đăng ký xe). |
| e1-005 | **PASS** | Bẫy thật: Điều 254 khoản 1 buộc đền bù, nhưng khoản 3 ngoại lệ khi bất động sản được chia thành nhiều phần cho các chủ sở hữu khác nhau — dành lối đi cần thiết cho người phía trong **không đền bù**. Đề đúng facts: chia thừa kế 900 m² thành 3 thửa, ông Tâm ở trong cùng bị vây bọc. |
| e1-006 | **PASS** | Bẫy thật: Điều 166 khoản 1 cho chủ sở hữu quyền đòi lại, nhưng Điều 167 bảo vệ người chiếm hữu ngay tình mua qua hợp đồng có đền bù, trừ khi bị lấy cắp/mất/chiếm hữu ngoài ý chí; máy ảnh không đăng ký, anh Khoa mua ngay tình có trả tiền, anh Nam tự giao máy cho ông Dũng. Quote Điều 167 là mảnh câu sau dấu chấm phẩy nhưng nguyên văn. |
| e1-007 | **PASS** | Bẫy thật: Điều 601 khoản 2 buộc chủ sở hữu nguồn nguy hiểm cao độ bồi thường cả khi không có lỗi, nhưng khoản 3 điểm b loại trừ bất khả kháng/tình thế cấp thiết; mưa kỷ lục, sạt lở bất thường không cảnh báo trước, xe và tài sản của hợp tác xã cũng hư hỏng nặng. Kết luận không phải bồi thường có căn cứ. |
| e1-008 | **PASS** | Bẫy thật: Điều 59 khoản 1 coi giao dịch giữa người giám hộ và người được giám hộ liên quan tài sản là vô hiệu, nhưng ngoại lệ ngay trong câu: vì lợi ích của người được giám hộ **và** có sự đồng ý của người giám sát; mua giá cao hơn thị trường 150 triệu để chữa bệnh, bà Nội đồng ý bằng văn bản có công chứng. |
| e2-001 | **PASS** | Bẫy thật: Điều 63 quy định mốc lưu cư 6 tháng, nhưng “trừ trường hợp các bên có thỏa thuận khác”; thỏa thuận trước khi ly hôn cho lưu cư 12 tháng, bản án có hiệu lực 10/03/2025 nên hạn là 10/03/2026. Tính ngày đúng. Đây là biến thể có thỏa thuận của civ-ev-040/v2-para-022 (hai item không có thỏa thuận, đáp án 6 tháng) — khác nhánh pháp lý và khác đáp án; xem lưu ý 4. |
| e2-002 | **PASS** | Bẫy thật: quy tắc chung về chia tài sản chung trong thời kỳ hôn nhân có thể khiến tưởng quyền của ngân hàng bị ảnh hưởng, nhưng Điều 39 khoản 4 giữ nguyên quyền, nghĩa vụ với người thứ ba phát sinh trước thời điểm chia có hiệu lực; thế chấp 20/06/2024 trước mốc 01/10/2024. Thỏa thuận nội bộ vợ chồng không phải thỏa thuận với ngân hàng. |
| e2-003 | **PASS** | Bẫy thật: Điều 88/89 có thể khiến người cho tinh trùng tưởng có quyền yêu cầu xác định cha, nhưng Điều 93 khoản 3 loại trừ quan hệ cha, mẹ và con giữa người cho tinh trùng với con sinh ra bằng kỹ thuật hỗ trợ sinh sản; ADN trùng khớp không làm thay đổi. Đủ evidence cho bước xác định con chung (Điều 88 khoản 1). |
| e2-004 | **PASS** | Bẫy thật: Điều 25 khoản 1 quy định vợ, chồng kinh doanh chung là người đại diện hợp pháp của nhau, nhưng ngoại lệ “trừ trường hợp trước khi tham gia quan hệ kinh doanh, vợ chồng có thỏa thuận khác”; văn bản 05/02/2024 chỉ anh M đại diện, Công ty V đã biết khi ký. |
| e2-005 | **PASS** | Bẫy thật: Điều 36 khoản 1 điểm b NĐ 126/2014 yêu cầu tuân theo điều kiện kết hôn Việt Nam tại thời điểm kết hôn, nhưng ngoại lệ ngay sau đó: hậu quả đã khắc phục hoặc việc công nhận có lợi cho phụ nữ và trẻ em thì vẫn được công nhận. Vợ sinh 15/08/2001, tháng 9/2018 mới 17 tuổi; đến 01/06/2025 đã 23 tuổi, có con chung — phải xét ngoại lệ, không được từ chối máy móc. Đáp án hơi dè dặt (xem lưu ý 5). |
| e2-006 | **PASS** | Bẫy thật: Điều 24 khoản 4 Luật Nuôi con nuôi 2010 chấm dứt quyền quản lý, định đoạt tài sản riêng của cha mẹ đẻ, nhưng ngoại lệ “trừ trường hợp giữa cha mẹ đẻ và cha mẹ nuôi có thỏa thuận khác”; văn bản có xác nhận UBND xã về việc mẹ đẻ tiếp tục quản lý đất và thu hoa lợi. Đáp án giới hạn đúng phạm vi thỏa thuận, không mở quyền định đoạt. |
| e2-007 | **PASS** | Bẫy thật: Điều 7 khoản 2 Luật Hộ tịch 2014 giao UBND cấp huyện đăng ký hộ tịch có yếu tố nước ngoài, nhưng loại trừ điểm d khoản 1: kết hôn của công dân Việt Nam thường trú ở khu vực biên giới với công dân nước láng giềng thường trú ở khu vực biên giới thuộc UBND cấp xã. Đúng facts xã A/huyện L. |
| e2-008 | **PASS** | Bẫy thật: Điều 37 khoản 1 NQ 326 buộc người yêu cầu việc dân sự chịu lệ phí sơ thẩm, nhưng Điều 11 khoản 2 điểm d miễn tạm ứng và lệ phí cho cơ quan, tổ chức, cá nhân có thẩm quyền yêu cầu buộc cấp dưỡng theo khoản 2 Điều 119 HNGĐ; Hội LHPN là tổ chức có thẩm quyền theo điểm d khoản 2 Điều 119. |

**Tổng: 16/16 PASS.**

## 3. Định dạng / schema

- `python tools/schema.py questions/v3_work/final/E_exception_final.json --no-split --no-refs` → **16 questions, 0 errors** (RC=0).
- Chạy mặc định (không cờ) → **16 errors, tất cả là `missing field 'split'`**. Đây không phải lỗi riêng của bộ E: `W2_exception_final.json` cũng có **22/22 item thiếu `split`**; đây là quy ước của batch chờ merge (điều phối viên gán `split` khi nối vào master). Không coi là lỗi item.
- Đủ các trường bắt buộc khác; 16/16 `review_status: pending`; 16/16 `answer_type: free_text`; 16/16 `question_type: exception`; 16/16 có `exception_article` và Điều ngoại lệ có mặt trong `evidence` cùng `law_id`/`article_id`.
- Không có `distractor_evidence` trong bất kỳ item nào; không có item trùng ID; không có `question`/`answer` rỗng.
- `key_facts` 3–6 mục/item.

## 4. Ngày / hiệu lực

`question_date = 2025-06-01` ở 16/16 item. Đối chiếu `corpus/manifest.csv`:

| law_id | effective_date | expiry_date | status | Hiệu lực tại 2025-06-01 |
|---|---|---|---|---|
| 91/2015/QH13 | 2017-01-01 | — | in_force | Có |
| 52/2014/QH13 | 2015-01-01 | — | in_force | Có |
| 126/2014/NĐ-CP | 2015-02-15 | — | in_force | Có |
| 52/2010/QH12 | 2011-01-01 | — | in_force | Có |
| 60/2014/QH13 | 2016-01-01 | 2027-02-28 | in_force | Có |
| 326/2016/UBTVQH14 | 2017-01-01 | — | in_force | Có |

Không có `distractor_evidence` nên không có câu hỏi về văn bản distractor hết hiệu lực. Đối chiếu `file`/`law_id` của toàn bộ evidence với manifest: **0 cặp sai**.

## 5. Trùng lặp

Đã so với `questions/eval_v2/master.json` (**1550** item), `W2_exception_final.json` (**22**), `F2_dropped.json` (**5**) bằng 4-gram Jaccard trên câu hỏi, kiểm ID, cặp `(law_id, article_id)` gold, cặp evidence trùng, và riêng 383 item ALQAC thuộc `dan_su`/`hon_nhan_gia_dinh`.

- **ID:** 16 ID duy nhất, không trùng master/W2/F2 (`dup_self = 0`).
- **Gold pair:** không có cặp `(law_id, article_id)` nào của E trùng `exception_article` của item exception nào trong master/W2.
- **Độ tương đồng câu hỏi:** cao nhất toàn bộ là **0.0599** (e1-006 vs `alqac_0341` — câu đúng/sai nguyên văn Điều 166, không phải tình huống); các mức đáng kể khác: e2-002 vs `civ-cmp-007` 0.0533 (câu so sánh hình thức/hiệu lực chia tài sản, không phải quyền người thứ ba), e2-005 vs `alqac_0011` 0.0309 (đúng/sai về đăng ký kết hôn), e1-004 vs `alqac_0999/1000` 0.0305/0.0302 (rủi ro theo Điều 441, khác Điều 458), e2-001 vs `civ-ev-040` 0.0186, e1-007 vs `w2-par-016` 0.0082.
- **ALQAC dân sự – gia đình:** 383 item; mức cao nhất của từng câu E đều ≤ 0.0305; không có câu nào chép/na ná tình huống.
- **F2_dropped:** 5 item (`w2-exc-011`, `w2-exc-013`, `w2-exc-005`, `w2-par-001#p2`, `w2-par-019#p3`) — tất cả khác vấn đề; tương đồng cao nhất 0.0242 (e1-004 vs `w2-exc-013`, một câu về hiệu lực ly hôn/hàng thừa kế, không liên quan).
- **Cặp evidence dùng chung đã đọc lại:** e1-006 (Điều 166 với `alqac_0341/0342`), e1-007 (Điều 601 với `w2-par-016`; Điều 156 với `alqac_0214/0502`), e2-001 (Điều 63 với `civ-ev-040`/`v2-para-022`/`w3-ver-012`; Điều 57 với `alqac_0367`/`civ-ev-031`), e2-002 (Điều 39 với `civ-cmp-007`/`v2-para-028`), e2-003 (Điều 88 với `alqac_0366/0401`/`civ-ev-037`/`v2-para-020`), e2-008 (Điều 11 với `w2-par-001`; Điều 119 với `w1-un-mt-02`/`w2-par-004`) — tất cả khác tình huống/khác đáp án.
- **e2-001** là trường hợp gần nhất: cùng Điều 63 với `civ-ev-040`/`v2-para-022` (và `w3-ver-012`), nhưng hai item master không có thỏa thuận và đáp án là 6 tháng; e2-001 có thỏa thuận 12 tháng, đáp án 10/03/2026. Khác nhánh ngoại lệ, khác đáp án — không coi là trùng; xem lưu ý 4.

## 6. Kết luận

**16/16 câu PASS.** Điều phối viên có thể nối toàn bộ 16 item PASS vào master (sau khi gán `split` theo quy ước). Không có câu nào phải loại vì quote/trang sai, không có bẫy giả, không có lỗi ngày/tiền/số liệu, không trùng lặp tình huống + Điều gold.

## 7. Các lưu ý còn lại (không đến mức FAIL)

1. **e1-003 dễ hơn sau khi F4 bổ sung dữ kiện** (96 m² vẫn đủ quy hoạch, đã được cấp giấy phép xây dựng). Đây vẫn là bẫy thật (đọc khoản 1 sẽ tưởng được tuyên vô hiệu), nhưng độ khó thấp hơn các câu còn lại.
2. **e1-004 có tiền đề “ô tô phải đăng ký quyền sở hữu” nằm ngay trong đề.** Cần thiết vì corpus không có văn bản về đăng ký xe; đề đã nêu như dữ kiện, không phải kiến thức ngầm. Không làm hỏng bẫy Điều 458 khoản 2.
3. **e1-006 quote Điều 167 là mảnh câu** bắt đầu bằng “trường hợp hợp đồng này là hợp đồng có đền bù…” (nguyên văn, đã kiểm). Quote chỉ chống đỡ nhánh có đền bù — đúng nhánh áp dụng cho facts; nhánh không đền bù trong đáp án lấy từ cùng Điều 167 nhưng không được quote riêng.
4. **e2-001 gần với `civ-ev-040`/`v2-para-022`** (cùng Điều 63, cùng bối cảnh nhà riêng của chồng, vợ khó khăn chỗ ở). Khác biệt quyết định: có văn bản thỏa thuận 12 tháng trước khi ly hôn, nên đáp án là 10/03/2026 thay vì 6 tháng. R4 đã đề nghị đúng nhánh này và F4 đã viết lại; nếu điều phối viên muốn tuyệt đối không có item nào cùng Điều 63 trong master thì đây là item duy nhất cần cân nhắc, nhưng về mặt pháp lý/đáp án thì không trùng.
5. **e2-005 trả lời hơi dè dặt** (“Không thể chỉ căn cứ vào việc vi phạm điều kiện tuổi…”) thay vì kết luận dứt khoát “việc từ chối là không đúng”. Với facts (23 tuổi, tự nguyện, có con) thì ngoại lệ đã thỏa mãn; câu trả lời vẫn đúng hướng và đủ căn cứ, nhưng nếu dùng để chấm tự động có thể cần chấp nhận cách diễn đạt này.
6. **e1-007 là phán đoán nhân quả** (bất khả kháng hay tình thế cấp thiết). Cả hai đều là ngoại lệ tại Điều 601 khoản 3 điểm b, nên kết luận “không phải bồi thường” ổn định; chỉ khác nhau ở nhãn lý do.
7. **`split` thiếu ở 16/16 item**, giống W2 22/22. Schema mặc định báo 16 lỗi `missing field 'split'`; schema có cờ `--no-split` báo 0 lỗi. Cần gán `split` khi merge.
8. **`date_rationale` chỉ có ở 8 câu E2**, không có ở E1; là trường optional, không ảnh hưởng schema.
9. **Không có `inspiration_url`** ở bất kỳ item nào; F4 đã ghi nhận. Không phải trường bắt buộc.
10. **`counter_note` của e1-005 và e2-001 bị lặp tiền tố** (“counter_note: counter_note: …”); lỗi trình bày, không ảnh hưởng nội dung.
11. **Không có `distractor_evidence`** nên phần kiểm distractor hết hiệu lực là N/A; “distractor” trong các câu này là lập luận của bên đối lập dựa trên quy tắc chung, đã được phản bác bằng ngoại lệ.
12. **F4_dropped.json rỗng** — F4 không loại câu nào; 16 câu vào kiểm V4 đúng bằng 16 câu E1/E2 gốc sau sửa.

## 8. Tệp bằng chứng kiểm

- `F:\RAG\work\questions\v3_work\reviews\_v4_check.py` — checker quote/trang/segment.
- `F:\RAG\work\questions\v3_work\reviews\_v4_dup.py` — checker trùng lặp.
- `F:\RAG\work\questions\v3_work\reviews\_v4_dump.txt` — dump đầy đủ 16 item.
- `F:\RAG\work\questions\v3_work\reviews\_v4_articles.txt` — nguyên văn các Điều được dẫn.
- `F:\RAG\work\questions\v3_work\reviews\_v4_related.txt` — chi tiết các item master gần giống.
