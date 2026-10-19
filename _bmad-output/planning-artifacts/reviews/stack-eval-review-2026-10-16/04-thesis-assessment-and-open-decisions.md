# 04. Đánh giá như một đồ án tốt nghiệp HUST và danh sách quyết định còn mở

Ngày: 2026-10-16. Reviewer 4/4. Chỉ đọc tài liệu dự án; không sửa PRD hay kiến trúc.
Ký hiệu: **[U]** = chưa kiểm chứng được (không tìm thấy nguồn chính thức, hoặc chỉ suy luận). **[V]** = đã thấy trong nguồn.

---

## PHẦN A. Đánh giá như một đồ án

### A0. HUST/SoICT yêu cầu gì (kết quả tra cứu web)

Tra cứu web chỉ trả về tài liệu gián tiếp; không tìm được đề cương IT3943 hay quy chế ĐATN hiện hành của SoICT (trang hust.edu.vn không truy cập được từ môi trường này). Mọi "kỳ vọng" dưới đây là mặt bằng chung, cần xác nhận với giảng viên hướng dẫn (GVHD).

| Nội dung | Điều đã thấy / suy ra | Nhãn |
|---|---|---|
| Bố cục báo cáo | Slide hướng dẫn viết báo cáo của một giảng viên SoICT: Mở đầu (khoảng 2 trang), Phân tích, Thiết kế, Kết quả thực hiện (không liệt kê code), Kết luận và hướng phát triển, Tài liệu tham khảo | Slide môn học, không phải quy chế ĐATN; áp dụng cho ĐATN là [U] |
| Hội đồng | Ít nhất 3 thành viên (nguồn chung) | [U] cho HUST |
| Người chấm | GVHD, giảng viên phản biện, hội đồng; điểm theo tiêu chí (nội dung, trình bày, bảo vệ) | [U] |
| Số trang | Thường 50 đến 100 trang chính văn cho ĐATN kỹ sư | [U] |
| Demo | Thuyết trình 15 đến 20 phút cộng hỏi đáp; demo chạy thật được đánh giá cao | [U] |
| IT3943 Project 3 | Học phần dự án, chấm chủ yếu bởi GVHD qua sản phẩm, báo cáo và vấn đáp | [U] |
| Nghiên cứu vs kỹ thuật | ĐATN CNTT chấp nhận thiên về sản phẩm; điểm cao khi có đánh giá thực nghiệm có phương pháp | [U] |

**Việc phải làm ngay:** hỏi GVHD (a) khung chấm và mẫu báo cáo chính thức, (b) ngày nộp và ngày bảo vệ thật (lịch 10 + 5 đến 6 tuần của PRD có khớp lịch học kỳ không), (c) ai phản biện, (d) có cần tóm tắt tiếng Anh không.

### A1. Nhận định theo tiêu chí

| Tiêu chí | Nhận định thẳng | Điểm mạnh | Điểm yếu |
|---|---|---|---|
| Tính mới / đóng góp | **Trung bình-khá, không đột phá.** Kiểm chứng theo từng ý, từ chối (abstention) và trích dẫn đã có trong văn liệu quốc tế (ALCE, Self-RAG, RAGAS faithfulness, FActScore). Phần mới: ghép lại, áp vào luật Việt Nam, **đo trung thực** và bộ đánh giá công khai | Định vị trung thực trong addendum §G (không nói "chưa ai làm"); câu hỏi nghiên cứu rõ (V5a so V5b trên cùng bản nháp) | Bộ đánh giá công khai bị co lại: không được công bố lại câu ALQAC, chỉ còn câu tự soạn (khoảng 60 câu không có căn cứ cộng câu tự viết). Phải đủ lớn mới gọi là đóng góp |
| Chặt chẽ khoa học | **Mạnh bất thường với đồ án sinh viên.** Ladder cộng dồn, so cặp (McNemar/bootstrap), CI Wilson, chấm mù theo từng ý, chia dev/test theo cụm Điều, khóa bằng git tag, tách V5a/V5b, có B0 | Tự nêu giới hạn (closed-world, thiên lệch người chấm) | (1) Người chấm chính là tác giả; người chấm thứ hai chưa chắc có. (2) Công suất: SM-1 ≤ 5% cần khoảng 60 mẫu sạch mới chặn trên dưới 5% (rule of three, review-committee C-03); chấm theo ý nên đủ vài trăm đơn vị, nhưng phải ghi rõ cỡ mẫu ý. (3) "Pre-registered" thực chất chỉ là pre-specified (PRD đã tự nhận). (4) Unanswerable Set khoảng 60 câu cho CI khoảng ±10 điểm |
| Chất lượng kỹ thuật | Spine rất chặt (pipeline-and-ports, một endpoint cho UI và eval, hợp đồng sinh từ Pydantic), đã qua 3 vòng review | Eval gọi đúng endpoint của UI: hiếm và dễ bảo vệ | **Hạ tầng quá nhiều so với giá trị nghiên cứu**: Cloud Run Job + SKIP LOCKED, signed upload, vòng đời staging/retired/replace, snapshot Qdrant, hai vector sparse, bảng vocab, tombstone, phiên bản kho. Phần lớn không phục vụ luận điểm chính |
| Phạm vi so với 1 sinh viên | **Quá rộng cho 10 tuần.** Xem A2 | Có bảng cắt thứ tự và mốc kiểm tra | V5 thô ở tuần 5 là đúng, nhưng tổng khối lượng vẫn vượt sức |
| Rủi ro demo | Trung bình-cao | NFR-7, video dự phòng | 4 dịch vụ free tier + 3 API LLM; nhiều lần gọi LLM tuần tự từ Việt Nam; cold start; Qdrant bị tạm ngưng sau 1 tuần |
| Viết báo cáo | Chưa có bằng chứng (chưa có báo cáo) | Quyết định viết mỗi tuần | Rủi ro dồn viết vào tuần 9 đến 10 |

### A2. Khối lượng phạm vi

Project 3 (10 tuần, 1 người, "70% công việc") đang gồm: chunker cấu trúc luật với 3 layout; sparse + dense + RRF + rerank; grounding check + compose + status; SSE + hợp đồng sinh kiểu; Next.js responsive đầy đủ; Supabase Auth + upload + ingest job + vòng đời tài liệu; freeze/rebuild/sync-check; harness 4 tầng và chỉ số; chấm tay 50 đến 100 câu; bake-off 4 loại model; viết báo cáo. Ước lượng thô của tôi [U]: gấp khoảng 1,5 đến 2 lần sức một sinh viên làm một mình, kể cả có trợ lý AI lập trình. Giai đoạn đồ án (5 đến 6 tuần, "30%") cũng gồm V4, suy luận phiên bản, bảng bằng vision LLM, OCR 6 file, chấm 100+ câu, thí nghiệm test riêng, 1.091 câu retrieval, khảo sát 5 người dân, kiểm tra tổng quát: quá tải tương tự.

### A3. Nên CẮT và nên TĂNG CƯỜNG

**Cắt hoặc hoãn (không ảnh hưởng luận điểm):**

| # | Cắt | Thay bằng | Tiết kiệm [U] |
|---|---|---|---|
| 1 | Cloud Run Job + hàng đợi ingest + signed upload + staging/retired + replace | Seed bằng script; upload admin tối thiểu, xử lý đồng bộ trong API; "replace" = xóa rồi tải lại | 4 đến 6 ngày |
| 2 | Snapshot Qdrant làm cơ chế đóng băng | Rebuild từ Supabase + fingerprint (AD-10 đã coi đây là đường bền vững) | 1 đến 2 ngày |
| 3 | V2b: BM25 phía client, hai vector sparse, bảng vocab | Một vector sparse (V2a); V2b lùi sang giai đoạn đồ án (PRD đã cho phép) | 2 đến 4 ngày |
| 4 | Nhánh syllable, V1a_nofeat, paraphrase set, rerank local, B1 thương mại | Giữ B0, B2, V0, V1a, V1b, V2a, V3, V5a, V5b | 2 đến 3 ngày chạy + chấm |
| 5 | Bảng bằng vision LLM, GraphRAG, khảo sát 5 người dân | Ghi là hướng phát triển | 1 đến 2 tuần |
| 6 | UI "đẹp" tuyệt đối | shadcn mặc định; dồn công vào cách hiển thị nhãn và trích dẫn (phần ăn điểm) | 3 đến 5 ngày |

**Tăng cường (rẻ, đáng đầu tư nhất):**

| # | Tăng cường | Lý do |
|---|---|---|
| 1 | **Thêm hai baseline đơn giản vào ladder: "ngưỡng điểm truy xuất" (retrieval floor) và "prompt: không chắc thì nói không biết"**, so với V5 | Hội đồng chắc chắn hỏi "V5 hơn gì cách đơn giản?". Addendum §C mới chỉ nêu ý tưởng AnythingLLM floor như nhánh tùy chọn; cần bắt buộc. Đây là mảnh ghép quyết định cho tuyên bố đóng góp |
| 2 | Người chấm thứ hai (bạn học luật hoặc bạn cùng lớp), 20% chồng lấn, Cohen kappa; nếu có sinh viên luật, nhờ xem 20 câu | Sửa điểm yếu độ tin cậy lớn nhất |
| 3 | Kế hoạch phân tích viết trước, gắn git tag có ngày (chỉ số, CI, định nghĩa từ chối đúng/nhầm, xử lý lần chạy lỗi) | Rẻ, đúng thông lệ, trả lời câu "pre-register với ai" |
| 4 | Chương phân tích lỗi (20 đến 30 ca, phân loại: retrieval sót, chunk cắt ngoại lệ, checker sai, tách vế sai) | Hội đồng chấm hiểu biết, không chỉ con số; cứu bạn khi số không đạt target |
| 5 | Báo cáo kết quả âm hoặc khác kỳ vọng như bình thường | Điểm trung thực khoa học |
| 6 | Đặt SM-12 (độ đầy đủ) và SM-C1 (từ chối nhầm) ngay cạnh SM-1 | Chặn phản biện "xóa hết ý thì tất nhiên không sai" |
| 7 | Cỡ mẫu ý cho SM-1 ghi rõ, mục tiêu ít nhất 300 ý | Sửa C-03 |

### A4. So sánh ngắn với công trình tiếng Việt (định vị trung thực)

| Công trình | Làm gì | Khác với dự án này |
|---|---|---|
| **ALQAC 2021 đến 2025** (KSE; ALQAC 2025 là lần thứ 5: truy xuất điều luật và hỏi đáp pháp lý) [V] | Truy xuất (F2) và trả lời (Đúng/Sai, trắc nghiệm, tự luận); một đội báo 0,9756 accuracy ở QA ALQAC 2025 [V, nguồn thứ cấp] | Không đo trung thực, từ chối hay căn cứ từng ý. Dự án dùng làm nguồn câu hỏi (không được công bố lại) |
| **Zalo AI Challenge 2021, Legal Text Retrieval** | Truy xuất văn bản luật | [U] chi tiết chưa truy xuất được; chỉ truy xuất |
| **VLSP 2025 DRILL** [V qua R5] | Truy xuất sâu trên 59.636 văn bản, hơn 3.000 câu hỏi của người dân | Chỉ truy xuất; kho lớn hơn khoảng 1.270 lần; PRD dùng làm thanh kiểm tra tỉnh táo |
| **ViLegalExpert** [V qua kết quả tìm kiếm: hơn 172K câu, 34 lĩnh vực, từ tư vấn thật] | Benchmark truy xuất + QA lớn | Lớn hơn hẳn; không đo nhãn tin cậy. **Mã arXiv trong PRD FR-30 (2609.39189) tôi không kiểm chứng được; kiểm lại trước khi dẫn** [U] |
| **arXiv 2409.13699** (RAG truy xuất pháp lý tiếng Việt: xử lý token, cải tiến RRF, active retrieval re-ranking) [V] | Cải thiện truy xuất trong QA | Cùng họ hybrid + rerank, nhưng không có lớp kiểm chứng hay từ chối; nên dẫn làm related work trực tiếp |
| Trợ lý pháp lý thương mại / nhà nước (PRD nhắc AI Pháp luật) | Sản phẩm | Chưa thấy đo công khai về trung thực (PRD §1); B1 chỉ là nghiên cứu tình huống thủ công |
| Quốc tế: Magesh 2024 (R1), Das 2026 (R2), ALCE (R4), RGB (R3) | Đo ảo giác pháp lý, trích dẫn, từ chối | Khung tham chiếu; khác bài toán, ngôn ngữ, định nghĩa nên không so trực tiếp (PRD đã ghi) |

**Câu định vị nên dùng:** "Đóng góp là phương pháp kiểm chứng căn cứ theo từng ý kèm từ chối trung thực, được đo bằng ablation có đối chứng trên luật Việt Nam, cùng bộ câu hỏi tự soạn để đo tính trung thực. Không tuyên bố hơn hệ thống thương mại."

### A5. Ước lượng dải điểm (thẳng thắn)

Thang điểm HUST là thang 10 với chữ A+ đến F [U]; dùng tương đối.

| Kịch bản | Điều kiện | Dải ước lượng |
|---|---|---|
| Tốt | Xong V5a/V5b, B0, V0 đến V3, hai baseline đơn giản; chấm mù có người thứ hai; có phân tích lỗi; demo mượt | **A đến A+ (khoảng 9,0 đến 9,7)** |
| Khả dĩ nhất | Xong core, cắt admin/UI, người chấm đơn, vài rung lùi, demo trục trặc nhỏ | **B+ đến A (khoảng 8,0 đến 9,0)** |
| Xấu | Dồn thời gian vào hạ tầng; V5 thô; ít chấm tay; test chạy vội | **B đến B+ (khoảng 7,0 đến 8,0)** |

Dải cao nhờ chủ đề rõ, luận điểm kiểm chứng được, phương pháp đánh giá hơn mặt bằng. Chưa chắc A+ vì đóng góp phương pháp không mới ở mức học thuật, chấm bởi một người, demo phụ thuộc free tier. Rủi ro điểm lớn nhất là **phạm vi**, không phải ý tưởng.

### A5b. Top rủi ro

| # | Rủi ro | Xác suất / tác động | Giảm |
|---|---|---|---|
| 1 | **Hạ tầng nuốt thời gian** (admin, ingest job, freeze, BM25 tự dựng) ép V5 và chấm tay | Cao / rất cao | Áp bảng cắt A3 ngay; V5 thô tuần 5 là cổng cứng; trễ thì cắt UI admin, không cắt eval |
| 2 | **Độ tin cậy kết quả**: người chấm duy nhất là tác giả; Unanswerable Set nhỏ; checker chưa kiểm chứng trên tiếng Việt | Cao / cao | Người chấm thứ hai; báo cáo CI trung thực; đo bất đồng checker-người (ngưỡng 15% đã có); baseline đơn giản |
| 3 | **Demo hỏng** (free tier ngủ, độ trễ, hết hạn mức API, Qdrant bị tạm ngưng) | Trung bình / cao | Video quay sẵn; chế độ phát lại các lần chạy thật đã log (ghi nhãn rõ là phát lại); bản chạy local; diễn tập 24 giờ trước; `wake_services` |
| 4 | Bị bác tuyên bố "mỗi bậc một thành phần" (V1b đến V2a gộp 3 thay đổi; tính năng bật dần) | Trung bình / trung bình | Ghi thẳng giới hạn; thêm V2a_syl; báo cáo theo nhóm câu |
| 5 | Chất lượng kho: chưa luật sư duyệt, bản gốc chưa hợp nhất, 6 file scan chưa index, ⚠️ có thể là kết quả chủ yếu | Trung bình / trung bình | Nêu giới hạn; đo SM-11, SM-C2; ca UJ-1 số 3 biến điểm yếu thành minh họa trung thực |

### A6. Câu hỏi hội đồng nhiều khả năng hỏi và gợi ý trả lời

| # | Câu hỏi | Gợi ý trả lời |
|---|---|---|
| 1 | Mới ở đâu so với RAG có trích dẫn sẵn (NotebookLM, Perplexity)? | Không tuyên bố chưa ai làm. Đóng góp: kiểm chứng từng ý với trích dẫn lấy từ chunk dẫn chứng, từ chối, nhãn 3 mức nêu tên phần thiếu, và quan trọng nhất là đo bằng ablation có đối chứng trên luật Việt Nam. Có bảng khảo sát sản phẩm (ngày, ảnh chụp) |
| 2 | Sao không chỉ dùng ngưỡng điểm truy xuất để từ chối? | Đã đo baseline ngưỡng và "prompt nói không biết" so với V5 trên cùng tập (cần làm, xem A3). Trả lời bằng số |
| 3 | Chấm bằng chính bạn thì khách quan ở đâu? | Chấm mù (không biết bậc, không biết verdict), mẫu theo seed công bố, kappa với người thứ hai trên 20%, cộng judge họ model thứ ba; nêu rõ giới hạn |
| 4 | Checker và generator đều là LLM, sai cùng kiểu thì sao? | Khác họ model; SM-1 chấm bằng người đối chiếu văn bản Điều gốc chứ không phải chunk; đo bất đồng người-máy; thừa nhận rủi ro lỗi tách ý |
| 5 | ✅ "Đủ căn cứ" có nghĩa là đúng luật? | Không: nghĩa là mọi ý có điều luật dẫn chứng; có lời giải thích một chạm (FR-22) và nhắc ngoại lệ, văn bản chưa hợp nhất. Từ ngữ có hứa quá không đang chờ UX |
| 6 | Kho 47 văn bản có đại diện không? Thiếu nghị định, thông tư thì sao? | Closed-world: Gap Statement chỉ nói "không tìm thấy trong các văn bản đã tra cứu"; đo SM-11; phạm vi demo là Dân sự và HNGĐ |
| 7 | Dữ liệu ALQAC công khai, model có thể đã học? | B0 closed-book đo phần nhớ; chỉ số cuối so cặp với B0; bổ sung bộ câu tự soạn |
| 8 | Test chỉ chạy một lần, sao tin được? | Khóa bằng git tag và hash; chia theo cụm Điều chống rò rỉ; lần chạy giai đoạn đồ án là thí nghiệm riêng trên kho v2 |
| 9 | Sao không dùng LangChain/LlamaIndex? | Cần kiểm soát từng bước cho ablation và log; mỗi bậc là một cấu hình của một pipeline; adapter cho phép thay model |
| 10 | Độ trễ và chi phí mỗi câu? | SM-9 có độ trễ, token, chi phí theo bậc; số đo thật ở mốc tuần 4 |
| 11 | Rủi ro pháp lý khi cho người dân dùng? | Chỉ thông tin pháp luật, không tư vấn; thông báo dữ liệu trước câu hỏi đầu (FR-23a); theo tinh thần NĐ 13/2023 ở mức đồ án học thuật |
| 12 | Phương pháp có tổng quát hơn luật? | Kiểm tra trên quy chế đào tạo (khoảng 20 câu) nếu kịp; nếu không, nêu là giới hạn, không khẳng định |

---

## PHẦN B. Quyết định còn mở hoặc đưa ra bằng giả định, xếp theo độ khẩn

Người dùng đã hoãn rate limit và trần chi phí (không là yêu cầu) và nói giấy phép không quan trọng.

### B1. Ngay / trước khi cắt epic

| # | Quyết định | Cần chốt gì | Hạn | Khuyến nghị | Lý do |
|---|---|---|---|---|---|
| 1 | **Lịch thật và khung chấm** (ngoài tài liệu) | Ngày nộp, bảo vệ, khung chấm, số trang; lịch 10 + 5 đến 6 tuần có khớp | **Ngay** | Hỏi GVHD, ghi ngày vào compass | Mọi mốc tuần phụ thuộc vào đây [U] |
| 2 | **PRD OQ1**: ước lượng ngày từng epic | Thời gian mỗi epic ±50%; "bản tối thiểu bảo vệ được" | **Trước khi cắt epic** | Lập bảng ngày; áp bảng cắt A3 từ đầu thay vì chờ trễ mốc | Review hội đồng C-06: lịch 10 tuần chưa đáng tin |
| 3 | **PRD OQ11 / Spine OQ-1**: thời điểm đóng băng kho và bộ văn bản eval | Khi nào freeze v1; bộ văn bản eval | **Trước V5 đầu tiên; nên trước khi báo số V0 (tuần 3 đến 4)** | Eval doc set = 41 văn bản đã index (loại 6 file scan); freeze v1 sau khi duyệt kho và điền metadata; admin upload sau đó không ảnh hưởng eval | Các bậc chỉ so sánh được trên cùng một kho |
| 4 | **Spine OQ-4**: `manifest.csv` thiếu `domain`, `effective_status`, `expiry_date` | Điền 47 dòng | **Tuần 1** | Điền thủ công kèm `title_vi` ngắn; kiểm bằng script | Chặn seed, SM-6, lọc lĩnh vực |
| 5 | **PRD OQ5**: rà lại kho, `civil_review.xlsx` | Duyệt lần hai | **Trước freeze v1** | Làm tuần 1 đến 2 song song với manifest | Freeze trên kho chưa duyệt là sai điểm xuất phát |
| 6 | **PRD OQ2**: người chấm thứ hai | Tìm được hay ghi giới hạn | **Hỏi tuần 1 đến 2; chốt tuần 5** | Chỉ cần một người, 20% chồng lấn | Điểm yếu độ tin cậy lớn nhất |
| 7 | **PRD OQ12**: tài khoản billing Cloud Run | Có dùng Cloud Run không | **Trước lần deploy đầu (tuần 1 đến 2)** | Nếu không có thẻ, chạy API local khi dev và quyết định deploy sau; kiến trúc cho phép đổi host | Phụ thuộc thẻ thanh toán |
| 8 | **Retrieval gate khoảng 780 so với 1.091 câu** (FR-33, §9.2) | Gate là tập nào, 780 từ đâu, có gồm câu phía Test không | **Trước lần chạy gate đầu (tuần 3 đến 4)** | Viết định nghĩa: gate = các câu *phía Dev* (khoảng 780); câu phía Test chỉ chạy truy xuất một lần ở lần xác nhận; giai đoạn đồ án mới mở rộng ra 1.091 | Truy xuất rẻ nhưng chạy lặp trên câu Test là "nhìn trộm", mất tính độc lập. Nguồn gốc con số 780 là [U] |
| 9 | **Câu "đặt trần chi tiêu trên dashboard nhà cung cấp"** đã gỡ khỏi NFR-3 | Giữ lại hay không | Ngay (chỉ là chữ) | **Không đưa lại thành NFR (đúng ý hoãn), nhưng ghi một dòng khuyến nghị vận hành trong runbook/README** (đặt hạn mức nạp trước hoặc cảnh báo ngân sách) | Bảo hiểm rẻ cho sinh viên; không là yêu cầu hệ thống nên không vướng quyết định hoãn |

### B2. Tuần 1 đến 6

| # | Quyết định | Cần chốt gì | Hạn | Khuyến nghị | Lý do |
|---|---|---|---|---|---|
| 10 | **Spine OQ-2**: embedding và số chiều | Model, 1024 hay 3072 | **Cuối tuần 2** | Viết trước quy tắc quyết định (ví dụ: Recall@5 Dev hơn đối thủ từ 2 điểm thì chọn, ngang nhau chọn rẻ và 1024 chiều) rồi mới chạy | Tránh chọn sau khi thấy kết quả; dung lượng thừa rộng nên 1024 đủ |
| 11 | **Bake-off generator, checker, rerank, judge họ thứ ba** | Chọn model; giả định "xong cuối tuần 2" | **Cuối tuần 2** | Mỗi vai tối đa 2 đến 3 ứng viên; chọn judge khác họ cả generator lẫn checker ngay; giữ quy tắc đổi checker khi lệch người hơn 15% | Chưa có số tiếng Việt; FR-28 là bằng chứng đầu tiên |
| 12 | **Spine OQ-3**: snapshot Qdrant free | Upload-restore một vòng; Qdrant ≥ 1.16 | Tuần 2 | Nếu cắt snapshot (A3 #2) thì đóng OQ bằng "rebuild + fingerprint" | Snapshot nằm trên cluster có thể bị xóa sau 4 tuần |
| 13 | **PRD OQ9/OQ10**: mô hình token và chi phí | Chi phí theo bậc trước khi tiêu 20 đến 30 USD | Tuần 2 | Bảng: số lần gọi x token x số câu x số bậc, cộng 30% dự phòng | Nhiều bậc x nhiều tập dễ vượt ngân sách |
| 14 | **Spine OQ-5**: ngân sách ngữ cảnh, pool, `top_k` | Con số cố định | **Tuần 4** (sau V0 trên Dev), khóa trước V1a | Chỉnh trên Dev, ghi, rồi khóa vào preset | AD-1 yêu cầu cố định qua V0 đến V1b |
| 15 | **NFR-2** độ trễ ≤ 20 s p50 | Thay giả định bằng số đo | Tuần 4 | Đo thật; nếu quá, gộp lời gọi LLM trước, không bỏ checker | Demo sống chịu độ trễ |
| 16 | **Cờ gộp V2a/V2b** (spine Open Issues 4 và 8) | V1b đến V2a gộp 3 thay đổi (nhánh sparse, RRF, tách từ) | **Trước tuần 6** | Chấp nhận gộp, nói rõ trong báo cáo ("V2a = keyword leg + fusion"); thêm một lần chạy Dev `V2a_syl`; nếu V2b trễ thì lùi như PRD cho phép | Ladder trung thực quan trọng hơn ladder đủ bậc |
| 17 | **PyMuPDF AGPL** (Spine OQ-7) | Giữ hay thay | Không khẩn | **Giữ PyMuPDF** (dự án riêng, người dùng nói không quan trọng); parser đã nằm sau `parse.py`, đổi sang pypdfium2 khoảng 1 ngày nếu sau này công bố mã | Chỉ phải xử lý khi phát hành công khai |
| 18 | **Ngưỡng tự luận ngắn/dài** (FR-27) | Ngưỡng chấm token-overlap so với LLM judge | Sau V0 | Chọn từ phân bố độ dài đáp án gold thật; ghi cố định | Đã hẹn "sau V0" |
| 19 | **Soạn thêm khoảng 25 câu không có căn cứ** (FR-30) | Soạn và duyệt | Tuần 3 đến 4, trước khóa danh sách câu | Việc chưa làm, không chỉ là giả định; dùng agent soạn, Vượng duyệt | Chặn SM-2 và hash danh sách câu |

### B3. Giai đoạn đồ án

| # | Quyết định | Hạn | Khuyến nghị | Lý do |
|---|---|---|---|---|
| 20 | Kích thước paraphrase set (FR-30) | Giai đoạn đồ án | 60 đến 100 câu, hoặc bỏ nếu trễ | Chỉ đo độ bền cách diễn đạt, giá trị thấp hơn thí nghiệm khác |
| 21 | OCR 6 file scan, kho v2, thay ví dụ UJ-1 (PRD OQ6) | Tuần đầu giai đoạn đồ án | Làm Nghị quyết 326/2016 trước; giữ ca ⚠️ "án phí" cho demo Project 3 | Ca thiếu văn bản là minh họa trung thực nhất của luận điểm |
| 22 | ViLegalExpert cho truy xuất (FR-30) | Chỉ khi còn thời gian | Hoãn; trước khi dùng kiểm giấy phép CC BY-NC-SA, độ trùng, chất lượng gold và mã arXiv | Rủi ro giấy phép và trùng, giá trị thêm nhỏ |
| 23 | Thời hạn giữ log, xóa theo yêu cầu (§8) | Sau bảo vệ | Giữ tới sau bảo vệ rồi xóa; có script xóa theo `request_id` | Đã nêu trong kiến trúc |
| 24 | Kiểm tra tổng quát (quy chế đào tạo, khoảng 20 câu) và khảo sát 5 người dân | Giai đoạn đồ án | Làm bản nhỏ nhất (10 đến 20 câu, 3 đến 5 người) hoặc chuyển thành hướng phát triển | Dễ bị cắt, đừng hứa chắc trong tóm tắt |

### B4. Giả định rủi ro thấp: chấp nhận, xem lại một lần ở tuần 4 và tuần 8

| Giả định | Nguồn | Khuyến nghị |
|---|---|---|
| Admin và Editor cùng quyền; không đăng ký tự do | PRD §3, FR-5 | Chấp nhận (một người dùng thực tế duy nhất) |
| File 50 MB; ngưỡng 90% trang có lớp chữ | FR-6 | Chấp nhận; hạ 50 MB được nếu cắt ingest job |
| Replace chỉ thay khi bản mới xử lý xong; hết hạn xem như hết hiệu lực; lịch sử giữ văn bản sau khi xóa tài liệu | FR-6, FR-8, FR-9 | Chấp nhận; thuộc bảng cắt #2 |
| Xử lý không phải tiếng Việt và tiếng Việt không dấu (`lang_check`, spine chưa chọn cơ chế) | FR-10 | Heuristic đơn giản; đo không dấu trên Dev; không làm sâu |
| Dẫn chiếu một bước; truy xuất theo vế rồi gộp; vector truy vấn trọng số 1 | FR-13, spine | Chấp nhận (có log) |
| Checker retry 1 lần rồi báo lỗi trung thực | FR-16 | Chấp nhận |
| Trích dẫn văn bản chưa có hiệu lực; ghép câu hỏi tiếp theo = câu hiện tại + các câu trước | FR-18, FR-19 | Chấp nhận cho Project 3 |
| Chi phí lỗi 2:1; SM-2 ≥ 85% là mục tiêu phát triển; SM-7 không target | §7, §11 | Lựa chọn thiết kế, không phải số đo (PRD đã ghi) |
| Smoke khoảng 20 câu Dev; ước tính dung lượng vector | FR-33, NFR-4 | Đo ở tuần 6 |
| Python 3.12, vùng Singapore, bảng `domains` seed, `X-Eval-Key`, `avgdl` cố định theo phiên bản | Spine | Chấp nhận; lý do pin 3.12 hơi lỗi thời (underthesea hỗ trợ tới 3.14) nhưng vô hại |

### B5. Thứ tự ưu tiên tóm tắt

1. Lịch thật và khung chấm (hỏi GVHD).
2. Cắt phạm vi hạ tầng (A3 #1 đến #3).
3. Điền manifest và duyệt kho.
4. Chốt freeze v1 và định nghĩa gate 780.
5. Bake-off kèm quy tắc quyết định viết trước.
6. Người chấm thứ hai.
7. Thêm baseline ngưỡng đơn giản vào ladder.
8. Soạn thêm khoảng 25 câu không có căn cứ.

Nguồn đã dùng cho [V]: slide SoICT (users.soict.hust.edu.vn/huonglt), trang ALQAC 2025 (sites.google.com/view/ALQAC-2025), arXiv 2409.13699, kết quả tìm kiếm về ViLegalExpert, và các review nội bộ trong `prds/prd-RAG-2026-10-14/` và `architecture/architecture-RAG-2026-10-16/reviews/`.
