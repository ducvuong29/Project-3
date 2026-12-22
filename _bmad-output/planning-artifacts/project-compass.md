# 🧭 Project Compass: RAG hỏi đáp pháp luật tiếng Việt có nhãn tin cậy

> Đọc lại đầu mỗi tuần và trước mỗi quyết định lớn. Nguồn duy nhất: PRD + addendum (xem cuối trang). Phạm vi sản phẩm **đã đóng băng** từ 16/10/2026: chỉ đổi khi hội đồng chắc chắn hỏi hoặc demo sẽ hỏng.

## 1. Mục tiêu cốt lõi (§1)
- **Phương pháp RAG biết nói ra khi không có căn cứ:** mỗi ý hiển thị kèm Citation giải được, nói rõ phần thiếu và từ chối khi kho không đủ căn cứ, kèm nhãn tin cậy cấp câu trả lời tính từ dữ kiện tất định; Grounding Check chạy ngoại tuyến để đo, không nằm trên đường trả lời (đổi 21/11/2026). Kiểm chứng trên luật Việt Nam, áp dụng được cho kho văn bản quy phạm của một tổ chức.
- **Định vị:** bản mẫu mã nguồn mở, có đo lường, kèm bộ đánh giá công khai. **Không** cạnh tranh về độ phủ hay độ mới dữ liệu với sản phẩm thương mại. App cho người dân là **bản demo**.
- **Người hưởng lợi:** người dân, tổ chức tự xây RAG, người nghiên cứu.

## 2. Luận điểm cần bảo vệ
**Prompt từ chối kèm Citation giải tất định (V6) giúp hệ thống biết từ chối khi kho không có căn cứ, và nhãn cấp câu trả lời chỉ tính từ dữ kiện tất định; kiểm tra căn cứ theo từng ý chạy ngoại tuyến để đo, không nằm trên đường trả lời.** *(Đổi 21/11/2026, sau số liệu Dev của Story 4.4c: bản V5 xóa ý có chi phí đo được và không có lợi ích đo được, nên V5a/V5b giữ làm ablation ghi lại chi phí của việc xóa ý. Thiết kế cũ nằm trong hồ sơ, xem `sprint-change-proposal-2026-11-21.md`.)*

| Bằng chứng | Nguồn |
|---|---|
| Tỷ lệ ý hiển thị không có căn cứ (trên V6), chấm mù theo từng ý; quy tắc quyết định D9 ở mục 8 | SM-1, FR-28 |
| Ablation: độ đầy đủ và từ chối nhầm trước và sau khi xóa ý (V5a so với V5b trên cùng bản nháp), và V6 so với V5b | SM-12, SM-C1, §4 |
| Tỷ lệ từ chối đúng trên bộ 106 câu đã đóng băng (Dev 43 / Test 63; 40 trong lát cắt Dân sự – HNGĐ), kèm khoảng tin cậy, của V6 (và V5a/V5b ablation), so với V3, B0, B-thr và B-prompt; CI ≈ ±9 trên 63 câu Test | SM-2, FR-30 |
| **So sánh định trước (D8, đổi 21/11/2026):** V6 với B-prompt (kiểm tra đồng nhất: hai preset cùng cờ và cùng `config_hash`, giải Citation tất định chạy ở cả hai, nên cặp này không đo được tác dụng của giải Citation; sửa 01/12/2026), V6 với B-thr (từ chối bằng prompt hay bằng điểm rerank cao nhất dưới ngưỡng, không gọi generator), V6 với V5b (chi phí của việc xóa ý), V5b với V5a (chi phí của cổng kiểm tra), chuỗi V0 → V3 → V6 và mỗi mốc với B0. Đây là câu trả lời cho hội đồng khi hỏi "sao không chỉ dùng prompt hay ngưỡng?" và "sao không kiểm tra từng ý?". Bootstrap ghép cặp 95%, Dev để tinh chỉnh, Test một lần; trên Test mỗi cặp có một kiểm định xác nhận, gộp thành họ Holm 8 phép thử (dòng "Kiểm định xác nhận trên Test"). *(Thiết kế cũ, V5b với B-thr/B-prompt làm tiêu đề định trước, giữ trong hồ sơ; đổi sau khi thấy số liệu Dev, trước khi chạy Test lần nào.)* | SM-1, SM-2, SM-C1, SM-11, SM-12; FR-38 |
| Chẩn đoán (không phải so sánh hệ thống): độ đồng thuận giữa nhãn của Grounding Check (từ lần chạy `V6_shadow`) và nhãn người/AI trên mẫu ý đã chấm | FR-28, FR-16 |
| Từ chối nhầm và báo thiếu nhầm | SM-C1, SM-11 |
| So sánh từng cặp giữa 4 mốc báo cáo (B0 closed-book, V0, V3, V6; V5a/V5b là ablation riêng), kèm khoảng tin cậy 95%; V1a, V1b, V2 đã bỏ hẳn (30/10/2026) | SM-9, FR-27, §4 |
| Nghiên cứu tình huống với hệ thống thương mại (B1, hỏi tay, chụp màn hình) | §4 |
| Kiểm tra tính tổng quát trên quy chế đào tạo đại học | §9.2 |

## 3. KHÔNG BAO GIỜ vi phạm
**Sản phẩm**
- Ý không có Citation giải được **không bao giờ được hiển thị**; vế đó chuyển thành Gap Statement (FR-10, FR-14). Quy tắc tất định, không phải quyết định của Grounding Check.
- **Grounding Check không bao giờ xóa ý, gây từ chối hay đổi nội dung hiển thị**; chỉ chạy ngoại tuyến (đánh giá và giám sát mẫu) (D1, D7, FR-16).
- **Không có huy hiệu tin cậy theo từng ý** (mỗi ý chỉ có Citation bấm được). Nhãn ✅/⚠️/❌ chỉ ở cấp câu trả lời và chỉ tính từ dữ kiện tất định, không từ Grounding Check (D3, D4, FR-17).
- Trích dẫn **lấy từ gợi ý của generator và chỉ được giữ khi giải được tất định**: chunk đã truy xuất và còn hiệu lực tại `question_date`; không có bước kiểm tra nào thay trích dẫn (D5, FR-14).
- Không bao giờ khẳng định "luật không quy định". Chỉ được nói "không tìm thấy trong các văn bản đã tra cứu" (FR-17, §10).
- Không có điểm tin cậy dạng % (§10).
- Văn bản không còn hiệu lực (hoặc chưa có hiệu lực) tại `question_date` không được trích như luật hiện hành: SM-6 = 0 (FR-4, FR-37). Tình trạng tính từ ngày hiệu lực, ngày hết hiệu lực và `replaced_by`, không từ cột `role`.
- UI nêu rõ ✅ không có nghĩa là kết luận pháp lý đúng cho trường hợp của người dùng (D4, FR-17).
- Thông tin pháp luật, **không phải tư vấn**. Không rà soát hợp đồng của người dùng (§7).

**Đánh giá**
- Mọi việc tinh chỉnh chỉ làm trên **Dev Set** (FR-29).
- Test Set chạy **1 lần xác nhận** cuối Project 3, **gồm cả retrieval** (không chạy retrieval trên test trước đó). Lần chạy cuối đồ án là **thí nghiệm riêng** trên kho v2 (FR-29).
- **Đã chia lại dev/test theo cụm Điều (v3, 19/10/2026):** `verify_split.py` sạch (0/845 gold Articles rò rỉ). Mọi con số chỉ báo từ bộ `eval_v2` đã chia lại; chạy lại `verify_split.py` sau bất kỳ thay đổi dữ liệu (FR-30).
- Đóng băng ranh giới dev/test và các target bằng git tag trước lần chạy test đầu tiên (FR-29). Đóng băng danh sách câu bằng hash (gồm cả `question_date`) trước lần chạy V5 đầu tiên (FR-30). **Repo git đã có** (init + commit 19/10/2026); bộ câu hỏi hiện đóng băng bằng `questions/eval_v2/FREEZE.sha256` — chạy `python scripts/eval_v2/freeze.py` sau mọi thay đổi dữ liệu (FR-3, OQ15).
- Code eval không được tự viết lại chunking, retrieval hay generation (FR-24).
- **Mỗi câu eval được chấm theo `question_date` của nó** (thiếu thì lấy ngày chạy): tình trạng hiệu lực tính từ ngày, không từ cột `role`; câu hỏi có ngày quá khứ đảo vai trò luật cũ và luật mới (FR-37).
- **Cơ chế chấm (đổi 30/10/2026): AI chấm, Vượng chấm mẫu hiệu chuẩn.** Judge AI (họ model thứ ba, khác generator và khác model kiểm tra căn cứ) chấm mù toàn bộ mẫu ≈400 ý. Vượng chấm mù một mẫu con 50–100 ý (cùng seed) để báo Cohen's kappa người–AI, tách false-pass và false-fail. Con số do AI chấm luôn được ghi là "AI chấm, người hiệu chuẩn trên n ý" và **không bao giờ gọi là chấm tay**. Không còn yêu cầu người chấm thứ hai (FR-28).
- **Không công bố lại câu ALQAC, kể cả bản diễn đạt lại.** Chỉ công bố câu tự soạn, script và ID/mapping (FR-30).
- Hệ thống thương mại chỉ được hỏi tay, không dùng bot (§4 B1).
- **Không bao giờ cắt:** V6 (V3 + prompt từ chối + giải trích dẫn tất định; production) với V5a/V5b giữ làm ablation, và việc chấm SM-1; kho có trích dẫn và từ chối; Dev Set và Unanswerable Set; 4 mốc so sánh B0, V0, V3 (hybrid + RRF + rerank), V6 (§7). V6 thay V5 làm tiêu đề từ 21/11/2026 (D8).

## 4. Quyết định đã chốt
| Quyết định | Lý do ngắn | PRD |
|---|---|---|
| Chuyên luật; chỉ văn bản quy phạm có số hiệu (đã bỏ Basic Mode) | Giữ đóng góp tập trung | §1, §10 |
| **Một kho duy nhất.** Chỉ admin/editor đã đăng nhập mới upload PDF, kèm bắt buộc số hiệu, ngày hiệu lực, lĩnh vực, loại văn bản, ngày ban hành (và ngày hết hiệu lực, văn bản thay thế nếu có; **admin không còn nhập tình trạng hiệu lực**, hệ thống tự tính); được xóa văn bản. Mỗi văn bản có người chịu trách nhiệm | Đơn giản, có trách nhiệm giải trình | FR-5, FR-6, FR-9 |
| Người dùng thường: **bắt buộc đăng nhập** (Supabase Auth email + mật khẩu) mới hỏi được; hỏi, xem trích dẫn, lọc theo lĩnh vực (mặc định "Tất cả"). Vai trò `user` tự đăng ký; `editor`/`admin` do admin cấp. Trang chủ cho khách vẫn hiện tên sản phẩm, "Dữ liệu pháp luật cập nhật đến…", câu hỏi mẫu, chú giải nhãn; bấm câu hỏi mẫu hoặc ô hỏi thì mở đăng nhập rồi quay lại đúng câu hỏi đã điền sẵn (**không tự gửi**) | Lịch sử phía máy chủ theo người dùng; khách vẫn thấy giá trị trước khi đăng ký | FR-5, FR-10, FR-20, FR-31 |
| **Đã bỏ hẳn:** Notebook, kho cộng đồng, kho văn bản riêng từng người, phân quyền theo người (owner_id) cho kho văn bản, trạng thái "chưa xác minh", trộn kết quả nhiều kho. **Riêng lịch sử hội thoại là dữ liệu theo người:** lưu phía máy chủ (`conversations`/`messages`), RLS `auth.uid() = user_id`, có kiểm thử cô lập giữa tài khoản và quyền xóa. **Đánh đổi:** người dùng không hỏi được về tài liệu riêng của mình (việc tương lai) | Cắt phạm vi để kịp lịch | §9.3, §10 |
| Form upload kiểm tra: số hiệu, ngày hiệu lực, lĩnh vực, loại văn bản, ngày ban hành bắt buộc; ngày hết hiệu lực (nếu có) phải sau ngày hiệu lực; số hiệu đã có thì hỏi "Thay thế văn bản cũ?" | Dữ liệu sạch, không trùng | FR-6 |
| Kho eval = các văn bản hiện có. **Cơ chế đóng băng đã thiết kế** (snapshot Qdrant + git tag manifest + tên phiên bản kho; bộ câu hỏi đã đóng băng bằng `FREEZE.sha256`, tier Test chỉ chạy khi có cả tag `freeze-test-*` lẫn `FREEZE.sha256` khớp; **file snapshot cũng được lưu trong Supabase Storage** nên xóa cluster Qdrant không mất; nếu snapshot hỏng thì dựng lại từ Supabase và kiểm fingerprint); admin vẫn upload tiếp, eval chạy trên bản đã đặt tên. **Thời điểm đóng băng kho và bộ văn bản eval: chưa chốt** | Eval tái lập được | FR-3, OQ11 |
| Kho 49 văn bản, 12 mảng là bộ khởi tạo; eval và demo tập trung Dân sự – HNGĐ | Kho đã kiểm | §3, FR-1 |
| Nhãn 3 mức ✅/⚠️/❌, tính **chỉ từ dữ kiện tất định mà hệ thống thấy được**, không từ Grounding Check (D4, 21/11/2026): ✅ model không từ chối, mọi vế câu hỏi có ít nhất một ý `answer`, và mọi Citation hiển thị giải được tới chunk đã truy xuất còn hiệu lực tại `question_date`; ⚠️ ít nhất một vế có Gap Statement; ❌ model từ chối mọi vế hoặc retrieval không trả gì | Máy không tự phân biệt được "luật im lặng" với "kho thiếu" | FR-17 |
| "Luật để ngỏ" chỉ được ✅ khi có điều luật nói rõ (ví dụ Điều 116) | Không khẳng định điều không có căn cứ | FR-17 |
| *(Đã bỏ)* Quy tắc "upload chưa xác minh vẫn ✅ nhưng có cảnh báo" | Không còn trạng thái chưa xác minh | FR-17 |
| Mặc định luật hiện hành; chỉ dùng luật cũ khi có **tín hiệu rõ** (năm, tên luật cũ) | Suy luận theo ngày sự kiện khó, dễ sai | FR-18 |
| **Tình trạng hiệu lực tính tự động theo `question_date`** (còn hiệu lực / chưa có hiệu lực / hết hiệu lực) từ ngày hiệu lực, ngày hết hiệu lực (ngày cuối còn hiệu lực) và `replaced_by`; không suy từ cột `role` (core/distractor chỉ để tham khảo) | Ba luật lõi (ANM, ma túy, viên chức) đã bị thay từ 01/07/2026 mà manifest vẫn ghi là core; nhãn tĩnh sẽ sai | §3, FR-8, FR-37 |
| **Chính sách `question_date` (chốt 18/10/2026).** Mọi câu eval có thể mang `question_date` (ISO); thiếu thì lấy ngày chạy. `/v1/ask` có tham số tùy chọn `question_date`, chỉ có hiệu lực ở chế độ eval (`X-Eval-Key` hoặc JWT admin, cùng cổng với `rung` và `corpus_version`); người dùng thật luôn là hôm nay. Ghi log mỗi câu trả lời cùng cấu hình Rung, commit, phiên bản kho. Bộ lọc retrieval theo ngày: văn bản không còn hiệu lực tại ngày đó không được trích như luật hiện hành (SM-6), chỉ được làm ngữ cảnh lịch sử qua đường FR-18 kèm Version Note. Câu ALQAC gắn với bản luật cũ được gán `question_date` trong khoảng bản gold còn hiệu lực; 50 câu tự soạn đã có ngày (liệt kê trong `VERIFY-report.md`) | Chấm đúng luật theo thời điểm hỏi | FR-37, kiến trúc AD-18 |
| **Hai baseline rẻ ngoài ladder, như B0 (chốt 18/10/2026).** **B-thr:** trên pipeline V3, từ chối không gọi generator khi điểm rerank cao nhất dưới ngưỡng; ngưỡng chỉ chọn trên Dev bằng cách tối đa hóa F1 của việc từ chối (câu unanswerable so với answerable ở Dev); gần như 0 chi phí LLM. **B-prompt:** V3 cộng chỉ dẫn nói "không tìm thấy trong các văn bản đã tra cứu" khi tài liệu không đủ, không kiểm từng ý; khoảng một lần chạy Dev. So sánh định trước (nguyên văn 18/10/2026: V5b với B-thr và V5b với B-prompt trên SM-1, SM-2, SM-C1, SM-11, SM-12; bootstrap ghép cặp 95%; Dev để tinh chỉnh, Test một lần; nay thay bằng các cặp D8 ở dòng "Checker rời đường trả lời"). Thêm vào bảng cắt lịch ở mục 6, sau V6, không phải mục cắt đầu tiên. Ngân sách tăng nhỏ. *(21/11/2026: so sánh định trước nay là V6 với B-prompt và V6 với B-thr, xem dòng "Checker rời đường trả lời".)* | Trả lời "sao không chỉ dùng prompt hay ngưỡng?" | FR-38, addendum §C, §E5 |
| **Repo git đã có (init 19/10/2026, 2 commit).** Bộ câu hỏi đóng băng bằng `FREEZE.sha256`; git tag dành cho ranh giới dev/test và target trước lần chạy test đầu tiên | Vẫn kiểm chứng được việc đóng băng | FR-3, OQ15 |
| **Bộ câu hỏi eval v2 hoàn tất v3 (19/10/2026):** 1.566 câu (dev 527 / test 1.039 / smoke 24), 771 cụm Điều, `verify_split.py` sạch, đã có `FREEZE.sha256`. Số liệu cuối theo loại câu: `work/questions/README_eval_v2.md`. Còn 166 `pending` + 7 `needs_human` chưa có người duyệt | Không ghi số bịa | FR-30, OQ16 |
| Upload chỉ PDF có lớp chữ, tối đa 50 MB ⚠️, bởi admin; metadata do admin nhập (đã bỏ tự trích) | Đơn giản, có người chịu trách nhiệm | FR-6–8 |
| Kiến trúc: **Next.js (Vercel) chỉ làm UI**; **FastAPI (Cloud Run) giữ toàn bộ logic RAG**; **Supabase là nguồn sự thật** (Auth, Storage, văn bản, chunk, embedding, kết quả eval, log); **Qdrant Cloud free chỉ là chỉ mục tìm kiếm**, dựng lại được từ Supabase | Một ngôn ngữ cho logic RAG; eval gọi đúng endpoint của UI | addendum §A |
| Hợp đồng dữ liệu: Pydantic → OpenAPI → kiểu TypeScript. Frontend không bao giờ sửa nội dung, nhãn, trích dẫn. Mỗi câu trả lời mang cấu hình Rung, commit và phiên bản kho, đều được log | Eval đo đúng cái người dùng thấy | FR-32 |
| Ladder **cộng dồn**: V0, V3, rồi **V6** (V3 + `abstain_prompt` + giải trích dẫn tất định, `grounding=off`; production, `prod` là alias của V6; chốt 21/11/2026). V5a (chỉ quan sát) và V5b (xóa ý, gắn nhãn, từ chối) **giữ làm ablation** ghi lại chi phí của việc xóa ý; thêm B0 closed-book | So sánh từng cặp trên cùng bản nháp | §4 |
| Tách vế (FR-11) và nhắc ngoại lệ (FR-15) bật từ V0; dẫn chiếu (FR-13) và chọn phiên bản (FR-18) bật từ V3 | V5 chỉ đo đúng bước kiểm tra | §4 |
| *(Đã bỏ 30/10/2026)* Lần chạy thêm `V1a_nofeat` (V1a với FR-13 và FR-18 tắt). FR-13 và FR-18 đã được cắt trước từ 22/10/2026 nên không còn khác biệt để đo. Kết quả theo nhóm câu vẫn chỉ mô tả | Bớt một cấu hình; không còn gì để tách | §4 |
| **Hybrid nằm trong V3** (V2a/V2b gộp thành V2 ngày 16/10/2026, rồi V2 gộp vào V3 ngày 30/10/2026): hybrid trong Qdrant gồm dense + **một** vector sparse BM25 thật (client tự tính TF bão hòa và chuẩn hóa độ dài ở document và IDF ở query từ thống kê Supabase, collection không dùng modifier; đổi 04/11/2026 do IDF của Qdrant đếm cả bản point đã xóa, qdrant#6735) + RRF; kiểm chứng với `bm25s`. Bỏ nhánh đếm thô (TF-IDF) và vector sparse thứ hai. Tách từ bằng underthesea ở cả ingest và truy vấn. **V0→V3 gộp nhiều thay đổi** (chunk theo Điều + breadcrumb, nhánh sparse + RRF, tách từ, rerank, cửa sổ ngày), báo cáo nói thẳng điều này. *(30/10/2026: bỏ lần chạy Dev `V2_syl`; tokenizer âm tiết vẫn là một giá trị cấu hình nhưng không còn là nhánh được đo; bỏ cả preset V1a, V1b, V2)* | Qdrant có sẵn BM25 rẻ; bậc TF-IDF không phục vụ luận điểm; bớt một vector sparse | §4, addendum §A2 |
| Thiết kế BM25 bằng SQL (addendum §A1) **bị thay thế**, giữ làm phương án ghi nhận | Không còn dùng Postgres làm chỉ mục | addendum §A1 |
| Đối chứng: B0 closed-book, B1 thương mại (hỏi tay), B-thr và B-prompt (từ chối rẻ); rerank local chỉ là nhánh thêm. *(30/10/2026: bỏ B2 chatbot phổ thông)* | Đo trung thực so với hệ thống khác | §4 |
| **Rút gọn giao thức đo (chốt 30/10/2026).** Bốn mốc báo cáo trên Test: **B0, V0, V3, V5** (V3 = chunk theo Điều + breadcrumb + hybrid dense/BM25 + RRF + rerank; V5 = V5a quan sát + V5b xóa ý). Cặp so sánh định trước: các mốc kề nhau trong chuỗi V0, V3, V5a, V5b; mỗi mốc với B0; V5b với B-thr và với B-prompt. **Cập nhật 21/11/2026:** bốn mốc là B0, V0, V3, **V6**, kèm V5 (V5a/V5b) là ablation; các cặp định trước theo D8 (dòng "Checker rời đường trả lời"); nguyên văn quyết định 30/10 giữ làm hồ sơ. **Bỏ hẳn (lần 2, cùng ngày):** V1a, V1b, V2 (cả preset lẫn lần đo, kể cả retrieval-only), `V2_syl`, `V1a_nofeat`, B2. Preset 17 → 11 (B0, V0, V3, V4, V5a, V5b, `prod`, B-thr, B-prompt, V5a_v4, V5b_v4; sau 21/11/2026: 13, thêm `V6` và `V6_shadow`; `V6_v4` là preset giai đoạn đồ án thêm ở Epic 5, tính vào thì tổng là 14). Kho seed chỉ còn 2 chunk set (`fixed`, `article_bc`). Tên V3 và các preset còn lại không đổi. Ngân sách ở addendum §E5 chưa tính lại, đo lại ở mốc tuần 4 | Hiệu quả hybrid/RRF/rerank đã có trong tài liệu; mẫu 63 câu Test không tách được bậc kề nhau; luận điểm nằm ở V5 | §4, FR-27, SM-9, Sprint Change Proposal 30/10 |
| **Checker rời đường trả lời; production = V6 (chủ đồ án chốt 21/11/2026, D1–D9, `sprint-change-proposal-2026-11-21.md`).** Căn cứ: Dev 527 câu, corpus v1.0, prompt kiểm v4, cùng bản nháp: V5b so với V5a tăng từ chối nhầm +2,0 pp [+0,5; +4,0] (+7 pp dưới ground v3), 21% câu có đáp án mất một ý, tỷ lệ trả lời một phần gấp đôi (12% → 23%), từ chối đúng không đổi (0 pp); 15/19 ý `answer` bị loại trích đúng Điều gold. B-prompt từ chối đúng 93% so với 56% của V5a/V5b (V5b − B-prompt trên SM-2: −37 pp [−51; −23]). Chưa đo: độ đúng của ý (SM-1) và độ đồng thuận checker–người. **D1** Grounding Check không bao giờ xóa ý hay gây từ chối. **D2** production từ chối theo kiểu B-prompt. **D3** không huy hiệu theo từng ý. **D4** nhãn cấp câu trả lời tính từ dữ kiện tất định (✅/⚠️/❌ như dòng "Nhãn 3 mức"); UI nêu "✅ nghĩa là tìm thấy văn bản được trích dẫn; không bảo đảm kết luận pháp lý đúng cho trường hợp của bạn" (câu chữ do UX chốt). **D5** Citation hiển thị là của generator, giữ khi giải được tất định; ý không có Citation giải được thì không hiện, vế đó thành Gap Statement. **D6** checker ngừng hoạt động không còn liên quan (không nằm trên đường trả lời). **D7** checker chỉ chạy ngoại tuyến (đánh giá, giám sát mẫu); chế độ `grounding=shadow` chỉ để eval; đường tư vấn bất đồng bộ chỉ xét lại theo quy tắc D9. **D8** preset `V6` = V3 + `abstain_prompt` + giải Citation tất định + `grounding=off`, `prod` là alias của V6; `V6_shadow` = V6 + `grounding=shadow` (bản nháp giống hệt qua stage cache); V5a/V5b là ablation; cặp định trước (Test chạy một lần): V6 với B-prompt, V6 với B-thr, V6 với V5b, V5b với V5a, chuỗi V0 → V3 → V6 và mỗi mốc với B0; checker so với nhãn người báo cáo như chẩn đoán, không phải so sánh hệ thống. **D9** quy tắc quyết định, cố định trước khi thấy dữ liệu Story 4.5: xem mục 8. Thiết kế cũ giữ trong hồ sơ; Test chưa từng chạy (FR-29 nguyên vẹn). Số preset: 13 (thêm `V6`, `V6_shadow`); `V6_v4` (giai đoạn đồ án) tính vào thì 14 | Checker chỉ có chi phí khi xóa ý, chưa có lợi ích đo được; chất lượng từ chối đến từ prompt | FR-14, FR-16, FR-17, FR-38, AD-1/2/4/19 |
| ViLegalExpert chỉ dùng đánh giá tìm kiếm, sau khi kiểm license, độ trùng, gold | License NC-SA | FR-30 |
| Chia dev/test **theo cụm Điều** (mọi câu cùng Điều gold, câu gần trùng, câu diễn đạt lại và lượt hội thoại cùng một bên), seed cố định 42, **đã chạy xong (v3)** và đóng băng bằng `FREEZE.sha256`; git tag trước lần chạy test đầu tiên. Một định nghĩa duy nhất (`cluster_lib.py`); smoke chỉ lấy từ dev | Tránh rò rỉ giữa dev và test | FR-30, addendum §E1 |
| Chấm tự luận theo tầng: câu ngắn đếm từ trùng, câu dài dùng LLM judge thuộc họ model thứ ba | Đáp án ALQAC khoảng 98% là nguyên văn luật | FR-27 |
| Tách vế lỗi thì coi cả câu là một vế | Có hành vi dự phòng | FR-11 |
| **Bốn tầng eval có định nghĩa:** smoke (24 câu dev, phân tầng), Dev (527 câu), cổng retrieval (= toàn bộ phía dev, chỉ retrieval, chạy mỗi lần đổi), Test (1.039 câu, chạy 1 lần, gồm retrieval). Bỏ con số "~780" vì không truy được nguồn | Mỗi tầng đo được và lặp lại được | FR-33 |
| **Judge AI chấm, Vượng hiệu chuẩn (30/10/2026; thay cho ba người chấm):** judge AI họ model thứ ba chấm mù toàn bộ mẫu ≈400 ý; Vượng chấm mù mẫu con 50–100 ý để báo Cohen's kappa người–AI (n và khoảng tin cậy). Bỏ người chấm thứ hai và kappa người–người. Chỉ khẳng định SM-1 ≤ 5% khi có đủ ≈400 ý do AI chấm, mẫu hiệu chuẩn ≥ 100 ý **và** độ đồng thuận hiệu chuẩn đạt ngưỡng đăng ký trước (kappa ≥ 0,6 ⚠️ giả định, chủ đồ án xác nhận); không thì báo kèm khoảng tin cậy, không khẳng định | Chấm tay 400 ý không khả thi với một người; hiệu chuẩn nhỏ là thực hành chuẩn của LLM-as-judge | FR-28 |
| Chấm retrieval theo `(law_id, article_id)`; chế độ file + trang chỉ để chẩn đoán phụ | Một trang chứa nhiều Điều làm Recall bị thổi phồng | FR-12, FR-27 |
| Định dạng gold và phân loại câu: partial (gold theo từng vế), version, exception, paraphrase (chỉ từ câu tự soạn), unanswerable có 4 loại con. Mục tiêu ban đầu: unanswerable ≈75–80 (đã vượt — đóng băng 106), partial ≈30, version ≥30, compare/exception ≈30, paraphrase ≈60 (cắt đầu tiên khi trễ). Bản nháp ở `work/questions/v2_drafts/` cần người duyệt | Mọi chỉ số tin cậy tính được từ gold | FR-36 |
| Báo cáo thống kê: Wilson cho tỉ lệ, bootstrap ghép cặp cho hiệu; không có sự kiện thì ghi "0/N, cận trên ≈3/N"; kết quả theo nhóm chỉ mô tả; cần ≈400 ý do AI chấm, mẫu hiệu chuẩn của Vượng ≥ 100 ý và kappa đạt ngưỡng mới khẳng định SM-1 ≤5% | Không nói quá | §11, addendum §E2 |
| Latency: log từng bước (tách từ, embed câu hỏi, Qdrant, rerank, token đầu và tổng thời gian sinh, kiểm tra căn cứ, end-to-end); báo p50 và p95; cold start đo riêng; target đặt sau khi đo ở tuần 4 (giả định ban đầu p50 ≤ 20 s) | Số đo, không phải giả định | NFR-2 |
| Runner tiết kiệm: cache theo từng bước, `stop_after=retrieve` (có cache bước tách vế nên retrieval-only không gọi LLM), retrieval-only mỗi lần đổi, smoke LLM chỉ khi đổi code sinh/kiểm tra hoặc prompt, RAGAS chỉ ở mốc, DeepSeek chạy ngoài giờ cao điểm, batch API chỉ cho judge/RAGAS, V5b dùng lại nháp và verdict của V5a. Ngân sách ≈27–33 USD (tối ưu) so với ≈60–75 USD (không tối ưu), gồm 25% dự phòng và hai baseline rẻ; token/câu đo ở tuần 4 | Giữ trong ngân sách 20–30 USD | FR-34, addendum §E5 |
| Output có cấu trúc: kiểm bằng Pydantic, thử lại 1 lần, lỗi parse log riêng và **không bao giờ tính là "không có căn cứ"** | Lỗi kỹ thuật không được tính thành lỗi của hệ thống | FR-35 |
| **Không** đặt rate limit hay trần chi phí làm yêu cầu; chỉ một dòng runbook "đặt cảnh báo chi tiêu trên dashboard nhà cung cấp" (addendum §H) | Quyết định của chủ đồ án | addendum §H |

## 5. Phạm vi (§9, §10)
- **Project 3:**
  - Một kho, chunk theo cấu trúc luật.
  - V0–V3, V6 (production) và `V6_shadow` (eval), V5a/V5b (ablation), B0, B-thr, B-prompt, kèm eval đầy đủ (4 tầng) và một lần chạy test.
  - Trả lời kèm trích dẫn giải được, nhãn tin cậy cấp câu trả lời, từ chối, lọc theo lĩnh vực; **đăng nhập bắt buộc để hỏi** và lịch sử hội thoại phía máy chủ theo người dùng.
  - Chọn phiên bản theo tín hiệu rõ, câu hỏi tiếp theo ở mức tối thiểu.
  - UI đầy đủ: đăng nhập người dùng (email + mật khẩu; màn hình G1–G6) và admin, upload kèm metadata bắt buộc, xóa văn bản.
- **Giai đoạn đồ án:**
  - V4.
  - Suy luận phiên bản theo ngày sự kiện.
  - Bảng biểu bằng vision LLM.
  - Kho v2 dùng bản có lớp chữ của 6 file scan (đã thay thế 19/10/2026, không cần OCR).
  - Chấm 100+ câu (AI chấm, Vượng hiệu chuẩn) và thí nghiệm test riêng.
  - Retrieval trên toàn bộ tập câu hỏi (gồm phía test, retrieval-only — không LLM; quyết định owner 2026-10-21), thuộc thí nghiệm test riêng trên kho v2.
  - Cho khoảng 5 người dân thử hiểu nhãn.
  - Kiểm tra tính tổng quát trên quy chế đào tạo đại học.
- **Ngoài phạm vi:**
  - Điểm %, rà soát hợp đồng, đa lĩnh vực.
  - Người dùng thường upload (Notebook, kho riêng, quyền theo người cho kho văn bản): việc tương lai; đánh đổi là không hỏi được về tài liệu riêng.
  - File scan, các định dạng khác PDF.
  - Tự xác định hiệu lực.
  - Bộ nhớ dài hạn dùng khi trả lời (lịch sử hội thoại chỉ để hiển thị), model tự host, kiếm tiền.

## 6. Cắt khi trễ lịch (§7)
**Trễ một mốc là cắt mục kế tiếp ngay, không đợi tới tuần 9.**

| # | Cắt hoặc thu nhỏ | Còn giữ |
|---|---|---|
| 1 | V4 (đã nằm ở giai đoạn đồ án) | — |
| 1a | Bộ paraphrase (≈60 câu), cắt đầu tiên khi viết câu hỏi bị trễ | Nêu độ bền với cách diễn đạt là một giới hạn |
| 2 | Phần phụ của admin: hỏi thay thế khi trùng số hiệu, giao diện xóa, trang Documents | Admin đăng nhập và upload PDF với metadata bắt buộc; nạp kho khởi tạo bằng script |
| 3 | FR-18 chuyển phiên bản theo tín hiệu thời gian | Không trích luật đã hết hiệu lực, SM-6 vẫn đạt |
| 4 | FR-13 lần theo dẫn chiếu | Chunk theo Điều; SM-7 báo cáo ở mức cơ sở |
| 5 | ~~FR-20 danh sách lịch sử hội thoại phía máy chủ~~ **đã khôi phục 02/12/2026** (chủ đồ án; không còn nằm trong thứ tự cắt, Story 3.15) | Rail/drawer lịch sử và mở lại câu trả lời cũ nằm trong phạm vi; nếu phải cắt lại thì quay về: chỉ giữ hội thoại hiện tại (vẫn lưu server-side, RLS theo người dùng; giữ quyền xóa) |
| 6 | UI "đẹp" | UI chức năng dùng shadcn mặc định, chạy được trên điện thoại |
| 7 | RAGAS và lượng chấm hiệu chuẩn | Vượng chấm hiệu chuẩn tối thiểu 50 ý (mục tiêu 100); judge AI vẫn chấm toàn mẫu. Khi đó SM-1 ≤ 5% chỉ báo cáo kèm khoảng tin cậy, không khẳng định |
| 8 | B-thr và B-prompt (FR-38): không cắt đầu tiên, xếp sau V6, chỉ cắt sau các mục 1–7 | V6 chỉ so với V3, B0 và V5b (ablation); báo cáo nêu rõ chưa chạy hai baseline rẻ |

## 7. Mốc kiểm tra (§7)
| Cuối tuần | Phải có |
|---|---|
| 2 | Xong bake-off model (embedding ✅ Qwen3-Embedding-8B@1024, chốt 2026-11-08; rerank, generator, model kiểm tra căn cứ) ⚠️. **Chia lại dev/test theo cụm Điều xong trước con số đầu tiên** |
| 4 | V0 chạy end-to-end trên Dev Set. Đo latency thật theo từng bước (p50, p95) và token/câu, đặt target latency và cập nhật bảng chi phí (NFR-2, addendum §E5) |
| 5 | **V5 thô** (V5a + V5b) chạy end-to-end trên 20 câu dev, **làm trước UI** *(từ 21/11/2026 production là V6; V5a/V5b là ablation)* |
| 6 | Có hybrid trong Qdrant (nằm trong V3); **BM25 kiểm chứng với `bm25s`**, ghi dung lượng chỉ mục và latency |
| 8 | **Đóng băng tính năng** |
| 9–10 | Chỉ chấm, chạy test và viết |

- *(Đã bỏ)* Thời hạn 2–3 ngày của V2b: V2a/V2b đã gộp thành V2. BM25 vẫn phải kiểm chứng với `bm25s` ở tuần 6.
- Chấm (judge AI, rồi Vượng hiệu chuẩn) và viết báo cáo **mỗi tuần**.
- ⚠️ PRD chưa có kế hoạch chi tiết từng tuần. Sẽ chốt ở bước chia epic (Open Question 1).

## 8. Chỉ số thành công (§11)
Mọi chỉ số chính báo cáo dạng **k/n kèm khoảng tin cậy 95%** (Wilson cho tỉ lệ, bootstrap ghép cặp cho hiệu). Target là *pre-specified*, được sửa đúng một lần sau V0 và phải ghi lại.

| Mã | Chỉ số | Mục tiêu | Cách đo | Counter-metric |
|---|---|---|---|---|
| SM-1 | Tỷ lệ ý hiển thị không có căn cứ (theo từng ý; đo trên V6) | ≤ 5% | Judge AI họ model thứ ba chấm mù với văn bản Điều gốc; Vượng chấm hiệu chuẩn mù 50–100 ý (kappa người–AI). Cần ≈400 ý được chấm, hiệu chuẩn ≥ 100 ý và đạt ngưỡng mới khẳng định ≤ 5% | SM-12, SM-C3 |
| SM-2 | Từ chối đúng (106 câu đóng băng: Dev 43 / Test 63; 40 trong lát cắt) | Mô tả, V6 (và V5a/V5b ablation) so với V3, B0, B-thr và B-prompt; mục tiêu phát triển ≥ 85% ⚠️; phạm vi chốt 20/10/2026: cả 63 câu Test (CI ≈ ±9, ngoại lệ scoped của FR-39, recost ≈ 5 USD) | Ma trận 3×3; ⚠️ trên câu không có căn cứ tính là rò rỉ | SM-C1 |
| SM-4 | Recall@5 theo Điều | ≥ 0.80 và cao hơn V0 | Chỉ tính câu có đáp án, theo `(law_id, article_id)`; V0→V3 gộp chunk theo Điều + breadcrumb, nhánh sparse + RRF, tách từ và rerank, không tách riêng từng phần | — |
| SM-5 | Citation precision | ≥ 90% | Chấm từng trích dẫn, ở mức Khoản nếu được | Citation recall |
| SM-6 | Trích văn bản không còn hiệu lực (hoặc chưa có hiệu lực) tại `question_date` | 0 | Script; tình trạng tính từ ngày hiệu lực, ngày hết hiệu lực và `replaced_by` tại `question_date` của từng câu (mặc định ngày chạy), không dùng `role`. **Phụ thuộc ngày do admin nhập** | — |
| SM-12 | Độ đầy đủ | Báo cáo V6 và ablation trước/sau xóa ý (V5a so với V5b) | Chấm | — |
| SM-C1 | Từ chối nhầm | ≤ 10% | Script | (đối trọng của SM-1, SM-2) |
| SM-C2 | Tỷ lệ câu trả lời ⚠️ | Theo dõi | Script | (người dùng quen mắt, bỏ qua nhãn) |

**So sánh định trước (FR-38, đổi 21/11/2026, D8):** V6 với B-prompt, V6 với B-thr, V6 với V5b, V5b với V5a, chuỗi V0 → V3 → V6 và mỗi mốc với B0, trên SM-1, SM-2, SM-C1, SM-11, SM-12; bootstrap ghép cặp 95% theo câu; Dev để tinh chỉnh (ngưỡng, nội dung prompt), Test một lần. Độ đồng thuận Grounding Check với nhãn người là chẩn đoán, không phải so sánh hệ thống. **Kiểm định xác nhận trên Test (chủ đồ án 24/11/2026, đồng bộ 01/12/2026):** một họ Holm 8 phép thử, α = 0,05: V6 với B-thr trên SM-2; V6 với V5b trên SM-12; V5b với V5a trên SM-C1; V0 → V3 trên SM-12; V3 → V6 trên SM-2; V0, V3, V6 mỗi mốc với B0 trên SM-12. p: McNemar exact cho SM-2, SM-C1; bootstrap ghép cặp cho SM-12 (10.000 lần, seed 0). V6 với B-prompt là kiểm tra đồng nhất ngoài họ Holm (kỳ vọng 0 câu lệch Answer Status). Khoảng tin cậy 95% không hiệu chỉnh. Nhãn Primary/Secondary/counter-metric của PRD §11 giữ nguyên; các ô cặp × metric còn lại báo kèm khoảng tin cậy, không mang kết luận xác nhận. SM-1 chỉ khẳng định khi kappa ≥ 0,6, hiệu chuẩn ≥ 100 ý và ≈400 ý do AI chấm; chủ đồ án chưa chấm thì báo cáo Test in SM-1 kèm khoảng tin cậy và `sm1_claimable=false`. Mẫu SM-1 của báo cáo Test rút từ run V6_shadow Test, tách khỏi mẫu Dev của Story 4.5. Ước tính chi phí trước khi chạy Test: dòng F + BL ở addendum §E5 = 6,3 USD tối ưu / 11,0 USD chưa tối ưu (số trước V6), báo cáo Test so với `cost_usd` thực.

**Quy tắc quyết định D9 (cố định trước khi thấy dữ liệu Story 4.5):** SM-1 trên V6 < ~5%: không thêm checker, dù đồng thuận thế nào; > ~15% mà checker không bắt được: đầu tư vào generator và prompt; xét lại checker tư vấn bất đồng bộ chỉ khi bắt ≥ 60% ý người chấm sai với < 10% cảnh báo nhầm trên ý người chấm đúng; judge AI (subagent Claude Code, ngữ cảnh sạch) phải đạt kappa ≥ 0,6 với nhãn mù của chủ đồ án, nếu không ~400 ý AI chấm không được dùng.

Chỉ số phụ: SM-7 (sót ngoại lệ), SM-8 (độ chính xác theo nhãn), SM-9 (delta giữa các bậc kèm chi phí), SM-10 (tách vế), SM-11 (báo thiếu nhầm).

**Quy tắc báo cáo:** không có sự kiện thì ghi "0/N, cận trên ≈ 3/N" (không ghi "= 0"); kết quả theo từng nhóm câu (version, compare/exception, partial, follow-up, paraphrase) chỉ là mô tả; SM-1, SM-2, SM-C1, SM-10, SM-11, SM-12 tính từ định dạng gold (FR-36) và file chấm từng ý (addendum §E2); lỗi parse không tính vào tử số nào.

**Số liệu tham chiếu [R1–R5] chỉ để tham khảo**, không so sánh trực tiếp vì khác bài toán.

## 9. Dữ liệu cần nhớ
- **Kho:** 49 văn bản, manifest tại `work/corpus/manifest.csv` (§3, FR-1). 6 file scan cũ đã được thay bằng bản có lớp chữ (19/10/2026, `scripts/eval_v2/swap_textcopies.py`; bản scan gốc giữ ở `work/raw/pdfs/_scans_original/`).
- **Số đo thật (15/10/2026):** 4.647 Điều; trung bình 239 âm tiết mỗi Điều. Vector khoảng 25–35 MB (ước tính ⚠️), còn dư nhiều so với Qdrant free (1 GB RAM, 4 GB disk) và Supabase 500 MB (NFR-4). **Phải đo lại ở mốc tuần 6.**
- **Câu hỏi** nằm ở `work/questions/`:
  - Bộ `eval_v2` hoàn tất v3 (19/10/2026): **1.566 câu** (dev 527 / test 1.039 / smoke 24), 771 cụm Điều, `verify_split.py` sạch, đóng băng `FREEZE.sha256`. Số liệu đầy đủ theo loại câu: `work/questions/README_eval_v2.md`.
  - 4 loại con unanswerable: out_of_corpus, near_miss, false_premise, not_legal; câu bẫy phiên bản là nhóm riêng (FR-30, FR-36).
  - Các nhóm partial, version, compare/exception, paraphrase đã soạn trong v3, đang ở trạng thái `pending` (166 câu) / `needs_human` (7 câu) — **cần người duyệt**.
  - `new_everyday_followup` dùng cho câu hỏi tiếp theo (FR-19).
- **Điểm yếu đã biết:**
  - 6 file scan (trong đó có Nghị quyết 326/2016 về án phí) đã được thay bằng bản có lớp chữ (19/10/2026). Các câu sup-008, sup-021… vẫn tạm hoãn trong `on_hold.json` (FR-1).
  - BLDS 2005 chỉ index được 775/777 điều.
  - Unanswerable Set **đã soạn và xử lý trong v3** nhưng chưa có người duyệt (xem `README_eval_v2.md`).
  - **Đã chia lại dev/test theo cụm Điều (v3, 19/10/2026):** `verify_split.py` sạch (0/845 gold Articles, 0/83 cặp gần trùng vắt ranh giới). Bộ `pdf_set.json` cũ vẫn rò rỉ — mọi con số từ nó không dùng được.
  - `civil_review.xlsx` chưa duyệt.
  - "Verified" nghĩa là Operator đã kiểm, **chưa có luật sư duyệt**.
  - Kho là văn bản gốc, **chưa hợp nhất**.
  - BLDS 2005 và HNGĐ 2000 được giữ làm bẫy phiên bản (§7).
  - **Kho có luật lõi đã bị thay** (audit 16/10/2026, `work/reports/07_corpus_currency_audit.md`): Luật ANM 2018, Luật PCMT 2021 và Luật Viên chức 2010 hết hiệu lực từ 30/06/2026, bản thay đã có trong kho nhưng manifest ghi là distractor; NĐ 12/2022 và NĐ 115/2020 cũng bị thay mà văn bản thay thế chưa có trong kho. Manifest đã có cột `expiry_date` và `replaced_by`, đã điền ở 17 văn bản (19/10/2026). Vì tình trạng tính theo `question_date`, các file này là bẫy phiên bản với câu hỏi ngày hôm nay và là gold với câu hỏi có ngày trước 01/07/2026.

## 10. Thuật ngữ cốt lõi (§3)
- **Corpus (kho):** một kho duy nhất do admin upload; eval dùng phiên bản kho đã đặt tên, đóng băng.
- **Admin/Editor:** người đăng nhập có quyền upload/xóa (JWT claim, backend kiểm tra); `editor`/`admin` do admin cấp.
- **User:** người tự đăng ký (email + mật khẩu); **bắt buộc đăng nhập để hỏi**; chỉ thấy lịch sử của mình (RLS theo `user_id`).
- **Lịch sử hội thoại:** lưu phía máy chủ trong Supabase (`conversations`, `messages`) theo `user_id`; xem lại câu trả lời cũ không chạy lại; xóa được từng hội thoại hoặc toàn bộ lịch sử (bỏ xóa tài khoản tự phục vụ, 2026-11-13); admin không có màn hình đọc hội thoại.
- **Domain (lĩnh vực):** nhãn do admin gán, người dùng lọc theo đó; mặc định "Tất cả".
- **Searchable Documents:** văn bản trong kho, thu hẹp theo lĩnh vực nếu người dùng chọn.
- **Claim:** một ý nhỏ trong câu trả lời, gắn với một vế câu hỏi.
- **Grounding Check:** kiểm tra từng ý với các chunk đã truy xuất; **chạy ngoại tuyến** (eval, giám sát mẫu), không đổi câu trả lời hiển thị (D1, D7).
- **Grounded Claim:** ý hiển thị có ít nhất một Citation giải được (chunk đã truy xuất, còn hiệu lực tại `question_date`); `verdict=unchecked` ở `prod`. Chỉ loại này được hiển thị. "Grounded" là quy tắc tất định về Citation, không phải verdict của Grounding Check.
- **Citation:** trích dẫn ngay sau ý, lấy từ gợi ý của generator và chỉ giữ khi giải được tất định (D5).
- **Gap Statement:** "Không tìm thấy quy định trong các văn bản đã tra cứu".
- **Answer Status / Trust Summary:** Fully / Partially / Refused, hiển thị là ✅ / ⚠️ / ❌; tính từ dữ kiện tất định (D4), không từ Grounding Check.
- **Effective Status:** còn hiệu lực / chưa có hiệu lực / hết hiệu lực, **tự tính theo `question_date`** từ ngày hiệu lực, ngày hết hiệu lực và `replaced_by` do admin nhập (admin không nhập trạng thái). Không còn "unverified".
- **`question_date`:** ngày (ISO) dùng để tính tình trạng hiệu lực. Người dùng thật luôn là hôm nay; câu eval có thể mang ngày riêng, thiếu thì lấy ngày chạy (FR-37).
- **Rung / Baseline Arm:** một bậc của ladder cộng dồn (V0, V3, V6; V5a/V5b ablation) / nhánh đối chứng ngoài ladder (B0, B-thr, B-prompt).
- **Người chấm:** hai loại: judge AI (chấm toàn mẫu) và Vượng (chấm mẫu hiệu chuẩn). Con số do AI chấm không gọi là chấm tay.
- *(Đã bỏ: Notebook, Basic Mode.)*
- **Unanswerable Set:** 106 câu đã đóng băng (Dev 43 / Test 63; 40 trong lát cắt Dân sự – HNGĐ), dùng cho SM-2.
- **Eval Mode:** tham số riêng của eval trên cùng endpoint (Đúng/Sai, trắc nghiệm).

## 11. Rủi ro lớn nhất
| Rủi ro | Cách giảm | PRD |
|---|---|---|
| Trễ lịch khi làm một mình | V5 thô tuần 5, đóng băng tuần 8, cắt theo bảng | §7 |
| Gold "hiện nay" sai vì luật trong kho đã bị thay (3 luật lõi hết hiệu lực 30/06/2026; vài nghị định chưa có bản thay) | Tính hiệu lực theo `question_date`; gán ngày cho câu hỏi cũ; theo audit 07 không viết gold "hiện nay" từ văn bản đã bị thay mà bản thay chưa có trong kho; điền ngày vào manifest | FR-37, OQ5 |
| Chưa tạo git tag cho ranh giới dev/test và target (repo đã có từ 19/10) | Tạo tag trước lần chạy test đầu tiên; bộ câu hỏi hiện đóng băng bằng `FREEZE.sha256` | FR-3, FR-29, OQ15 |
| **Đã xảy ra trên Dev (Story 4.4c, 20/11/2026):** cổng kiểm tra căn cứ (V5b) không thắng baseline rẻ: B-prompt từ chối đúng 93% so với 56% của V5b (−37 pp [−51; −23]), V5b còn tăng từ chối nhầm +2,0 pp và làm mất ý ở 21% câu có đáp án | Production chuyển sang V6 (prompt từ chối + giải Citation tất định); V5a/V5b giữ làm ablation; báo cáo trung thực cả hai chiều. Còn lại: V6 có thể bị B-thr vượt (n=43 câu unanswerable không xếp hạng chắc được); đồng thuận checker–người và SM-1 chưa đo, chờ Story 4.5 và quy tắc D9 | FR-38, FR-16 |
| Người dùng thấy mọi ý có Citation, rủi ro chuyển từ hệ thống sang người dùng; tiêu đề luận án đổi sau khi thấy dữ liệu Dev | Citation bấm được, câu phạm vi ✅, báo cáo mọi cặp kèm khoảng tin cậy; đổi có ngày và lý do, làm trước Test | D3, D4, D8 |
| BM25 client-side trên Qdrant không khớp `bm25s` | Kiểm chứng ở tuần 6; nếu lệch thì ghi nhận chênh lệch IDF trong báo cáo (IDF phía query tính từ Supabase từ 04/11/2026); lối thoát: pgvector qua giao diện `SearchIndex` | §7, addendum §A2, §A4 |
| Qdrant free bị tạm ngưng (1 tuần không dùng) hoặc xóa (4 tuần) | Script dựng lại từ Supabase, script kiểm đồng bộ, đánh thức trước demo | NFR-7, NFR-8 |
| Cloud Run cần tài khoản billing; cold start làm hỏng demo | Demo chạy trên localhost (API uvicorn + web Next.js trên máy), dùng Supabase dev và các collection `dev__` hiện có; không cần Cloud Run, min-instances hay GCP cho demo (chủ sở hữu 17/12/2026, Story 4.7a) | NFR-3, NFR-7 |
| Upload 50 MB vượt giới hạn request | Upload thẳng lên Supabase Storage, FastAPI xử lý nền; kiến trúc quyết chi tiết | OQ7 |
| Thiếu khoản ngoại lệ dù từng câu đều có căn cứ | Chunk theo Điều, lần dẫn chiếu, nhắc ngoại lệ; đo bằng SM-7 | §7 |
| Retrieval sót làm báo thiếu nhầm | Đo SM-11 và nêu trong báo cáo | §7 |
| Judge AI chấm sai theo một chiều mà không ai biết nếu hiệu chuẩn quá nhỏ hoặc lệch | Chấm hiệu chuẩn mù 50–100 ý từ tuần 5; báo false-pass/false-fail; ngưỡng kappa đăng ký trước | FR-28 |
| Chi phí eval vượt ngân sách (≈27–33 USD tối ưu / ≈60–75 USD không tối ưu, gồm 25% dự phòng) | Cache theo bước, retrieval-only, chạy ngoài giờ cao điểm; đo token ở tuần 4 | FR-34, addendum §E5 |

## 12. Việc còn mở và giả định ⚠️
| Việc | Ai / khi nào |
|---|---|
| Kế hoạch chi tiết từng tuần, ước lượng ngày cho mỗi epic (±50%) | Bước chia epic (OQ1) |
| *(Đã bỏ 30/10/2026)* Người chấm thứ hai. OQ2 đóng | Không còn việc tìm người |
| ~~Phạm vi chia lại dev/test~~ ✅ đã chia lại trên toàn bộ `master.json` (1.566 câu) | — (OQ13) |
| **Đã chốt 18/10/2026:** thêm hai baseline rẻ B-thr (từ chối theo ngưỡng điểm rerank) và B-prompt (prompt bảo nói không tìm thấy), so với V5b (FR-38); **từ 21/11/2026 so với V6 (D8)**. Còn lại: giá trị ngưỡng B-thr, chọn trên Dev khi V3 chạy | Vượng (OQ14) |
| ~~`git init` và commit trước lần đóng băng đầu tiên~~ ✅ xong 19/10/2026 (2 commit) | — (OQ15) |
| ~~Điền số câu cuối cùng; điền `expiry_date`/`replaced_by` vào manifest~~ ✅ xong 19/10/2026 (README có số; manifest đã điền ở 17 văn bản) | — (OQ16) |
| **Thời điểm đóng băng kho và bộ văn bản eval: chưa chốt** | Vượng, trước lần chạy V5 đầu tiên (OQ11) |
| Tài khoản billing cho Cloud Run | Vượng, trước khi deploy lần đầu (OQ12) |
| Tính dung lượng với embedding đã chọn | Kiến trúc (OQ4, NFR-4) |
| Rà lại kho, duyệt `civil_review.xlsx` | Sau khi chốt kiến trúc, trước khi đóng băng kho v1 (OQ5) |
| Đường xử lý upload 50 MB | Kiến trúc (OQ7) |
| Model cho tiếng Việt, mô hình chi phí | Bake-off tuần 1–2; ước tính trước khi chi ngân sách 20–30 USD (OQ9, OQ10) |
| Latency ≤ 20 s p50 (giả định ban đầu), target p95 và cold start | Đo ở mốc tuần 4 (NFR-2) |
| Cách mở trích dẫn, câu chữ phần nhắc nhở | UX (FR-14, FR-15) |
| Ngưỡng câu ngắn/dài khi chấm | Sau V0 (FR-27) |
| Các giả định khác: admin và editor cùng quyền; admin/editor do admin cấp, người dùng tự đăng ký; hạn 50 MB; ngưỡng 90% số trang có chữ; thay thế văn bản chỉ khi xử lý xong; văn bản quá ngày hết hiệu lực coi là repealed; lịch sử hội thoại lưu phía máy chủ theo người dùng (RLS); bộ paraphrase ≈60 câu; tầng smoke 20–30 câu dev (số câu các tầng điền sau khi chia lại); ngưỡng Jaccard 0,85 khi gom câu gần trùng; hạn bake-off hết tuần 2; dẫn chiếu 1 bước; retry 1 lần; cách trích văn bản chưa có hiệu lực; câu hỏi tiếp theo trước V4; tỷ lệ chi phí lỗi 2:1; chính sách lưu log; mục tiêu SM-2 ≥ 85%; SM-7 không đặt target; ngày hết hiệu lực là ngày cuối còn hiệu lực; `question_date` quyết định bản nào là hiện hành nhưng không bao giờ tắt tín hiệu luật cũ (FR-18, đổi 18/10/2026); B-thr từ chối theo cả câu hỏi | **PRD đã liệt kê ở §13** |

## 13. Câu hỏi tự kiểm tra trước mỗi quyết định
1. Việc này có giúp chứng minh luận điểm ở mục 2 không?
2. Nó có đụng tới điều nào ở mục 3 không?
3. Nếu thêm việc này thì phải cắt gì, và mốc gần nhất có còn kịp không?
4. Có thay đổi gì ở Dev/Test hay target mà chưa ghi lại không?
5. Nếu hội đồng hỏi "tại sao", mình có số liệu hoặc mục PRD để trả lời không?

---
*Ngày tạo: 2026-10-15 · Cập nhật: 2026-11-21 (Grounding Check rời đường trả lời, production = V6, D1–D9, xem nhật ký) · trước đó 2026-10-20 (đồng bộ với trạng thái thực tế: repo git đã có, bộ câu hỏi hoàn tất v3, kho 49 văn bản, manifest đã có cột ngày hiệu lực; sau phiên UX 19/10: đăng nhập bắt buộc để hỏi, lịch sử hội thoại phía máy chủ, RLS theo người dùng; trước đó 2026-10-18: hai baseline B-thr/B-prompt, chính sách `question_date`; trước đó 2026-10-16: đóng băng phạm vi, một kho, admin upload; stack Next.js + FastAPI + Supabase + Qdrant) · Nguồn: `prds/prd-RAG-2026-10-14/prd.md` (status: final, updated 2026-11-21) và `addendum.md`.*
**Khi PRD thay đổi, cập nhật Compass này.**

## Nhật ký thay đổi

- **2026-12-23 (thêm bộ thu thập văn bản và hàng đợi duyệt, chủ đồ án quyết định; spec `implementation-artifacts/spec-crawler-review-queue.md`):** sau giai đoạn đánh giá, để kho production cập nhật theo thời gian, hệ thống tự thu thập văn bản từ phapluat.gov.vn vào hàng đợi duyệt của admin; văn bản được duyệt thì nạp từ nguồn HTML. Đồng bộ với addendum (§I, FR-40 đến FR-43) và kiến trúc (AD-20). Rào chắn: (1) kho đánh giá và các tệp đóng băng (`eval_v2/*`, `manifest.csv`, `corpus_versions` đã đóng băng) không bị chạm, chỉ kho production thay đổi; (2) mọi văn bản thu thập phải qua người duyệt trước khi nạp, không bao giờ tự nạp; (3) tuân thủ robots.txt (một request mỗi giây, không gọi `/api/legal-documents/download`); (4) nguồn là HTML của cổng, không phải PDF, và trích dẫn mở về trang gốc. Không đổi phạm vi sản phẩm đã đóng băng, nhãn tin cậy hay quy tắc đánh giá; V6 vẫn là production.

- **2026-12-04 (vỏ giao diện kiểu Claude, dòng phát lại và composer một dòng, chủ đồ án quyết định, Story 3.15b):** (1) Enter gửi, Shift+Enter xuống dòng (quy ước Claude/ChatGPT; Enter xác nhận IME Telex/VNI không bao giờ gửi) thay cho Ctrl/Cmd+Enter. (2) Người dùng đã đăng nhập từ 1024px: rail lịch sử cao toàn màn hình, phẳng (viền phải 1px, không còn dạng thẻ), thương hiệu "Căn Cứ" ở đầu rail; vùng chính có thanh trên mỏng (ngày dữ liệu, "?", avatar); dưới 1024px thanh trên có ☰, thương hiệu, "?", avatar. Bộ lọc lĩnh vực chuyển khỏi header xuống ngay trên ô nhập (cho cả khách, để một chỗ duy nhất). (3) Dòng "Trả lời ngày … · dữ liệu đến …" trên mọi câu trả lời đã lưu và nút "Hỏi lại với dữ liệu mới" khi dữ liệu của câu trả lời cũ hơn bản kho hiện tại (hỏi lại cùng câu hỏi như một lượt mới trong cùng cuộc trò chuyện, tìm trên mọi lĩnh vực, câu trả lời cũ giữ nguyên). (4) Composer chỉ còn một dòng tuyên bố miễn trách nhiệm dưới ô nhập; thông báo xử lý dữ liệu bên thứ ba (FR-23a) chỉ hiện khi cuộc trò chuyện còn trống và luôn có trong hộp thoại giải thích nhãn; nhãn "Câu hỏi của bạn" và gợi ý phím được ẩn trực quan nhưng giữ cho trình đọc màn hình. (5) Trong cuộc trò chuyện, h1 và tiêu đề tab là câu hỏi đầu tiên ("<câu hỏi> · Căn Cứ"); cuộc trò chuyện trống giữ "Bạn đang gặp chuyện gì?". Giữ nguyên: lần trả lời đầu dùng `replaceState` cho `/?c=<id>`; chưa có nút thu gọn rail (hoãn). Đồng bộ với epics (UX-DR8, 10, 13, 16, 19, Story 3.15b mới), EXPERIENCE.md và DESIGN.md; PRD FR-23a ("trước câu hỏi đầu tiên") không đổi. Không đổi API, contract hay dữ liệu đánh giá. (6) Bổ sung cùng ngày: trong cuộc trò chuyện, h1 (câu hỏi đầu tiên) chuyển lên thanh trên, một dòng có dấu ba chấm (dưới 1024px thay chữ thương hiệu), không còn tiêu đề lặp phía trên luồng; dòng "Trả lời ngày …" và nút "Hỏi lại với dữ liệu mới" chuyển vào chân thẻ câu trả lời cạnh dòng miễn trách.

- **2026-12-02 (khôi phục rail lịch sử hội thoại, chủ đồ án quyết định, Story 3.15):** hủy pre-cut #5 của 22/10/2026. Trang chủ đã đăng nhập có rail lịch sử 280px (từ 1024px) và drawer (dưới 1024px) theo UX-DR10; mở lại cuộc trò chuyện cũ tải tin nhắn đã lưu, không chạy lại truy vấn; mỗi cuộc trò chuyện có URL `/?c=<id>` (tải lại và nút Back/Forward hoạt động). Cột nguồn không còn dành chỗ sẵn: chỉ xuất hiện khi người dùng mở một trích dẫn (nút Đóng trả lại bề rộng cho hội thoại). Đồng bộ với PRD §7 mục 5 và addendum, epics (thứ tự cắt, UX-DR8, UX-DR10, Story 3.13, Story 3.15 mới), EXPERIENCE.md và DESIGN.md. Không đổi API, contract hay dữ liệu đánh giá. Còn để ngỏ: dòng "Trả lời ngày … · dữ liệu đến …" và nút "Hỏi lại với dữ liệu mới" trên câu trả lời cũ (EXPERIENCE, mở lại cuộc trò chuyện) chưa làm trong story này.

- **2026-12-01 (kiểm định xác nhận cho lần chạy Test, chủ đồ án quyết định 24/11/2026, Story 4.6b; duyệt sau review 01/12/2026):** đồng bộ với PRD (§11, FR-28, FR-38, §4, §14), addendum (§C, §E2, §E5) và kiến trúc (AD-19). (1) Họ Holm 8 phép thử trên Test, McNemar exact / bootstrap ghép cặp, khoảng tin cậy không hiệu chỉnh; nhãn Primary/Secondary của PRD giữ nguyên. (2) V6 với B-prompt là kiểm tra đồng nhất: hai preset cùng cờ và cùng `config_hash`. (3) SM-1 chỉ khẳng định khi hiệu chuẩn ≥ 100 ý; mẫu SM-1 của Test rút từ run V6_shadow Test. (4) Ước tính chi phí Test F + BL = 6,3 / 11,0 USD. Test chưa từng chạy (FR-29 nguyên vẹn).

- **2026-11-21 (Grounding Check rời đường trả lời; production = V6, chủ đồ án quyết định D1–D9):** đồng bộ với PRD, addendum, kiến trúc, UX, epics (xem `sprint-change-proposal-2026-11-21.md`). (1) Grounding Check không bao giờ xóa ý hay gây từ chối, chỉ chạy ngoại tuyến; thêm `grounding=shadow` (chỉ eval). (2) `prod` = alias của `V6` = V3 + `abstain_prompt` + giải Citation tất định, `grounding=off`; `V6_shadow` = V6 + shadow; V5a/V5b giữ làm ablation. (3) Không huy hiệu theo từng ý; nhãn cấp câu trả lời tính từ dữ kiện tất định (D4), UI nêu phạm vi của ✅. (4) Citation hiển thị là của generator, giữ khi giải được tất định (D5). (5) Cặp định trước theo D8 thay cho V5b với B-thr/B-prompt; bốn mốc báo cáo B0, V0, V3, V6 + ablation V5. (6) Quy tắc quyết định D9 cố định trước Story 4.5. (7) Preset 11 → 13 (thêm `V6`, `V6_shadow`); `V6_v4` là preset giai đoạn đồ án thêm ở Epic 5, tính vào thì tổng là 14. (8) Story 4.4d mới (code), Story 4.5 chấm lần chạy `V6_shadow`. Các mục nhật ký cũ giữ nguyên (ghi lại quyết định đã qua). Test chưa từng chạy, FR-29 nguyên vẹn.

- **2026-11-16 (cổng đóng băng):** tier Test yêu cầu cả tag `freeze-test-*` lẫn `FREEZE.sha256` khớp (chủ đồ án quyết định, rà soát spec story 4.1).

- **2026-11-13 (bỏ xóa tài khoản tự phục vụ, chủ đồ án quyết định):** đồng bộ với PRD (FR-20, §14), addendum, epics (Story 3.13), kiến trúc (contract, changelog) và EXPERIENCE (G6). (1) Không có route xóa tài khoản, không có mã `deletion_in_progress`, không gọi Supabase Auth admin. (2) Xóa một hội thoại hoặc toàn bộ lịch sử vẫn anonymize các dòng `pipeline_log` tương ứng (`question`, `user_id` null; giữ `request_id`). (3) Contract hội thoại: có `GET /conversations/{id}`, không có `POST /conversations` (mỗi lượt hỏi tự tạo hội thoại).

- **2026-10-30 (c) (bỏ hẳn V1a, V1b, V2, chủ đồ án quyết định):** vì không còn đo các bậc trung gian nên không xây và không duy trì chúng. (1) Ladder còn V0, V3, V4 (giai đoạn đồ án), V5a, V5b. (2) Preset 17 → 11. (3) Kho seed 4 → 2 chunk set (`fixed`, `article_bc`); `article` và `article_bc` âm tiết không còn dùng. (4) Cờ `version_select` (cửa sổ ngày) bật từ V3. (5) Cần dọn code: `SEED_LAYOUTS` và enum `Rung` (Story 3.2). (6) Spec Story 2.10 đo dung lượng theo 4 chunk set cần sửa còn 2.
- **2026-10-30 (b) (đổi cơ chế chấm, chủ đồ án quyết định):** đồng bộ với PRD, addendum, kiến trúc, epics (xem `sprint-change-proposal-2026-10-30-grading.md`). (1) Judge AI họ model thứ ba chấm toàn bộ mẫu ≈400 ý; Vượng chấm mù mẫu hiệu chuẩn 50–100 ý và báo kappa người–AI. (2) Bỏ người chấm thứ hai, kappa người–người, overlap 20% và OQ2. (3) SM-1 ≤ 5% chỉ khẳng định khi ≈400 ý do AI chấm, hiệu chuẩn ≥ 100 ý và kappa ≥ 0,6 ⚠️ (ngưỡng là giả định, chủ đồ án xác nhận). (4) Slip #7 hạ mẫu hiệu chuẩn xuống tối thiểu 50 ý. (5) Story 4.5 và 6.4 giữ tên, đổi nội dung.
- **2026-10-30 (rút gọn giao thức đo, chủ đồ án quyết định):** đồng bộ với PRD, addendum, kiến trúc, epics (xem `sprint-change-proposal-2026-10-30.md`). (1) Bốn mốc báo cáo B0, V0, V3, V5 thay cho năm mốc B0, V0, V1a, V2, V5. (2) V1a, V1b, V2 chỉ còn là chẩn đoán retrieval-only trên Dev. (3) Bỏ `V2_syl`, `V1a_nofeat` và B2; preset 17 → 14. (4) Bỏ lần chạy Test cho V1a, V1b, V2: cấu hình Test 13 → 7 (B0, V0, V3, V5a, V5b, B-thr, B-prompt). (5) Không đổi: V5a/V5b, B-thr, B-prompt, B1, phạm vi sản phẩm, RAGAS chỉ ở mốc. (6) Cần dọn code: enum `Rung` trong `api/rag/contracts.py` còn B2, V1a_nofeat, V2_syl (việc đầu của Story 3.2).
- **2026-10-20 (epic review):** đồng bộ với PRD/addendum/kiến trúc sau quyết định của chủ đồ án. (1) Unanswerable Set và SM-2 dùng số đã đóng băng (106: Dev 43 / Test 63; 40 trong lát cắt). (2) Ngân sách eval ≈27–33 / ≈60–75 USD (đã gồm dự phòng 25%). (3) Sửa giả định FR-18 ở mục 12: `question_date` không tắt tín hiệu luật cũ. (4) OD-1/OD-5/OD-6 chốt: metadata upload thêm loại văn bản + ngày ban hành + 2 câu kiểm thử (`doc_search_checks`); xóa tài khoản dùng flow Supabase Auth (service role); câu hỏi làm rõ phiên bản thành event `clarify` trong contract. (5) Ngày dữ liệu UI demo: backend cung cấp, chốt sau ~2–3 tuần (placeholder 01/10/2026). (6) OD-3 chốt: SM-2 tính trên cả 63 câu Test unanswerable (CI ≈ ±9; ngoại lệ scoped của FR-39, recost ≈ 5 USD).

- **2026-10-19 (UX):** sau phiên UX, chủ đồ án chốt ba thay đổi phạm vi (đồng bộ với PRD revision 2026-10-19 và kiến trúc AD-12). (1) **Bắt buộc đăng nhập để hỏi:** Supabase Auth email + mật khẩu; `profiles.role` gồm `user` (tự đăng ký), `editor`, `admin` (do admin cấp); đăng nhập xong user về `/`, editor/admin về `/admin`; trang chủ khách vẫn hiện tên sản phẩm, "Dữ liệu pháp luật cập nhật đến…", câu hỏi mẫu, chú giải nhãn; bấm câu hỏi mẫu/ô hỏi thì đăng nhập rồi quay lại đúng câu hỏi đã điền sẵn, không tự gửi; có màn hình G1–G6; không OAuth/2FA. (2) **Lịch sử hội thoại phía máy chủ:** Supabase `conversations` + `messages` theo `user_id`; mỗi message lưu nhãn, trích dẫn, `corpus_as_of`; câu trả lời cũ hiện "Trả lời ngày … · dữ liệu đến …" và nút "Hỏi lại với dữ liệu mới"; mở hội thoại cũ không chạy lại; xóa từng hội thoại/toàn bộ/tài khoản, xóa cả log debug tương ứng; admin không có màn hình đọc chat. (3) **RLS theo người dùng cho bảng lịch sử** (đảo ngược câu chữ cũ "không per-user RLS"): RLS bật mọi bảng; `conversations`/`messages` có policy `auth.uid() = user_id` cho `authenticated`; các bảng khác deny-by-default; service-role của API vẫn là bên truy cập, web không giữ key; Storage private, signed URL. Đã cập nhật mục 4, mục 5, mục 6 (dòng cắt 5), mục 10, mục 12 và nhật ký này.

- **2026-10-19:** đồng bộ với trạng thái thực tế sau v3 và git init. (1) Repo git đã init (2 commit) — bỏ các mục "chưa có repo git" và phương án SHA-256 tạm thời; cơ chế đóng băng hiện hành của bộ câu hỏi là `FREEZE.sha256`, git tag dành cho ranh giới dev/test và target trước lần chạy test đầu tiên. (2) Bộ câu hỏi `eval_v2` hoàn tất v3: 1.566 câu (dev 527 / test 1.039 / smoke 24), chia theo 771 cụm Điều, `verify_split.py` sạch (0/845 gold Articles, 0/83 cặp gần trùng), `README_eval_v2.md` là nguồn số liệu cuối; 166 `pending` + 7 `needs_human` chưa duyệt. (3) Kho 49 văn bản; 6 file scan thay bằng bản có lớp chữ (bản gốc ở `raw/pdfs/_scans_original/`). (4) Manifest đã có và đã điền `expiry_date`/`replaced_by` ở 17 văn bản. Đóng OQ13, OQ15, OQ16.

- **2026-10-18:** đồng bộ với PRD (FR-37, FR-38), addendum và kiến trúc (AD-18, AD-19) sau quyết định của chủ đồ án. (1) Thêm hai baseline rẻ ngoài ladder: B-thr (từ chối theo ngưỡng điểm rerank, ngưỡng chọn chỉ trên Dev) và B-prompt (prompt bảo nói không tìm thấy), so sánh định trước V5b với từng cái trên SM-1, SM-2, SM-C1, SM-11, SM-12; xếp sau V5 trong bảng cắt lịch; ngân sách tăng nhỏ (≈23–29 / ≈51–64 USD). Đóng OQ14. (2) Chính sách `question_date`: tình trạng hiệu lực tính theo ngày hỏi từ ngày hiệu lực, ngày hết hiệu lực và `replaced_by`; `role` chỉ để tham khảo; admin không nhập trạng thái nữa; tham số `question_date` chỉ dùng ở chế độ eval và được ghi log; SM-6 viết lại (đã gộp hai dòng SM-6 bị trùng). (3) Thư mục dự án chưa có git: phải `git init` trước khi đóng băng, tạm dùng manifest SHA-256. (4) Bộ câu hỏi đang được gộp và chia lại dưới `work/`; số cuối cùng xem `README_eval_v2.md`. Không thêm rate limit hay trần chi phí.

- **2026-10-16 (b):** đồng bộ với PRD, addendum và kiến trúc sau review techstack/eval. Gộp V2a/V2b thành V2 (kèm `V2_syl`), bỏ thời hạn V2b; giữ snapshot Qdrant trong đóng băng kho và lưu thêm vào Supabase Storage; ba người chấm (hai người + judge AI báo riêng), người chấm thứ hai là bắt buộc; ghi nhận cách chia dev/test hiện tại bị rò rỉ và phải chia lại theo cụm Điều; định nghĩa lại bốn tầng eval (bỏ "~780"); Unanswerable Set ≈75–80; định dạng gold và mục tiêu số câu theo loại; quy tắc thống kê, latency theo từng bước, runner tiết kiệm chi phí, kiểm tra output có cấu trúc. Không thêm rate limit hay trần chi phí.

